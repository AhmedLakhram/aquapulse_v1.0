"""Environnement Alembic d'AquaPulse.

- Appelé depuis le code (`app.migrations`) : la connexion est fournie dans `config.attributes`.
- Appelé en ligne de commande (`alembic upgrade head` dans backend/) : l'URL vient de
  AQUAPULSE_DATABASE_URL (PostgreSQL) ou AQUAPULSE_DB (fichier SQLite), jamais d'un fichier versionné.
"""
from alembic import context

from app import db, models

target_metadata = models.metadata


def run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=connection.dialect.name == "sqlite",   # ALTER TABLE limité sous SQLite
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


connection = context.config.attributes.get("connection")
if connection is not None:
    run_migrations(connection)
else:
    with db.engine().begin() as conn:
        run_migrations(conn)
