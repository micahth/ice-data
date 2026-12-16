# Recorded Arrests Nearly Tripled from 2024 to 2025

Micah Holmquist | Deportation Data Project CSV exports dated July 24, 2026

## So what?

ICE arrest records nearly tripled from 2024 to 2025, and the detention population grew with them. States that deputized local police under 287(g) saw no detectable change in arrests, unemployment or crime relative to states that did not. And no forecasting model beat repeating last month's value, so this report describes recent activity rather than predicting what comes next.

**Recorded arrests nearly tripled, from 110,108 in 2024 to 317,032 in 2025.**

These are arrest records, not unique people or removals. Caveats for each finding are collected in the [methods summary](docs/methods.md#caveats-by-finding).

## Arrests

| Calendar period | Arrest records | Observed days | Records per day |
|---|---:|---:|---:|
| 2023 | 152,221 | 365 | 417.0 |
| 2024 | 110,108 | 366 | 300.8 |
| 2025 | 317,032 | 365 | 868.6 |
| 2026 through March 10 (partial) | 77,558 | 69 | 1,124.0 |

The daily pace in 2025 was 188.7% above 2024, after a 27.9% decline in 2024. Monthly arrests peaked at **39,829 in December 2025**. The analysis uses **656,919 records** after removing duplicates and records outside the window ([cleaning flow](analysis/figures/arrest_cleaning_flow.png)).

| Measure | 2023–2024 | Jan 2025–Mar 10, 2026 |
|---|---:|---:|
| Included arrest records | 262,329 | 394,590 |
| Arrests per day | 358.9 | 909.2 |
| Convicted-criminal arrest records per day | 154.2 | 301.4 |
| Convicted-criminal share of arrest records | 43.0% | 33.1% |
| Pending-charge share of arrest records | 17.4% | 29.0% |

The convicted-criminal share fell even as the daily count of convicted-criminal records doubled.

![Monthly arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

Apprehensions are concentrated but spreading: Texas's share fell from 27.3% to 25.7% while Florida's rose from 7.4% to 10.1%, and the ten largest states hold 65.8% of newer records ([map](analysis/figures/fig7_arrest_geography.png)).

## Detention

The national average daily population (ADP) rose from **33.6k to 55.1k** between 2023–2024 and January 2025–March 2026. The primary estimate of the increase is **64.0%**; two other treatments of records with unknown end dates give **34.0% to 66.5%**.

![Share of detention stays still open, by year the stay began](analysis/figures/stay_survival_by_period.png)

**The typical stay did not change.** The median was 27.8 days for stays begun in 2023, 28.7 days in 2024 and 28.1 days in 2025.

**Longer stays became more common.** Of stays begun in 2025, 18.7% were still open after 90 days, against 14.2% in 2024, a difference of 4.5 percentage points [4.3, 4.6]. Counting every unrecorded end as an exit at the cutoff still leaves 2025 at 17.6%. Stays begun in 2026 look shorter, but 42% were still open at the cutoff, so that comparison is not yet reliable.

## Did 287(g) Agreements Change Arrests, Jobs or Crime?

Section 287(g) lets ICE deputize local police. In late January 2025 ICE revived its Task Force Model, which lets officers make immigration arrests during routine policing. States signed on at different times, from Texas in January to Wisconsin in September, while 14 states signed none. That staggered timing supports an event study: for each group of states that adopted in the same month, compare the change in an outcome since the month before adoption with the same change in non-adopting states. The main specification uses one adoption rule, four outcomes and one summary measure, and I report all four outcomes.

![Event study around each state's first 2025 Task Force agreement](analysis/figures/fig8_287g_event_study.png)

| Outcome | Average change, months 0–6 [95% CI] | Pre-trend test p |
|---|---|---:|
| Arrest rate (log points ×100) | −2.6 [−21.1, 16.0] | 0.70 |
| Unemployment rate (percentage points) | −0.01 [−0.12, 0.11] | 0.86 |
| Violent crime rate (log points ×100) | −4.6 [−15.2, 3.8] | 0.61 |
| Property crime rate (log points ×100) | 4.0 [−3.8, 12.4] | 0.74 |

Before adoption, adopting and non-adopting states moved together on every outcome, which is what makes the comparison credible. After adoption they kept moving together. The arrest estimate rules out an increase larger than about 17% in the first seven months, and the unemployment estimate rules out a change larger than about an eighth of a percentage point either way.

The likeliest reading is that the 2025 surge was driven nationally: ICE arrests rose about as fast in states without local agreements, including through large federal operations in non-adopting states. The design measures adoption, not how many agencies signed or how active they were. A sensitivity check that dates adoption to a state's tenth agreement, which only 18 states reach, also passes its pre-trend tests and also finds no detectable change (see [methods](docs/methods.md#287g-event-study)).

## Forecasting

The simplest possible forecast, that next month will look like this month, did at least as well as anything I built. The arrest forecast and the primary published detention forecast did not beat a simple last-month baseline, and the experimental flow forecast was mixed. Each month was predicted using only earlier months, and these backtests are not reliable operational forecasts. Details are in the [methods guide](docs/methods.md).

To get past the problem of too few months to judge, I also forecast arrests in all 50 states at once with a pooled (hierarchical) model that lets small, noisy states borrow strength from the rest. That gives 1,200 forecasts over 24 months. The main model had **7% more error** than each state's own last month, and its forecast of the national total had 32% more. It pulled states back toward their 2023–2024 levels just as arrests surged. A follow-up model in month-to-month changes, which cannot do that, came within 2% of the baseline but did not beat it.

That is a result in its own right: month-to-month persistence accounts for nearly all the predictable movement in these series, and the shifts that matter, like the January 2025 policy change, arrive too abruptly for any model trained on the past to anticipate.

![Forecast error of each model relative to repeating last month's value](analysis/figures/forecast_scorecard.png)

The [detention backtest chart](analysis/figures/monthly_adp_forecast.png) shows why: the last-month forecast trails the series by a month, and the models mostly do the same.

## Earlier State Comparisons

Before the event study, I compared state arrest rates with GDP growth, unemployment and crime in annual cross-sections and a monthly state panel with state and month fixed effects. None found a clear link. These primary tests were chosen after earlier results had been inspected, so they are exploratory; the event study replaces them as the main design. Tables and intervals are in the [methods summary](docs/methods.md#exploratory-state-regressions).

**Conclusion:** The increase in enforcement is well supported descriptively. Neither the dated policy change nor the earlier comparisons show a detectable state-level effect on jobs or crime, and the data can neither confirm nor rule out smaller effects.
