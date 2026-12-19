"""Faker data for clothing_items (FR-05)                          [Can Pazarbaşı]

categories needs nothing here: the fixed list of 12 is already in database/seed/.
Generates ~1,000 garments across regular users using the 188-image catalog under
database/seed/photos/ (unique photo per wardrobe, reusable across users), paired
with Faker brands, TRY prices and purchase dates. Leaves 3 accounts empty for CQ-06.
"""
import json
import shutil
import uuid
from datetime import date, timedelta

from app.config import BASE_DIR

from .common import fetch_rows, insert_many

CATALOG_DIR = BASE_DIR / "database" / "seed" / "photos"
CATALOG_FILE = CATALOG_DIR / "catalog.json"
UPLOADS_DIR = BASE_DIR / "uploads"

INACTIVE_USERS = 3
NO_PRICE_RATE = 0.10
NO_BRAND_RATE = 0.10
NO_DATE_RATE = 0.15

BRANDS = (
    "Zara", "H&M", "Mango", "LC Waikiki", "Koton", "Mavi", "Nike", "Adidas",
    "Levi's", "Uniqlo", "Massimo Dutti", "Pull&Bear", "Bershka", "Stradivarius",
    "Network", "Beymen Club", "Ipekyol", "Twist", "DeFacto", "Puma",
    "New Balance", "Converse", "Vans", "Tommy Hilfiger", "Calvin Klein",
)

# Suits stays unused so admin category deletion can still be demonstrated.
CATEGORY_SPECS = {
    "Tops": (18, (250, 1200), ("Summer", "Spring", "All Season")),
    "Shirts": (12, (550, 2200), ("Spring", "Autumn", "All Season")),
    "Knitwear": (10, (700, 2800), ("Autumn", "Winter")),
    "Bottoms": (12, (600, 2500), ("Spring", "Autumn", "All Season")),
    "Jeans": (12, (900, 3200), ("All Season", "Autumn", "Spring")),
    "Dresses": (7, (850, 3800), ("Summer", "Spring", "All Season")),
    "Outerwear": (9, (1500, 6500), ("Winter", "Autumn", "Spring")),
    "Activewear": (6, (450, 2000), ("All Season", "Summer", "Spring")),
    "Footwear": (12, (1200, 5500), ("All Season", "Autumn", "Winter", "Spring")),
    "Bags": (6, (650, 4200), ("All Season",)),
    "Accessories": (6, (200, 1500), ("All Season", "Winter", "Summer")),
}

# Every Activewear garment has the slot Top. These are worn as bottoms, so they are stored
# under Bottoms; otherwise Mix & Match and the outfit seed would use them as a top.
SPORT_BOTTOMS = {"Joggers", "Running Shorts", "Track Pants"}


def _load_catalog():
    entries = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
    by_category = {}
    for entry in entries:
        by_category.setdefault(entry["category"], []).append(entry)
    for items in by_category.values():
        items.sort(key=lambda e: e["file"])
    return by_category


def _pick_catalog_entry(rng, catalog, cat_name, cat_names, used_files):
    available = [e for e in catalog.get(cat_name, ()) if e["file"] not in used_files]
    if available:
        return cat_name, rng.choice(available)

    fallback_cats = [
        name for name in cat_names
        if any(e["file"] not in used_files for e in catalog.get(name, ()))
    ]
    if not fallback_cats:
        return None, None
    picked_cat = rng.choice(fallback_cats)
    pool = [e for e in catalog[picked_cat] if e["file"] not in used_files]
    return picked_cat, rng.choice(pool)


def _make_item(rng, user, cat_id, cat_name, entry, today):
    _, (low, high), seasons = CATEGORY_SPECS[cat_name]
    color = entry["color"]
    name = f"{color} {entry['noun']}"
    brand = None if rng.random() < NO_BRAND_RATE else rng.choice(BRANDS)
    season = rng.choice(seasons)
    price = None if rng.random() < NO_PRICE_RATE else round(rng.randint(low // 10, high // 10) * 10, 2)

    if rng.random() < NO_DATE_RATE:
        bought = None
    else:
        earliest = date(2023, 1, 1)
        latest = min(today, user.registered.date() + timedelta(days=30))
        span = max(0, (latest - earliest).days)
        bought = earliest + timedelta(days=rng.randint(0, span))

    file_uuid = uuid.UUID(int=rng.getrandbits(128), version=4)
    image_path = f"uploads/{user.user_id}/{file_uuid}.webp"
    src = CATALOG_DIR / entry["file"]
    dst = UPLOADS_DIR / str(user.user_id) / f"{file_uuid}.webp"

    row = (user.user_id, cat_id, name, color, brand, season, price, bought, image_path)
    return row, (src, dst)


def seed_items(ctx):
    """Phase 1: about 20 garments for each user in ctx.regular_users()."""
    cur, rng = ctx.cur, ctx.rng
    cat_ids = dict(fetch_rows(cur, "SELECT name, category_id FROM categories"))
    catalog = _load_catalog()

    cat_names = [name for name in CATEGORY_SPECS if name in cat_ids and catalog.get(name)]
    weights = [CATEGORY_SPECS[name][0] for name in cat_names]

    regular = ctx.regular_users()
    older = [u for u in regular if (ctx.today - u.registered.date()).days > 30]
    empty_ids = {u.user_id for u in older[:INACTIVE_USERS]}
    active_users = [u for u in regular if u.user_id not in empty_ids]

    rows = []
    copies = []
    for user in active_users:
        count = rng.randint(21, 28)
        # Ensure every active wardrobe has at least one top, bottom and footwear for outfits
        chosen = ["Tops", "Jeans", "Footwear"] + rng.choices(cat_names, weights=weights, k=count - 3)
        used_files = set()
        for requested_cat in chosen:
            actual_cat, entry = _pick_catalog_entry(rng, catalog, requested_cat, cat_names, used_files)
            if entry is None:
                break
            used_files.add(entry["file"])
            stored_cat = "Bottoms" if entry["noun"] in SPORT_BOTTOMS else actual_cat
            row, copy_pair = _make_item(rng, user, cat_ids[stored_cat], actual_cat, entry, ctx.today)
            rows.append(row)
            copies.append(copy_pair)

    ids = insert_many(
        cur,
        "clothing_items",
        (
            "user_id", "category_id", "name", "color", "brand",
            "season", "purchase_price", "purchase_date", "image_path",
        ),
        rows,
        returning="item_id",
    )

    # Clear old upload directories for generated accounts only (demo users 1-6 stay untouched)
    for user in ctx.new_users:
        user_dir = UPLOADS_DIR / str(user.user_id)
        if user_dir.exists():
            shutil.rmtree(user_dir)
    for src, dst in copies:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

    return {"clothing_items": len(ids)}


def archive_items(ctx):
    """Phase 3: set is_active = FALSE for ~5% of the generated garments that have wear history."""
    owners = [user.user_id for user in ctx.regular_users()]
    worn_ids = [
        item_id
        for (item_id,) in fetch_rows(
            ctx.cur,
            """SELECT ci.item_id
                 FROM clothing_items ci
                WHERE ci.user_id = ANY(%s)
                  AND ci.is_active = TRUE
                  AND EXISTS (
                      SELECT 1 FROM item_usage_logs u WHERE u.item_id = ci.item_id
                  )
                ORDER BY ci.item_id""",
            (owners,),
        )
    ]
    count = (len(worn_ids) + 10) // 20
    if not count:
        return {"clothing_items": 0}
    selected = ctx.rng.sample(worn_ids, count)
    ctx.cur.execute(
        "UPDATE clothing_items SET is_active = FALSE WHERE item_id = ANY(%s)",
        (selected,),
    )
    return {"clothing_items": ctx.cur.rowcount}


# Photos for the hand-written garments of the demo users (database/seed/05_clothing_items.sql).
# Only image_path changes; the rows themselves stay as the SQL seed creates them.
DEMO_PHOTOS = {
    (2, "White Basic Tee"): "demo/demo-tops-white-basic-tee.webp",
    (2, "Cream Knit Cardigan"): "034-knitwear-white-knit-cardigan.webp",
    (2, "Blue Straight Jeans"): "083-jeans-blue-straight-jeans.webp",
    (2, "Beige Trench Coat"): "demo/demo-outerwear-beige-trench-coat.webp",
    (2, "White Sneakers"): "157-footwear-white-sneakers.webp",
    (3, "Light Blue Shirt"): "027-shirts-blue-poplin-shirt.webp",
    (3, "Black Tailored Pants"): "070-bottoms-black-tailored-trousers.webp",
    (3, "Black Midi Dress"): "095-dresses-black-skater-dress.webp",
    (3, "Black Leather Loafers"): "147-footwear-black-loafers.webp",
    (3, "Brown Tote Bag"): "165-bags-brown-leather-tote.webp",
    (6, "Navy Polo Shirt"): "017-tops-navy-polo-top.webp",
    (6, "Grey Slim Jeans"): "081-jeans-grey-slim-jeans.webp",
    (6, "Black Bomber Jacket"): "demo/demo-outerwear-black-bomber-jacket.webp",
    (6, "White Running Shoes"): "157-footwear-white-sneakers.webp",
    (6, "Red Wool Scarf"): "demo/demo-accessories-red-wool-scarf.webp",
}


def seed_demo_photos(ctx):
    """Phase 1: give the demo users' garments a photo so their wardrobes are not empty cards."""
    cur = ctx.cur
    rows = fetch_rows(
        cur,
        """SELECT item_id, user_id, name FROM clothing_items
            WHERE user_id = ANY(%s) AND image_path IS NULL""",
        (sorted({uid for uid, _ in DEMO_PHOTOS}),),
    )
    updated = 0
    for item_id, user_id, name in rows:
        file = DEMO_PHOTOS.get((user_id, name))
        if file is None:
            continue
        image_path = f"uploads/{user_id}/demo-{item_id}.webp"
        dst = UPLOADS_DIR / str(user_id) / f"demo-{item_id}.webp"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(CATALOG_DIR / file, dst)
        cur.execute("UPDATE clothing_items SET image_path = %s WHERE item_id = %s", (image_path, item_id))
        updated += 1
    return {"clothing_items photos": updated}
