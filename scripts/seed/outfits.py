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
from .common import fetch_rows, insert_many   # noqa: F401  (used once the TODOs are done)


def seed_outfits(ctx):
    """Phase 1: outfits and their garments for each user in ctx.regular_users()."""
    # TODO (Hiranur)
    return {}


def set_drafts_and_favourites(ctx):
    """Phase 2: drafts (only outfits with no plan and no wear) and favourites."""
    # TODO (Hiranur)
    return {}


def archive_outfits(ctx):
    """Phase 3: archive a few outfits that have wear history (set is_favorite = FALSE too)."""
    # TODO (Hiranur)
    return {}
