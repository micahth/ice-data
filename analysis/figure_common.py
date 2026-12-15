"""Consistent chart styling and the deduplicated monthly arrest figure."""
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter
import pandas as pd

OLD_COLOR, NEW_COLOR = "#476a89", "#bc5a36"
# Checked for color-vision-deficiency separation; the partial year is also dashed.
YEAR_STYLES = [("#257de0", "-"), ("#00b894", "-"),
               ("#f47230", "-"), ("#6a4ce2", "--")]
NOTE_COLOR = "#555555"


def set_style():
    plt.rcParams.update({
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "axes.titlesize": 12,
        "axes.labelsize": 10, "font.size": 10, "figure.facecolor": "white",
        "axes.grid": True, "grid.alpha": 0.2, "axes.axisbelow": True,
    })


def plot_monthly_arrests(monthly, path):
    set_style()
    dates = pd.to_datetime(monthly.month)
    complete = ~monthly.partial_month
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(dates[complete], monthly.loc[complete, "arrests"], color=OLD_COLOR, linewidth=2)
    ax.scatter(dates[~complete], monthly.loc[~complete, "arrests"], facecolors="none",
               edgecolors=NEW_COLOR, label="Partial March 2026 (10 days)", zorder=3)
    ax.axvline(pd.Timestamp("2025-01-01"), color=NEW_COLOR, linestyle="--", linewidth=1,
               label="Calendar-year comparison split")
    peak = monthly.loc[complete].arrests.idxmax()
    ax.annotate(f"{monthly.loc[peak, 'arrests']:,}\n{dates.loc[peak]:%b %Y}",
                (dates.loc[peak], monthly.loc[peak, "arrests"]), xytext=(-65, -5),
                textcoords="offset points", ha="right", color=NEW_COLOR)
    ax.set(title="Monthly ICE arrests reached nearly 40,000 in December 2025",
           ylabel="Arrest records (duplicates excluded)", xlabel="")
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    fig.text(0.01, 0.01, "Source: Deportation Data Project, July 24, 2026 exports. Apprehension location, not residence.",
             fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_calendar_month_arrests(monthly, path):
    set_style()
    dates = pd.to_datetime(monthly.month)
    daily = monthly.arrests / monthly.days_observed
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for index, year in enumerate(sorted(dates.dt.year.unique())):
        mask = dates.dt.year == year
        partial_months = dates[mask & monthly.partial_month]
        label = f"{year} ({partial_months.iloc[-1]:%b} partial)" if not partial_months.empty else str(year)
        ax.plot(dates[mask].dt.month, daily[mask], marker="o", linewidth=2,
                color=YEAR_STYLES[index % len(YEAR_STYLES)][0],
                linestyle=YEAR_STYLES[index % len(YEAR_STYLES)][1],
                label=label)
    ax.set(ylabel="Arrest records per observed day", xlabel="Calendar month")
    ax.set_title("Monthly arrest pace by calendar month", pad=35)
    ax.set_xticks(range(1, 13), ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), frameon=False, ncol=4)
    partial = monthly.loc[monthly.partial_month]
    note = "Monthly rates account for days observed."
    if not partial.empty:
        month = pd.Period(partial.iloc[-1].month, freq="M")
        note += f" {month.strftime('%B %Y')} covers {int(partial.iloc[-1].days_observed)} days."
    fig.text(0.01, 0.01, note, fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_monthly_adp_forecast(published, records, predictions, path):
    """Published and record-level ADP with last-month and ETS backtest forecasts and 80% intervals."""
    set_style()
    fig, ax = plt.subplots(figsize=(11, 5))
    pub_dates = pd.to_datetime(published.month)
    partial = pub_dates == pub_dates.max()
    ax.plot(pub_dates[~partial], published.loc[~partial, "adp"], color=OLD_COLOR, linewidth=2,
            label="Published ADP (ICE statistics via DDP)")
    ax.scatter(pub_dates[partial], published.loc[partial, "adp"], facecolors="none", edgecolors=NEW_COLOR,
               zorder=3, label="Partial July 2026 (file pulled July 11)")
    rec = records[records.burn_in_ok & ~records.partial_month]
    ax.plot(pd.to_datetime(rec.month), rec.adp, color="#2a7f62", linewidth=1.6, label="Record-level ADP (transfer-safe)")
    pub = predictions[predictions.source == "published"]
    last = pub[pub.model == "last_month"]
    ets = pub[pub.model == "ets_damped"]
    ax.plot(pd.to_datetime(last.month), last.forecast, color="#888888", linestyle=":", linewidth=1.5,
            label="Last-month forecast")
    ax.plot(pd.to_datetime(ets.month), ets.forecast, color=NEW_COLOR, linestyle="--", linewidth=1.5,
            label="Damped-trend ETS forecast")
    bands = last.dropna(subset=["lower80"])
    ax.fill_between(pd.to_datetime(bands.month), bands.lower80, bands.upper80, color="#888888", alpha=0.2,
                    label="80% interval (last-month)")
    ax.axvspan(pd.Timestamp("2020-03-01"), pd.Timestamp("2021-12-31"), color="#cccccc", alpha=0.25)
    ax.axvspan(pd.Timestamp("2025-01-01"), pub_dates.max(), color=NEW_COLOR, alpha=0.06)
    ax.set(title="Average daily ICE detention population: one-month-ahead backtest",
           ylabel="Average daily population (ADP)", xlabel="")
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.legend(loc="upper left", frameon=False, fontsize=8)
    fig.text(0.01, 0.01, "Sources: ICE detention-management statistics and detention stints via Deportation Data "
             "Project. Shading: 2020-03 to 2021-12 and 2025 onward. Series differ in level and are not combined.",
             fontsize=7.5, color="#555555")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)

def plot_stay_survival(curves, path, horizon=180, compare=("2024", "2025"), compare_day=90):
    """Share of detention stays still open, by admission period."""
    set_style()
    fig, ax = plt.subplots(figsize=(9, 4.8))
    periods = list(dict.fromkeys(curves.period))
    colors = {}
    for index, period in enumerate(periods):
        color, style = YEAR_STYLES[index % len(YEAR_STYLES)]
        colors[period] = color
        curve = curves.loc[(curves.period == period) & (curves.day <= horizon)]
        ax.plot(curve.day, 100 * curve.survival, color=color, linestyle=style, linewidth=2, label=period)
    for offset, period in zip((-24, 10), compare):
        value = 100 * curves.loc[(curves.period == period) & (curves.day == compare_day), "survival"].iloc[0]
        ax.plot(compare_day, value, "o", markersize=7, color=colors[period], markeredgecolor="white", zorder=4)
        ax.annotate(f"{period}: {value:.1f}%", (compare_day, value), xytext=(8, offset),
                    textcoords="offset points", fontsize=9, color="#191919")
    ax.axvline(compare_day, color="#999999", linewidth=0.8, alpha=0.6, zorder=0)
    ax.set(xlim=(0, horizon), ylim=(0, 100), xlabel="Days since stay began", ylabel="Stays still open (%)")
    ax.set_xticks([0, 30, 60, 90, 120, 150, 180])
    ax.set_title("Half of stays end within four weeks; more 2025 stays ran past two months", loc="left")
    ax.legend(title="Admitted in", frameon=False, loc="upper right")
    fig.text(0.01, 0.01, "Kaplan-Meier estimates. Stays open on March 11, 2026 are censored; 2026 admissions have "
             "about 70 days of follow-up at most.\n95% intervals are narrower than the lines. Source: Deportation Data "
             "Project stay records, July 24, 2026 export.", fontsize=7.5, color=NOTE_COLOR)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


MODEL_LABELS = {
    "log_ar1": "Log-AR(1)", "log_ar1_seasonal": "Log-AR(1) + month effects", "ets_damped": "Damped-trend ETS",
    "log_ar1_arrests": "Log-AR(1) + arrests", "seasonal_naive_drift": "Same month last year + drift",
    "seasonal_naive": "Same month last year", "seasonal_flow_bootstrap": "Entries/exits flow model",
    "hierarchical_ar": "Pooled state model (pre-specified)",
    "hierarchical_ar_diff": "Pooled state model in changes (follow-up)",
}


def forecast_scorecard(arrest_metrics, adp_metrics, flow_metrics, min_forecasts=8, state_metrics=None):
    """Each model's full-sample MAE as a percentage of the last-month forecast's MAE.

    The optional state block uses mean absolute log error across the 50 states instead of MAE, so that
    every state counts equally; it is still expressed relative to each state's own last month.
    """
    blocks = [("Monthly arrests", arrest_metrics.set_index("model").mae)]
    if state_metrics is not None:
        full = state_metrics.loc[state_metrics.period == "full"].set_index("model")
        blocks.append(("Arrests in each of 50 states", full.state_mean_abs_log_error))
    for source, label in [("published", "Published detention population"),
                          ("records", "Record-level detention population")]:
        rows = adp_metrics.loc[(adp_metrics.source == source) & (adp_metrics.period == "full")
                               & (adp_metrics.n_forecasts >= min_forecasts)]
        blocks.append((label, rows.set_index("model").mae))
    stock = flow_metrics.loc[flow_metrics.target == "stock_end"].set_index("method").mae
    blocks.append(("Month-end detained people", stock.rename(
        {"last_month_stock": "last_month", "seasonal_naive_stock": "seasonal_naive"})))
    rows = []
    for exercise, mae in blocks:
        baseline = mae.get("last_month")
        if baseline is None:
            raise ValueError(f"{exercise} has no last-month baseline")
        for model, value in mae.drop("last_month", errors="ignore").items():
            rows.append({"exercise": exercise, "model": MODEL_LABELS.get(model, model),
                         "pct_of_last_month": 100 * value / baseline})
    table = pd.DataFrame(rows)
    order = list(dict.fromkeys(table.exercise))
    table["exercise"] = pd.Categorical(table.exercise, order, ordered=True)
    return table.sort_values(["exercise", "pct_of_last_month"]).reset_index(drop=True)


def plot_forecast_scorecard(table, path, clip=180):
    set_style()
    fig, ax = plt.subplots(figsize=(9, 0.3 * len(table) + 2.4))
    y, ticks, labels, y_position = [], [], [], 0
    for exercise, group in table.groupby("exercise", observed=True, sort=False):
        ax.text(-0.02, y_position, exercise, transform=ax.get_yaxis_transform(), ha="right", va="center",
                fontweight="bold", fontsize=9)
        y_position -= 1
        for _, row in group.iterrows():
            y.append(y_position)
            ticks.append(y_position)
            labels.append(row.model)
            y_position -= 1
        y_position -= 0.4
    values = table.pct_of_last_month.to_numpy()
    shown = values.clip(max=clip)
    better = values < 100
    ax.scatter(shown[~better], [v for v, b in zip(y, better) if not b], s=60, color="#6b6b6b", zorder=3,
               edgecolors="white", linewidths=1.5)
    ax.scatter(shown[better], [v for v, b in zip(y, better) if b], s=60, color="#257de0", zorder=3,
               edgecolors="white", linewidths=1.5)
    for value, display, position in zip(values, shown, y):
        text = f"{value:.0f}%" + (" →" if value > clip else "")
        ax.annotate(text, (display, position), xytext=(-8 if value > clip else 8, 0), textcoords="offset points",
                    va="center", ha="right" if value > clip else "left", fontsize=8.5, color="#191919")
    ax.axvline(100, color="#191919", linewidth=1.2)
    ax.text(100, 1.0, " Last-month forecast = 100%", transform=ax.get_xaxis_transform(), va="bottom", fontsize=8.5)
    ax.set_yticks(ticks, labels, fontsize=9)
    ax.set_xlim(60, clip + 5)
    ax.set_ylim(min(y) - 0.8, 0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Mean absolute error as % of the last-month forecast's (lower is better)")
    fig.suptitle("No model reliably beat “next month equals this month”", x=0.01, ha="left",
                 fontweight="bold", fontsize=12)
    fig.text(0.01, 0.01, "Expanding-window one-month-ahead backtests. Arrests: 14 months (Jan 2025-Feb 2026). "
             "States: 1,200 forecasts over 24 months (Mar 2024-Feb 2026), log error.\n"
             "Published population: 57 months (Oct 2021-Jun 2026). Record-level series: 14 months. "
             "Arrows mark values past the axis.\nThe one lower error (blue) is within the noise of 14 forecasts.",
             fontsize=7.5, color=NOTE_COLOR)
    fig.tight_layout(rect=(0, 0.085, 1, 0.97))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_event_study(paths, summary, path, definition="first_agreement"):
    """Small multiples: each outcome's path around a state's first 2025 287(g) Task Force agreement."""
    set_style()
    rows = summary.loc[summary.definition == definition].set_index("outcome_key")
    keys = list(rows.index)
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.6), sharex=True)
    for ax, key in zip(axes.flat, keys):
        p = paths.loc[(paths.outcome_key == key) & (paths.definition == definition)].sort_values("event_time")
        ax.fill_between(p.event_time, p.ci_low, p.ci_high, color=OLD_COLOR, alpha=0.18, linewidth=0)
        ax.plot(p.event_time, p.estimate, color=OLD_COLOR, linewidth=2)
        ax.scatter(p.event_time, p.estimate, s=16, color=OLD_COLOR, zorder=3, edgecolors="white", linewidths=1)
        ax.axhline(0, color="#191919", linewidth=0.9)
        ax.axvline(-0.5, color=NOTE_COLOR, linewidth=0.9, linestyle="--")
        r = rows.loc[key]
        ax.set_title(r.outcome, loc="left", fontsize=10.5)
        ax.text(0.99, 0.04, f"Months 0-6 average: {r.post_avg_0_6:+.2f} [{r.post_ci_low:.2f}, {r.post_ci_high:.2f}]"
                f"\nPre-trend test p = {r.pretrend_p:.2f}", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=8, color="#191919")
    for ax in axes[1]:
        ax.set_xlabel("Months since the state's first 2025 Task Force agreement")
    fig.suptitle("Adopting 287(g) task forces was not followed by detectable changes in arrests, jobs or crime",
                 x=0.01, ha="left", fontweight="bold", fontsize=12)
    fig.text(0.01, 0.01, "Each point: change since the month before adoption in 36 adopting states, minus the same "
             "change in 14 states with no agreement (cohort-weighted).\nShaded: 95% bootstrap intervals, resampling "
             "states. Agreements: Deportation Data Project 287(g) dataset. Arrests: apprehension state.",
             fontsize=7.5, color=NOTE_COLOR)
    fig.tight_layout(rect=(0, 0.06, 1, 0.96))
    fig.savefig(path, dpi=160)
    plt.close(fig)
