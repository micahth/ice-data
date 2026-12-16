import re
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]


def report_and_methods():
    """The report keeps headline numbers; supporting tables and caveats live in docs/methods.md."""
    return (REPO / "final_report.md").read_text() + "\n" + (REPO / "docs/methods.md").read_text()


def test_local_report_links_exist():
    documents = [REPO / "README.md", REPO / "final_report.md", *REPO.glob("analysis/*.md"), *REPO.glob("docs/*.md")]
    for document in documents:
        for link in re.findall(r"\]\(([^)]+)\)", document.read_text()):
            if "://" not in link and not link.startswith("#"):
                target = document.parent / unquote(link.split("#")[0])
                assert target.exists(), f"{document.name}: {link}"


def test_report_headline_and_intervals_match_generated_tables():
    report = (REPO / "final_report.md").read_text()
    summary = pd.read_csv(REPO / "analysis/results/arrest_summary.csv").set_index("era")
    for _, row in summary.iterrows():
        assert f"{int(row.arrests):,}" in report
        assert f"{row.arrests_per_day:.1f}" in report
    counts = pd.read_csv(REPO / "analysis/results/arrest_criminality.csv").set_index("era")
    for era in ("old", "new"):
        rate = counts.loc[era, "1 Convicted Criminal"] / summary.loc[era, "days"]
        assert f"{rate:.1f}" in report
    monthly = pd.read_csv(REPO / "analysis/results/monthly_arrests.csv")
    assert f"{monthly.loc[~monthly.partial_month, 'arrests'].max():,}" in report
    reg = pd.read_csv(REPO / "analysis/results/arrest_regressions.csv")
    report = report_and_methods()
    for _, row in reg[(reg.era == "New") & (reg.term == "arr_rate10") &
                      reg.spec.isin(["M0 + lagged outcome", "M2 + controls"])].iterrows():
        interval = f"[{row.ci_low:.3f}, {row.ci_high:.3f}]".replace("-", "−")
        assert interval in report
    primary = reg.loc[reg.inference_family == "primary"]
    assert len(primary) == 4
    assert "Across the four primary arrest-rate tests" in report
    assert (primary.q_bh >= 0.1).all()
    assert reg.loc[reg.inference_family == "sensitivity", "q_bh"].isna().all()
    all_exposure = reg.loc[reg.q_bh_all_exposure.notna()]
    assert (all_exposure.q_bh_all_exposure >= 0.1).all()
    assert f"all {len(all_exposure)} arrest exposure coefficients" in report
    assert f"{all_exposure.q_bh_all_exposure.min():.2f}".lstrip("0") in report
    methods = (REPO / "docs/reproduction.md").read_text()
    mde = pd.read_csv(REPO / "analysis/results/arrest_mde.csv")
    for value in mde.mde_across_iqr:
        assert f"{value:.2f}" in methods


def test_lagged_arrest_report_matches_generated_table():
    report = report_and_methods()
    results = pd.read_csv(REPO / "analysis/results/arrest_lag_regressions.csv")
    selected = results[(results.outcome_year == 2025) & (results.spec == "Lagged outcome")]
    assert len(selected) == 4
    for row in selected.itertuples():
        value = f"{row.coef:.3f} [{row.ci_low:.3f}, {row.ci_high:.3f}]".replace("-", "−")
        assert value in report


def test_annual_headline_matches_monthly_series():
    monthly = pd.read_csv(REPO / "analysis/results/monthly_arrests.csv")
    annual = monthly.assign(year=monthly.month.str[:4]).groupby("year")[["arrests", "days_observed"]].sum()
    report = (REPO / "final_report.md").read_text()
    for year, row in annual.iterrows():
        assert f"{int(row.arrests):,}" in report
        assert f"{row.arrests / row.days_observed:,.1f}" in report
    readme = (REPO / "README.md").read_text()
    for year in ("2024", "2025"):
        assert f"{int(annual.loc[year, 'arrests']):,}" in readme


def test_cleaning_flow_figure_counts_match_documented_cohort():
    flow = pd.read_csv(REPO / "analysis/results/arrest_cleaning_flow.csv")
    counts = flow.set_index("stage").rows
    report = (REPO / "final_report.md").read_text()
    assert counts["Raw export"] == 713_464
    assert counts["Duplicate-flagged rows"] == 8_178
    assert counts["Missing or invalid dates"] == 0
    assert counts["Outside analysis window"] == 48_367
    assert counts["Analysis cohort"] == 656_919
    assert counts["Raw export"] == counts.iloc[1:].sum()
    assert "arrest_cleaning_flow.png" in report
    assert f"{int(counts['Analysis cohort']):,}" in report


def test_headline_consistently_leads_with_annual_arrest_comparison():
    monthly = pd.read_csv(REPO / "analysis/results/monthly_arrests.csv")
    annual = monthly.groupby(monthly.month.str[:4]).arrests.sum()
    ratio = annual["2025"] / annual["2024"]
    assert 2.5 <= ratio < 3
    headline = (f"**Recorded arrests nearly tripled, from {annual['2024']:,} in 2024 "
                f"to {annual['2025']:,} in 2025.**")
    readme_finding = (f"**Arrests nearly tripled.** Recorded arrests rose from {annual['2024']:,} in 2024 "
                      f"to {annual['2025']:,} in 2025")
    for path, expected in [("README.md", (headline, readme_finding)), ("final_report.md", (headline,))]:
        text = (REPO / path).read_text()
        assert any(value in text[:600] for value in expected), path


def test_facility_counts_are_supported_by_activity_table():
    changes = pd.read_csv(REPO / "analysis/results/facility_changes.csv")
    first_observed = changes.loc[(changes.pre_stints == 0) & (changes.post_stints >= 25)]
    document = (REPO / "docs/reproduction.md").read_text()
    assert f"**{len(first_observed)} codes first observed" in document
    assert f"**{changes.change_type.str.contains('STOPPED BOOKING').sum()} codes with no final-90-day bookings" in document


def test_detention_sensitivity_documentation_matches_generated_table():
    report = (REPO / "final_report.md").read_text()
    methods = (REPO / "docs/reproduction.md").read_text()
    table = pd.read_csv(REPO / "analysis/results/detention_censoring_sensitivity.csv")
    populations = table.pivot(index="period", columns="specification", values="adp")
    policies = ["primary", "censor_all", "exclude_all"]
    for period, row in populations.iterrows():
        expected = f"| {period} | " + " | ".join(f"{row[p]:,.1f}" for p in policies) + " |"
        assert expected in methods
    growth = 100 * (populations.loc["New (2025-Mar 2026)"] / populations.loc["Old (2023-2024)"] - 1)
    expected = "| New vs. old change | " + " | ".join(f"{growth[p]:+.1f}%" for p in policies) + " |"
    assert expected in methods
    for policy in policies:
        assert f"{growth[policy]:.1f}%" in report


def test_duration_exclusions_are_documented_from_generated_table():
    methods = (REPO / "docs/reproduction.md").read_text()
    duration = pd.read_csv(REPO / "analysis/results/duration_observation_counts.csv").set_index("period")
    old = int(duration.loc["Old (2023-2024)", "excluded_stay_end_only"])
    new = int(duration.loc["New (2025-Mar 2026)", "excluded_stay_end_only"])
    assert f"{old} and {new}, respectively, have a valid stay-level end" in methods


def test_adp_forecast_documentation_matches_generated_tables():
    master = (REPO / "docs/reproduction.md").read_text()
    metrics = pd.read_csv(REPO / "analysis/results/adp_forecast_metrics.csv")
    published = metrics[(metrics.source == "published") & (metrics.period == "full")].set_index("model")
    for model, label in [("last_month", "Last month"), ("seasonal_naive", "Seasonal naive"),
                         ("log_ar1", "Log-AR(1)"), ("ets_damped", "Damped-trend ETS")]:
        row = published.loc[model]
        expected = f"| {label} | {row.mae:,.1f} | {row.rmse:,.1f} | {row.mean_error:,.1f} |".replace(
            "| -", "| −")
        assert expected in master
    assert published.loc["last_month", "n_forecasts"] == 57
    recent = metrics[(metrics.source == "published") & (metrics.period == "2025_on")].set_index("model")
    assert f"{recent.loc['ets_damped', 'mae']:,.1f} vs {recent.loc['last_month', 'mae']:,.1f}" in master
    assert f"MASE {recent.loc['ets_damped', 'mase_vs_last_month']:.2f}" in master
    records = metrics[(metrics.source == "records") & (metrics.period == "full")].set_index("model")
    assert f"{records.loc['ets_damped', 'mae']:,.1f} vs {records.loc['last_month', 'mae']:,.1f}" in master
    for period in ["full", "2022_2024", "2025_on"]:
        block = metrics[(metrics.source == "published") & (metrics.period == period)].set_index("model")
        beaten = (block.drop(index="last_month").mae < block.loc["last_month", "mae"]).sum()
        assert beaten == (1 if period == "2025_on" else 0)
    last = published.loc["last_month"]
    assert f"cover {last.cover80:.2f} and {last.cover95:.2f}" in master
    gap = pd.read_csv(REPO / "analysis/results/adp_series_reconciliation.csv")
    assert len(gap) == 38
    assert f"{-gap.pct_difference.mean():.2f}%" in master
    assert f"about {-gap.difference.mean():,.0f} ADP" in master
    audit = pd.read_csv(REPO / "analysis/results/detention_interval_audit.csv")
    assert f"{audit.double_count_pct.max():.4f}%" in master
    assert f"{audit.overlap_person_days.sum():,.0f} person-days" in master


def test_record_level_flow_forecast_documentation_matches_generated_tables():
    master = (REPO / "docs/reproduction.md").read_text()
    report = (REPO / "final_report.md").read_text()
    metrics = pd.read_csv(REPO / "analysis/results/detention_flow_metrics.csv")
    stock = metrics[(metrics.target == "stock_end")].set_index("method")
    flow = stock.loc["seasonal_flow_bootstrap"]
    last = stock.loc["last_month_stock"]
    predictions = pd.read_csv(REPO / "analysis/results/detention_flow_backtest.csv")
    assert f"CRPS is {flow.mean_crps:,.1f} versus {last.mean_crps:,.1f}" in master
    assert f"MAE is worse ({flow.mae:,.1f} versus {last.mae:,.1f})" in master
    assert f"cover only {int(flow.cover80 * len(predictions))} of {len(predictions)} targets" in master
    summary = report.split("## Forecasting\n", 1)[1].strip().split("\n\n", 1)[0]
    assert "forecast_scorecard.png" in report and "monthly_adp_forecast.png" in report
    assert "did not beat a simple last-month baseline" in summary
    assert "experimental flow forecast was mixed" in summary
    assert "reliable operational forecasts" in summary
    assert "[methods guide]" in summary


def test_adp_dm_and_interval_claims_match_generated_tables():
    master = (REPO / "docs/reproduction.md").read_text()
    dm = pd.read_csv(REPO / "analysis/results/adp_forecast_dm_tests.csv")
    ab = dm[(dm.source == "published") & (dm.model == "ets_damped") & (dm["loss"] == "abs")].set_index("period")
    assert f"mean absolute-error gain {ab.loc['2025_on', 'mean_loss_diff']:,.1f}, p = {ab.loc['2025_on', 'p_value']:.3f}" in master
    assert f"p = {ab.loc['2022_2024', 'p_value']:.3f}" in master
    arrests = dm[(dm.model == "log_ar1_arrests") & (dm["loss"] == "abs") & (dm.period == "full")].iloc[0]
    assert f"p = {arrests.p_value:.3f}" in master
    backtest = pd.read_csv(REPO / "analysis/results/adp_forecast_backtest.csv")
    rec = backtest[(backtest.source == "records") & (backtest.model == "last_month")]
    assert f"{rec.lower80.notna().sum()} of its {len(rec)} forecasts" in master
    metrics = pd.read_csv(REPO / "analysis/results/adp_forecast_metrics.csv")
    row = metrics[(metrics.source == "records") & (metrics.model == "last_month") & (metrics.period == "full")].iloc[0]
    assert f"{row.cover80:.2f} and {row.cover95:.2f} for last-month" in master


def test_stay_length_documentation_matches_generated_tables():
    results = REPO / "analysis/survival_results"
    summary = pd.read_csv(results / "period_summary.csv").set_index("period")
    differences = pd.read_csv(results / "period_differences.csv").set_index("period")
    sensitivity = pd.read_csv(results / "censoring_sensitivity.csv").set_index(["assumption", "period"])
    report = (REPO / "final_report.md").read_text()
    methods = (REPO / "docs/reproduction.md").read_text()
    assert f"{summary.stays.sum():,} stays" in methods
    for period, row in summary.iterrows():
        median = f"{row.median_days:.1f} [{row.median_ci_low:.1f}, {row.median_ci_high:.1f}]"
        assert f"| {period} | {int(row.stays):,} | {median} | {100 * row.held_30:.1f}% |" in methods
    for year in ("2023", "2024", "2025"):
        assert f"{summary.loc[year, 'median_days']:.1f} days" in report
    for year in ("2024", "2025"):
        assert f"{100 * summary.loc[year, 'held_90']:.1f}%" in report
    diff = differences.loc["2025"]
    assert f"{diff.held_90_pp:.1f} percentage points [{diff.held_90_pp_ci_low:.1f}, {diff.held_90_pp_ci_high:.1f}]" in report
    assert f"{diff.held_60_pp:.1f} percentage points higher [{diff.held_60_pp_ci_low:.1f}, {diff.held_60_pp_ci_high:.1f}]" in methods
    extreme = sensitivity.loc[("unknown_ends_treated_as_exits_at_cutoff", "2025"), "held_90"]
    assert f"{100 * extreme:.1f}%" in report and f"{100 * extreme:.1f}%" in methods
    open_2026 = summary.loc["2026 to Mar 11"]
    assert f"{100 * open_2026.censored / open_2026.stays:.0f}% were still open" in report


def test_monthly_panel_documentation_matches_generated_table():
    results = pd.read_csv(REPO / "analysis/results/state_month_regressions.csv")
    primary = results.loc[results.inference_family == "primary"].set_index("outcome_key")
    report = report_and_methods()
    methods = (REPO / "docs/reproduction.md").read_text()
    assert f"{primary.typical_rise.iloc[0]:.2f} more arrests per 100,000" in report
    unemp = primary.loc["unemp"]
    interval = f"{unemp.effect_at_typical_rise:.3f} [{unemp.effect_ci_low:.3f}, {unemp.effect_ci_high:.3f}]"
    assert interval.replace("-", "−") in report and interval.replace("-", "−") in methods
    for key in ("log_violent", "log_property"):
        row = primary.loc[key]
        interval = f"{row.effect_at_typical_rise:.1f} [{row.effect_ci_low:.1f}, {row.effect_ci_high:.1f}]"
        assert interval.replace("-", "−") in report
    for key, row in primary.iterrows():
        assert f"| {int(row.n):,} |" in report
    assert f"{unemp.mde_at_annual_iqr:.2f} points against" in report


def test_event_study_documentation_matches_generated_table():
    summary = pd.read_csv(REPO / "analysis/results/event_study_287g_summary.csv")
    primary = summary.loc[summary.definition == "first_agreement"].set_index("outcome_key")
    report = (REPO / "final_report.md").read_text()
    methods = (REPO / "docs/methods.md").read_text()
    for key, digits in [("log_arrest_rate", 1), ("unemp", 2), ("log_violent", 1), ("log_property", 1)]:
        row = primary.loc[key]
        cell = (f"{row.post_avg_0_6:.{digits}f} [{row.post_ci_low:.{digits}f}, {row.post_ci_high:.{digits}f}] "
                f"| {row.pretrend_p:.2f} |").replace("-", "−")
        assert cell in report
        assert f"| {row.post_mde:.{digits}f} |" in methods
        assert row.pretrend_p > 0.05  # the pre-registered design is only reported because pre-trends pass
    arrests = primary.loc["log_arrest_rate"]
    upper_pct = round(100 * (np.exp(arrests.post_ci_high / 100) - 1))
    for text in (report, (REPO / "README.md").read_text()):
        assert f"larger than about {upper_pct}%" in text
    assert int(arrests.n_adopting_states) == 36 and int(arrests.n_never_states) == 14


def test_state_forecast_documentation_matches_generated_table():
    metrics = pd.read_csv(REPO / "analysis/results/state_forecast_metrics.csv")
    full = metrics.loc[metrics.period == "full"].set_index("model")
    row = full.loc["hierarchical_ar"]
    assert row.specified == "before backtest" and full.loc["hierarchical_ar_diff", "specified"] != "before backtest"
    assert int(row.n_state_forecasts) == 1200 and int(row.n_months) == 24
    pct = round(100 * (row.state_relative_to_last_month - 1))
    national = round(100 * (row.national_relative_to_last_month - 1))
    report = (REPO / "final_report.md").read_text()
    methods = (REPO / "docs/methods.md").read_text()
    assert f"**{pct}% more error**" in report and f"{national}% more" in report
    assert f"{100 * (row.state_relative_to_last_month - 1):.1f}%" in methods
    assert f"p = {row.state_dm_p:.2f}" in methods
    assert f"had {pct}% more error" in (REPO / "README.md").read_text()
    assert (full.drop(index="last_month").state_relative_to_last_month > 1).all()
    assert full.loc["hierarchical_ar_diff", "state_relative_to_last_month"] < 1.02
    assert "within 2% of the baseline" in report and "within 2% of the baseline" in methods


def test_event_study_sensitivity_documentation_matches_generated_table():
    summary = pd.read_csv(REPO / "analysis/results/event_study_287g_summary.csv")
    tenth = summary.loc[summary.definition == "tenth_agreement"].set_index("outcome_key")
    methods = (REPO / "docs/methods.md").read_text()
    for key, digits in [("log_arrest_rate", 1), ("unemp", 2), ("log_violent", 1), ("log_property", 1)]:
        row = tenth.loc[key]
        cell = (f"{row.post_avg_0_6:.{digits}f} [{row.post_ci_low:.{digits}f}, {row.post_ci_high:.{digits}f}] "
                f"| {row.pretrend_p:.2f} |").replace("-", "−")
        assert cell in methods
    passes = (tenth.pretrend_p > 0.05).all()
    report = (REPO / "final_report.md").read_text()
    assert passes == ("also passes its pre-trend tests" in report)
    assert passes != ("not informative" in methods)
    assert int(tenth.loc["log_arrest_rate", "n_adopting_states"]) == 18
