"""Cycle de vie des incidents : état codé + historique des changements.

Révision : 0003
Précédente : 0002
- incidents.state : code de l'état (reported, verifying, accepted, assigned, in_progress, resolved,
  rejected ; forecast pour les prévisions IA). Calculé à partir du libellé libre `status` de la v0.3,
  qui est conservé tel quel (aucune ligne supprimée, aucun libellé réécrit).
- incident_events : historique (avant / après, auteur, date, note). Les incidents antérieurs n'ont pas
  d'historique reconstitué : on n'invente pas d'événements.
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

Millis = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

# Copie figée de app.workflow.LEGACY_LABELS au moment de cette révision
_LEGACY = {
    "Signalé": "reported",
    "En attente de vérification": "reported",
    "En cours d'analyse": "verifying",
    "Planifié": "accepted",
    "Équipe en route": "assigned",
    "En cours d'intervention": "in_progress",
    "Résolu": "resolved",
    "Prévision expérimentale": "forecast",
}


def upgrade() -> None:
    op.add_column("incidents", sa.Column("state", sa.Text, nullable=False, server_default=sa.text("'reported'")))
    incidents = sa.table("incidents", sa.column("state"), sa.column("status"), sa.column("src"))
    # libellés inconnus : officiel → en cours, citoyen → signalé ; prévisions IA → forecast
    op.execute(incidents.update().where(incidents.c.src.in_(["official", "confirmed"])).values(state="in_progress"))
    for label, code in _LEGACY.items():
        op.execute(incidents.update().where(incidents.c.status == label).values(state=code))
    op.execute(incidents.update().where(incidents.c.src == "ai").values(state="forecast"))
    op.create_index("idx_inc_state", "incidents", ["state"])

    op.create_table(
        "incident_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("incident_id", sa.Integer, sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("at", Millis, nullable=False),
        sa.Column("actor_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("actor_role", sa.Text),
        sa.Column("actor_label", sa.Text),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("from_state", sa.Text),
        sa.Column("to_state", sa.Text),
        sa.Column("changes", sa.Text),
        sa.Column("note", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.CheckConstraint("kind IN ('created','state','update','confirm')", name="ck_incident_events_kind"),
        sqlite_autoincrement=True,
    )
    op.create_index("idx_events_incident", "incident_events", ["incident_id", "at"])


def downgrade() -> None:
    op.drop_table("incident_events")
    op.drop_index("idx_inc_state", "incidents")
    op.drop_column("incidents", "state")
