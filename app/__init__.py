"""Flask application factory."""
from flask import Flask

from .config import Config


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    from . import db
    db.init_app(app)

    # One blueprint per member; each member only edits their own module.
    from . import admin, auth, items, occasions, outfits, plans, profile, routes
    for module in (routes, auth, profile, admin, items, occasions, outfits, plans):
        app.register_blueprint(module.bp)

    return app
