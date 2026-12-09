"""Run with TEST_DATABASE_URL pointing at an empty fivefits_dilem_test_* DB.

python -m unittest discover -s tests/dilem -v

The suite rebuilds the public schema in that disposable database.
"""
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import psycopg2
from psycopg2.extensions import parse_dsn

from app import create_app, plans


T2_FIXTURE = """
CREATE OR REPLACE FUNCTION check_usage_date()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    owner_today date;
    purchased date;
BEGIN
    SELECT user_today(o.user_id), c.purchase_date INTO STRICT owner_today, purchased
    FROM wear_logs w JOIN outfits o USING (outfit_id)
    JOIN clothing_items c ON c.item_id = NEW.item_id
    WHERE w.wear_id = NEW.wear_id;
    IF NEW.worn_date > owner_today OR NEW.worn_date < purchased THEN
        RAISE EXCEPTION 'Invalid usage date';
    END IF;
    RETURN NEW;
END;
$$;
"""


def insert_usage(cur, wear_id):
    cur.execute("""
        INSERT INTO item_usage_logs (item_id, wear_id, worn_date)
        SELECT oi.item_id, w.wear_id, w.worn_date
        FROM wear_logs w JOIN outfit_items oi USING (outfit_id)
        WHERE w.wear_id = %s
    """, (wear_id,))


class WearPostgresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dsn = os.environ.get("TEST_DATABASE_URL")
        if not dsn:
            raise unittest.SkipTest("Set TEST_DATABASE_URL to a disposable PostgreSQL database.")
        if not parse_dsn(dsn).get("dbname", "").startswith("fivefits_dilem_test_"):
            raise ValueError("The test database name must start with fivefits_dilem_test_.")

        subprocess.run(
            [sys.executable, "-m", "scripts.init_db"], check=True,
            cwd=Path(__file__).resolve().parents[2],
            env={**os.environ, "DATABASE_URL": dsn},
        )
        cls.db = psycopg2.connect(dsn)
        cls.addClassCleanup(cls.db.close)
        with cls.db, cls.db.cursor() as cur:
            cur.execute("UPDATE users SET timezone = 'Pacific/Kiritimati' WHERE user_id = 2")
            cur.execute("SELECT user_today(2)")
            cls.today = cur.fetchone()[0]
            # Fix Istanbul to the preceding day so the boundary case works at any hour.
            cur.execute("""
                CREATE OR REPLACE FUNCTION app_today() RETURNS date LANGUAGE sql STABLE
                AS $$ SELECT %s::date - 1 $$;
            """, (cls.today,))
            cur.execute(T2_FIXTURE)
        cls.app = create_app(SimpleNamespace(
            DATABASE_URL=dsn, SECRET_KEY="test-only", TESTING=True,
        ))

    def setUp(self):
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = 2
            session["csrf"] = "test-token"

    def record(self):
        return self.client.post("/occasions/wears", data={
            "csrf": "test-token", "outfit_id": 1, "worn_date": self.today.isoformat(),
        })

    def snapshots(self):
        with self.db, self.db.cursor() as cur:
            cur.execute("SELECT * FROM wear_logs ORDER BY wear_id")
            wears = cur.fetchall()
            cur.execute("SELECT * FROM item_usage_logs ORDER BY log_id")
            return wears, cur.fetchall()

    def delete_wear(self, wear_id):
        with self.db, self.db.cursor() as cur:
            cur.execute("DELETE FROM wear_logs WHERE wear_id = %s", (wear_id,))

    def test_user_today_ahead_of_istanbul_is_accepted(self):
        with self.db, self.db.cursor() as cur:
            cur.execute("SELECT user_today(2), app_today()")
            user_day, istanbul_day = cur.fetchone()
        self.assertGreater(user_day, istanbul_day)
        with patch.object(plans, "create_usage_logs_for_wear", insert_usage, create=True):
            form = self.client.get("/occasions/wears")
            self.assertEqual(form.status_code, 200)
            self.assertIn(f'max="{self.today.isoformat()}"'.encode(), form.data)
            self.assertEqual(self.record().status_code, 302)

        with self.db, self.db.cursor() as cur:
            cur.execute("SELECT wear_id FROM wear_logs WHERE outfit_id = 1 AND worn_date = %s",
                        (self.today,))
            wear_id = cur.fetchone()[0]
            self.addCleanup(self.delete_wear, wear_id)
            cur.execute("SELECT COUNT(*) FROM item_usage_logs WHERE wear_id = %s AND worn_date = %s",
                        (wear_id, self.today))
            self.assertEqual(cur.fetchone()[0], 3)

    def test_wp409_returns_conflict_and_rolls_back_wear_and_usage(self):
        before = self.snapshots()

        def conflicting_usage(cur, wear_id):
            insert_usage(cur, wear_id)
            self.assertEqual(cur.rowcount, 3)
            cur.execute("DO $$ BEGIN RAISE SQLSTATE 'WP409'; END $$;")

        with patch.object(plans, "create_usage_logs_for_wear", conflicting_usage, create=True):
            response = self.record()

        self.assertEqual(response.status_code, 409)
        self.assertIn(b"garment usage conflict", response.data)
        self.assertEqual(self.snapshots(), before)
