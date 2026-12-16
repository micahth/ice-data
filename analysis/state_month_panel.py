"""State-by-month panel: arrest rates against unemployment and crime, with state and month fixed effects.

The annual models have one 2025 observation per state. Monthly data give each state
about 37 observations, and state fixed effects compare each state with itself, so
stable differences between states (size, industry mix, policing) drop out. Month
fixed effects remove national shocks and seasonality. What is left is whether states
whose arrest rates rose more in a given month also saw outcomes move more.

GDP is not in this panel because the pinned BEA source is annual.

    python analysis/state_month_panel.py
"""
import json
import os

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from lib.arrest_common import ARREST_END, ARREST_START, clean_arrests, load_arrests
from lib.geo_common import RESULTS, STATE_ABBR, fetch, require_columns

FIRST_MONTH = pd.Period(ARREST_START, "M")
# March 2026 has only 10 observed arrest days, so the panel stops at February.
LAST_MONTH = pd.Period(ARREST_END, "M") - 1
STATES = sorted(set(STATE_ABBR.values()) - {"DC"})
FIPS_STATE = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE",
    "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA",
    "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN",
    "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM",
    "36": "NY", "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI",
    "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA",
    "54": "WV", "55": "WI", "56": "WY",
}
OUTCOMES = {
    "unemp": "Unemployment rate (pp)",
    "log_violent": "Violent crime rate (log points ×100)",
    "log_property": "Property crime rate (log points ×100)",
}
SPECIFICATIONS = {
    "Previous-month arrests": ("arr_rate_prev", ""),
    "Same-month arrests": ("arr_rate", ""),
    "Previous-month arrests + state trends": ("arr_rate_prev", " + C(state):trend"),
}
PRIMARY_SPECIFICATION = "Previous-month arrests"


def monthly_unemployment(old_json, new_csv):
    """Seasonally adjusted monthly state rates (LAUS series LASST...03)."""
    old = old_json.loc[old_json.period.str.fullmatch(r"M(0[1-9]|1[0-2])")].copy()
    old["state"] = old.series_id.str[5:7].map(FIPS_STATE)
    old["month"] = pd.PeriodIndex.from_fields(year=old.year.astype(int), month=old.period.str[1:].astype(int),
                                             freq="M")
    new = new_csv.copy()
    new["state"] = new.GeoID.astype(int).astype(str).str.zfill(2).map(FIPS_STATE)
    new["month"] = pd.to_datetime(new.Year.astype(str) + " " + new.Month, format="%Y %B").dt.to_period("M")
    new = new.rename(columns={"Unemployment Rate": "value"})
    combined = pd.concat([old[["state", "month", "value"]], new[["state", "month", "value"]]])
    combined["unemp"] = pd.to_numeric(combined.value, errors="coerce")
    combined = combined.dropna(subset=["state", "unemp"])
    if combined.duplicated(["state", "month"]).any():
        # The two exports overlap only if a source changes; prefer the newer one.
        combined = combined.drop_duplicates(["state", "month"], keep="last")
    return combined[["state", "month", "unemp"]]


def monthly_crime(rtci):
    """Monthly violent and property rates per 100,000 people in each state's RTCI agency sample."""
    rows = rtci.loc[(rtci.id.str.len() == 2) & (rtci["size"] == "all") & (rtci.id != "us")].copy()
    rows["state"] = rows.id.str.upper()
    rows["month"] = pd.PeriodIndex.from_fields(year=rows.year.astype(int), month=rows.month.astype(int), freq="M")
    rows = rows.loc[rows.population > 0]
    out = rows[["state", "month"]].copy()
    for kind in ("violent", "property"):
        rate = rows[f"{kind}_total"] / rows.population * 1e5
        out[f"log_{kind}"] = np.where(rate > 0, 100 * np.log(rate.where(rate > 0)), np.nan)
    return out


def monthly_arrests(arrests):
    names = arrests.apprehension_state_filled_in.fillna(arrests.apprehension_state_original)
    state = names.str.title().str.replace(" Of ", " of ").map(STATE_ABBR)
    month = arrests.date.dt.to_period("M")
    counts = pd.DataFrame({"state": state, "month": month}).dropna().value_counts().rename("arrests")
    return counts.reset_index()


def build_panel(arrest_counts, population, unemployment, crime):
    """One row per state and complete month, with zero-filled arrests and the prior month's rate."""
    months = pd.period_range(FIRST_MONTH, LAST_MONTH, freq="M")
    grid = pd.MultiIndex.from_product([STATES, months], names=["state", "month"]).to_frame(index=False)
    panel = grid.merge(arrest_counts, on=["state", "month"], how="left")
    panel["arrests"] = panel.arrests.fillna(0)
    panel["year"] = panel.month.dt.year
    # The 2026 months use 2025 population, the latest available year.
    pop = population.assign(year=population.year.astype(int))
    pop = pd.concat([pop, pop.loc[pop.year == pop.year.max()].assign(year=pop.year.max() + 1)])
    panel = panel.merge(pop[["state", "year", "pop"]], on=["state", "year"], how="left", validate="many_to_one")
    if panel["pop"].isna().any():
        missing = panel.loc[panel["pop"].isna(), ["state", "year"]].drop_duplicates()
        raise ValueError(f"Missing population for {missing.to_dict('records')}")
    panel["arr_rate"] = panel.arrests / panel["pop"] * 1e5
    panel = panel.sort_values(["state", "month"])
    panel["arr_rate_prev"] = panel.groupby("state").arr_rate.shift()
    panel["trend"] = (panel.month - FIRST_MONTH).apply(lambda offset: offset.n)
    panel = panel.merge(unemployment, on=["state", "month"], how="left")
    panel = panel.merge(crime, on=["state", "month"], how="left")
    return panel.reset_index(drop=True)


def typical_rise(panel):
    """Median across states of the change in mean monthly arrest rate from 2024 to 2025."""
    yearly = panel.loc[panel.year.isin([2024, 2025])].groupby(["state", "year"]).arr_rate.mean().unstack()
    return float((yearly[2025] - yearly[2024]).median())


def fit_twfe(panel, outcome, exposure, extra=""):
    data = panel.dropna(subset=[outcome, exposure]).copy()
    data["month_label"] = data.month.astype(str)
    model = smf.ols(f"{outcome} ~ {exposure} + C(state) + C(month_label){extra}", data=data)
    result = model.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(data.state)[0]}, use_t=True)
    low, high = result.conf_int().loc[exposure]
    return {
        "coef": result.params[exposure], "se": result.bse[exposure], "p": result.pvalues[exposure],
        "ci_low": low, "ci_high": high, "n": int(result.nobs), "n_states": data.state.nunique(),
        "n_months": data.month.nunique(), "df_resid": result.df_resid,
        "cluster_df": data.state.nunique() - 1,
        "within_sd_exposure": float(data.groupby("state")[exposure].transform(lambda x: x - x.mean()).std()),
    }


def panel_regressions(panel, annual_iqr_per_10=None):
    """Fit every outcome and specification.

    `annual_iqr_per_10` is the contrast behind the annual models' detection limits
    (arrest_mde.csv). Converting it to a monthly rate puts both designs' detection
    limits on the same footing.
    """
    rise = typical_rise(panel)
    annual_contrast = np.nan if annual_iqr_per_10 is None else annual_iqr_per_10 * 10 / 12
    rows = []
    for outcome, label in OUTCOMES.items():
        for spec, (exposure, extra) in SPECIFICATIONS.items():
            fit = fit_twfe(panel, outcome, exposure, extra)
            # Power uses the cluster degrees of freedom because inference is by state.
            mde = (stats.t.ppf(0.975, fit["cluster_df"]) + stats.norm.ppf(0.80)) * fit["se"]
            rows.append({
                "outcome": label, "outcome_key": outcome, "spec": spec, "exposure": exposure, **fit,
                "typical_rise": rise, "effect_at_typical_rise": fit["coef"] * rise,
                "effect_ci_low": fit["ci_low"] * rise, "effect_ci_high": fit["ci_high"] * rise,
                "mde_at_typical_rise": mde * rise,
                "annual_iqr_as_monthly_rate": annual_contrast, "mde_at_annual_iqr": mde * annual_contrast,
                "inference_family": "primary" if spec == PRIMARY_SPECIFICATION else "sensitivity",
            })
    return pd.DataFrame(rows)


def main():
    arrests = clean_arrests(load_arrests(["apprehension_date", "apprehension_state_filled_in",
                                          "apprehension_state_original", "duplicate_drop_row"]))
    population = pd.read_csv(os.path.join(RESULTS, "state_year_panel.csv"))[["state", "year", "pop"]]
    old = pd.DataFrame(json.load(open(fetch("laus_old.json"))))
    require_columns(old, "laus_old.json")
    new = pd.read_csv(fetch("laus_new.csv"))
    require_columns(new, "laus_new.csv", ["Month"])
    rtci = pd.read_csv(fetch("rtci.csv"), low_memory=False)
    require_columns(rtci, "rtci.csv")

    panel = build_panel(monthly_arrests(arrests), population, monthly_unemployment(old, new), monthly_crime(rtci))
    annual_iqr = pd.read_csv(os.path.join(RESULTS, "arrest_mde.csv")).arrest_iqr_per_10.iloc[0]
    results = panel_regressions(panel, annual_iqr)
    columns = ["state", "month", "arrests", "pop", "arr_rate", "arr_rate_prev", *OUTCOMES]
    panel.assign(month=panel.month.astype(str))[columns].round(4).to_csv(
        os.path.join(RESULTS, "state_month_panel.csv"), index=False)
    results.round(6).to_csv(os.path.join(RESULTS, "state_month_regressions.csv"), index=False)
    print(f"panel: {len(panel):,} state-months; typical 2024->2025 rise "
          f"{results.typical_rise.iloc[0]:.2f} arrests per 100k per month")
    print(results[["outcome", "spec", "n", "coef", "ci_low", "ci_high", "effect_at_typical_rise",
                   "effect_ci_low", "effect_ci_high", "mde_at_typical_rise", "mde_at_annual_iqr"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
