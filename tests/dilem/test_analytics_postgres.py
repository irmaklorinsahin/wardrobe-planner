"""Run with TEST_DATABASE_URL pointing at a disposable fivefits_dilem_test_* DB.

python -m unittest discover -s tests/dilem -v

The suite rebuilds the public schema in that database.
"""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from flask import template_rendered
import psycopg2
from psycopg2.extensions import parse_dsn
from psycopg2.extras import RealDictCursor

from app import create_app


class AnalyticsPostgresTest(unittest.TestCase):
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
        cls.db = psycopg2.connect(dsn, cursor_factory=RealDictCursor)
        cls.addClassCleanup(cls.db.close)
        with cls.db, cls.db.cursor() as cur:
            # Keep a cross-month gap in the test regardless of the seed's run date.
            cur.execute("""
                INSERT INTO wear_logs (outfit_id, occasion_id, worn_date)
                SELECT outfit_id, occasion_id, day
                FROM outfits CROSS JOIN (VALUES (DATE '2020-01-31'), (DATE '2020-02-02')) dates(day)
                WHERE outfit_id = 1
            """)
        cls.app = create_app(SimpleNamespace(
            DATABASE_URL=dsn, SECRET_KEY="test-only", TESTING=True,
        ))

    def page(self, user_id, url, expected_template):
        rendered = []

        def record(sender, template, context, **extra):
            rendered.append((template.name, context))

        client = self.app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = user_id
        with template_rendered.connected_to(record, self.app):
            response = client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([name for name, _ in rendered], [expected_template])
        return rendered[0][1]

    def rows(self, sql, user_id):
        with self.db, self.db.cursor() as cur:
            cur.execute(sql, (user_id,))
            return cur.fetchall()

    def test_occasion_analysis_matches_own_wear_counts(self):
        for user_id in (2, 3, 5, 6):
            with self.subTest(user_id=user_id):
                context = self.page(user_id, "/occasions/analytics", "occasions/analytics.html")
                visible = self.rows("""
                    SELECT occasion_id FROM occasions WHERE user_id IS NULL OR user_id = %s
                """, user_id)
                direct_counts = self.rows("""
                    SELECT COALESCE(w.occasion_id, 0) AS occasion_id, COUNT(*) AS wears
                    FROM wear_logs w JOIN outfits o USING (outfit_id)
                    WHERE o.user_id = %s GROUP BY 1
                """, user_id)
                expected = {row["occasion_id"]: 0 for row in visible}
                expected[0] = 0
                expected.update((row["occasion_id"], row["wears"]) for row in direct_counts)
                actual = {row["occasion_id"]: row["wears"] for row in context["rows"]}
                self.assertEqual(len(context["rows"]), len(expected))
                self.assertEqual(actual, expected)

    def test_wear_history_and_monthly_summary_match_own_rows(self):
        for user_id in (2, 3, 5, 6):
            with self.subTest(user_id=user_id):
                context = self.page(user_id, "/occasions/wears", "occasions/wears.html")
                direct = self.rows("""
                    SELECT w.wear_id, o.outfit_id, o.title, w.worn_date
                    FROM wear_logs w JOIN outfits o USING (outfit_id)
                    WHERE o.user_id = %s ORDER BY o.outfit_id, w.worn_date
                """, user_id)
                previous = {}
                gaps = {}
                month_counts = Counter()
                month_gaps = defaultdict(list)
                for row in direct:
                    outfit_id, day = row["outfit_id"], row["worn_date"]
                    prior = previous.get(outfit_id)
                    gap = (day - prior).days if prior is not None else None
                    gaps[row["wear_id"]] = (outfit_id, row["title"], day, prior, gap)
                    previous[outfit_id] = day
                    month_key = (outfit_id, day.replace(day=1))
                    month_counts[month_key] += 1
                    if gap is not None:
                        month_gaps[month_key].append(gap)

                history = context["history"]
                self.assertEqual([row["wear_id"] for row in history], [
                    row["wear_id"] for row in sorted(
                        direct, key=lambda row: (-row["worn_date"].toordinal(), row["outfit_id"])
                    )
                ])
                for row in history:
                    self.assertEqual(
                        (row["outfit_id"], row["title"], row["worn_date"],
                         row["previous_worn_date"], row["gap_days"]),
                        gaps[row["wear_id"]],
                    )
                if user_id == 2:
                    february = next(row for row in history if row["worn_date"] == date(2020, 2, 2))
                    self.assertEqual(february["gap_days"], 2)

                monthly = context["monthly"]
                self.assertEqual(len(monthly), len(month_counts))
                self.assertEqual(
                    {(row["outfit_id"], row["month"]): row["wears"] for row in monthly},
                    dict(month_counts),
                )
                for row in monthly:
                    values = month_gaps[row["outfit_id"], row["month"]]
                    average = (Decimal(sum(values)) / len(values)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    ) if values else None
                    self.assertEqual(row["avg_gap_days"], average)
                    self.assertEqual(row["longest_gap_days"], max(values, default=None))

    def test_pages_work_without_reading_demo_sql(self):
        original_read_text = Path.read_text
        demo_files = {"cq05_occasion_analysis.sql", "cq10_wear_history.sql"}

        def read_text(path, *args, **kwargs):
            if path.name in demo_files:
                raise AssertionError(f"Unexpected demo SQL file read: {path}")
            return original_read_text(path, *args, **kwargs)

        with patch.object(Path, "read_text", read_text):
            self.page(3, "/occasions/analytics", "occasions/analytics.html")
            self.page(6, "/occasions/wears", "occasions/wears.html")
