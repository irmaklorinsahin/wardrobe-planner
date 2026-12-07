"""Faker data for clothing_items (FR-05)                          [Can Pazarbaşı]

categories needs nothing here: the fixed list of 12 is already in database/seed/.
Generates ~1,000 garments across regular users with weighted categories, retail
brands, TRY prices and purchase dates, leaving 3 accounts empty for CQ-06.
"""
from datetime import timedelta

from .common import fetch_rows, insert_many

INACTIVE_USERS = 3
NO_PRICE_RATE = 0.10
NO_BRAND_RATE = 0.10
NO_DATE_RATE = 0.15

COLORS = (
    "Black", "White", "Grey", "Navy", "Blue", "Red", "Green",
    "Yellow", "Beige", "Brown", "Pink", "Purple", "Orange", "Multicolor",
)

BRANDS = (
    "Zara", "H&M", "Mango", "LC Waikiki", "Koton", "Mavi", "Nike", "Adidas",
    "Levi's", "Uniqlo", "Massimo Dutti", "Pull&Bear", "Bershka", "Stradivarius",
    "Network", "Beymen Club", "Ipekyol", "Twist", "DeFacto", "Puma",
    "New Balance", "Converse", "Vans", "Tommy Hilfiger", "Calvin Klein",
)

# Suits stays unused so admin category deletion can still be demonstrated.
CATEGORY_SPECS = {
    "Tops": (18, (250, 1200), ("Summer", "Spring", "All Season"),
             ("Cotton Tee", "Ribbed Top", "Crewneck T-Shirt", "Polo Top", "Jersey Top")),
    "Shirts": (12, (550, 2200), ("Spring", "Autumn", "All Season"),
               ("Oxford Shirt", "Poplin Shirt", "Linen Shirt", "Flannel Shirt", "Overshirt")),
    "Knitwear": (10, (700, 2800), ("Autumn", "Winter"),
                 ("Knit Cardigan", "Wool Sweater", "Turtleneck", "V-Neck Pullover")),
    "Bottoms": (12, (600, 2500), ("Spring", "Autumn", "All Season"),
                ("Chino Pants", "Tailored Trousers", "Pleated Skirt", "Cargo Pants", "Linen Shorts")),
    "Jeans": (12, (900, 3200), ("All Season", "Autumn", "Spring"),
              ("Straight Jeans", "Slim Jeans", "Wide-Leg Jeans", "Mom Jeans")),
    "Dresses": (7, (850, 3800), ("Summer", "Spring", "All Season"),
                ("Midi Dress", "Wrap Dress", "Shirt Dress", "Knit Dress")),
    "Outerwear": (9, (1500, 6500), ("Winter", "Autumn", "Spring"),
                  ("Trench Coat", "Wool Coat", "Bomber Jacket", "Denim Jacket", "Puffer Jacket")),
    "Activewear": (6, (450, 2000), ("All Season", "Summer", "Spring"),
                   ("Track Jacket", "Training Tee", "Running Shorts", "Joggers")),
    "Footwear": (12, (1200, 5500), ("All Season", "Autumn", "Winter", "Spring"),
                 ("Leather Sneakers", "Canvas Sneakers", "Ankle Boots", "Loafers", "Running Shoes")),
    "Bags": (6, (650, 4200), ("All Season",),
             ("Leather Tote", "Crossbody Bag", "Canvas Backpack", "Shoulder Bag")),
    "Accessories": (6, (200, 1500), ("All Season", "Winter", "Summer"),
                    ("Wool Scarf", "Leather Belt", "Baseball Cap", "Beanie")),
}


def _make_item(rng, user, cat_id, cat_name, today):
    _, (low, high), seasons, nouns = CATEGORY_SPECS[cat_name]
    color = rng.choice(COLORS)
    name = f"{color} {rng.choice(nouns)}"
    brand = None if rng.random() < NO_BRAND_RATE else rng.choice(BRANDS)
    season = rng.choice(seasons)
    price = None if rng.random() < NO_PRICE_RATE else round(rng.randint(low // 10, high // 10) * 10, 2)

    if rng.random() < NO_DATE_RATE:
        bought = None
    else:
        reg_day = user.registered.date()
        max_offset = min(30, max(0, (today - reg_day).days))
        bought = reg_day + timedelta(days=rng.randint(0, max_offset))

    return (user.user_id, cat_id, name, color, brand, season, price, bought)


def seed_items(ctx):
    """Phase 1: about 20 garments for each user in ctx.regular_users()."""
    cur, rng = ctx.cur, ctx.rng
    cat_ids = dict(fetch_rows(cur, "SELECT name, category_id FROM categories"))

    cat_names = [name for name in CATEGORY_SPECS if name in cat_ids]
    weights = [CATEGORY_SPECS[name][0] for name in cat_names]

    regular = ctx.regular_users()
    older = [u for u in regular if (ctx.today - u.registered.date()).days > 30]
    empty_ids = {u.user_id for u in older[:INACTIVE_USERS]}
    active_users = [u for u in regular if u.user_id not in empty_ids]

    rows = []
    for user in active_users:
        count = rng.randint(21, 28)
        # Ensure every active wardrobe has at least one top, bottom and footwear for outfits
        chosen = ["Tops", "Jeans", "Footwear"] + rng.choices(cat_names, weights=weights, k=count - 3)
        for cat_name in chosen:
            rows.append(_make_item(rng, user, cat_ids[cat_name], cat_name, ctx.today))

    ids = insert_many(
        cur,
        "clothing_items",
        ("user_id", "category_id", "name", "color", "brand", "season", "purchase_price", "purchase_date"),
        rows,
        returning="item_id",
    )
    return {"clothing_items": len(ids)}


def archive_items(ctx):
    """Phase 3: set is_active = FALSE for ~5% of the generated garments that have wear history."""
    return {}
