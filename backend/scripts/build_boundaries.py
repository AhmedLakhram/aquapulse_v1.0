"""Prépare les limites administratives de la Tunisie à partir de geoBoundaries (gbOpen, TUN).

Source : https://www.geoboundaries.org (API gbOpen/TUN/ADM1 et ADM2), géométries « simplifiées ».
Données d'origine : OpenStreetMap (Wambacher), licence ODbL 1.0 — © les contributeurs d'OpenStreetMap.

Usage (depuis backend/) :
    python scripts/build_boundaries.py <dossier contenant les fichiers téléchargés>
Fichiers attendus dans ce dossier :
    meta_ADM1.json, meta_ADM2.json            (réponses de l'API geoBoundaries)
    TUN_ADM1_simplified.geojson, TUN_ADM2_simplified.geojson
Produit : app/data/boundaries/tunisia_adm.json

Traitements (aucune donnée inventée) :
- noms des gouvernorats ramenés à l'orthographe utilisée par l'application (« El Kef » → « Le Kef ») ;
- noms des délégations gardés tels que fournis par la source (souvent en arabe) ;
- chaque délégation est rattachée au gouvernorat qui contient le plus de ses sommets
  (la source ne donne pas ce lien) ;
- coordonnées arrondies à 5 décimales (≈ 1 m), largement sous la précision des géométries simplifiées.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import geo  # noqa: E402

OUT = ROOT / "app" / "data" / "boundaries" / "tunisia_adm.json"
GOV_NAMES = {"El Kef": "Le Kef"}


def _round(geometry: dict) -> dict:
    def r(c):
        return [round(c[0], 5), round(c[1], 5)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return {"type": geometry["type"], "coordinates": r(geometry["coordinates"])}


def _vertices(geometry: dict):
    polys = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    for rings in polys:
        yield from rings[0]


def main(src: Path) -> None:
    meta = {lvl: json.loads((src / f"meta_{lvl}.json").read_text(encoding="utf-8")) for lvl in ("ADM1", "ADM2")}
    adm1 = json.loads((src / "TUN_ADM1_simplified.geojson").read_text(encoding="utf-8"))["features"]
    adm2 = json.loads((src / "TUN_ADM2_simplified.geojson").read_text(encoding="utf-8"))["features"]

    features = []
    govs = []
    for f in adm1:
        name = GOV_NAMES.get(f["properties"]["shapeName"], f["properties"]["shapeName"])
        if name not in geo.GOV:
            raise SystemExit(f"Gouvernorat inconnu de l'application : {name}")
        g = _round(f["geometry"])
        govs.append((name, g, geo.bbox(g)))
        features.append({"level": 1, "name": name, "gov": name, "iso": f["properties"].get("shapeISO") or None,
                         "shape_id": f["properties"]["shapeID"], "bbox": geo.bbox(g), "geometry": g})
    if sorted(n for n, _, _ in govs) != sorted(geo.GOV):
        raise SystemExit("La source ne contient pas exactement les 24 gouvernorats")

    unassigned = []
    for f in adm2:
        g = _round(f["geometry"])
        votes = Counter()
        for lng, lat in _vertices(g):
            for name, gg, (x0, y0, x1, y1) in govs:
                if x0 <= lng <= x1 and y0 <= lat <= y1 and geo.point_in_geometry(lat, lng, gg):
                    votes[name] += 1
                    break
        if not votes:
            unassigned.append(f["properties"]["shapeName"])
            continue
        features.append({"level": 2, "name": f["properties"]["shapeName"].strip(), "gov": votes.most_common(1)[0][0],
                         "iso": None, "shape_id": f["properties"]["shapeID"], "bbox": geo.bbox(g), "geometry": g})
    if unassigned:
        raise SystemExit(f"Délégations sans gouvernorat : {unassigned}")

    out = {
        "source": {
            "name": "geoBoundaries (gbOpen) — Tunisie, niveaux ADM1 et ADM2, géométries simplifiées",
            "url": "https://www.geoboundaries.org",
            "boundary_ids": {k: m["boundaryID"] for k, m in meta.items()},
            "original_source": meta["ADM1"]["boundarySource"],
            "license": meta["ADM1"]["boundaryLicense"],
            "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
            "attribution": "© les contributeurs d'OpenStreetMap (ODbL) — limites via geoBoundaries",
            "year_represented": meta["ADM1"]["boundaryYearRepresented"],
            "source_updated": meta["ADM1"]["sourceDataUpdateDate"],
            "build_date": meta["ADM1"]["buildDate"],
            "download": {k: m["simplifiedGeometryGeoJSON"] for k, m in meta.items()},
        },
        "features": features,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    per_gov = Counter(f["gov"] for f in features if f["level"] == 2)
    print(f"{OUT.name} : {len(govs)} gouvernorats, {len(features) - len(govs)} délégations, "
          f"{OUT.stat().st_size // 1024} Ko")
    print("Délégations par gouvernorat :", dict(sorted(per_gov.items())))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
