"""Fail if committed results no longer match what the code produces.

The documentation tests compare the report with the committed result tables, so they cannot notice
when a code change makes those tables out of date. This check reruns the analyses that work from
committed inputs alone (the 287(g) event study and the pooled state forecast) and compares the fresh
output with the committed CSVs. Small numerical tolerances absorb platform differences in floating
point and in the mixed-model optimizer; anything larger means the results need regenerating:

    python analysis/event_study_287g.py
    python analysis/forecast_states.py
    python analysis/06_figures.py

    python analysis/tools/check_results_current.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]  # analysis/
sys.path.insert(0, str(HERE))

import event_study_287g as es  # noqa: E402
import forecast_states as fs  # noqa: E402

RESULTS = HERE / "results"
ROUNDING = 1e-4  # committed tables are rounded to 4 decimals


def compare(name, fresh, keys, rtol, atol):
    """Return a list of human-readable mismatches between fresh output and the committed CSV."""
    committed = pd.read_csv(RESULTS / name)
    fresh = fresh.reset_index(drop=True)
    problems = []
    if list(fresh.columns) != list(committed.columns):
        return [f"{name}: columns differ ({list(committed.columns)} committed, {list(fresh.columns)} fresh)"]
    merged = committed.merge(fresh, on=keys, how="outer", suffixes=("_committed", "_fresh"), indicator=True)
    if (merged["_merge"] != "both").any():
        missing = merged.loc[merged["_merge"] != "both", keys].head(5).to_dict("records")
        return [f"{name}: rows differ, for example {missing}"]
    for column in committed.columns.difference(keys):
        a, b = merged[f"{column}_committed"], merged[f"{column}_fresh"]
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            bad = ~np.isclose(a.astype(float), b.astype(float), rtol=rtol, atol=atol + ROUNDING, equal_nan=True)
        else:
            bad = a.fillna("").astype(str) != b.fillna("").astype(str)
        if bad.any():
            row = merged.loc[bad].iloc[0]
            where = {k: row[k] for k in keys}
            problems.append(f"{name}: {column} differs in {int(bad.sum())} rows, for example {where}: "
                            f"committed {row[f'{column}_committed']}, fresh {row[f'{column}_fresh']}")
    return problems


def main():
    problems = []

    panel = es.load_panel()
    agreements = pd.read_csv(es.DATA / "ice_287g_agreements.csv")
    paths, summary, cohorts = es.run(panel, agreements)
    # The bootstrap is seeded, so these should match almost exactly.
    problems += compare("event_study_287g_summary.csv", summary.round(4), ["definition", "outcome_key"],
                        rtol=1e-6, atol=1e-6)
    problems += compare("event_study_287g_paths.csv", paths.round(4), ["definition", "outcome_key", "event_time"],
                        rtol=1e-6, atol=1e-6)
    cohorts = cohorts.fillna("")
    problems += compare("event_study_287g_adoption.csv", cohorts, ["definition", "state"], rtol=0, atol=0)

    wide = fs.load_panel()
    predictions, fits = fs.backtest(wide)
    metrics = fs.evaluate(predictions)
    # The mixed-model optimizer can land in slightly different places on different machines.
    problems += compare("state_forecast_metrics.csv", metrics.round(4), ["model", "period"], rtol=1e-3, atol=1e-3)
    problems += compare("state_forecast_backtest.csv", predictions.round(4), ["month", "state", "model"],
                        rtol=1e-3, atol=1e-2)

    if problems:
        print("Committed results are out of date with the code:")
        for problem in problems:
            print(f"  - {problem}")
        print("Regenerate them (see this file's docstring), check the documentation, and commit.")
        return 1
    print("Committed event-study and state-forecast results match the code.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
