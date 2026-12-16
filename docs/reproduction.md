# Methods reference and reproduction

This is the full reference. For a one-page overview, it is best to read
[Methods in brief](methods.md) first.

Start with [setup](#setup) and [reproduction](#reproduce-published-results).
For details, see [cohorts](#cohorts-and-denominators),
[research design](#research-design-and-uncertainty),
[monthly state panel](#monthly-state-panel),
[sources](#sources-and-frozen-retrieval), [forecasts](#portfolio-examples),
[facility activity](#recorded-facility-activity-changes), and
[stay length](#detention-stay-length).

## Setup 

Use Python 3.11 or 3.12. Direct dependencies are pinned, but transitive
dependencies are not locked.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python analysis/06_figures.py
```

Tests and figures use synthetic fixtures and committed result tables; neither
requires raw LFS data. The sections below document sources, model specifications,
tables, and limitations.

To regenerate the raw-to-analysis arrest cleaning figure and its count table,
hydrate the arrest CSV first, then run `PYTHONPATH=analysis python -m arrest_cleaning`.

## Reproduce published results

The published analysis uses the six July 24, 2026 CSVs listed with hashes,
sizes and an immutable source revision in the
[input manifest](../analysis/tools/published_inputs.json). The default downloader
fetches and verifies all six files, including the two detention-stay inputs
needed for the record-level detention-flow experiment; all inputs total about
3.42 GB. Use at least 8 GB RAM and 8 GB free disk; secondary inputs also
require network access. For the forecast stage, install Docker and use a local
Linux AMD64 container (the pinned image and wheels target `linux/amd64`).

```bash
python analysis/tools/download_data.py
docker build --platform linux/amd64 -t ice-data-forecast analysis/forecast-container
unset ICE_DATA_DIR
PYTHONPATH=analysis python analysis/reproduce.py --forecast-image ice-data-forecast --work-dir /tmp/ice-reproduction
```

The workspace must not already exist. The runner verifies the published-input
checksums, uses a fresh secondary-input cache, runs scripts 01–05, the arrest
cleaning summary and all three forecast pipelines, downloads the pinned
published ADP source, and regenerates the detention interval audit and monthly
ADP series. It compares every result CSV in Git HEAD, ignoring row order and
using absolute numeric tolerance 1e-6. Logs and regenerated tables stay in the
workspace; tracked results are not overwritten. A successful full-data
comparison prints a `PASS` message. The Docker image pins Python and
hash-verifies the forecast dependencies, fixes the BLAS kernel and limits
numerical CPU dispatch. Only the ADP forecast runs in the container; other
stages use the host Python environment. Without `--forecast-image`, the
forecast uses host libraries and may differ because the ETS optimizer is
sensitive to numerical-library variations. Repeated container runs matched on
the machine used for regeneration; other machines are not guaranteed to match.

The full reproduction completed successfully from this checkout: `PASS: all
45 result tables match (absolute numeric tolerance 1e-6)`. It reproduced
published headline statistics and tables against commit
`66335bb53db8a2e486ee2fed124732faca6adb02`. The two monthly-panel tables
(`state_month_panel`, `state_month_regressions`) were added later and were
generated from the hydrated arrest CSV and the committed `state_year_panel` and
`arrest_mde` tables; they have not yet been through a full runner pass.


Alternatively, hydrate and verify the same LFS objects:

```bash
git lfs install
git lfs pull --include="data/arrests_2026-07-24.csv,data/detention_stints*.csv,data/detention_stays_2026-07-24_part*.csv" --exclude=""
python analysis/tools/download_data.py --verify-only
```

For manual regeneration, which overwrites working-tree outputs:

```bash
unset ICE_DATA_DIR
python analysis/01_geo_detention_analysis.py
python analysis/02_geo_regressions.py
python analysis/03_facility_changes.py
python analysis/04_arrest_locations.py
python analysis/05_arrest_regressions.py
python analysis/state_month_panel.py
python analysis/forecast_arrests.py
python analysis/tools/download_official_adp.py
python analysis/audit_detention_intervals.py
python analysis/07_monthly_adp.py
python analysis/forecast_adp.py
python analysis/forecast_detention_flows.py
python analysis/06_figures.py
```

Arrests are observed through March 10, 2026; detention is observed through
March 11. March 11 has one arrest and is excluded as a partial day; a stray
September 2026 arrest is also excluded.

The alternative `python analysis/tools/download_data.py --source alternative` fetches
a pinned July 6 parquet revision, not the published CSVs. Set
`ICE_DATA_DIR="$PWD/data/raw"` to use it; it cannot reproduce published numbers.
The DuckDB alternative is
`python analysis/04_arrest_locations.py --engine duckdb --output-dir /tmp/ice-sql-results`.
Forecasts are run with `python analysis/forecast_arrests.py` and
`python analysis/forecast_adp.py`; their backtests and limitations are in
[portfolio examples](#portfolio-examples).

## Dashboard

```bash
streamlit run analysis/dashboard.py --browser.gatherUsageStats=false
```

The dashboard reads committed aggregate tables; no individual records are needed. A hosted copy runs at <https://micahth-ice-data.streamlit.app> (Streamlit Community Cloud, Python 3.11, dependencies in `analysis/requirements.txt`). Community Cloud puts apps to sleep after about 12 hours without a visitor, so the [keep-awake workflow](../.github/workflows/keep-dashboard-awake.yml) opens the app in a headless browser every six hours and presses the wake-up button if the sleep page is showing.

## Design rationale

- **Uncertainty:** Single-year state regressions use HC3 because
  heteroskedasticity and high-leverage states can distort ordinary OLS standard
  errors in a small sample. Repeated-state models cluster by state to allow
  within-state correlation. Neither method removes confounding.
- **Open detention records:** The primary ADP rule censors unknown ends only
  for stints booked in from 2025 onward, because older open records may be
  incomplete. Censoring or excluding all open records tests sensitivity to
  that choice; neither alternative is necessarily correct or a confidence
  bound. The [stay-length analysis](#detention-stay-length)
  uses stays rather than facility stints.
- **Forecast baseline:** Expanding-window backtests compare models with the
  last observed month so that extra complexity must improve on a simple,
  available prediction. The fitted models did not beat that baseline over the
  full published ADP sample; see [forecast results](#portfolio-examples).

## AI use

Copilot assisted with code, tests, and documentation. While AI did make 
recommendations that were considered, the final responsibility for any decisions 
or errors belongs to Micah Holmquist.


Code is [MIT licensed](../LICENSE); third-party data retain their own terms.

## Cohorts and denominators

| Analysis | Earlier window | Later window | Unit |
|---|---|---|---|
| Arrest descriptions | [2023-01-01, 2025-01-01): 731 days | [2025-01-01, 2026-03-11): 434 days | Deduplicated arrest record |
| Detention descriptions | [2023-01-01, 2025-01-01): 731 days | [2025-01-01, 2026-03-12): 435 days | Facility stint/overlapped bed-day |
| State regressions | Calendar 2023 and 2024 | Calendar 2025 only | State-year, 50 states |

The exports are dated July 24, 2026; that is not their event cutoff. Arrests on March 11 (one record) and September 17 (one stray record) are excluded. Detention includes March 11. The calendar split aligns complete outcome years; it does not isolate the January 20 inauguration. Annual models omit 2026 rather than treating its partial year as complete.

Arrest counts are not unique people, detention counts or completed removals. `arrest_criminality.csv` measures criminality **at arrest**. `overall.csv` measures criminality **at facility book-in**, counting transfers as additional stints: its convicted-category share is 30.9% → 32.6%, a different population and denominator from the arrest share of 43.0% → 33.1%. Neither describes a residence-level conviction rate.

`ice_lib.py` supplies interval rules to both detention scripts: facility book-out, then stay book-out, then censoring at March 12 for unknown ends on stints starting in 2025 or later. ADP uses those built intervals, including a stay-level book-out fallback when the facility stint has no book-out. Completed facility-stint duration summaries use only the stint-level book-out: a stay can continue after a transfer, so its end is not necessarily the end of the individual facility stint. Older unknown ends (1,049 records) are excluded from ADP. This asymmetric censoring is an explicit measurement assumption and can bias period differences if older open records represent real ongoing detention. Missing starts and negative intervals are flagged and excluded. Windows are half-open; ADP is overlapped bed-days / actual days, and book-ins are annualized using 365.25 / actual days.

For example, in the 435-day window from January 1, 2025 through March 11,
2026, a stint from March 1 to March 11, 2025 contributes 10 bed-days; a
June 1, 2025 stint with no known end contributes 284 bed-days under the
cutoff rule; and an open stint beginning in 2023 is excluded. Together those
three hypothetical records contribute (10 + 284) / 435 = 0.68 ADP.

`01_geo_detention_analysis.py` also generates [detention_censoring_sensitivity.csv](../analysis/results/detention_censoring_sensitivity.csv): national ADP for both comparison eras and each annual/partial-year window under `primary` (the existing rule), `censor_all` (all unknown ends censored through March 11), and `exclude_all` (all unknown ends excluded). An open record means both facility and stay book-out are missing; known stay book-outs remain valid fallback ends in every specification. Deduplication, cutoff, window lengths, missing-start exclusions and negative-interval checks are unchanged. Older open stints can contribute to later windows under `censor_all`, not only their booking year. The CSV includes ADP and absolute/percentage differences from the primary estimate in the same window; a zero primary ADP yields an undefined (blank) percentage difference.

### Detention-censoring sensitivity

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

The alternatives probe dependence on the unknown-end assumption; neither is necessarily more correct, and they are not confidence bounds. Censoring all open records raises newer-period ADP by 1.9% relative to primary; excluding all lowers it by 18.3%. The 2026 YTD estimate is especially sensitive: excluding open records lowers it by 53.4% and reverses the apparent increase from 2025. This exclusion omits ongoing detention near the cutoff, while censoring all may overstate detention if older unknown ends reflect missing documentation rather than continuous custody. Geographic/operator estimates and regression models retain the primary specification; this check does not establish their robustness under alternative censoring.

The generated [`duration_observation_counts.csv`](../analysis/results/duration_observation_counts.csv) reports the duration denominators by era. Of the 1,089,047 earlier-period and 1,355,745 later-period book-ins, 0 and 1, respectively, have a valid stay-level end but no stint-level end; those records can contribute to ADP but not completed-stint duration summaries. Another 1,042 and 60,582, respectively, have no valid stint-level duration for other missing/invalid-end reasons. Mean and median completed facility-stint durations are conditional on a known valid stint-level end. Transfers split a person's stay into multiple stints; right-censoring and the partial final period make comparisons selective. No release-rate comparison or change in release probability is reported.

Facility county → OMB CBSA and Census region. Known county without a CBSA is non-CBSA; unknown county is retained as unmapped. State/location and inferred operator tables retain unknown classifications for reconciliation. Per-capita ADP uses facility-location population, not detainee residence. Earlier-era population is the mean of 2023 and 2024; later-era and 2026 use 2025. This is not a population-time-weighted rate.

## Research design and uncertainty

Labor supply and demand, production complementarities, consumer demand, targeting and adjustment over time can all shape observed outcomes. East et al. (2023), [The Labor Market Effects of Immigration Enforcement](https://doi.org/10.1086/721152), studied a different intervention, period, unit and outcomes; their causal findings cannot be transferred to this descriptive state-level analysis. GDP growth is exploratory, unemployment is closer to the labor-market question, and wages/fiscal outcomes are not observed. Crime regressions describe a separate association, without identifying whether enforcement changes crime or responds to it.

Primary association models (`M0`) include exposure per 10/100k, the lagged outcome and, for repeated years, year fixed effects. They are parsimonious descriptions, not causal estimates or state-fixed-effects models. `M1` is bivariate; `M2` adds log population, log density, population growth, log income, bachelor's share, Hispanic share, median age, 2024 Republican vote share and lagged change in ages-15–29 share. Controls describe scale, urbanization, socioeconomic context, demographic composition and political context; their choice was exploratory, not preregistered. Static ACS and 2024 vote measures cannot be interpreted as wholly pre-treatment controls for 2023.

Additional models use exposure changes, era interactions, operator/facility-location components or detention as an arrest-model control. The interaction specification uses an era indicator rather than year fixed effects and is especially vulnerable to omitted year shocks. Models of crime outcomes use lagged crime levels; GDP uses lagged log real GDP per capita, unemployment its lagged level. The arrest FBI check omits the unavailable lagged FBI level; the detention check reconstructs it.

OLS drops incomplete cases explicitly through the formula design. Single-observation-per-state samples use **HC3 robust SEs and residual-df t intervals**. Repeated-state samples use **state-clustered SEs and cluster-df t intervals** with finite-sample correction. Regression outputs include `n`, `n_states`, `n_parameters`, `df_resid`, `cov_type`, coefficient, SE, p-value and pointwise 95% bounds, plus maximum Cook's distance and leverage with the corresponding state/year. Influence diagnostics flag observations for review; they do not automatically exclude data. Unidentified/saturated models fail explicitly.

The 2025 arrest reduced-control and full-control models both use 50 observations for GDP/unemployment, 45 for violent crime and 44 for property crime; full controls estimate 12 parameters. All nine controls are finite for every state in every panel year. Remaining crime gaps are outcome-source coverage: AK, DE, ME, SD and WV for violent crime, plus NM for property crime. Report intervals—not nonsignificance alone—define the observed uncertainty. Excluding Texas (highest 2025 arrest rate) is an influence sensitivity, not a license to remove inconvenient observations. The detention scatter labels Louisiana and shows correlations with and without it; its symlog x-axis changes display spacing, not the modeled exposure.

**Corrected election coverage:** the old source-wide `mode == "TOTAL"` filter removed ID, NC, RI, UT, WA, WI, WV and WY because their returns have missing mode (no voting-method breakdown). `republican_vote_share` now selects TOTAL rows within each state, falling back only to missing-mode rows where that state has no totals. Election shares cover all 51 jurisdictions, including DC, although the detention-derived analysis panel contains 50 states. The corrected full-control 2025 arrest sample sizes are 50/50/45/44, formerly 42/42/38/37. `require_control_coverage` runs before both regression scripts fit any models and fails with state/year/column details for any missing or nonfinite control. Synthetic mixed-mode tests and a committed-panel contract protect this invariant.

**Primary testing family:** exactly four outcomes × the 2025 (`New`) lagged-outcome (`M0`) exposure coefficient, separately for arrests and detention. This revised analysis plan was defined after examining earlier results, not preregistered. Only those four rows per analysis receive `q_bh`; the other 60 arrest exposure terms, other eras, bivariate/full-control specifications, differences, interactions, Texas exclusion and FBI checks are sensitivity analyses with unadjusted p-values and blank q-values. `inference_family` distinguishes primary, sensitivity and control rows. No primary arrest q-value is below .10. Repeated specifications are dependent; nominal-significance counts must not be read as independent chance experiments. Pointwise intervals are not BH-adjusted confidence regions. Exploratory correlation Pearson and Spearman families remain adjusted separately within each analysis; regional correlations pooling two years have dependent state observations, so their ordinary correlation p-values are only exploratory.

**All-exposure BH sensitivity (`q_bh_all_exposure`):** because the primary family was defined post-hoc, each regression table also reports Benjamini–Hochberg applied across *every* exposure coefficient (64 arrest terms, 152 detention terms)—the broadest family, which cannot have been narrowed after inspecting results. Adjustments use unrounded model p-values; p- and q-values are then rounded to five decimal places for export. For arrests none reach q < .10 (smallest .59), so the null primary conclusion is not an artifact of the family definition. For detention the four primary 2025 lagged-outcome tests likewise stay null (q ≈ .85–.90), but the broad family does flag four `Old`-era component and FBI-check terms (`det_corecivic10`/`det_micro10` in the operator and facility-location decompositions, and the `det_rate10` FBI bivariate); these are sensitivity decompositions of the pre-2025 period, not primary 2025 associations, and remain exploratory. This column supplements, and does not replace, `q_bh`.

**Detection limits:** `arrest_mde.csv` reports an approximate 80%-power minimum detectable association using nominal two-sided alpha .05: `(t(.975, residual df) + z(.80)) × HC3 SE`. Multiplying by the all-state 2025 arrest-rate IQR/10 (5.418754) gives 0.31 GDP-growth points, 0.14 unemployment-change points, 4.66% violent-crime change and 3.23% property-crime change. These retrospective, variance-conditional approximations describe design precision, not achieved power or a prospective power analysis. They do not account for BH selection, and multiplicity generally raises detection requirements. Only one post-period year and 44–50 states constrain detection of modest associations.

Same-year arrests can respond to local economic deterioration or crime changes; this specific reverse-causality mechanism is not eliminated by controlling for lagged outcomes.

**Exploratory one-year exposure lag:** `05_arrest_regressions.py` writes `arrest_lag_regressions.csv`, comparing each state's arrest rate in year t−1 with outcomes in year t for 2023→2024 and 2024→2025. It matches actual calendar years, not the preceding available row. For each of four outcomes and each pair of years it fits a bivariate model and a model adjusting for the outcome level at the end of t−1 (log real GDP per capita for GDP, unemployment rate for unemployment, and crime rate for crime). Each is a separate state cross-section with HC3 standard errors and residual-df t intervals. The table reports 16 exposure coefficients with Benjamini–Hochberg q-values across all 16 exploratory tests, separate from the existing same-year primary and sensitivity families. Confidence intervals are pointwise, not multiplicity-adjusted.

The reported change from t−1 to t overlaps the exposure year rather than measuring an entirely subsequent period. The lagged outcome control can itself have been affected by exposure, and omitted factors, earlier trends and enforcement targeting can still confound the association. Arrest location may differ from residence or workplace, and crime coverage is incomplete. Neither nonsignificance nor this lag establishes no effect or resolves reverse causality. Outcome data end in 2025, so the 2025 surge cannot be evaluated against a full 2026 outcome year.

## Monthly state panel

The annual models have one 2025 observation per state, and so their intervals
are wide. `state_month_panel.py` uses the same arrest records at monthly
resolution: 50 states by 38 months, January 2023 through February 2026, for
1,900 state-months. March 2026 is excluded because only 10 of its days are
observed.

**Model.** For each outcome, `y[s,m] = b × arrests per 100k[s,m−1] + state effect + month effect + error`,
fit by OLS with standard errors clustered by state (49 degrees of freedom for
intervals). State effects remove every stable difference between states, so `b`
comes only from within-state changes over time. Month effects remove national
shocks and seasonality. The primary specification uses the previous month's
arrest rate so that the outcome month does not overlap the exposure month.
Two sensitivity specifications use same-month arrests, and previous-month
arrests plus a separate linear trend for each state.

**Variables.** Arrests per 100,000 residents per month use the same deduplicated
cohort and state mapping as `05`, with 2025 population reused for 2026.
Unemployment is the seasonally adjusted monthly state rate from the same LAUS
sources as the annual models; October 2025 is missing from the source, so the
unemployment panel has 36 lagged months. Crime is 100 × log of the monthly
violent or property rate per 100,000 people in each state's RTCI agency sample,
so coefficients read approximately as percent changes. The same five or six
states without RTCI coverage drop out. GDP is not modeled because the pinned
BEA source is annual.

**Scaling.** Effects are reported for the median state's rise in mean monthly
arrest rate from 2024 to 2025: 3.38 arrests per 100,000 residents per month.
Detection limits use `(t(.975, 49) + z(.80)) × clustered SE`, the same
approximation as `arrest_mde.csv`. To compare designs on equal terms, the
table also scales each limit to the annual models' 25th-to-75th-percentile
contrast, converted to a monthly rate (54.2 per 100k per year = 4.52 per month).

| Outcome | Effect at typical rise [95% CI] | State-months | Detectable at typical rise | Detectable at annual contrast | Annual model |
|---|---|---:|---:|---:|---:|
| Unemployment rate (pp) | 0.012 [−0.024, 0.049] | 1,800 | 0.05 | 0.07 | 0.14 |
| Violent crime rate (%) | −2.3 [−5.1, 0.5] | 1,665 | 3.9 | 5.2 | 4.66 |
| Property crime rate (%) | −0.9 [−2.3, 0.5] | 1,628 | 2.0 | 2.6 | 3.23 |

The panel halves the unemployment detection limit. But it does not improve the
crime limits, at least not meaningfully, because month-to-month crime in a state
sample is noisy and the fixed effects throw out the between-state variation that
the annual models rely on. Adding state trends narrows the violent-crime interval
(−1.4 [−3.2, 0.4]) without changing the conclusion. All results are in `results/state_month_regressions.csv`;
the panel itself is `results/state_month_panel.csv`.

The panel does not identify causal effects. States where arrests rose faster in
a given month may have differed in other ways that also moved unemployment or
crime that month, and enforcement may well respond to local conditions rather
than the other way around. Similarly, clustering by state allows for serial
correlation within states, but not for correlation between neighboring states.

## Sources and frozen retrieval

| Input | Publisher and coverage | Retrieval/processing |
|---|---|---|
| Arrest/stay/stint CSVs | Deportation Data Project, ICE FOIA; July 24, 2026 exports | Four exact July 24 exports below; `download_data.py` verifies them by default; documentation/license in [codebook](../data/codebook.txt); event dates filtered as above |
| Optional parquet sources | [DDP ICE data catalog](https://deportationdata.org/data/ice.html), official `deportationdata/ice` repository | `download_data.py --source alternative` pins July 6, 2026 commit `bfc8b3fa7602fbf810fb811e6d07ef603e528b78`, SHA-256 and byte size per dataset; not identical to local CSV exports and not used for published reproduction |
| Facility location/attributes | Original publisher: [DDP](https://deportationdata.org/data/ice.html); retrieval: [pinned facility-data repository](https://github.com/deportationdata/ice-detention-facilities/tree/a311796374555f100435ae7578cac2a945eea5b1/data) | `facilities_latest.parquet`, `facilities_attributes.parquet`; county FIPS and type; inferred operator rules in `geo_common.py`, no verified ownership history |
| County population | Original publisher: [Census Population Estimates Program](https://www.census.gov/data/datasets/time-series/demo/popest/2020s-counties-detail.html); retrieval: [pinned mirror](https://github.com/GreatTombProductions/county-population/tree/7f0daa62f6de3adea11d6834a5a235d7d6ec98c1/data/detail) | 256 JSON shards; aggregate counties to state/region/CBSA |
| CBSA delineation | Original publisher: [OMB July 2023 List 1](https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx); retrieval: [pinned copy](https://github.com/jenniferpeebles/omb_msas_historical_delineation/blob/d3a2e5f79b471318dfea91db0c384e5e02857863/data/raw/list1_2023.xlsx) | County-to-CBSA classification |
| Real GDP | Original publisher: [BEA regional accounts](https://apps.bea.gov/itable/?ReqID=96&step=1); retrieval: [pinned copy](https://github.com/njl250/JoE-Spring-2026/blob/aa65d14ec4dd3e09b833dfe8fb0a40cc36e6ad1c/SAGDP1_ALL_AREAS_1997_2025.csv) | SAGDP1, chained 2017 dollars; year-over-year state growth and lagged real GDP per capita |
| Unemployment | Original publisher: [BLS LAUS](https://www.bls.gov/lau/data.htm); retrieval: pinned [state-election copy](https://github.com/kmazure95/us-election-county-swing/blob/1a11c45649d8aed480fd62a694bf604e6a8aee28/data/raw/bls_laus_states.json) and [datHere copy](https://github.com/dathere/bls-laus-stats/blob/ddd044bd107e4f0c0d3cfcb2439696a8274fcf46/output/stateUnemployment.csv) | Annual mean of available monthly state rates; source coverage/revisions can differ |
| Crime index | Original publisher: [AH Datalytics RTCI](https://realtimecrimeindex.com/data/#download); retrieval: [pinned RTCI repository](https://github.com/AH-Datalytics/rtci/blob/40cf8591b591eb12a0df4ad3efe7a7656ea359ea/data/Crime_Index_Reported_Crime_Trends_Jan17_Jun26.csv) | Jan 2017–Jun 2026 file; state agency sample, only 12-month years; sample-population rates, not statewide census coverage |
| FBI crime check | Original publisher: [FBI Uniform Crime Reporting Program](https://catalog.data.gov/dataset/crime-in-the-united-states); retrieval: [pinned analysis copy](https://github.com/CatalinaBedoya1/PlotlyDashboard/blob/5a96ad147364339acbe2999a95877c8a05d36b9a/FinalProject/data/fbi_state_crime-2010-2024.csv) | FBI rates 2010–2024; 2023–2024 changes; unavailable in 2025 |
| ACS demographics | Original publisher: [Census 2019–2023 ACS 5-year](https://www.census.gov/data/developers/data-sets/acs-5year/2023.html); retrieval: [pinned copy](https://github.com/kmazure95/us-election-county-swing/blob/1a11c45649d8aed480fd62a694bf604e6a8aee28/data/raw/acs_demographics.csv) | County population-weighted income/age, summed education/ethnicity counts |
| County land area | Original publisher: [Census 2024 Gazetteer](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.2024.html); retrieval: [pinned copy](https://github.com/kmazure95/us-election-county-swing/blob/1a11c45649d8aed480fd62a694bf604e6a8aee28/data/raw/gazetteer_counties.txt) | State land area |
| Election controls | Original publisher: [MIT Election Data and Science Lab](https://doi.org/10.7910/DVN/VOQCHQ); retrieval: [pinned copy](https://github.com/kmazure95/us-election-county-swing/blob/1a11c45649d8aed480fd62a694bf604e6a8aee28/data/raw/countypres_2000-2024.csv) | 2024 state vote share |
| 287(g) agreements | Original publisher: ICE 287(g) participating-agency lists; compiled by the [Deportation Data Project](https://github.com/deportationdata/ice-287g) (CC0) | `analysis/data/ice_287g_agreements.csv`: state, model and signed date parsed from `agreement_id` in `review/agreement-review.csv` at commit `97f88f46d854ada4e2233e4a6d6d015f39855045` (file SHA-256 `c3ef1fa6bbe3114ecea28eb56f54a65689d7f1e390207c70687fd5a6c9c5574f`); 3,257 agreements. Signed dates are those of each listed agreement; terminations are not used |
| Youth population | [Census civilian state age/sex estimates 2020–2024](https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/state/asrh/sc-est2024-agesex-civ.csv) | Committed ordinary CSV; ages 15–29 / total, lagged annual share change in percentage points |

`geo_common.PROVENANCE` records the original publisher/source URL, exact raw/media retrieval URL, retrieval date (2026-11-10), and SHA-256 for each single-file input. `POP_PROVENANCE` records the same source details and an aggregate SHA-256 over all 256 shard names and individual SHA-256 values. The checksummed byte-size manifest validates each input; downloads retry transient failures, report source-specific errors, and write SHA-256 sidecars for cache reuse. Secondary GitHub inputs use immutable revisions; no `main`/`HEAD` retrieval. The hosted copies are not guarantees of original-publisher accuracy, consistent revisions or comparable coverage. Checksum mismatches fail closed; when changing sources, use a fresh `GEO_CACHE`. The [DDP introductory paper](https://deportationdata.org/docs/ice/ice-data-preprint.pdf) describes the administrative records.

### Exact published inputs

The machine-readable [manifest](../analysis/tools/published_inputs.json) pins repository
`micahth/ice-data` revision `567f05f1c5bcda7fb43163487a8bd6eb8c8067eb`.
These SHA-256 values are the Git LFS object IDs of the CSV contents, not hashes
of the small pointer files:

| File in `data/` | Bytes | SHA-256 |
|---|---:|---|
| `arrests_2026-07-24.csv` | 361988909 | `e0eb4fbba2e44967d5fb4c370e4405aee63d5e2f2635316b9f7d8add6d4d366c` |
| `detention_stints_2026-07-24_part1.csv` | 821880386 | `1db44db63f8373ecefa6e852e1d9f64a5eddd78b1e98c2d99e1f6364bb11014c` |
| `detention_stints_2026-07-24_part2.csv` | 863897721 | `27af5991b593953f34bddb8339fb2ab12500afaa4df0eafb9fb78f20e6027780` |
| `detention_stints_part3.csv` | 514072292 | `dc08d7ab26193f002b1d812338a199c771abfe1310a283258926c979e6ba8999` |
| `detention_stays_2026-07-24_part1.csv` | 795049234 | `d9359f68595ebef0c4baf530e20776c8200bc8f0762de1a20a059ad84c4f84a4` |
| `detention_stays_2026-07-24_part2.csv` | 66545174 | `1e7adffd01be10d9a222fbba9a1e4b808ce999a15da3b705f93f51886cb1203c` |

`detention_stints_part3.csv` is part of the same published input set despite its
undated filename. The detention-stay files supply the record-level flow
forecast; scripts `01`–`05` do not consume them. Detainers and joined
arrest/stay files elsewhere in `data/` are not needed for full reproduction.
Exact bytes remain obtainable through this repository's Git LFS, or through
`https://media.githubusercontent.com/media/micahth/ice-data/567f05f1c5bcda7fb43163487a8bd6eb8c8067eb/data/<filename>`.
The default downloader uses that immutable URL and verifies size and SHA-256
before atomically replacing each file. No conversion from July 6 parquet is involved.

Follow the [full reproduction commands](#reproduce-published-results).
`reproduce.py` rejects `ICE_DATA_DIR`, verifies all six CSVs, isolates generated
files and all caches, runs the arrest, detention ADP and flow pipelines, and compares
regenerated tables against the committed `HEAD` tables. It also downloads the
pinned published ADP source and verifies its checksum and size. The documented
command runs the ADP forecast in a pinned Linux AMD64 container; the other
stages use host Python. See the reproduction guide for environment limitations.
Comparisons require the same filenames, columns and rows, ignoring row order,
with absolute numeric tolerance `1e-6` and no relative tolerance; this is below
the four/five-decimal rounding used for most tables. Text and missingness must
match, and integer counts cannot differ. Headline totals, daily rates and shares
are covered by `arrest_summary`, `arrest_criminality` and `overall`, alongside
the complete geographic/model tables. Synthetic tests exercise mismatch detection
without downloading records; the full raw-data check is a separate command.

## Artifact map and execution order

Use the [reproduction commands](#reproduce-published-results): run scripts `01`–`06` in order. `01` supplies inputs to `02` and `03`; `02` supplies the panel for `05`; `04` and `05` supply arrest tables for `06`. Each numbered script has a guarded `main()` entry point. `eda.py` is optional descriptive exploration of all stays sheets and the same arrest cohort, not a report generator.

The analysis scripts sit at the top of `analysis/`. Shared helpers (`geo_common.py`, `ice_lib.py` and the other `*_common.py` modules) are in `analysis/lib/`, and the download and CI-check scripts are in `analysis/tools/`.

| Script | Generated tables |
|---|---|
| `01_geo_detention_analysis.py` | `overall`, `detention_censoring_sensitivity`, `duration_observation_counts`, `by_state`, `by_region`, `by_cbsa*`, `by_operator`, geography/operator cross-tabs, facility classification/counts and population denominators |
| `02_geo_regressions.py` | `state_year_panel`, `correlations`, `regressions` |
| `03_facility_changes.py` | `facility_changes` (observed codes/activity, not ownership) |
| `04_arrest_locations.py` | `arrests_by_state/aor/landmark`, `arrest_summary`, `arrest_criminality`, `monthly_arrests` |
| `05_arrest_regressions.py` | `arrest_rate_panel`, `arrest_correlations`, `arrest_regressions`, `arrest_mde`, `arrest_lag_regressions` |
| `state_month_panel.py` | `state_month_panel`, `state_month_regressions` (run after `05`, which writes the detection-limit contrast it reuses) |
| `event_study_287g.py` | `event_study_287g_summary`, `event_study_287g_paths`, `event_study_287g_adoption` (reads `state_month_panel` and `data/ice_287g_agreements.csv`) |
| `forecast_states.py` | `state_forecast_backtest`, `state_forecast_metrics`, `state_forecast_fits` (reads `state_month_panel`) |
| `tools/check_results_current.py` | Nothing; reruns `event_study_287g.py` and `forecast_states.py` and fails if the committed CSVs differ (run in CI) |
| `tools/download_official_adp.py` | Pinned `data/ice_published_adp_monthly.csv`, `published_adp_revisions` |
| `audit_detention_intervals.py` | `detention_interval_audit` |
| `07_monthly_adp.py` | `monthly_adp_records`, `adp_series_reconciliation` |
| `forecast_arrests.py`, `forecast_adp.py`, `forecast_detention_flows.py` | Arrest, ADP, and experimental record-level flow backtests |
| `06_figures.py` | Monthly arrest chart, geography/operator charts, labeled detention scatter, arrest coefficient intervals, forecast scorecard, 287(g) event study |

All tables live in `results/` as ordinary Git CSVs. `pytest` checks synthetic cohorts, boundary/censoring cases, covariance selection against statsmodels, confidence-interval arithmetic, download failure behavior, reproduction mismatch detection, lightweight EDA/figure execution and aggregate reconciliation. CI never hydrates raw LFS or contacts data services; use `reproduce.py` for the separate full-data check.

## Portfolio examples

**SQL:** `04_arrest_locations.py --engine duckdb --output-dir /tmp/ice-sql-results` is an alternative implementation of the six arrest descriptive tables. [`sql/clean_arrests.sql`](../analysis/sql/clean_arrests.sql) handles duplicate flags, date parsing, the half-open cohort window and location normalization; [`sql/arrest_locations.sql`](../analysis/sql/arrest_locations.sql) uses conditional aggregation, a window denominator and zero-safe rate comparisons. The runner also aggregates criminality, era totals and a complete monthly calendar (including zero-record months). It reads the same original CSV or explicitly selected parquet, without sending records to an external service. Tests compare SQL to pandas on synthetic duplicate/date/location cases. Output ordering among tied locations may differ; counts, rates and shares must agree. No speed claim is made without a benchmark.

**Interactive view:** `streamlit run analysis/dashboard.py --browser.gatherUsageStats=false` from the repository root reads only committed state/AOR aggregates. Users select observation window, measure and top-location count, inspect the full table and download a CSV. Shares always use all records, not just displayed locations. Different window lengths, unknown locations and residence/record distinctions are explicit. Tests exercise both periods and both geographic levels without raw inputs.

![Forecast error relative to the last-month forecast](../analysis/figures/forecast_scorecard.png)

**Forecasting:** `python analysis/forecast_arrests.py` compares last-month, seasonal-naive (12-month lag) and log-AR(1) predictions. The initial training period is January 2023–December 2024 (24 complete months). Each of the 14 targets from January 2025–February 2026 is predicted from an expanding history ending the previous month; there is no shuffled split, future normalization, tuning or fitting on test targets. Partial March 2026 is excluded even from fitting the final March full-month projection. `arrest_forecast_backtest.csv` records the origin, training size, actual, prediction and signed error for every model/target; `arrest_forecast_metrics.csv` reports MAE/RMSE; `arrest_forecast_projection.csv` holds the next-month projections.

| Model | Held-out months | MAE (records/month) | RMSE (records/month) |
|---|---:|---:|---:|
| Last month | 14 | 3,881.2 | 4,419.0 |
| Seasonal naive | 14 | 17,487.9 | 19,452.6 |
| Log-AR(1) | 14 | 4,472.8 | 5,015.3 |

The fitted log-AR(1) model does **not** beat the last-month baseline. It fits an intercept and lagged log count by OLS using past months only; inverse-log predictions represent conditional medians, bounded at zero to respect count support. The short evaluation period spans a policy/regime shift, so these 14 origins are not independent validation replicates or evidence of deployment readiness. The March full-month projections (29,661 last-month; 18,640 seasonal; 29,730 log-AR(1)) are illustrative, not observed totals. No calibrated forecast intervals or causal interpretation are claimed. Tests perturb future and partial-month counts to ensure earlier predictions do not change.

**Detention-population forecasting (ADP):** `python analysis/forecast_adp.py` forecasts the *average daily detained population* (ADP): person-days in ICE detention in a calendar month divided by days in the month. It is a stock, not a count of unique people or of book-ins, and it is separate from the arrest forecast.

The interval audit (`analysis/results/detention_interval_audit.csv`) found
5,594 stints overlapping the next stint in their stay; only one used the
stay-end fallback. It also flags concurrent stays without removing them. The
extract's intake ramped up in 2022 and earlier months are left-truncated.
January 2023 is a conservative start after about three months of full intake;
2022-10 to 2022-12 are sensitivity months. Records ADP tracks published total
ADP (ICE plus CBP), not ICE alone. Censoring all open stints narrows but does
not close the gap; the remaining causes are untested. The published series is
the primary forecast target because it has a longer history. Its September
2025 value was pulled before month-end and may be slightly short.

The audit censored 60,582 open stints at the cutoff; censored book-ins rose
from 657 in January 2025 to 16,510 in February 2026, making recent estimates
particularly sensitive to missing ends. For the 38 complete reconciliation
months, the records-minus-published difference has a median of −935 ADP
(range −3,579 to −523); censoring all open stints narrows but does not close
the gap. Whether published ADP counts partial days differently or includes
stays absent from the extract was not tested. See the
[interval audit](../analysis/results/detention_interval_audit.csv) and
[series reconciliation](../analysis/results/adp_series_reconciliation.csv).

The published monthly table has only one vintage per month, so monthly
real-time revisions cannot be measured. Its day-weighted monthly mean matches
the latest published fiscal-year-to-date value within 1% in seven of eight
fiscal years; FY2021 differs by 1.1%. Fiscal-year-to-date revisions are in
[`published_adp_revisions.csv`](../analysis/results/published_adp_revisions.csv).
Diebold-Mariano comparisons use absolute and squared errors, a
Harvey–Leybourne–Newbold correction, two-sided p-values and at least eight
paired forecasts; they are descriptive and not multiplicity-adjusted.

- **Two sources, never combined.** *Published* ADP is ICE's detention-management statistics as parsed by the Deportation Data Project (94 months, October 2018–July 2026; `data/ice_published_adp_monthly.csv`, refreshed with `python analysis/tools/download_official_adp.py`, pinned and checksum-verified). *Records* ADP is computed from detention stints (January 2023–February 2026 after burn-in; `monthly_adp_records.csv`, from `07_monthly_adp.py`). Every forecast row carries its `source`.
- **Transfer-safe rule.** For the records series, each non-final stint ends no later than the next stint's book-in, the stay-end fallback applies only to the final stint, and overlapping intervals for one person are merged. The period ADP in `overall.csv` still uses the original rule. The Stage 1 audit finds the difference is small: clipping overlaps lowers monthly ADP by at most 0.0097%, 874 person-days across all months.
- **Reconciliation.** Over the 38 common complete months, records ADP is below published ADP in every month, by a mean of 3.29% (about 1,550 ADP). The gap widens from about 2% in 2023 to about 5% from mid-2025, while month-over-month changes correlate at 0.998. The likely reasons (hold rooms and short stays, facility scope, snapshot timing, the open-stint policy, revisions) are not tested here.
- **Design.** Baselines are last-month, seasonal-naive and a seasonal-naive-with-drift extra. Models, fixed before running, are log-AR(1), log-AR(1) with month dummies (36+ training months), damped-trend ETS on log ADP and, for records only, log-AR(1) with lagged log arrests. Each origin trains on past months only with an expanding window (36 initial months for published, 24 for records); partial months are excluded; a failed fit is kept as a row with a missing forecast and a `fit_status`. Nothing is tuned on backtest targets.
- **Intervals.** 80% and 95% bounds are empirical quantiles of each model's earlier one-step log errors, with at least 12 prior errors for published ADP or 6 for records ADP; earlier rows have no bounds.

| Published series, 57 forecasts (2021-10–2026-06) | MAE (ADP) | RMSE (ADP) | Mean error (ADP) |
|---|---:|---:|---:|
| Last month | 1,950.5 | 2,520.4 | −636.6 |
| Seasonal naive | 9,432.5 | 12,321.9 | −9,238.7 |
| Log-AR(1) | 2,080.7 | 2,642.7 | −935.0 |
| Damped-trend ETS | 2,023.8 | 2,601.7 | −128.8 |

No model beats last-month over the full published sample or in 2022–2024. Damped-trend ETS has lower MAE only from 2025 onward (2,232.4 vs 2,722.5 over 18 forecasts, MASE 0.82), and on the 14-forecast records sample (MAE 2,223.7 vs 2,479.4); the records series gets intervals for only 8 of its 14 forecasts, so its coverage (0.75 and 0.75 for last-month) is too noisy to judge. Last-month's 80% and 95% intervals cover 0.80 and 0.96 of published full-sample actuals. Diebold-Mariano tests against last-month (descriptive; no multiplicity adjustment) do not find ETS's 2025-onward gain significant (mean absolute-error gain 490.1, p = 0.130), and ETS is significantly worse in 2022–2024 (p = 0.047). Adding the arrest forecast as an input on the records series does not help (MAE 2,488.0 vs 2,479.4; p = 0.989). These forecasts come from few, serially dependent origins across a regime change, so they are not evidence of deployment readiness. The July 2026 published value is excluded as partial (the file was pulled July 11). Nothing here is causal. `adp_forecast_backtest.csv`, `adp_forecast_metrics.csv` (by source, model and period) and `adp_forecast_projection.csv` hold the outputs; `figures/monthly_adp_forecast.png` plots them.

![Monthly ADP backtest](../analysis/figures/monthly_adp_forecast.png)

#### Record-level stock-and-flow experiment

`python analysis/forecast_detention_flows.py` starts from the 1,087,417
stay-level records and merges overlapping or adjacent intervals for the same
person, avoiding transfer double-counting. Records without a person ID are
treated as separate anonymous stays. The existing primary rule excludes
2,281 open records booked before 2025 and censors later open records at the
March 11, 2026 cutoff. The monthly person-level stock-flow identity is checked
for every complete month from January 2023 through February 2026.

The expanding-window backtest starts with 24 months and evaluates 14
one-month-ahead targets (January 2025–February 2026). It forecasts entries and
exits separately using the same month one year earlier, then bootstraps paired
historical flow errors (5,000 draws) to reconstruct month-end stock and form
80%/95% intervals. Stock is compared with last-month and seasonal-naive
baselines. Flow-model stock CRPS is 2,321.9 versus 2,534.3 for last-month;
however, its MAE is worse (3,106.1 versus 2,534.3), and both interval levels
cover only 10 of 14 targets. The short, regime-shifted sample therefore gives
a mixed and under-calibrated result, not a basis for a population or capacity
projection. No forward projection is published. Outputs are
[`detention_monthly_flows.csv`](../analysis/results/detention_monthly_flows.csv),
[`detention_flow_backtest.csv`](../analysis/results/detention_flow_backtest.csv),
[`detention_flow_metrics.csv`](../analysis/results/detention_flow_metrics.csv),
and [`detention_flow_exclusions.csv`](../analysis/results/detention_flow_exclusions.csv).

## Recorded facility activity changes

`03_facility_changes.py` writes [`results/facility_changes.csv`](../analysis/results/facility_changes.csv) from deduplicated stint book-ins through March 11, 2026. The comparison date is January 20, 2025; earlier records begin in October 2022, not the facility's lifetime.

| Label | Rule |
|---|---|
| First observed booking activity after January 20, 2025. | No earlier book-ins in the observed extract; at least 25 later book-ins |
| Recent start | First observed book-in on/after July 1, 2024, at least 25 later book-ins, earlier volume below 10% of later volume |
| Stopped booking | At least 25 earlier book-ins and some later activity, but no book-ins during the final 90 days |
| Name change | Multiple recorded names under one code, with different first and last names |

The extract identifies **111 codes first observed after the comparison date** and **13 codes with no final-90-day bookings** under these rules. Labels can overlap. The classification describes observed booking activity, not facility openings; first-observed activity is not proof of a new facility, and inactivity is not proof of closure. Code changes, sparse use and reporting delays can produce these patterns.

`operator_class` comes from name/code/type heuristics in `geo_common.py`, not an ICE ownership field or independently verified contract history. No ownership changes, reopenings, named contractor events or public-news claims are inferred from these activity counts. The table retains recorded facility names; alias matches to names used in news coverage have not been established.

## Detention stay length

`survival.py` estimates how long recorded detention stays last, using
Kaplan–Meier curves by the calendar period in which the stay began. A stay can
span facility transfers, and a recorded book-out is not necessarily a release
into the community. Stays, not people, are the unit.

![Share of detention stays still open, by admission period](../analysis/figures/stay_survival_by_period.png)

### Results

The cohort has 1,001,682 stays beginning January 1, 2023 through March 11, 2026.

| Admitted in | Stays | Median days [95% CI] | Still open at 30 days | at 60 days | at 90 days |
|---|---:|---:|---:|---:|---:|
| 2023 | 274,138 | 27.8 [27.7, 27.9] | 46.9% | 22.7% | 12.6% |
| 2024 | 277,547 | 28.7 [28.5, 28.8] | 48.3% | 23.5% | 14.2% |
| 2025 | 370,158 | 28.1 [28.0, 28.2] | 48.2% | 28.7% | 18.7% |
| 2026 to Mar 11 | 79,839 | 23.9 [23.6, 24.2] | 43.9% | 24.1% | — |

**The typical stay did not change.** In every full year, half of stays ended
within about four weeks, and the share still open at 30 days was essentially
the same in 2024 and 2025 (48.3% and 48.2%).

**Longer stays became more common.** Compared with 2024, the share of 2025 stays
still open at 60 days was 5.2 percentage points higher [5.0, 5.4], and at 90
days 4.5 points higher [4.3, 4.6]. To put it another way, roughly one in seven
2024 stays lasted three months, compared with nearly one in five in 2025. Over the first
60 days, 2025 stays averaged 0.7 more days in custody [0.6, 0.8] (restricted
mean 31.2 versus 30.5 days).

**Early 2026 is hard to read.** 2026 admissions had a shorter median (23.9 days).
But 42% were still open at the cutoff, and none can be followed past roughly 70
days.

Intervals are pointwise 95% Greenwood intervals (log-log scale for single
estimates, normal for differences). They treat stays as independent, so repeat
stays by the same person make them somewhat too narrow. That said, with 270,000
or more stays per period, the intervals are narrow either way, and it is the
size of the differences that matters. Differences between periods treat the periods as
independent samples.

**Missing ends.** 2023 and 2024 stays have no censoring because the 2,220 open
records from before 2025 are excluded, the same rule as primary ADP. If every
2025 open record is instead treated as an exit at the cutoff, an extreme
assumption, 17.6% of 2025 stays are still open at 90 days, still 3.4 points above
2024. Shares at 30 and 60 days do not change, because every 2025 open record has
at least 70 days of follow-up. For 2026 the same assumption cuts the median to
14.5 days, which is why the 2026 curve should not be read as a trend.

**Why not a Cox model?** An earlier version reported a Cox hazard ratio of 1.017
per 30 days of admission date. With 450,000 stays, its p-value was roughly
10<sup>−334</sup>. But that reflected the sample size rather than a meaningful
effect, and the proportional-hazards test rejected a constant ratio in any case.
Comparing curves and reporting differences in days and percentage points
describes the same data without assuming a shape for the hazard.

Outputs are in [analysis/survival_results](../analysis/survival_results/):
`cohort_counts.csv`, `period_summary.csv` (medians, shares at 30, 60 and 90
days with intervals, and 60-day restricted means), `period_differences.csv`
(each period against 2024), `kaplan_meier_by_period.csv` (curves on a daily
grid, which `06_figures.py` plots) and `censoring_sensitivity.csv`.

### Cohort rules

Records with missing stay identifiers, invalid starts, invalid or pre-admission
ends, or missing person identifiers are excluded and counted. Repeated stay
IDs with identical person and date fields are deduplicated; conflicting fields
stop the analysis. Recorded book-outs before March 12 are exits; missing or
later book-outs are censored at the start of March 12. Open records that began
before 2025 are excluded, as in primary ADP, because an open record from 2023
is more likely a missing book-out than a stay lasting years. This is a
different unit from the stint-level ADP and duration summaries.

### Reproduce stay length

Hydrate the two July 24 stay files with Git LFS. They are separate from the four
checksum-verified published-pipeline inputs:

```bash
git lfs pull --include="data/detention_stays_2026-07-24_part*.csv" --exclude=""
unset ICE_DATA_DIR
python analysis/survival.py --output-dir analysis/survival_results
python analysis/06_figures.py
```

The files used here are pinned at repository revision
`567f05f1c5bcda7fb43163487a8bd6eb8c8067eb`. Their LFS SHA-256 hashes are
`d9359f68595ebef0c4baf530e20776c8200bc8f0762de1a20a059ad84c4f84a4` (part 1)
and `1e7adffd01be10d9a222fbba9a1e4b808ce999a15da3b705f93f51886cb1203c`
(part 2). An alternative parquet source can be selected with `ICE_DATA_DIR`,
but it is a different data vintage and will not reproduce these numbers.
