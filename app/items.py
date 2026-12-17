"""Garments and categories (FR-04, FR-05, FR-06, NFR-02)   [Can Pazarbaşı]

Wardrobe listing with parameterized filters, garment CRUD + archive/restore,
CQ-02 brand analysis, CQ-07 category/season breakdown, and Admin category
management. All database queries use parameterized raw SQL.
"""
from datetime import date
from decimal import Decimal, InvalidOperation
import io
import uuid

from flask import Blueprint, abort, flash, g, redirect, render_template, request, send_file, url_for
from PIL import Image, ImageOps, UnidentifiedImageError
from psycopg2 import errors

from .auth import admin_required, login_required
from .config import BASE_DIR
from .db import execute, query, transaction

bp = Blueprint("items", __name__, url_prefix="/items")
UPLOADS_DIR = (BASE_DIR / "uploads").resolve()
PHOTO_MIMETYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
ALLOWED_PHOTO_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
}
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTO_DIM = 800

SLOTS = ("Top", "Bottom", "Full body", "Outerwear", "Footwear", "Accessory")

COLORS = (
    "Black", "White", "Grey", "Navy", "Blue", "Red", "Green",
    "Yellow", "Beige", "Brown", "Pink", "Purple", "Orange", "Multicolor",
)

SEASONS = ("Spring", "Summer", "Autumn", "Winter", "All Season")

WARDROBE_FILTER_SQL = """
    SELECT ci.item_id, ci.name, c.name AS category, c.slot,
           ci.color, ci.brand, ci.season, ci.purchase_price,
           ci.purchase_date, ci.image_path, ci.is_active
      FROM clothing_items ci
      JOIN categories c ON c.category_id = ci.category_id
     WHERE ci.user_id = %(user_id)s
       AND (%(status)s = 'all'
            OR (%(status)s = 'active' AND ci.is_active = TRUE)
            OR (%(status)s = 'archived' AND ci.is_active = FALSE))
       AND (%(category_id)s::int IS NULL OR ci.category_id = %(category_id)s::int)
       AND (%(season)s = '' OR ci.season = %(season)s)
       AND (%(color)s = '' OR ci.color = %(color)s)
       AND (%(brand)s = ''
            OR COALESCE(ci.brand, 'Unbranded') ILIKE %(brand_pattern)s ESCAPE '\\')
     ORDER BY ci.is_active DESC, c.name, ci.name, ci.item_id
"""

CQ02_BRAND_ANALYSIS_SQL = """
    SELECT COALESCE(MIN(ci.brand), 'Unbranded') AS brand,
           COUNT(ci.item_id) AS item_count,
           COALESCE(SUM(ci.purchase_price), 0) AS total_spent,
           COALESCE(SUM(u.wear_count), 0) AS total_wears,
           ROUND(
               AVG(ci.purchase_price / u.wear_count)
                   FILTER (WHERE u.wear_count > 0 AND ci.purchase_price IS NOT NULL),
               2
           ) AS avg_cost_per_wear
      FROM clothing_items ci
      JOIN categories c ON c.category_id = ci.category_id
      LEFT JOIN (
          SELECT item_id, COUNT(*) AS wear_count
            FROM item_usage_logs
           GROUP BY item_id
      ) u ON u.item_id = ci.item_id
     WHERE ci.user_id = %(user_id)s
       AND (%(category_id)s::int IS NULL OR ci.category_id = %(category_id)s::int)
     GROUP BY COALESCE(LOWER(ci.brand), 'unbranded')
     ORDER BY total_spent DESC, brand ASC
"""

CQ07_BREAKDOWN_SQL = """
    WITH filtered_items AS (
        SELECT ci.item_id,
               ci.category_id,
               ci.season,
               ci.purchase_price,
               COALESCE(u.wear_count, 0) AS wear_count
          FROM clothing_items ci
          LEFT JOIN (
              SELECT item_id, COUNT(*) AS wear_count
                FROM item_usage_logs
               GROUP BY item_id
          ) u ON u.item_id = ci.item_id
         WHERE ci.user_id = %(user_id)s
           AND (%(status)s = 'all'
                OR (%(status)s = 'active' AND ci.is_active = TRUE)
                OR (%(status)s = 'archived' AND ci.is_active = FALSE))
    ),
    wardrobe_total AS (
        SELECT SUM(purchase_price) AS total_value
          FROM filtered_items
    )
    SELECT CASE WHEN GROUPING(c.name) = 1 THEN 'ALL CATEGORIES' ELSE c.name END AS category,
           CASE
               WHEN GROUPING(c.name) = 1 THEN 'ALL SEASONS'
               WHEN GROUPING(fi.season) = 1 THEN 'Subtotal'
               ELSE fi.season
           END AS season,
           GROUPING(c.name) AS is_grand_total,
           GROUPING(fi.season) AS is_subtotal,
           COUNT(fi.item_id) AS item_count,
           COALESCE(SUM(fi.purchase_price), 0) AS total_value,
           SUM(fi.wear_count) AS total_wears,
           ROUND(
               COALESCE(SUM(fi.purchase_price), 0) * 100.0
               / NULLIF(MAX(wt.total_value), 0),
               2
           ) AS pct_of_wardrobe_value
      FROM filtered_items fi
      JOIN categories c ON c.category_id = fi.category_id
     CROSS JOIN wardrobe_total wt
     GROUP BY ROLLUP (c.name, fi.season)
     ORDER BY GROUPING(c.name), c.name, GROUPING(fi.season), fi.season
"""


def _load_categories():
    return query("SELECT category_id, name, slot, description FROM categories ORDER BY LOWER(name)")


def _load_categories_with_counts():
    return query(
        """SELECT c.category_id, c.name, c.slot, c.description,
                  COUNT(ci.item_id) AS item_count
             FROM categories c
             LEFT JOIN clothing_items ci ON ci.category_id = c.category_id
            GROUP BY c.category_id
            ORDER BY LOWER(c.name)"""
    )


def _user_today():
    row = query("SELECT user_today(%s) AS today", (g.user["user_id"],), one=True)
    return row["today"]


def _escape_like(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _safe_upload_path(rel_path):
    if not rel_path:
        return None
    try:
        target = (BASE_DIR / rel_path).resolve()
    except (OSError, ValueError):
        return None
    if not target.is_relative_to(UPLOADS_DIR):
        return None
    return target


def _delete_photo_file(rel_path):
    target = _safe_upload_path(rel_path)
    if target is None:
        return
    try:
        target.unlink(missing_ok=True)
    except OSError:
        pass


def _process_uploaded_photo(file_storage):
    if not file_storage or not file_storage.filename:
        return None, None

    raw = file_storage.stream.read(MAX_PHOTO_BYTES + 1)
    if not raw:
        return None, "Uploaded photo file is empty."
    if len(raw) > MAX_PHOTO_BYTES:
        return None, "Photo must be 5 MB or smaller."

    try:
        with Image.open(io.BytesIO(raw)) as img:
            fmt = img.format
            if fmt not in ALLOWED_PHOTO_FORMATS:
                return None, "Upload a JPEG, PNG, or WEBP image."
            img.load()
            img = ImageOps.exif_transpose(img)
            img.thumbnail((MAX_PHOTO_DIM, MAX_PHOTO_DIM), Image.Resampling.LANCZOS)

            buf = io.BytesIO()
            if fmt == "JPEG":
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img.save(buf, format="JPEG", quality=85, optimize=True)
            elif fmt == "PNG":
                if img.mode not in ("RGB", "RGBA", "L", "LA"):
                    img = img.convert("RGBA" if "transparency" in img.info else "RGB")
                img.save(buf, format="PNG", optimize=True)
            else:
                if img.mode not in ("RGB", "RGBA"):
                    has_alpha = "transparency" in img.info or img.mode in ("LA", "PA")
                    img = img.convert("RGBA" if has_alpha else "RGB")
                img.save(buf, format="WEBP", quality=85)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        return None, "Upload a valid JPEG, PNG, or WEBP image."

    return (ALLOWED_PHOTO_FORMATS[fmt], buf.getvalue()), None


def _save_photo_bytes(user_id, ext, data):
    filename = f"{uuid.uuid4()}{ext}"
    user_dir = UPLOADS_DIR / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    (user_dir / filename).write_bytes(data)
    return f"uploads/{user_id}/{filename}"


def _parse_view(raw):
    return "table" if (raw or "").strip() == "table" else "cards"


def _wardrobe_url(view="cards", **params):
    if view == "table":
        params["view"] = "table"
    return url_for("items.index", **params)


def _parse_wardrobe_filters(args, categories):
    valid_cats = {c["category_id"] for c in categories}
    cat_raw = args.get("category_id", "").strip()
    category_id = int(cat_raw) if cat_raw.isdigit() and int(cat_raw) in valid_cats else None

    season = args.get("season", "").strip()
    if season not in SEASONS:
        season = ""

    color = args.get("color", "").strip()
    if color not in COLORS:
        color = ""

    brand = args.get("brand", "").strip()[:50]

    status = args.get("status", "active").strip()
    if status not in ("active", "archived", "all"):
        status = "active"

    return {
        "category_id": category_id,
        "category_raw": str(category_id) if category_id is not None else "",
        "season": season,
        "color": color,
        "brand": brand,
        "status": status,
    }


def _render_wardrobe(conflict_error=None, status_code=200, view=None):
    categories = _load_categories()
    filters = _parse_wardrobe_filters(request.args, categories)
    active_view = _parse_view(view if view is not None else request.args.get("view"))
    rows = query(
        WARDROBE_FILTER_SQL,
        {
            "user_id": g.user["user_id"],
            "status": filters["status"],
            "category_id": filters["category_id"],
            "season": filters["season"],
            "color": filters["color"],
            "brand": filters["brand"],
            "brand_pattern": _escape_like(filters["brand"]),
        },
    )
    return (
        render_template(
            "items/index.html",
            items=rows,
            categories=categories,
            colors=COLORS,
            seasons=SEASONS,
            filters=filters,
            view=active_view,
            conflict_error=conflict_error,
        ),
        status_code,
    )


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


def _validate_category_form(raw):
    name = raw.get("name", "").strip()
    slot = raw.get("slot", "").strip()
    description = raw.get("description", "").strip()
    form = {"name": name, "slot": slot, "description": description}
    problems = {}

    if not name or len(name) > 50:
        problems["name"] = "Enter a category name (1-50 characters)."
    if slot not in SLOTS:
        problems["slot"] = "Select a valid outfit builder slot."
    if len(description) > 255:
        problems["description"] = "Description must be at most 255 characters."

    return form, problems


@bp.route("/")
@login_required
def index():
    return _render_wardrobe()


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
        photo_payload, photo_error = _process_uploaded_photo(request.files.get("photo"))
        if photo_error:
            problems["photo"] = photo_error

        if not problems:
            new_image_path = None
            try:
                if photo_payload:
                    new_image_path = _save_photo_bytes(g.user["user_id"], *photo_payload)
                execute(
                    """INSERT INTO clothing_items
                           (user_id, category_id, name, color, brand, season,
                            purchase_price, purchase_date, image_path)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (
                        g.user["user_id"],
                        values["category_id"],
                        values["name"],
                        values["color"],
                        values["brand"],
                        values["season"],
                        values["purchase_price"],
                        values["purchase_date"],
                        new_image_path,
                    ),
                )
            except errors.CheckViolation:
                _delete_photo_file(new_image_path)
                problems["name"] = "Check the entered values and try again."
            except errors.ForeignKeyViolation:
                _delete_photo_file(new_image_path)
                problems["category_id"] = "Select a valid category."
            except Exception:
                _delete_photo_file(new_image_path)
                raise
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
            remove_photo=False,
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
    if not item["is_active"]:
        abort(404)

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
    remove_photo = False

    if request.method == "POST":
        form, values, problems = _validate_item_form(
            request.form,
            categories,
            today,
            original_date=item["purchase_date"],
            item_id=item_id,
        )
        remove_photo = request.form.get("remove_photo") == "1"
        photo_payload, photo_error = _process_uploaded_photo(request.files.get("photo"))
        if photo_error:
            problems["photo"] = photo_error

        if not problems:
            old_image_path = item["image_path"]
            saved_new_path = None
            try:
                if photo_payload:
                    saved_new_path = _save_photo_bytes(g.user["user_id"], *photo_payload)
                    new_image_path = saved_new_path
                elif remove_photo:
                    new_image_path = None
                else:
                    new_image_path = old_image_path

                execute(
                    """UPDATE clothing_items
                          SET category_id = %s,
                              name = %s,
                              color = %s,
                              brand = %s,
                              season = %s,
                              purchase_price = %s,
                              purchase_date = %s,
                              image_path = %s
                        WHERE item_id = %s AND user_id = %s""",
                    (
                        values["category_id"],
                        values["name"],
                        values["color"],
                        values["brand"],
                        values["season"],
                        values["purchase_price"],
                        values["purchase_date"],
                        new_image_path,
                        item_id,
                        g.user["user_id"],
                    ),
                )
            except errors.CheckViolation:
                _delete_photo_file(saved_new_path)
                problems["name"] = "Check the entered values and try again."
            except errors.ForeignKeyViolation:
                _delete_photo_file(saved_new_path)
                problems["category_id"] = "Select a valid category."
            except Exception:
                _delete_photo_file(saved_new_path)
                raise
            else:
                if old_image_path and old_image_path != new_image_path:
                    _delete_photo_file(old_image_path)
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
            remove_photo=remove_photo,
        ),
        status,
    )


@bp.post("/<int:item_id>/archive")
@login_required
def archive(item_id):
    item = query("SELECT user_id, name FROM clothing_items WHERE item_id = %s", (item_id,), one=True)
    if item is None:
        abort(404)
    if item["user_id"] != g.user["user_id"]:
        abort(403)
    execute(
        "UPDATE clothing_items SET is_active = FALSE WHERE item_id = %s AND user_id = %s",
        (item_id, g.user["user_id"]),
    )
    flash(f"'{item['name']}' archived.", "info")
    return redirect(_wardrobe_url(_parse_view(request.form.get("view"))))


@bp.post("/<int:item_id>/restore")
@login_required
def restore(item_id):
    item = query("SELECT user_id, name FROM clothing_items WHERE item_id = %s", (item_id,), one=True)
    if item is None:
        abort(404)
    if item["user_id"] != g.user["user_id"]:
        abort(403)
    execute(
        "UPDATE clothing_items SET is_active = TRUE WHERE item_id = %s AND user_id = %s",
        (item_id, g.user["user_id"]),
    )
    flash(f"'{item['name']}' restored to your active wardrobe.", "success")
    return redirect(_wardrobe_url(_parse_view(request.form.get("view")), status="archived"))


@bp.post("/<int:item_id>/delete")
@login_required
def delete(item_id):
    view = _parse_view(request.form.get("view"))
    item_name = ""
    old_image_path = None
    try:
        with transaction() as cur:
            cur.execute(
                """SELECT item_id, user_id, name, image_path
                     FROM clothing_items
                    WHERE item_id = %s
                      FOR UPDATE""",
                (item_id,),
            )
            item = cur.fetchone()
            if item is None:
                abort(404)
            if item["user_id"] != g.user["user_id"]:
                abort(403)
            item_name = item["name"]
            old_image_path = item["image_path"]

            cur.execute("SELECT 1 FROM item_usage_logs WHERE item_id = %s LIMIT 1", (item_id,))
            has_history = cur.fetchone() is not None

            if not has_history:
                cur.execute(
                    """SELECT o.title
                         FROM outfit_items oi
                         JOIN outfits o ON o.outfit_id = oi.outfit_id
                        WHERE oi.item_id = %s
                          AND (SELECT COUNT(*) FROM outfit_items oi2
                                WHERE oi2.outfit_id = o.outfit_id) <= 2
                        ORDER BY o.outfit_id
                        LIMIT 1""",
                    (item_id,),
                )
                broken = cur.fetchone()
                if broken:
                    return _render_wardrobe(
                        conflict_error=(
                            f"Cannot delete '{item_name}' because outfit '{broken['title']}' "
                            "must keep at least 2 garments. Edit that outfit first or archive instead."
                        ),
                        status_code=409,
                        view=view,
                    )

            cur.execute(
                "DELETE FROM clothing_items WHERE item_id = %s AND user_id = %s",
                (item_id, g.user["user_id"]),
            )
    except errors.ForeignKeyViolation:
        return _render_wardrobe(
            conflict_error=f"Cannot delete '{item_name}' because it has wear history — archive instead.",
            status_code=409,
            view=view,
        )

    _delete_photo_file(old_image_path)
    flash(f"'{item_name}' deleted.", "success")
    return redirect(_wardrobe_url(view))


@bp.get("/<int:item_id>/photo")
@login_required
def photo(item_id):
    item = query(
        "SELECT user_id, image_path FROM clothing_items WHERE item_id = %s",
        (item_id,),
        one=True,
    )
    if item is None:
        abort(404)
    if item["user_id"] != g.user["user_id"]:
        abort(403)
    target = _safe_upload_path(item["image_path"])
    if target is None or not target.is_file():
        abort(404)
    response = send_file(target, mimetype=PHOTO_MIMETYPES.get(target.suffix.lower()))
    response.cache_control.private = True
    response.cache_control.no_cache = True
    return response


@bp.get("/brands")
@login_required
def brands():
    categories = _load_categories()
    valid_cats = {c["category_id"] for c in categories}
    cat_raw = request.args.get("category_id", "").strip()
    category_id = int(cat_raw) if cat_raw.isdigit() and int(cat_raw) in valid_cats else None

    rows = query(
        CQ02_BRAND_ANALYSIS_SQL,
        {"user_id": g.user["user_id"], "category_id": category_id},
    )
    return render_template(
        "items/brands.html",
        rows=rows,
        categories=categories,
        selected_category=str(category_id) if category_id is not None else "",
    )


@bp.get("/breakdown")
@login_required
def breakdown():
    status = request.args.get("status", "active").strip()
    if status not in ("active", "archived", "all"):
        status = "active"
    rows = query(CQ07_BREAKDOWN_SQL, {"user_id": g.user["user_id"], "status": status})
    return render_template("items/breakdown.html", rows=rows, selected_status=status)


@bp.route("/categories", methods=["GET", "POST"])
@admin_required
def categories():
    form = {"name": "", "slot": SLOTS[0], "description": ""}
    problems = {}
    status = 200

    if request.method == "POST":
        form, problems = _validate_category_form(request.form)
        if problems:
            status = 400
        else:
            try:
                execute(
                    "INSERT INTO categories (name, slot, description) VALUES (%s, %s, %s)",
                    (form["name"], form["slot"], form["description"] or None),
                )
            except errors.UniqueViolation:
                problems["name"] = "A category with this name already exists."
                status = 409
            except errors.CheckViolation:
                problems["name"] = "Check the category values and try again."
                status = 400
            else:
                flash(f"Category '{form['name']}' added.", "success")
                return redirect(url_for("items.categories"))

    return (
        render_template(
            "items/categories.html",
            categories=_load_categories_with_counts(),
            slots=SLOTS,
            form=form,
            problems=problems,
            conflict_error=None,
        ),
        status,
    )


@bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_category(category_id):
    category = query("SELECT * FROM categories WHERE category_id = %s", (category_id,), one=True)
    if category is None:
        abort(404)

    form = {
        "name": category["name"],
        "slot": category["slot"],
        "description": category["description"] or "",
    }
    problems = {}
    status = 200

    if request.method == "POST":
        form, problems = _validate_category_form(request.form)
        if problems:
            status = 400
        else:
            try:
                execute(
                    """UPDATE categories
                          SET name = %s, slot = %s, description = %s
                        WHERE category_id = %s""",
                    (form["name"], form["slot"], form["description"] or None, category_id),
                )
            except errors.UniqueViolation:
                problems["name"] = "A category with this name already exists."
                status = 409
            except errors.CheckViolation:
                problems["name"] = "Check the category values and try again."
                status = 400
            else:
                flash("Category updated.", "success")
                return redirect(url_for("items.categories"))

    return (
        render_template(
            "items/category_edit.html",
            category=category,
            slots=SLOTS,
            form=form,
            problems=problems,
        ),
        status,
    )


@bp.post("/categories/<int:category_id>/delete")
@admin_required
def delete_category(category_id):
    category = query("SELECT * FROM categories WHERE category_id = %s", (category_id,), one=True)
    if category is None:
        abort(404)

    try:
        execute("DELETE FROM categories WHERE category_id = %s", (category_id,))
    except errors.ForeignKeyViolation:
        used = query(
            "SELECT COUNT(*) AS n FROM clothing_items WHERE category_id = %s",
            (category_id,),
            one=True,
        )["n"]
        return (
            render_template(
                "items/categories.html",
                categories=_load_categories_with_counts(),
                slots=SLOTS,
                form={"name": "", "slot": SLOTS[0], "description": ""},
                problems={},
                conflict_error=(
                    f"Cannot delete '{category['name']}' because {used} garment(s) use this category."
                ),
            ),
            409,
        )

    flash(f"Category '{category['name']}' deleted.", "success")
    return redirect(url_for("items.categories"))
