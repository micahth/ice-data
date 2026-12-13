# Methods in brief

This page covers what each analysis does and, just as importantly, what it cannot
show. The exact rules, model specifications, source checksums and reproduction
steps are in the [methods reference](reproduction.md).

## Data

The records are the Deportation Data Project's CSV exports of ICE arrest and
detention data, dated July 24, 2026 ([source](https://deportationdata.org/data/ice.html)).
Arrests run from January 1, 2023 through March 10, 2026, and detention runs
through March 11, 2026. State outcomes come from BEA (GDP), BLS (unemployment)
and the Real-Time Crime Index (crime), all pinned to fixed copies with checksums.

The unit is a record, not a person. An arrest record is not a removal, and the
location of an arrest is not necessarily where someone lives or works.
Duplicate-flagged rows are dropped.

## The analyses

**Arrest trends.** Counts and daily rates by year, month, state, ICE field office
and criminality category. These are purely descriptive.

**Detention population.** Average daily population (ADP) is the number of
bed-days in a window divided by the number of days in that window. Records with
no recorded end are the main judgment call. Open records booked in from 2025
onward are counted as still detained on March 11, 2026, while older open records
are dropped. Two alternative rules put the 2025–26 increase anywhere between 34%
and 66.5%.

**State associations.** There are two designs, and both are descriptive.

- *Annual cross-section:* each state's 2025 arrest rate against its 2025 change in
  GDP, unemployment and crime, adjusting for the prior-year level. With only
  44–50 states, the intervals are wide.
- *Monthly panel:* 50 states by 38 months, with state and month fixed effects and
  standard errors clustered by state. Each state is compared with itself over
  time, which removes stable differences between states. This roughly halves the
  smallest unemployment effect the design can detect. But it does little for
  crime, because monthly crime counts are noisy.

Neither design can separate the effect of arrests from whatever leads arrests to
rise in a particular state and month.

**Forecasts.** One-month-ahead forecasts of arrests and of the detention
population, each tested by predicting every month using only the months before
it. Every model is compared with the simplest forecast, that next month will look
like this month. None beat it by a margin larger than chance, and that is the
main forecasting result.

**Stay length.** Kaplan–Meier curves of how long detention stays last, by the year
the stay began. Stays still open at the cutoff are counted as lasting at least
that long. Results are reported as medians, the share of stays still open at 30,
60 and 90 days, and the difference from 2024. The typical stay held at about four
weeks, but the share of 2025 stays lasting past 60 and 90 days rose.

## What these data cannot tell us

- Whether arrests changed GDP, unemployment or crime. All of the state results are
  associations.
- Release rates, removals, or what happened in criminal court after an arrest.
- How many unique people were arrested or detained, since the same people appear
  in multiple records.
- Anything about records the exports leave out. ICE's published detention totals
  run roughly 3% above the record-based totals, and the cause has not been tested.

## Reproduce

Tests and figures run from committed tables, without the raw files:

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python analysis/06_figures.py
```

Regenerating the tables requires roughly 3.4 GB of raw CSVs. See
[full reproduction](reproduction.md#reproduce-published-results).

## In the methods reference

[Cohorts and denominators](reproduction.md#cohorts-and-denominators) ·
[Detention-censoring sensitivity](reproduction.md#detention-censoring-sensitivity) ·
[State model design](reproduction.md#research-design-and-uncertainty) ·
[Monthly state panel](reproduction.md#monthly-state-panel) ·
[Forecast backtests](reproduction.md#portfolio-examples) ·
[Stay length](reproduction.md#detention-stay-length) ·
[Sources](reproduction.md#sources-and-frozen-retrieval) ·
[AI use](reproduction.md#ai-use)
