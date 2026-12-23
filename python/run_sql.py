from pathlib import Path
import sqlite3

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "construction.db"
SQL_FILE = PROJECT_DIR / "sql" / "verify_data.sql"


def run_queries():

    connection = sqlite3.connect(DB_PATH)

    try:
        sql_script = SQL_FILE.read_text(encoding="utf-8")

        statements = [
            statement.strip()
            for statement in sql_script.split(";")
            if statement.strip()
        ]

        for number, statement in enumerate(statements, start=1):

            cursor = connection.execute(statement)

            print(f"\nQUERY {number}")
            print("-" * 50)

            if cursor.description:
                columns = [
                    description[0]
                    for description in cursor.description
                ]

                print(" | ".join(columns))

                for row in cursor.fetchall():
                    print(" | ".join(str(value) for value in row))

        print("\nSQL verification completed successfully!")

    finally:
        connection.close()


if __name__ == "__main__":
    run_queries()