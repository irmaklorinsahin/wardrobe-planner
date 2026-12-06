"""Outfits and their garments (FR-07, FR-08, FR-09)   [Hiranur Karasungur]

Pages for outfits and outfit_items. An outfit needs at least two of the owner's own
garments: check it inside the same transaction() before it commits.
Every query on private data filters by g.user["user_id"] (or joins to a table
that does) so a user can never see another user's rows; use abort(403) when an
id in the URL belongs to someone else. Templates go in app/templates/outfits/.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for  # noqa: F401

from .auth import admin_required, login_required  # noqa: F401
from .db import execute, query, transaction  # noqa: F401

bp = Blueprint("outfits", __name__, url_prefix="/outfits")


@bp.route("/")
@login_required
def index():
    # TODO (Hiranur): replace this placeholder with your first page.
    # Keep the function name index(): the menu in base.html links to outfits.index.
    return render_template("todo.html", title="Outfits", owner="Hiranur Karasungur", frs="FR-07, FR-08, FR-09")
