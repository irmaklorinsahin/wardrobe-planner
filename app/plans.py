"""Calendar, laundry and cost per wear (FR-10, FR-11, FR-12)   [Zeynep Yalçın]

Pages for wardrobe_plans and item_usage_logs. Only plans dated today or later can be
changed or cancelled (past plans are history).
Every query on private data filters by g.user["user_id"] (or joins to a table
that does) so a user can never see another user's rows; use abort(403) when an
id in the URL belongs to someone else. Templates go in app/templates/plans/.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for  # noqa: F401

from .auth import admin_required, login_required  # noqa: F401
from .db import execute, query, transaction  # noqa: F401

bp = Blueprint("plans", __name__, url_prefix="/plans")


def create_usage_logs_for_wear(cur, wear_id):
    """Create one usage log for each garment in a worn outfit."""
    cur.execute("""
        INSERT INTO item_usage_logs
            (item_id, wear_id, worn_date)
        SELECT
            oi.item_id,
            w.wear_id,
            w.worn_date
        FROM wear_logs AS w
        JOIN outfit_items AS oi
            ON w.outfit_id = oi.outfit_id
        WHERE w.wear_id = %s
    """, (wear_id,))

@bp.route("/")
@login_required
def index():
    # TODO (Zeynep): replace this placeholder with your first page.
    # Keep the function name index(): the menu in base.html links to plans.index.
    return render_template("todo.html", title="Calendar", owner="Zeynep Yalçın", frs="FR-10, FR-11, FR-12")
