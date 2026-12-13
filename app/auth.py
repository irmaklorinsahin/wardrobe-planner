"""Accounts and access control: register, login, logout (FR-01, NFR-01)   [Irmak Lorin Şahin]

Every other blueprint imports the two checks from here:

    @login_required    not logged in            -> 401
    @admin_required    logged in, not an admin  -> 403 (not logged in -> 401)

g.user is the logged-in account (user_id, username, email, role, timezone, theme) or None.
"Today" for that user is user_today(user_id) in SQL: the login and register forms
send the browser's time zone, and it is saved in users.timezone when it changed.
Every POST form must contain {{ csrf_field() }}: a POST without the right token
is rejected with 400, and GET requests never change data (Milestone 2, section 8).
"""
import hmac
import secrets
from functools import wraps

from flask import (Blueprint, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from markupsafe import Markup
from psycopg2 import errors
from werkzeug.security import check_password_hash, generate_password_hash

from .db import execute, query, transaction

bp = Blueprint("auth", __name__)


# --- Who is logged in ---------------------------------------------------------

@bp.before_app_request
def load_logged_in_user():
    g.user = None
    user_id = session.get("user_id")
    if user_id is not None:
        # theme: the user's colour scheme from user_profiles; 'green' when there is no profile row
        g.user = query("""SELECT u.user_id, u.username, u.email, u.role, u.timezone,
                                 COALESCE(p.theme, 'green') AS theme
                            FROM users u
                            LEFT JOIN user_profiles p ON p.user_id = u.user_id
                           WHERE u.user_id = %s""", (user_id,), one=True)
        if g.user is None:              # the account was deleted in the meantime
            session.clear()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            abort(401)
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            abort(401)
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


# --- CSRF protection for every POST form ----------------------------------------

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@bp.app_context_processor
def inject_csrf_field():
    return {"csrf_field": lambda: Markup(
        f'<input type="hidden" name="csrf" value="{csrf_token()}">')}


@bp.before_app_request
def check_csrf():
    if request.method == "POST":
        expected = session.get("csrf")
        sent = request.form.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, "The form expired or is invalid. Please try again.")


# --- Error pages -------------------------------------------------------------

@bp.app_errorhandler(400)
@bp.app_errorhandler(401)
@bp.app_errorhandler(403)
@bp.app_errorhandler(404)
@bp.app_errorhandler(409)
def error_page(error):
    return render_template("error.html", error=error), error.code


# --- Time zone sent by the browser ------------------------------------------

# Saves the browser's time zone (e.g. 'Asia/Tokyo') only if PostgreSQL knows the
# name and it differs from the stored one; anything else leaves the row unchanged.
SAVE_TIMEZONE = """
    UPDATE users SET timezone = %(tz)s
     WHERE user_id = %(user_id)s
       AND timezone <> %(tz)s
       AND EXISTS (SELECT 1 FROM pg_timezone_names WHERE name = %(tz)s)"""


def browser_timezone():
    return request.form.get("timezone", "").strip()[:64]


# --- Register, login, logout -------------------------------------------------

def email_problem(email):
    """Message for an invalid e-mail address, or None. Also used by the account page."""
    if "@" not in email or "." not in email.rsplit("@", 1)[-1] or len(email) > 254:
        return "Enter a valid e-mail address."
    return None


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("main.index"))
    form, problems = {"username": "", "email": ""}, {}
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        form = {"username": username, "email": email}

        if not 3 <= len(username) <= 30:
            problems["username"] = "Username must be 3-30 characters."
        if email_problem(email):
            problems["email"] = email_problem(email)
        if len(password) < 8:
            problems["password"] = "Password must be at least 8 characters."
        elif password != request.form.get("confirm", ""):
            problems["confirm"] = "Passwords do not match."

        if not problems:
            try:
                with transaction() as cur:      # account + empty profile: both or neither
                    cur.execute("""INSERT INTO users (username, email, password_hash)
                                   VALUES (%s, %s, %s) RETURNING user_id""",
                                (username, email, generate_password_hash(password)))
                    user_id = cur.fetchone()["user_id"]
                    cur.execute("INSERT INTO user_profiles (user_id) VALUES (%s)", (user_id,))
                    cur.execute(SAVE_TIMEZONE, {"tz": browser_timezone(), "user_id": user_id})
            except errors.UniqueViolation as e:
                if e.diag.constraint_name == "uq_users_username_lower":
                    problems["username"] = "This username is already taken."
                else:
                    problems["email"] = "This e-mail is already registered."
            except errors.CheckViolation:
                problems["email"] = "Enter a valid e-mail address."
            else:
                session.clear()
                session["user_id"] = user_id
                flash(f"Welcome to FiveFits, {username}!", "success")
                return redirect(url_for("main.index"))
    return render_template("auth/register.html", form=form, problems=problems)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("main.index"))
    identifier = ""
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        user = query("""SELECT user_id, username, password_hash FROM users
                         WHERE LOWER(username) = LOWER(%(id)s) OR LOWER(email) = LOWER(%(id)s)""",
                     {"id": identifier}, one=True)
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            execute(SAVE_TIMEZONE, {"tz": browser_timezone(), "user_id": user["user_id"]})
            session.clear()                     # new session after login
            session["user_id"] = user["user_id"]
            flash(f"Logged in as {user['username']}.", "success")
            return redirect(url_for("main.index"))
        return render_template("auth/login.html", identifier=identifier,
                               error="Wrong username / e-mail or password."), 401
    return render_template("auth/login.html", identifier=identifier, error=None)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
