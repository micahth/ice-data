"""
Analysis 01 - ICE detention by region, state, metro/micro area and facility operator, old vs. new.

Run from the repo root:  python analysis/01_geo_detention_analysis.py
Writes tidy CSVs to analysis/results/ (consumed by 02_geo_regressions.py and the report).

Old = book-ins/bed-days Jan 2023 - Dec 2024.  New = Jan 2025 - Mar 11 2026 (end of the FOIA release).

Units
-----
book_ins        Facility stints that started in the window. A transfer between facilities
                starts a new stint, so this counts facility admissions, not detentions.
stays_started   Detention stays (unique_identifier x stay_ID) whose first stint started in
                the window, attributed to the geography/operator of that first stint.
unique_people   Distinct people per group. NOT additive across groups: a person transferred
                between groups is counted in each.
adp             Average daily population in the window (everyone detained during it,
                whenever they were booked in).

Durations
---------
mean/median_stint_days   Completed stints only. Recent cohorts are missing their long stays
                         (still open at the cutoff), so do NOT compare these across eras.
km_median_stint_days     Kaplan-Meier median; stints still open at the cutoff are censored
                         at CUTOFF. Use this (or the next measure) for old-vs-new comparisons.
pct_released_within_Nd   Share of stints released within N days, among stints booked at least
                         N days before the cutoff, so every stint has N days of follow-up.
Both exclude stints whose own end is unknown but whose stay ended ("stay_end_only") and
stints with invalid dates; counts are in duration_observation_counts.csv.

Interpretation
--------------
* Per-100k rates divide by the resident population of the area where the FACILITY is, not
  where detainees live. They measure where detention is concentrated, not how often local
  residents are detained.
* Facility location and operator come from the latest facility snapshot and are applied to
  every period. Facilities that changed operator or contract type are misattributed for the
  earlier period.

Data-quality checks (join coverage, duplicates, timestamp offsets) are written to
data_quality_checks.csv. Checks below the *_FAIL thresholds stop the run.
"""
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

# Shared constants and helpers for the geographic analyses (paths, period windows,
# operator classification, Census/CBSA loaders, column checks).
from geo_common import (CACHE, CUTOFF, ERAS, PERIODS, RESULTS, classify_operator,
                        fetch, load_cbsa_delineation, load_county_pop, period_population, region_of, require_columns)
# Detention-specific helpers: average daily population, annualizing counts,
# building detention intervals, and the right-censoring sensitivity check.
from ice_lib import adp, annualize, build_intervals, censoring_sensitivity
# Reads a named raw source table, restricted to the requested columns.
from data_common import read_source


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

STINT_COLUMNS = ["book_in_date_time", "book_out_date_time", "stay_book_out_date_time", "detention_facility",
                 "detention_facility_code", "unique_identifier", "stay_ID", "state", "duplicate_drop_row",
                 "book_in_criminality"]
TIME_COLUMNS = ["book_in_date_time", "book_out_date_time", "stay_book_out_date_time"]

# Bump when the cleaning in load_stints() changes, so older caches are not reused.
CACHE_SCHEMA = 2

# Timestamps that carry a UTC offset (e.g. "2024-12-31T22:00:00-05:00"):
#   False -> convert to UTC, then drop the zone (the original behaviour). A 22:00 ET book-in
#            on Dec 31 2024 becomes Jan 1 2025 and moves to the new era.
#   True  -> keep the local wall-clock time and drop the offset.
# Naive timestamps are unaffected either way. data_quality_checks.csv reports how many
# values carry an offset.
KEEP_WALL_CLOCK = False

# Follow-up windows (days) for the pct_released_within_Nd duration measure.
RELEASE_WINDOWS_DAYS = (30, 90)

# Grouping keys that population tables are indexed by (cbsa_title is a label, not a join key).
POP_KEYS = {"state", "region", "cbsa_class", "cbsa_code"}

# Label for stints whose facility is not in any CBSA (rural, unmapped or unknown facility).
NO_CBSA = "(none)"

# Join-coverage thresholds: below *_FAIL stops the run, below *_WARN prints a warning.
FIPS_MATCH_FAIL, FIPS_MATCH_WARN = 0.50, 0.95
STATE_MATCH_FAIL, STATE_MATCH_WARN = 0.50, 0.95


# ---------------------------------------------------------------------------
# Data-quality log
# ---------------------------------------------------------------------------

class Checks:
    """Collects data-quality checks; written to data_quality_checks.csv.
    status: "info" (recorded only), "ok", "warn" (printed), "fail" (printed and raised)."""

    def __init__(self):
        self.rows = []

    def record(self, name, value, status="info", detail=""):
        self.rows.append({"check": name, "value": value, "status": status, "detail": detail})
        if status in ("warn", "fail"):
            print(f"{status.upper()}: {name} = {value}. {detail}".rstrip(". "), file=sys.stderr)

    def threshold(self, name, share, fail, warn, detail=""):
        """Record a coverage share and stop the run if it is below `fail`."""
        status = "fail" if share < fail else "warn" if share < warn else "ok"
        self.record(name, round(float(share), 4), status, detail)
        if status == "fail":
            self.write()
            raise ValueError(f"{name} = {share:.1%}, below the {fail:.0%} minimum. {detail}")

    def write(self):
        pd.DataFrame(self.rows, columns=["check", "value", "status", "detail"]).to_csv(
            os.path.join(RESULTS, "data_quality_checks.csv"), index=False)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def norm_code(values, width=None):
    """Normalize numeric codes to strings: 1001, 1001.0 and "01001" all become "01001"
    with width=5. Non-numeric values are kept as stripped strings; blanks become <NA>.
    Returns a "string" Series with the input's index (or a RangeIndex for an Index input)."""
    s = pd.Series(values)
    num = pd.to_numeric(s, errors="coerce")
    out = num.round().astype("Int64").astype("string")
    if width:
        out = out.str.zfill(width)
    fallback = s.astype("string").str.strip().replace("", pd.NA)
    return out.where(num.notna(), fallback)


TRUE_STRINGS = {"true", "t", "1", "yes", "y"}
FALSE_STRINGS = {"false", "f", "0", "no", "n", ""}


def coerce_flag(s, name):
    """Turn a true/false flag column into bool, whatever its stored type. Missing -> False.
    Raises on string values it does not recognise rather than guessing (plain astype(bool)
    would turn the string "False" into True)."""
    if pd.api.types.is_bool_dtype(s):
        return s.fillna(False).astype(bool)
    if pd.api.types.is_numeric_dtype(s):
        return s.fillna(0) != 0
    text = s.astype("string").str.strip().str.lower()
    out = pd.Series(pd.NA, index=s.index, dtype="boolean")
    out[text.isin(TRUE_STRINGS).fillna(False)] = True
    out[text.isin(FALSE_STRINGS).fillna(False)] = False
    bad = text.notna() & out.isna()
    if bad.any():
        raise ValueError(f"{name}: unrecognised flag values {sorted(text[bad].unique())[:10]}")
    return out.fillna(False).astype(bool)


OFFSET_RE = r"(?:Z|[+-]\d{2}:?\d{2})$"


def parse_timestamps(raw, name, checks):
    """Parse one timestamp column to naive datetimes (see KEEP_WALL_CLOCK).
    Unparseable values become NaT and are counted in the checks."""
    if isinstance(raw.dtype, pd.DatetimeTZDtype):
        checks.record(f"{name}: stored timezone-aware", str(raw.dtype), "warn" if not KEEP_WALL_CLOCK else "info",
                      "converted to UTC; see KEEP_WALL_CLOCK" if not KEEP_WALL_CLOCK else "wall-clock time kept")
        return raw.dt.tz_localize(None) if KEEP_WALL_CLOCK else raw.dt.tz_convert("UTC").dt.tz_localize(None)
    if pd.api.types.is_datetime64_dtype(raw):
        return raw

    text = raw.astype("string").str.strip().replace("", pd.NA)
    n_offset = int(text.str.contains(OFFSET_RE, regex=True).fillna(False).sum())
    if n_offset:
        checks.record(f"{name}: values with a UTC offset", n_offset, "info" if KEEP_WALL_CLOCK else "warn",
                      "offset dropped, wall-clock time kept" if KEEP_WALL_CLOCK else
                      "converted to UTC; book-ins near period boundaries can change era (see KEEP_WALL_CLOCK)")
        if KEEP_WALL_CLOCK:
            text = text.str.replace(OFFSET_RE, "", regex=True)
    parsed = pd.to_datetime(text, utc=True, errors="coerce", format="mixed").dt.tz_localize(None)
    n_bad = int((parsed.isna() & text.notna()).sum())
    checks.record(f"{name}: unparseable values set to NaT", n_bad, "warn" if n_bad else "ok")
    return parsed


def by_group(df, keys):
    """Group by `keys`, keeping missing keys; with no keys, one "all" group."""
    return df.groupby(keys, dropna=False) if keys else df.groupby(lambda _: "all")


def km_median(t, event):
    """Kaplan-Meier median survival time. t: durations (days); event: True if the stint
    ended, False if censored at the cutoff. NaN if survival never drops to 0.5."""
    t = np.asarray(t, dtype=float)
    e = np.asarray(event, dtype=bool)
    if len(t) == 0:
        return np.nan
    order = np.argsort(t, kind="mergesort")
    t, e = t[order], e[order]
    times, first = np.unique(t, return_index=True)
    ended = np.add.reduceat(e.astype(int), first)
    at_risk = len(t) - first                    # everyone with duration >= this time
    surv = np.cumprod(1.0 - ended / at_risk)
    hit = np.flatnonzero(surv <= 0.5)
    return float(times[hit[0]]) if len(hit) else np.nan


# ---------------------------------------------------------------------------
# 1. Stints
# ---------------------------------------------------------------------------

def stint_cache_path():
    """Cache file for the cleaned stints. Keyed on the data source, the column list, the
    cleaning version and the timestamp setting, so a stale pickle is never reused after
    any of these change. Set ICE_REFRESH_CACHE=1 to rebuild after a new data release."""
    src = os.environ.get("ICE_DATA_DIR")
    tag = "downloaded" if src else "clean"
    key = json.dumps({"columns": STINT_COLUMNS, "source": os.path.abspath(src) if src else None,
                      "schema": CACHE_SCHEMA, "wall_clock": KEEP_WALL_CLOCK}, sort_keys=True)
    return os.path.join(CACHE, f"stints_{tag}_{hashlib.sha1(key.encode()).hexdigest()[:10]}.pkl")


def load_stints(checks):
    """Load stints, drop ICE-flagged duplicates, parse timestamps; cached as a pickle."""
    pkl = stint_cache_path()
    if os.path.exists(pkl) and not os.environ.get("ICE_REFRESH_CACHE"):
        st = pd.read_pickle(pkl)
        checks.record("stints loaded from cache", os.path.basename(pkl))
        return st

    st = read_source("detention-stints", STINT_COLUMNS)
    n_raw = len(st)
    drop = coerce_flag(st.duplicate_drop_row, "duplicate_drop_row")
    st = st[~drop].drop(columns="duplicate_drop_row")
    checks.record("stints dropped as duplicates", int(drop.sum()), detail=f"of {n_raw:,} raw rows")
    for c in TIME_COLUMNS:
        st[c] = parse_timestamps(st[c], c, checks)
    st.to_pickle(pkl)
    return st


# ---------------------------------------------------------------------------
# 2. Geography and population
# ---------------------------------------------------------------------------

def load_cbsa():
    """County FIPS -> CBSA code/title/type, indexed by 5-digit FIPS string."""
    cbsa = load_cbsa_delineation()
    cbsa = cbsa.assign(fips=norm_code(cbsa["fips"], 5).to_numpy(),
                       cbsa_code=norm_code(cbsa["cbsa_code"]).to_numpy())
    cbsa = cbsa.dropna(subset=["fips"])
    dups = cbsa.fips[cbsa.fips.duplicated()]
    if len(dups):
        raise ValueError(f"CBSA delineation has duplicate county FIPS codes: {sorted(dups.unique())[:20]}")
    return cbsa.set_index("fips")


def load_population(cbsa):
    """County population with CBSA attached; counties outside any CBSA are rural."""
    cp = load_county_pop()
    if "fips" in cp.columns:
        cp["fips"] = norm_code(cp["fips"], 5).to_numpy()
    elif cp.index.name == "fips":
        cp.index = pd.Index(norm_code(cp.index, 5).to_numpy(), name="fips")
    else:
        raise ValueError("load_county_pop() returned no 'fips' column or index")
    cp = cp.join(cbsa, on="fips")
    cp["cbsa_class"] = cp.cbsa_type.fillna("Non-CBSA (rural)")
    return cp


def county_fips_set(cp):
    return set((cp["fips"] if "fips" in cp.columns else cp.index.to_series()).dropna())


def population_tables(cp, checks):
    """Resident population per period at each geographic level (geography x period)."""
    pops = {
        "state": period_population(cp.dropna(subset=["state"]), ["state"]),
        "region": period_population(cp.assign(region=cp.state.map(region_of)), ["region"]),
        "cbsa_class": period_population(cp, ["cbsa_class"]),
        "cbsa_code": period_population(cp.dropna(subset=["cbsa_code"]), ["cbsa_code"]),
    }
    us = period_population(cp.assign(country="US"), ["country"]).iloc[0]
    pops["us"] = pd.DataFrame([us.values], columns=us.index)

    missing = [p for p in PERIODS if p not in pops["us"].columns]
    checks.record("periods with no population column", len(missing), "warn" if missing else "ok",
                  f"per-100k rates will be NaN for {missing}" if missing else "")
    return pops


# ---------------------------------------------------------------------------
# 3. Facility table: location, CBSA type, operator
# ---------------------------------------------------------------------------

def build_facility_table(st, cbsa, cp, checks):
    # Latest facility list: names and locations, including county FIPS codes.
    fl = pd.read_parquet(fetch("facilities_latest.parquet"),
                         columns=["detention_facility_code", "name", "city", "county", "county_fips_code", "state"])
    require_columns(fl, "facilities_latest.parquet")
    fl["county_fips_code"] = norm_code(fl.county_fips_code, 5).to_numpy()
    # Exact duplicate rows are harmless; conflicting rows for one code would duplicate stints.
    fl = fl.dropna(subset=["detention_facility_code"]).drop_duplicates()
    dup = fl.detention_facility_code[fl.detention_facility_code.duplicated()]
    if len(dup):
        raise ValueError("facilities_latest.parquet has conflicting rows for facility codes "
                         f"{sorted(dup.unique())[:20]}; decide which row to keep before running.")

    # Facility attributes: detailed facility type, used for operator classification.
    at = pd.read_parquet(fetch("facilities_attributes.parquet"),
                         columns=["detention_facility_code", "type_detailed"]).dropna(subset=["detention_facility_code"])
    require_columns(at, "facilities_attributes.parquet")
    n_types = at.groupby("detention_facility_code").type_detailed.nunique()
    checks.record("facilities with more than one type_detailed (first one used)", int((n_types > 1).sum()),
                  "warn" if (n_types > 1).any() else "ok")
    at = at.drop_duplicates("detention_facility_code").set_index("detention_facility_code")["type_detailed"]

    # Start from every facility that appears in the stints, so facilities missing from the
    # facility list are still kept. Record a fallback name, the most common state on its
    # stints, and its stint count.
    fac = (st.groupby("detention_facility_code")
             .agg(stint_name=("detention_facility", "first"),
                  stint_state=("state", lambda s: s.mode().iat[0] if s.notna().any() else np.nan),
                  n_stints=("state", "size"))
             .reset_index())
    fac = fac.merge(fl, on="detention_facility_code", how="left", validate="one_to_one")
    checks.record("stint facility codes missing from facilities_latest",
                  int(fac.name.isna().sum()), "info", f"{int(fac.n_stints[fac.name.isna()].sum()):,} stints")
    # Prefer the facility list's state and name; fall back to the stint data.
    fac["state"] = fac.state.fillna(fac.stint_state)
    fac["name"] = fac.name.fillna(fac.stint_name)
    fac["type_detailed"] = fac.detention_facility_code.map(at)
    fac["region"] = fac.state.map(region_of)

    # County FIPS coverage, weighted by stints. Checked against the county population table
    # (every US county) rather than the CBSA file (which leaves out rural counties).
    has_fips = fac.county_fips_code.notna()
    known = fac.county_fips_code.isin(county_fips_set(cp))
    unmatched = fac.loc[has_fips & ~known, "county_fips_code"].unique().tolist()
    checks.threshold("stint-weighted share of facility county FIPS found in county population",
                     fac.n_stints[has_fips & known].sum() / max(fac.n_stints[has_fips].sum(), 1),
                     FIPS_MATCH_FAIL, FIPS_MATCH_WARN, f"unmatched FIPS: {unmatched[:15]}" if unmatched else "")
    checks.record("stint share at facilities with no county FIPS (Unmapped)",
                  round(float(fac.n_stints[~has_fips].sum() / max(fac.n_stints.sum(), 1)), 4))

    # Add CBSA code, title and type (metro/micro) via the county FIPS code.
    fac = fac.join(cbsa, on="county_fips_code")
    if fac.cbsa_type.notna().sum() == 0:
        checks.record("facilities in a metro/micro area", 0, "fail", "CBSA join matched nothing")
        checks.write()
        raise ValueError("No facility matched the CBSA delineation; check FIPS formats.")
    # Its CBSA type if it has one; rural if it has a US county but no CBSA; else "Unmapped".
    fac["cbsa_class"] = np.where(fac.cbsa_type.notna(), fac.cbsa_type,
                                 np.where(has_fips, "Non-CBSA (rural)", "Unmapped"))
    fac["cbsa_title"] = fac.cbsa_title.fillna(NO_CBSA)

    # Classify the operator; each result is (operator, reason for the classification).
    ops = [classify_operator(c, n, t) for c, n, t in zip(fac.detention_facility_code, fac.name, fac.type_detailed)]
    fac["operator"] = [o[0] for o in ops]
    fac["operator_basis"] = [o[1] for o in ops]
    return fac


# ---------------------------------------------------------------------------
# 4. Stint-level fields
# ---------------------------------------------------------------------------

def attach_facility_fields(st, fac):
    """Copy the facility's geography and operator onto each stint. No grouping key is left
    missing, so groupby and adp() agree on groups whatever their dropna setting."""
    cols = ["detention_facility_code", "state", "region", "cbsa_class", "cbsa_code", "cbsa_title", "operator"]
    st = st.merge(fac[cols].rename(columns={"state": "fac_state"}), on="detention_facility_code",
                  how="left", validate="many_to_one")
    # Facility state wins over the stint's own state; anything left is "Unknown".
    st["state"] = st.fac_state.fillna(st.state).fillna("Unknown")
    st = st.drop(columns="fac_state")
    st["region"] = st.state.map(region_of).fillna("Unknown")
    # Stints whose facility could not be matched get explicit placeholder labels.
    st["cbsa_class"] = st.cbsa_class.fillna("Unmapped")
    st["cbsa_code"] = st.cbsa_code.fillna(NO_CBSA)
    st["cbsa_title"] = st.cbsa_title.fillna(NO_CBSA)
    st["operator"] = st.operator.fillna("Unclassified")
    return st


def add_stint_fields(st, checks):
    st = st.reset_index(drop=True)
    bi, bo, so = st.book_in_date_time, st.book_out_date_time, st.stay_book_out_date_time

    # Completed stint length in days; NaN without a valid stint-level book-out.
    # (ADP uses build_intervals()' stay-level fallback; durations do not.)
    st["stint_days"] = ((bo - bi).dt.total_seconds() / 86400).where(bo >= bi)

    # Why each stint does or does not have a usable duration.
    completed = bo.notna() & (bo >= bi)
    stay_end_only = bo.isna() & so.notna() & (so >= bi)
    open_at_cutoff = bo.isna() & so.isna() & bi.notna() & (bi <= CUTOFF)
    st["duration_status"] = np.select([completed, stay_end_only, open_at_cutoff],
                                      ["completed", "stay_end_only", "open_at_cutoff"], "invalid_or_missing")

    # Kaplan-Meier inputs: completed stints end; open ones are censored at the cutoff.
    days_to_cutoff = (CUTOFF - bi).dt.total_seconds() / 86400
    st["km_time"] = st.stint_days.where(completed, days_to_cutoff.where(open_at_cutoff))
    st["km_event"] = completed

    # Fixed-follow-up release measure: only stints with a known outcome and at least
    # d days between book-in and the cutoff are eligible.
    known = completed | open_at_cutoff
    for d in RELEASE_WINDOWS_DAYS:
        eligible = known & (bi <= CUTOFF - pd.Timedelta(days=d))
        st[f"eligible_{d}d"] = eligible
        st[f"released_{d}d"] = eligible & completed & (st.stint_days <= d)

    # Open stints booked long ago may be missing book-outs rather than real long stays;
    # they get long censored times in the KM estimate.
    old_open = int((open_at_cutoff & (bi < CUTOFF - pd.Timedelta(days=365))).sum())
    checks.record("open-at-cutoff stints booked more than 365 days before cutoff", old_open,
                  detail="treated as censored at CUTOFF; check whether these are missing book-outs")

    # The first character of the criminality field encodes the category.
    st["crim"] = st.book_in_criminality.str[0].map({"1": "convicted", "2": "pending", "3": "no_record"})
    for k in ("convicted", "pending", "no_record"):
        st[f"is_{k}"] = st.crim.eq(k)  # missing criminality stays in the denominator

    # Stay starts: the earliest stint of each (person, stay). Stints without a stay key
    # count as their own stay.
    stay_key = ["unique_identifier", "stay_ID"]
    has_stay = st.stay_ID.notna() & st.unique_identifier.notna()
    first = (st[has_stay & bi.notna()].sort_values("book_in_date_time", kind="mergesort")
             .groupby(stay_key).head(1).index)
    st["is_stay_start"] = ~has_stay
    st.loc[first, "is_stay_start"] = True
    checks.record("stints with no stay key (counted as their own stay)", int((~has_stay).sum()),
                  "warn" if (~has_stay).mean() > 0.01 else "info")
    return st


def duration_observation_counts(st):
    """Per era: how many book-ins have a usable duration, and why the rest don't."""
    rows = []
    for period in ERAS:
        w0, w1 = PERIODS[period]
        s = st.loc[(st.book_in_date_time >= w0) & (st.book_in_date_time < w1), "duration_status"].value_counts()
        n = {k: int(s.get(k, 0)) for k in ("completed", "stay_end_only", "open_at_cutoff", "invalid_or_missing")}
        rows.append({
            "period": period,
            "book_ins": int(s.sum()),
            "valid_stint_duration_observations": n["completed"],
            "excluded_stay_end_only": n["stay_end_only"],
            "other_missing_or_invalid_stint_duration": n["open_at_cutoff"] + n["invalid_or_missing"],
            "open_at_cutoff_censored": n["open_at_cutoff"],
            "invalid_or_missing": n["invalid_or_missing"],
        })
    return pd.DataFrame(rows)


def check_state_coverage(st, pop_state, checks):
    in_pop = st.state.isin(set(pop_state.index))
    missing = sorted(set(st.state[~in_pop]))
    checks.threshold("share of stints whose state is in the state population table", in_pop.mean(),
                     STATE_MATCH_FAIL, STATE_MATCH_WARN,
                     f"states with stints but no population: {missing[:15]}" if missing else "")


# ---------------------------------------------------------------------------
# 5. Per-division statistics
# ---------------------------------------------------------------------------

def window_stats(st, keys, label, w0, w1, checks):
    """Book-in, stay, duration, criminality and ADP statistics for one time window,
    grouped by `keys` (or a single "all" row when keys is empty)."""
    # ADP counts everyone detained during the window, whenever they were booked in.
    population = adp(st, w0, w1, keys=keys) if keys else pd.Series({"all": adp(st, w0, w1)})
    # Everything else only counts stints that started inside the window.
    b = st[(st.book_in_date_time >= w0) & (st.book_in_date_time < w1)]
    g = by_group(b, keys)
    out = pd.DataFrame({
        "book_ins": g.size(),
        "stays_started": g.is_stay_start.sum(),
        "unique_people": g.unique_identifier.nunique(),
        "mean_stint_days": g.stint_days.mean(),        # completed stints only; see module docstring
        "median_stint_days": g.stint_days.median(),    # completed stints only; see module docstring
        "pct_convicted": g.is_convicted.mean() * 100,
        "pct_pending_charges": g.is_pending.mean() * 100,
        "pct_no_record": g.is_no_record.mean() * 100,
    })

    obs = b[b.km_time.notna()]
    out["km_median_stint_days"] = (
        by_group(obs, keys)[["km_time", "km_event"]].apply(lambda d: km_median(d.km_time, d.km_event))
        if len(obs) else np.nan)
    for d in RELEASE_WINDOWS_DAYS:
        eligible = g[f"eligible_{d}d"].sum()
        out[f"n_eligible_{d}d"] = eligible
        out[f"pct_released_within_{d}d"] = g[f"released_{d}d"].sum() / eligible.where(eligible > 0) * 100

    # A group with book-ins in the window must have people detained in it, so a missing
    # ADP row means the two indexes disagree (key dtype or missing-key handling).
    no_adp = (out.book_ins > 0) & ~out.index.isin(population.index)
    if no_adp.any():
        checks.record(f"{label} by {keys or 'all'}: groups with book-ins but no ADP row", int(no_adp.sum()),
                      "warn", f"examples: {list(out.index[no_adp])[:5]}")

    # Add groups that had people in detention but no new book-ins this window.
    out = out.reindex(out.index.union(population.index, sort=False))
    for c in ["book_ins", "stays_started", "unique_people"] + [f"n_eligible_{d}d" for d in RELEASE_WINDOWS_DAYS]:
        out[c] = out[c].fillna(0)
    out["adp"] = population
    out["adp"] = out.adp.fillna(0)
    # Scale counts to a yearly rate so windows of different lengths compare.
    out["book_ins_annualized"] = annualize(out.book_ins, w0, w1)
    out["stays_started_annualized"] = annualize(out.stays_started, w0, w1)
    out["period"] = label
    return out.reset_index()


def population_long(pop, geo_keys):
    """Geography x period population table -> long form (geo keys..., period, population)."""
    pm = pop.stack().rename("population").reset_index()
    pm.columns = geo_keys + ["period", "population"]
    return pm


def add_rates(res, pm, on):
    """Merge population and add per-100k rates."""
    res = res.merge(pm, on=on, how="left", validate="many_to_one")
    res["adp_per_100k"] = res.adp / res.population * 1e5
    res["book_ins_per_100k_annualized"] = res.book_ins_annualized / res.population * 1e5
    res["stays_started_per_100k_annualized"] = res.stays_started_annualized / res.population * 1e5
    return res


def summarize(st, keys, checks, pop=None):
    """Run window_stats for every period and stack the results. If a population table is
    given, merge it on the keys it is indexed by (POP_KEYS) and add per-100k rates."""
    res = pd.concat([window_stats(st, keys, lab, *PERIODS[lab], checks) for lab in PERIODS], ignore_index=True)
    if pop is not None:
        geo_keys = [k for k in keys if k in POP_KEYS]
        res = add_rates(res, population_long(pop, geo_keys), geo_keys + ["period"])
    return res


def build_tables(st, pops, checks):
    tables = {
        "overall": summarize(st, [], checks),
        "by_region": summarize(st, ["region"], checks, pops["region"]),
        "by_state": summarize(st, ["state"], checks, pops["state"]),
        "by_cbsa_class": summarize(st, ["cbsa_class"], checks, pops["cbsa_class"]),
        # cbsa_title rides along as a readable label; population joins on cbsa_code only.
        "by_cbsa": summarize(st, ["cbsa_code", "cbsa_title"], checks, pops["cbsa_code"]),
    }
    # Operators aren't geographic, so their rates use the national population.
    us = pops["us"]
    tables["by_operator"] = add_rates(summarize(st, ["operator"], checks),
                                      pd.DataFrame({"period": list(us.columns), "population": us.iloc[0].values}),
                                      ["period"])
    # Geography x operator cross-tabs; rates are per 100k residents of the geography.
    tables["by_region_operator"] = summarize(st, ["region", "operator"], checks, pops["region"])
    tables["by_cbsa_class_operator"] = summarize(st, ["cbsa_class", "operator"], checks, pops["cbsa_class"])
    tables["by_state_operator"] = summarize(st, ["state", "operator"], checks, pops["state"])

    # Share of each period's ADP held by each group.
    for name in ["by_region", "by_cbsa_class", "by_operator"]:
        t = tables[name]
        t["adp_share_pct"] = t.adp / t.groupby("period").adp.transform("sum") * 100
    return tables


# ---------------------------------------------------------------------------
# 6. Console report
# ---------------------------------------------------------------------------

def show(tables, name, cols, by, per=ERAS):
    """Print one table pivoted wide: rows are `by`, columns are metric x period."""
    t = tables[name]
    t = t[t.period.isin(per)]
    print(f"\n=== {name} ===")
    print(t.pivot(index=by, columns="period", values=cols).round(1).to_string())


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    # Widen console output so the summary tables print without wrapping.
    pd.set_option("display.width", 220, "display.max_columns", 40)
    checks = Checks()

    # 1. Stints
    st = load_stints(checks)
    print(f"stints (deduplicated): {len(st):,}")
    # Measure how much stays still open at the data cutoff could affect results.
    censoring_sensitivity(st, CUTOFF, PERIODS).round(4).to_csv(
        os.path.join(RESULTS, "detention_censoring_sensitivity.csv"), index=False)

    # 2. Geography, population and facilities
    cbsa = load_cbsa()
    cp = load_population(cbsa)
    pops = population_tables(cp, checks)
    pops["us"].to_csv(os.path.join(RESULTS, "us_population_by_period.csv"), index=False)
    pops["state"].to_csv(os.path.join(RESULTS, "state_population_by_period.csv"))

    fac = build_facility_table(st, cbsa, cp, checks)
    fac.drop(columns=["stint_name", "stint_state"]).to_csv(
        os.path.join(RESULTS, "facility_classification.csv"), index=False)

    # 3. Stint-level fields
    st = attach_facility_fields(st, fac)
    check_state_coverage(st, pops["state"], checks)
    # Build each stint's detention interval, capped at the data cutoff.
    st = build_intervals(st, CUTOFF)
    st = add_stint_fields(st, checks)
    print("interval status:", st.interval_status.value_counts().to_dict())

    duration_counts = duration_observation_counts(st)
    duration_counts.to_csv(os.path.join(RESULTS, "duration_observation_counts.csv"), index=False)
    print("facility-stint duration observations:")
    print(duration_counts.to_string(index=False))

    # 4. Summary tables
    tables = build_tables(st, pops, checks)
    for name, t in tables.items():
        t.round(4).to_csv(os.path.join(RESULTS, f"{name}.csv"), index=False)
        print("wrote", name, t.shape)

    # Number of facilities and total stints per operator.
    fac_summary = fac.groupby("operator").agg(facilities=("detention_facility_code", "nunique"),
                                              stints=("n_stints", "sum")).reset_index()
    fac_summary.to_csv(os.path.join(RESULTS, "facility_counts_by_operator.csv"), index=False)
    checks.write()

    # 5. Console report
    show(tables, "by_region", ["adp", "adp_per_100k"], "region")
    show(tables, "by_cbsa_class", ["adp", "adp_per_100k"], "cbsa_class")
    show(tables, "by_operator", ["adp", "book_ins_annualized"], "operator")
    print(tables["overall"][["period", "book_ins", "stays_started", "unique_people", "adp",
                             "km_median_stint_days"] + [f"pct_released_within_{d}d" for d in RELEASE_WINDOWS_DAYS]
                            ].round(1).to_string(index=False))
    # Facility counts by operator and by area type.
    print(fac.operator.value_counts())
    print(fac.cbsa_class.value_counts())
    n_warn = sum(r["status"] == "warn" for r in checks.rows)
    if n_warn:
        print(f"\n{n_warn} data-quality warning(s); see {os.path.join(RESULTS, 'data_quality_checks.csv')}")


if __name__ == "__main__":
    main()
