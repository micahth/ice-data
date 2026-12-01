# ICE arrests and detention, 2023–2026

**Arrests nearly tripled from 2024 to 2025, while the composition of arrest records shifted.** Comparing 2023–2024 with January 2025–March 10, 2026, the share classified as convicted-criminal fell from 43.0% to 33.1%, while the share classified as pending criminal charges rose from 17.4% to 29.0%. The daily rate of convicted-criminal records still rose, from 154.2 to 301.4. These are arrest records, not unique people or completed removals.

![Daily arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

- Recorded arrests rose from 110,108 in 2024 to 317,032 in 2025; the daily pace rose from 300.8 to 868.6.
- In the partial 2026 window through March 10, 77,558 records averaged 1,124.0 per day; this is not a full-year total or seasonally adjusted comparison.
- Facility average daily population per local resident rose in every region; this measures where people are held, not where they live.
- None of four primary 2025 arrest-rate tests survived BH adjustment at q < .10; associations are exploratory, not causal.

**Stack:** Python, pandas, statsmodels, Matplotlib, pytest, GitHub Actions.

**Explore:** [Case study](CASE_STUDY.md) · [Report](final_report.md) · [Methods and reproduction](docs/reproduction.md) · [Data source](https://deportationdata.org/data/ice.html) · [AI use](docs/reproduction.md#ai-use)
