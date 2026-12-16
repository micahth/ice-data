from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from lib.figure_common import forecast_scorecard, plot_calendar_month_arrests

REPO = Path(__file__).resolve().parents[1]


def test_calendar_chart_distinguishes_years_and_places_legend_above_axes(tmp_path, monkeypatch):
    monthly = pd.DataFrame({
        "month": ["2023-01", "2024-01", "2025-01", "2026-01"],
        "arrests": [100, 150, 200, 300],
        "days_observed": [31] * 4,
        "partial_month": [False] * 4,
    })
    monkeypatch.setattr(plt, "close", lambda fig: None)
    plot_calendar_month_arrests(monthly, tmp_path / "chart.png")
    fig = plt.gcf()
    ax = fig.axes[0]
    assert len({(line.get_color(), line.get_linestyle()) for line in ax.lines}) == 4
    fig.canvas.draw()
    assert ax.get_legend().get_window_extent().y0 >= ax.get_window_extent().y1


def test_forecast_scorecard_is_relative_to_each_exercises_own_baseline():
    results = REPO / "analysis/results"
    table = forecast_scorecard(pd.read_csv(results / "arrest_forecast_metrics.csv"),
                               pd.read_csv(results / "adp_forecast_metrics.csv"),
                               pd.read_csv(results / "detention_flow_metrics.csv"))
    arrests = pd.read_csv(results / "arrest_forecast_metrics.csv").set_index("model").mae
    row = table.loc[(table.exercise == "Monthly arrests") & (table.model == "Log-AR(1)")].iloc[0]
    assert row.pct_of_last_month == 100 * arrests["log_ar1"] / arrests["last_month"]
    assert "last_month" not in set(table.model)
    assert "Log-AR(1) + month effects" not in set(
        table.loc[table.exercise == "Record-level detention population", "model"])
    published = table.loc[table.exercise == "Published detention population"]
    assert (published.pct_of_last_month > 100).all()
