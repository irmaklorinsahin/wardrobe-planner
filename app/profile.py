"""Own account and profile page (FR-02)                           [Irmak Lorin Şahin]

    /profile/        account details + profile   (users JOIN user_profiles)
    /profile/edit    change bio, preferred style, top size, shoe size and theme
    /profile/theme   POST: quick theme switch (the three dots in the navbar)
    /profile/account change e-mail or password, delete the account (FR-01)

The allowed styles, sizes and the shoe-size range are enforced by the CHECK
constraints in database/schema/02_user_profiles.sql. The dropdown values are
also checked here; for the shoe size this page only checks that it is a number,
so a value the database rejects (e.g. 60) comes back as a CheckViolation and is
shown under the field.

Every account change asks for the current password first.  Deleting an account
runs in ONE transaction: the user's wear logs go first (their FKs are NO ACTION,
and item_usage_logs follow them by CASCADE), then the users row, which cascades
to the profile, garments, occasions, outfits and plans.  If the user is the
last admin, trigger T1 raises WP409 and everything is rolled back.
"""
from decimal import Decimal, InvalidOperation

import psycopg2

from flask import (Blueprint, flash, g, redirect, render_template, request, session,
                   url_for)
from psycopg2 import errors
from werkzeug.security import check_password_hash, generate_password_hash

from .auth import email_problem, login_required
from .db import execute, query, transaction

bp = Blueprint("profile", __name__, url_prefix="/profile")

# Same lists as the CHECK constraints, used for the dropdowns
STYLES = ("Casual", "Classic", "Sporty", "Minimal", "Streetwear", "Bohemian", "Formal")
TOP_SIZES = ("XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL")
THEMES = {"green": "Green (default)", "pink": "Pink", "dark": "Dark"}    # chk_profiles_theme

# CHECK constraint name -> (form field, message)
CHECK_MESSAGES = {
    "chk_profiles_style": ("preferred_style", "Choose one of the listed styles."),
    "chk_profiles_top_size": ("top_size", "Choose one of the listed sizes."),
    "chk_profiles_shoe_size": ("shoe_size", "Shoe size must be between 30 and 50."),
    "chk_profiles_theme": ("theme", "Choose one of the listed themes."),
}


def load_profile(user_id):
    return query("""
        SELECT u.username, u.email, u.role, u.timezone,
               (u.created_at AT TIME ZONE u.timezone)::date AS registered_on,
               p.bio, p.preferred_style, p.top_size, p.shoe_size,
               COALESCE(p.theme, 'green') AS theme,
               (p.updated_at AT TIME ZONE u.timezone)::timestamp(0) AS updated_at
          FROM users u
          LEFT JOIN user_profiles p ON p.user_id = u.user_id
         WHERE u.user_id = %s""", (user_id,), one=True)


@bp.route("/")
@login_required
def index():
    return render_template("profile/index.html", p=load_profile(g.user["user_id"]))


@bp.route("/edit", methods=["GET", "POST"])
@login_required
def edit():
    p = load_profile(g.user["user_id"])
    form = {"bio": p["bio"] or "", "preferred_style": p["preferred_style"] or "",
            "top_size": p["top_size"] or "",
            "shoe_size": "" if p["shoe_size"] is None else f"{p['shoe_size']:g}",
            "theme": p["theme"]}
    problems = {}

    if request.method == "POST":
        form = {name: request.form.get(name, "").strip() for name in form}
        if form["theme"] not in THEMES:
            problems["theme"] = CHECK_MESSAGES["chk_profiles_theme"][1]
        if len(form["bio"]) > 500:
            problems["bio"] = "Bio can be at most 500 characters."
        if form["preferred_style"] and form["preferred_style"] not in STYLES:
            problems["preferred_style"] = CHECK_MESSAGES["chk_profiles_style"][1]
        if form["top_size"] and form["top_size"] not in TOP_SIZES:
            problems["top_size"] = CHECK_MESSAGES["chk_profiles_top_size"][1]
        shoe_size = None
        if form["shoe_size"]:
            try:
                shoe_size = Decimal(form["shoe_size"].replace(",", "."))
                if not shoe_size.is_finite():
                    raise InvalidOperation
            except InvalidOperation:
                problems["shoe_size"] = "Shoe size must be a number, e.g. 38 or 38.5."

        if not problems:
            try:
                # Upsert: also works for an old account that has no profile row yet
                execute("""
                    INSERT INTO user_profiles (user_id, bio, preferred_style, top_size, shoe_size, theme)
                    VALUES (%(user_id)s, %(bio)s, %(style)s, %(top)s, %(shoe)s, %(theme)s)
                    ON CONFLICT (user_id) DO UPDATE
                       SET bio = EXCLUDED.bio,
                           preferred_style = EXCLUDED.preferred_style,
                           top_size = EXCLUDED.top_size,
                           shoe_size = EXCLUDED.shoe_size,
                           theme = EXCLUDED.theme,
                           updated_at = now()""",
                        {"user_id": g.user["user_id"], "bio": form["bio"] or None,
                         "style": form["preferred_style"] or None,
                         "top": form["top_size"] or None, "shoe": shoe_size,
                         "theme": form["theme"]})
            except errors.CheckViolation as e:
                field, message = CHECK_MESSAGES.get(
                    e.diag.constraint_name, ("bio", "Please check the values and try again."))
                problems[field] = message
            except errors.NumericValueOutOfRange:     # e.g. 100 does not fit DECIMAL(3,1)
                problems["shoe_size"] = CHECK_MESSAGES["chk_profiles_shoe_size"][1]
            else:
                flash("Profile updated.", "success")
                return redirect(url_for("profile.index"))

    return render_template("profile/edit.html", form=form, problems=problems,
                           styles=STYLES, top_sizes=TOP_SIZES, themes=THEMES), 400 if problems else 200


@bp.post("/theme")
@login_required
def set_theme():
    """Quick theme switch from the navbar: changes only user_profiles.theme."""
    theme = request.form.get("theme", "")
    if theme not in THEMES:
        flash(CHECK_MESSAGES["chk_profiles_theme"][1], "danger")
    else:
        # Upsert, like the edit page: an old account may have no profile row yet
        execute("""INSERT INTO user_profiles (user_id, theme) VALUES (%s, %s)
                   ON CONFLICT (user_id) DO UPDATE
                      SET theme = EXCLUDED.theme, updated_at = now()""",
                (g.user["user_id"], theme))
    # back to the page the user was on (only a path on this site, never another host)
    target = request.referrer or ""
    if not target.startswith(request.host_url):
        target = url_for("main.index")
    return redirect(target)


# --- Account settings: e-mail, password, delete ------------------------------

def _password_ok(password):
    row = query("SELECT password_hash FROM users WHERE user_id = %s",
                (g.user["user_id"],), one=True)
    return row is not None and check_password_hash(row["password_hash"], password)


def _account_page(problems=None, form=None, status=200):
    return render_template("profile/account.html", problems=problems or {},
                           form=form or {"email": g.user["email"]}), status


@bp.route("/account")
@login_required
def account():
    return _account_page()


@bp.route("/account/email", methods=["POST"])
@login_required
def change_email():
    email = request.form.get("email", "").strip()
    form = {"email": email}
    problem = email_problem(email)
    if problem:
        return _account_page({"email": problem}, form, 400)
    if not _password_ok(request.form.get("password", "")):
        return _account_page({"email_password": "Current password is wrong."}, form, 400)
    if email == g.user["email"]:
        return _account_page({"email": "This is already your e-mail."}, form, 400)
    try:
        execute("UPDATE users SET email = %s WHERE user_id = %s", (email, g.user["user_id"]))
    except errors.UniqueViolation:
        return _account_page({"email": "This e-mail is already registered."}, form, 409)
    except errors.CheckViolation:
        return _account_page({"email": "Enter a valid e-mail address."}, form, 400)
    flash("E-mail updated.", "success")
    return redirect(url_for("profile.account"))


@bp.route("/account/password", methods=["POST"])
@login_required
def change_password():
    new = request.form.get("new_password", "")
    problems = {}
    if not _password_ok(request.form.get("password", "")):
        problems["password"] = "Current password is wrong."
    elif len(new) < 8:
        problems["new_password"] = "New password must be at least 8 characters."
    elif new != request.form.get("confirm", ""):
        problems["confirm"] = "Passwords do not match."
    if problems:
        return _account_page(problems, status=400)
    execute("UPDATE users SET password_hash = %s WHERE user_id = %s",
            (generate_password_hash(new), g.user["user_id"]))
    flash("Password changed.", "success")
    return redirect(url_for("profile.account"))


def delete_user(cur, user_id):
    """Delete one account and everything it owns (also used by the admin page).

    Call it inside transaction().  wear_logs -> outfits is NO ACTION, so the wear
    history goes first (item_usage_logs rows go with their wear by CASCADE); the
    users row then cascades to everything else.  Returns the number of users
    deleted (0 = no such user).  T1 raises WP409 for the last admin.
    """
    cur.execute("""DELETE FROM wear_logs w USING outfits o
                    WHERE w.outfit_id = o.outfit_id AND o.user_id = %s""", (user_id,))
    cur.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
    return cur.rowcount


@bp.route("/account/delete", methods=["POST"])
@login_required
def delete_account():
    if not _password_ok(request.form.get("password", "")):
        return _account_page({"delete_password": "Current password is wrong."}, status=400)
    try:
        with transaction() as cur:
            delete_user(cur, g.user["user_id"])
    except errors.ForeignKeyViolation:
        return _account_page({"delete": "Your account is still referenced by other data "
                                        "and could not be deleted."}, status=409)
    except psycopg2.Error as e:
        if e.pgcode != "WP409":         # T1: the system must keep one admin
            raise
        return _account_page({"delete": "You are the last admin. Make another account "
                                        "admin before deleting yours."}, status=409)
    session.clear()
    flash("Your account has been deleted.", "info")
    return redirect(url_for("auth.login"))
