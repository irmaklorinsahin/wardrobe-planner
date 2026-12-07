"""Garments and categories (FR-04, FR-05, FR-06)   [Can Pazarbaşı]

Wardrobe listing, adding and editing garments with owner checks and
parameterized raw SQL. Templates live in app/templates/items/.
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors

from .auth import login_required
from .db import execute, query

bp = Blueprint("items", __name__, url_prefix="/items")

COLORS = (
    "Black", "White", "Grey", "Navy", "Blue", "Red", "Green",
    "Yellow", "Beige", "Brown", "Pink", "Purple", "Orange", "Multicolor",
)

SEASONS = ("Spring", "Summer", "Autumn", "Winter", "All Season")


def _load_categories():
    return query("SELECT category_id, name, slot FROM categories ORDER BY name")


def _user_today():
    row = query("SELECT user_today(%s) AS today", (g.user["user_id"],), one=True)
    return row["today"]


def _validate_item_form(raw, categories, today, original_date=None, item_id=None):
    name = raw.get("name", "").strip()
    cat_raw = raw.get("category_id", "").strip()
    color = raw.get("color", "").strip()
    season = raw.get("season", "").strip()
    brand = raw.get("brand", "").strip()
    price_raw = raw.get("purchase_price", "").strip()
    date_raw = raw.get("purchase_date", "").strip()

    form = {
        "name": name,
        "category_id": cat_raw,
        "color": color,
        "season": season,
        "brand": brand,
        "purchase_price": price_raw,
        "purchase_date": date_raw,
    }
    problems = {}

    if not name or len(name) > 100:
        problems["name"] = "Enter a garment name (1-100 characters)."

    valid_cats = {c["category_id"] for c in categories}
    category_id = int(cat_raw) if cat_raw.isdigit() else None
    if category_id not in valid_cats:
        problems["category_id"] = "Select a valid category."

    if color not in COLORS:
        problems["color"] = "Select a valid color."

    if season not in SEASONS:
        problems["season"] = "Select a valid season."

    if len(brand) > 50:
        problems["brand"] = "Brand must be at most 50 characters."

    price = None
    if price_raw:
        try:
            price = Decimal(price_raw)
        except InvalidOperation:
            problems["purchase_price"] = "Enter a valid price."
        else:
            if not price.is_finite() or -price.as_tuple().exponent > 2 or price >= Decimal("100000000"):
                problems["purchase_price"] = "Enter a valid price (up to 2 decimal places)."
            elif price < 0:
                problems["purchase_price"] = "Purchase price cannot be negative."

    bought = None
    if date_raw:
        try:
            bought = date.fromisoformat(date_raw)
        except ValueError:
            problems["purchase_date"] = "Enter a valid date."
        else:
            if original_date is None or bought != original_date:
                if bought > today:
                    problems["purchase_date"] = "Purchase date cannot be in the future."
                elif item_id is not None:
                    first = query(
                        "SELECT MIN(worn_date) AS first_wear FROM item_usage_logs WHERE item_id = %s",
                        (item_id,),
                        one=True,
                    )
                    if first and first["first_wear"] and bought > first["first_wear"]:
                        problems["purchase_date"] = (
                            f"Purchase date cannot be after first wear ({first['first_wear']})."
                        )

    values = {
        "category_id": category_id,
        "name": name,
        "color": color,
        "brand": brand or None,
        "season": season,
        "purchase_price": price,
        "purchase_date": bought,
    }
    return form, values, problems


@bp.route("/")
@login_required
def index():
    rows = query(
        """SELECT ci.item_id, ci.name, c.name AS category, c.slot,
                  ci.color, ci.brand, ci.season, ci.purchase_price, ci.purchase_date
             FROM clothing_items ci
             JOIN categories c ON c.category_id = ci.category_id
            WHERE ci.user_id = %s AND ci.is_active = TRUE
            ORDER BY c.name, ci.name""",
        (g.user["user_id"],),
    )
    return render_template("items/index.html", items=rows)


@bp.route("/new", methods=["GET", "POST"])
@login_required
def add():
    categories = _load_categories()
    today = _user_today()
    form = {
        "name": "",
        "category_id": "",
        "color": COLORS[0],
        "season": "All Season",
        "brand": "",
        "purchase_price": "",
        "purchase_date": "",
    }
    problems = {}

    if request.method == "POST":
        form, values, problems = _validate_item_form(request.form, categories, today)
        if not problems:
            try:
                execute(
                    """INSERT INTO clothing_items
                           (user_id, category_id, name, color, brand, season,
                            purchase_price, purchase_date)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                    (
                        g.user["user_id"],
                        values["category_id"],
                        values["name"],
                        values["color"],
                        values["brand"],
                        values["season"],
                        values["purchase_price"],
                        values["purchase_date"],
                    ),
                )
            except errors.CheckViolation:
                problems["name"] = "Check the entered values and try again."
            except errors.ForeignKeyViolation:
                problems["category_id"] = "Select a valid category."
            else:
                flash("Garment added to your wardrobe.", "success")
                return redirect(url_for("items.index"))

    status = 400 if problems else 200
    return (
        render_template(
            "items/form.html",
            mode="add",
            form=form,
            problems=problems,
            categories=categories,
            colors=COLORS,
            seasons=SEASONS,
            today=today.isoformat(),
        ),
        status,
    )


@bp.route("/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def edit(item_id):
    item = query("SELECT * FROM clothing_items WHERE item_id = %s", (item_id,), one=True)
    if item is None:
        abort(404)
    if item["user_id"] != g.user["user_id"]:
        abort(403)

    categories = _load_categories()
    today = _user_today()
    form = {
        "name": item["name"],
        "category_id": str(item["category_id"]),
        "color": item["color"],
        "season": item["season"],
        "brand": item["brand"] or "",
        "purchase_price": f"{item['purchase_price']:.2f}" if item["purchase_price"] is not None else "",
        "purchase_date": item["purchase_date"].isoformat() if item["purchase_date"] else "",
    }
    problems = {}

    if request.method == "POST":
        form, values, problems = _validate_item_form(
            request.form,
            categories,
            today,
            original_date=item["purchase_date"],
            item_id=item_id,
        )
        if not problems:
            try:
                execute(
                    """UPDATE clothing_items
                          SET category_id = %s,
                              name = %s,
                              color = %s,
                              brand = %s,
                              season = %s,
                              purchase_price = %s,
                              purchase_date = %s
                        WHERE item_id = %s AND user_id = %s""",
                    (
                        values["category_id"],
                        values["name"],
                        values["color"],
                        values["brand"],
                        values["season"],
                        values["purchase_price"],
                        values["purchase_date"],
                        item_id,
                        g.user["user_id"],
                    ),
                )
            except errors.CheckViolation:
                problems["name"] = "Check the entered values and try again."
            except errors.ForeignKeyViolation:
                problems["category_id"] = "Select a valid category."
            else:
                flash("Garment updated.", "success")
                return redirect(url_for("items.index"))

    status = 400 if problems else 200
    return (
        render_template(
            "items/form.html",
            mode="edit",
            item=item,
            form=form,
            problems=problems,
            categories=categories,
            colors=COLORS,
            seasons=SEASONS,
            today=today.isoformat(),
        ),
        status,
    )
