"""Schéma de la v0.3, à l'identique (6 tables).

Révision : 0001
Une base créée par la v0.3 (sans table alembic_version) est reconnue et marquée 0001 sans être modifiée.
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

Millis = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
Coord = sa.Float().with_variant(sa.REAL(), "sqlite")
AUTO = {"sqlite_autoincrement": True}


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("net", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("src", sa.Text, nullable=False),
        sa.Column("gov", sa.Text, nullable=False),
        sa.Column("place", sa.Text, nullable=False),
        sa.Column("lat", Coord, nullable=False),
        sa.Column("lng", Coord, nullable=False),
        sa.Column("level", sa.Text, nullable=False),
        sa.Column("users", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("eta", sa.Text, nullable=False, server_default=sa.text("'Non estimé'")),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("agent", sa.Text),
        sa.Column("prob", sa.Integer),
        sa.Column("created_at", Millis, nullable=False),
        sa.Column("updated_at", Millis, nullable=False),
        sa.CheckConstraint("net IN ('elec','water')", name="ck_incidents_net"),
        sa.CheckConstraint("src IN ('official','confirmed','citizen','ai')", name="ck_incidents_src"),
        sa.CheckConstraint("level IN ('low','mid','high')", name="ck_incidents_level"),
        **AUTO,
    )
    op.create_index("idx_inc_lookup", "incidents", ["src", "net", "created_at"])

    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("email", sa.Text, nullable=False, unique=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("pw_hash", sa.Text, nullable=False),
        sa.Column("salt", sa.Text, nullable=False),
        sa.Column("role", sa.Text, nullable=False),
        sa.Column("matricule", sa.Text),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("govs", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("created_at", Millis, nullable=False),
        sa.Column("reviewed_by", sa.Text),
        sa.Column("reviewed_at", Millis),
        sa.Column("review_note", sa.Text),
        sa.CheckConstraint("role IN ('citizen','steg','sonede','admin')", name="ck_users_role"),
        sa.CheckConstraint("status IN ('active','pending','rejected','suspended')", name="ck_users_status"),
        **AUTO,
    )
    where = sa.text("matricule IS NOT NULL AND status != 'rejected'")
    op.create_index("idx_users_matricule", "users", ["role", "matricule"], unique=True,
                    sqlite_where=where, postgresql_where=where)

    op.create_table(
        "reporters",
        sa.Column("incident_id", sa.Integer, sa.ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("incident_id", sa.Integer),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("created_at", Millis, nullable=False),
        sa.Column("is_read", sa.Integer, nullable=False, server_default=sa.text("0")),
        **AUTO,
    )
    op.create_index("idx_notif_user", "notifications", ["user_id", "is_read"])

    op.create_table(
        "scheduled",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("net", sa.Text, nullable=False),
        sa.Column("gov", sa.Text, nullable=False),
        sa.Column("place", sa.Text, nullable=False),
        sa.Column("starts_at", Millis, nullable=False),
        sa.Column("ends_at", Millis, nullable=False),
        sa.Column("why", sa.Text, nullable=False),
        sa.Column("lat", Coord, nullable=False),
        sa.Column("lng", Coord, nullable=False),
        sa.Column("created_at", Millis, nullable=False),
        sa.CheckConstraint("net IN ('elec','water')", name="ck_scheduled_net"),
        **AUTO,
    )

    op.create_table(
        "audit",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("ts", Millis, nullable=False),
        sa.Column("username", sa.Text, nullable=False),
        sa.Column("action", sa.Text, nullable=False),
        sa.Column("target", sa.Text),
        sa.Column("detail", sa.Text),
        **AUTO,
    )


def downgrade() -> None:
    for t in ("audit", "scheduled", "notifications", "reporters", "users", "incidents"):
        op.drop_table(t)
