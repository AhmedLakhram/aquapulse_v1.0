"""Opérations : équipes, interventions, commentaires ; date prévue de fin des incidents.

Révision : 0004
Précédente : 0003
- teams : équipes d'intervention d'un organisme (STEG ou SONEDE), éventuellement rattachées à un gouvernorat ;
- interventions : agent responsable, équipe, description, date prévue de fin, début / fin réels,
  compte rendu ; une seule intervention ouverte par incident ;
- comments : commentaires sur un incident (internes aux agents ou visibles des citoyens concernés) ;
- incidents.eta_at : date prévue de fin (millisecondes), en plus du texte libre `eta` de la v0.3.
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

Millis = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
AUTO = {"sqlite_autoincrement": True}


def upgrade() -> None:
    op.add_column("incidents", sa.Column("eta_at", Millis))

    op.create_table(
        "teams",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("gov", sa.Text),
        sa.Column("active", sa.Integer, nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", Millis, nullable=False),
        sa.CheckConstraint("org IN ('steg','sonede')", name="ck_teams_org"),
        sa.UniqueConstraint("org", "name", name="uq_teams_org_name"),
        **AUTO,
    )

    op.create_table(
        "interventions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("incident_id", sa.Integer, sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("team_id", sa.Integer, sa.ForeignKey("teams.id", ondelete="SET NULL")),
        sa.Column("lead_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("status", sa.Text, nullable=False, server_default=sa.text("'planned'")),
        sa.Column("description", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("eta_at", Millis),
        sa.Column("started_at", Millis),
        sa.Column("ended_at", Millis),
        sa.Column("report", sa.Text),
        sa.Column("created_by", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", Millis, nullable=False),
        sa.Column("updated_at", Millis, nullable=False),
        sa.CheckConstraint("status IN ('planned','in_progress','done','cancelled')", name="ck_interventions_status"),
        **AUTO,
    )
    op.create_index("idx_interventions_incident", "interventions", ["incident_id"])

    op.create_table(
        "comments",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("incident_id", sa.Integer, sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("author_role", sa.Text, nullable=False),
        sa.Column("author_label", sa.Text, nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("internal", sa.Integer, nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", Millis, nullable=False),
        **AUTO,
    )
    op.create_index("idx_comments_incident", "comments", ["incident_id", "created_at"])


def downgrade() -> None:
    op.drop_table("comments")
    op.drop_table("interventions")
    op.drop_table("teams")
    op.drop_column("incidents", "eta_at")
