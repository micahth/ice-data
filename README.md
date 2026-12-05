# ICE arrests and detention, 2023–2026

## Four biggest findings

1. **Arrests nearly tripled.** Recorded arrests rose from 110,108 in 2024 to 317,032 in 2025; the daily pace rose from 300.8 to 868.6.
2. **The mix shifted.** The convicted-criminal share of arrest records fell from 43.0% to 33.1%, while the pending-charge share rose from 17.4% to 29.0%.
3. **Convicted-criminal volume still grew.** Convicted-criminal records per day rose from 154.2 to 301.4.
4. **No clear state-level economic or crime link.** State arrest rates showed no clear link to unemployment, GDP growth or crime in the primary 2025 tests; smaller effects can't be ruled out.

**Recorded arrests nearly tripled, from 110,108 in 2024 to 317,032 in 2025.** The composition of arrest records also shifted: comparing 2023–2024 with January 2025–March 10, 2026, the share classified as convicted-criminal fell from 43.0% to 33.1%, while the share classified as pending criminal charges rose from 17.4% to 29.0%. The daily rate of convicted-criminal records still rose, from 154.2 to 301.4. These are arrest records, not unique people or completed removals.

![Daily arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

- Recorded arrests fell from 152,221 in 2023 to 110,108 in 2024, then rose to 317,032 in 2025. The daily pace rose from 300.8 in 2024 to 868.6 in 2025.
- In the partial 2026 window through March 10, 77,558 records averaged 1,124.0 per day; this is not a full-year total or seasonally adjusted comparison.
- Facility average daily population per local resident rose in every region; this measures where people are held, not where they live.
- State arrest rates showed no clear link to unemployment, GDP growth or crime in the primary 2025 tests; the data cannot rule out smaller effects, or meaningful effects on crime.

**Stack:** Python, pandas, statsmodels, Matplotlib, pytest, GitHub Actions.

**Explore:** [Report](final_report.md) · [Methods and reproduction](docs/reproduction.md) · [Design decisions](docs/reproduction.md#design-rationale) · [Data source](https://deportationdata.org/data/ice.html) · [AI use](docs/reproduction.md#ai-use)