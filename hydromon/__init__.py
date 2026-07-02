"""Hydromon — hydroponic monitoring application package.

Exposes an application factory (:func:`create_app`) that wires together
configuration, the database, migrations and the route blueprints.
"""
import logging
import sys

from flask import Flask

from .config import Config
from .extensions import db, migrate


def create_app(config_class: type[Config] = Config) -> Flask:
    """Application factory.

    Heavy modules (pandas / scikit-learn / the ML bundle) are intentionally
    imported lazily inside the request path so that lightweight tooling such
    as ``flask db`` migration commands can import the app without those
    dependencies installed.
    """
    app = Flask(__name__)
    app.config.from_object(config_class)

    # --------------------------------------------------------------------
    # Logging : sans ca, impossible de savoir depuis les logs Render si une
    # requete de l'ESP32 arrive ou echoue, et pourquoi.
    # --------------------------------------------------------------------
    if not app.logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        )
        app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)

    # Initialise extensions.
    db.init_app(app)
    migrate.init_app(app, db)

    # Import models so that they are registered with SQLAlchemy / Alembic.
    from . import db_models  # noqa: F401

    # Register blueprints.
    from .routes.dashboard import dashboard_bp
    from .routes.api import api_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(api_bp)

    # --------------------------------------------------------------------
    # FIX PRINCIPAL : Render n'execute PAS la ligne "release:" d'un Procfile
    # (c'est une fonctionnalite propre a Heroku). Du coup "flask db upgrade"
    # ne tournait jamais sur Render, et hydromon.db (exclu par .gitignore)
    # n'existait pas non plus au premier boot : la table "readings" n'etait
    # donc jamais creee, et chaque POST /predict plantait en 500 des que
    # save_reading() tentait un INSERT ("no such table: readings").
    #
    # On garantit ici que les tables existent a CHAQUE demarrage du process,
    # quelle que soit la plateforme (Render, local, autre).
    # --------------------------------------------------------------------
    with app.app_context():
        try:
            db.create_all()
            app.logger.info("Base de donnees prete (tables verifiees/creees).")
        except Exception:
            app.logger.exception("Echec de l'initialisation de la base de donnees.")

    return app
