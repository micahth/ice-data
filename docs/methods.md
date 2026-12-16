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
287(g) agreements come from the Deportation Data Project's
[287(g) dataset](https://github.com/deportationdata/ice-287g), pinned to one commit.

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

**Stay length.** Kaplan–Meier curves of how long detention stays last, by the year
the stay began. Stays still open at the cutoff are counted as lasting at least
that long. Results are reported as medians, the share of stays still open at 30,
60 and 90 days, and the difference from 2024.

### 287(g) event study

The main design for state outcomes. Policy date: a state's first 287(g) Task Force
Model agreement signed on or after January 20, 2025, when ICE revived the model.
36 states adopt between January and September 2025; 14 sign none by February 2026
and serve as the comparison group. For each cohort of states adopting in the same
month, the estimate at event time *l* is the change in the outcome from the month
before adoption to *l* months after, minus the same change in the 14 comparison
states (a Callaway–Sant'Anna style estimator, which avoids the bias of a plain
two-way fixed-effects event study under staggered adoption). Cohorts are averaged
by size. Intervals come from 1,999 bootstrap resamples of states, drawn separately
from adopters and non-adopters; this handles single-state cohorts such as Texas.

Written down before running: the adoption rule, the outcomes (log arrest rate,
unemployment, log violent and property crime), the pre-trend test (event times −12
to −2 jointly zero) and the headline summary (average of event times 0 to +6).
One change was made after the first run: the first version used a regression
(Sun–Abraham) estimator whose clustered standard errors are unreliable for
single-state cohorts, so inference moved to the state bootstrap. No primary point
estimate moved by more than 0.05. A simulation check then showed that a plain Wald
pre-trend test rejected flat pre-trends in 25% of synthetic panels, so the test now
uses a small-sample F correction for the number of states (about 5% in the same
check).

A second correction came after code review. The bootstrap had kept each cohort's
original size when averaging cohorts, so its draws did not match recomputing the
estimator on the resampled states. Each draw now weights cohorts by their resampled
sizes. Point estimates are unchanged, intervals moved slightly, and the simulation
check still holds its size (2.5% of 40 synthetic panels). The correction did change
one earlier conclusion: the ten-agreement sensitivity check, previously reported as
failing its pre-trend test, now passes it.

| Outcome | Months 0–6 average [95% CI] | Smallest detectable effect | Pre-trend p |
|---|---|---:|---:|
| Arrest rate (log points ×100) | −2.6 [−21.1, 16.0] | 26.5 | 0.70 |
| Unemployment rate (pp) | −0.01 [−0.12, 0.11] | 0.17 | 0.86 |
| Violent crime rate (log points ×100) | −4.6 [−15.2, 3.8] | 13.2 | 0.61 |
| Property crime rate (log points ×100) | 4.0 [−3.8, 12.4] | 11.6 | 0.74 |

The pre-specified sensitivity check dates adoption to a state's tenth agreement,
which only 18 states reach; states with fewer agreements count as non-adopters. Its
pre-trend tests pass, the closest call being unemployment (p = 0.06), and it also
finds no detectable change:

| Outcome, tenth-agreement check | Months 0–6 average [95% CI] | Pre-trend p |
|---|---|---:|
| Arrest rate (log points ×100) | −7.1 [−22.6, 7.7] | 0.78 |
| Unemployment rate (pp) | 0.01 [−0.10, 0.11] | 0.06 |
| Violent crime rate (log points ×100) | 1.1 [−4.1, 6.9] | 0.26 |
| Property crime rate (log points ×100) | −2.6 [−5.7, 1.2] | 0.55 |

Full results:
`event_study_287g_summary.csv` and `event_study_287g_paths.csv` in `analysis/results/`.

### Forecasts

One-month-ahead forecasts of arrests and of the detention population, each tested
by predicting every month using only the months before it. Every model is
compared with the simplest forecast, that next month will look like this month.
None beat it by a margin larger than chance.

**State forecasts.** A pooled model forecasts arrests in all 50 states each month:
log arrests on last month's value and last month's national growth, with a random
intercept for each state, so small states are partly pulled toward the panel. The
model, baseline and metrics were fixed before the backtest. Over 24 months (1,200
state forecasts, March 2024–February 2026) its mean absolute log error was 6.7%
above each state's own last month, and its national total error was 32% above.
Because errors in one month are correlated across states, tests use one averaged
loss per month (Diebold–Mariano, p = 0.19 over the full period, p = 0.05 from 2025
on, both favouring the baseline). A follow-up in month-to-month changes, specified
after seeing that result and labelled as such, came within 2% of the baseline.
It uses the Nelder–Mead optimizer to avoid unstable singular-covariance fits at
the zero-variance boundary; convergence status is recorded with each fit.
The first forecast month moved from February to March 2024 so both models share
the same months; the pre-specified model's result was unchanged.

## Exploratory state regressions

These came before the event study. The primary tests were selected after earlier
results had been inspected, so they are exploratory.

**Annual cross-section.** Each state's 2025 arrest rate against its 2025 change in
GDP, unemployment and crime, adjusting for the prior-year level.
Across the four primary arrest-rate tests, none met the significance threshold
after adjusting for multiple tests. A broader check across
all 64 arrest exposure coefficients also found none, with the smallest adjusted
value being .59. Estimates per 10 more
arrests per 100,000 residents, pointwise 95% intervals:

| Outcome | Lagged outcome only: estimate [95% CI], n | Full controls: estimate [95% CI], n |
|---|---|---|
| Real GDP growth (percentage points) | 0.021 [−0.019, 0.061], 50 | −0.031 [−0.104, 0.042], 50 |
| Unemployment change (percentage points) | 0.000 [−0.018, 0.018], 50 | 0.016 [−0.018, 0.049], 50 |
| Violent crime rate change (%) | −0.444 [−1.051, 0.164], 45 | 0.123 [−0.703, 0.948], 45 |
| Property crime rate change (%) | −0.151 [−0.573, 0.270], 44 | −0.016 [−0.773, 0.741], 44 |

**Monthly panel.** 50 states by 38 months, with state and month fixed effects and
standard errors clustered by state. Each estimate is the change associated with
the median state's 2024–2025 rise in arrests (3.38 more arrests per 100,000
residents per month), using the previous month's arrests:

| Outcome | Change at typical rise [95% CI] | State-months | Smallest detectable change |
|---|---|---:|---:|
| Unemployment rate (percentage points) | 0.012 [−0.024, 0.049] | 1,800 | 0.05 |
| Violent crime rate (%) | −2.3 [−5.1, 0.5] | 1,665 | 3.9 |
| Property crime rate (%) | −0.9 [−2.3, 0.5] | 1,628 | 2.0 |

On the annual models' arrest contrast, the panel can detect an unemployment change
half the size (0.07 points against 0.14). For crime there is little gain because
monthly crime counts are noisy.

**One-year-lagged rates.** 2024 arrest rates against 2025 outcomes, adjusting for
the 2024 level, per 10 arrests per 100,000:

| 2025 outcome | Estimate [95% CI] | States |
|---|---:|---:|
| Real GDP growth (percentage points) | 0.056 [−0.034, 0.146] | 50 |
| Unemployment change (percentage points) | −0.011 [−0.064, 0.042] | 50 |
| Violent crime rate change (%) | −0.601 [−1.830, 0.628] | 45 |
| Property crime rate change (%) | −0.181 [−0.951, 0.589] | 44 |

## Caveats by finding

- **Arrest counts.** Records, not unique people or removals. The partial 2026
  pace is not seasonally adjusted.
- **Criminality mix.** "Pending charge" means a recorded charge with no recorded
  conviction, not how the case ended. Newer records had less time before the
  export for cases to resolve, and the data cannot test how much that explains.
- **Geography.** Apprehension location, not residence or workplace. Landmark
  labels (6,393 distinct, many generic) reflect reporting convention as much as
  place. Facility ADP per resident (78.4 per 100,000 in rural counties against
  10.9 in metro counties) reflects where people are held, not local risk.
- **Detention population.** Depends on how open records are treated; the
  34.0%–66.5% range is a check on assumptions, not a confidence interval. ICE's
  published totals run about 3% above the record-based totals, for reasons not
  tested.
- **Stay length.** A stay can include transfers, and a book-out is not
  necessarily a release. Stays begun in 2026 are mostly still open.
- **287(g) event study.** Adoption is binary, so a state with one agreement counts
  the same as Florida with hundreds. Adopting states differ from non-adopters, and
  the flat pre-trends support but cannot prove that they would have kept moving
  together. Arrests made by deputized officers appear here only if ICE recorded
  them. The estimates cover the first seven months after adoption.
- **Forecasts.** Short backtests; intervals for some models missed too often.
- **Earlier state regressions.** Exploratory, small samples, incomplete crime
  coverage, and open to confounding and reverse causality.

## What these data cannot tell us

- Whether arrests changed GDP, unemployment or crime nationally. The event study
  compares states, and the annual results are associations.
- Release rates, removals, or what happened in criminal court after an arrest.
- How many unique people were arrested or detained, since the same people appear
  in multiple records.

## Reproduce

Tests and figures run from committed tables, without the raw files:

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python analysis/06_figures.py
```

The event study and state forecasts also run from committed tables
(`python analysis/event_study_287g.py`, `python analysis/forecast_states.py`), and
CI reruns them on every pull request to confirm that the committed results still
match the code (`python analysis/check_results_current.py`).
Regenerating the other tables requires roughly 3.4 GB of raw CSVs. See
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
