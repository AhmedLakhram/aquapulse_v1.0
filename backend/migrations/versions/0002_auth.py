"""Authentification renforcée : vérification d'e-mail, double authentification, jetons de renouvellement.

Révision : 0002
Précédente : 0001
Les comptes qui existaient avant cette révision sont marqués « e-mail vérifié » : ils étaient déjà
utilisés (et validés par l'administrateur pour les agents) avant que la vérification n'existe.
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

Millis = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
AUTO = {"sqlite_autoincrement": True}


def upgrade() -> None:
    # ALTER TABLE … ADD COLUMN simple (pas de mode « batch ») : sous SQLite, le mode batch recrée la table
    # users et la cascade des clés étrangères effacerait les signalements (reporters) et notifications.
    op.add_column("users", sa.Column("email_verified", sa.Integer, nullable=False, server_default=sa.text("0")))
    op.add_column("users", sa.Column("mfa_secret", sa.Text))
    op.add_column("users", sa.Column("mfa_enabled", sa.Integer, nullable=False, server_default=sa.text("0")))
    op.execute("UPDATE users SET email_verified = 1")

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.Text, nullable=False, unique=True),
        sa.Column("family", sa.Text, nullable=False),
        sa.Column("created_at", Millis, nullable=False),
        sa.Column("expires_at", Millis, nullable=False),
        sa.Column("revoked_at", Millis),
        **AUTO,
    )
    op.create_index("idx_refresh_user", "refresh_tokens", ["user_id"])
    op.create_index("idx_refresh_family", "refresh_tokens", ["family"])

    op.create_table(
        "auth_tokens",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("purpose", sa.Text, nullable=False),
        sa.Column("token_hash", sa.Text, nullable=False, unique=True),
        sa.Column("created_at", Millis, nullable=False),
        sa.Column("expires_at", Millis, nullable=False),
        sa.Column("used_at", Millis),
        sa.CheckConstraint("purpose IN ('verify_email','reset_password')", name="ck_auth_tokens_purpose"),
        **AUTO,
    )
    op.create_index("idx_auth_tokens_user", "auth_tokens", ["user_id", "purpose"])


def downgrade() -> None:
    op.drop_table("auth_tokens")
    op.drop_table("refresh_tokens")
    for col in ("mfa_enabled", "mfa_secret", "email_verified"):      # SQLite ≥ 3.35 : DROP COLUMN natif
        op.drop_column("users", col)
