"""(Re)build the database from the SQL files in database/.

    python -m scripts.init_db

1. Drops everything in the public schema (all data is lost!).
2. Runs every file in database/schema/ in name order (00_, 01_, 02_ ...).
3. Runs every file in database/seed/   in name order.

The numbers in the file names follow the foreign-key order, so a table is
always created (and filled) after the tables it references.
"""
import sys
from pathlib import Path

import psycopg2

from app.config import BASE_DIR, Config

DB_DIR = BASE_DIR / "database"


def run_folder(cur, folder):
    files = sorted((DB_DIR / folder).glob("*.sql"))
    for f in files:
        print(f"  {folder}/{f.name}")
        try:
            cur.execute(f.read_text(encoding="utf-8"))
        except psycopg2.Error as e:
            print(f"\nERROR in database/{folder}/{f.name}:\n{e}")
            raise SystemExit(1)
    return len(files)


def main():
    conn = psycopg2.connect(Config.DATABASE_URL)
    try:
        with conn, conn.cursor() as cur:          # one transaction: all or nothing
            print("Dropping old tables ...")
            cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
            print("Creating tables:")
            run_folder(cur, "schema")
            print("Loading sample data:")
            run_folder(cur, "seed")
            cur.execute("""
                SELECT table_name FROM information_schema.tables
                 WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                 ORDER BY table_name""")
            tables = [r[0] for r in cur.fetchall()]
            print("\nRow counts:")
            for t in tables:
                cur.execute(f'SELECT COUNT(*) FROM "{t}"')
                print(f"  {t:<18} {cur.fetchone()[0]}")
        print("\nDatabase ready.")
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
