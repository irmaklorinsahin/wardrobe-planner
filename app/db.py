"""Database access with psycopg2 and raw SQL (no ORM).

One connection per request is opened on first use, stored on flask.g and
closed when the request ends.  All SQL goes through query() / execute() /
transaction() with %(name)s or %s parameters - never build SQL by joining
strings with user input.
"""
from contextlib import contextmanager

import psycopg2
import psycopg2.extras
from flask import current_app, g


def get_conn():
    if "db" not in g:
        g.db = psycopg2.connect(current_app.config["DATABASE_URL"])
    return g.db


def close_conn(exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        if exc is not None:
            conn.rollback()
        conn.close()


def query(sql, params=None, one=False):
    """Run a SELECT and return rows as dicts (or a single dict when one=True)."""
    with get_conn().cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        return cur.fetchone() if one else cur.fetchall()


def execute(sql, params=None):
    """Run INSERT / UPDATE / DELETE and commit; rolls back if it fails."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rowcount = cur.rowcount
        conn.commit()
        return rowcount
    except Exception:
        conn.rollback()
        raise


@contextmanager
def transaction():
    """Run several statements as ONE transaction (all or nothing).

        with transaction() as cur:
            cur.execute("INSERT ... RETURNING user_id", (...))
            new_id = cur.fetchone()["user_id"]
            cur.execute("INSERT ...", (new_id,))

    Commits when the block ends; if any statement fails, everything is rolled
    back and the error is raised again so the view can show a message.
    """
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_app(app):
    app.teardown_appcontext(close_conn)
