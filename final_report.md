# Recorded arrests nearly tripled from 2024 to 2025

## So what?

ICE arrest records nearly tripled from 2024 to 2025, and the detention population also grew. State comparisons found no clear link between arrest rates and crime or economic changes. Forecasts did not beat a simple estimate based on the previous month, so this report describes recent activity rather than reliably predicting what comes next.

Micah Holmquist | Deportation Data Project CSV exports dated July 24, 2026

**Recorded arrests nearly tripled, from 110,108 in 2024 to 317,032 in 2025.**
These are arrest records, not unique people or completed removals.

## Main findings

Arrest activity rose sharply in 2025, and detention populations grew across all regions. The analysis did not find a clear state-level association between arrest rates and economic or crime outcomes. These descriptive comparisons do not establish cause and effect.

| Calendar period | Arrest records | Observed days | Records per day |
|---|---:|---:|---:|
| 2023 | 152,221 | 365 | 417.0 |
| 2024 | 110,108 | 366 | 300.8 |
| 2025 | 317,032 | 365 | 868.6 |
| 2026 through March 10 (partial) | 77,558 | 69 | 1,124.0 |

The 2025 daily pace was 188.7% above 2024, after a 27.9% decline in 2024 from 2023. The partial 2026 pace is not seasonally adjusted.

### From raw rows to the analysis cohort

Of 713,464 raw rows, 8,178 duplicate-flagged rows and 48,367 records outside the analysis window were excluded, leaving **656,919 records** for analysis. No records had missing or invalid dates. The figure shows each step.

![Waterfall chart of raw arrest rows, exclusions, and final analysis cohort](analysis/figures/arrest_cleaning_flow.png)

Counts: [cleaning-flow table](analysis/results/arrest_cleaning_flow.csv). To regenerate the table and figure after hydrating the published arrest CSV, run `PYTHONPATH=analysis python -m arrest_cleaning`.

The following longer-window comparison provides criminality and geography context:

| Measure | 2023–2024 | Jan 2025–Mar 10, 2026 |
|---|---:|---:|
| Included arrest records | 262,329 | 394,590 |
| Window length | 731 days | 434 days |
| Arrests per day | 358.9 | 909.2 |
| Convicted-criminal arrest records per day | 154.2 | 301.4 |
| Convicted-criminal share of arrest records | 43.0% | 33.1% |
| Pending-charge share of arrest records | 17.4% | 29.0% |

Daily arrest pace increased **153%**; monthly arrests peaked at **39,829 in December 2025**. The convicted-criminal share fell even as the daily count rose.

The chart compares calendar months; March 2026 uses its 10 observed days.

![Monthly arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

National detention average daily population (ADP) increased from **33.6k to 55.1k**, comparing 2023–2024 with January 2025–March 11, 2026. Facility ADP per resident rose in every region; rural facilities held about 78.4 detainees per 100,000 local residents versus 10.9 in metropolitan counties. This measures where people are held, not local residents' likelihood of detention.

### Detention-censoring sensitivity

The increase in national ADP remains positive under three treatments of records with unknown ends, but ranges from **34.0% to 66.5%**; the primary estimate is **64.0%**. The partial 2026 estimate is especially sensitive. These are assumption checks, not confidence bounds, and do not test geographic or model estimates. See the [full sensitivity table and rules](docs/reproduction.md#detention-censoring-sensitivity).

## Where apprehensions occurred

![Share of arrest records by state and ICE Area of Responsibility](analysis/figures/fig7_arrest_geography.png)

Recorded apprehensions are concentrated but became somewhat less concentrated in Texas. By state, Texas's share fell from 27.3% to 25.7% while Florida rose from 7.4% to 10.1% and Georgia from 2.2% to 3.7%; the ten largest states account for 65.8% of newer-period records. By ICE Area of Responsibility, Miami (10.2%), New Orleans (7.9%) and Dallas (7.6%) lead, with Atlanta and Washington gaining the most share. Landmark-level records are far more dispersed (6,393 distinct labels; top ten = 22.3%), and many are generic "general area" entries, so they reflect reporting convention as much as place. Full tables: `arrests_by_state.csv`, `arrests_by_aor.csv` and `arrests_by_landmark.csv` in `analysis/results/`.

This uses apprehension location rather than detention-facility location, which reflects bed capacity and transfers. Neither measures where people live or work.

## State-level associations and uncertainty

**State arrest rates showed no clear link to unemployment, GDP growth or crime in the primary 2025 tests.** The data cannot rule out smaller effects, or meaningful effects on crime, and these associations do not establish cause and effect.

Across the four primary arrest-rate tests, none met the significance threshold after adjustment for multiple tests. A broader check across all 64 arrest exposure coefficients also found none; its smallest adjusted value was .59. The primary tests were selected after earlier results were inspected and are exploratory. See the [coefficient chart](analysis/figures/fig6_arrest_coefficients.png) and [research design](docs/reproduction.md#research-design-and-uncertainty).

The table shows 2025 estimates per additional 10 arrests per 100,000 residents. Ranges are pointwise 95% confidence intervals, not multiplicity-adjusted intervals; they include both positive and negative associations. Full controls are a sensitivity check, not a preferred model for this small sample.

| Outcome | Lagged outcome only: estimate [95% CI], n | Full controls: estimate [95% CI], n |
|---|---|---|
| Real GDP growth (percentage points) | 0.021 [−0.019, 0.061], 50 | −0.031 [−0.104, 0.042], 50 |
| Unemployment change (percentage points) | 0.000 [−0.018, 0.018], 50 | 0.016 [−0.018, 0.049], 50 |
| Violent crime rate change (%) | −0.444 [−1.051, 0.164], 45 | 0.123 [−0.703, 0.948], 45 |
| Property crime rate change (%) | −0.151 [−0.573, 0.270], 44 | −0.016 [−0.773, 0.741], 44 |

With only 44–50 states, the models have limited precision. Approximate detection limits and the corrected control-data coverage are detailed in the [methods guide](docs/reproduction.md#research-design-and-uncertainty).

### One-year-lagged arrest rates

As an exploratory comparison, 2024 arrest rates were related to 2025 outcomes, adjusting for the 2024 outcome level. Estimates per 10 arrests per 100,000 residents are:

| 2025 outcome | Estimate [95% CI] | States |
|---|---:|---:|
| Real GDP growth (percentage points) | 0.056 [−0.034, 0.146] | 50 |
| Unemployment change (percentage points) | −0.011 [−0.064, 0.042] | 50 |
| Violent crime rate change (%) | −0.601 [−1.830, 0.628] | 45 |
| Property crime rate change (%) | −0.181 [−0.951, 0.589] | 44 |

These intervals are wide enough to include associations in either direction. A separate 2023→2024 comparison is also inconclusive. The annual outcome changes overlap the exposure year, and lagging does not eliminate confounding or reverse causality. Complete 2026 outcomes are unavailable, so this does **not** test delayed effects of the 2025 arrest surge.

### Forecasting

The arrest forecast and primary published detention forecast did not beat a simple last-month baseline over their full evaluation periods. A few shorter detention subsets showed isolated model gains, but the experimental flow forecast was mixed and its intervals missed too often. These short backtests are not reliable operational forecasts; see the [methods guide](docs/reproduction.md#portfolio-examples) for details.

## Methods and limitations

Arrests are records, not people or removals; apprehension locations are not necessarily residences or workplaces. The 2025 split is a calendar-year comparison, not an intervention-date design. Detention estimates depend on assumptions about missing book-outs, and the analysis does not report release rates.

The state models are descriptive: small samples, incomplete crime coverage, confounding and possible reverse causality limit interpretation. Detailed definitions, uncertainty and reproduction instructions are in the [methods guide](docs/reproduction.md).

**Conclusion:** the enforcement increase is well supported descriptively. This dataset does not establish a reliable state-level economic or crime association, and cannot confirm or refute the causal economic effects of deportation.
