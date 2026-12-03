# Recorded arrests nearly tripled from 2024 to 2025

Micah Holmquist | Deportation Data Project CSV exports dated July 24, 2026

**Recorded arrests nearly tripled, from 110,108 in 2024 to 317,032 in 2025.**
These are arrest records, not unique people or completed removals.

## Question and motivation

How did ICE arrest and detention activity change, and did states with higher arrest rates also experience different economic or crime trends?

The labor-market effects of enforcement are an empirical question, not a one-direction prediction. East et al. find that Secure Communities reduced employment among likely undocumented immigrants and U.S.-born workers, illustrating how labor-market responses can differ from a simple competition story ([Journal of Labor Economics, 2023](https://doi.org/10.1086/721152)). This project asks a narrower descriptive question: whether **state arrest intensity is associated with annual state outcome changes**. Arrests do not identify workers removed from employment.

## Main findings

| Calendar period | Arrest records | Observed days | Records per day |
|---|---:|---:|---:|
| 2023 | 152,221 | 365 | 417.0 |
| 2024 | 110,108 | 366 | 300.8 |
| 2025 | 317,032 | 365 | 868.6 |
| 2026 through March 10 (partial) | 77,558 | 69 | 1,124.0 |

The 2025 daily pace was 188.7% above 2024, after a 27.9% decline in 2024
from 2023. The partial 2026 pace is not directly comparable to a full year
without accounting for seasonality; these are records, not unique people.

The following longer-window comparison provides criminality and geography context:

| Measure | 2023–2024 | Jan 2025–Mar 10, 2026 |
|---|---:|---:|
| Included arrest records | 262,329 | 394,590 |
| Window length | 731 days | 434 days |
| Arrests per day | 358.9 | 909.2 |
| Convicted-criminal arrest records per day | 154.2 | 301.4 |
| Convicted-criminal share of arrest records | 43.0% | 33.1% |
| Pending-charge share of arrest records | 17.4% | 29.0% |

Daily arrest pace increased **153%**; monthly arrests peaked at **39,829 in December 2025**. Texas accounted for 25.7% of newer-period arrests. Differences describe recorded apprehension locations, not arrestees' residences. Criminality categories describe arrest records, not unique detainees or proven effects on crime.

The daily-rate comparison normalizes the unequal observation windows but does not control for seasonal patterns. The monthly series below places 2025–2026 alongside the historical calendar-month pattern; 2026 March is partial and shown as a rate using its 10 observed days.

![Monthly arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

National detention average daily population (ADP) increased from **33.6k to 55.1k**, using a detention window ending March **11**, 2026 (435 newer-period days). Facility ADP per resident rose in every region; rural facilities held about 78.4 detainees per 100,000 local residents versus 10.9 in metropolitan counties. These measure where facilities hold people, **not local residents' likelihood of detention**. Operator classifications are inferred, not verified ownership records.

### Detention-censoring sensitivity

The primary specification excludes 1,049 older open facility stints and censors 60,582 qualifying newer open stints through March 11, 2026 (exclusive interval end March 12). Here, "open" means neither a facility nor a stay book-out is known. The alternatives change only that treatment, keeping the same deduplicated records, date fallback, interval validation, cutoff and window denominators.

National ADP (people, not thousands):

| Period | Primary: existing treatment | Censor all open records | Exclude all open records |
|---|---:|---:|---:|
| Old (2023-2024) | 33,571.8 | 33,705.9 | 33,571.8 |
| New (2025-Mar 2026) | 55,073.3 | 56,122.3 | 44,978.6 |
| 2023 | 30,215.4 | 30,239.1 | 30,215.4 |
| 2024 | 36,919.0 | 37,163.2 | 36,919.0 |
| 2025 | 52,997.1 | 54,046.1 | 47,719.3 |
| 2026 YTD (to Mar 11) | 65,899.2 | 66,948.2 | 30,688.2 |
| New vs. old change | +64.0% | +66.5% | +34.0% |

The newer-period increase remains positive under all three specifications, but its magnitude depends on the treatment of unknown ends. Censoring all open records raises newer-period ADP by 1.9% relative to primary; excluding all lowers it by 18.3%. The 2026 YTD estimate is especially sensitive: excluding open records lowers it by 53.4% and reverses the apparent increase from 2025. This exclusion omits ongoing detention near the cutoff, while censoring all may overstate detention if older unknown ends reflect missing documentation rather than continuous custody. Neither alternative is necessarily more correct; these are assumption checks, not confidence bounds. They assess national ADP, not robustness of geographic/operator comparisons or regression coefficients.

Source: [generated sensitivity table](analysis/results/detention_censoring_sensitivity.csv), including absolute and percentage differences from primary for every window. The [technical guide](analysis/MASTER_RESULTS.md) documents reproduction.

## Where apprehensions occurred

![Share of arrest records by state and ICE Area of Responsibility](analysis/figures/fig7_arrest_geography.png)

Recorded apprehensions are concentrated but became somewhat less concentrated in Texas. By state, Texas's share fell from 27.3% to 25.7% while Florida rose from 7.4% to 10.1% and Georgia from 2.2% to 3.7%; the ten largest states account for 65.8% of newer-period records. By ICE Area of Responsibility, Miami (10.2%), New Orleans (7.9%) and Dallas (7.6%) lead, with Atlanta and Washington gaining the most share. Landmark-level records are far more dispersed (6,393 distinct labels; top ten = 22.3%), and many are generic "general area" entries, so they reflect reporting convention as much as place. Full tables: `arrests_by_state.csv`, `arrests_by_aor.csv` and `arrests_by_landmark.csv` in `analysis/results/`.

This uses apprehension location rather than detention-facility location, which reflects bed capacity and transfers. Neither measures where people live or work.

## State-level associations and uncertainty

**State arrest rates showed no clear link to unemployment, GDP growth or crime in the primary 2025 tests.** The data cannot rule out smaller effects, or meaningful effects on crime, and these associations do not establish cause and effect.

The analysis covers 50 states in 2023–2025; crime data are available for fewer states. Across the four primary arrest-rate tests, none met the significance threshold after adjustment for multiple tests. A broader check across all 64 arrest exposure coefficients also found none; its smallest adjusted value was .59. The primary tests were chosen after earlier results were inspected, so they should be treated as exploratory. Removing Texas, the state with the highest 2025 arrest rate, did not resolve the uncertainty. See the [coefficient chart](analysis/figures/fig6_arrest_coefficients.png).

The table shows 2025 estimates per additional 10 arrests per 100,000 residents. Ranges are pointwise 95% confidence intervals, not multiplicity-adjusted intervals; they include both positive and negative associations. Full controls are a sensitivity check, not a preferred model for this small sample.

| Outcome | Lagged outcome only: estimate [95% CI], n | Full controls: estimate [95% CI], n |
|---|---|---|
| Real GDP growth (percentage points) | 0.021 [−0.019, 0.061], 50 | −0.031 [−0.104, 0.042], 50 |
| Unemployment change (percentage points) | 0.000 [−0.018, 0.018], 50 | 0.016 [−0.018, 0.049], 50 |
| Violent crime rate change (%) | −0.444 [−1.051, 0.164], 45 | 0.123 [−0.703, 0.948], 45 |
| Property crime rate change (%) | −0.151 [−0.573, 0.270], 44 | −0.016 [−0.773, 0.741], 44 |

With only 44–50 states in the 2025 tests, approximate minimum detectable associations across the middle half of state arrest rates are 0.31 percentage points of GDP growth, 0.14 points of unemployment change, 4.66% for violent crime and 3.23% for property crime. These are retrospective approximations based on the fitted models, not proof that smaller effects are absent. See the [detection-limit table](analysis/results/arrest_mde.csv) and [technical guide](analysis/MASTER_RESULTS.md) for methods and results.

An earlier election-data filter omitted eight states from some controls. The corrected selection restores all 50 states' controls; the full-control economic samples increased from 42 to 50, while the primary estimates did not change.

### Detention-population forecast

A one-month-ahead forecast of the average daily detained population (ADP) did not beat the last-month baseline over the full published sample (mean absolute error 1,950.5 for last-month vs 2,023.8 for the best fitted model, damped-trend ETS). ETS did better only in 2025 onward, over 18 forecasts. Record-level ADP is 3.29% below ICE's published ADP on average, so the two series are reported separately. Details are in the [technical guide](analysis/MASTER_RESULTS.md#portfolio-examples).

## Methods and limitations

Arrest counts are deduplicated records, not unique people or completed removals; apprehension location need not be residence or workplace. The January 1, 2025 split is a calendar-year comparison, not an intervention-date design. March 2026 is partial, and regression models omit partial-year 2026.

Detention ADP is overlapping bed-days divided by actual window days; when a facility-stint book-out is missing, ADP intervals may use the stay-level book-out. The sensitivity table above compares the primary rule—which censors qualifying open stints at March 12, 2026 and excludes 1,049 older open records—with censoring or excluding all open records. Completed facility-stint durations use only the stint-level book-out, since a stay can continue beyond a transfer. In the earlier and later windows, 0 and 1 book-ins, respectively, had only a valid stay-level end and therefore were excluded from completed-duration summaries (see [`duration_observation_counts.csv`](analysis/results/duration_observation_counts.csv) for the full denominator breakdown). No release-rate comparison is reported because censoring makes it unreliable.

The primary models are parsimonious; full-control models are a sensitivity check. Single-year models use HC3 intervals, and repeated-state models use state-clustered inference. Intervals are pointwise, not multiplicity-adjusted. Small samples, confounding, model dependence, incomplete crime coverage, and unobserved employment limit interpretation; the [technical guide](analysis/MASTER_RESULTS.md) documents specifications and data handling.

Same-year arrests may respond to local economic deterioration or crime changes, rather than precede them; this reverse-causality mechanism is not removed by lagged outcome controls.

**Conclusion:** the enforcement increase is well supported descriptively. This dataset does not establish a reliable state-level economic or crime association, and cannot confirm or refute the causal economic effects of deportation.
