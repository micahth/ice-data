from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from statsmodels.duration.survfunc import SurvfuncRight

from survival import (
    censoring_sensitivity, daily_curves, differences_from_baseline, kaplan_meier, median_days,
    period_summary, prepare_cohort, restricted_mean, survival_at,
)

RESULTS = Path(__file__).resolve().parents[1] / "analysis" / "survival_results"


def test_cohort_censors_at_cutoff_and_reports_exclusions():
    raw = pd.DataFrame([
        ["1", "a", "2025-01-01", "2025-01-11"],
        ["2", "b", "2025-01-01", None],
        ["3", "c", "2026-03-11", "2026-03-12"],
        ["1", "a", "2025-01-01", "2025-01-11"],
        ["4", "e", "2022-12-31", "2023-01-05"],
        ["5", "f", "2025-01-03", "2025-01-01"],
        ["6", "g", "2025-01-03", "not a date"],
        ["7", None, "2025-01-01", None],
        ["8", "h", None, None],
        [None, "i", "2025-01-01", None],
        ["9", "j", "2024-06-01", None],
        ["10", "k", "2023-03-01", "2023-03-21"],
    ], columns=["stay_ID", "unique_identifier", "stay_book_in_date_time", "stay_book_out_date_time"])
    cohort, counts = prepare_cohort(raw)
    assert cohort.event.tolist() == [1, 0, 0, 1]
    assert cohort.days.tolist() == [10, 435, 1, 20]
    assert cohort.period.tolist() == ["2025", "2025", "2026 to Mar 11", "2023"]
    assert counts.to_dict() == {"included": 4, "invalid_end": 2, "duplicate": 1, "outside_cohort": 1,
                                "missing_person_id": 1, "missing_or_invalid_start": 1,
                                "missing_stay_id": 1, "open_record_before_2025": 1}


def test_cohort_rejects_conflicting_stay_ids():
    raw = pd.DataFrame([
        ["1", "a", "2025-01-01", "2025-01-11"],
        ["1", "b", "2025-01-01", "2025-01-11"],
    ], columns=["stay_ID", "unique_identifier", "stay_book_in_date_time", "stay_book_out_date_time"])
    with pytest.raises(ValueError, match="conflicting"):
        prepare_cohort(raw)


def test_kaplan_meier_matches_statsmodels():
    rng = np.random.default_rng(3)
    days = np.round(rng.exponential(30, 500), 1)
    event = (rng.uniform(size=500) < 0.8).astype(int)
    ours = kaplan_meier(days, event)
    reference = SurvfuncRight(days, event)
    np.testing.assert_allclose(ours.days, reference.surv_times)
    np.testing.assert_allclose(ours.survival, reference.surv_prob)
    np.testing.assert_allclose(ours.standard_error[:-1], reference.surv_prob_se[:-1])
    np.testing.assert_array_equal(ours.at_risk, reference.n_risk)


def test_kaplan_meier_rejects_no_exits():
    with pytest.raises(ValueError, match="observed exit"):
        kaplan_meier([1, 2], [0, 0])


def test_point_estimates_on_a_hand_checked_curve():
    curve = kaplan_meier([10, 20, 30, 40], [1, 1, 0, 1])
    assert survival_at(curve, 25)["estimate"] == pytest.approx(0.5)
    assert survival_at(curve, 5)["estimate"] == 1.0
    assert np.isnan(survival_at(curve, 41)["estimate"])
    assert median_days(curve)["median"] == 20
    # Area: 10 days at 1.0, 10 at 0.75, 15 at 0.5 up to a 35-day horizon.
    assert restricted_mean(curve, 35)["estimate"] == pytest.approx(10 + 7.5 + 7.5)
    assert np.isnan(restricted_mean(curve, 50)["estimate"])


def test_restricted_mean_variance_matches_simulation():
    rng = np.random.default_rng(11)
    estimates = []
    for _ in range(400):
        days = rng.exponential(30, 400)
        estimates.append(restricted_mean(kaplan_meier(days, np.ones(400)), 60)["estimate"])
    days = rng.exponential(30, 400)
    analytic = restricted_mean(kaplan_meier(days, np.ones(400)), 60)["standard_error"]
    assert analytic == pytest.approx(np.std(estimates), rel=0.2)


def _synthetic_cohort():
    rng = np.random.default_rng(5)
    frames = []
    for period, scale, admitted in [("2024", 30, "2024-06-01"), ("2025", 40, "2025-06-01")]:
        days = rng.exponential(scale, 2000)
        open_end = rng.uniform(size=2000) < 0.1
        frames.append(pd.DataFrame({
            "person": [f"{period}-{i}" for i in range(2000)], "admitted": pd.Timestamp(admitted),
            "days": np.minimum(days, 200), "event": ((days < 200) & ~open_end).astype(int),
            "unknown_end": open_end, "period": period,
        }))
    return pd.concat(frames, ignore_index=True)


def test_differences_are_against_2024_and_intervals_cover_estimate():
    summary = period_summary(_synthetic_cohort())
    differences = differences_from_baseline(summary)
    assert differences.period.tolist() == ["2025"]
    row = differences.iloc[0]
    expected = 100 * (summary.held_30.iloc[1] - summary.held_30.iloc[0])
    assert row.held_30_pp == pytest.approx(expected)
    assert row.held_30_pp_ci_low < row.held_30_pp < row.held_30_pp_ci_high
    assert row.rmst_60_days > 0


def test_sensitivity_only_changes_periods_with_unknown_ends():
    cohort = _synthetic_cohort()
    cohort.loc[cohort.period == "2024", "unknown_end"] = False
    table = censoring_sensitivity(cohort).set_index(["assumption", "period"])
    primary, extreme = "unknown_ends_censored_at_cutoff", "unknown_ends_treated_as_exits_at_cutoff"
    assert table.loc[(primary, "2024"), "median_days"] == table.loc[(extreme, "2024"), "median_days"]
    assert table.loc[(extreme, "2025"), "exits"] > table.loc[(primary, "2025"), "exits"]


def test_daily_curves_stop_at_followup():
    curves = daily_curves(_synthetic_cohort(), horizon=365)
    assert curves.groupby("period").day.max().tolist() == [200, 200]
    assert (curves.groupby("period").survival.first() == 1).all()
    assert curves.groupby("period").survival.apply(lambda s: s.is_monotonic_decreasing).all()


def test_published_survival_tables_reconcile():
    counts = pd.read_csv(RESULTS / "cohort_counts.csv").set_index("reason").records
    summary = pd.read_csv(RESULTS / "period_summary.csv").set_index("period")
    differences = pd.read_csv(RESULTS / "period_differences.csv").set_index("period")
    curves = pd.read_csv(RESULTS / "kaplan_meier_by_period.csv")
    sensitivity = pd.read_csv(RESULTS / "censoring_sensitivity.csv")
    assert counts["included"] == summary.stays.sum()
    assert (summary.exits + summary.censored == summary.stays).all()
    assert summary.loc[["2023", "2024"], "censored"].eq(0).all()
    for period, row in summary.iterrows():
        at_90 = curves.loc[(curves.period == period) & (curves.day == 90), "survival"]
        if np.isfinite(row.held_90):
            assert at_90.iloc[0] == pytest.approx(row.held_90)
        else:
            assert at_90.empty
    assert differences.loc["2025", "held_90_pp"] == pytest.approx(
        100 * (summary.loc["2025", "held_90"] - summary.loc["2024", "held_90"]))
    primary = sensitivity.loc[sensitivity.assumption == "unknown_ends_censored_at_cutoff"].set_index("period")
    assert primary.median_days.equals(summary.median_days)
