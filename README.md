# U.S. Immigration and Customs Enforcement (ICE) Arrests and Detention, 2023–2026

**[Open the live dashboard →](https://micahth-ice-data.streamlit.app)** Explore arrest records by state or ICE area, period and measure. No install needed. A scheduled visit keeps it awake. If you see a sleep page anyway, click the wake-up button and allow about four minutes.

[![Dashboard screenshot: share of 2025–26 ICE arrest records by state, led by Texas](docs/dashboard.png)](https://micahth-ice-data.streamlit.app)

## The Five Biggest Findings

1. **Arrests nearly tripled.** Recorded arrests rose from 110,108 in 2024 to 317,032 in 2025.
2. **The mix shifted toward people without convictions.** The convicted-criminal share of arrest records fell from 43.0% to 33.1%, even as convicted-criminal records per day doubled (154.2 to 301.4).
3. **Long detention stays became more common.** Half of stays still ended within about four weeks, but 18.7% of stays begun in 2025 lasted past 90 days, up from 14.2% in 2024.
4. **Deputizing local police did not show up in the outcomes.** In an event study, the 36 states that signed 287(g) task-force agreements in 2025 saw no detectable change in ICE arrests, unemployment or crime relative to the 14 states that did not. The arrest estimate rules out a rise larger than about 17%.
5. **Last month's value was the hardest forecast to beat.** A pooled model of all 50 states, tested on 1,200 forecasts, had 7% more error than repeating each state's last month. Persistence, not learnable dynamics, drives these series.

*These are records, not people, and the state results describe what changed, not proof of cause. [Methods](docs/methods.md) lists the caveats for each finding.*

## Methods at a Glance

| | |
|---|---|
| **Data** | 713,464 ICE arrest records (656,919 after cleaning) and about 3.4 GB of detention stay records, January 2023–March 2026; a 50-state × 38-month panel (1,900 state-months) with unemployment and crime; 3,257 dated 287(g) agreements |
| **Techniques** | Staggered-adoption event study, two-way fixed-effects panel regression, Kaplan–Meier survival analysis, mixed-effects (hierarchical) forecasting, autoregressive and ETS time-series models, SQL in DuckDB |
| **Where to look** | If you open one file, make it [`analysis/event_study_287g.py`](analysis/event_study_287g.py) (staggered-adoption event study with a state bootstrap). Then [`analysis/survival.py`](analysis/survival.py) (Kaplan–Meier stay lengths with censoring) and [`analysis/forecast_states.py`](analysis/forecast_states.py) (pooled state forecasts backtested against last month) |
| **Validation** | Pre-trend tests, state-resampling bootstrap, rolling-origin backtests against a naive forecast with Diebold–Mariano tests, censoring sensitivity checks, checksum-pinned inputs, 170+ automated tests in CI |

![Event study: arrests, unemployment and crime around each state's first 2025 287(g) task-force agreement](analysis/figures/fig8_287g_event_study.png)

![Daily arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

## What I Built and the Skills Used

A reproducible analysis of ICE arrest and detention records that runs from data cleaning through trend analysis, causal-inference designs and forecasting to a report, figures and a live dashboard. Skills used: Python, pandas, statsmodels, SQL, econometrics, time-series forecasting, data visualization, automated testing and GitHub Actions.

**Explore:** [Live dashboard](https://micahth-ice-data.streamlit.app) ([run locally](docs/reproduction.md#dashboard)) · [Report](final_report.md) · [Methods](docs/methods.md) · [Data source](https://deportationdata.org/data/ice.html) · [AI use](docs/reproduction.md#ai-use)

## How to Cite

Holmquist, M. (2026). *ICE arrests and detention, 2023–2026* [Computer software]. GitHub. https://github.com/micahth/ice-data

## Data Sources

The arrest, detainer and detention records are U.S. government data. ICE released them under the Freedom of Information Act to the Deportation Data Project, which posts them publicly. Pinned copies of the other sources are listed in [docs/reproduction.md](docs/reproduction.md#sources-and-frozen-retrieval).

- AH Datalytics. (n.d.). *Real-Time Crime Index* [Data set]. Retrieved November 10, 2026, from https://realtimecrimeindex.com/data/
- Deportation Data Project. (n.d.). *ICE 287(g) agreements* (Commit 97f88f4) [Data set]. GitHub. https://github.com/deportationdata/ice-287g
- Deportation Data Project. (2026). *Immigration and Customs Enforcement arrest, detainer and detention data* [Data set]. Retrieved July 24, 2026, from https://deportationdata.org/data/ice.html
- Federal Bureau of Investigation. (n.d.). *Crime in the United States* [Data set]. Uniform Crime Reporting Program. Retrieved November 10, 2026, from https://catalog.data.gov/dataset/crime-in-the-united-states
- U.S. Bureau of Economic Analysis. (n.d.). *SAGDP1: Real GDP by state* [Data set]. Retrieved November 10, 2026, from https://apps.bea.gov/itable/?ReqID=96&step=1
- U.S. Bureau of Labor Statistics. (n.d.). *Local Area Unemployment Statistics* [Data set]. Retrieved November 10, 2026, from https://www.bls.gov/lau/data.htm
- U.S. Census Bureau. (n.d.). *American Community Survey 5-year estimates, 2019–2023* [Data set]. Retrieved November 10, 2026, from https://www.census.gov/data/developers/data-sets/acs-5year/2023.html
- U.S. Census Bureau. (n.d.). *Population Estimates Program* [Data set]. Retrieved November 10, 2026, from https://www.census.gov/programs-surveys/popest.html


The Deportation Data Project releases its ICE and 287(g) data under CC0 (no rights reserved). The processing and analysis here are the author's own. Neither the Deportation Data Project nor any agency listed above is responsible for the conclusions.
