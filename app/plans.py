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

import calendar
from datetime import date

from psycopg2 import errors

bp = Blueprint("plans", __name__, url_prefix="/plans")

CALENDAR_SQL = """
    SELECT
        p.plan_id,
        p.outfit_id,
        o.title,
        p.planned_date,
        p.notes,
        CASE
            WHEN w.wear_id IS NOT NULL THEN 'Worn'
            WHEN p.planned_date < %s THEN 'Not worn'
            ELSE 'Planned'
        END AS status
    FROM wardrobe_plans AS p
    JOIN outfits AS o
        ON p.outfit_id = o.outfit_id
    LEFT JOIN wear_logs AS w
        ON p.outfit_id = w.outfit_id
        AND p.planned_date = w.worn_date
    WHERE o.user_id = %s
        AND p.planned_date BETWEEN %s AND %s
    ORDER BY p.planned_date, o.title
"""

SAVED_OUTFITS_SQL = """
    SELECT outfit_id, title
    FROM outfits
    WHERE user_id = %s
        AND is_saved = TRUE
        AND is_archived = FALSE
    ORDER BY title
"""

INSERT_PLAN_SQL = """
    INSERT INTO wardrobe_plans
        (outfit_id, planned_date, notes)
    VALUES (%s, %s, %s)
"""
def _user_today():
    row = query(
        "SELECT user_today(%s) AS today",
        (g.user["user_id"],),
        one=True
    )
    return row["today"]

PLAN_BY_ID_SQL = """
    SELECT p.plan_id, p.outfit_id, p.planned_date,
           p.notes, o.title, o.user_id,
           o.is_saved, o.is_archived
    FROM wardrobe_plans AS p
    JOIN outfits AS o
        ON p.outfit_id = o.outfit_id
    WHERE p.plan_id = %s
"""

LOCK_PLAN_SQL = PLAN_BY_ID_SQL + " FOR UPDATE OF o, p"

MOVE_PLAN_SQL = """
    UPDATE wardrobe_plans
    SET planned_date = %s
    WHERE plan_id = %s
"""

DELETE_PLAN_SQL = """
    DELETE FROM wardrobe_plans
    WHERE plan_id = %s
"""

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
    today = _user_today()

    month = request.args.get("month", today.isoformat()[:7])

    try:
        first_day = date.fromisoformat(month + "-01")
    except ValueError:
        abort(400)

    year = first_day.year
    month_number = first_day.month

    last_day = date(
        year,
        month_number,
        calendar.monthrange(year, month_number)[1]
    )

    plans = query(
        CALENDAR_SQL,
        (today, g.user["user_id"], first_day, last_day)
    )

    plans_by_day = {}

    for plan in plans:
        day = plan["planned_date"].day
        plans_by_day.setdefault(day, []).append(plan)

    weeks = calendar.monthcalendar(year, month_number)

    return render_template(
        "plans/index.html",
        weeks=weeks,
        plans_by_day=plans_by_day,
        month=first_day.isoformat()[:7],
        month_name=calendar.month_name[month_number],
        year=year,
        today=today,
        first_day=first_day
    )

@bp.route("/new", methods=["GET", "POST"])
@login_required
def add():
    today = _user_today()
    user_id = g.user["user_id"]

    outfits = query(SAVED_OUTFITS_SQL, (user_id,))

    form = {
        "outfit_id": "",
        "planned_date": today.isoformat(),
        "notes": ""
    }

    problems = {}
    status = 200

    if request.method == "POST":
        form = {
            "outfit_id": request.form.get("outfit_id", ""),
            "planned_date": request.form.get("planned_date", ""),
            "notes": request.form.get("notes", "").strip()
        }

        outfit_id = request.form.get("outfit_id", type=int)

        if outfit_id is None or not 0 < outfit_id <= 2147483647:
            problems["outfit_id"] = "Select a valid outfit."

        try:
            planned_date = date.fromisoformat(form["planned_date"])

            if planned_date < today:
                problems["planned_date"] = (
                    "Plans cannot be scheduled in the past."
                )

        except ValueError:
            problems["planned_date"] = "Enter a valid date."

        if len(form["notes"]) > 255:
            problems["notes"] = "Notes cannot exceed 255 characters."

        if not problems:
            try:
                with transaction() as cur:
                    cur.execute("""
                        SELECT user_id, is_saved, is_archived
                        FROM outfits
                        WHERE outfit_id = %s
                        FOR UPDATE
                    """, (outfit_id,))

                    outfit = cur.fetchone()

                    if outfit is None:
                        abort(404)

                    if outfit["user_id"] != user_id:
                        abort(403)

                    if not outfit["is_saved"] or outfit["is_archived"]:
                        problems["outfit_id"] = (
                            "Select a saved, non-archived outfit."
                        )
                    else:
                        cur.execute(
                            INSERT_PLAN_SQL,
                            (
                                outfit_id,
                                planned_date,
                                form["notes"] or None
                            )
                        )

            except errors.UniqueViolation:
                problems["planned_date"] = (
                    "This outfit is already planned for this date."
                )
                status = 409

            else:
                if not problems:
                    flash("Plan added successfully.", "success")
                    return redirect(url_for(
                        "plans.index",
                        month=planned_date.isoformat()[:7]
                    ))

        if problems and status == 200:
            status = 400

    return render_template(
        "plans/form.html",
        outfits=outfits,
        form=form,
        problems=problems,
        today=today
    ), status

def _check_plan(plan, today):
    if plan is None:
        abort(404)

    if plan["user_id"] != g.user["user_id"]:
        abort(403)

    if plan["planned_date"] < today:
        abort(409)

@bp.route("/<int:plan_id>/move", methods=["GET", "POST"])
@login_required
def move(plan_id):
    today = _user_today()
    problems = {}
    status = 200

    plan = query(PLAN_BY_ID_SQL, (plan_id,), one=True)
    _check_plan(plan, today)

    if not plan["is_saved"] or plan["is_archived"]:
        abort(409)

    form_date = plan["planned_date"].isoformat()

    if request.method == "POST":
        form_date = request.form.get("planned_date", "")

        try:
            new_date = date.fromisoformat(form_date)

            if new_date < today:
                problems["planned_date"] = (
                    "Plans cannot be moved to the past."
                )

        except ValueError:
            problems["planned_date"] = "Enter a valid date."

        if problems:
            status = 400
        else:
            try:
                with transaction() as cur:
                    cur.execute(LOCK_PLAN_SQL, (plan_id,))
                    plan = cur.fetchone()

                    _check_plan(plan, today)

                    if not plan["is_saved"] or plan["is_archived"]:
                        abort(409)

                    cur.execute(
                        MOVE_PLAN_SQL,
                        (new_date, plan_id)
                    )

            except errors.UniqueViolation:
                problems["planned_date"] = (
                    "This outfit is already planned for this date."
                )
                status = 409

            else:
                flash("Plan moved successfully.", "success")

                return redirect(url_for(
                    "plans.index",
                    month=new_date.isoformat()[:7]
                ))

    return render_template(
        "plans/move.html",
        plan=plan,
        form_date=form_date,
        problems=problems,
        today=today
    ), status

@bp.route("/<int:plan_id>/cancel", methods=["POST"])
@login_required
def cancel(plan_id):
    today = _user_today()

    with transaction() as cur:
        cur.execute(LOCK_PLAN_SQL, (plan_id,))
        plan = cur.fetchone()

        _check_plan(plan, today)

        month = plan["planned_date"].isoformat()[:7]

        cur.execute(DELETE_PLAN_SQL, (plan_id,))

    flash("Plan cancelled successfully.", "success")

    return redirect(url_for("plans.index", month=month))