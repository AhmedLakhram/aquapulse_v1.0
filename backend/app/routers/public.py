"""Routes de consultation publique + signalement citoyen."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from .. import db, geo, workflow
from ..deps import current_user, report_limiter
from ..realtime import notify
from ..schemas import ReportIn

router = APIRouter()

MERGE_RADIUS_M = 300          # un signalement proche s'ajoute à l'incident existant
MERGE_WINDOW_MS = 6 * 3600_000
_REPORT_KIND = {"elec": ("elec", "Coupure d'électricité"), "water": ("water", "Coupure d'eau"), "leak": ("water", "Fuite d'eau")}


@router.get("/api/health")
def health():
    return {"status": "ok"}


@router.get("/api/governorates")
def governorates():
    return [{"name": g, "lat": ll[0], "lng": ll[1]} for g, ll in sorted(geo.GOV.items())]


@router.get("/api/incidents")
def list_incidents(net: Literal["elec", "water"] | None = None, gov: str | None = None,
                   include_resolved: bool = False):
    """Liste publique. Les positions des signalements citoyens sont floutées (voir geo.blur)."""
    # Les signalements rejetés (doublons, faux signalements) ne sont jamais publiés
    sql, args = f"SELECT i.*, {db.CITIZEN_ORIGIN_SQL} FROM incidents i WHERE i.state != 'rejected'", []
    if not include_resolved:
        sql += " AND i.state != 'resolved'"
    if net:
        sql += " AND i.net=?"
        args.append(net)
    if gov:
        sql += " AND i.gov=?"
        args.append(gov)
    sql += " ORDER BY i.created_at DESC LIMIT 2000"
    with db.conn() as c:
        return [db.row_to_public_incident(r, bool(r["citizen_origin"])) for r in c.execute(sql, args)]


@router.get("/api/scheduled")
def list_scheduled():
    with db.conn() as c:
        rows = c.execute("SELECT * FROM scheduled WHERE ends_at >= ? ORDER BY starts_at LIMIT 200", (db.now_ms(),))
        return [db.row_to_scheduled(r) for r in rows]


def _level_for(users: int) -> str:
    return "high" if users >= 15 else "mid" if users >= 5 else "low"


def _add_reporter(c, inc, user: dict, now: int) -> None:
    """Le citoyen confirme un incident existant au lieu d'en créer un doublon."""
    c.execute("INSERT INTO reporters(incident_id,user_id) VALUES(?,?)", (inc["id"], user["id"]))
    users = inc["users"] + 1
    # le niveau n'est recalculé que pour un signalement citoyen (un agent a pu fixer celui d'un incident officiel)
    level = _level_for(users) if inc["src"] == "citizen" else inc["level"]
    c.execute("UPDATE incidents SET users=?, level=?, updated_at=? WHERE id=?", (users, level, now, inc["id"]))
    workflow.record(c, inc["id"], user, "confirm")


@router.post("/api/incidents/{incident_id}/confirm")
def confirm_incident(incident_id: int, user: dict = Depends(current_user)):
    """« Moi aussi » : un citoyen confirme un incident déjà connu (pas de doublon)."""
    if user["role"] != "citizen":
        raise HTTPException(403, "Réservé aux comptes citoyens")
    if not report_limiter.allow(f"u{user['id']}"):
        raise HTTPException(429, "Trop de signalements. Réessayez plus tard.")
    with db.conn() as c:
        inc = c.execute(f"SELECT i.*, {db.CITIZEN_ORIGIN_SQL} FROM incidents i WHERE i.id=?", (incident_id,)).fetchone()
        if not inc or inc["state"] == "rejected":
            raise HTTPException(404, "Incident introuvable")
        if inc["src"] == "ai" or inc["state"] in workflow.CLOSED:
            raise HTTPException(409, "Cet incident n'est plus ouvert : faites un nouveau signalement si le problème continue")
        already = bool(c.execute("SELECT 1 FROM reporters WHERE incident_id=? AND user_id=?",
                                 (incident_id, user["id"])).fetchone())
        if not already:
            _add_reporter(c, inc, user, db.now_ms())
        row = c.execute(f"SELECT i.*, {db.CITIZEN_ORIGIN_SQL} FROM incidents i WHERE i.id=?", (incident_id,)).fetchone()
        out = {"incident": db.row_to_public_incident(row, bool(row["citizen_origin"])), "already": already}
    if not already:
        notify({"type": "incident_updated", "id": incident_id})
    return out


@router.post("/api/reports")
def create_report(body: ReportIn, user: dict = Depends(current_user)):
    """Signalement citoyen : réservé aux comptes connectés."""
    if not report_limiter.allow(f"u{user['id']}"):
        raise HTTPException(429, "Trop de signalements. Réessayez plus tard.")
    net, kind = _REPORT_KIND[body.type]
    now = db.now_ms()
    with db.conn() as c:
        # Regroupement : même réseau/type, moins de 300 m, moins de 6 h, non résolu
        dlat, dlng = 0.004, 0.005
        rows = c.execute(
            """SELECT * FROM incidents WHERE src='citizen' AND net=? AND kind=? AND created_at>=?
               AND state IN ('reported','verifying','accepted','assigned','in_progress') AND lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?""",
            (net, kind, now - MERGE_WINDOW_MS, body.lat - dlat, body.lat + dlat, body.lng - dlng, body.lng + dlng),
        ).fetchall()
        near = [r for r in rows if geo.haversine_m(body.lat, body.lng, r["lat"], r["lng"]) <= MERGE_RADIUS_M]
        if near:
            inc = min(near, key=lambda r: geo.haversine_m(body.lat, body.lng, r["lat"], r["lng"]))
            seen = c.execute("SELECT 1 FROM reporters WHERE incident_id=? AND user_id=?", (inc["id"], user["id"])).fetchone()
            if not seen:
                _add_reporter(c, inc, user, now)
            row = c.execute("SELECT * FROM incidents WHERE id=?", (inc["id"],)).fetchone()
            # l'incident existant a été créé à la position d'un AUTRE citoyen : on la floute
            result = {"incident": db.row_to_public_incident(row, True), "merged": True}
            event = {"type": "incident_updated", "id": inc["id"]}
        else:
            new_id = c.insert(
                """INSERT INTO incidents(net,kind,src,gov,place,lat,lng,level,users,eta,status,state,description,created_at,updated_at)
                   VALUES(?,?,'citizen',?,?,?,?,'low',1,'Non estimé',?,'reported',?,?,?)""",
                (net, kind, geo.nearest_gov(body.lat, body.lng), "Signalement citoyen",
                 body.lat, body.lng, workflow.LABELS["reported"],
                 body.description.strip() or "Aucune description.", now, now),
            )
            c.execute("INSERT INTO reporters(incident_id,user_id) VALUES(?,?)", (new_id, user["id"]))
            workflow.record(c, new_id, user, "created", None, "reported")
            row = c.execute("SELECT * FROM incidents WHERE id=?", (new_id,)).fetchone()
            result = {"incident": db.row_to_public_incident(row, True), "merged": False}
            event = {"type": "incident_created", "id": new_id}
    notify(event)
    return result
