"""Outils géographiques : gouvernorats, distance, zone de la Tunisie."""
from math import asin, cos, radians, sin, sqrt

GOV = {
    "Tunis": (36.8065, 10.1815), "Ariana": (36.8625, 10.1956), "Ben Arous": (36.7531, 10.2189),
    "Manouba": (36.8101, 10.0863), "Nabeul": (36.4513, 10.7357), "Zaghouan": (36.4029, 10.1429),
    "Bizerte": (37.2744, 9.8739), "Béja": (36.7256, 9.1817), "Jendouba": (36.5011, 8.7802),
    "Le Kef": (36.1675, 8.7049), "Siliana": (36.085, 9.3708), "Sousse": (35.8256, 10.6369),
    "Monastir": (35.7643, 10.8113), "Mahdia": (35.5047, 11.0622), "Sfax": (34.7406, 10.7603),
    "Kairouan": (35.6781, 10.0963), "Kasserine": (35.1676, 8.8365), "Sidi Bouzid": (35.0382, 9.4849),
    "Gabès": (33.8815, 10.0982), "Médenine": (33.3549, 10.5055), "Tataouine": (32.9297, 10.4518),
    "Gafsa": (34.425, 8.7842), "Tozeur": (33.9197, 8.1335), "Kébili": (33.7044, 8.969),
}

# Rectangle englobant la Tunisie (contrôle grossier des coordonnées)
LAT_MIN, LAT_MAX = 30.0, 37.6
LNG_MIN, LNG_MAX = 7.5, 11.7


def haversine_m(lat1, lng1, lat2, lng2) -> float:
    r = 6371000.0
    p1, p2 = radians(lat1), radians(lat2)
    dphi, dl = p2 - p1, radians(lng2 - lng1)
    a = sin(dphi / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * r * asin(sqrt(a))


# Protection de la vie privée : un signalement citoyen part de la position du téléphone,
# souvent le domicile. Le public ne voit qu'une position arrondie sur une grille de 0,005°
# (≈ 550 m nord-sud, ≈ 450 m est-ouest en Tunisie). Les agents habilités voient la position exacte.
PUBLIC_GRID_DEG = 0.005


def blur(lat: float, lng: float, step: float = PUBLIC_GRID_DEG) -> tuple[float, float]:
    """Ramène un point au centre de sa case de grille : tous les signalements d'une même case
    affichent la même position, quelle que soit l'adresse exacte."""
    def snap(v: float) -> float:
        return round((v // step) * step + step / 2, 4)
    return snap(lat), snap(lng)


def nearest_gov(lat: float, lng: float) -> str:
    return min(GOV, key=lambda g: haversine_m(lat, lng, *GOV[g]))


# ---------- Polygones (limites administratives, phase 3) ----------
def _in_ring(x: float, y: float, ring) -> bool:
    """Lancer de rayon : (x, y) = (longitude, latitude) ; ring = [[lng, lat], …]."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def point_in_geometry(lat: float, lng: float, geometry: dict) -> bool:
    """Point dans un Polygon / MultiPolygon GeoJSON (trous compris)."""
    polys = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    for rings in polys:
        if rings and _in_ring(lng, lat, rings[0]) and not any(_in_ring(lng, lat, h) for h in rings[1:]):
            return True
    return False


def bbox(geometry: dict) -> tuple[float, float, float, float]:
    """(lng_min, lat_min, lng_max, lat_max)"""
    polys = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    xs = [p[0] for rings in polys for p in rings[0]]
    ys = [p[1] for rings in polys for p in rings[0]]
    return min(xs), min(ys), max(xs), max(ys)
