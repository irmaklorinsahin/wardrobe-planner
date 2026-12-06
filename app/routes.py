"""Pages. Each view runs raw SQL through app/db.py."""
from flask import Blueprint, render_template
from psycopg2 import sql

from .auth import admin_required
from .db import query

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    """Database status: server version, today's date and row count of every table."""
    status = query("SELECT version() AS version, current_database() AS db, "
                   "now()::timestamp(0) AS server_time", one=True)
    tables = query("""
        SELECT table_name
          FROM information_schema.tables
         WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
         ORDER BY table_name
    """)
    counts = []
    for t in tables:
        # Table names come from the catalog, quoted safely with sql.Identifier
        row = query(sql.SQL("SELECT COUNT(*) AS n FROM {}").format(
            sql.Identifier(t["table_name"])), one=True)
        counts.append({"name": t["table_name"], "rows": row["n"]})
    return render_template("index.html", status=status, counts=counts)


@bp.route("/users")
@admin_required
def users():
    """FR-03: every account with its profile (users LEFT JOIN user_profiles). Admin only."""
    rows = query("""
        SELECT u.user_id, u.username, u.email, u.role,
               (u.created_at AT TIME ZONE 'Europe/Istanbul')::date AS registered_on,
               p.preferred_style, p.top_size, p.shoe_size
          FROM users u
          LEFT JOIN user_profiles p ON p.user_id = u.user_id
         ORDER BY u.user_id
    """)
    return render_template("users.html", users=rows)
