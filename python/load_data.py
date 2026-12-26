from pathlib import Path
import sqlite3
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
DB_PATH = PROJECT_DIR / "construction.db"


def load_csv_to_sqlite():

    connection = sqlite3.connect(DB_PATH)

    try:
        connection.execute("PRAGMA foreign_keys = ON")

        files = {
            "projects.csv": "projects",
            "project_mapping.csv": "projects_mapping",
            "accounts_costs.csv": "accounts_costs",
            "jira_progress.csv": "jira_progress"
        }

        for table_name in (
            "jira_progress",
            "accounts_costs",
            "projects_mapping",
            "projects",
        ):
            connection.execute(f"DELETE FROM {table_name}")

        for filename, table_name in files.items():

            file_path = DATA_DIR / filename

            if not file_path.exists():
                raise FileNotFoundError(file_path)

            df = pd.read_csv(file_path)

            df.to_sql(
                table_name,
                connection,
                if_exists="append",
                index=False
            )

            print(
                f"Loaded {len(df)} records into {table_name}"
            )

        connection.commit()

        print("\nAll CSV data loaded successfully!")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    load_csv_to_sqlite()