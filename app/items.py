"""Garments and categories (FR-04, FR-05, FR-06)   [Can Pazarbaşı]

Pages for clothing_items and categories. Category management (FR-04) is Admin-only.
Every query on private data filters by g.user["user_id"] (or joins to a table
that does) so a user can never see another user's rows; use abort(403) when an
id in the URL belongs to someone else. Templates go in app/templates/items/.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for  # noqa: F401

from .auth import admin_required, login_required  # noqa: F401
from .db import execute, query, transaction  # noqa: F401

bp = Blueprint("items", __name__, url_prefix="/items")


@bp.route("/")
@login_required
def index():
    # TODO (Can): replace this placeholder with your first page.
    # Keep the function name index(): the menu in base.html links to items.index.
    return render_template("todo.html", title="Wardrobe", owner="Can Pazarbaşı", frs="FR-04, FR-05, FR-06")
