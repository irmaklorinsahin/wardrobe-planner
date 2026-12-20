"""Real wear writer and T2. Each test rebuilds a disposable test database."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
from pathlib import Path
import subprocess
import sys
from threading import Barrier
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import psycopg2
from psycopg2.extensions import parse_dsn

from app import create_app, plans


class WearIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ.get("TEST_DATABASE_URL")
        if not cls.dsn:
            raise unittest.SkipTest("Set TEST_DATABASE_URL to a disposable database")
        if not parse_dsn(cls.dsn).get("dbname", "").startswith("fivefits_dilem_test_"):
            raise ValueError("Expected fivefits_dilem_test_*")
        cls.app = create_app(SimpleNamespace(
            DATABASE_URL=cls.dsn, SECRET_KEY="test-only", TESTING=True,
        ))

    def setUp(self):
        subprocess.run(
            [sys.executable, "-m", "scripts.init_db"], check=True,
            cwd=Path(__file__).resolve().parents[2], stdout=subprocess.DEVNULL,
            env={**os.environ, "DATABASE_URL": self.dsn},
        )
        self.db = psycopg2.connect(self.dsn)
        self.addCleanup(self.db.close)
        self.sql("UPDATE users SET timezone='Europe/Istanbul' WHERE user_id=2")
        self.today = self.sql("SELECT user_today(2)")[0][0]

    def sql(self, query, args=()):
        with self.db, self.db.cursor() as cur:
            cur.execute(query, args)
            if cur.description:
                return cur.fetchall()

    def client(self, user=2):
        client = self.app.test_client()
        with client.session_transaction() as session:
            session.update(user_id=user, csrf="token")
        return client

    def record(self, outfit=1, day=None, user=2, barrier=None):
        client = self.client(user)
        if barrier:
            barrier.wait(timeout=10)
        return client.post("/occasions/wears", data={
            "csrf": "token", "outfit_id": outfit, "worn_date": (day or self.today).isoformat(),
        }).status_code

    def snapshot(self):
        return (self.sql("SELECT * FROM wear_logs ORDER BY wear_id"),
                self.sql("SELECT * FROM item_usage_logs ORDER BY log_id"))

    def check_wear(self):
        rows = self.sql("""
            SELECT w.wear_id, w.outfit_id, w.occasion_id, o.occasion_id
            FROM wear_logs w JOIN outfits o USING(outfit_id) WHERE worn_date=%s
        """, (self.today,))
        self.assertEqual(len(rows), 1)
        wear, outfit, occasion, expected = rows[0]
        self.assertIsNotNone(expected)
        self.assertEqual(occasion, expected)
        items = self.sql("SELECT item_id FROM outfit_items WHERE outfit_id=%s ORDER BY item_id",
                         (outfit,))
        self.assertEqual(len(items), 3)
        self.assertEqual(self.sql("""
            SELECT item_id,worn_date FROM item_usage_logs WHERE wear_id=%s ORDER BY item_id
        """, (wear,)), [(item, self.today) for item, in items])
        return wear

    def test_snapshot_usage_and_conflicts(self):
        self.assertEqual(self.record(), 302)
        self.check_wear()
        before = self.snapshot()
        self.assertEqual(self.record(), 409)
        self.assertEqual(self.record(2), 409)
        self.assertEqual(self.snapshot(), before)

    def test_permissions_and_outfit_state(self):
        before = self.snapshot()
        self.assertEqual(self.record(3), 403)
        for action in ("notes", "delete"):
            response = self.client(3).post(f"/occasions/wears/1/{action}", data={"csrf": "token"})
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.record(5, user=6), 409)
        self.assertEqual(self.record(6, user=6), 409)
        self.sql("UPDATE clothing_items SET is_active=false WHERE item_id=1")
        self.assertEqual(self.record(), 409)
        self.assertEqual(self.snapshot(), before)

    def test_dates_and_real_t2(self):
        before = self.snapshot()
        self.sql("UPDATE clothing_items SET purchase_date=%s WHERE item_id=1", (self.today,))
        for delta in (-1, 1):
            day = self.today + timedelta(days=delta)
            self.assertEqual(self.record(day=day), 400)
            with self.assertRaises(psycopg2.Error) as error:
                self.sql("UPDATE item_usage_logs SET worn_date=%s WHERE item_id=1", (day,))
            self.assertEqual(error.exception.pgcode, "WP409")
        self.assertEqual(self.snapshot(), before)

    def test_ahead_of_istanbul(self):
        self.sql("UPDATE users SET timezone='Pacific/Kiritimati' WHERE user_id=2")
        local, istanbul = self.sql("SELECT user_today(2), app_today()")[0]
        if local == istanbul:
            # Only shift the Istanbul reference when the two zones share a date.
            self.sql("""CREATE OR REPLACE FUNCTION app_today() RETURNS date LANGUAGE sql STABLE
                        AS $$ SELECT %s::date - 1 $$""", (local,))
        self.today = local
        self.assertTrue(self.sql("SELECT user_today(2)>app_today()")[0][0])
        self.assertEqual(self.record(), 302)
        self.check_wear()

    def test_rollback_after_real_writer(self):
        before = self.snapshot()
        writer = plans.create_usage_logs_for_wear
        inserted = []

        def fail(cur, wear):
            writer(cur, wear)
            inserted.append(cur.rowcount)
            cur.execute("DO $$ BEGIN RAISE SQLSTATE 'WP409'; END $$")

        with patch.object(plans, "create_usage_logs_for_wear", fail):
            self.assertEqual(self.record(), 409)
        self.assertEqual(inserted, [3])
        self.assertEqual(self.snapshot(), before)

    def test_notes_and_cascade(self):
        initial = self.snapshot()
        self.assertEqual(self.record(), 302)
        wear = self.check_wear()
        path = f"/occasions/wears/{wear}"
        expected = self.sql("SELECT to_jsonb(w)-'notes' FROM wear_logs w WHERE wear_id=%s", (wear,))
        usage = self.snapshot()[1]
        response = self.client().post(path + "/notes", data={"csrf": "token", "notes": "new"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.sql("SELECT to_jsonb(w)-'notes',notes FROM wear_logs w WHERE wear_id=%s",
                                  (wear,)), [(expected[0][0], "new")])
        self.assertEqual(self.snapshot()[1], usage)
        self.assertEqual(self.client().post(path + "/delete", data={"csrf": "token"}).status_code, 302)
        self.assertEqual(self.snapshot(), initial)

    def test_concurrent_shared_item(self):
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = [pool.submit(self.record, outfit, barrier=barrier) for outfit in (1, 2)]
            self.assertEqual(sorted(r.result() for r in requests), [302, 409])
        self.check_wear()

    def test_calendar(self):
        def check(status):
            response = self.client().get("/plans/")
            self.assertEqual(response.status_code, 200)
            self.assertRegex(response.get_data(as_text=True),
                             rf'(?s)Everyday Casual</small>\s*(?:<div class="d-flex.*?</div>\s*)?<span [^>]+>{status}</span>\s*'
                             r'<div class="small text-muted">\s*Casual outfit')

        check("Planned")
        self.assertEqual(self.record(), 302)
        check("Worn")
