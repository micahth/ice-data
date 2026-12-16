"""Exploratory one-year-lagged arrest exposure regressions."""
import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

from lib.regression_common import coefficient, fit


OUTCOMES = {
    "d_gdp": ("Real GDP growth (%)", "lag_gdp_pc"),
    "d_unemp": ("Unemployment change (pp)", "lag_unemp"),
    "d_violent": ("Violent crime rate change (%)", "lag_violent"),
    "d_property": ("Property (nonviolent) crime rate change (%)", "lag_property"),
}
OUTCOME_YEARS = (2024, 2025)


def lagged_arrest_regressions(panel):
    """Fit separate cross-sections with the previous calendar year's arrest rate."""
    if panel.duplicated(["state", "year"]).any() or panel[["state", "year"]].isna().any().any():
        raise ValueError("Lagged arrest regressions require nonmissing, unique state-year rows")
    exposure = panel[["state", "year", "arr_rate10"]].copy()
    exposure["year"] += 1
    exposure = exposure.rename(columns={"arr_rate10": "prior_arr_rate10"})
    sample = panel.merge(exposure, on=["state", "year"], how="left", validate="one_to_one")

    rows = []
    for year in OUTCOME_YEARS:
        year_data = sample.loc[sample.year == year]
        for outcome, (label, lagged_outcome) in OUTCOMES.items():
            for spec, controls in [("Bivariate", ""), ("Lagged outcome", f" + {lagged_outcome}")]:
                model, n = fit(f"{outcome} ~ prior_arr_rate10{controls}", year_data)
                rows.append({
                    "exposure_year": year - 1, "outcome_year": year,
                    "outcome": label, "spec": spec, "n": n,
                    **coefficient(model, "prior_arr_rate10"),
                })
    result = pd.DataFrame(rows)
    if not np.isfinite(result.p).all():
        raise ValueError("Lagged arrest regressions require finite exposure p-values")
    result["q_bh"] = multipletests(result.p, method="fdr_bh")[1]
    return result
