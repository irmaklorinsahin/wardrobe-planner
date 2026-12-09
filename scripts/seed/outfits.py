
"""Faker data for outfits and outfit_items (FR-07, FR-08)          [Hiranur Karasungur]

M2 plan (section 7):
  outfits       300: 3-10 per regular user; title from occasion + adjective;
                ~90% have an occasion (a global one or the owner's own)
  outfit_items  1,200: 2-5 garments (average 4) of the owner's active garments;
                templates top + bottom + footwear (+ outerwear / accessory)
                or dress + footwear (use categories.slot)
  phase 2: ~10% become drafts (is_saved = FALSE, only outfits without plans or
           wears) and ~25% of the saved ones favourite
  phase 3: a few outfits that have wear history are archived

Rules to respect:
  all outfits are inserted with is_saved = TRUE in phase 1
  an outfit has at least 2 garments, all owned by the outfit owner
  chk_outfits_favorite: favourite only if saved
  chk_outfits_archived: an archived outfit is not favourite
"""
from .common import fetch_rows, insert_many


def seed_outfits(ctx):
    """Phase 1: outfits and their garments for each user in ctx.regular_users()."""
    cur, rng = ctx.cur, ctx.rng

    outfit_rows = []
    garment_groups = []

    adjectives = (
        "Classic", "Elegant", "Relaxed", "Modern",
        "Comfortable", "Stylish", "Minimal", "Chic",
        "Casual", "Smart",
    )

    for user in ctx.regular_users():

        # Fetch the user's active garments and their category slots.
        garments = fetch_rows(cur, """
            SELECT ci.item_id, c.slot
            FROM clothing_items ci
            JOIN categories c ON c.category_id = ci.category_id
            WHERE ci.user_id = %s AND ci.is_active = TRUE
            ORDER BY ci.item_id
        """, (user.user_id,))

        slots = {}

        for item_id, slot in garments:
            slots.setdefault(slot, []).append(item_id)

        # Check which outfit templates are available.
        templates = []

        if all(slots.get(s) for s in ("Top", "Bottom", "Footwear")):
            templates.append(("Top", "Bottom", "Footwear"))

        if all(slots.get(s) for s in ("Full body", "Footwear")):
            templates.append(("Full body", "Footwear"))

        if not templates:
            continue

        # Fetch global occasions and the user's own active occasions.
        occasions = fetch_rows(cur, """
            SELECT occasion_id, name
            FROM occasions
            WHERE is_active = TRUE
              AND (user_id IS NULL OR user_id = %s)
            ORDER BY occasion_id
        """, (user.user_id,))

        # Generate 3-10 outfits for this user.
        for _ in range(rng.randint(4, 10)):

            template = rng.choice(templates)

            selected = [
                rng.choice(slots[slot])
                for slot in template
            ]

            # Optionally add outerwear and accessories.
            for slot in ("Outerwear", "Accessory"):
                if slots.get(slot) and rng.random() < 0.8:
                    selected.append(rng.choice(slots[slot]))

            # Assign an occasion to approximately 90% of outfits.
            if occasions and rng.random() < 0.9:
                occasion_id, occasion_name = rng.choice(occasions)
            else:
                occasion_id = None
                occasion_name = "Everyday"

            title = f"{rng.choice(adjectives)} {occasion_name}"

            outfit_rows.append((
                user.user_id,
                occasion_id,
                title,
                True,
            ))

            garment_groups.append(selected)

    # Insert outfits and retrieve their generated IDs.
    outfit_ids = insert_many(
        cur,
        "outfits",
        ("user_id", "occasion_id", "title", "is_saved"),
        outfit_rows,
        returning="outfit_id",
    )

    # Connect each outfit to its selected garments.
    outfit_item_rows = []

    for outfit_id, selected in zip(outfit_ids, garment_groups):
        for item_id in selected:
            outfit_item_rows.append((outfit_id, item_id))

    insert_many(
        cur,
        "outfit_items",
        ("outfit_id", "item_id"),
        outfit_item_rows,
    )

    return {
        "outfits": len(outfit_ids),
        "outfit_items": len(outfit_item_rows),
    }


def set_drafts_and_favourites(ctx):
    """Phase 2: drafts (only outfits with no plan and no wear) and favourites."""
    # TODO (Hiranur)
    return {}


def archive_outfits(ctx):
    """Phase 3: archive a few outfits that have wear history (set is_favorite = FALSE too)."""
    # TODO (Hiranur)
    return {}
