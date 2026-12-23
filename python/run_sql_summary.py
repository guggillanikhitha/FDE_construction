from pathlib import Path
import sqlite3
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "construction.db"
SQL_FILE = PROJECT_DIR / "sql" / "project_summary.sql"
OUTPUT_DIR = PROJECT_DIR / "output"


def run_summary():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    sql_query = SQL_FILE.read_text(encoding="utf-8")

    with sqlite3.connect(DB_PATH) as connection:

        summary = pd.read_sql_query(
            sql_query,
            connection
        )

    # Save complete project summary
    summary.to_csv(
        OUTPUT_DIR / "sql_project_summary.csv",
        index=False
    )

    # Save only flagged projects
    early_warnings = summary[
        summary["first_warning_week"].notna()
    ].copy()

    early_warnings.to_csv(
        OUTPUT_DIR / "sql_early_warning_results.csv",
        index=False
    )

    print("\nSQL PROJECT SUMMARY")
    print("=" * 100)
    print(summary.to_string(index=False))

    print("\nEARLY WARNING RESULTS")
    print("=" * 100)
    print(early_warnings.to_string(index=False))

    print("\nSQL summary generated successfully!")

    print(f"\nOutput folder: {OUTPUT_DIR}")


if __name__ == "__main__":
    run_summary()