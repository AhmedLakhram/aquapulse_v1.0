"""Bêta privée de l'application Android : testeurs, versions, téléchargements, retours.

Révision : 0008
Précédente : 0007
Aucune publication sur Google Play / App Store : l'APK est distribué uniquement aux testeurs acceptés,
par des liens signés valables quelques minutes (app/routers/beta.py).
- beta_testers : compte testeur (demande, accepté, retiré) ;
- app_releases : versions de l'APK (fichier dans le stockage privé, empreinte SHA-256 publiée) ;
- app_downloads : chaque téléchargement (testeur, version, date ; adresse IP hachée) ;
- app_feedback : retours des testeurs (note, message, appareil).
"""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

Millis = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
AUTO = {"sqlite_autoincrement": True}


def upgrade() -> None:
    op.create_table(
        "beta_testers",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("note", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("requested_at", Millis),
        sa.Column("reviewed_by", sa.Text),
        sa.Column("reviewed_at", Millis),
        sa.Column("created_at", Millis, nullable=False),
        sa.CheckConstraint("status IN ('requested','active','revoked')", name="ck_beta_testers_status"),
        **AUTO,
    )

    op.create_table(
        "app_releases",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("platform", sa.Text, nullable=False, server_default=sa.text("'android'")),
        sa.Column("version_name", sa.Text, nullable=False),
        sa.Column("version_code", sa.Integer, nullable=False),
        sa.Column("storage_key", sa.Text, nullable=False, unique=True),
        sa.Column("size", sa.BigInteger, nullable=False),
        sa.Column("sha256", sa.Text, nullable=False),
        sa.Column("notes", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("published", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("created_by", sa.Text, nullable=False),
        sa.Column("created_at", Millis, nullable=False),
        sa.Column("published_at", Millis),
        sa.CheckConstraint("platform IN ('android')", name="ck_app_releases_platform"),
        sa.UniqueConstraint("platform", "version_code", name="uq_app_releases_code"),
        **AUTO,
    )

    op.create_table(
        "app_downloads",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("release_id", sa.Integer, sa.ForeignKey("app_releases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("at", Millis, nullable=False),
        sa.Column("ip_hash", sa.Text),
        **AUTO,
    )
    op.create_index("idx_app_downloads_release", "app_downloads", ["release_id"])

    op.create_table(
        "app_feedback",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("release_id", sa.Integer, sa.ForeignKey("app_releases.id", ondelete="SET NULL")),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("rating", sa.Integer),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("device", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("status", sa.Text, nullable=False, server_default=sa.text("'new'")),
        sa.Column("created_at", Millis, nullable=False),
        sa.CheckConstraint("rating IS NULL OR rating BETWEEN 1 AND 5", name="ck_app_feedback_rating"),
        sa.CheckConstraint("status IN ('new','read','closed')", name="ck_app_feedback_status"),
        **AUTO,
    )


def downgrade() -> None:
    op.drop_table("app_feedback")
    op.drop_table("app_downloads")
    op.drop_table("app_releases")
    op.drop_table("beta_testers")
