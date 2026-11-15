"""Limiteur de débit partagé : les compteurs vivent en base, pas dans la mémoire d'un seul processus.

Révision : 0006
Précédente : 0005
Avec plusieurs instances de l'API (Render, mise à l'échelle) ou après un redémarrage, les limites
(tentatives de connexion, signalements, e-mails…) restent les mêmes pour tout le monde.
Une ligne = un appel compté ; les lignes plus anciennes que la fenêtre sont effacées au fil de l'eau.
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

Millis = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "rate_hits",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("bucket", sa.Text, nullable=False),        # « limiteur:clé », ex. login:ip:1.2.3.4
        sa.Column("at", Millis, nullable=False),
        sqlite_autoincrement=True,
    )
    op.create_index("idx_rate_hits_bucket", "rate_hits", ["bucket", "at"])


def downgrade() -> None:
    op.drop_table("rate_hits")
