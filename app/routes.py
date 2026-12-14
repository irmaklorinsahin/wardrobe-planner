"""Start page (GET /)                                                [Irmak Lorin Şahin]

    not logged in  -> welcome page with log in / register
    logged in      -> the user's own dashboard: counts, upcoming plans, recent wears

Every query filters by the logged-in user's id (NFR-01) and uses user_today(user_id),
so "today" and "upcoming" follow the user's own time zone.
The database status table that used to be here is now the admin page /admin/status.
"""
from flask import Blueprint, g, render_template

from .db import query

bp = Blueprint("main", __name__)

DASHBOARD_COUNTS_SQL = """
    SELECT user_today(%(user_id)s) AS today,
           (SELECT COUNT(*) FROM clothing_items
             WHERE user_id = %(user_id)s AND is_active) AS garments,
           (SELECT COUNT(*) FROM outfits
             WHERE user_id = %(user_id)s AND is_saved AND NOT is_archived) AS outfits,
           (SELECT COUNT(*) FROM wear_logs w JOIN outfits o ON o.outfit_id = w.outfit_id
             WHERE o.user_id = %(user_id)s
               AND w.worn_date > user_today(%(user_id)s) - 30) AS wears_30_days,
           (SELECT COUNT(DISTINCT u.item_id)
              FROM item_usage_logs u JOIN clothing_items ci ON ci.item_id = u.item_id
             WHERE ci.user_id = %(user_id)s AND NOT u.is_washed) AS to_wash
"""

UPCOMING_PLANS_SQL = """
    SELECT p.planned_date, o.outfit_id, o.title, oc.name AS occasion
      FROM wardrobe_plans p
      JOIN outfits o ON o.outfit_id = p.outfit_id
      LEFT JOIN occasions oc ON oc.occasion_id = o.occasion_id
     WHERE o.user_id = %(user_id)s
       AND p.planned_date >= user_today(%(user_id)s)
     ORDER BY p.planned_date, o.title
     LIMIT 4
"""

RECENT_WEARS_SQL = """
    SELECT w.worn_date, o.outfit_id, o.title, oc.name AS occasion
      FROM wear_logs w
      JOIN outfits o ON o.outfit_id = w.outfit_id
      LEFT JOIN occasions oc ON oc.occasion_id = w.occasion_id
     WHERE o.user_id = %(user_id)s
     ORDER BY w.worn_date DESC, w.wear_id DESC
     LIMIT 4
"""


@bp.route("/")
def index():
    if g.user is None:
        return render_template("welcome.html")
    params = {"user_id": g.user["user_id"]}
    return render_template("index.html",
                           counts=query(DASHBOARD_COUNTS_SQL, params, one=True),
                           plans=query(UPCOMING_PLANS_SQL, params),
                           wears=query(RECENT_WEARS_SQL, params))
