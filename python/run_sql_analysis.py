from pathlib import Path
import sqlite3
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "construction.db"
SQL_FILE = PROJECT_DIR / "sql" / "weekly_analysis.sql"
OUTPUT_DIR = PROJECT_DIR / "output"


def run_analysis():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    sql_query = SQL_FILE.read_text(encoding="utf-8")

    with sqlite3.connect(DB_PATH) as connection:

        result = pd.read_sql_query(sql_query, connection)

    # Save complete weekly SQL analysis
    output_file = OUTPUT_DIR / "sql_weekly_analysis.csv"

    result.to_csv(output_file, index=False)

    print("\nSQL WEEKLY ANALYSIS")
    print("=" * 80)

    print(f"Projects analysed: {result['project_id'].nunique()}")
    print(f"Weekly records: {len(result)}")

    # Display only projects with warnings
    flagged = result[
        result["warning_status"] != "GREEN"
    ]

    print("\nFLAGGED PROJECTS")
    print("=" * 80)

    if flagged.empty:
        print("No projects were flagged.")
    else:
        print(
            flagged[
                [
                    "project_id",
                    "week",
                    "budget_used_pct",
                    "progress_pct",
                    "warning_status"
                ]
            ].to_string(index=False)
        )

    print(f"\nSQL analysis saved to: {output_file}")


if __name__ == "__main__":
    run_analysis()