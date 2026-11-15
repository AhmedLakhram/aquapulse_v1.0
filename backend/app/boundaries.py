"""Limites administratives réelles : gouvernorats et délégations (source geoBoundaries / OpenStreetMap).

- Données : app/data/boundaries/tunisia_adm.json, produit par scripts/build_boundaries.py (source,
  licence ODbL et attribution dans le fichier lui-même et dans app/data/boundaries/SOURCE.md).
- Chargées dans la table admin_areas au démarrage si elle est vide (AQUAPULSE_BOUNDARIES=0 pour ne pas le faire).
- locate(lat, lng) : sous PostgreSQL, requête PostGIS (ST_Covers sur l'index GiST) ; sous SQLite,
  même calcul en Python sur les mêmes polygones. Hors de tout polygone (en mer, bord de côte simplifié) :
  gouvernorat le plus proche, délégation inconnue — le résultat le dit (`exact: false`).
"""
import json
import os
from functools import lru_cache
from pathlib import Path

from . import geo

DATA = Path(__file__).resolve().parent / "data" / "boundaries" / "tunisia_adm.json"


@lru_cache(maxsize=1)
def dataset() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def attribution() -> dict:
    s = dataset()["source"]
    return {k: s[k] for k in ("name", "url", "original_source", "license", "license_url", "attribution",
                              "year_represented")}


def enabled() -> bool:
    return os.environ.get("AQUAPULSE_BOUNDARIES", "1") != "0" and DATA.exists()


def load(c) -> int:
    """Remplit admin_areas si elle est vide, puis calcule la délégation des incidents qui n'en ont pas."""
    if c.execute("SELECT COUNT(*) FROM admin_areas").scalar():
        return 0
    n = 0
    for f in dataset()["features"]:
        x0, y0, x1, y1 = f["bbox"]
        c.execute(
            """INSERT INTO admin_areas(level,name,gov,iso,shape_id,min_lng,min_lat,max_lng,max_lat,geojson)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (f["level"], f["name"], f["gov"], f["iso"], f["shape_id"], x0, y0, x1, y1,
             json.dumps(f["geometry"], separators=(",", ":"))))
        n += 1
    backfill_delegations(c)
    return n


def backfill_delegations(c) -> int:
    """Délégation des incidents existants, déduite de leur position (donnée calculée, pas inventée)."""
    rows = c.execute("SELECT id, lat, lng FROM incidents WHERE delegation IS NULL AND src != 'ai'").fetchall()
    n = 0
    for r in rows:
        loc = locate(r["lat"], r["lng"], c)
        if loc["delegation"]:
            c.execute("UPDATE incidents SET delegation=? WHERE id=?", (loc["delegation"], r["id"]))
            n += 1
    return n


@lru_cache(maxsize=1)
def _index() -> list[tuple]:
    """Polygones en mémoire pour SQLite : (niveau, nom, gouvernorat, rectangle, géométrie)."""
    return [(f["level"], f["name"], f["gov"], f["bbox"], f["geometry"]) for f in dataset()["features"]]


def _locate_python(lat: float, lng: float) -> dict:
    gov = delegation = None
    for level, name, g, (x0, y0, x1, y1), geom in _index():
        if not (x0 <= lng <= x1 and y0 <= lat <= y1):
            continue
        if level == 1 and gov is None and geo.point_in_geometry(lat, lng, geom):
            gov = g
        elif level == 2 and delegation is None and geo.point_in_geometry(lat, lng, geom):
            delegation, dgov = name, g
            gov = gov or dgov
        if gov and delegation:
            break
    return {"gov": gov, "delegation": delegation}


def _locate_postgis(c, lat: float, lng: float) -> dict:
    rows = c.execute(
        """SELECT level, name, gov FROM admin_areas
           WHERE ST_Covers(geom, ST_SetSRID(ST_MakePoint(?, ?), 4326)::geography) ORDER BY level""",
        (lng, lat)).fetchall()
    gov = next((r["gov"] for r in rows if r["level"] == 1), None)
    dele = next((r for r in rows if r["level"] == 2), None)
    return {"gov": gov or (dele["gov"] if dele else None), "delegation": dele["name"] if dele else None}


def locate(lat: float, lng: float, c=None) -> dict:
    """{gov, delegation, exact} pour un point. exact=False : hors des polygones, gouvernorat le plus proche."""
    found = {"gov": None, "delegation": None}
    if enabled():
        if c is not None and c.dialect == "postgresql":
            found = _locate_postgis(c, lat, lng)
        else:
            found = _locate_python(lat, lng)
    if found["gov"]:
        return {**found, "exact": True}
    return {"gov": geo.nearest_gov(lat, lng), "delegation": None, "exact": False}


def feature_collection(level: int, gov: str | None = None) -> dict:
    feats = [f for f in dataset()["features"] if f["level"] == level and (gov is None or f["gov"] == gov)]
    return {
        "type": "FeatureCollection",
        "attribution": attribution(),
        "features": [{"type": "Feature", "properties": {"name": f["name"], "gov": f["gov"], "level": f["level"]},
                      "geometry": f["geometry"]} for f in feats],
    }


def near_incidents_sql(c) -> bool:
    """Vrai si la base sait chercher les incidents proches avec PostGIS (ST_DWithin sur incidents.geog)."""
    return c.dialect == "postgresql"

