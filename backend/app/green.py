"""Green Impact (phase 7) : indicateurs calculés uniquement à partir de données réelles.

- Réseaux (eau, électricité) : incidents enregistrés sur la plateforme, leur résolution et la durée de
  réparation (de la création de l'incident à son passage à « Résolu » dans l'historique).
- Sobriété numérique : poids réel des pages (fichiers servis, avec et sans compression), taille réelle
  des photos stockées, mesures du serveur (`metrics.py`).

Ce qui n'est pas mesuré n'est pas estimé : volumes d'eau perdus ou évités (aucun débit mesuré),
consommation d'électricité (aucun compteur relié). Ces champs valent None, avec la raison.
"""
import gzip
import re
from pathlib import Path

from . import db

DAY_MS = 86_400_000
NOT_MEASURED_WATER = ("Non calculé : aucun débit ni volume n'est mesuré sur les fuites. Un chiffre en litres "
                      "serait une supposition, pas une mesure.")
NOT_MEASURED_ENERGY = ("Non calculé : aucun compteur ni relevé de consommation n'est relié à la plateforme.")


def _median(v: list[float]) -> float | None:
    if not v:
        return None
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _pct(v: list[float], p: float) -> float | None:
    if not v:
        return None
    s = sorted(v)
    return s[min(len(s) - 1, int(round(p * (len(s) - 1))))]


def network_impact(c, net: str, days: int, now: int | None = None) -> dict:
    """Indicateurs d'un réseau sur les `days` derniers jours (incidents réels, prévisions IA exclues)."""
    now = now or db.now_ms()
    since = now - days * DAY_MS
    rows = c.execute(
        """SELECT i.id, i.kind, i.gov, i.state, i.src, i.users, i.created_at,
                  (SELECT MIN(e.at) FROM incident_events e
                    WHERE e.incident_id=i.id AND e.kind='state' AND e.to_state='resolved') AS resolved_at
           FROM incidents i WHERE i.net=? AND i.src!='ai' AND i.created_at>=?""", (net, since)).fetchall()
    valid = [r for r in rows if r["state"] != "rejected"]
    resolved = [r for r in valid if r["state"] == "resolved"]
    hours = [(r["resolved_at"] - r["created_at"]) / 3_600_000 for r in resolved
             if r["resolved_at"] and r["resolved_at"] >= r["created_at"]]
    by_kind: dict[str, int] = {}
    for r in valid:
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
    by_gov: dict[str, dict] = {}
    for r in valid:
        g = by_gov.setdefault(r["gov"], {"gov": r["gov"], "total": 0, "resolved": 0, "open": 0})
        g["total"] += 1
        g["resolved" if r["state"] == "resolved" else "open"] += 1
    weeks = min(12, max(1, days // 7))
    series = []
    for w in range(weeks - 1, -1, -1):
        a, b = now - (w + 1) * 7 * DAY_MS, now - w * 7 * DAY_MS
        series.append({"start": a, "created": sum(a <= r["created_at"] < b for r in valid),
                       "resolved": sum(bool(r["resolved_at"]) and a <= r["resolved_at"] < b for r in valid)})
    return {
        "incidents": len(valid),
        "rejected": len(rows) - len(valid),
        "resolved": len(resolved),
        "open": len(valid) - len(resolved),
        "resolution_rate": round(len(resolved) / len(valid), 3) if valid else None,
        "citizen_reports": sum(r["users"] or 0 for r in valid),
        "repair_hours": {"samples": len(hours), "median": _round(_median(hours)), "p90": _round(_pct(hours, 0.9))},
        "by_kind": dict(sorted(by_kind.items(), key=lambda kv: -kv[1])),
        "by_gov": sorted(by_gov.values(), key=lambda g: -g["total"]),
        "weekly": series,
    }


def _round(x: float | None) -> float | None:
    return None if x is None else round(x, 1)


def water_impact(c, days: int, now: int | None = None) -> dict:
    d = network_impact(c, "water", days, now)
    leaks = c.execute(
        """SELECT state FROM incidents WHERE net='water' AND src!='ai' AND kind='Fuite d''eau' AND created_at>=?""",
        ((now or db.now_ms()) - days * DAY_MS,)).fetchall()
    d["leaks"] = {"reported": sum(r["state"] != "rejected" for r in leaks),
                  "resolved": sum(r["state"] == "resolved" for r in leaks)}
    d["water_saved_liters"] = None
    d["water_saved_note"] = NOT_MEASURED_WATER
    return d


def energy_impact(c, days: int, now: int | None = None) -> dict:
    d = network_impact(c, "elec", days, now)
    d["consumption_kwh"] = None
    d["consumption_note"] = NOT_MEASURED_ENERGY
    return d


# ---------- Sobriété numérique ----------
PUBLIC_PAGES = {"/": "index.html", "/carte": "carte.html", "/electricite": "electricite.html", "/eau": "eau.html",
                "/ia": "ia.html", "/interruptions": "interruptions.html", "/a-propos": "apropos.html",
                "/green-impact": "green.html", "/mobile-app": "mobile-app.html", "/login": "login.html"}
_REF = re.compile(r'(?:src|href)="([^"]+\.(?:js|css))"')
_cache: dict = {"key": None, "value": None}


def _gz(data: bytes) -> int:
    return len(gzip.compress(data, compresslevel=6))


def page_weights(frontend: Path) -> dict:
    """Poids réel de chaque page publique : HTML + feuilles de style et scripts du site (fichiers sur le
    disque, compressés comme le serveur les envoie). Les bibliothèques chargées depuis un CDN (Leaflet)
    sont listées à part : leur poids n'est pas mesuré ici."""
    files = [frontend / f for f in PUBLIC_PAGES.values() if (frontend / f).exists()]
    key = tuple((f.name, f.stat().st_mtime_ns) for f in sorted(frontend.rglob("*.*")) if f.suffix in (".html", ".js", ".css"))
    if _cache["key"] == key:
        return _cache["value"]
    sizes: dict[str, tuple[int, int]] = {}

    def size(path: Path) -> tuple[int, int]:
        if path not in sizes:
            data = path.read_bytes()
            sizes[path] = (len(data), _gz(data))
        return sizes[path]

    pages = []
    for route, name in PUBLIC_PAGES.items():
        f = frontend / name
        if f not in files:
            continue
        html = f.read_text(encoding="utf-8")
        raw, comp = size(f)
        local, external = [], []
        for ref in dict.fromkeys(_REF.findall(html)):
            if ref.startswith("/static/"):
                p = frontend / ref[len("/static/"):].split("?")[0]
                if p.exists():
                    r2, c2 = size(p)
                    raw, comp = raw + r2, comp + c2
                    local.append(ref)
            elif ref.startswith("http"):
                external.append(ref.split("/")[2])
        pages.append({"route": route, "files": 1 + len(local), "bytes": raw, "gzip_bytes": comp,
                      "external": sorted(set(external))})
    ar = frontend / "assets" / "i18n-ar.js"
    value = {"pages": pages, "arabic_extra": dict(zip(("bytes", "gzip_bytes"), size(ar))) if ar.exists() else None}
    _cache.update(key=key, value=value)
    return value


def photo_stats(c) -> dict:
    r = c.execute("SELECT COUNT(*) AS n, COALESCE(SUM(size),0) AS total, MAX(size) AS biggest FROM attachments").fetchone()
    n = r["n"] or 0
    return {"count": n, "total_bytes": int(r["total"] or 0), "avg_bytes": int(r["total"] / n) if n else None,
            "max_bytes": r["biggest"], "format": "WebP (photos réencodées, métadonnées EXIF/GPS retirées)"}
