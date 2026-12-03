# ICE arrests and detention, 2023–2026

**Arrests nearly tripled from 2024 to 2025, while the composition of arrest records shifted.** Comparing 2023–2024 with January 2025–March 10, 2026, the share classified as convicted-criminal fell from 43.0% to 33.1%, while the share classified as pending criminal charges rose from 17.4% to 29.0%. The daily rate of convicted-criminal records still rose, from 154.2 to 301.4. These are arrest records, not unique people or completed removals.

An analysis of ICE records from the [Deportation Data Project](https://deportationdata.org/),
combining tested record-level transformations, geographic joins, and statistical inference.

![Daily arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

**Transferable work:** explicit data-quality rules, exposure-adjusted metrics, SQL/pandas
reconciliation, uncertainty reporting, and interactive communication. These techniques
also arise in utilization and experimentation analytics; this project does **not**
implement a churn model, retention analysis, or A/B-testing system.

> **Development note:** I used AI-assisted development tools to accelerate implementation,
> explore alternative approaches, and improve documentation and testing. I remained
> responsible for defining analytical requirements, evaluating methodological choices,
> validating outputs, and interpreting results.

**Portfolio case study:** [five-minute overview](CASE_STUDY.md) · [Final Report](final_report.md)

**Stack:** Python, pandas, SQL (DuckDB), Streamlit, statsmodels, Matplotlib, pytest, GitHub Actions.

**Explore:** [Case study](CASE_STUDY.md) · [Report](final_report.md) · [Methods and reproduction](docs/reproduction.md) · [SQL views](sql/README.md) · [Interactive dashboard](dashboard/README.md) · [Data source](https://deportationdata.org/data/ice.html) · [AI use](docs/reproduction.md#ai-use)

- Recorded arrests fell from 152,221 in 2023 to 110,108 in 2024, then rose to 317,032 in 2025. The daily pace rose from 300.8 in 2024 to 868.6 in 2025.
- In the partial 2026 window through March 10, 77,558 records averaged 1,124.0 per day; this is not a full-year total or seasonally adjusted comparison.
- Facility average daily population per local resident rose in every region; this measures where people are held, not where they live.
- State arrest rates showed no clear link to unemployment, GDP growth or crime in the primary 2025 tests; the data cannot rule out smaller effects, or meaningful effects on crime.

### Problem statement

How did U.S. Immigration and Customs Enforcement (ICE) arrest and detention activity
change between 2023 and March 2026, where is it concentrated, and are state arrest rates
associated with later economic or crime outcomes? The analysis uses 2023–2026 records
released by the [Deportation Data Project](https://deportationdata.org/) (administrative
records, not unique-person counts), joined with population, economic, demographic and crime data.

### Headline findings

- **Pace:** arrests per day rose from **359 to 909 (+153%)**, adjusting for unequal window lengths (not for seasonality).
- **Composition:** the convicted-criminal share of arrest records fell from **43.0% to 33.1%**; pending-charge share rose from 17.4% to 29.0%.
- **Geography:** facility average daily population per local resident rose in every region (where people are held, not a local-resident detention rate).
- **Inference:** none of the four primary 2025 lagged-outcome arrest-rate tests survives Benjamini–Hochberg adjustment at q < .10. Results are exploratory, not causal.

### Tech stack

| Layer | Tools |
|---|---|
| Data wrangling | Python 3.11/3.12, pandas, NumPy, PyArrow |
| SQL | DuckDB (`analysis/sql/`), run directly over the source CSV/parquet |
| Statistics | statsmodels (OLS, HC3/cluster-robust SEs, BH-FDR), SciPy |
| Forecasting | log-AR(1), last-month and seasonal-naive baselines, expanding-window backtests |
| Visualization | Matplotlib, seaborn, Streamlit dashboard |
| Quality | pytest on synthetic fixtures, GitHub Actions CI, Git LFS for raw data |

## Key findings

| Measure | 2023–2024 | Jan 2025–Mar 10, 2026 |
|---|---:|---:|
| Arrest records | 262,329 | 394,590 |
| Days observed | 731 | 434 |
| Arrests per day | 358.9 | 909.2 (+153%) |
| Convicted-criminal share of arrest records | 43.0% | 33.1% |
| Pending-charge share of arrest records | 17.4% | 29.0% |
| Detention average daily population | 33.6k | 55.1k |

- **Geography:** Facility ADP per local resident rose in every region. This is where
  people are held, not a local-resident detention rate.
- **Criminality:** arrest-record classifications describe people at apprehension, and
  are distinct from detention book-in categories.
- **Statistical uncertainty:** none of the four primary 2025 lagged-outcome
  arrest-rate tests survives Benjamini–Hochberg adjustment at q < .10. Other models
  are unadjusted sensitivity analyses; intervals and detection limits appear in the report.
- **Causality:** estimates are exploratory. Arrests are not completed removals, and
  employment status is not observed.
- **Annual timing:** economic comparisons use calendar-year outcomes, so the 2025
  arrest period starts January 1 rather than January 20; it is not an inauguration-date design.

## Results & visualizations

The 153% daily-rate comparison accounts for unequal window lengths; it does not adjust for seasonality. This calendar-month view places 2025–2026 alongside 2023–2024. March 2026 is partial and its rate uses 10 observed days.

![Monthly arrest pace by calendar month and year](analysis/figures/monthly_arrests_by_calendar_month.png)

| Monthly arrests over time | Facility ADP per 100k by region |
|---|---|
| ![Monthly arrests with partial March identified](analysis/figures/monthly_arrests.png) | ![Facility ADP per 100k by region](analysis/figures/fig1_region_per_capita.png) |

| 2025 facility rates vs. outcomes | Arrest-rate model estimates and confidence intervals |
|---|---|
| ![Detention and outcome scatter plots, including Louisiana sensitivity](analysis/figures/fig5_scatter_2025.png) | ![Arrest-rate estimates and 95 percent confidence intervals](analysis/figures/fig6_arrest_coefficients.png) |

| Facility ADP by operator | Top states |
|---|---|
| ![Facility ADP by operator](analysis/figures/fig3_operator_adp.png) | ![Top states](analysis/figures/fig4_top_states.png) |

| Arrest geography | ADP forecast vs. baselines |
|---|---|
| ![Arrest geography](analysis/figures/fig7_arrest_geography.png) | ![Monthly ADP forecast](analysis/figures/monthly_adp_forecast.png) |

All figures are regenerated by `python analysis/06_figures.py` from committed tables in
[`analysis/results/`](analysis/results); see also [`outputs/README.md`](outputs/README.md).

## Uncertainty-aware modeling

Every reported estimate carries an interval, and multiplicity is controlled for the
primary hypothesis family.

1. **Robust intervals.** State-level OLS uses HC3 standard errors with t-based 95% intervals
   (cluster-robust by state when states repeat), implemented in
   [`analysis/regression_common.py`](analysis/regression_common.py):
   `\hat\beta \pm t_{1-\alpha/2,\,df}\cdot \widehat{SE}_{HC3}(\hat\beta)`.
2. **Multiple testing.** The four primary outcome p-values are adjusted with
   Benjamini–Hochberg: `q_(i) = min_{j>=i} (m/j) p_(j)`, m = 4. Other models are labelled sensitivity analyses.
3. **Detectability.** Minimum detectable effects (`analysis/results/arrest_mde.csv`) show which effect sizes the sample could detect, so null results are not over-read.
4. **Influence diagnostics.** Cook's distance and leverage flag single-state drivers (e.g., Louisiana sensitivity).
5. **Forecast uncertainty.** Expanding-window, one-month-ahead backtests compare models to naive baselines.
6. **Data censoring.** Detention intervals are checked for censoring sensitivity (`analysis/results/detention_censoring_sensitivity.csv`).

```python
model = smf.ols(formula, data=data, missing="drop")
result = model.fit(cov_type="HC3", use_t=True)          # robust SEs
lower, upper = result.conf_int(alpha=0.05).loc[term]     # 95% CI
q = multipletests(p_primary, method="fdr_bh")[1]         # BH-adjusted q-values
```

## Read the analysis

- **[Case study](CASE_STUDY.md):** five-minute overview of the data problems, methods, and quality controls.
- **[Key outputs](outputs/README.md):** the four main figures with their source tables ([large-figure viewer](outputs/index.html)).
- **[SQL views](sql/README.md):** selected result tables reproduced as declarative SQL and cross-checked against the pandas pipelines.
- **[Interactive dashboard](dashboard/README.md):** a Streamlit app over the committed result tables (enforcement trend, geography, detention, model uncertainty).
- **[Tableau companion](bi/README.md):** a downloadable workbook with an embedded annual state panel.
- **[Final Report](final_report.md):** primary findings, hypothesis, estimates, intervals, and limitations.
- **[Technical guide](analysis/MASTER_RESULTS.md):** cohorts, model specifications, provenance, and generated tables.
- **[Labor-market literature](analysis/LABOR_MARKET_LITERATURE.md):** research motivating the question and distinguishing this descriptive analysis from causal studies.
- **[Facility activity notes](analysis/FACILITY_CHANGES.md):** recorded new/stopped activity is not evidence of ownership changes.
- **[DDP codebook](data/codebook.txt):** third-party source documentation.

The seven ordered scripts in `analysis/` form the main pipeline. `eda.py` is optional
exploratory analysis.

## Research questions

1. Where are ICE detention facilities and apprehensions concentrated, and how did the recorded activity change?
2. How did detention ADP and arrest pace change after normalizing for time and population?
3. Are state arrest rates associated with changes in state economic or crime outcomes?

## Analytical pipeline

```mermaid
flowchart TD
    sources["SOURCE DATA<br/>DDP FOIA records · Census · BEA · BLS · Crime data"]
    cleaning["CLEANING AND TRANSFORMATION<br/>Deduplication · Interval construction · Geographic joins"]
    implementations["ANALYTICAL IMPLEMENTATIONS<br/>Python: pandas and statistical models<br/>SQL: DuckDB and aggregations"]
    outputs["ANALYTICAL OUTPUTS<br/>Regression · Forecasting · Geographic analysis"]
    communication["COMMUNICATION<br/>Reports · Figures · Interactive dashboard"]

    sources --> cleaning --> implementations --> outputs --> communication
```

The ordered scripts use shared helper modules in `analysis/`; SQL queries live in
[`analysis/sql/`](analysis/sql), generated tables in
[`analysis/results/`](analysis/results), and figures in
[`analysis/figures/`](analysis/figures). The dashboard reads committed aggregates.

## Setup and tests

Python 3.11 or 3.12; direct Python dependencies are pinned (this is not a full
transitive lock file).

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt -r dashboard/requirements.txt
python -m pytest -q
python analysis/06_figures.py
```

Tests and chart generation use synthetic fixtures and committed result tables. They
do not download raw LFS data or call external data services. CI runs the same test and
syntax checks without hydrating the large raw inputs.

The `sql/` folder reproduces selected result tables as declarative SQL (DuckDB) and
`tests/test_sql.py` asserts the SQL output matches the pandas pipeline on the same input.

Launch the interactive dashboard (reads the committed result tables, no raw data needed):

```bash
python -m pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```

For the standalone browser dashboard and full-size figure viewer:

```bash
python dashboard/build_site.py --output site
python -m http.server 8000 --directory site
```

Open `http://localhost:8000`. Public hosting is **not yet enabled**: the current
credential cannot change the Pages setting. A repository administrator must select
**Settings > Pages > Source: GitHub Actions**. After this PR is merged, the
`Publish dashboard` workflow builds and deploys the site. Its deployment URL is the
source of truth; no live link is claimed before deployment succeeds.

## Repository structure

```text
data/                     Raw FOIA exports (LFS) and third-party codebook
analysis/                 Ordered analysis scripts, cached inputs, results, figures
notebooks/                Supplementary research and release analyses
sql/                      Declarative SQL reproductions of selected result tables
dashboard/                Streamlit app over the committed result tables
bi/                       Packaged Tableau workbook and reproducible builder
outputs/                  Landing page and large-figure viewer for the four key figures
tests/                    Synthetic tests for cohorts, intervals, models and outputs
final_report.md           Reader-facing findings
requirements.txt          Pinned direct dependencies
LICENSE                   MIT license for the project code
```

## Reproduction status

| Item | Status |
|---|---|
| Source of published results | DDP CSV exports dated July 24, 2026 (`data/`, Git LFS) |
| Exact-file download | `analysis/download_data.py` defaults to the four published CSVs at an immutable repository revision, with SHA-256 and size verification |
| Reproduction check | `analysis/reproduce.py` regenerates and compares all 30 committed CSV result tables, including headline statistics; full-data check passed |
| Alternative download | `analysis/download_data.py --source alternative` fetches the pinned July 6, 2026 parquet revision; **not byte-identical** and not a reproduction source |
| Runs without raw data | `pytest`, `analysis/06_figures.py`, and both dashboards (synthetic fixtures and committed result tables) |
| Needs raw data | Scripts `analysis/01`–`05`, which regenerate `analysis/results/` |

## Reproduce the full analysis

The published analysis uses exactly **four** July 24 CSVs: the arrest export and
all three detention-stint parts (including the undated `detention_stints_part3.csv`).
Individual filenames, SHA-256 checksums, sizes and the immutable source revision are
in the [source manifest](analysis/published_inputs.json) and
[technical guide](analysis/MASTER_RESULTS.md#exact-published-inputs).
The other raw files are not inputs to the published pipeline.

After setup, download these exact files (2.56 GB total) without needing Git LFS,
then regenerate and check the published results:

```bash
python analysis/download_data.py
unset ICE_DATA_DIR
python analysis/reproduce.py --work-dir /tmp/ice-reproduction
```

The workspace path must not already exist. The check verifies every source checksum,
uses a fresh secondary-input/cache directory, runs scripts `01`–`05` and the forecast,
and compares **all 30 result CSVs** against the Git `HEAD` snapshot. This covers
arrest counts, daily rates, criminality shares, detention ADP, panels and model
tables—not just internal reconciliation. Missing/extra tables or changed text,
counts or numeric values fail the command (absolute floating-point tolerance
`1e-6`, no relative tolerance; row order is ignored). Logs and regenerated tables
remain in the workspace; tracked outputs are never overwritten. The full check
requires network access for pinned secondary inputs and more disk/memory than
the lightweight tests; use at least 8 GB RAM and 8 GB free disk.

Alternatively, hydrate the same objects using Git LFS and verify their identity:

```bash
git lfs install
git lfs pull --include="data/arrests_2026-07-24.csv,data/detention_stints*.csv" --exclude=""
python analysis/download_data.py --verify-only
```

For manual execution (overwrites working-tree outputs), run:

```bash
unset ICE_DATA_DIR
python analysis/01_geo_detention_analysis.py
python analysis/02_geo_regressions.py
python analysis/03_facility_changes.py
python analysis/04_arrest_locations.py
python analysis/05_arrest_regressions.py
python analysis/06_figures.py
```

The July 24, 2026 extraction date differs from the event cutoff: arrest analysis
includes dates through March 10; detention analysis includes March 11. March 11 has
one arrest record and is excluded as a partial day; one stray September 2026 arrest
record is excluded as well.

### Alternative source: July 6 parquet (not published-result reproduction)

For exploratory analysis of a different source revision, use:

```bash
python analysis/download_data.py --source alternative
export ICE_DATA_DIR="$PWD/data/raw"
```

It retrieves a pinned July 6, 2026 source revision; those data are **not byte-identical
to the July 24 CSV extracts**, so do not assume report numbers reproduce from that
alternative source. Adding `--datasets arrests detention-stints detention-stays` also
downloads stays for the optional EDA script. Secondary inputs are fetched at immutable
revisions and cached under `analysis/.cache/`; see the technical guide for sources and
refresh details.

## SQL, interactive view and forecasting

The SQL path uses DuckDB directly over the original CSV (or selected parquet) to
deduplicate, apply the same cohort window, normalize locations, aggregate records,
and calculate window-normalized rates and shares. It is an alternative to pandas,
not a claim of faster execution; queries are in [`analysis/sql/`](analysis/sql).

```bash
python analysis/04_arrest_locations.py --engine duckdb --output-dir /tmp/ice-sql-results
streamlit run analysis/dashboard.py --browser.gatherUsageStats=false
python analysis/forecast_arrests.py
python analysis/forecast_adp.py
```

The analysis dashboard switches state/AOR, observation window and count/share/daily-rate
views. The separate [`dashboard/`](dashboard/README.md) app adds enforcement trends,
detention, model uncertainty and SQL views.
The forecast example compares log-AR(1), last-month and seasonal-naive models with
expanding-window, one-month-ahead backtesting. It excludes partial March throughout.
Last-month forecasts outperform the fitted model on the 14 held-out months; this is
an honest baseline comparison, not evidence of deployment readiness. See the
[technical guide](analysis/MASTER_RESULTS.md#portfolio-examples).

A separate forecast covers the average daily detained population (ADP) from two sources that are
compared but never combined: ICE's published monthly statistics (via the Deportation Data Project) and
ADP computed from detention stints. No model beats last-month over the full published sample; this is
again not evidence of deployment readiness. Refresh the published series with
`python analysis/download_official_adp.py`; the record series needs the raw stints
(`python analysis/07_monthly_adp.py`).
## Limitations

This is descriptive and correlational, not causal: arrests are not completed
removals, and employment is unobserved. Apprehension locations and facility-
population denominators do not measure where people live or residents' likelihood
of detention. Small samples, confounding, incomplete outcomes, and wide intervals
limit conclusions; see the [Final Report](final_report.md) and
[technical guide](analysis/MASTER_RESULTS.md).

## Data citation

Holmquist, M. (2026). *ICE enforcement data analysis* [Data analysis project; software].
https://github.com/micahth/ice-data

Deportation Data Project. (2026). *ICE administrative records* [Data set; July 24,
2026 export]. https://deportationdata.org/data/ice.html

The code is released under the [MIT License](LICENSE). ICE data and third-party
documentation are provided by their respective sources under their own terms.
