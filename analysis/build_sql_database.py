"""Build a local DuckDB database for the analytical SQL examples."""
import argparse
from pathlib import Path

import duckdb

from arrest_common import ARREST_END, ARREST_SPLIT, ARREST_START
from data_common import REPO
from sql_arrests import SQL, load_raw_arrests


def build_database(connection):
    load_raw_arrests(connection)
    connection.execute((SQL / "clean_arrests.sql").read_text(), {
        "start_date": ARREST_START.to_pydatetime(),
        "split_date": ARREST_SPLIT.to_pydatetime(),
        "end_date": ARREST_END.to_pydatetime(),
    })
    count = connection.execute("SELECT COUNT(*) FROM cleaned_arrests").fetchone()[0]
    if not count:
        raise ValueError("SQL arrest cohort is empty; check the input and observation window")
    connection.execute("CREATE TABLE arrests AS SELECT * FROM cleaned_arrests")
    for table, filename in (
        ("facility_activity", "facility_changes.csv"),
        ("detention_by_state", "by_state.csv"),
    ):
        connection.execute(
            f"CREATE TABLE {table} AS SELECT * FROM read_csv($source, header = true)",
            {"source": str(REPO / "analysis" / "results" / filename)},
        )
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="New database file (must not already exist)")
    args = parser.parse_args()
    if args.database.exists():
        parser.error(f"database already exists: {args.database}")
    with duckdb.connect(str(args.database)) as connection:
        count = build_database(connection)
    print(f"Created {args.database} with {count:,} arrest records and two detention aggregate tables")


if __name__ == "__main__":
    main()
