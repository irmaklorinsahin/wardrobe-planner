"""Outfits and their garments (FR-07, FR-08, FR-09) [Hiranur Karasungur]"""

import psycopg2

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import login_required
from .db import query, transaction

bp = Blueprint("outfits", __name__, url_prefix="/outfits")


@bp.route("/")
@login_required
def index():
    user_id = g.user["user_id"]
    view = request.args.get("view", "all")
    occasion_id = request.args.get("occasion_id", type=int)

    if view not in ("all", "saved", "draft", "favorite"):
        view = "all"

    occasions = query("""
        SELECT occasion_id, name
        FROM occasions
        WHERE user_id IS NULL OR user_id = %s
        ORDER BY name
    """, (user_id,))

    outfits = query("""
        SELECT o.outfit_id, o.title, o.description,
               o.is_saved, o.is_favorite, o.is_archived,
               oc.name AS occasion_name,
               COUNT(oi.item_id) AS garment_count
        FROM outfits o
        LEFT JOIN occasions oc
            ON oc.occasion_id = o.occasion_id
            AND (oc.user_id IS NULL OR oc.user_id = o.user_id)
        LEFT JOIN outfit_items oi
            ON oi.outfit_id = o.outfit_id
        WHERE o.user_id = %(user_id)s
          AND (
              %(occasion_id)s::int IS NULL
              OR o.occasion_id = %(occasion_id)s
          )
          AND (
              %(view)s = 'all'
              OR (%(view)s = 'saved' AND o.is_saved)
              OR (%(view)s = 'draft' AND NOT o.is_saved)
              OR (%(view)s = 'favorite' AND o.is_favorite)
          )
        GROUP BY o.outfit_id, oc.name
        ORDER BY o.created_at DESC, o.outfit_id DESC
    """, {
        "user_id": user_id,
        "occasion_id": occasion_id,
        "view": view,
    })

    # Fetch the garments for the displayed outfits in wearing order, once.
    outfit_previews = {}
    if outfits:
        preview_items = query("""
            SELECT oi.outfit_id, ci.item_id, ci.name, ci.image_path
            FROM outfit_items oi
            JOIN outfits o ON o.outfit_id = oi.outfit_id
            JOIN clothing_items ci ON ci.item_id = oi.item_id
            JOIN categories c ON c.category_id = ci.category_id
            WHERE o.user_id = %s AND ci.user_id = %s
              AND oi.outfit_id = ANY(%s)
            ORDER BY oi.outfit_id,
                     CASE c.slot
                         WHEN 'Outerwear' THEN 1
                         WHEN 'Top' THEN 2
                         WHEN 'Full body' THEN 2
                         WHEN 'Bottom' THEN 3
                         WHEN 'Footwear' THEN 4
                         WHEN 'Accessory' THEN 5
                         ELSE 6
                     END,
                     ci.item_id
        """, (user_id, user_id, [o["outfit_id"] for o in outfits]))

        for garment in preview_items:
            preview = outfit_previews.setdefault(garment["outfit_id"], [])
            if len(preview) < 4:
                preview.append(garment)

    return render_template(
        "outfits/index.html",
        outfits=outfits,
        outfit_previews=outfit_previews,
        occasions=occasions,
        view=view,
        occasion_id=occasion_id,
    )


@bp.route("/<int:outfit_id>")
@login_required
def detail(outfit_id):
    user_id = g.user["user_id"]

    outfit = query("""
        SELECT o.*, oc.name AS occasion_name
        FROM outfits o
        LEFT JOIN occasions oc
            ON oc.occasion_id = o.occasion_id
            AND (oc.user_id IS NULL OR oc.user_id = o.user_id)
        WHERE o.outfit_id = %s AND o.user_id = %s
    """, (outfit_id, user_id), one=True)

    if outfit is None:
        abort(403)

    garments = query("""
        SELECT ci.item_id, ci.name, ci.color, ci.image_path,
               ci.brand, ci.season, ci.is_active,
               c.name AS category_name, c.slot
        FROM outfit_items oi
        JOIN outfits o
            ON o.outfit_id = oi.outfit_id
        JOIN clothing_items ci
            ON ci.item_id = oi.item_id
        JOIN categories c
            ON c.category_id = ci.category_id
        WHERE o.outfit_id = %s
          AND o.user_id = %s
          AND ci.user_id = %s
        ORDER BY c.slot, ci.name
    """, (outfit_id, user_id, user_id))

    return render_template(
        "outfits/detail.html",
        outfit=outfit,
        garments=garments,
    )



@bp.route("/create", methods=["GET", "POST"])
@login_required
def create():
    return outfit_form()


@bp.route("/<int:outfit_id>/edit", methods=["GET", "POST"])
@login_required
def edit(outfit_id):
    return outfit_form(outfit_id)


@bp.route("/mix-match", methods=["GET", "POST"])
@login_required
def mix_match():
    return outfit_form(mix_match=True)


def outfit_form(outfit_id=None, mix_match=False):
    user_id = g.user["user_id"]
    outfit = None
    selected_ids = []
    error = None

    if outfit_id is not None:
        outfit = query("""
            SELECT *
            FROM outfits
            WHERE outfit_id = %s AND user_id = %s
        """, (outfit_id, user_id), one=True)

        if outfit is None:
            abort(403)

        if outfit["is_archived"]:
            flash("Archived outfits cannot be edited.", "warning")
            return redirect(url_for("outfits.detail", outfit_id=outfit_id))

        selected_ids = [
            row["item_id"]
            for row in query("""
                SELECT item_id
                FROM outfit_items
                WHERE outfit_id = %s
            """, (outfit_id,))
        ]

    title = outfit["title"] if outfit else ""
    description = (outfit["description"] or "") if outfit else ""
    occasion_id = outfit["occasion_id"] if outfit else None

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        occasion_id = request.form.get("occasion_id", type=int)
        selected_ids = request.form.getlist("item_ids", type=int)

        try:
            with transaction() as cur:

                if not title or len(title) > 100:
                    raise ValueError(
                        "Enter a title between 1 and 100 characters."
                    )

                if len(description) > 500:
                    raise ValueError(
                        "Description cannot exceed 500 characters."
                    )

                if len(set(selected_ids)) < 2:
                    raise ValueError(
                        "Please select at least two garments."
                    )

                if len(selected_ids) != len(set(selected_ids)):
                    raise ValueError(
                        "A garment cannot be selected twice."
                    )

                cur.execute("""
                    SELECT ci.item_id, c.slot
                    FROM clothing_items ci
                    JOIN categories c ON c.category_id = ci.category_id
                    WHERE ci.user_id = %s
                      AND ci.is_active = TRUE
                      AND ci.item_id = ANY(%s)
                    FOR UPDATE OF ci
                """, (user_id, selected_ids))

                selected_garments = cur.fetchall()
                if len(selected_garments) != len(selected_ids):
                    raise ValueError(
                        "Select only your own active garments."
                    )

                if mix_match:
                    slots = [row["slot"] for row in selected_garments]
                    layout = request.form.get("layout")
                    required = {
                        "separates": {"Top", "Bottom", "Footwear"},
                        "full_body": {"Full body", "Footwear"},
                    }.get(layout)
                    if (required is None
                            or len(slots) != len(set(slots))
                            or not required.issubset(slots)
                            or not set(slots).issubset(
                                required | {"Outerwear", "Accessory"})):
                        raise ValueError("Choose one garment for each required slot.")

                if occasion_id is not None:
                    cur.execute("""
                        SELECT occasion_id
                        FROM occasions
                        WHERE occasion_id = %s
                          AND is_active = TRUE
                          AND (user_id IS NULL OR user_id = %s)
                        FOR SHARE
                    """, (occasion_id, user_id))

                    if cur.fetchone() is None:
                        raise ValueError("Invalid occasion.")

                if outfit_id is None:
                    cur.execute("""
                        INSERT INTO outfits
                            (user_id, occasion_id, title,
                             description, is_saved)
                        VALUES (%s, %s, %s, %s, TRUE)
                        RETURNING outfit_id
                    """, (
                        user_id, occasion_id,
                        title, description or None
                    ))

                    saved_id = cur.fetchone()["outfit_id"]

                else:
                    cur.execute("""
                        UPDATE outfits
                        SET title = %s,
                            description = %s,
                            occasion_id = %s
                        WHERE outfit_id = %s
                          AND user_id = %s
                        RETURNING outfit_id
                    """, (
                        title, description or None,
                        occasion_id, outfit_id, user_id
                    ))

                    updated = cur.fetchone()

                    if updated is None:
                        abort(403)

                    saved_id = updated["outfit_id"]

                    cur.execute("""
                        DELETE FROM outfit_items
                        WHERE outfit_id = %s
                    """, (saved_id,))

                cur.executemany("""
                    INSERT INTO outfit_items (outfit_id, item_id)
                    VALUES (%s, %s)
                """, [
                    (saved_id, item_id)
                    for item_id in selected_ids
                ])

            flash("Outfit saved successfully.", "success")

            return redirect(url_for(
                "outfits.detail",
                outfit_id=saved_id
            ))

        except ValueError as exc:
            error = str(exc)

        except psycopg2.Error:
            error = "The outfit could not be saved. Please try again."

    garments = query("""
        SELECT ci.item_id, ci.name, ci.color, ci.image_path,
               c.name AS category_name, c.slot
        FROM clothing_items ci
        JOIN categories c
            ON c.category_id = ci.category_id
        WHERE ci.user_id = %s
          AND ci.is_active = TRUE
        ORDER BY c.slot, ci.name
    """, (user_id,))

    occasions = query("""
        SELECT occasion_id, name
        FROM occasions
        WHERE is_active = TRUE
          AND (user_id IS NULL OR user_id = %s)
        ORDER BY name
    """, (user_id,))

    return render_template(
        "outfits/mix_match.html" if mix_match else "outfits/form.html",
        outfit=outfit,
        title=title,
        description=description,
        occasion_id=occasion_id,
        selected_ids=selected_ids,
        garments=garments,
        occasions=occasions,
        error=error,
    )



@bp.route("/<int:outfit_id>/action", methods=["POST"])
@login_required
def outfit_action(outfit_id):
    user_id = g.user["user_id"]
    action = request.form.get("action")
    deleted = False

    try:
        with transaction() as cur:
            cur.execute("""
                SELECT *
                FROM outfits
                WHERE outfit_id = %s AND user_id = %s
                FOR UPDATE
            """, (outfit_id, user_id))

            outfit = cur.fetchone()

            if outfit is None:
                abort(403)

            if outfit["is_archived"]:
                raise ValueError("This outfit is archived.")

            if action == "save":
                cur.execute("""
                    UPDATE outfits
                    SET is_saved = TRUE
                    WHERE outfit_id = %s
                """, (outfit_id,))

                message = "Outfit saved successfully."

            elif action == "unsave":
                cur.execute("""
                    DELETE FROM wardrobe_plans
                    WHERE outfit_id = %s
                      AND planned_date >= user_today(%s)
                """, (outfit_id, user_id))

                cur.execute("""
                    UPDATE outfits
                    SET is_saved = FALSE,
                        is_favorite = FALSE
                    WHERE outfit_id = %s
                """, (outfit_id,))

                message = "Outfit moved to drafts."

            elif action == "favorite":
                if not outfit["is_saved"]:
                    raise ValueError(
                        "Save the outfit before adding it to favourites."
                    )

                cur.execute("""
                    UPDATE outfits
                    SET is_favorite = TRUE
                    WHERE outfit_id = %s
                """, (outfit_id,))

                message = "Outfit added to favourites."

            elif action == "unfavorite":
                cur.execute("""
                    UPDATE outfits
                    SET is_favorite = FALSE
                    WHERE outfit_id = %s
                """, (outfit_id,))

                message = "Outfit removed from favourites."

            elif action == "delete":
                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM wear_logs
                        WHERE outfit_id = %s
                    ) AS has_history,
                    EXISTS (
                        SELECT 1
                        FROM wardrobe_plans
                        WHERE outfit_id = %s
                          AND planned_date < user_today(%s)
                    ) AS has_past_plans
                """, (outfit_id, outfit_id, user_id))

                history = cur.fetchone()

                if history["has_history"] or history["has_past_plans"]:
                    cur.execute("""
                        DELETE FROM wardrobe_plans
                        WHERE outfit_id = %s
                          AND planned_date >= user_today(%s)
                    """, (outfit_id, user_id))

                    cur.execute("""
                        UPDATE outfits
                        SET is_archived = TRUE,
                            is_favorite = FALSE
                        WHERE outfit_id = %s
                    """, (outfit_id,))

                    message = (
                        "Outfit archived because it has wear history or past plans."
                    )

                else:
                    cur.execute("""
                        DELETE FROM outfits
                        WHERE outfit_id = %s
                          AND user_id = %s
                    """, (outfit_id, user_id))

                    deleted = True
                    message = "Outfit deleted successfully."

            else:
                abort(400)

        flash(message, "success")

    except ValueError as exc:
        flash(str(exc), "danger")

    except psycopg2.Error:
        deleted = False
        flash(
            "The operation failed. No changes were saved.",
            "danger"
        )

    if deleted:
        return redirect(url_for("outfits.index"))

    return redirect(url_for(
        "outfits.detail",
        outfit_id=outfit_id
    ))


@bp.route("/report")
@login_required
def report():
    user_id = g.user["user_id"]

    garments = query("""
        SELECT
            ci.item_id,
            ci.name,
            COUNT(DISTINCT o.outfit_id) AS outfit_count,
            COUNT(DISTINCT oc.occasion_id) AS occasion_count,
            DENSE_RANK() OVER (
                ORDER BY COUNT(DISTINCT o.outfit_id) DESC
            ) AS versatility_rank
        FROM outfit_items oi
        JOIN outfits o
            ON o.outfit_id = oi.outfit_id
        JOIN clothing_items ci
            ON ci.item_id = oi.item_id
        LEFT JOIN occasions oc
            ON oc.occasion_id = o.occasion_id
        WHERE o.user_id = %s
          AND ci.user_id = %s
          AND o.is_saved = TRUE
          AND o.is_archived = FALSE
        GROUP BY ci.item_id, ci.name
        HAVING COUNT(DISTINCT o.outfit_id) >= 2
        ORDER BY versatility_rank, ci.name
    """, (user_id, user_id))

    return render_template(
        "outfits/report.html",
        garments=garments
    )


@bp.route("/overview")
@login_required
def overview():
    user_id = g.user["user_id"]

    outfits = query("""
        SELECT
            o.outfit_id,
            o.title,
            COALESCE(oc.name, 'Unclassified') AS occasion,
            COUNT(ci.item_id) AS garment_count,
            COUNT(DISTINCT c.category_id) AS category_count,
            COALESCE(SUM(ci.purchase_price), 0) AS current_value,
            (
                SELECT COUNT(*)
                FROM wear_logs wl
                WHERE wl.outfit_id = o.outfit_id
            ) AS times_worn,
            (
                SELECT MAX(wl.worn_date)
                FROM wear_logs wl
                WHERE wl.outfit_id = o.outfit_id
            ) AS last_worn_date
        FROM outfits o
        LEFT JOIN outfit_items oi ON oi.outfit_id = o.outfit_id
        LEFT JOIN clothing_items ci ON ci.item_id = oi.item_id
        LEFT JOIN categories c ON c.category_id = ci.category_id
        LEFT JOIN occasions oc ON oc.occasion_id = o.occasion_id
        WHERE o.user_id = %s
        GROUP BY o.outfit_id, o.title, oc.name
        ORDER BY times_worn DESC, o.title ASC
    """, (user_id,))

    return render_template("outfits/overview.html", outfits=outfits)
