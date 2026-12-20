"""Run from repo root with PYTHONPATH=. and DATABASE_URL pointing to full seed."""
import os
import psycopg2
from app.items import CQ02_BRAND_ANALYSIS_SQL
from app.plans import COST_PER_WEAR_SQL
from app.occasions import (
    OCCASION_ANALYSIS_SQL, DAILY_WEAR_HISTORY_SQL, MONTHLY_WEAR_SUMMARY_SQL,
)

with psycopg2.connect(os.environ["DATABASE_URL"]) as db, db.cursor() as cur:
    db.set_session(readonly=True)
    cur.execute("SELECT now(), version(), current_database()")
    print(cur.fetchone())
    for uid in (2, 12, 40, 44):
        cur.execute("""
            SELECT user_today(user_id),
              (SELECT count(*) FROM clothing_items WHERE user_id=u.user_id),
              (SELECT count(*) FROM outfits WHERE user_id=u.user_id),
              (SELECT count(*) FROM wear_logs JOIN outfits USING(outfit_id)
               WHERE user_id=u.user_id)
            FROM users u WHERE user_id=%s
        """, (uid,))
        today, items, outfits, wears = cur.fetchone()
        print(f"{uid=} {today=} {items=} {outfits=} {wears=}")
        params = {"user_id": uid}
        for name, sql, args in [
            ("02", CQ02_BRAND_ANALYSIS_SQL, dict(params, category_id=None)),
            ("04", COST_PER_WEAR_SQL, (uid, today, False, False)),
            ("05", OCCASION_ANALYSIS_SQL, params),
            ("10-day", DAILY_WEAR_HISTORY_SQL, params),
            ("10-month", MONTHLY_WEAR_SUMMARY_SQL, params),
        ]:
            print("CQ-" + name, args)
            print(cur.mogrify(sql, args).decode())
            cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, args)
            for line, in cur:
                print(line.rstrip())
