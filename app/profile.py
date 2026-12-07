"""Own account and profile page (FR-02)                           [Irmak Lorin Şahin]

    /profile/        account details + profile   (users JOIN user_profiles)
    /profile/edit    change bio, preferred style, top size and shoe size

The allowed styles, sizes and the shoe-size range are enforced by the CHECK
constraints in database/schema/02_user_profiles.sql. The dropdown values are
also checked here; for the shoe size this page only checks that it is a number,
so a value the database rejects (e.g. 60) comes back as a CheckViolation and is
shown under the field.
"""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors

from .auth import login_required
from .db import execute, query

bp = Blueprint("profile", __name__, url_prefix="/profile")

# Same lists as the CHECK constraints, used for the dropdowns
STYLES = ("Casual", "Classic", "Sporty", "Minimal", "Streetwear", "Bohemian", "Formal")
TOP_SIZES = ("XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL")

# CHECK constraint name -> (form field, message)
CHECK_MESSAGES = {
    "chk_profiles_style": ("preferred_style", "Choose one of the listed styles."),
    "chk_profiles_top_size": ("top_size", "Choose one of the listed sizes."),
    "chk_profiles_shoe_size": ("shoe_size", "Shoe size must be between 30 and 50."),
}


def load_profile(user_id):
    return query("""
        SELECT u.username, u.email, u.role, u.timezone,
               (u.created_at AT TIME ZONE u.timezone)::date AS registered_on,
               p.bio, p.preferred_style, p.top_size, p.shoe_size,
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
            "shoe_size": "" if p["shoe_size"] is None else f"{p['shoe_size']:g}"}
    problems = {}

    if request.method == "POST":
        form = {name: request.form.get(name, "").strip() for name in form}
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
                    INSERT INTO user_profiles (user_id, bio, preferred_style, top_size, shoe_size)
                    VALUES (%(user_id)s, %(bio)s, %(style)s, %(top)s, %(shoe)s)
                    ON CONFLICT (user_id) DO UPDATE
                       SET bio = EXCLUDED.bio,
                           preferred_style = EXCLUDED.preferred_style,
                           top_size = EXCLUDED.top_size,
                           shoe_size = EXCLUDED.shoe_size,
                           updated_at = now()""",
                        {"user_id": g.user["user_id"], "bio": form["bio"] or None,
                         "style": form["preferred_style"] or None,
                         "top": form["top_size"] or None, "shoe": shoe_size})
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
                           styles=STYLES, top_sizes=TOP_SIZES), 400 if problems else 200
