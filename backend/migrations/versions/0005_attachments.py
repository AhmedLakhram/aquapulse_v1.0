"""Pièces jointes (photos) des incidents.

Révision : 0005
Précédente : 0004
Le fichier lui-même est dans le stockage privé (app/storage.py) ; la base garde la clé, le type,
la taille, l'empreinte SHA-256 et qui peut le voir :
- agents : agents habilités et administrateur seulement (cas de toutes les photos de citoyens) ;
- reporters : aussi les citoyens qui ont signalé l'incident (preuve de réparation publiée par l'agent).
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

Millis = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "attachments",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("incident_id", sa.Integer, sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("uploader_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("uploader_role", sa.Text, nullable=False),
        sa.Column("storage_key", sa.Text, nullable=False, unique=True),
        sa.Column("mime", sa.Text, nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("width", sa.Integer),
        sa.Column("height", sa.Integer),
        sa.Column("sha256", sa.Text, nullable=False),
        sa.Column("visibility", sa.Text, nullable=False, server_default=sa.text("'agents'")),
        sa.Column("caption", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("created_at", Millis, nullable=False),
        sa.CheckConstraint("visibility IN ('agents','reporters')", name="ck_attachments_visibility"),
        sqlite_autoincrement=True,
    )
    op.create_index("idx_attachments_incident", "attachments", ["incident_id"])


def downgrade() -> None:
    op.drop_table("attachments")
