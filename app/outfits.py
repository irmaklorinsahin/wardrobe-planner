
"""Outfits and their garments (FR-07, FR-08, FR-09) [Hiranur Karasungur]"""

from flask import Blueprint, abort, g, render_template, request

from .auth import login_required
from .db import query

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

    return render_template(
        "outfits/index.html",
        outfits=outfits,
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
        SELECT ci.item_id, ci.name, ci.color,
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
