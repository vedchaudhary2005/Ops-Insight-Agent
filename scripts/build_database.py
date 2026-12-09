import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SQL_FILE = BASE_DIR / "scripts" / "Chinook_Sqlite.sql"
DB_FILE = BASE_DIR / "data" / "chinook.db"


def build_database():
    if not SQL_FILE.exists():
        raise FileNotFoundError(f"SQL file not found: {SQL_FILE}")

    DB_FILE.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_FILE)

    try:
        sql_script = SQL_FILE.read_text(encoding="utf-8")
        connection.executescript(sql_script)
        connection.commit()

        print("Chinook database created successfully!")

        cursor = connection.cursor()
        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """)

        print("\nDatabase tables:")
        for table in cursor.fetchall():
            print("-", table[0])

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    build_database()
