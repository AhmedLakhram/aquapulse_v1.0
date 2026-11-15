"""Limites administratives réelles (geoBoundaries) et géographie PostGIS des incidents.

Révision : 0007
Précédente : 0006
- admin_areas : 24 gouvernorats (niveau 1) et 264 délégations (niveau 2), géométrie GeoJSON + rectangle
  englobant. Contenu chargé au démarrage depuis app/data/boundaries/tunisia_adm.json (app/boundaries.py).
- incidents.delegation : délégation où se trouve l'incident (calculée à partir de sa position).
- Sous PostgreSQL seulement (PostGIS) :
  - admin_areas.geom : geography(MultiPolygon) CALCULÉE à partir du GeoJSON, index GiST ;
  - incidents.geog : geography(Point) CALCULÉE à partir de lat/lng, index GiST
    (jamais à mettre à jour à la main : PostgreSQL la recalcule à chaque écriture).
  Sous SQLite, les mêmes calculs sont faits en Python (app/geo.py).
"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_areas",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("level", sa.Integer, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("gov", sa.Text, nullable=False),
        sa.Column("iso", sa.Text),
        sa.Column("shape_id", sa.Text, nullable=False, unique=True),
        sa.Column("min_lng", sa.Float, nullable=False),
        sa.Column("min_lat", sa.Float, nullable=False),
        sa.Column("max_lng", sa.Float, nullable=False),
        sa.Column("max_lat", sa.Float, nullable=False),
        sa.Column("geojson", sa.Text, nullable=False),
        sa.CheckConstraint("level IN (1, 2)", name="ck_admin_areas_level"),
        sqlite_autoincrement=True,
    )
    op.create_index("idx_admin_areas_level", "admin_areas", ["level", "gov"])
    op.add_column("incidents", sa.Column("delegation", sa.Text))

    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        op.execute("""ALTER TABLE admin_areas ADD COLUMN geom geography(MultiPolygon, 4326)
                      GENERATED ALWAYS AS (ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(geojson), 4326))::geography) STORED""")
        op.execute("CREATE INDEX idx_admin_areas_geom ON admin_areas USING GIST (geom)")
        op.execute("""ALTER TABLE incidents ADD COLUMN geog geography(Point, 4326)
                      GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography) STORED""")
        op.execute("CREATE INDEX idx_incidents_geog ON incidents USING GIST (geog)")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE incidents DROP COLUMN IF EXISTS geog")
    op.drop_column("incidents", "delegation")
    op.drop_table("admin_areas")
