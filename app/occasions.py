"""Occasion management, outfit wears and analytics (FR-13–FR-15)."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import Error, errors

from . import plans
from .auth import admin_required, login_required
from .db import query, transaction

bp = Blueprint("occasions", __name__, url_prefix="/occasions")
OCCASION_ANALYSIS_SQL = """
WITH current_outfits AS (
    SELECT COALESCE(occasion_id, 0) AS occ_key,
           COUNT(*) AS outfit_count,
           COUNT(*) FILTER (WHERE is_favorite)::numeric / COUNT(*) AS favorite_ratio
    FROM outfits
    WHERE user_id = %(user_id)s AND is_saved AND NOT is_archived
    GROUP BY COALESCE(occasion_id, 0)
), historical_wears AS (
    SELECT COALESCE(w.occasion_id, 0) AS occ_key, COUNT(*) AS wears
    FROM wear_logs w JOIN outfits o USING (outfit_id)
    WHERE o.user_id = %(user_id)s
    GROUP BY COALESCE(w.occasion_id, 0)
), outfit_values AS (
    SELECT oi.outfit_id,
           CASE WHEN BOOL_AND(ci.purchase_price IS NOT NULL)
                THEN SUM(ci.purchase_price) END AS outfit_value
    FROM outfit_items oi
    JOIN clothing_items ci USING (item_id)
    JOIN outfits o USING (outfit_id)
    WHERE o.user_id = %(user_id)s
    GROUP BY oi.outfit_id
), outfit_wears AS (
    SELECT w.outfit_id, COUNT(*) AS wear_count
    FROM wear_logs w JOIN outfits o USING (outfit_id)
    WHERE o.user_id = %(user_id)s
    GROUP BY w.outfit_id
), costs AS (
    SELECT COALESCE(o.occasion_id, 0) AS occ_key,
           AVG(v.outfit_value / NULLIF(w.wear_count, 0)) AS avg_cost_per_wear
    FROM outfits o
    JOIN outfit_values v USING (outfit_id)
    JOIN outfit_wears w USING (outfit_id)
    WHERE o.user_id = %(user_id)s
    GROUP BY COALESCE(o.occasion_id, 0)
), combined AS (
    SELECT COALESCE(c.occ_key, h.occ_key, k.occ_key) AS occ_key,
           c.outfit_count, c.favorite_ratio, h.wears, k.avg_cost_per_wear
    FROM current_outfits c
    FULL OUTER JOIN historical_wears h ON h.occ_key = c.occ_key
    FULL OUTER JOIN costs k ON k.occ_key = COALESCE(c.occ_key, h.occ_key)
), visible_occasions AS (
    SELECT occasion_id AS occ_key, name, is_active
    FROM occasions WHERE user_id IS NULL OR user_id = %(user_id)s
    UNION ALL
    SELECT 0, 'Unclassified', NULL::boolean
)
SELECT v.occ_key AS occasion_id, v.name AS occasion,
       v.is_active, COALESCE(c.outfit_count, 0) AS outfit_count,
       ROUND(COALESCE(c.favorite_ratio, 0), 4) AS favorite_ratio,
       COALESCE(c.wears, 0) AS wears,
       ROUND(c.avg_cost_per_wear, 2) AS avg_cost_per_wear,
       RANK() OVER (ORDER BY COALESCE(c.wears, 0) DESC) AS wear_rank
FROM visible_occasions v
LEFT JOIN combined c USING (occ_key)
ORDER BY wear_rank, LOWER(v.name), v.occ_key
"""

DAILY_WEAR_HISTORY_SQL = """
WITH history AS (
    SELECT w.wear_id, o.outfit_id, o.title, o.is_archived,
           w.worn_date, COALESCE(oc.name, 'Unclassified') AS occasion,
           w.notes,
           LAG(w.worn_date) OVER (
               PARTITION BY w.outfit_id ORDER BY w.worn_date
           ) AS previous_worn_date
    FROM wear_logs w
    JOIN outfits o USING (outfit_id)
    LEFT JOIN occasions oc ON oc.occasion_id = w.occasion_id
    WHERE o.user_id = %(user_id)s
)
SELECT *, worn_date - previous_worn_date AS gap_days
FROM history
ORDER BY worn_date DESC, outfit_id
"""

MONTHLY_WEAR_SUMMARY_SQL = """
WITH history AS (
    SELECT o.outfit_id, o.title, w.worn_date,
           w.worn_date - LAG(w.worn_date) OVER (
               PARTITION BY w.outfit_id ORDER BY w.worn_date
           ) AS gap_days
    FROM wear_logs w JOIN outfits o USING (outfit_id)
    WHERE o.user_id = %(user_id)s
)
SELECT outfit_id, title, date_trunc('month', worn_date)::date AS month,
       COUNT(*) AS wears,
       ROUND(AVG(gap_days), 2) AS avg_gap_days,
       MAX(gap_days) AS longest_gap_days
FROM history
GROUP BY outfit_id, title, date_trunc('month', worn_date)::date
ORDER BY month DESC, outfit_id
"""


@bp.get("/")
@login_required
def index():
    rows = query("""
        SELECT * FROM occasions WHERE user_id IS NULL OR user_id = %s
        ORDER BY user_id NULLS FIRST, LOWER(name), occasion_id
    """, (g.user["user_id"],))
    return render_template("occasions/index.html", occasions=rows, global_only=False)


@bp.get("/global")
@admin_required
def global_index():
    rows = query("SELECT * FROM occasions WHERE user_id IS NULL ORDER BY LOWER(name)")
    return render_template("occasions/index.html", occasions=rows, global_only=True)


def _check_owner(row):
    if row is None:
        abort(404)
    if row["user_id"] is None:
        if g.user["role"] != "admin":
            abort(403)
    elif row["user_id"] != g.user["user_id"]:
        abort(403)


def _occasion_form(occasion_id=None, global_scope=False):
    if occasion_id is None:
        row = {"user_id": None if global_scope else g.user["user_id"],
               "name": "", "description": ""}
    else:
        row = query("SELECT * FROM occasions WHERE occasion_id = %s", (occasion_id,), one=True)
        _check_owner(row)
    owner = row["user_id"]
    destination = "occasions.global_index" if owner is None else "occasions.index"
    if request.method == "GET":
        return render_template("occasions/form.html", row=row, destination=destination,
                               field_errors={})

    row = dict(row, name=request.form.get("name", ""),
               description=request.form.get("description", ""))
    name = row["name"].strip()
    description = row["description"].strip()
    field_errors = {}
    if not name:
        field_errors["name"] = "Enter an occasion name."
    elif len(name) > 40:
        field_errors["name"] = "Enter a name of at most 40 characters."
    if len(description) > 255:
        field_errors["description"] = "Enter a description of at most 255 characters."
    if "name" in field_errors:
        return render_template("occasions/form.html", row=row, destination=destination,
                               field_errors=field_errors), 400

    try:
        with transaction() as cur:
            # Global and personal names use different indexes. Serialize the
            # cross-scope check with all other writes to the occasions table.
            cur.execute("LOCK TABLE occasions IN SHARE ROW EXCLUSIVE MODE")
            if occasion_id is not None:
                cur.execute("SELECT * FROM occasions WHERE occasion_id = %s", (occasion_id,))
                _check_owner(cur.fetchone())
            cur.execute("""
                SELECT 1 FROM occasions
                WHERE LOWER(name) = LOWER(%s) AND occasion_id IS DISTINCT FROM %s
                  AND (%s::integer IS NULL OR user_id IS NULL OR user_id = %s)
                LIMIT 1
            """, (name, occasion_id, owner, owner))
            if cur.fetchone():
                raise errors.UniqueViolation()
            if field_errors:
                return render_template("occasions/form.html", row=row, destination=destination,
                                       field_errors=field_errors), 400
            if occasion_id is None:
                cur.execute("INSERT INTO occasions (user_id, name, description) VALUES (%s, %s, %s)",
                            (owner, name, description or None))
            else:
                cur.execute("UPDATE occasions SET name = %s, description = %s WHERE occasion_id = %s",
                            (name, description or None, occasion_id))
    except errors.UniqueViolation:
        field_errors["name"] = "That occasion name is already in use."
        status = 400 if "description" in field_errors else 409
        return render_template("occasions/form.html", row=row, destination=destination,
                               field_errors=field_errors), status

    flash("Occasion saved.", "success")
    return redirect(url_for(destination))


@bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    return _occasion_form()


@bp.route("/global/add", methods=["GET", "POST"])
@admin_required
def add_global():
    return _occasion_form(global_scope=True)


@bp.route("/<int:occasion_id>/edit", methods=["GET", "POST"])
@login_required
def edit(occasion_id):
    return _occasion_form(occasion_id)


@bp.post("/<int:occasion_id>/<any(deactivate,reactivate,delete):action>")
@login_required
def change(occasion_id, action):
    try:
        with transaction() as cur:
            cur.execute("SELECT user_id FROM occasions WHERE occasion_id = %s FOR UPDATE", (occasion_id,))
            row = cur.fetchone()
            _check_owner(row)
            if action == "delete":
                cur.execute("DELETE FROM occasions WHERE occasion_id = %s", (occasion_id,))
            else:
                cur.execute("UPDATE occasions SET is_active = %s WHERE occasion_id = %s",
                            (action == "reactivate", occasion_id))
    except errors.ForeignKeyViolation:
        return _problem(409, "This occasion is in use. Deactivate it to preserve its history.")
    flash("Occasion updated.", "success")
    return redirect(url_for("occasions.global_index" if row["user_id"] is None else "occasions.index"))


def _problem(status, message):
    return render_template("occasions/problem.html", message=message), status


@bp.get("/analytics")
@login_required
def analytics():
    rows = query(OCCASION_ANALYSIS_SQL, {"user_id": g.user["user_id"]})
    return render_template("occasions/analytics.html", rows=rows)


@bp.get("/wears")
@login_required
def wears():
    user_id = g.user["user_id"]
    outfits = query("""
        SELECT outfit_id, title FROM outfits
        WHERE user_id = %s AND is_saved AND NOT is_archived ORDER BY LOWER(title), outfit_id
    """, (user_id,))
    params = {"user_id": user_id}
    history = query(DAILY_WEAR_HISTORY_SQL, params)
    monthly = query(MONTHLY_WEAR_SUMMARY_SQL, params)
    today = query("SELECT user_today(%s) AS today",
                  (user_id,), one=True)["today"]
    return render_template("occasions/wears.html", outfits=outfits, history=history,
                           monthly=monthly, today=today,
                           can_record=callable(getattr(plans, "create_usage_logs_for_wear", None)))


class WearProblem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


@bp.post("/wears")
@login_required
def record_wear():
    outfit_id = request.form.get("outfit_id", type=int)
    notes = request.form.get("notes", "").strip()
    try:
        worn_date = date.fromisoformat(request.form.get("worn_date", ""))
    except ValueError:
        return _problem(400, "Choose a valid wear date.")
    if outfit_id is None or len(notes) > 255:
        return _problem(400, "Choose an outfit and enter at most 255 characters of notes.")

    user_id = g.user["user_id"]
    try:
        with transaction() as cur:
            cur.execute("""
                SELECT o.*, user_today(u.user_id) AS today,
                       (u.created_at AT TIME ZONE 'Europe/Istanbul')::date AS registered
                FROM outfits o JOIN users u USING (user_id)
                WHERE o.outfit_id = %s FOR UPDATE OF o
            """, (outfit_id,))
            outfit = cur.fetchone()
            if outfit is None:
                abort(404)
            if outfit["user_id"] != user_id:
                abort(403)
            if not outfit["is_saved"] or outfit["is_archived"]:
                raise WearProblem(409, "Choose a saved, unarchived outfit.")
            if not outfit["registered"] <= worn_date <= outfit["today"]:
                raise WearProblem(400, "The wear date must be between your registration date and today.")
            cur.execute("""
                SELECT c.item_id, c.user_id, c.is_active, c.purchase_date
                FROM outfit_items oi JOIN clothing_items c USING (item_id)
                WHERE oi.outfit_id = %s ORDER BY c.item_id FOR UPDATE OF c
            """, (outfit_id,))
            garments = cur.fetchall()
            if len(garments) < 2 or any(
                item["user_id"] != user_id or not item["is_active"] for item in garments
            ):
                raise WearProblem(409, "The outfit needs at least two active garments from your wardrobe.")
            if any(item["purchase_date"] and item["purchase_date"] > worn_date for item in garments):
                raise WearProblem(400, "The wear date cannot be before a garment purchase.")
            outfit_items = [item["item_id"] for item in garments]
            cur.execute("""
                SELECT 1 FROM wear_logs WHERE outfit_id = %s AND worn_date = %s
                UNION ALL
                SELECT 1 FROM item_usage_logs WHERE item_id = ANY(%s) AND worn_date = %s
                LIMIT 1
            """, (outfit_id, worn_date, outfit_items, worn_date))
            if cur.fetchone():
                raise WearProblem(409, "This outfit or one of its garments was already worn that day.")
            writer = getattr(plans, "create_usage_logs_for_wear", None)
            if not callable(writer):
                raise WearProblem(503, "Wear recording is waiting for the garment usage integration.")
            cur.execute("""
                INSERT INTO wear_logs (outfit_id, occasion_id, worn_date, notes)
                VALUES (%s, %s, %s, %s) RETURNING wear_id
            """, (outfit_id, outfit["occasion_id"], worn_date, notes or None))
            wear_id = cur.fetchone()["wear_id"]
            writer(cur, wear_id)
            cur.execute("SELECT item_id, worn_date FROM item_usage_logs WHERE wear_id = %s ORDER BY item_id",
                        (wear_id,))
            if [(row["item_id"], row["worn_date"]) for row in cur.fetchall()] != [
                (item_id, worn_date) for item_id in outfit_items
            ]:
                raise WearProblem(409, "The generated usage records do not match the outfit.")
    except errors.UniqueViolation:
        return _problem(409, "This outfit or one of its garments was already worn that day.")
    except Error as error:
        if error.pgcode == "WP409":
            return _problem(409, "A garment usage conflict prevented this wear from being saved.")
        raise
    except WearProblem as error:
        return _problem(error.status, str(error))

    flash("Wear recorded.", "success")
    return redirect(url_for("occasions.wears"))


@bp.post("/wears/<int:wear_id>/<any(notes,delete):action>")
@login_required
def change_wear(wear_id, action):
    notes = request.form.get("notes", "").strip()
    if action == "notes" and len(notes) > 255:
        return _problem(400, "Enter at most 255 characters of notes.")
    with transaction() as cur:
        cur.execute("""
            SELECT o.user_id FROM wear_logs w JOIN outfits o USING (outfit_id)
            WHERE w.wear_id = %s FOR UPDATE OF w
        """, (wear_id,))
        row = cur.fetchone()
        if row is None:
            abort(404)
        if row["user_id"] != g.user["user_id"]:
            abort(403)
        if action == "delete":
            cur.execute("DELETE FROM wear_logs WHERE wear_id = %s", (wear_id,))
        else:
            cur.execute("UPDATE wear_logs SET notes = %s WHERE wear_id = %s", (notes or None, wear_id))
    flash("Wear updated.", "success")
    return redirect(url_for("occasions.wears"))
