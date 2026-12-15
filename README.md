# ICE Arrests and Detention, 2023–2026

**[Open the live dashboard →](https://micahth-ice-data.streamlit.app)** Explore arrest records by state or ICE area, period and measure. No install needed.

[![Dashboard screenshot: share of 2025–26 ICE arrest records by state, led by Texas](docs/dashboard.png)](https://micahth-ice-data.streamlit.app)

## The Five Biggest Findings

1. **Last month's value was the best forecast.** No model I built reliably beat the simple forecast that next month will look like this month, whether for arrests or for the detention population. That is a finding in its own right: month-to-month persistence accounts for most of how these series move, and the extra machinery found little else to add.
2. **Arrests nearly tripled.** Recorded arrests rose from 110,108 in 2024 to 317,032 in 2025, and the daily pace rose from 300.8 to 868.6.
3. **The mix shifted.** The share of arrest records involving convicted criminals fell from 43.0% to 33.1%, while the share with pending charges rose from 17.4% to 29.0%.
4. **Convicted-criminal volume still grew.** Even so, convicted-criminal records per day rose from 154.2 to 301.4.
5. **No clear state-level economic or crime link.** Annual state comparisons found no clear link between arrest rates and unemployment, GDP growth or crime. Nor did a monthly panel of 1,900 state-months with state and month fixed effects, which rules out an unemployment increase larger than roughly 0.05 percentage points for a typical state's 2025 rise in arrests. That said, smaller effects on crime cannot be ruled out.

The “pending charge” category refers to records with a recorded criminal charge but no recorded conviction. It is not a measure of how those cases were later resolved. Newer records had less time elapsed before the July 24, 2026 data export, but these data cannot show whether later case outcomes explain the higher share.

![Forecast error of each model relative to repeating last month's value](analysis/figures/forecast_scorecard.png)

![Daily arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

Detention stays also changed shape. Half still ended within about four weeks. But 18.7% of stays that began in 2025 were still open after 90 days, up from 14.2% in 2024. See the [report](final_report.md#how-long-detention-stays-last).

## What I Built and the Skills Used

This is a reproducible analysis of ICE arrest and detention records that runs from data cleaning through trend analysis, statistical modeling and forecasting, to published reports and figures. The skills used include Python, pandas, statsmodels, time-series forecasting, data visualization, automated testing and GitHub Actions.

**Explore:** [Pipeline map](analysis/README.md) · [Live dashboard](https://micahth-ice-data.streamlit.app) ([run locally](docs/reproduction.md#dashboard)) · [Report](final_report.md) · [Methods](docs/methods.md) · [Data source](https://deportationdata.org/data/ice.html) · [AI use](docs/reproduction.md#ai-use)
