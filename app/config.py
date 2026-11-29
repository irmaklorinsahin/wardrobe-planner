"""Settings are read from environment variables (the .env file in development)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")          # must run before the class below reads os.environ


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-insecure-key")
    DATABASE_URL = os.environ.get(
        "DATABASE_URL", "postgresql://postgres@localhost:5432/wardrobe_planner")
