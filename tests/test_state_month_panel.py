from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from state_month_panel import (
    LAST_MONTH, STATES, build_panel, fit_twfe, monthly_crime, monthly_unemployment, panel_regressions, typical_rise,
)

RESULTS = Path(__file__).resolve().parents[1] / "analysis" / "results"


def test_unemployment_sources_combine_to_state_months():
    old = pd.DataFrame({"series_id": ["LASST010000000000003"] * 2, "year": ["2024", "2024"],
                        "period": ["M12", "M13"], "value": ["3.3", "3.1"]})
    new = pd.DataFrame({"GeoID": [1, 48], "Year": [2025, 2025], "Month": ["January", "February"],
                        "Unemployment Rate": [3.4, "-"]})
    out = monthly_unemployment(old, new)
    assert out.month.astype(str).tolist() == ["2024-12", "2025-01"]
    assert out.state.tolist() == ["AL", "AL"]


def test_crime_uses_state_rows_and_sample_population():
    rtci = pd.DataFrame({"id": ["tx", "us", "TX0010000"], "size": ["all"] * 3, "year": [2025] * 3,
                         "month": [1] * 3, "population": [1e6, 3e8, 1e5],
                         "violent_total": [400, 1, 1], "property_total": [2000, 1, 1]})
    out = monthly_crime(rtci)
    assert out.state.tolist() == ["TX"]
    assert out.log_violent.iloc[0] == pytest.approx(100 * np.log(40))


def _population():
    return pd.DataFrame([(state, year, 1e6) for state in STATES for year in (2023, 2024, 2025)],
                        columns=["state", "year", "pop"])


def test_panel_zero_fills_lags_within_state_and_reuses_2025_population():
    arrests = pd.DataFrame({"state": ["TX", "TX"], "month": pd.PeriodIndex(["2023-01", "2026-02"], freq="M"),
                            "arrests": [10, 30]})
    empty = pd.DataFrame(columns=["state", "month", "unemp"])
    crime = pd.DataFrame(columns=["state", "month", "log_violent", "log_property"])
    panel = build_panel(arrests, _population(), empty, crime)
    assert len(panel) == len(STATES) * 38
    texas = panel.loc[panel.state == "TX"].set_index(panel.loc[panel.state == "TX"].month.astype(str))
    assert texas.loc["2023-01", "arr_rate"] == 1.0
    assert texas.loc["2023-02", "arr_rate_prev"] == 1.0
    assert np.isnan(texas.loc["2023-01", "arr_rate_prev"])
    assert texas.loc[str(LAST_MONTH), "arr_rate"] == 3.0
    assert panel.arrests.sum() == 40


def test_panel_requires_population_for_every_year():
    population = _population().query("year != 2024")
    with pytest.raises(ValueError, match="Missing population"):
        build_panel(pd.DataFrame(columns=["state", "month", "arrests"]), population,
                    pd.DataFrame(columns=["state", "month", "unemp"]),
                    pd.DataFrame(columns=["state", "month", "log_violent", "log_property"]))


def _synthetic_panel(beta=0.05):
    rng = np.random.default_rng(1)
    months = pd.period_range("2023-01", "2026-02", freq="M")
    panel = pd.MultiIndex.from_product([STATES, months], names=["state", "month"]).to_frame(index=False)
    state_effect = dict(zip(STATES, rng.normal(4, 1, len(STATES))))
    month_effect = dict(zip(months, rng.normal(0, 0.3, len(months))))
    panel["year"] = panel.month.dt.year
    panel["arr_rate"] = rng.gamma(2, 2, len(panel)) + (panel.year >= 2025) * 3
    panel["arr_rate_prev"] = panel.groupby("state").arr_rate.shift()
    panel["trend"] = np.tile(np.arange(len(months)), len(STATES))
    panel["unemp"] = (panel.state.map(state_effect) + panel.month.map(month_effect)
                      + beta * panel.arr_rate_prev + rng.normal(0, 0.05, len(panel)))
    panel["log_violent"] = rng.normal(0, 1, len(panel))
    panel["log_property"] = rng.normal(0, 1, len(panel))
    return panel


def test_two_way_fixed_effects_recover_known_slope():
    fit = fit_twfe(_synthetic_panel(0.05), "unemp", "arr_rate_prev")
    assert fit["ci_low"] < 0.05 < fit["ci_high"]
    assert fit["n_states"] == 50 and fit["cluster_df"] == 49


def test_regression_table_scales_effects_by_typical_rise():
    panel = _synthetic_panel()
    table = panel_regressions(panel, annual_iqr_per_10=6.0)
    assert len(table) == 9 and (table.inference_family == "primary").sum() == 3
    rise = typical_rise(panel)
    np.testing.assert_allclose(table.effect_at_typical_rise, table.coef * rise)
    np.testing.assert_allclose(table.annual_iqr_as_monthly_rate, 5.0)


def test_committed_panel_results_are_consistent():
    panel = pd.read_csv(RESULTS / "state_month_panel.csv")
    results = pd.read_csv(RESULTS / "state_month_regressions.csv")
    assert panel.state.nunique() == 50 and panel.month.nunique() == 38
    assert not panel.duplicated(["state", "month"]).any()
    primary = results.loc[results.inference_family == "primary"]
    assert len(primary) == 3
    assert (primary.n > 1600).all()
    assert (results.ci_low < results.coef).all() and (results.coef < results.ci_high).all()
    assert (results.mde_at_annual_iqr > 0).all()
