# ICE arrests and detention, 2023–2026

## Start here

- **Key script:** [`analysis/04_arrest_locations.py`](analysis/04_arrest_locations.py) builds the core arrest and criminality tables.
- **Key figure:** [Monthly arrest pace by calendar month](analysis/figures/monthly_arrests_by_calendar_month.png).
- **Key test:** [`tests/test_documentation.py`](tests/test_documentation.py) checks that the report's headline claims match generated results.

## Four biggest findings

1. **Arrests nearly tripled.** Recorded arrests rose from 110,108 in 2024 to 317,032 in 2025; the daily pace rose from 300.8 to 868.6.
2. **The mix shifted.** The convicted-criminal share of arrest records fell from 43.0% to 33.1%, while the pending-charge share rose from 17.4% to 29.0%.
3. **Convicted-criminal volume still grew.** Convicted-criminal records per day rose from 154.2 to 301.4.
4. **No clear state-level economic or crime link.** State arrest rates showed no clear link to unemployment, GDP growth or crime in the primary 2025 tests; smaller effects can't be ruled out.

“Pending charge” means a recorded criminal charge without a recorded conviction.

![Daily arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

## What I built and skills used

A reproducible analysis of ICE arrest and detention records, from data cleaning through trend analysis, statistical modeling, published reports and figures. Skills used: Python, pandas, statsmodels, data visualization, automated testing, and GitHub Actions.

**Explore:** [Run the dashboard locally](docs/reproduction.md#dashboard) · [Report](final_report.md) · [Methods and reproduction](docs/reproduction.md) · [Design decisions](docs/reproduction.md#design-rationale) · [Data source](https://deportationdata.org/data/ice.html) · [AI use](docs/reproduction.md#ai-use)
