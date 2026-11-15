"""Tables d'AquaPulse décrites avec SQLAlchemy 2.

Ce fichier est la référence du schéma. Les migrations Alembic (`backend/migrations/versions/`)
le suivent révision par révision :
- 0001 : exactement les 6 tables de la v0.3 (mêmes noms, colonnes, contraintes, index) ;
- 0002 : authentification renforcée (vérification d'e-mail, MFA, jetons de renouvellement) ;
- 0003 : cycle de vie des incidents (incidents.state, incident_events) ;
- 0004 : opérations (teams, interventions, comments, incidents.eta_at) ;
- 0005 : pièces jointes (attachments) ;
- 0006 : limiteur de débit partagé (rate_hits) ;
- 0007 : limites administratives (admin_areas), incidents.delegation ; sous PostgreSQL, colonnes
  géographiques calculées (voir POSTGRES_ONLY) ;
- 0008 : bêta privée Android (beta_testers, app_releases, app_downloads, app_feedback).

Types :
- horodatages en millisecondes → BIGINT sous PostgreSQL (dépasse 32 bits), INTEGER sous SQLite ;
- latitude / longitude → DOUBLE PRECISION sous PostgreSQL, REAL sous SQLite (identique à la v0.3).
"""
from sqlalchemy import (REAL, BigInteger, CheckConstraint, Column, Float, ForeignKey, Index, Integer,
                        MetaData, Table, Text, UniqueConstraint, text)

metadata = MetaData()

# INTEGER sous SQLite (alias de rowid, comme en v0.3), BIGINT ailleurs
Millis = BigInteger().with_variant(Integer(), "sqlite")
Coord = Float().with_variant(REAL(), "sqlite")

incidents = Table(
    "incidents", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("net", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("src", Text, nullable=False),
    Column("gov", Text, nullable=False),
    Column("place", Text, nullable=False),
    Column("lat", Coord, nullable=False),
    Column("lng", Coord, nullable=False),
    Column("level", Text, nullable=False),
    Column("users", Integer, nullable=False, server_default=text("0")),
    Column("eta", Text, nullable=False, server_default=text("'Non estimé'")),
    Column("status", Text, nullable=False),
    Column("description", Text, nullable=False, server_default=text("''")),
    Column("agent", Text),
    Column("prob", Integer),
    Column("created_at", Millis, nullable=False),
    Column("updated_at", Millis, nullable=False),
    Column("state", Text, nullable=False, server_default=text("'reported'")),    # 0003 : voir app/workflow.py
    Column("eta_at", Millis),                                                    # 0004 : date prévue de fin
    Column("delegation", Text),                                                  # 0007 : calculée depuis la position
    CheckConstraint("net IN ('elec','water')", name="ck_incidents_net"),
    CheckConstraint("src IN ('official','confirmed','citizen','ai')", name="ck_incidents_src"),
    CheckConstraint("level IN ('low','mid','high')", name="ck_incidents_level"),
    sqlite_autoincrement=True,
)
Index("idx_inc_lookup", incidents.c.src, incidents.c.net, incidents.c.created_at)
Index("idx_inc_state", incidents.c.state)

users = Table(
    "users", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("email", Text, nullable=False, unique=True),
    Column("name", Text, nullable=False),
    Column("pw_hash", Text, nullable=False),
    Column("salt", Text, nullable=False),
    Column("role", Text, nullable=False),
    Column("matricule", Text),
    Column("status", Text, nullable=False),
    Column("govs", Text, nullable=False, server_default=text("''")),
    Column("created_at", Millis, nullable=False),
    Column("reviewed_by", Text),
    Column("reviewed_at", Millis),
    Column("review_note", Text),
    # --- révision 0002 ---
    Column("email_verified", Integer, nullable=False, server_default=text("0")),
    Column("mfa_secret", Text),
    Column("mfa_enabled", Integer, nullable=False, server_default=text("0")),
    CheckConstraint("role IN ('citizen','steg','sonede','admin')", name="ck_users_role"),
    CheckConstraint("status IN ('active','pending','rejected','suspended')", name="ck_users_status"),
    sqlite_autoincrement=True,
)
_MATRICULE_WHERE = text("matricule IS NOT NULL AND status != 'rejected'")
Index("idx_users_matricule", users.c.role, users.c.matricule, unique=True,
      sqlite_where=_MATRICULE_WHERE, postgresql_where=_MATRICULE_WHERE)

reporters = Table(
    "reporters", metadata,
    Column("incident_id", Integer, ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)

notifications = Table(
    "notifications", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("incident_id", Integer),
    Column("message", Text, nullable=False),
    Column("created_at", Millis, nullable=False),
    Column("is_read", Integer, nullable=False, server_default=text("0")),
    sqlite_autoincrement=True,
)
Index("idx_notif_user", notifications.c.user_id, notifications.c.is_read)

scheduled = Table(
    "scheduled", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("net", Text, nullable=False),
    Column("gov", Text, nullable=False),
    Column("place", Text, nullable=False),
    Column("starts_at", Millis, nullable=False),
    Column("ends_at", Millis, nullable=False),
    Column("why", Text, nullable=False),
    Column("lat", Coord, nullable=False),
    Column("lng", Coord, nullable=False),
    Column("created_at", Millis, nullable=False),
    CheckConstraint("net IN ('elec','water')", name="ck_scheduled_net"),
    sqlite_autoincrement=True,
)

audit = Table(
    "audit", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ts", Millis, nullable=False),
    Column("username", Text, nullable=False),
    Column("action", Text, nullable=False),
    Column("target", Text),
    Column("detail", Text),
    sqlite_autoincrement=True,
)

# ---------- Révision 0002 : authentification ----------
refresh_tokens = Table(
    "refresh_tokens", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("token_hash", Text, nullable=False, unique=True),     # SHA-256 : le jeton lui-même n'est jamais stocké
    Column("family", Text, nullable=False),                      # chaîne de rotations issue d'une même connexion
    Column("created_at", Millis, nullable=False),
    Column("expires_at", Millis, nullable=False),
    Column("revoked_at", Millis),
    sqlite_autoincrement=True,
)
Index("idx_refresh_user", refresh_tokens.c.user_id)
Index("idx_refresh_family", refresh_tokens.c.family)

auth_tokens = Table(
    "auth_tokens", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("purpose", Text, nullable=False),
    Column("token_hash", Text, nullable=False, unique=True),
    Column("created_at", Millis, nullable=False),
    Column("expires_at", Millis, nullable=False),
    Column("used_at", Millis),
    CheckConstraint("purpose IN ('verify_email','reset_password')", name="ck_auth_tokens_purpose"),
    sqlite_autoincrement=True,
)
Index("idx_auth_tokens_user", auth_tokens.c.user_id, auth_tokens.c.purpose)

# ---------- Révision 0003 : historique des incidents ----------
incident_events = Table(
    "incident_events", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("incident_id", Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
    Column("at", Millis, nullable=False),
    Column("actor_id", Integer, ForeignKey("users.id", ondelete="SET NULL")),
    Column("actor_role", Text),
    Column("actor_label", Text),
    Column("kind", Text, nullable=False),          # created | state | update | confirm
    Column("from_state", Text),
    Column("to_state", Text),
    Column("changes", Text),                       # JSON {champ: [avant, après]}
    Column("note", Text, nullable=False, server_default=text("''")),
    CheckConstraint("kind IN ('created','state','update','confirm')", name="ck_incident_events_kind"),
    sqlite_autoincrement=True,
)
Index("idx_events_incident", incident_events.c.incident_id, incident_events.c.at)

# ---------- Révision 0004 : équipes, interventions, commentaires ----------
teams = Table(
    "teams", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("org", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("gov", Text),
    Column("active", Integer, nullable=False, server_default=text("1")),
    Column("created_at", Millis, nullable=False),
    CheckConstraint("org IN ('steg','sonede')", name="ck_teams_org"),
    UniqueConstraint("org", "name", name="uq_teams_org_name"),
    sqlite_autoincrement=True,
)

interventions = Table(
    "interventions", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("incident_id", Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
    Column("team_id", Integer, ForeignKey("teams.id", ondelete="SET NULL")),
    Column("lead_id", Integer, ForeignKey("users.id", ondelete="SET NULL")),      # agent responsable
    Column("status", Text, nullable=False, server_default=text("'planned'")),
    Column("description", Text, nullable=False, server_default=text("''")),
    Column("eta_at", Millis),
    Column("started_at", Millis),
    Column("ended_at", Millis),
    Column("report", Text),                                                      # compte rendu de résolution
    Column("created_by", Integer, ForeignKey("users.id", ondelete="SET NULL")),
    Column("created_at", Millis, nullable=False),
    Column("updated_at", Millis, nullable=False),
    CheckConstraint("status IN ('planned','in_progress','done','cancelled')", name="ck_interventions_status"),
    sqlite_autoincrement=True,
)
Index("idx_interventions_incident", interventions.c.incident_id)

comments = Table(
    "comments", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("incident_id", Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
    Column("author_id", Integer, ForeignKey("users.id", ondelete="SET NULL")),
    Column("author_role", Text, nullable=False),
    Column("author_label", Text, nullable=False),
    Column("body", Text, nullable=False),
    Column("internal", Integer, nullable=False, server_default=text("1")),        # 1 : agents seulement
    Column("created_at", Millis, nullable=False),
    sqlite_autoincrement=True,
)
Index("idx_comments_incident", comments.c.incident_id, comments.c.created_at)

# ---------- Révision 0005 : pièces jointes ----------
attachments = Table(
    "attachments", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("incident_id", Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
    Column("uploader_id", Integer, ForeignKey("users.id", ondelete="SET NULL")),
    Column("uploader_role", Text, nullable=False),
    Column("storage_key", Text, nullable=False, unique=True),     # fichier dans app/storage.py
    Column("mime", Text, nullable=False),
    Column("size", Integer, nullable=False),
    Column("width", Integer),
    Column("height", Integer),
    Column("sha256", Text, nullable=False),
    Column("visibility", Text, nullable=False, server_default=text("'agents'")),
    Column("caption", Text, nullable=False, server_default=text("''")),
    Column("created_at", Millis, nullable=False),
    CheckConstraint("visibility IN ('agents','reporters')", name="ck_attachments_visibility"),
    sqlite_autoincrement=True,
)
Index("idx_attachments_incident", attachments.c.incident_id)

# ---------- Révision 0006 : limiteur de débit partagé ----------
rate_hits = Table(
    "rate_hits", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("bucket", Text, nullable=False),
    Column("at", Millis, nullable=False),
    sqlite_autoincrement=True,
)
Index("idx_rate_hits_bucket", rate_hits.c.bucket, rate_hits.c.at)

# ---------- Révision 0007 : limites administratives (geoBoundaries) ----------
admin_areas = Table(
    "admin_areas", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("level", Integer, nullable=False),                    # 1 : gouvernorat, 2 : délégation
    Column("name", Text, nullable=False),
    Column("gov", Text, nullable=False),
    Column("iso", Text),
    Column("shape_id", Text, nullable=False, unique=True),
    Column("min_lng", Float, nullable=False),
    Column("min_lat", Float, nullable=False),
    Column("max_lng", Float, nullable=False),
    Column("max_lat", Float, nullable=False),
    Column("geojson", Text, nullable=False),
    CheckConstraint("level IN (1, 2)", name="ck_admin_areas_level"),
    sqlite_autoincrement=True,
)
Index("idx_admin_areas_level", admin_areas.c.level, admin_areas.c.gov)

# ---------- Révision 0008 : bêta privée Android ----------
beta_testers = Table(
    "beta_testers", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
    Column("status", Text, nullable=False),                       # requested | active | revoked
    Column("note", Text, nullable=False, server_default=text("''")),
    Column("requested_at", Millis),
    Column("reviewed_by", Text),
    Column("reviewed_at", Millis),
    Column("created_at", Millis, nullable=False),
    CheckConstraint("status IN ('requested','active','revoked')", name="ck_beta_testers_status"),
    sqlite_autoincrement=True,
)

app_releases = Table(
    "app_releases", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("platform", Text, nullable=False, server_default=text("'android'")),
    Column("version_name", Text, nullable=False),
    Column("version_code", Integer, nullable=False),
    Column("storage_key", Text, nullable=False, unique=True),
    Column("size", BigInteger, nullable=False),
    Column("sha256", Text, nullable=False),                       # empreinte publiée sur /mobile-app
    Column("notes", Text, nullable=False, server_default=text("''")),
    Column("published", Integer, nullable=False, server_default=text("0")),
    Column("created_by", Text, nullable=False),
    Column("created_at", Millis, nullable=False),
    Column("published_at", Millis),
    CheckConstraint("platform IN ('android')", name="ck_app_releases_platform"),
    UniqueConstraint("platform", "version_code", name="uq_app_releases_code"),
    sqlite_autoincrement=True,
)

app_downloads = Table(
    "app_downloads", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("release_id", Integer, ForeignKey("app_releases.id", ondelete="CASCADE"), nullable=False),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="SET NULL")),
    Column("at", Millis, nullable=False),
    Column("ip_hash", Text),
    sqlite_autoincrement=True,
)
Index("idx_app_downloads_release", app_downloads.c.release_id)

app_feedback = Table(
    "app_feedback", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("release_id", Integer, ForeignKey("app_releases.id", ondelete="SET NULL")),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="SET NULL")),
    Column("rating", Integer),
    Column("message", Text, nullable=False),
    Column("device", Text, nullable=False, server_default=text("''")),
    Column("status", Text, nullable=False, server_default=text("'new'")),
    Column("created_at", Millis, nullable=False),
    CheckConstraint("rating IS NULL OR rating BETWEEN 1 AND 5", name="ck_app_feedback_rating"),
    CheckConstraint("status IN ('new','read','closed')", name="ck_app_feedback_status"),
    sqlite_autoincrement=True,
)

# Colonnes PostGIS calculées par PostgreSQL (GENERATED … STORED, index GiST), absentes sous SQLite.
# Créées par la révision 0007 ; jamais écrites par l'application.
POSTGRES_ONLY = {"incidents": {"geog"}, "admin_areas": {"geom"}}

# Colonnes de la v0.3 (révision 0001) : sert à reconnaître une base AquaPulse existante
LEGACY_COLUMNS = {
    "incidents": ["id", "net", "kind", "src", "gov", "place", "lat", "lng", "level", "users", "eta", "status",
                  "description", "agent", "prob", "created_at", "updated_at"],
    "reporters": ["incident_id", "user_id"],
    "notifications": ["id", "user_id", "incident_id", "message", "created_at", "is_read"],
    "scheduled": ["id", "net", "gov", "place", "starts_at", "ends_at", "why", "lat", "lng", "created_at"],
    "users": ["id", "email", "name", "pw_hash", "salt", "role", "matricule", "status", "govs", "created_at",
              "reviewed_by", "reviewed_at", "review_note"],
    "audit": ["id", "ts", "username", "action", "target", "detail"],
}
# Ordre de copie qui respecte les clés étrangères
TABLE_ORDER = ["users", "incidents", "reporters", "notifications", "scheduled", "audit"]
