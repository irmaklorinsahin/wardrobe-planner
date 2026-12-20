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
        o.is_saved,
        o.is_archived,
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

CALENDAR_PHOTOS_SQL = """
    SELECT
        oi.outfit_id,
        c.item_id,
        c.name,
        c.image_path
    FROM outfit_items AS oi
    JOIN outfits AS o
        ON oi.outfit_id = o.outfit_id
    JOIN clothing_items AS c
        ON oi.item_id = c.item_id
    JOIN categories AS cat
        ON c.category_id = cat.category_id
    WHERE o.user_id = %s
        AND c.user_id = %s
        AND oi.outfit_id = ANY(%s)
        AND c.image_path IS NOT NULL
    ORDER BY oi.outfit_id,
        CASE cat.slot
            WHEN 'Outerwear' THEN 1
            WHEN 'Top' THEN 2
            WHEN 'Full body' THEN 2
            WHEN 'Bottom' THEN 3
            WHEN 'Footwear' THEN 4
            WHEN 'Accessory' THEN 5
            ELSE 6
        END,
        c.item_id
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

    # Garment photos for calendar outfits
    outfit_previews = {}

    if plans:
        user_id = g.user["user_id"]

        outfit_ids = list({
            plan["outfit_id"] for plan in plans
        })

        garments = query(
            CALENDAR_PHOTOS_SQL,
            (user_id, user_id, outfit_ids)
        )

        for garment in garments:
            preview = outfit_previews.setdefault(
                garment["outfit_id"], []
            )

            if len(preview) < 4:
                preview.append(garment)

    plans_by_day = {}

    for plan in plans:
        day = plan["planned_date"].day
        plans_by_day.setdefault(day, []).append(plan)

    weeks = calendar.monthcalendar(year, month_number)

    return render_template(
        "plans/index.html",
        weeks=weeks,
        plans_by_day=plans_by_day,
        outfit_previews=outfit_previews,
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

# FR-11: Laundry and garment wear history

LAUNDRY_SQL = """
    SELECT
        l.log_id,
        l.item_id,
        c.name,
        c.image_path,
        l.worn_date,
        l.is_washed
    FROM item_usage_logs AS l
    JOIN clothing_items AS c
        ON l.item_id = c.item_id
    WHERE c.user_id = %s
        AND (%s = 'all' OR l.is_washed = %s)
    ORDER BY l.worn_date DESC, l.log_id DESC
"""

USAGE_OWNER_SQL = """
    SELECT c.user_id
    FROM item_usage_logs AS l
    JOIN clothing_items AS c
        ON l.item_id = c.item_id
    WHERE l.log_id = %s
    FOR UPDATE OF l, c
"""

UPDATE_WASHED_SQL = """
    UPDATE item_usage_logs AS l
    SET is_washed = %s
    FROM clothing_items AS c
    WHERE l.item_id = c.item_id
        AND l.log_id = %s
        AND c.user_id = %s
"""
MARK_ALL_WASHED_SQL = """
    UPDATE item_usage_logs AS l
    SET is_washed = TRUE
    FROM clothing_items AS c
    WHERE l.item_id = c.item_id
        AND l.item_id = %s
        AND c.user_id = %s
        AND l.is_washed = FALSE
"""

ITEM_OWNER_SQL = """
    SELECT item_id, name, user_id
    FROM clothing_items
    WHERE item_id = %s
"""

ITEM_HISTORY_SQL = """
    SELECT
        l.log_id,
        l.worn_date,
        l.is_washed,
        o.title AS outfit_title
    FROM item_usage_logs AS l
    JOIN clothing_items AS c
        ON l.item_id = c.item_id
    JOIN wear_logs AS w
        ON l.wear_id = w.wear_id
    JOIN outfits AS o
        ON w.outfit_id = o.outfit_id
        AND o.user_id = c.user_id
    WHERE l.item_id = %s
        AND c.user_id = %s
    ORDER BY l.worn_date DESC
"""

@bp.route("/laundry")
@login_required
def laundry():
    status = request.args.get("status", "all")

    if status not in ("all", "washed", "unwashed"):
        abort(400)

    logs = query(
        LAUNDRY_SQL,
        (
            g.user["user_id"],
            status,
            status == "washed"
        )
    )

    return render_template(
        "plans/laundry.html",
        logs=logs,
        status=status
    )


@bp.route("/laundry/<int:log_id>/wash", methods=["POST"])
@login_required
def update_washed(log_id):
    washed = request.form.get("is_washed")

    if washed not in ("true", "false"):
        abort(400)

    user_id = g.user["user_id"]

    with transaction() as cur:
        cur.execute(USAGE_OWNER_SQL, (log_id,))
        log = cur.fetchone()

        if log is None:
            abort(404)

        if log["user_id"] != user_id:
            abort(403)

        cur.execute(
            UPDATE_WASHED_SQL,
            (washed == "true", log_id, user_id)
        )

    flash("Laundry status updated.", "success")
    return redirect(url_for("plans.laundry"))

@bp.route("/laundry/items/<int:item_id>/wash-all",
          methods=["POST"])
@login_required
def mark_all_washed(item_id):
    user_id = g.user["user_id"]

    with transaction() as cur:
        cur.execute("""
            SELECT user_id
            FROM clothing_items
            WHERE item_id = %s
            FOR UPDATE
        """, (item_id,))

        item = cur.fetchone()

        if item is None:
            abort(404)

        if item["user_id"] != user_id:
            abort(403)

        cur.execute(
            MARK_ALL_WASHED_SQL,
            (item_id, user_id)
        )

    flash("All usage records for this garment are washed.",
          "success")

    return redirect(url_for("plans.laundry"))

@bp.route("/items/<int:item_id>/history")
@login_required
def item_history(item_id):
    item = query(
        ITEM_OWNER_SQL,
        (item_id,),
        one=True
    )

    if item is None:
        abort(404)

    if item["user_id"] != g.user["user_id"]:
        abort(403)

    logs = query(
        ITEM_HISTORY_SQL,
        (item_id, g.user["user_id"])
    )

    return render_template(
        "plans/item_history.html",
        item=item,
        logs=logs
    )

# FR-12: CQ-04 Cost per wear and underused garments

COST_PER_WEAR_SQL = """
    WITH params AS (
        SELECT
            %s::integer AS user_id,
            %s::date AS today,
            %s::boolean AS only_underused,
            %s::boolean AS include_inactive
    ),

    recent_wears AS (
        SELECT
            l.item_id,
            COUNT(*) AS recent_count
        FROM item_usage_logs AS l
        JOIN clothing_items AS c
            ON l.item_id = c.item_id
        CROSS JOIN params AS prm
        WHERE c.user_id = prm.user_id
            AND l.worn_date >= prm.today - 90
        GROUP BY l.item_id
    ),

    lifetime_wears AS (
        SELECT
            l.item_id,
            COUNT(*) AS lifetime_count,
            MAX(l.worn_date) AS last_worn
        FROM item_usage_logs AS l
        JOIN clothing_items AS c
            ON l.item_id = c.item_id
        CROSS JOIN params AS prm
        WHERE c.user_id = prm.user_id
        GROUP BY l.item_id
    ),

    garment_stats AS (
        SELECT
            c.item_id,
            c.name,
            cat.name AS category,
            c.purchase_price,
            c.is_active,

            COALESCE(r.recent_count, 0) AS recent_wears,
            COALESCE(l.lifetime_count, 0) AS lifetime_wears,

            ROUND(
                c.purchase_price /
                NULLIF(l.lifetime_count, 0),
                2
            ) AS cost_per_wear,

            l.last_worn,
            prm.today - l.last_worn AS days_since_last_wear,

            CASE
                WHEN c.is_active
                    AND COALESCE(r.recent_count, 0) < 2
                    AND COALESCE(
                        c.purchase_date,
                        c.created_at::date
                    ) <= prm.today - 90
                THEN TRUE
                ELSE FALSE
            END AS is_underused

        FROM clothing_items AS c

        JOIN categories AS cat
            ON c.category_id = cat.category_id

        LEFT JOIN recent_wears AS r
            ON c.item_id = r.item_id

        LEFT JOIN lifetime_wears AS l
            ON c.item_id = l.item_id

        CROSS JOIN params AS prm

        WHERE c.user_id = prm.user_id
            AND (c.is_active OR prm.include_inactive)
    )

    SELECT gs.*
    FROM garment_stats AS gs
    CROSS JOIN params AS prm
    WHERE NOT prm.only_underused OR gs.is_underused

    ORDER BY gs.cost_per_wear DESC NULLS LAST,
             gs.item_id
"""

# CQ-09: Monthly plan adherence

PLAN_ADHERENCE_SQL = """
    WITH params AS (
        SELECT
            %s::integer AS user_id,
            %s::date AS today
    ),

    monthly_plans AS (
        SELECT
            date_trunc('month', p.planned_date)::date AS month,

            COUNT(*) AS total_plans,

            COUNT(*) FILTER (
                WHERE w.wear_id IS NOT NULL
            ) AS completed_plans

        FROM wardrobe_plans AS p

        JOIN outfits AS o
            ON p.outfit_id = o.outfit_id

        LEFT JOIN wear_logs AS w
            ON p.outfit_id = w.outfit_id
            AND p.planned_date = w.worn_date

        CROSS JOIN params AS prm

        WHERE o.user_id = prm.user_id
            AND p.planned_date < prm.today

        GROUP BY date_trunc('month', p.planned_date)::date
    ),

    unplanned_wears AS (
        SELECT
            date_trunc('month', w.worn_date)::date AS month,
            COUNT(*) AS unplanned_count

        FROM wear_logs AS w

        JOIN outfits AS o
            ON w.outfit_id = o.outfit_id

        CROSS JOIN params AS prm

        WHERE o.user_id = prm.user_id

            AND NOT EXISTS (
                SELECT 1
                FROM wardrobe_plans AS p
                WHERE p.outfit_id = w.outfit_id
                    AND p.planned_date = w.worn_date
            )

        GROUP BY date_trunc('month', w.worn_date)::date
    )

    SELECT
        COALESCE(m.month, u.month) AS month,
        COALESCE(m.total_plans, 0) AS total_plans,
        COALESCE(m.completed_plans, 0) AS completed_plans,

        ROUND(
            100.0 * m.completed_plans /
            NULLIF(m.total_plans, 0),
            2
        ) AS adherence_percentage,

        COALESCE(u.unplanned_count, 0) AS unplanned_wears

    FROM monthly_plans AS m

    FULL OUTER JOIN unplanned_wears AS u
        ON m.month = u.month

    ORDER BY month
"""

@bp.route("/cost-per-wear")
@login_required
def cost_per_wear():

    only_underused = (
        request.args.get("only_underused") == "1"
    )

    include_inactive = (
        request.args.get("include_inactive") == "1"
    )

    rows = query(
        COST_PER_WEAR_SQL,
        (
            g.user["user_id"],
            _user_today(),
            only_underused,
            include_inactive
        )
    )

    return render_template(
        "plans/cost_per_wear.html",
        rows=rows,
        only_underused=only_underused,
        include_inactive=include_inactive
    )


@bp.route("/plan-adherence")
@login_required
def plan_adherence():

    rows = query(
        PLAN_ADHERENCE_SQL,
        (
            g.user["user_id"],
            _user_today()
        )
    )

    return render_template(
        "plans/plan_adherence.html",
        rows=rows
    )