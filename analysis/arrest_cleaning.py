"""Summarize and chart the published arrest-record cleaning flow."""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from lib.arrest_common import ARREST_END, ARREST_START, load_arrests

REPO = Path(__file__).resolve().parents[1]
INPUT_COLUMNS = ["apprehension_date", "duplicate_drop_row"]
OUTPUT = REPO / "analysis" / "results" / "arrest_cleaning_flow.csv"
FIGURE = REPO / "analysis" / "figures" / "arrest_cleaning_flow.png"


def cleaning_flow(data):
    duplicate = data["duplicate_drop_row"].fillna(False).astype(bool)
    deduplicated = data.loc[~duplicate]
    dates = pd.to_datetime(deduplicated["apprehension_date"], errors="coerce")
    valid_date = dates.notna()
    in_window = dates.ge(ARREST_START) & dates.lt(ARREST_END)
    missing_or_invalid = int((~valid_date).sum())
    outside_window = int((valid_date & ~in_window).sum())
    analysis_rows = int(in_window.sum())
    raw_rows = len(data)
    duplicate_rows = int(duplicate.sum())
    if raw_rows != duplicate_rows + missing_or_invalid + outside_window + analysis_rows:
        raise ValueError("Cleaning-flow counts do not reconcile to the raw row count")
    return pd.DataFrame([
        ("Raw export", raw_rows, "total"),
        ("Duplicate-flagged rows", duplicate_rows, "excluded"),
        ("Missing or invalid dates", missing_or_invalid, "excluded"),
        ("Outside analysis window", outside_window, "excluded"),
        ("Analysis cohort", analysis_rows, "final"),
    ], columns=["stage", "rows", "kind"])


def plot_cleaning_flow(flow, path):
    raw = int(flow.loc[flow.stage == "Raw export", "rows"].iloc[0])
    exclusions = flow.loc[flow.kind == "excluded", "rows"].astype(int).tolist()
    final = int(flow.loc[flow.stage == "Analysis cohort", "rows"].iloc[0])
    baseline = max(0, (final // 10_000 - 1) * 10_000)

    def format_exclusion(count):
        return f"−{count:,}" if count else "0"

    labels = [
        "Raw export",
        f"Duplicate flags\n{format_exclusion(exclusions[0])}",
        f"Missing/invalid dates\n{format_exclusion(exclusions[1])}",
        f"Outside window\n{format_exclusion(exclusions[2])}",
        "Analysis cohort",
    ]
    colors = ["#34495e", "#d97706", "#d97706", "#d97706", "#16794b"]

    fig, ax = plt.subplots(figsize=(11, 5))
    level = raw
    for index, (label, color) in enumerate(zip(labels, colors)):
        if index in (0, len(labels) - 1):
            value = raw if index == 0 else final
            height = value - baseline
            bottom = baseline
        else:
            value = exclusions[index - 1]
            height = value
            bottom = level - value
        ax.bar(index, height, bottom=bottom, color=color, width=0.68)
        if index in (0, len(labels) - 1):
            ax.text(index, height, f"{value:,}", ha="center", va="bottom", fontweight="bold")
        if index > 0 and index < len(labels) - 1:
            level = bottom
        if index < len(labels) - 1:
            ax.plot([index + 0.34, index + 0.66], [level, level], color="#777777", linewidth=1)

    ax.set_xticks(range(len(labels)), labels)
    ax.set_ylabel("Arrest records")
    ax.set_title("From raw arrest rows to the analysis cohort")
    upper = raw + max(5_000, (raw - baseline) * 0.12)
    ax.set_ylim(baseline, upper)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f"{value:,.0f}"))
    ax.text(
        0.01, 0.98,
        f"Window: [{ARREST_START.date()}, {ARREST_END.date()}); y-axis starts at {baseline:,}, not zero.",
        transform=ax.transAxes, ha="left", va="top", fontsize=9,
    )
    if baseline:
        ax.spines["left"].set_bounds(baseline, upper)
    ax.spines[["top", "right"]].set_visible(False)
    fig.subplots_adjust(left=0.1, right=0.98, bottom=0.22, top=0.88)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Optional original arrests CSV; otherwise use the standard loader")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--figure", type=Path, default=FIGURE)
    args = parser.parse_args()
    if args.source:
        data = pd.read_csv(args.source, usecols=INPUT_COLUMNS, encoding="latin-1", low_memory=False)
    else:
        data = load_arrests(INPUT_COLUMNS)
    flow = cleaning_flow(data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    flow.to_csv(args.output, index=False)
    plot_cleaning_flow(flow, args.figure)
    print(f"Raw rows: {len(data):,}; analysis cohort: {int(flow.iloc[-1].rows):,}")


if __name__ == "__main__":
    main()
