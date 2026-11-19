"""Détection d'anomalies simple et explicable (phase 7).

Quatre règles, sans modèle d'apprentissage (il n'existe pas de jeu de données étiqueté pour en évaluer
un). Chaque alerte dit quelle règle l'a déclenchée, avec les chiffres qui la justifient :

1. Hausse inhabituelle — par gouvernorat et réseau : incidents des 7 derniers jours comparés à la
   moyenne des 8 semaines précédentes. Alerte si au moins 3 incidents et si une telle hausse aurait
   moins de 1 % de chances d'arriver par hasard (loi de Poisson). Il faut au moins 4 semaines
   d'historique sur la plateforme, sinon la règle reste en attente.
2. Pannes répétées — même délégation, même réseau : au moins 3 incidents en 30 jours.
3. Regroupement — au moins 3 signalements citoyens encore ouverts, à moins de 1 km les uns des autres,
   en 24 heures (les signalements à moins de 300 m sont déjà fusionnés à la création).
4. Taux de rejet élevé — gouvernorat et réseau : au moins 5 signalements citoyens en 30 jours dont la
   moitié ou plus rejetés (faux signalements, doublons ou confusion à expliquer aux citoyens).

Les incidents rejetés ne comptent que pour la règle 4 ; les prévisions IA ne comptent jamais.
"""
import math

from . import db

DAY_MS = 86_400_000
SURGE_MIN, SURGE_P, SURGE_WEEKS, SURGE_HISTORY_WEEKS = 3, 0.01, 8, 4
REPEAT_MIN, REPEAT_DAYS = 3, 30
CLUSTER_MIN, CLUSTER_KM, CLUSTER_HOURS = 3, 1.0, 24
REJECT_MIN, REJECT_SHARE, REJECT_DAYS = 5, 0.5, 30
NET_LABEL = {"elec": "électricité", "water": "eau"}

RULES = [
    {"id": "surge", "title": "Hausse inhabituelle",
     "rule": f"Incidents des 7 derniers jours comparés à la moyenne des {SURGE_WEEKS} semaines précédentes, par gouvernorat "
             f"et réseau. Alerte si au moins {SURGE_MIN} incidents et probabilité de hasard inférieure à 1 % (loi de Poisson)."},
    {"id": "repeat", "title": "Pannes répétées",
     "rule": f"Au moins {REPEAT_MIN} incidents du même réseau dans la même délégation en {REPEAT_DAYS} jours."},
    {"id": "cluster", "title": "Regroupement de signalements",
     "rule": f"Au moins {CLUSTER_MIN} signalements citoyens ouverts à moins de {CLUSTER_KM:g} km les uns des autres "
             f"en {CLUSTER_HOURS} heures."},
    {"id": "rejections", "title": "Taux de rejet élevé",
     "rule": f"Au moins {REJECT_MIN} signalements citoyens en {REJECT_DAYS} jours dans un gouvernorat, dont "
             f"{int(REJECT_SHARE * 100)} % ou plus rejetés."},
]


def poisson_sf(k: int, lam: float) -> float:
    """P(X ≥ k) pour X ~ Poisson(lam)."""
    if k <= 0:
        return 1.0
    term = math.exp(-lam)
    cdf = term
    for i in range(1, k):
        term *= lam / i
        cdf += term
    return max(0.0, 1.0 - cdf)


def _km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _fmt(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def detect(c, nets: list[str], govs: list[str] | None = None, now: int | None = None) -> dict:
    now = now or db.now_ms()
    span = max(SURGE_WEEKS + 1, 5) * 7 * DAY_MS
    marks = ",".join("?" * len(nets))
    sql = f"SELECT * FROM incidents WHERE src!='ai' AND net IN ({marks}) AND created_at>=?"
    args: list = [*nets, now - span]
    if govs:
        sql += f" AND gov IN ({','.join('?' * len(govs))})"
        args += govs
    rows = c.execute(sql, args).fetchall()
    first = c.execute("SELECT MIN(created_at) FROM incidents WHERE src!='ai'").scalar()
    history_days = int((now - first) / DAY_MS) if first else 0
    surge_ready = history_days >= SURGE_HISTORY_WEEKS * 7
    valid = [r for r in rows if r["state"] != "rejected"]
    out: list[dict] = []

    # 1. Hausse inhabituelle
    if surge_ready:
        weeks_avail = min(SURGE_WEEKS, max(1, history_days // 7 - 1))
        groups: dict[tuple, list] = {}
        for r in valid:
            groups.setdefault((r["net"], r["gov"]), []).append(r)
        for (net, gov), rs in groups.items():
            current = [r for r in rs if r["created_at"] >= now - 7 * DAY_MS]
            past = sum(now - (weeks_avail + 1) * 7 * DAY_MS <= r["created_at"] < now - 7 * DAY_MS for r in rs)
            lam = past / weeks_avail
            k = len(current)
            if k < SURGE_MIN or k <= lam:
                continue
            p = poisson_sf(k, max(lam, 0.25))
            if p < SURGE_P:
                out.append({"type": "surge", "net": net, "gov": gov, "severity": "high" if p < 0.001 else "mid",
                            "count": k, "baseline": round(lam, 2), "p": round(p, 5),
                            "incident_ids": [r["id"] for r in current],
                            "explanation": f"{k} incidents ({NET_LABEL[net]}) en 7 jours à {gov}, contre {_fmt(lam)} par "
                                           f"semaine en moyenne sur les {weeks_avail} semaines précédentes. Probabilité "
                                           f"qu'une telle hausse soit due au hasard : {'< 0,1' if p < 0.001 else _fmt(p * 100)} %."})

    # 2. Pannes répétées (délégation connue)
    rep: dict[tuple, list] = {}
    for r in valid:
        if r["delegation"] and r["created_at"] >= now - REPEAT_DAYS * DAY_MS:
            rep.setdefault((r["net"], r["gov"], r["delegation"]), []).append(r)
    for (net, gov, dele), rs in rep.items():
        if len(rs) >= REPEAT_MIN:
            out.append({"type": "repeat", "net": net, "gov": gov, "delegation": dele,
                        "severity": "high" if len(rs) >= 2 * REPEAT_MIN else "mid", "count": len(rs),
                        "incident_ids": [r["id"] for r in sorted(rs, key=lambda x: x["created_at"])],
                        "explanation": f"{len(rs)} incidents ({NET_LABEL[net]}) en {REPEAT_DAYS} jours dans la délégation "
                                       f"{dele} ({gov}) : vérifier l'état du réseau local."})

    # 3. Regroupement de signalements citoyens ouverts
    recent = [r for r in valid if r["src"] == "citizen" and r["state"] not in ("resolved", "rejected")
              and r["created_at"] >= now - CLUSTER_HOURS * 3_600_000]
    used: set[int] = set()
    for net in nets:
        pts = sorted((r for r in recent if r["net"] == net), key=lambda r: r["created_at"])
        for r in pts:
            if r["id"] in used:
                continue
            near = [o for o in pts if o["id"] not in used and _km(r, o) <= CLUSTER_KM]
            if len(near) >= CLUSTER_MIN:
                used.update(o["id"] for o in near)
                where = r["delegation"] or r["gov"]
                out.append({"type": "cluster", "net": net, "gov": r["gov"], "delegation": r["delegation"],
                            "severity": "high", "count": len(near), "incident_ids": [o["id"] for o in near],
                            "explanation": f"{len(near)} signalements citoyens ({NET_LABEL[net]}) ouverts à moins de "
                                           f"{CLUSTER_KM:g} km les uns des autres en {CLUSTER_HOURS} h ({where}) : "
                                           f"probablement une même panne plus étendue."})

    # 4. Taux de rejet élevé
    rej: dict[tuple, list] = {}
    for r in rows:
        if r["src"] in ("citizen", "confirmed") and r["created_at"] >= now - REJECT_DAYS * DAY_MS:
            rej.setdefault((r["net"], r["gov"]), []).append(r)
    for (net, gov), rs in rej.items():
        n_rej = sum(r["state"] == "rejected" for r in rs)
        if len(rs) >= REJECT_MIN and n_rej / len(rs) >= REJECT_SHARE:
            out.append({"type": "rejections", "net": net, "gov": gov, "severity": "mid", "count": n_rej,
                        "total": len(rs), "incident_ids": [r["id"] for r in rs if r["state"] == "rejected"],
                        "explanation": f"{n_rej} signalements citoyens rejetés sur {len(rs)} en {REJECT_DAYS} jours "
                                       f"({NET_LABEL[net]}, {gov}) : faux signalements, doublons ou consigne mal comprise ?"})

    order = {"high": 0, "mid": 1}
    out.sort(key=lambda a: (order[a["severity"]], -a["count"]))
    return {"generated_at": now, "history_days": history_days, "surge_ready": surge_ready,
            "anomalies": out, "rules": RULES}
