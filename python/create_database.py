from pathlib import Path
import sqlite3

# Project paths
PROJECT_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = PROJECT_DIR / "sql"
DB_PATH = PROJECT_DIR / "construction.db"

# SQL schema file
SCHEMA_FILE = SQL_DIR / "schema.sql"

def create_database():

    if not SCHEMA_FILE.exists():
        raise FileNotFoundError(
            f"SQL schema file not found: {SCHEMA_FILE}"
        )

    # Connect to SQLite database
    connection = sqlite3.connect(DB_PATH)

    try:
        connection.execute("PRAGMA foreign_keys = ON")

        # Read and execute SQL schema
        schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
        connection.executescript(schema_sql)

        # Display created tables
        tables = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """).fetchall()

        print("\nSQLite database created successfully!")
        print(f"Database location: {DB_PATH}")

        print("\nTables created:")

        for table in tables:
            print(f"- {table[0]}")

        # Verify foreign key configuration
        foreign_keys = connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]

        print(f"\nForeign key enforcement: {foreign_keys}")

    finally:
        connection.close()


if __name__ == "__main__":
    create_database()