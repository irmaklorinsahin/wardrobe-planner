"""Field validation against a disposable PostgreSQL database."""
from html import escape
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest

import psycopg2
from psycopg2.extensions import parse_dsn

from app import create_app


class OccasionFormPostgresTest(unittest.TestCase):
    cases = (
        (2, "/occasions/add", "CASUAL"),
        (2, "/occasions/9/edit", "WORK"),
        (1, "/occasions/global/add", "cAmPuS"),
        (1, "/occasions/1/edit", "WORK"),
    )

    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ.get("TEST_DATABASE_URL")
        if not cls.dsn:
            raise unittest.SkipTest("Set TEST_DATABASE_URL to a disposable database.")
        if not parse_dsn(cls.dsn).get("dbname", "").startswith("fivefits_dilem_test_"):
            raise ValueError("Expected a fivefits_dilem_test_* database.")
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

    def client(self, user_id):
        client = self.app.test_client()
        with client.session_transaction() as session:
            session.update(user_id=user_id, csrf="token")
        return client

    def snapshot(self):
        with self.db, self.db.cursor() as cur:
            cur.execute("SELECT * FROM occasions ORDER BY occasion_id")
            return cur.fetchall()

    def assert_rejected(self, user, path, name, description, status, invalid):
        before = self.snapshot()
        response = self.client(user).post(path, data={
            "csrf": "token", "name": name, "description": description,
        })
        self.assertEqual(response.status_code, status)
        html = response.get_data(as_text=True)
        self.assertIn(f'value="{escape(name)}"', html)
        self.assertIn(f'>{escape(description)}</textarea>', html)
        for field, message in invalid.items():
            self.assertIn(f'aria-describedby="{field}-error"', html)
            self.assertRegex(html, rf'class="form-control[^"]* is-invalid" id="{field}"[^>]*aria-invalid="true"')
            self.assertIn(f'<div class="invalid-feedback" id="{field}-error">{message}</div>', html)
            self.assertEqual(html.count(message), 1)
        for field in {"name", "description"} - invalid.keys():
            self.assertNotIn(f'id="{field}-error"', html)
        self.assertEqual(self.snapshot(), before)

    def test_field_errors_in_all_four_forms(self):
        name_required = "Enter an occasion name."
        name_long = "Enter a name of at most 40 characters."
        description_long = "Enter a description of at most 255 characters."
        duplicate = "That occasion name is already in use."
        for user, path, conflict in self.cases:
            for name, description, status, errors in (
                ("", "Keep this", 400, {"name": name_required}),
                ("   ", "Keep this", 400, {"name": name_required}),
                ("n" * 41, "Keep this", 400, {"name": name_long}),
                ("Valid", "d" * 256, 400, {"description": description_long}),
                ("n" * 41, "d" * 256, 400, {"name": name_long, "description": description_long}),
                (conflict, "Keep this", 409, {"name": duplicate}),
                (conflict, "d" * 256, 400, {"name": duplicate, "description": description_long}),
            ):
                with self.subTest(path=path, name=name, status=status):
                    self.assert_rejected(user, path, name, description, status, errors)

    def test_valid_add_and_edit_in_both_scopes(self):
        for index, (user, path, _) in enumerate(self.cases):
            with self.subTest(path=path):
                client = self.client(user)
                html = client.get(path)
                self.assertEqual(html.status_code, 200)
                self.assertNotIn(b'is-invalid', html.data)
                name = str(index) * 40
                description = "d" * 255
                response = client.post(path, data={
                    "csrf": "token", "name": name, "description": description,
                })
                self.assertEqual(response.status_code, 302)
                with self.db, self.db.cursor() as cur:
                    cur.execute("SELECT occasion_id,user_id,description FROM occasions WHERE name=%s", (name,))
                    occasion_id, owner, saved = cur.fetchone()
                self.assertEqual(owner, None if user == 1 else user)
                self.assertEqual(saved, description)
                if path.endswith("/edit"):
                    self.assertEqual(occasion_id, int(path.split("/")[-2]))

    def test_scope_and_case_insensitive_conflicts(self):
        # Another user's personal name is allowed, but one's own is reserved.
        self.assert_rejected(2, "/occasions/add", "cAmPuS", "", 409,
                             {"name": "That occasion name is already in use."})
        response = self.client(2).post("/occasions/add", data={
            "csrf": "token", "name": "Studio", "description": "",
        })
        self.assertEqual(response.status_code, 302)
        # Editing the current row without changing its name remains valid.
        for user, path, name in (
            (2, "/occasions/9/edit", "  CAMPUS  "),
            (1, "/occasions/1/edit", "  CASUAL  "),
        ):
            self.assertEqual(self.client(user).post(path, data={
                "csrf": "token", "name": name, "description": "  updated  ",
            }).status_code, 302)

    def test_permissions_and_csrf(self):
        before = self.snapshot()
        for user, path in (
            (2, "/occasions/global/add"),
            (2, "/occasions/1/edit"),
            (3, "/occasions/9/edit"),
            (1, "/occasions/9/edit"),
        ):
            with self.subTest(user=user, path=path):
                client = self.client(user)
                self.assertEqual(client.get(path).status_code, 403)
                self.assertEqual(client.post(path, data={
                    "csrf": "token", "name": "Changed",
                }).status_code, 403)
        for user, path, _ in self.cases:
            client = self.client(user)
            self.assertEqual(client.post(path, data={"name": "Changed"}).status_code, 400)
            self.assertEqual(client.post(path, data={
                "csrf": "wrong", "name": "Changed",
            }).status_code, 400)
            anonymous = self.client(None)
            self.assertEqual(anonymous.get(path).status_code, 401)
            self.assertEqual(anonymous.post(path, data={
                "csrf": "token", "name": "Changed",
            }).status_code, 401)
        self.assertEqual(self.snapshot(), before)
