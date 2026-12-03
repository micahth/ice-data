"""Exploratory Kaplan-Meier and Cox analysis of detention stays."""
import argparse
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.duration.hazard_regression import PHReg
from statsmodels.duration.survfunc import SurvfuncRight
from statsmodels.tools.sm_exceptions import ConvergenceWarning

from data_common import read_source

COHORT_START = pd.Timestamp("2025-01-01")
END = pd.Timestamp("2026-03-12")
FIELDS = ["stay_ID", "unique_identifier", "stay_book_in_date_time", "stay_book_out_date_time"]


def prepare_cohort(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Construct incident stays and report mutually exclusive exclusions."""
    data = raw.copy()
    start = pd.to_datetime(data["stay_book_in_date_time"], errors="coerce", utc=True).dt.tz_localize(None)
    end = pd.to_datetime(data["stay_book_out_date_time"], errors="coerce", utc=True).dt.tz_localize(None)
    reason = pd.Series("included", index=data.index)
    reason.loc[data["stay_ID"].isna()] = "missing_stay_id"
    repeated = data["stay_ID"].notna() & data["stay_ID"].duplicated(keep=False)
    if data.loc[repeated, FIELDS].drop_duplicates().duplicated("stay_ID").any():
        raise ValueError("Repeated stay IDs have conflicting person or date values")
    reason.loc[data["stay_ID"].notna() & data["stay_ID"].duplicated()] = "duplicate"
    eligible = reason.eq("included")
    invalid_start = start.isna()
    reason.loc[eligible & invalid_start] = "missing_or_invalid_start"
    eligible = reason.eq("included")
    reason.loc[eligible & ((start < COHORT_START) | (start >= END))] = "outside_cohort"
    eligible = reason.eq("included")
    invalid_end = (data["stay_book_out_date_time"].notna() & end.isna()) | (end < start)
    reason.loc[eligible & invalid_end] = "invalid_end"
    eligible = reason.eq("included")
    reason.loc[eligible & data["unique_identifier"].isna()] = "missing_person_id"
    included = reason.eq("included")
    observed_end = end[included]
    censor_at = observed_end.fillna(END).clip(upper=END)
    cohort = pd.DataFrame({
        "person": data.loc[included, "unique_identifier"].astype(str),
        "days": (censor_at - start[included]).dt.total_seconds() / 86400,
        "event": (observed_end.notna() & (observed_end < END)).astype(int),
        "unknown_end": observed_end.isna(),
        "admission_30_days": (start[included] - COHORT_START).dt.total_seconds() / (30 * 86400),
    }).reset_index(drop=True)
    return cohort, reason.value_counts().rename_axis("reason").rename("records")


def _cluster_scores(cohort: pd.DataFrame, coefficient: float) -> pd.Series:
    """Efron partial-likelihood score contributions, summed by person."""
    time = cohort["days"].to_numpy(dtype=float)
    event = cohort["event"].to_numpy(dtype=bool)
    x = cohort["admission_30_days"].to_numpy(dtype=float)
    weights = np.exp(coefficient * x - np.max(coefficient * x))
    times, index = np.unique(time, return_inverse=True)
    n = len(times)
    risk_weight = np.bincount(index, weights=weights, minlength=n)[::-1].cumsum()[::-1]
    risk_x = np.bincount(index, weights=weights * x, minlength=n)[::-1].cumsum()[::-1]
    event_count = np.bincount(index[event], minlength=n)
    event_weight = np.bincount(index[event], weights=weights[event], minlength=n)
    event_x = np.bincount(index[event], weights=weights[event] * x[event], minlength=n)
    event_bins = np.flatnonzero(event_count)
    counts = event_count[event_bins]
    repeated = np.repeat(event_bins, counts)
    # Efron removes a fraction of the tied failures from each successive risk set.
    fraction = (np.arange(counts.sum()) - np.repeat(np.cumsum(counts) - counts, counts)) / np.repeat(counts, counts)
    denominator = risk_weight[repeated] - fraction * event_weight[repeated]
    mean = (risk_x[repeated] - fraction * event_x[repeated]) / denominator
    bounds = np.cumsum(counts) - counts
    hazard = np.add.reduceat(1 / denominator, bounds)
    weighted_mean = np.add.reduceat(mean / denominator, bounds)
    tied_hazard = np.add.reduceat(fraction / denominator, bounds)
    tied_mean = np.add.reduceat(fraction * mean / denominator, bounds)
    event_mean = np.add.reduceat(mean, bounds) / counts
    cumulative_hazard = np.cumsum(hazard)
    cumulative_mean = np.cumsum(weighted_mean)
    preceding = np.searchsorted(event_bins, index, side="right") - 1
    score = event.astype(float) * x
    at_risk = preceding >= 0
    score[at_risk] -= weights[at_risk] * (
        x[at_risk] * cumulative_hazard[preceding[at_risk]] - cumulative_mean[preceding[at_risk]])
    event_positions = np.searchsorted(event_bins, index[event])
    score[event] += weights[event] * (
        x[event] * tied_hazard[event_positions] - tied_mean[event_positions]) - event_mean[event_positions]
    return pd.Series(score).groupby(cohort["person"].to_numpy(), sort=False).sum()


def _fit_cox(cohort: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Fit an Efron Cox model and compute person-clustered sandwich inference."""
    if cohort.empty or cohort["event"].sum() < 2:
        raise ValueError("At least two observed exits are required")
    if cohort["person"].nunique() < 2 or cohort["admission_30_days"].nunique() < 2:
        raise ValueError("Cox model requires multiple people and admission dates")
    model = PHReg(cohort["days"], cohort[["admission_30_days"]], status=cohort["event"], ties="efron")
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        fit = model.fit()
    coefficient = float(fit.params[0])
    information = float(-model.hessian(fit.params)[0, 0])
    influence = _cluster_scores(cohort, coefficient) / information
    se = float(np.sqrt(np.square(influence).sum()))
    if not np.isfinite([coefficient, information, se]).all() or information <= 0 or se <= 0:
        raise ValueError("Cox model produced invalid estimates or standard errors")
    z = coefficient / se
    log_p = np.log(2) + stats.norm.logsf(abs(z))
    coefficients = pd.DataFrame({
        "term": ["admission_30_days"], "coefficient": [coefficient], "clustered_se": [se],
        "hazard_ratio": [np.exp(coefficient)], "ci_low": [np.exp(coefficient - 1.96 * se)],
        "ci_high": [np.exp(coefficient + 1.96 * se)], "p_value": [np.exp(log_p)],
        "log10_p_value": [log_p / np.log(10)],
    })
    return coefficients, influence


def fit_survival(cohort: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit a KM curve and a Cox model with person-clustered standard errors."""
    coefficients, _ = _fit_cox(cohort)
    km = SurvfuncRight(cohort["days"], cohort["event"])
    curve = pd.DataFrame({
        "days": km.surv_times,
        "survival": km.surv_prob,
        "standard_error": km.surv_prob_se,
        "at_risk": km.n_risk,
        "events": km.n_events,
    })
    return curve, coefficients


def proportional_hazards_diagnostic(cohort: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare admission-date slopes across disjoint follow-up intervals."""
    rows, influences = [], []
    for label, start, end in [("0-30", 0, 30), ("30-90", 30, 90), ("90+", 90, None)]:
        selected = cohort if start == 0 else cohort.loc[cohort["days"] > start]
        window = selected.copy()
        if end is not None:
            window["event"] = (window["event"].astype(bool) & (window["days"] <= end)).astype(int)
            window["days"] = window["days"].clip(upper=end)
        window["days"] -= start
        estimate, influence = _fit_cox(window)
        rows.append({"interval_days": label, "stays_at_risk": len(window),
                     "events": int(window["event"].sum()), **estimate.iloc[0].to_dict()})
        influences.append(influence.rename(label))
    by_person = pd.concat(influences, axis=1).fillna(0)
    covariance = by_person.to_numpy().T @ by_person.to_numpy()
    contrast = np.array([[-1, 1, 0], [-1, 0, 1]])
    contrast_cov = contrast @ covariance @ contrast.T
    differences = contrast @ np.array([row["coefficient"] for row in rows])
    if np.linalg.matrix_rank(contrast_cov) < len(contrast):
        raise ValueError("Proportional-hazards diagnostic has singular covariance")
    statistic = float(differences @ np.linalg.solve(contrast_cov, differences))
    test = pd.DataFrame([{"test": "piecewise_admission_slopes", "statistic": statistic,
                          "df": len(contrast), "p_value": stats.chi2.sf(statistic, len(contrast))}])
    return pd.DataFrame(rows), test


def censoring_sensitivity(cohort: pd.DataFrame, primary: pd.DataFrame | None = None) -> pd.DataFrame:
    """Compare primary inference with a deliberately extreme missing-end assumption."""
    if primary is None:
        primary, _ = _fit_cox(cohort)
    alternative = cohort.copy()
    alternative.loc[alternative["unknown_end"], "event"] = 1
    extreme, _ = _fit_cox(alternative)
    return pd.DataFrame([
        {"assumption": "unknown_ends_censored_at_cutoff", "stays": len(cohort),
         "events": int(cohort["event"].sum()), **primary.iloc[0].to_dict()},
        {"assumption": "unknown_ends_treated_as_exits_at_cutoff", "stays": len(alternative),
         "events": int(alternative["event"].sum()), **extreme.iloc[0].to_dict()},
    ])


def km_summary(curve: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for day in [30, 90, 180]:
        preceding = curve.loc[curve["days"] <= day]
        if preceding.empty:
            rows.append({"days": day, "survival": 1.0, "standard_error": 0.0})
        else:
            rows.append({"days": day, "survival": preceding["survival"].iloc[-1],
                         "standard_error": preceding["standard_error"].iloc[-1]})
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory for exploratory output CSVs")
    args = parser.parse_args()
    cohort, counts = prepare_cohort(read_source("detention-stays", FIELDS))
    curve, coefficients = fit_survival(cohort)
    ph_intervals, ph_test = proportional_hazards_diagnostic(cohort)
    sensitivity = censoring_sensitivity(cohort, coefficients)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    counts.to_csv(args.output_dir / "cohort_counts.csv", header=True)
    curve.to_csv(args.output_dir / "kaplan_meier.csv", index=False)
    km_summary(curve).to_csv(args.output_dir / "kaplan_meier_summary.csv", index=False)
    coefficients.to_csv(args.output_dir / "cox.csv", index=False)
    ph_intervals.to_csv(args.output_dir / "ph_intervals.csv", index=False)
    ph_test.to_csv(args.output_dir / "ph_test.csv", index=False)
    sensitivity.to_csv(args.output_dir / "censoring_sensitivity.csv", index=False)
    print(f"Included {len(cohort):,} stays, {cohort.event.sum():,} observed exits; output: {args.output_dir}")


if __name__ == "__main__":
    main()
