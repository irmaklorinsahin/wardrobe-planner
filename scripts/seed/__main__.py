"""Add Faker sample data on top of the demo data (Milestone 2, section 7).

    python -m scripts.init_db      # schema + small hand-counted demo data
    python -m scripts.seed         # + the generated data (about 10,000 rows)

Every member writes the functions for their own two tables in their own file
(users.py, items.py, occasions.py, outfits.py, plans.py) and only edits that file.
Everything runs in ONE transaction: if one function fails, nothing is kept.

Phases (M2): 1) insert all rows in foreign-key order, everything active and saved;
2) some outfits become drafts or favourites; 3) archive garments and outfits that
have history and deactivate some used occasions (the application would not allow
new links to them afterwards).
"""
import sys
import time

import psycopg2

from app.config import Config

from . import items, occasions, outfits, plans, users
from .common import fetch_rows, fetch_value, make_context

PHASES = [
    ("1 insert", [users.seed_users,               # Irmak
                  occasions.seed_occasions,       # Dilem
                  items.seed_items,               # Can
                  items.seed_demo_photos,         # Can (photos for demo users 2, 3, 6)
                  outfits.seed_outfits,           # Hiranur
                  plans.seed_plans,               # Zeynep
                  occasions.seed_wear_logs,       # Dilem
                  plans.seed_usage_logs]),        # Zeynep
    ("2 drafts and favourites", [outfits.set_drafts_and_favourites]),
    ("3 archive and deactivate", [items.archive_items,
                                  outfits.archive_outfits,
                                  occasions.deactivate_occasions]),
]

# Planned row counts from Milestone 2, section 7 (shown next to the real counts)
PLANNED = {"users": 50, "user_profiles": 50, "categories": 12, "occasions": 40,
           "clothing_items": 1000, "outfits": 300, "outfit_items": 1200,
           "wardrobe_plans": 600, "wear_logs": 1500, "item_usage_logs": 6000}
DEMO_ACCOUNTS = 6


def main():
    conn = psycopg2.connect(Config.DATABASE_URL)
    try:
        with conn, conn.cursor() as cur:          # one transaction: all or nothing
            if fetch_value(cur, "SELECT COUNT(*) FROM users") > DEMO_ACCOUNTS:
                print("Generated data is already loaded. Run  python -m scripts.init_db  first.")
                return 1
            ctx = make_context(cur)
            for phase, steps in PHASES:
                print(f"Phase {phase}:")
                for step in steps:
                    name = f"{step.__module__.rsplit('.', 1)[-1]}.{step.__name__}"
                    started = time.perf_counter()
                    try:
                        added = step(ctx) or {}
                    except psycopg2.Error as e:
                        print(f"\nERROR in scripts/seed/{name}:\n{e}")
                        raise SystemExit(1)
                    ms = (time.perf_counter() - started) * 1000
                    done = ", ".join(f"{t} {n}" for t, n in added.items()) or "nothing yet (TODO)"
                    print(f"  {name:<36} {done}  ({ms:.0f} ms)")

            print(f"\n  {'table':<18} {'rows':>6} {'M2 plan':>8}")
            for (table,) in fetch_rows(cur, """
                    SELECT table_name FROM information_schema.tables
                     WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                     ORDER BY table_name"""):
                rows = fetch_value(cur, f'SELECT COUNT(*) FROM "{table}"')
                print(f"  {table:<18} {rows:>6} {PLANNED.get(table, ''):>8}")
        print("\nSample data ready.")
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
