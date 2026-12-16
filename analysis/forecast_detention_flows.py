"""Exploratory record-based monthly detention stock-and-flow forecast.

The model forecasts person-level custody entries and exits separately, then
reconstructs month-end stock. It is an experiment, not an official ADP series.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from lib.data_common import read_source
from lib.geo_common import CUTOFF, RESULTS
from lib.ice_lib import OPEN_STINT_START

FIELDS = ["stay_ID", "unique_identifier", "stay_book_in_date_time", "stay_book_out_date_time"]
FIRST_MONTH = "2023-01"
MIN_TRAIN = 24
N_SIMULATIONS = 5_000
SEED = 20_260_711


def prepare_person_episodes(raw, cutoff=CUTOFF, open_from=OPEN_STINT_START):
    """Deduplicate stays and merge overlapping custody intervals by person.

    Unknown ends before `open_from` are excluded, matching the primary ADP
    convention. Recent unknown ends and ends after the observation cutoff are
    right-censored at the day after `cutoff`.
    """
    missing = set(FIELDS) - set(raw.columns)
    if missing:
        raise ValueError(f"Stay input is missing columns: {sorted(missing)}")

    data = raw[FIELDS].copy()
    start = pd.to_datetime(
        data["stay_book_in_date_time"], errors="coerce", utc=True, format="mixed"
    ).dt.tz_localize(None)
    observed_end = pd.to_datetime(
        data["stay_book_out_date_time"], errors="coerce", utc=True, format="mixed"
    ).dt.tz_localize(None)
    reason = pd.Series("included", index=data.index)
    reason.loc[data["stay_ID"].isna()] = "missing_stay_id"

    repeated = data["stay_ID"].notna() & data["stay_ID"].duplicated(keep=False)
    if data.loc[repeated, FIELDS].drop_duplicates().duplicated("stay_ID").any():
        raise ValueError("Repeated stay IDs have conflicting person or date values")
    reason.loc[data["stay_ID"].notna() & data["stay_ID"].duplicated()] = "duplicate"
    eligible = reason.eq("included")

    reason.loc[eligible & start.isna()] = "missing_or_invalid_start"
    eligible = reason.eq("included")
    observed_limit = pd.Timestamp(cutoff).normalize() + pd.Timedelta(days=1)
    reason.loc[eligible & (start >= observed_limit)] = "after_cutoff"
    eligible = reason.eq("included")
    invalid_end = (data["stay_book_out_date_time"].notna() & observed_end.isna()) | (
        observed_end.notna() & (observed_end < start)
    )
    reason.loc[eligible & invalid_end] = "invalid_end"
    eligible = reason.eq("included")

    censored = observed_end.isna() | (observed_end >= observed_limit)
    ends = observed_end.copy()
    ends.loc[censored] = observed_limit
    old_unknown = observed_end.isna() & (start < open_from)
    reason.loc[eligible & old_unknown] = "open_end_before_cutoff_policy"
    eligible = reason.eq("included")

    intervals = pd.DataFrame({
        "stay_ID": data["stay_ID"],
        "person": data["unique_identifier"].where(
            data["unique_identifier"].notna(), "__unknown__" + data["stay_ID"].astype(str)
        ).astype(str),
        "start": start,
        "end": ends,
        "right_censored": censored,
    }).loc[eligible]

    ordered = intervals.sort_values(["person", "start", "end"], kind="stable")
    prior_max_end = ordered.groupby("person", sort=False)["end"].cummax().groupby(
        ordered["person"], sort=False
    ).shift()
    new_episode = prior_max_end.isna() | (ordered["start"] > prior_max_end)
    episode_id = new_episode.cumsum()
    episodes = ordered.groupby(episode_id, sort=False).agg(
        person=("person", "first"),
        start=("start", "min"),
        end=("end", "max"),
        censored_end=("end", lambda values: values[ordered.loc[values.index, "right_censored"]].max()),
    ).reset_index(drop=True)
    episodes["right_censored"] = episodes["end"].eq(episodes["censored_end"])
    episodes = episodes.drop(columns="censored_end")
    counts = reason.value_counts().rename_axis("reason").rename("records")
    return episodes, counts


def monthly_flows(episodes, first_month=FIRST_MONTH, cutoff=CUTOFF):
    """Create monthly entry/exit counts and end-of-month unique-person stock."""
    observed_end = pd.Timestamp(cutoff).normalize() + pd.Timedelta(days=1)
    cutoff_month = observed_end.to_period("M")
    last_month = cutoff_month if observed_end == cutoff_month.start_time else cutoff_month - 1
    months = pd.period_range(first_month, last_month, freq="M")
    if not len(months):
        raise ValueError("No complete months are available")

    rows = []
    previous_stock = None
    for month in months:
        start, end = month.start_time, (month + 1).start_time
        inflows = int(episodes["start"].ge(start).mul(episodes["start"].lt(end)).sum())
        outflows = int(episodes["end"].gt(start).mul(episodes["end"].le(end)).mul(
            ~episodes["right_censored"]
        ).sum())
        stock_end = int((episodes["start"].lt(end) & episodes["end"].gt(end)).sum())
        stock_start = int((episodes["start"].lt(start) & episodes["end"].gt(start)).sum()) \
            if previous_stock is None else previous_stock
        if stock_start + inflows - outflows != stock_end:
            raise ValueError(f"Person-level stock-flow identity failed for {month}")
        censored_end = int((
            episodes["start"].lt(end) & episodes["end"].gt(end) & episodes["right_censored"]
        ).sum())
        rows.append({
            "month": str(month),
            "inflows": inflows,
            "outflows": outflows,
            "stock_start": stock_start,
            "stock_end": stock_end,
            "censored_active_end": censored_end,
        })
        previous_stock = stock_end
    return pd.DataFrame(rows)


def _crps_ensemble(samples, actual):
    """Exact empirical CRPS for an equally weighted finite ensemble."""
    values = np.sort(np.asarray(samples, dtype=float))
    if not len(values) or not np.isfinite(values).all() or not np.isfinite(actual):
        raise ValueError("CRPS requires finite, nonempty samples and a finite observation")
    ranks = 2 * np.arange(1, len(values) + 1) - len(values) - 1
    pairwise_term = np.dot(ranks, values) / len(values) ** 2
    return float(np.mean(np.abs(values - actual)) - pairwise_term)


def backtest(flows, min_train=MIN_TRAIN, n_simulations=N_SIMULATIONS, seed=SEED):
    """Expanding-window one-month backtest with paired historical flow-error draws."""
    required = {"month", "inflows", "outflows", "stock_end"}
    if not required <= set(flows.columns):
        raise ValueError(f"Flow input needs columns {sorted(required)}")
    data = flows.copy()
    index = pd.PeriodIndex(data["month"], freq="M")
    if data.empty or index.has_duplicates or not index.is_monotonic_increasing:
        raise ValueError("Flow input requires unique, ordered months")
    if not index.equals(pd.period_range(index.min(), index.max(), freq="M")):
        raise ValueError("Flow input must include every calendar month")
    values = data[["inflows", "outflows", "stock_end"]].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Flow and stock values must be finite and nonnegative")
    if min_train < 13 or len(data) <= min_train or n_simulations < 100:
        raise ValueError("Backtest requires 13+ training months, a test month, and 100+ simulations")

    rng = np.random.default_rng(seed)
    entries, exits, stock = (values[:, i] for i in range(3))
    rows = []
    for stop in range(min_train, len(data)):
        # Forecast each flow from its value in the same calendar month one year earlier.
        predicted_entries = entries[stop - 12]
        predicted_exits = exits[stop - 12]
        entry_errors = entries[12:stop] - entries[:stop - 12]
        exit_errors = exits[12:stop] - exits[:stop - 12]
        sampled = rng.integers(0, len(entry_errors), size=n_simulations)
        entry_draws = np.maximum(0, predicted_entries + entry_errors[sampled])
        exit_draws = np.maximum(0, predicted_exits + exit_errors[sampled])
        stock_draws = np.maximum(0, stock[stop - 1] + entry_draws - exit_draws)

        row = {
            "month": str(index[stop]),
            "train_end": str(index[stop - 1]),
            "n_train": stop,
            "actual_inflows": entries[stop],
            "actual_outflows": exits[stop],
            "actual_stock_end": stock[stop],
            "forecast_inflows": float(np.median(entry_draws)),
            "forecast_outflows": float(np.median(exit_draws)),
            "forecast_stock_end": float(np.median(stock_draws)),
            "last_month_stock": stock[stop - 1],
            "seasonal_naive_stock": stock[stop - 12],
            "inflows_crps": _crps_ensemble(entry_draws, entries[stop]),
            "outflows_crps": _crps_ensemble(exit_draws, exits[stop]),
            "stock_crps": _crps_ensemble(stock_draws, stock[stop]),
        }
        for level in (80, 95):
            alpha = 1 - level / 100
            row[f"stock_lower{level}"] = float(np.quantile(stock_draws, alpha / 2))
            row[f"stock_upper{level}"] = float(np.quantile(stock_draws, 1 - alpha / 2))
        rows.append(row)
    return pd.DataFrame(rows)


def evaluate(predictions):
    """Summarize point accuracy and probabilistic scores for flows and stock."""
    rows = []
    targets = [
        ("inflows", "actual_inflows", "forecast_inflows"),
        ("outflows", "actual_outflows", "forecast_outflows"),
        ("stock_end", "actual_stock_end", "forecast_stock_end"),
    ]
    for target, actual_col, forecast_col in targets:
        error = predictions[forecast_col] - predictions[actual_col]
        crps_col = f"{target.replace('_end', '')}_crps"
        lower80, upper80 = (
            (predictions["stock_lower80"], predictions["stock_upper80"])
            if target == "stock_end" else (None, None)
        )
        lower95, upper95 = (
            (predictions["stock_lower95"], predictions["stock_upper95"])
            if target == "stock_end" else (None, None)
        )
        rows.append({
            "target": target,
            "method": "seasonal_flow_bootstrap",
            "n_forecasts": len(predictions),
            "mae": error.abs().mean(),
            "rmse": np.sqrt(error.pow(2).mean()),
            "mean_crps": predictions[crps_col].mean(),
            "cover80": ((predictions[actual_col] >= lower80) & (predictions[actual_col] <= upper80)).mean()
                if lower80 is not None else np.nan,
            "width80": (upper80 - lower80).mean() if upper80 is not None else np.nan,
            "cover95": ((predictions[actual_col] >= lower95) & (predictions[actual_col] <= upper95)).mean()
                if lower95 is not None else np.nan,
            "width95": (upper95 - lower95).mean() if upper95 is not None else np.nan,
        })

    for method, forecast_col in [
        ("last_month_stock", "last_month_stock"),
        ("seasonal_naive_stock", "seasonal_naive_stock"),
    ]:
        error = predictions[forecast_col] - predictions["actual_stock_end"]
        rows.append({
            "target": "stock_end",
            "method": method,
            "n_forecasts": len(predictions),
            "mae": error.abs().mean(),
            "rmse": np.sqrt(error.pow(2).mean()),
            "mean_crps": error.abs().mean(),
            "cover80": np.nan,
            "width80": np.nan,
            "cover95": np.nan,
            "width95": np.nan,
        })
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=RESULTS, help="Directory for forecast CSVs")
    args = parser.parse_args()
    raw = read_source("detention-stays", FIELDS)
    episodes, exclusions = prepare_person_episodes(raw, CUTOFF)
    flows = monthly_flows(episodes, cutoff=CUTOFF)
    predictions = backtest(flows)
    metrics = evaluate(predictions)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    exclusions.to_csv(args.output_dir / "detention_flow_exclusions.csv", header=True)
    flows.to_csv(args.output_dir / "detention_monthly_flows.csv", index=False)
    predictions.round(4).to_csv(args.output_dir / "detention_flow_backtest.csv", index=False)
    metrics.round(4).to_csv(args.output_dir / "detention_flow_metrics.csv", index=False)
    print(f"Prepared {len(episodes):,} person-level custody episodes; backtested {len(predictions)} months.")
    print(metrics.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
