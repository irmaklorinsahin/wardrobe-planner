"""Admin pages: accounts, roles and the two admin reports (FR-03)   [Irmak Lorin Şahin]

    /admin/users                    every account with its profile + role / delete
    /admin/users/<id>/role          POST: make an account admin or regular user
    /admin/users/<id>/delete        POST: delete an account and everything it owns
    /admin/reports/registrations    CQ-01 registrations and profile completeness
    /admin/reports/inactive         CQ-06 inactive accounts (clean-up list)
    /admin/status                   database status: server version, time, row count per table

Every page here is @admin_required.  Admin pages never show anyone's garments,
outfits or wear history; CQ-06 only checks with NOT EXISTS whether such rows exist.
Trigger T1 keeps at least one admin: demoting or deleting the last one raises
WP409, the change is rolled back and the page answers 409 with a message.
An admin deletes their own account from Account settings (password check), not here.

The report SQL is the same as database/queries/cq01_*.sql and cq06_*.sql; it has
no user input, so it needs no parameters.
"""
import psycopg2
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors, sql

from .auth import admin_required
from .db import query, transaction
from .profile import delete_user

bp = Blueprint("admin", __name__, url_prefix="/admin")

ROLES = ("user", "admin")
LAST_ADMIN = "The system must keep at least one admin. Make another account admin first."

# How many of bio, preferred style, top size and shoe size are filled in (0-4).
# Profile completeness = FILLED * 100 / 4 (0, 25, 50, 75 or 100 %).
FILLED = """
    ( CASE WHEN NULLIF(btrim(p.bio), '') IS NOT NULL THEN 1 ELSE 0 END
    + CASE WHEN p.preferred_style IS NOT NULL         THEN 1 ELSE 0 END
    + CASE WHEN p.top_size        IS NOT NULL         THEN 1 ELSE 0 END
    + CASE WHEN p.shoe_size       IS NOT NULL         THEN 1 ELSE 0 END )"""

USERS_SQL = """
    SELECT u.user_id, u.username, u.email, u.role,
           (u.created_at AT TIME ZONE 'Europe/Istanbul')::date AS registered_on,
           p.preferred_style, p.top_size, p.shoe_size
      FROM users u
      LEFT JOIN user_profiles p ON p.user_id = u.user_id
     ORDER BY u.user_id
"""

# CQ-01 (a): per month and role: new accounts, average completeness, running total
CQ01_MONTHLY_SQL = f"""
    SELECT to_char(s.month, 'YYYY-MM')           AS month,
           s.role,
           COUNT(*)                              AS new_accounts,
           ROUND(AVG(s.completeness_pct), 1)     AS avg_completeness_pct,
           SUM(COUNT(*)) OVER (ORDER BY s.month) AS cumulative_accounts
      FROM (SELECT u.role,
                   date_trunc('month', u.created_at AT TIME ZONE 'Europe/Istanbul') AS month,
                   {FILLED} * 100.0 / 4 AS completeness_pct
              FROM users u
              LEFT JOIN user_profiles p ON p.user_id = u.user_id) s
     GROUP BY s.month, s.role
     ORDER BY s.month, s.role
"""

# CQ-01 (b): regular users whose completeness is below the regular users' average
CQ01_BELOW_AVERAGE_SQL = f"""
    SELECT s.user_id, s.username,
           to_char(s.created_at AT TIME ZONE 'Europe/Istanbul', 'YYYY-MM-DD') AS registered_on,
           s.completeness_pct,
           concat_ws(', ',
               CASE WHEN NULLIF(btrim(s.bio), '') IS NULL THEN 'bio' END,
               CASE WHEN s.preferred_style IS NULL         THEN 'preferred_style' END,
               CASE WHEN s.top_size        IS NULL         THEN 'top_size' END,
               CASE WHEN s.shoe_size       IS NULL         THEN 'shoe_size' END
           ) AS missing_fields
      FROM (SELECT u.user_id, u.username, u.created_at,
                   p.bio, p.preferred_style, p.top_size, p.shoe_size,
                   {FILLED} * 100 / 4 AS completeness_pct
              FROM users u
              LEFT JOIN user_profiles p ON p.user_id = u.user_id
             WHERE u.role = 'user') s
     WHERE s.completeness_pct < (
               SELECT AVG({FILLED} * 100.0 / 4)
                 FROM users u
                 LEFT JOIN user_profiles p ON p.user_id = u.user_id
                WHERE u.role = 'user')
     ORDER BY s.completeness_pct, s.created_at
"""

# CQ-06: regular users older than 30 days who never added a garment or an outfit
CQ06_INACTIVE_SQL = f"""
    SELECT u.user_id, u.username, u.email,
           to_char(u.created_at AT TIME ZONE 'Europe/Istanbul', 'YYYY-MM-DD') AS registered_on,
           app_today() - (u.created_at AT TIME ZONE 'Europe/Istanbul')::date   AS account_age_days,
           {FILLED} * 100 / 4 AS profile_completeness_pct
      FROM users u
      LEFT JOIN user_profiles p ON p.user_id = u.user_id
     WHERE u.role = 'user'
       AND (u.created_at AT TIME ZONE 'Europe/Istanbul')::date < app_today() - 30
       AND NOT EXISTS (SELECT 1 FROM clothing_items ci WHERE ci.user_id = u.user_id)
       AND NOT EXISTS (SELECT 1 FROM outfits o        WHERE o.user_id  = u.user_id)
     ORDER BY u.created_at
"""

# Pages a delete form may send the admin back to
RETURN_PAGES = {"users": "admin.users", "inactive": "admin.inactive"}


def _users_page(error=None, status=200):
    return render_template("admin/users.html", users=query(USERS_SQL), roles=ROLES,
                           error=error), status


def _inactive_page(error=None, status=200):
    return render_template("admin/inactive.html", rows=query(CQ06_INACTIVE_SQL),
                           error=error), status


def _is_last_admin_error(e):
    return isinstance(e, psycopg2.Error) and e.pgcode == "WP409"


@bp.get("/users")
@admin_required
def users():
    return _users_page()


@bp.post("/users/<int:user_id>/role")
@admin_required
def change_role(user_id):
    role = request.form.get("role", "")
    if role not in ROLES:
        return _users_page("Choose a valid role.", 400)
    try:
        with transaction() as cur:
            cur.execute("SELECT username, role FROM users WHERE user_id = %s FOR UPDATE",
                        (user_id,))
            user = cur.fetchone()
            if user is None:
                abort(404)
            if user["role"] != role:
                cur.execute("UPDATE users SET role = %s WHERE user_id = %s", (role, user_id))
    except psycopg2.Error as e:
        if not _is_last_admin_error(e):
            raise
        return _users_page(LAST_ADMIN, 409)

    if user["role"] == role:
        flash(f"{user['username']} is already {role}.", "info")
    else:
        flash(f"{user['username']} is now {role}.", "success")
    if user_id == g.user["user_id"] and role != "admin":
        return redirect(url_for("profile.index"))    # no admin pages any more
    return redirect(url_for("admin.users"))


@bp.post("/users/<int:user_id>/delete")
@admin_required
def delete(user_id):
    back = request.form.get("back", "users")
    if back not in RETURN_PAGES:
        back = "users"
    page = _inactive_page if back == "inactive" else _users_page
    if user_id == g.user["user_id"]:
        return page("Delete your own account from Account settings.", 400)

    username = query("SELECT username FROM users WHERE user_id = %s", (user_id,), one=True)
    if username is None:
        abort(404)
    try:
        with transaction() as cur:
            if delete_user(cur, user_id) == 0:      # deleted in the meantime
                abort(404)
    except errors.ForeignKeyViolation:
        return page(f"{username['username']} is still referenced by other data "
                    "and could not be deleted.", 409)
    except psycopg2.Error as e:
        if not _is_last_admin_error(e):
            raise
        return page(LAST_ADMIN, 409)

    flash(f"Account {username['username']} and all of its data were deleted.", "success")
    return redirect(url_for(RETURN_PAGES[back]))


@bp.get("/reports/registrations")
@admin_required
def registrations():
    return render_template("admin/registrations.html", monthly=query(CQ01_MONTHLY_SQL),
                           below=query(CQ01_BELOW_AVERAGE_SQL))


@bp.get("/reports/inactive")
@admin_required
def inactive():
    return _inactive_page()


@bp.get("/status")
@admin_required
def status():
    """Database status (was the start page until the dashboard): version, time, rows per table."""
    info = query("SELECT version() AS version, current_database() AS db, "
                 "now()::timestamp(0) AS server_time", one=True)
    tables = query("""
        SELECT table_name
          FROM information_schema.tables
         WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
         ORDER BY table_name
    """)
    counts = []
    for t in tables:
        # Table names come from the catalog, quoted safely with sql.Identifier
        row = query(sql.SQL("SELECT COUNT(*) AS n FROM {}").format(
            sql.Identifier(t["table_name"])), one=True)
        counts.append({"name": t["table_name"], "rows": row["n"]})
    return render_template("admin/status.html", status=info, counts=counts)
