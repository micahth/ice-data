"""Kaplan-Meier curves of recorded detention-stay length by admission period."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from lib.data_common import read_source

COHORT_START = pd.Timestamp("2023-01-01")
OPEN_RECORDS_FROM = pd.Timestamp("2025-01-01")
END = pd.Timestamp("2026-03-12")
FIELDS = ["stay_ID", "unique_identifier", "stay_book_in_date_time", "stay_book_out_date_time"]
PERIODS = {
    "2023": (pd.Timestamp("2023-01-01"), pd.Timestamp("2024-01-01")),
    "2024": (pd.Timestamp("2024-01-01"), pd.Timestamp("2025-01-01")),
    "2025": (pd.Timestamp("2025-01-01"), pd.Timestamp("2026-01-01")),
    "2026 to Mar 11": (pd.Timestamp("2026-01-01"), END),
}
BASELINE = "2024"
HELD_AT = (30, 60, 90)
# 60 days is the longest horizon that every period, including partial 2026, can reach.
RMST_HORIZON = 60
CURVE_DAYS = 365
Z = stats.norm.ppf(0.975)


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

    def exclude(mask, label):
        reason.loc[reason.eq("included") & mask] = label

    exclude(start.isna(), "missing_or_invalid_start")
    exclude((start < COHORT_START) | (start >= END), "outside_cohort")
    exclude((data["stay_book_out_date_time"].notna() & end.isna()) | (end < start), "invalid_end")
    exclude(data["unique_identifier"].isna(), "missing_person_id")
    # Same rule as primary ADP: an open record from before 2025 is more likely a
    # missing book-out than a stay that has lasted years.
    exclude(end.isna() & (start < OPEN_RECORDS_FROM), "open_record_before_2025")

    included = reason.eq("included")
    observed_end = end[included]
    censor_at = observed_end.fillna(END).clip(upper=END)
    cohort = pd.DataFrame({
        "person": data.loc[included, "unique_identifier"].astype(str),
        "admitted": start[included],
        "days": (censor_at - start[included]).dt.total_seconds() / 86400,
        "event": (observed_end.notna() & (observed_end < END)).astype(int),
        "unknown_end": observed_end.isna(),
    }).reset_index(drop=True)
    cohort["period"] = assign_period(cohort["admitted"])
    return cohort, reason.value_counts().rename_axis("reason").rename("records")


def assign_period(admitted: pd.Series) -> pd.Series:
    period = pd.Series(pd.NA, index=admitted.index, dtype="object")
    for label, (first, stop) in PERIODS.items():
        period.loc[(admitted >= first) & (admitted < stop)] = label
    return period


def kaplan_meier(days, event) -> pd.DataFrame:
    """Product-limit estimate with Greenwood variance at each distinct exit time."""
    days = np.asarray(days, dtype=float)
    event = np.asarray(event, dtype=int)
    if len(days) == 0 or event.sum() == 0:
        raise ValueError("Kaplan-Meier requires at least one observed exit")
    times, index = np.unique(days, return_inverse=True)
    exits = np.bincount(index, weights=event).astype(int)
    leaving = np.bincount(index)
    at_risk = len(days) - np.concatenate([[0], np.cumsum(leaving)[:-1]])
    keep = exits > 0
    times, exits, at_risk = times[keep], exits[keep], at_risk[keep]
    survival = np.cumprod(1 - exits / at_risk)
    with np.errstate(divide="ignore", invalid="ignore"):
        increments = np.where(at_risk > exits, exits / (at_risk * (at_risk - exits)), np.nan)
    greenwood = np.cumsum(increments)
    return pd.DataFrame({
        "days": times, "at_risk": at_risk, "exits": exits, "survival": survival,
        "standard_error": survival * np.sqrt(greenwood), "greenwood": greenwood,
        "max_followup": days.max(),
    })


def _loglog_band(survival, greenwood):
    """Pointwise 95% band on the log(-log) scale, which stays inside (0, 1)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        log_s = np.log(survival)
        width = Z * np.sqrt(greenwood) / np.abs(log_s)
        low = np.power(survival, np.exp(width))
        high = np.power(survival, np.exp(-width))
    return np.where(np.isfinite(low), low, np.nan), np.where(np.isfinite(high), high, np.nan)


def survival_at(curve: pd.DataFrame, day: float) -> dict:
    """S(day) with its band; missing when follow-up does not reach `day`."""
    if curve["max_followup"].iloc[0] < day:
        return {"estimate": np.nan, "standard_error": np.nan, "ci_low": np.nan, "ci_high": np.nan}
    before = curve.loc[curve["days"] <= day]
    if before.empty:
        return {"estimate": 1.0, "standard_error": 0.0, "ci_low": 1.0, "ci_high": 1.0}
    row = before.iloc[-1]
    low, high = _loglog_band(np.array([row.survival]), np.array([row.greenwood]))
    return {"estimate": row.survival, "standard_error": row.standard_error, "ci_low": low[0], "ci_high": high[0]}


def median_days(curve: pd.DataFrame) -> dict:
    """Median and its interval: days where the pointwise band crosses 0.5."""
    low, high = _loglog_band(curve["survival"].to_numpy(), curve["greenwood"].to_numpy())

    def first_below(values):
        crossed = np.flatnonzero(values <= 0.5)
        return curve["days"].iloc[crossed[0]] if len(crossed) else np.nan

    return {"median": first_below(curve["survival"].to_numpy()),
            "ci_low": first_below(low), "ci_high": first_below(high)}


def restricted_mean(curve: pd.DataFrame, horizon: float) -> dict:
    """Mean days held within the first `horizon` days, with Greenwood SE."""
    if curve["max_followup"].iloc[0] < horizon:
        return {"estimate": np.nan, "standard_error": np.nan}
    inside = curve.loc[curve["days"] <= horizon]
    steps = np.concatenate([[0.0], inside["days"].to_numpy(), [horizon]])
    levels = np.concatenate([[1.0], inside["survival"].to_numpy()])
    areas = np.diff(steps) * levels
    estimate = areas.sum()
    # Area under the curve after each exit time, as in the Greenwood variance for the RMST.
    after = areas[::-1].cumsum()[::-1][1:]
    exits = inside["exits"].to_numpy()
    at_risk = inside["at_risk"].to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        terms = np.where(at_risk > exits, after ** 2 * exits / (at_risk * (at_risk - exits)), 0.0)
    return {"estimate": estimate, "standard_error": float(np.sqrt(terms.sum()))}


def summarize_period(label: str, group: pd.DataFrame) -> dict:
    curve = kaplan_meier(group["days"], group["event"])
    median = median_days(curve)
    rmst = restricted_mean(curve, RMST_HORIZON)
    row = {
        "period": label, "stays": len(group), "people": group["person"].nunique(),
        "exits": int(group["event"].sum()), "censored": int(len(group) - group["event"].sum()),
        "max_followup_days": curve["max_followup"].iloc[0],
        "median_days": median["median"], "median_ci_low": median["ci_low"], "median_ci_high": median["ci_high"],
    }
    for day in HELD_AT:
        held = survival_at(curve, day)
        row |= {f"held_{day}": held["estimate"], f"held_{day}_se": held["standard_error"],
                f"held_{day}_ci_low": held["ci_low"], f"held_{day}_ci_high": held["ci_high"]}
    row |= {f"rmst_{RMST_HORIZON}": rmst["estimate"], f"rmst_{RMST_HORIZON}_se": rmst["standard_error"]}
    return row


def period_summary(cohort: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([summarize_period(label, cohort.loc[cohort["period"] == label])
                         for label in PERIODS if (cohort["period"] == label).any()])


def differences_from_baseline(summary: pd.DataFrame) -> pd.DataFrame:
    """Effect sizes against 2024; intervals treat periods as independent samples."""
    base = summary.set_index("period").loc[BASELINE]
    rows = []
    for _, row in summary.loc[summary["period"] != BASELINE].iterrows():
        out = {"period": row["period"], "baseline": BASELINE,
               "median_days_difference": row["median_days"] - base["median_days"]}
        for day in HELD_AT:
            diff = row[f"held_{day}"] - base[f"held_{day}"]
            half = Z * np.hypot(row[f"held_{day}_se"], base[f"held_{day}_se"])
            out |= {f"held_{day}_pp": 100 * diff, f"held_{day}_pp_ci_low": 100 * (diff - half),
                    f"held_{day}_pp_ci_high": 100 * (diff + half)}
        key = f"rmst_{RMST_HORIZON}"
        diff = row[key] - base[key]
        half = Z * np.hypot(row[f"{key}_se"], base[f"{key}_se"])
        out |= {f"{key}_days": diff, f"{key}_days_ci_low": diff - half, f"{key}_days_ci_high": diff + half}
        rows.append(out)
    return pd.DataFrame(rows)


def daily_curves(cohort: pd.DataFrame, horizon: int = CURVE_DAYS) -> pd.DataFrame:
    """Curves on a whole-day grid, each stopping at its period's longest follow-up."""
    frames = []
    for label in PERIODS:
        group = cohort.loc[cohort["period"] == label]
        if group.empty:
            continue
        curve = kaplan_meier(group["days"], group["event"])
        grid = np.arange(0, min(horizon, int(curve["max_followup"].iloc[0])) + 1)
        position = np.searchsorted(curve["days"].to_numpy(), grid, side="right") - 1
        survival = np.where(position >= 0, curve["survival"].to_numpy()[np.maximum(position, 0)], 1.0)
        greenwood = np.where(position >= 0, curve["greenwood"].to_numpy()[np.maximum(position, 0)], 0.0)
        low, high = _loglog_band(survival, greenwood)
        at_risk = len(group) - np.searchsorted(np.sort(group["days"].to_numpy()), grid, side="left")
        frames.append(pd.DataFrame({
            "period": label, "day": grid, "survival": survival,
            "ci_low": np.where(position >= 0, low, 1.0), "ci_high": np.where(position >= 0, high, 1.0),
            "at_risk": at_risk,
        }))
    return pd.concat(frames, ignore_index=True)


def censoring_sensitivity(cohort: pd.DataFrame) -> pd.DataFrame:
    """Re-estimate with every unknown end counted as an exit at the cutoff."""
    alternative = cohort.copy()
    alternative.loc[alternative["unknown_end"], "event"] = 1
    columns = ["period", "stays", "exits", "median_days", "held_30", "held_60", "held_90", f"rmst_{RMST_HORIZON}"]
    primary = period_summary(cohort)[columns].assign(assumption="unknown_ends_censored_at_cutoff")
    extreme = period_summary(alternative)[columns].assign(assumption="unknown_ends_treated_as_exits_at_cutoff")
    return pd.concat([primary, extreme], ignore_index=True)[["assumption", *columns]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory for aggregate output CSVs")
    args = parser.parse_args()
    cohort, counts = prepare_cohort(read_source("detention-stays", FIELDS))
    summary = period_summary(cohort)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    counts.to_csv(args.output_dir / "cohort_counts.csv", header=True)
    summary.to_csv(args.output_dir / "period_summary.csv", index=False)
    differences_from_baseline(summary).to_csv(args.output_dir / "period_differences.csv", index=False)
    daily_curves(cohort).to_csv(args.output_dir / "kaplan_meier_by_period.csv", index=False)
    censoring_sensitivity(cohort).to_csv(args.output_dir / "censoring_sensitivity.csv", index=False)
    print(summary[["period", "stays", "exits", "median_days", "held_30", "held_90", f"rmst_{RMST_HORIZON}"]]
          .round(3).to_string(index=False))


if __name__ == "__main__":
    main()
