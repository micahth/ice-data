# Pipeline map

The analysis has about 30 scripts, so this page groups them by stage. The files stay where they are, because the reproduction runner, the tests and the methods reference all point to these paths. The execution order and the tables each script writes are in the [methods reference](../docs/reproduction.md#artifact-map-and-execution-order).

```mermaid
flowchart LR
    A["1. Get data<br/>download_data.py<br/>download_official_adp.py"] --> B["2. Clean and build cohorts<br/>arrest_cleaning.py<br/>01_geo_detention_analysis.py<br/>audit_detention_intervals.py<br/>07_monthly_adp.py"]
    B --> C["3. Describe<br/>03_facility_changes.py<br/>04_arrest_locations.py<br/>survival.py"]
    B --> D["4. State associations<br/>02_geo_regressions.py<br/>05_arrest_regressions.py<br/>state_month_panel.py<br/>arrest_lag.py"]
    B --> E["5. Forecast<br/>forecast_arrests.py<br/>forecast_adp.py<br/>forecast_detention_flows.py"]
    C --> F["6. Report<br/>06_figures.py<br/>dashboard.py"]
    D --> F
    E --> F
```

## Stages

| Stage | Scripts | What it does |
|---|---|---|
| 1. Get data | `download_data.py`, `download_official_adp.py` | Fetches the six pinned Deportation Data Project CSVs and the Project's parsed copies of ICE's published monthly detention tables, then checks them against stored hashes. |
| 2. Clean and build cohorts | `arrest_cleaning.py`, `01_geo_detention_analysis.py`, `audit_detention_intervals.py`, `07_monthly_adp.py` | Drops duplicate-flagged rows, applies the analysis window, attaches geography and population, and builds the detention population series under each censoring rule. |
| 3. Describe | `03_facility_changes.py`, `04_arrest_locations.py`, `survival.py` | Arrest counts by state, ICE area and criminality category; facility activity changes; Kaplan–Meier curves of stay length. |
| 4. State associations | `02_geo_regressions.py`, `05_arrest_regressions.py`, `state_month_panel.py`, `arrest_lag.py` | Annual cross-sections, the monthly fixed-effects panel, minimum detectable effects and the lagged exploratory models (`arrest_lag.py` is called by `05_arrest_regressions.py`). |
| 5. Forecast | `forecast_arrests.py`, `forecast_adp.py`, `forecast_detention_flows.py` | One-month-ahead backtests, each compared with repeating last month's value. |
| 6. Report | `06_figures.py`, `dashboard.py` | Report figures and the Streamlit dashboard, both built from the committed tables in `results/`. |
| Run everything | `reproduce.py` | Verifies the inputs, reruns the scripts in stages 1–5 (except `survival.py`, which has its own [command](../docs/reproduction.md#reproduce-stay-length)) in a fresh workspace, and compares every result table with the committed copy. |

## Shared helpers and alternatives

- `data_common.py`, `arrest_common.py`, `adp_common.py`, `geo_common.py`, `regression_common.py`, `figure_common.py` and `ice_lib.py` hold code that several stages share. None of them is run on its own.
- `sql_arrests.py` (with `sql/`) rebuilds the arrest cohort and the published aggregates in SQL as a cross-check on the pandas version.
- `eda.py` is optional exploration and does not feed the report.
