"""Database access with psycopg2 and raw SQL (no ORM).

One connection per request is opened on first use, stored on flask.g and
closed when the request ends.  All SQL goes through query() / execute() with
%(name)s or %s parameters - never build SQL by joining strings with user input.
"""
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


def init_app(app):
    app.teardown_appcontext(close_conn)
