import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from forecast_detention_flows import (  # noqa: E402
    _crps_ensemble,
    backtest,
    evaluate,
    monthly_flows,
    prepare_person_episodes,
)


FIELDS = ["stay_ID", "unique_identifier", "stay_book_in_date_time", "stay_book_out_date_time"]


def stays(rows):
    return pd.DataFrame(rows, columns=FIELDS)


def test_person_episodes_merge_transfers_and_overlaps_but_keep_gaps():
    raw = stays([
        ["a", "p", "2024-01-01", "2024-01-05"],
        ["b", "p", "2024-01-05", "2024-01-10"],
        ["c", "p", "2024-01-20", "2024-01-25"],
        ["d", "q", "2024-01-03", "2024-01-08"],
    ])
    episodes, counts = prepare_person_episodes(raw, cutoff="2024-02-01", open_from="2024-01-01")
    person = episodes[episodes.person == "p"]
    assert list(zip(person.start.dt.strftime("%Y-%m-%d"), person.end.dt.strftime("%Y-%m-%d"))) == [
        ("2024-01-01", "2024-01-10"), ("2024-01-20", "2024-01-25"),
    ]
    assert len(episodes) == 3 and counts["included"] == 4


def test_person_episodes_deduplicate_and_apply_open_end_rule():
    raw = stays([
        ["a", "p", "2025-02-01", "2025-02-10"],
        ["a", "p", "2025-02-01", "2025-02-10"],
        ["b", "q", "2024-02-01", None],
        ["c", "r", "2025-02-01", None],
    ])
    episodes, counts = prepare_person_episodes(raw, cutoff="2025-03-01")
    assert len(episodes) == 2
    assert episodes.right_censored.sum() == 1
    assert counts["duplicate"] == 1
    assert counts["open_end_before_cutoff_policy"] == 1


def test_person_episodes_reject_conflicting_ids_and_bad_dates():
    conflict = stays([
        ["a", "p", "2025-01-01", "2025-01-10"],
        ["a", "q", "2025-01-01", "2025-01-10"],
    ])
    with pytest.raises(ValueError, match="conflicting"):
        prepare_person_episodes(conflict)

    raw = stays([
        ["a", "p", "not a date", None],
        ["b", "q", "2025-01-01", "2024-12-01"],
    ])
    episodes, counts = prepare_person_episodes(raw, cutoff="2025-03-01")
    assert episodes.empty
    assert counts["missing_or_invalid_start"] == 1 and counts["invalid_end"] == 1


def test_monthly_flows_reconcile_entries_exits_and_stock():
    episodes = pd.DataFrame({
        "person": ["a", "b", "c"],
        "start": pd.to_datetime(["2022-12-15", "2023-01-10", "2023-02-01"]),
        "end": pd.to_datetime(["2023-01-20", "2023-02-01", "2023-03-01"]),
        "right_censored": [False, False, False],
    })
    flows = monthly_flows(episodes, first_month="2023-01", cutoff="2023-03-01").set_index("month")
    assert flows.loc["2023-01", ["inflows", "outflows", "stock_start", "stock_end"]].tolist() == [1, 2, 1, 0]
    assert flows.loc["2023-02", ["inflows", "outflows", "stock_start", "stock_end"]].tolist() == [1, 1, 0, 0]


def test_ensemble_crps_matches_hand_calculation():
    assert _crps_ensemble([0, 2], 1) == pytest.approx(0.5)
    assert _crps_ensemble([3, 3, 3], 1) == pytest.approx(2)


def test_backtest_is_expanding_window_and_future_independent():
    n = 40
    months = pd.period_range("2023-01", periods=n, freq="M").astype(str)
    flows = pd.DataFrame({
        "month": months,
        "inflows": 100 + 5 * np.arange(n) + np.arange(n) % 12,
        "outflows": 80 + 4 * np.arange(n) + (np.arange(n) * 3) % 12,
        "stock_end": 1000 + 10 * np.arange(n),
    })
    base = backtest(flows, min_train=24, n_simulations=500, seed=7)
    assert (pd.PeriodIndex(base.train_end, freq="M") < pd.PeriodIndex(base.month, freq="M")).all()
    altered = flows.copy()
    altered.loc[35, ["inflows", "outflows", "stock_end"]] *= 3
    changed = backtest(altered, min_train=24, n_simulations=500, seed=7)
    early = base[base.month <= "2025-12"].reset_index(drop=True)
    early_changed = changed[changed.month <= "2025-12"].reset_index(drop=True)
    forecast_columns = [
        column for column in early
        if not column.startswith("actual_") and not column.endswith("_crps")
    ]
    pd.testing.assert_frame_equal(early[forecast_columns], early_changed[forecast_columns])

    metrics = evaluate(base)
    assert set(metrics.method) == {"seasonal_flow_bootstrap", "last_month_stock", "seasonal_naive_stock"}
    assert metrics.loc[metrics.target == "stock_end", "mean_crps"].notna().all()
