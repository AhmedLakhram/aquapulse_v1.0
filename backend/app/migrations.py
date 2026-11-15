"""Lancer Alembic depuis le code (démarrage de l'API, tests, script de migration).

En ligne de commande, depuis `backend/` :
    alembic upgrade head          # base indiquée par AQUAPULSE_DATABASE_URL ou AQUAPULSE_DB
    alembic current
"""
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy.engine import Engine

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _config(connection=None) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    if connection is not None:
        cfg.attributes["connection"] = connection
    return cfg


def current_revision(e: Engine) -> str | None:
    with e.connect() as c:
        return MigrationContext.configure(c).get_current_revision()


def upgrade(e: Engine, revision: str = "head") -> None:
    with e.begin() as c:
        command.upgrade(_config(c), revision)


def upgrade_on(connection, revision: str = "head") -> None:
    """Même chose dans une transaction déjà ouverte (PostgreSQL : le DDL est annulable avec elle)."""
    command.upgrade(_config(connection), revision)


def stamp(e: Engine, revision: str) -> None:
    with e.begin() as c:
        command.stamp(_config(c), revision)
