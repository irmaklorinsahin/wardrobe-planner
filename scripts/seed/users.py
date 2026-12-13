"""Faker data for users and user_profiles (FR-01, FR-02)          [Irmak Lorin Şahin]

M2 plan: 50 accounts in total (2 admins, 48 regular users), registered over the
last 18 months, exactly one profile each, about 30% of the optional profile
fields left NULL so that profile completeness differs (CQ-01).
The 6 demo accounts already exist, so 44 accounts are generated here.
All generated accounts share one demo password, hashed once with Werkzeug.
"""
import re
from datetime import datetime, time, timedelta, timezone

from werkzeug.security import generate_password_hash

from .common import NewUser, fetch_rows, insert_many

NEW_USERS = 44                 # 6 demo accounts + 44 = 50
NEW_ADMINS = 1                 # 1 demo admin  + 1  = 2 admins
DEMO_PASSWORD = "Demo1234!"    # development only, same as the demo accounts
EMPTY_FIELD = 0.30             # chance that an optional profile field stays NULL

ISTANBUL = timezone(timedelta(hours=3))      # Turkey uses UTC+3 all year
TURKISH = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
STYLES = ("Casual", "Classic", "Sporty", "Minimal", "Streetwear", "Bohemian", "Formal")
TOP_SIZES = ("XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL")
THEMES = ("green", "pink", "dark")     # same list as chk_profiles_theme
BIO_TEMPLATES = (
    "Loves {s} outfits and comfortable shoes.",
    "Trying to wear what I already own more often.",
    "Planning my week of outfits on Sundays.",
    "Student, mostly {s} looks for campus.",
    "Works in an office, {s} style during the week.",
    "Collects vintage jackets.",
    "Keeps a small, {s} capsule wardrobe.",
)


def _username(fake, taken):
    """name.surname without Turkish characters, unique regardless of case, max 30 chars."""
    base = f"{fake.first_name()}.{fake.last_name()}".translate(TURKISH).lower()
    base = re.sub(r"[^a-z0-9.]", "", base)[:27]
    name, n = base, 2
    while name in taken:
        name, n = f"{base}{n}", n + 1
    taken.add(name)
    return name


def _maybe(rng, value):
    return None if rng.random() < EMPTY_FIELD else value


def seed_users(ctx):
    """Phase 1: 44 accounts (1 admin) and one profile per account."""
    cur, fake, rng = ctx.cur, ctx.fake, ctx.rng
    taken = {name for (name,) in fetch_rows(cur, "SELECT LOWER(username) FROM users")}
    password_hash = generate_password_hash(DEMO_PASSWORD)

    accounts = []
    for i in range(NEW_USERS):
        username = _username(fake, taken)
        day = ctx.today - timedelta(days=rng.randint(30, 540))
        registered = datetime.combine(day, time(rng.randint(8, 23), rng.randint(0, 59)), ISTANBUL)
        role = "admin" if i < NEW_ADMINS else "user"
        accounts.append((username, f"{username}@fivefits.test", password_hash, role, registered))

    user_ids = insert_many(cur, "users",
                           ("username", "email", "password_hash", "role", "created_at"),
                           accounts, returning="user_id")
    ctx.new_users = [NewUser(uid, a[3], a[4]) for uid, a in zip(user_ids, accounts)]

    profiles = []
    for i, uid in enumerate(user_ids):
        style = rng.choice(STYLES)
        bio = rng.choice(BIO_TEMPLATES).format(s=style.lower())
        profiles.append((uid,
                         _maybe(rng, bio),
                         _maybe(rng, style),
                         _maybe(rng, rng.choice(TOP_SIZES)),
                         _maybe(rng, rng.randint(70, 92) / 2),       # 35.0 ... 46.0
                         THEMES[i % len(THEMES)]))   # round robin, so rng (and all later data) stays the same
    insert_many(cur, "user_profiles",
                ("user_id", "bio", "preferred_style", "top_size", "shoe_size", "theme"), profiles)
    return {"users": len(user_ids), "user_profiles": len(profiles)}
