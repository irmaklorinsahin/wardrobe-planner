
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
    """Phase 2: drafts and favourites."""
    cur, rng = ctx.cur, ctx.rng

    # Find saved Faker outfits without plans or wear history.
    eligible = fetch_rows(cur, """
        SELECT o.outfit_id
        FROM outfits o
        WHERE o.user_id > 6
          AND o.is_saved = TRUE
          AND o.is_archived = FALSE
          AND NOT EXISTS (
              SELECT 1
              FROM wardrobe_plans wp
              WHERE wp.outfit_id = o.outfit_id
          )
          AND NOT EXISTS (
              SELECT 1
              FROM wear_logs wl
              WHERE wl.outfit_id = o.outfit_id
          )
        ORDER BY o.outfit_id
    """)

    cur.execute("""
        SELECT COUNT(*)
        FROM outfits
        WHERE user_id > 6
    """)

    total_outfits = cur.fetchone()[0]

    # Convert approximately 10% of Faker outfits into drafts.
    draft_count = min(
        round(total_outfits * 0.10),
        len(eligible)
    )

    draft_ids = rng.sample(
        [row[0] for row in eligible],
        draft_count
    )

    cur.execute("""
        UPDATE outfits
        SET is_saved = FALSE,
            is_favorite = FALSE
        WHERE outfit_id = ANY(%s)
          AND user_id > 6
    """, (draft_ids,))

    # Find saved, non-archived Faker outfits.
    saved = fetch_rows(cur, """
        SELECT outfit_id
        FROM outfits
        WHERE user_id > 6
          AND is_saved = TRUE
          AND is_archived = FALSE
        ORDER BY outfit_id
    """)

    # Mark approximately 25% of saved outfits as favourites.
    favourite_count = round(len(saved) * 0.25)

    favourite_ids = rng.sample(
        [row[0] for row in saved],
        favourite_count
    )

    # Preserve the original demo accounts' favourites.
    cur.execute("""
        UPDATE outfits
        SET is_favorite = FALSE
        WHERE user_id > 6
    """)

    cur.execute("""
        UPDATE outfits
        SET is_favorite = TRUE
        WHERE outfit_id = ANY(%s)
          AND user_id > 6
    """, (favourite_ids,))

    return {
        "drafts": len(draft_ids),
        "favourites": len(favourite_ids),
    }


def archive_outfits(ctx):
    """Phase 3: archive Faker outfits with wear history."""
    cur, rng = ctx.cur, ctx.rng

    eligible = fetch_rows(cur, """
        SELECT o.outfit_id
        FROM outfits o
        WHERE o.user_id > 6
          AND o.is_saved = TRUE
          AND o.is_archived = FALSE
          AND EXISTS (
              SELECT 1
              FROM wear_logs wl
              WHERE wl.outfit_id = o.outfit_id
          )
        ORDER BY o.outfit_id
    """)

    # Archive approximately 5% of eligible outfits.
    archive_count = round(len(eligible) * 0.05)

    if eligible:
        archive_count = max(1, archive_count)

    archived_ids = rng.sample(
        [row[0] for row in eligible],
        archive_count
    )

    cur.execute("""
        UPDATE outfits
        SET is_archived = TRUE,
            is_favorite = FALSE
        WHERE outfit_id = ANY(%s)
          AND user_id > 6
    """, (archived_ids,))

    # Remove today's and future plans for archived outfits.
    cur.execute("""
        DELETE FROM wardrobe_plans
        WHERE outfit_id = ANY(%s)
          AND planned_date >= %s
    """, (archived_ids, ctx.today))

    return {
        "archived": len(archived_ids),
    }
