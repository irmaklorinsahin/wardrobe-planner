"""Faker data for clothing_items (FR-05)                          [Can Pazarbaşı]

categories needs nothing here: the fixed list of 12 is already in database/seed/.

M2 plan (section 7): about 1,000 garments in total, about 20 per regular user.
  - weighted categories; brand from ~25 real retail brands (Zara, H&M, Mango,
    LC Waikiki, Koton, Mavi, Nike, Adidas, Levi's, Uniqlo ...)
  - price range per category in TRY; season consistent with the category
  - ~10% no price, ~10% no brand, ~15% no purchase_date (2023-2026)
  - image_path stays NULL for generated garments
  - phase 3: ~5% archived (is_active = FALSE), only garments that already have wear history

Constraints to respect (database/schema/05_clothing_items.sql):
  color IN ('Black','White','Grey','Navy','Blue','Red','Green','Yellow','Beige',
            'Brown','Pink','Purple','Orange','Multicolor')
  season IN ('Spring','Summer','Autumn','Winter','All Season')
  purchase_price >= 0, name not blank, purchase_date not after ctx.today

Tip: leave 2-3 regular users without any garment, so CQ-06 (inactive accounts)
still finds someone in the generated data.
"""
from .common import fetch_rows, insert_many   # noqa: F401  (used once the TODOs are done)


def seed_items(ctx):
    """Phase 1: about 20 garments for each user in ctx.regular_users()."""
    # TODO (Can): build a list of row tuples and insert them, for example
    #   ids = insert_many(ctx.cur, "clothing_items",
    #                     ("user_id", "category_id", "name", "color", "brand", "season",
    #                      "purchase_price", "purchase_date"), rows, returning="item_id")
    #   return {"clothing_items": len(ids)}
    return {}


def archive_items(ctx):
    """Phase 3: set is_active = FALSE for ~5% of the generated garments that have wear history."""
    # TODO (Can): UPDATE clothing_items SET is_active = FALSE WHERE item_id = ANY(%s)
    return {}
