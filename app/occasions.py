"""Occasions and outfit wears (FR-13, FR-14, FR-15)   [Dilem Başhan]

Pages for occasions (global ones Admin-only) and wear_logs. Recording a wear writes
one wear_logs row and one item_usage_logs row per garment in one transaction().
Every query on private data filters by g.user["user_id"] (or joins to a table
that does) so a user can never see another user's rows; use abort(403) when an
id in the URL belongs to someone else. Templates go in app/templates/occasions/.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for  # noqa: F401

from .auth import admin_required, login_required  # noqa: F401
from .db import execute, query, transaction  # noqa: F401

bp = Blueprint("occasions", __name__, url_prefix="/occasions")


@bp.route("/")
@login_required
def index():
    # TODO (Dilem): replace this placeholder with your first page.
    # Keep the function name index(): the menu in base.html links to occasions.index.
    return render_template("todo.html", title="Occasions", owner="Dilem Başhan", frs="FR-13, FR-14, FR-15")
