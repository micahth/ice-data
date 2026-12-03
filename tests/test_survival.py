from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from statsmodels.duration.hazard_regression import PHReg

from survival import (
    _cluster_scores, _fit_cox, censoring_sensitivity, fit_survival, prepare_cohort, proportional_hazards_diagnostic,
)


def test_cohort_censors_at_cutoff_and_reports_exclusions():
    raw = pd.DataFrame([
        ["1", "a", "2025-01-01", "2025-01-11"],
        ["2", "b", "2025-01-01", None],
        ["3", "c", "2026-03-11", "2026-03-12"],
        ["1", "a", "2025-01-01", "2025-01-11"],
        ["4", "e", "2024-12-31", None],
        ["5", "f", "2025-01-03", "2025-01-01"],
        ["6", "g", "2025-01-03", "not a date"],
        ["7", None, "2025-01-01", None],
        ["8", "h", None, None],
        [None, "i", "2025-01-01", None],
    ], columns=["stay_ID", "unique_identifier", "stay_book_in_date_time", "stay_book_out_date_time"])
    cohort, counts = prepare_cohort(raw)
    assert cohort.event.tolist() == [1, 0, 0]
    assert cohort.days.tolist() == [10, 435, 1]
    assert counts.to_dict() == {"included": 3, "invalid_end": 2, "duplicate": 1,
                                "outside_cohort": 1, "missing_person_id": 1,
                                "missing_or_invalid_start": 1, "missing_stay_id": 1}


def test_cohort_rejects_conflicting_stay_ids():
    raw = pd.DataFrame([
        ["1", "a", "2025-01-01", "2025-01-11"],
        ["1", "b", "2025-01-01", "2025-01-11"],
    ], columns=["stay_ID", "unique_identifier", "stay_book_in_date_time", "stay_book_out_date_time"])
    with pytest.raises(ValueError, match="conflicting"):
        prepare_cohort(raw)


def test_km_and_cox_fit_with_person_clusters():
    cohort = pd.DataFrame({
        "days": np.tile([1, 2, 3, 4], 20),
        "event": np.tile([1, 1, 0, 1], 20),
        "admission_30_days": np.arange(80) / 10,
        "person": np.arange(80) // 2,
    })
    curve, coefficients = fit_survival(cohort)
    assert curve.days.tolist() == [1, 2, 4]
    np.testing.assert_allclose(curve.survival, [0.75, 0.5, 0.0])
    assert curve.at_risk.tolist() == [80, 60, 20]
    assert coefficients.clustered_se.iloc[0] > 0
    assert coefficients.ci_low.iloc[0] < coefficients.hazard_ratio.iloc[0] < coefficients.ci_high.iloc[0]


def test_cox_rejects_insufficient_events():
    cohort = pd.DataFrame({"days": [1, 2], "event": [1, 0], "person": ["a", "b"],
                           "admission_30_days": [0, 1]})
    with pytest.raises(ValueError, match="two observed exits"):
        fit_survival(cohort)


@pytest.mark.parametrize("ties", [False, True])
def test_efron_cluster_scores_reconcile_with_partial_likelihood(ties):
    cohort = pd.DataFrame({
        "days": [1, 1 if ties else 2, 3, 4, 5, 6, 7, 8],
        "event": [1, 1, 0, 1, 1, 0, 1, 0],
        "admission_30_days": [0.1, 2, 0.6, 1.5, 0.7, 1.9, 0.2, 1.0],
        "person": ["a", "a", "b", "c", "c", "d", "e", "f"],
    })
    model = PHReg(cohort.days, cohort[["admission_30_days"]], status=cohort.event, ties="efron")
    beta = np.array([0.3])
    scores = _cluster_scores(cohort, beta[0])
    assert scores.sum() == pytest.approx(model.score(beta)[0], abs=1e-10)
    if not ties:
        expected = pd.Series(model.score_residuals(beta)[:, 0]).groupby(cohort.person, sort=False).sum()
        np.testing.assert_allclose(scores, expected, atol=1e-10)
    else:
        x = cohort.admission_30_days.to_numpy()
        weight = np.exp(beta[0] * x)
        contributions = np.zeros(len(cohort))
        for time in sorted(cohort.loc[cohort.event == 1, "days"].unique()):
            at_risk = cohort.days.to_numpy() >= time
            failures = (cohort.days.to_numpy() == time) & (cohort.event.to_numpy() == 1)
            d = failures.sum()
            means = []
            for step in range(d):
                adjusted = weight * (at_risk - failures * (step / d))
                mean = np.dot(adjusted, x) / adjusted.sum()
                means.append(mean)
                contributions -= adjusted * (x - mean) / adjusted.sum()
            contributions[failures] += x[failures] - np.mean(means)
        expected = pd.Series(contributions).groupby(cohort.person, sort=False).sum()
        np.testing.assert_allclose(scores, expected, atol=1e-10)


def test_diagnostics_use_followup_windows_and_missing_end_assumptions():
    rng = np.random.default_rng(42)
    cohort = pd.DataFrame({
        "days": rng.uniform(1, 200, 300),
        "event": np.tile([1, 1, 0], 100),
        "unknown_end": np.tile([False, False, True], 100),
        "admission_30_days": rng.uniform(0, 10, 300),
        "person": np.arange(300) // 2,
    })
    windows, test = proportional_hazards_diagnostic(cohort)
    assert windows.interval_days.tolist() == ["0-30", "30-90", "90+"]
    assert windows.stays_at_risk.tolist() == [300, (cohort.days > 30).sum(), (cohort.days > 90).sum()]
    assert windows.events.sum() == cohort.event.sum()
    assert test.df.iloc[0] == 2 and 0 <= test.p_value.iloc[0] <= 1
    sensitivity = censoring_sensitivity(cohort)
    assert sensitivity.events.tolist() == [200, 300]
    assert sensitivity.assumption.tolist() == [
        "unknown_ends_censored_at_cutoff", "unknown_ends_treated_as_exits_at_cutoff",
    ]


def test_clustered_cox_matches_statsmodels_without_ties():
    rng = np.random.default_rng(8)
    cohort = pd.DataFrame({
        "days": np.arange(1, 81),
        "event": np.tile([1, 1, 0, 1], 20),
        "admission_30_days": rng.uniform(0, 10, 80),
        "person": np.arange(80) // 2,
    })
    actual, _ = _fit_cox(cohort)
    expected = PHReg(cohort.days, cohort[["admission_30_days"]], status=cohort.event, ties="efron").fit(
        groups=cohort.person)
    assert actual.coefficient.iloc[0] == pytest.approx(expected.params[0])
    assert actual.clustered_se.iloc[0] == pytest.approx(expected.bse[0])


def test_ph_diagnostic_detects_changing_hazard_ratio():
    rng = np.random.default_rng(42)
    exposure = rng.integers(0, 2, 2000)
    early = rng.exponential(1 / np.where(exposure, 0.04, 0.01))
    late = rng.exponential(1 / np.where(exposure, 0.004, 0.01))
    duration = np.where(early <= 30, early, 30 + late)
    cohort = pd.DataFrame({
        "days": np.minimum(duration, 200), "event": (duration <= 200).astype(int),
        "admission_30_days": exposure, "person": np.arange(len(exposure)),
    })
    windows, test = proportional_hazards_diagnostic(cohort)
    assert windows.hazard_ratio.iloc[0] > 1
    assert windows.hazard_ratio.iloc[1] < 1 and windows.hazard_ratio.iloc[2] < 1
    assert test.p_value.iloc[0] < 0.001


def test_published_survival_summaries_reconcile():
    results = Path(__file__).resolve().parents[1] / "analysis" / "survival_results"
    counts = pd.read_csv(results / "cohort_counts.csv").set_index("reason").records
    cox = pd.read_csv(results / "cox.csv").iloc[0]
    windows = pd.read_csv(results / "ph_intervals.csv")
    sensitivity = pd.read_csv(results / "censoring_sensitivity.csv").set_index("assumption")
    summary = pd.read_csv(results / "kaplan_meier_summary.csv")
    assert counts["included"] == windows.stays_at_risk.iloc[0]
    assert windows.events.sum() == sensitivity.loc["unknown_ends_censored_at_cutoff", "events"]
    assert counts["included"] == sensitivity.loc["unknown_ends_treated_as_exits_at_cutoff", "events"]
    assert cox.hazard_ratio == pytest.approx(
        sensitivity.loc["unknown_ends_censored_at_cutoff", "hazard_ratio"])
    assert summary.days.tolist() == [30, 90, 180]
    assert summary.survival.between(0, 1).all() and summary.survival.is_monotonic_decreasing
    assert np.isfinite(cox.log10_p_value)
