# Recorded Arrests Nearly Tripled from 2024 to 2025

Micah Holmquist | Deportation Data Project CSV exports dated July 24, 2026

## So what?

ICE arrest records nearly tripled from 2024 to 2025, and the detention population grew as well. States where arrests rose more did not see any clear change in crime or unemployment. And no forecasting model beat simply repeating last month's value, so this report describes recent activity rather than predicting what comes next.

**Recorded arrests nearly tripled, from 110,108 in 2024 to 317,032 in 2025.**
It is worth stressing that these are arrest records, not unique people or completed removals.

**Why this data:** ICE arrest and detention records are public, large and messy, and they are frequently cited in debates about enforcement and its economic effects. This project attempts to determine what these records can, and cannot, support.

## Main Findings

Arrest activity rose sharply in 2025, and detention populations grew in every region. The analysis did not, however, find a clear state-level association between arrest rates and either economic or crime outcomes. These comparisons are descriptive and do not establish cause and effect.

| Calendar period | Arrest records | Observed days | Records per day |
|---|---:|---:|---:|
| 2023 | 152,221 | 365 | 417.0 |
| 2024 | 110,108 | 366 | 300.8 |
| 2025 | 317,032 | 365 | 868.6 |
| 2026 through March 10 (partial) | 77,558 | 69 | 1,124.0 |

Measured by daily pace, arrests in 2025 were 188.7% above 2024. This followed a 27.9% decline in 2024 from 2023. The pace for the partial 2026 period is not seasonally adjusted and should be read with that in mind.

### From Raw Rows to the Analysis Cohort

The published data contain 713,464 raw rows. Of these, 8,178 rows flagged as duplicates and 48,367 records falling outside the analysis window were excluded, which leaves **656,919 records** for analysis. No records had missing or invalid dates. The figure below shows each step.

![Waterfall chart of raw arrest rows, exclusions, and final analysis cohort](analysis/figures/arrest_cleaning_flow.png)

The underlying counts are in the [cleaning-flow table](analysis/results/arrest_cleaning_flow.csv). To regenerate the table and figure after hydrating the published arrest CSV, run `PYTHONPATH=analysis python -m arrest_cleaning`.

The following comparison, which uses longer windows, provides context on criminality and geography:

| Measure | 2023–2024 | Jan 2025–Mar 10, 2026 |
|---|---:|---:|
| Included arrest records | 262,329 | 394,590 |
| Window length | 731 days | 434 days |
| Arrests per day | 358.9 | 909.2 |
| Convicted-criminal arrest records per day | 154.2 | 301.4 |
| Convicted-criminal share of arrest records | 43.0% | 33.1% |
| Pending-charge share of arrest records | 17.4% | 29.0% |

Measured per day, the arrest pace increased **153%**, and monthly arrests peaked at **39,829 in December 2025**. Notably, the convicted-criminal share of arrest records fell even as the daily count rose.

The “pending charge” category identifies records that have a criminal charge but no recorded conviction. It is not a measure of how those cases were later resolved. Because the newer cohort had less time elapsed before the July 24, 2026 data export, unresolved cases are a possible explanation for part of the increase in this category. But the arrest data do not track later criminal-court outcomes, so this analysis cannot test or quantify that effect.

The chart below compares calendar months. March 2026 uses only its 10 observed days.

![Monthly arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

Comparing 2023–2024 with January 2025–March 11, 2026, the national detention average daily population (ADP) increased from **33.6k to 55.1k**. Facility ADP per resident rose in every region. Rural facilities held roughly 78.4 detainees per 100,000 local residents, compared to 10.9 in metropolitan counties. This is to say that the measure reflects where people are held, not how likely local residents are to be detained.

### Detention-Censoring Sensitivity

Some detention records have unknown end dates. Under three different treatments of these records, the increase in national ADP remains positive, but it ranges from **34.0% to 66.5%**, with the primary estimate being **64.0%**. The partial 2026 estimate is especially sensitive to these choices. These are checks on assumptions, not confidence bounds, and they do not test the geographic or model estimates. See the [methods summary](docs/methods.md) for the rules.

## Forecasting

The simplest possible forecast, that next month will look like this month, did at least as well as anything I built. The arrest forecast and the primary published detention forecast did not beat a simple last-month baseline over their full evaluation periods. The closest model, damped-trend ETS, had roughly 4% more error than last month's value over 57 months of detention data. The one model that did have less error managed it over only 14 months, which is too few to tell apart from luck. The experimental flow forecast was mixed, and its intervals missed too often. In every case, each month was predicted using only the months before it. These short backtests are not reliable operational forecasts. That said, the result is worth something on its own: month-to-month persistence accounts for most of how these series move, and the models found little else to add. Details are in the [methods guide](docs/methods.md).

![Forecast error of each model relative to repeating last month's value](analysis/figures/forecast_scorecard.png)

The backtest below shows why. The last-month forecast trails the actual series by a month -it can't do anything else- and the models, for all their extra machinery, mostly do the same.

![Monthly detention population with one-month-ahead backtest forecasts](analysis/figures/monthly_adp_forecast.png)

## How Long Detention Stays Last

![Share of detention stays still open, by year the stay began](analysis/figures/stay_survival_by_period.png)

**The typical stay did not change.** In 2023, 2024 and 2025 alike, half of detention stays ended within about four weeks. The median was 27.8 days for stays that began in 2023, 28.7 days in 2024 and 28.1 days in 2025.

**Longer stays became more common.** Of stays that began in 2025, 18.7% were still open after 90 days, compared with 14.2% in 2024, a difference of 4.5 percentage points [4.3, 4.6]. At 60 days the gap was 5.2 points. To put it another way, roughly one in seven stays lasted three months in 2024, compared with nearly one in five in 2025. Even counting every unrecorded end as an exit at the cutoff, which is an extreme assumption, leaves 2025 at 17.6%.

Stays that began in early 2026 appear to be shorter. But 42% were still open at the cutoff, so that comparison is not reliable, at least not yet. It is also worth noting that a stay can include facility transfers and that a recorded book-out is not necessarily a release. [Rules and full results](docs/reproduction.md#detention-stay-length).

## Where Apprehensions Occurred

![Share of arrest records by state and ICE Area of Responsibility](analysis/figures/fig7_arrest_geography.png)

Recorded apprehensions are geographically concentrated, although they became somewhat less concentrated in Texas. By state, Texas's share fell from 27.3% to 25.7%, while Florida's rose from 7.4% to 10.1% and Georgia's from 2.2% to 3.7%. The ten largest states account for 65.8% of records in the newer period. By ICE Area of Responsibility, Miami (10.2%), New Orleans (7.9%) and Dallas (7.6%) lead, with Atlanta and Washington gaining the most share. Records at the landmark level are far more dispersed -there are 6,393 distinct labels, and the top ten account for 22.3%- and many are generic "general area" entries. As such, they reflect reporting convention as much as they reflect place. The full tables are `arrests_by_state.csv`, `arrests_by_aor.csv` and `arrests_by_landmark.csv` in `analysis/results/`.

This section uses the location of apprehension rather than the location of the detention facility, since the latter reflects bed capacity and transfers. Neither measures where people live or work.

## State-Level Associations and Uncertainty

**In the primary 2025 tests, state arrest rates showed no clear link to unemployment, GDP growth or crime.** That said, the data cannot rule out smaller effects, or meaningful effects on crime, and these associations do not establish cause and effect.

Across the four primary arrest-rate tests, none met the significance threshold after adjusting for multiple tests. A broader check across all 64 arrest exposure coefficients also found none that did, with the smallest adjusted value being .59. It should be noted that the primary tests were selected after earlier results had been inspected and are therefore exploratory. See the [coefficient chart](analysis/figures/fig6_arrest_coefficients.png) and the [methods summary](docs/methods.md).

The table shows 2025 estimates per additional 10 arrests per 100,000 residents. The ranges are pointwise 95% confidence intervals, not intervals adjusted for multiple tests, and they include both positive and negative associations. The full-controls models are a sensitivity check rather than a preferred model for a sample this small.

| Outcome | Lagged outcome only: estimate [95% CI], n | Full controls: estimate [95% CI], n |
|---|---|---|
| Real GDP growth (percentage points) | 0.021 [−0.019, 0.061], 50 | −0.031 [−0.104, 0.042], 50 |
| Unemployment change (percentage points) | 0.000 [−0.018, 0.018], 50 | 0.016 [−0.018, 0.049], 50 |
| Violent crime rate change (%) | −0.444 [−1.051, 0.164], 45 | 0.123 [−0.703, 0.948], 45 |
| Property crime rate change (%) | −0.151 [−0.573, 0.270], 44 | −0.016 [−0.773, 0.741], 44 |

With only 44–50 states, these models have limited precision. The monthly panel below attempts to make more use of the data.

### Monthly state panel

To get more than one observation per state, I built a panel of the 50 states by month, from January 2023 through February 2026, for 1,900 state-months in all. State fixed effects compare each state with itself over time, while month fixed effects remove national swings and seasonality. GDP is left out because the state GDP source is only annual.

Each estimate is the change in the outcome associated with the median state's rise in arrests from 2024 to 2025 (3.38 more arrests per 100,000 residents per month), using the previous month's arrests. Intervals are 95% and clustered by state.

| Outcome | Change at typical rise [95% CI] | State-months | Smallest change the design can reliably detect |
|---|---|---:|---:|
| Unemployment rate (percentage points) | 0.012 [−0.024, 0.049] | 1,800 | 0.05 |
| Violent crime rate (%) | −2.3 [−5.1, 0.5] | 1,665 | 3.9 |
| Property crime rate (%) | −0.9 [−2.3, 0.5] | 1,628 | 2.0 |

For unemployment, the panel does what the annual models could not. On the same arrest contrast, it can detect a change half the size (0.07 points against 0.14), and its interval rules out an increase larger than roughly 0.05 points for a typical state. For crime, there is little gain because monthly crime counts are noisy. The property-crime limit falls from 3.2% to 2.6%, while the violent-crime limit actually gets slightly worse, 5.2% against 4.7%. And these are still associations. States where arrests rose faster in a given month may differ in other ways that also move these outcomes.

### One-year-lagged arrest rates

As an exploratory comparison, 2024 arrest rates were related to 2025 outcomes, adjusting for the 2024 outcome level. Estimates per 10 arrests per 100,000 residents are:

| 2025 outcome | Estimate [95% CI] | States |
|---|---:|---:|
| Real GDP growth (percentage points) | 0.056 [−0.034, 0.146] | 50 |
| Unemployment change (percentage points) | −0.011 [−0.064, 0.042] | 50 |
| Violent crime rate change (%) | −0.601 [−1.830, 0.628] | 45 |
| Property crime rate change (%) | −0.181 [−0.951, 0.589] | 44 |

These intervals are wide enough to include associations in either direction. A separate 2023→2024 comparison is also inconclusive. The annual outcome changes overlap the exposure year, and lagging does not eliminate confounding or reverse causality. Complete 2026 outcomes are unavailable, so this does **not** test delayed effects of the 2025 arrest surge.

## Methods and Limitations

Arrests are records, not people or removals, and apprehension locations are not necessarily residences or workplaces. The 2025 split is a calendar-year comparison, not a design built around the date of an intervention. Detention estimates depend on assumptions about missing book-outs, and the analysis does not report release rates.

The state models are descriptive. Incomplete crime coverage, confounding and possible reverse causality all limit how they can be interpreted, and the annual models have small samples. The [methods summary](docs/methods.md) covers definitions and limitations on one page and links to the full reference.

**Conclusion:** The increase in enforcement is well supported descriptively. But this dataset does not establish a reliable state-level association with economic or crime outcomes, and it can neither confirm nor refute the causal economic effects of deportation.
