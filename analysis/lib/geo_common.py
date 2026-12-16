"""
Shared helpers for the geography / operator analyses (scripts 01 and 02).

External inputs (all public, fetched from GitHub raw/media URLs and cached):
  facilities_latest.parquet  deportationdata/ice-detention-facilities  (facility -> county, CBSA, Metro/Micro)
  list1_2023.xlsx            OMB July-2023 CBSA delineation (via jenniferpeebles/omb_msas_historical_delineation)
  pop/*.json                 Census county population estimates 2020-2025 (GreatTombProductions/county-population)
  gdp.csv                    BEA SAGDP1 real GDP by state 1997-2025 (njl250/JoE-Spring-2026)
  laus_old.json / laus_new.csv  BLS LAUS state unemployment 2020-2024 / 2025-2026 (kmazurek95, dathere)
  fbi_crime.csv              FBI state crime 2010-2024 (CatalinaBedoya1/PlotlyDashboard)
  rtci.csv                   Real-Time Crime Index sample, monthly through Jun 2026 (AH-Datalytics/rtci)
  acs.csv / gaz.txt / pres.csv  county ACS controls, land area, 2024 presidential vote (kmazurek95)

Every download is pinned to a revision (REVISIONS) and verified against a sha256 +
byte-size manifest (geo_checksums.json) before use; parsed frames are additionally
checked for the columns the analyses depend on (REQUIRED_COLUMNS / require_columns).
"""
import glob
import hashlib
import json
import os
import re
import subprocess

import numpy as np
import pandas as pd

LIB = os.path.dirname(os.path.abspath(__file__))
HERE = os.path.dirname(LIB)  # analysis/
REPO = os.path.dirname(HERE)
CACHE = os.environ.get("GEO_CACHE", os.path.join(HERE, ".cache"))
RESULTS = os.path.join(HERE, "results")
os.makedirs(CACHE, exist_ok=True)
os.makedirs(RESULTS, exist_ok=True)

# sha256 + byte size pinned to the revisions below, so a corrupt, truncated or
# silently re-pointed upstream file is rejected instead of flowing into results.
with open(os.path.join(LIB, "geo_checksums.json")) as _manifest:
    _CHECKSUMS = json.load(_manifest)
SOURCE_CHECKSUMS = _CHECKSUMS["sources"]
POP_SHARD_CHECKSUMS = _CHECKSUMS["pop_shards"]

RAW = "https://raw.githubusercontent.com"
MEDIA = "https://media.githubusercontent.com/media"
REVISIONS = {
    "deportationdata/ice-detention-facilities": "a311796374555f100435ae7578cac2a945eea5b1",
    "jenniferpeebles/omb_msas_historical_delineation": "d3a2e5f79b471318dfea91db0c384e5e02857863",
    "GreatTombProductions/county-population": "7f0daa62f6de3adea11d6834a5a235d7d6ec98c1",
    "njl250/JoE-Spring-2026": "aa65d14ec4dd3e09b833dfe8fb0a40cc36e6ad1c",
    "kmazurek95/us-election-county-swing": "1a11c45649d8aed480fd62a694bf604e6a8aee28",
    "dathere/bls-laus-stats": "ddd044bd107e4f0c0d3cfcb2439696a8274fcf46",
    "CatalinaBedoya1/PlotlyDashboard": "5a96ad147364339acbe2999a95877c8a05d36b9a",
    "AH-Datalytics/rtci": "40cf8591b591eb12a0df4ad3efe7a7656ea359ea",
}


def source_url(repo, path, media=False):
    return f"{MEDIA if media else RAW}/{repo}/{REVISIONS[repo]}/{path}"


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_checksum(path, digest):
    checksum = path + ".sha256"
    temporary = checksum + ".part"
    try:
        with open(temporary, "w", encoding="ascii") as output:
            output.write(digest + "\n")
        os.replace(temporary, checksum)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def _fetch_to_cache(name, url, path, expected=None):
    checksum = path + ".sha256"
    expected_checksum = None
    if expected is not None:
        expected_checksum = expected["sha256"]
        if os.path.exists(path):
            try:
                _verify(path, expected)
                cached_checksum = None
                if os.path.exists(checksum):
                    with open(checksum, encoding="ascii") as source:
                        cached_checksum = source.read().strip()
                if cached_checksum != expected_checksum:
                    _write_checksum(path, expected_checksum)
                return path
            except ValueError:
                print(f"  cached {name} failed SHA-256 verification; downloading again")
                os.remove(path)
                if os.path.exists(checksum):
                    os.remove(checksum)
    elif os.path.exists(path) and os.path.exists(checksum):
        with open(checksum, encoding="ascii") as source:
            expected_checksum = source.read().strip()
        if expected_checksum == _sha256(path):
            return path
        print(f"  cached {name} failed SHA-256 verification; downloading again")
    elif os.path.exists(path):
        print(f"  cached {name} has no SHA-256 record; downloading again")

    temporary = path + ".part"
    command = [
        "curl", "-sSfL", "--retry", "3", "--retry-all-errors", "--retry-delay", "1",
        "--connect-timeout", "20", "--max-time", "300", "-o", temporary, url,
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
        if not os.path.exists(temporary) or os.path.getsize(temporary) == 0:
            raise ValueError(f"Download of {name} returned an empty file")
        digest = _sha256(temporary)
        if expected is not None:
            _verify(temporary, expected)
        os.replace(temporary, path)
        _write_checksum(path, digest)
        print(f"  verified {name}: sha256={digest}")
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or "").strip() or str(error)
        raise RuntimeError(f"Failed to download {name} from {url} after retries: {detail}") from error
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    return path


SOURCES = {
    "facilities_latest.parquet": source_url("deportationdata/ice-detention-facilities", "data/facilities-latest.parquet", media=True),
    "facilities_attributes.parquet": source_url("deportationdata/ice-detention-facilities", "data/facilities-attributes-cleaned-with-codes.parquet", media=True),
    "list1_2023.xlsx": source_url("jenniferpeebles/omb_msas_historical_delineation", "data/raw/list1_2023.xlsx"),
    "gdp.csv": source_url("njl250/JoE-Spring-2026", "SAGDP1_ALL_AREAS_1997_2025.csv"),
    "laus_old.json": source_url("kmazurek95/us-election-county-swing", "data/raw/bls_laus_states.json"),
    "laus_new.csv": source_url("dathere/bls-laus-stats", "output/stateUnemployment.csv"),
    "fbi_crime.csv": source_url("CatalinaBedoya1/PlotlyDashboard", "FinalProject/data/fbi_state_crime-2010-2024.csv"),
    "rtci.csv": source_url("AH-Datalytics/rtci", "data/Crime_Index_Reported_Crime_Trends_Jan17_Jun26.csv"),
    "acs.csv": source_url("kmazurek95/us-election-county-swing", "data/raw/acs_demographics.csv"),
    "gaz.txt": source_url("kmazurek95/us-election-county-swing", "data/raw/gazetteer_counties.txt"),
    "pres.csv": source_url("kmazurek95/us-election-county-swing", "data/raw/countypres_2000-2024.csv"),
}
RETRIEVED_ON = "2026-11-10"
_ORIGINAL_SOURCES = {
    "facilities_latest.parquet": ("Deportation Data Project", "https://deportationdata.org/data/ice.html"),
    "facilities_attributes.parquet": ("Deportation Data Project", "https://deportationdata.org/data/ice.html"),
    "list1_2023.xlsx": ("U.S. OMB (distributed by Census)", "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx"),
    "gdp.csv": ("U.S. Bureau of Economic Analysis", "https://apps.bea.gov/itable/?ReqID=96&step=1"),
    "laus_old.json": ("U.S. Bureau of Labor Statistics", "https://www.bls.gov/lau/data.htm"),
    "laus_new.csv": ("U.S. Bureau of Labor Statistics", "https://www.bls.gov/lau/tables.htm"),
    "fbi_crime.csv": ("FBI Uniform Crime Reporting Program", "https://catalog.data.gov/dataset/crime-in-the-united-states"),
    "rtci.csv": ("AH Datalytics, Real-Time Crime Index", "https://realtimecrimeindex.com/data/#download"),
    "acs.csv": ("U.S. Census Bureau, American Community Survey", "https://www.census.gov/data/developers/data-sets/acs-5year/2023.html"),
    "gaz.txt": ("U.S. Census Bureau", "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.2024.html"),
    "pres.csv": ("MIT Election Data and Science Lab", "https://doi.org/10.7910/DVN/VOQCHQ"),
}
CHECKSUMS = {
    "facilities_latest.parquet": "cce1c18e657af4fdfe99650fbe7925f02b435e4e08457e1b51f1741c641dfb3a",
    "facilities_attributes.parquet": "758691f016344306d13054b235fa514d7e35c2488f5745b8d8e692f8e9385921",
    "list1_2023.xlsx": "952c4b1e78acbb54e6ec9412434b7602fedacbf021736351a63c181bdb753629",
    "gdp.csv": "ebecf96e659c138b5683829613a1c1d44dae4fe6ce0672eaadbd4ec3a0a60df0",
    "laus_old.json": "927c3ddd4dc7808b729e9c6af83acf8e32e06b18b718adff9d26747c61d728f3",
    "laus_new.csv": "54dc2f07b969a497dd97a13662bf5d255741803d916a7bab3120550459045aee",
    "fbi_crime.csv": "0179279d06c345e341f68f53fcba19644038b8b71c0fb97036ac7785d370f3e8",
    "rtci.csv": "961d5cba9db14a5a6a892888cc08caaf64866147aaaed6228a96a79e9a3bf7cb",
    "acs.csv": "ccefaddb511b66331779d1f7503f26cb610550b771009d5c5450a8f7b809dda2",
    "gaz.txt": "0a121d136b434e3ae749d053db19dfbacbb56eebf30335cfa5031388803b4451",
    "pres.csv": "9299583148f5f8264baf50b5d929c260699c46d915909b13ea3c3850918946f8",
}
PROVENANCE = {
    name: {
        "publisher": publisher,
        "original_url": original_url,
        "retrieval_url": SOURCES[name],
        "retrieved_on": RETRIEVED_ON,
        "sha256": CHECKSUMS[name],
    }
    for name, (publisher, original_url) in _ORIGINAL_SOURCES.items()
}
POP_PROVENANCE = {
    "publisher": "U.S. Census Bureau, Population Estimates Program",
    "original_url": "https://www.census.gov/data/datasets/time-series/demo/popest/2020s-counties-detail.html",
    "retrieval_url_template": "https://raw.githubusercontent.com/GreatTombProductions/county-population/"
    f"{REVISIONS['GreatTombProductions/county-population']}/data/detail/{{shard}}.json",
    "retrieved_on": RETRIEVED_ON,
    "sha256": "9174f3ca5cc8c7b6ddc56e83dfc63dcc1046c1aac3a8d5b1496ed181785a1e33",
    "checksum_method": "SHA-256 of sorted 'pop/<shard>.json <file-sha256>\\n' lines for all 256 shards",
}


# Columns each downstream analysis relies on; validated after parsing so a
# reshaped upstream schema fails loudly instead of producing silent NaNs.
REQUIRED_COLUMNS = {
    "facilities_latest.parquet": ["detention_facility_code", "name", "city", "county", "county_fips_code", "state"],
    "facilities_attributes.parquet": ["detention_facility_code", "type_detailed"],
    "list1_2023.xlsx": ["CBSA Code", "CBSA Title", "Metropolitan/Micropolitan Statistical Area",
                        "FIPS State Code", "FIPS County Code"],
    "gdp.csv": ["GeoName", "Description", "2021", "2022", "2023", "2024", "2025"],
    "laus_old.json": ["series_id", "year", "period", "value"],
    "laus_new.csv": ["GeoID", "Year", "Unemployment Rate"],
    "fbi_crime.csv": ["state", "year", "violent_crime_rate", "property_crime_rate"],
    "rtci.csv": ["id", "size", "year", "month", "population", "violent_total", "property_total"],
    "acs.csv": ["FIPS", "B01003_001E", "B01002_001E", "B19013_001E", "B15003_001E", "B15003_022E",
               "B15003_023E", "B15003_024E", "B15003_025E", "B03002_001E", "B03002_012E", "B02001_003E"],
    "gaz.txt": ["USPS", "GEOID", "ALAND_SQMI"],
    "pres.csv": ["year", "state_po", "county_fips", "office", "candidate", "party", "candidatevotes",
                "totalvotes", "mode"],
}


def require_columns(frame, name, extra=None):
    """Raise unless `frame` exposes every column the analyses read from `name`."""
    required = list(REQUIRED_COLUMNS.get(name, [])) + list(extra or [])
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"{name} is missing expected column(s): {missing}")
    if len(frame) == 0:
        raise ValueError(f"{name} contained no rows")
    return frame


def _verify(path, expected):
    """Confirm an on-disk file matches the pinned sha256 and byte size."""
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    actual = digest.hexdigest()
    if size != expected["size"] or actual != expected["sha256"]:
        raise ValueError(
            f"Checksum/size mismatch for {os.path.basename(path)}: "
            f"{size} bytes, sha256={actual}")


def fetch(name):
    try:
        url = SOURCES[name]
    except KeyError as error:
        raise ValueError(f"Unknown external data source: {name}") from error
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        print(f"  downloading {name}")
    return _fetch_to_cache(name, url, path, SOURCE_CHECKSUMS.get(name))


def _pop_manifest_digest(directory):
    digest = hashlib.sha256()
    for i in range(256):
        name = f"{i:02x}.json"
        file_digest = _sha256(os.path.join(directory, name))
        digest.update(f"pop/{name} {file_digest}\n".encode())
    return digest.hexdigest()


def fetch_pop_shards():
    d = os.path.join(CACHE, "pop")
    os.makedirs(d, exist_ok=True)
    for i in range(256):
        key = f"{i:02x}.json"
        p = os.path.join(d, key)
        if not os.path.exists(p):
            print(f"  downloading population shard {i:02x}")
        url = source_url("GreatTombProductions/county-population", f"data/detail/{key}")
        _fetch_to_cache(f"population shard {i:02x}", url, p, POP_SHARD_CHECKSUMS[key])
    actual = _pop_manifest_digest(d)
    expected = POP_PROVENANCE["sha256"]
    if actual != expected:
        raise ValueError(f"Checksum mismatch for population shards: sha256={actual}, expected={expected}")
    return d


# ---------------------------------------------------------------------------
# Periods
# ---------------------------------------------------------------------------
CUTOFF = pd.Timestamp("2026-03-11")   # detention analysis cutoff, inclusive
PERIODS = {
    "Old (2023-2024)": (pd.Timestamp("2023-01-01"), pd.Timestamp("2025-01-01")),
    "New (2025-Mar 2026)": (pd.Timestamp("2025-01-01"), CUTOFF + pd.Timedelta(days=1)),
    "2023": (pd.Timestamp("2023-01-01"), pd.Timestamp("2024-01-01")),
    "2024": (pd.Timestamp("2024-01-01"), pd.Timestamp("2025-01-01")),
    "2025": (pd.Timestamp("2025-01-01"), pd.Timestamp("2026-01-01")),
    "2026 YTD (to Mar 11)": (pd.Timestamp("2026-01-01"), CUTOFF + pd.Timedelta(days=1)),
}
ANNUAL = ["2023", "2024", "2025", "2026 YTD (to Mar 11)"]
ERAS = ["Old (2023-2024)", "New (2025-Mar 2026)"]

# ---------------------------------------------------------------------------
# Geography
# ---------------------------------------------------------------------------
REGION = {}
for _r, _s in {
    "Northeast": "CT ME MA NH RI VT NJ NY PA",
    "Midwest": "IL IN MI OH WI IA KS MN MO NE ND SD",
    "South": "DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX",
    "West": "AZ CO ID MT NV NM UT WY AK CA HI OR WA",
}.items():
    for _a in _s.split():
        REGION[_a] = _r
TERRITORY = "Territories/Other"

STATE_ABBR = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO",
    "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA",
    "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA",
    "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
    "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
    "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
    "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
    "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA",
    "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}
ABBR_STATE = {v: k for k, v in STATE_ABBR.items()}


def region_of(abbr):
    return REGION.get(abbr, TERRITORY)


# ---------------------------------------------------------------------------
# Operator classification (name / code based; ICE does not publish an operator field)
# ---------------------------------------------------------------------------
CORECIVIC = {
    "ADAMSMS", "STWRTGA", "EAZ", "CCASDCA", "HOUICDF", "STFRCTX", "CCAHUTX", "CCAFLAZ", "LRDICDF", "WEBDCTX",
    "TOORANM", "CIBOCNM", "EDNDCTX", "CCANOOH", "TNWESDF", "OKCIMMC", "OKDBACK", "DILLSAF", "NVSDCNV",
    "CACTYCA", "ELZICDF",
}
GEO = {
    "STCDFTX", "MSVPCPA", "JCRLYTX", "MTGPCTX", "ELVDFTX", "BASILLA", "ADLNTCA", "GLDSACA", "CADESVI",
    "FIPCMGA", "FIPCAGA", "FIPCDGA", "DENICDF", "WCCPBFL", "CSCNWWA", "CACFMES", "RGRNDTX", "DHDFNJ",
    "KRNRCTX", "JENADLA", "POLKCTX", "NRLKCMI", "BIINCCO", "CVANXCA",
}
OTHER_PRIVATE = {  # MTC, LaSalle Corrections, Immigration Centers of America
    "OTRPCNM", "BLBNATX", "IRADFCA", "LAWINCI", "JKPCCLA", "RWCCMLA", "RVRCCLA", "APPSCLA", "PINEPLA",
    "PRLDCTX", "FRMVLVA", "CARDFVA",
}
ICE_TYPES = {"SPC", "STAGING", "HOLD"}
ICE_CODES = {"EROFCB", "EPSSFTX", "BPC", "AFRC"}   # Camp East Montana / El Paso soft-sided, Boston SPC, Artesia FRC
STATE_RUN_CODES = {"FLDSSFS", "LICEPLA"}            # Florida soft-sided (state-run), Louisiana state-run site
ICE_NAME = re.compile(r"HOLD|STAGING|DOCKET|\bSPC\b|^ERO\b|\bF\.?O\.?\b|FIELD OFFICE|DIST\.? ?OFFICE|SUB.?OFFICE|"
                      r"CUST CASE|AROCC|REM OP|ENFORCEMENT AND REMOVAL", re.I)
FED_NAME = re.compile(r"\bCBP\b|GUANTANAMO|CENTRALIZED PROCESSING|\bFCI\b|\bUSP\b|U\.S\. PEN|\bFDC\b|\bMDC\b|\bFMC\b|\bMCC\b|FED(ERAL)?\.? ?DET|\bBOP\b", re.I)
GOV_NAME = re.compile(r"JAIL|COUNTY|\bCO\b\.?|SHERIFF|PARISH|\bDEPT|CORRECTION|DETENTION|JUSTICE|PUBLIC SAFETY|"
                      r"\bCI\b|PENITENT|\bDOC\b", re.I)
OPERATORS = ["ICE", "CoreCivic", "GEO Group", "Other private", "Local/state government", "Federal (BOP/CBP/other)",
             "Unclassified"]


def classify_operator(code, name, type_detailed):
    name = name if isinstance(name, str) else ""
    t = type_detailed.upper() if isinstance(type_detailed, str) else ""
    if code in CORECIVIC or re.search(r"CORE ?CIVIC|\bCCA\b", name, re.I):
        return "CoreCivic", "named CoreCivic/CCA facility"
    if code in GEO:
        return "GEO Group", "named GEO Group facility"
    if code in OTHER_PRIVATE:
        return "Other private", "named MTC/LaSalle/ICA facility"
    if code in STATE_RUN_CODES:
        return "Local/state government", "state-run site hosting ICE detainees"
    if code in ICE_CODES or t in ICE_TYPES or ICE_NAME.search(name):
        return "ICE", "ICE SPC / staging / hold room / ERO site"
    if t == "BOP" or code.startswith("BOP") or FED_NAME.search(name):
        return "Federal (BOP/CBP/other)", "federal prison / detention center"
    if t == "CDF":
        return "Other private", "contract detention facility (private), operator unverified"
    if GOV_NAME.search(name) or t in {"IGSA", "DIGSA", "USMS IGA", "JUVENILE"}:
        return "Local/state government", "county/state jail or IGSA/IGA"
    return "Unclassified", "no operator signal"


# ---------------------------------------------------------------------------
# Population (county -> state / CBSA)
# ---------------------------------------------------------------------------
def load_county_pop():
    rows = []
    for p in glob.glob(os.path.join(fetch_pop_shards(), "*.json")):
        for fips, v in json.load(open(p)).items():
            if "s" not in v or "yr" not in v:
                raise ValueError(f"{os.path.basename(p)} population shard missing 's'/'yr' keys for {fips}")
            for y, d in v["yr"].items():
                rows.append((fips.zfill(5), v["s"], int(y), d["p"]))
    cp = pd.DataFrame(rows, columns=["fips", "state_name", "year", "pop"])
    if cp.empty:
        raise ValueError("County population shards produced no rows")
    cp["state"] = cp.state_name.map(STATE_ABBR)
    return cp


def load_cbsa_delineation():
    x = pd.read_excel(fetch("list1_2023.xlsx"), header=2, dtype=str)
    require_columns(x, "list1_2023.xlsx")
    x = x.dropna(subset=["FIPS County Code"])
    x = x[x["CBSA Code"].str.fullmatch(r"\d{5}", na=False)]
    x["fips"] = x["FIPS State Code"].str.zfill(2) + x["FIPS County Code"].str.zfill(3)
    x["cbsa_type"] = np.where(x["Metropolitan/Micropolitan Statistical Area"].str.startswith("Metro"),
                              "Metropolitan", "Micropolitan")
    x = x.rename(columns={"CBSA Code": "cbsa_code", "CBSA Title": "cbsa_title"})
    return x[["fips", "cbsa_code", "cbsa_title", "cbsa_type"]].drop_duplicates("fips")


def period_population(cp, by, year_map=None):
    """Population by `by` column(s) for each period label (2026 uses 2025; Old = mean 2023-24)."""
    out = {}
    pivot = cp.groupby(by + ["year"])["pop"].sum().unstack("year")
    for label in PERIODS:
        if label.startswith("Old"):
            out[label] = pivot[[2023, 2024]].mean(axis=1)
        elif label.startswith("New"):
            out[label] = pivot[2025]
        elif label.startswith("2026"):
            out[label] = pivot[2025]
        else:
            out[label] = pivot[int(label)]
    return pd.DataFrame(out)
