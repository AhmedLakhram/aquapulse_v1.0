"""Phase 3, étape 5 — limites administratives geoBoundaries et PostGIS."""
import shutil
import sqlite3
from pathlib import Path

import pytest

from app import boundaries, db, geo

REAL_V03_DB = Path(__file__).resolve().parents[1] / "aquapulse_v2.db"


def test_dataset_has_the_24_governorates_and_264_delegations_with_licence():
    feats = boundaries.dataset()["features"]
    assert sorted(f["name"] for f in feats if f["level"] == 1) == sorted(geo.GOV)
    dels = [f for f in feats if f["level"] == 2]
    assert len(dels) == 264 and all(f["gov"] in geo.GOV for f in dels)
    src = boundaries.attribution()
    assert "ODbL" in src["license"] or "Open Database License" in src["license"]
    assert "OpenStreetMap" in src["attribution"] and src["url"] == "https://www.geoboundaries.org"


def test_each_governorate_reference_point_is_inside_its_polygon():
    for g, (lat, lng) in geo.GOV.items():
        assert boundaries.locate(lat, lng) == {"gov": g, "delegation": boundaries.locate(lat, lng)["delegation"], "exact": True}


def test_point_in_polygon_with_hole():
    square = {"type": "Polygon", "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]],
                                                  [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]]}
    assert geo.point_in_geometry(2, 2, square) and not geo.point_in_geometry(5, 5, square)
    assert not geo.point_in_geometry(11, 5, square)


def test_point_at_sea_falls_back_to_nearest_governorate():
    r = boundaries.locate(37.5, 11.5)
    assert r["exact"] is False and r["delegation"] is None and r["gov"] in geo.GOV


def test_locate_and_boundaries_api(client):
    r = client.get("/api/locate", params={"lat": 34.7406, "lng": 10.7603}).json()
    assert r["gov"] == "Sfax" and r["exact"] and r["delegation"]
    assert client.get("/api/locate", params={"lat": 48.8, "lng": 2.3}).status_code == 422
    fc = client.get("/api/boundaries")
    assert fc.status_code == 200 and "max-age" in fc.headers["cache-control"]
    body = fc.json()
    assert body["type"] == "FeatureCollection" and len(body["features"]) == 24
    assert "OpenStreetMap" in body["attribution"]["attribution"]
    tunis = client.get("/api/boundaries", params={"level": 2, "gov": "Tunis"}).json()["features"]
    assert tunis and all(f["properties"]["gov"] == "Tunis" for f in tunis)
    assert client.get("/api/boundaries", params={"gov": "Paris"}).status_code == 422


def test_citizen_report_gets_governorate_and_delegation_from_polygons(client, citizen, steg):
    r = client.post("/api/reports", json={"type": "elec", "description": "", "lat": 36.8065, "lng": 10.1815},
                    headers=citizen["headers"]).json()["incident"]
    expected = boundaries.locate(36.8065, 10.1815)
    assert r["gov"] == "Tunis" and r["delegation"] == expected["delegation"]
    agent_view = next(i for i in client.get("/api/agent/incidents", headers=steg["headers"]).json() if i["id"] == r["id"])
    assert agent_view["delegation"] == expected["delegation"]


def test_agent_cannot_declare_another_governorate(client, steg, admin):
    from conftest import new_agent
    body = {"net": "elec", "kind": "Coupure", "gov": "Tunis", "place": "Centre", "lat": 34.7406, "lng": 10.7603}
    r = client.post("/api/incidents", json=body, headers=steg["headers"])
    assert r.status_code == 422 and r.json()["detail"]["code"] == "gov_mismatch" and r.json()["detail"]["gov"] == "Sfax"
    # agent limité à Tunis : ne peut pas publier à Sfax en déclarant « Tunis »
    tunis_agent = new_agent(client, admin, "steg", govs=["Tunis"])
    assert client.post("/api/incidents", json=body, headers=tunis_agent["headers"]).status_code == 422
    ok = client.post("/api/incidents", json=dict(body, gov="Sfax"), headers=steg["headers"])
    assert ok.status_code == 201 and ok.json()["delegation"]


def test_postgis_columns_are_computed_by_the_database(client, citizen):
    with db.conn() as c:
        if c.dialect != "postgresql":
            pytest.skip("colonnes PostGIS : PostgreSQL seulement")
    inc = client.post("/api/reports", json={"type": "water", "description": "", "lat": 35.8256, "lng": 10.6369},
                      headers=citizen["headers"]).json()["incident"]
    with db.conn() as c:
        assert c.execute("SELECT ST_Y(geog::geometry) FROM incidents WHERE id=?", (inc["id"],)).scalar() == pytest.approx(35.8256)
        assert c.execute("SELECT COUNT(*) FROM admin_areas WHERE geom IS NOT NULL").scalar() == 288
        idx = {r["indexname"] for r in c.execute("SELECT indexname FROM pg_indexes WHERE tablename IN ('incidents','admin_areas')")}
        assert {"idx_incidents_geog", "idx_admin_areas_geom"} <= idx
        # même réponse que le calcul en Python sur les mêmes polygones
        assert boundaries.locate(35.8256, 10.6369, c) == boundaries.locate(35.8256, 10.6369)


@pytest.mark.skipif(not REAL_V03_DB.exists(), reason="aquapulse_v2.db absent (non versionnée)")
def test_existing_incidents_get_their_delegation(tmp_path, monkeypatch):
    """Sur une COPIE de aquapulse_v2.db : la délégation est calculée à partir de la position ; les
    prévisions IA (qui ne sont pas des incidents) n'en reçoivent pas."""
    copy = tmp_path / "copie_v2.db"
    shutil.copyfile(REAL_V03_DB, copy)
    monkeypatch.setattr(db, "DATABASE_URL", None)
    monkeypatch.setattr(db, "DB_PATH", str(copy))
    monkeypatch.setenv("AQUAPULSE_SEED", "0")
    db.init_db()
    with db.conn() as c:
        rows = c.execute("SELECT src, lat, lng, delegation FROM incidents").fetchall()
        assert c.execute("SELECT COUNT(*) FROM admin_areas").scalar() == 288
    assert all(r["delegation"] is None for r in rows if r["src"] == "ai")
    for r in rows:
        if r["src"] != "ai":
            assert r["delegation"] == boundaries.locate(r["lat"], r["lng"])["delegation"]
    src = sqlite3.connect(f"file:{REAL_V03_DB}?mode=ro", uri=True)
    assert src.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == len(rows)
    src.close()
