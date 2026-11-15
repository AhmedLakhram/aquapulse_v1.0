"""Routes de consultation publique + signalement citoyen."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from .. import db, geo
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
    sql, args = f"SELECT i.*, {db.CITIZEN_ORIGIN_SQL} FROM incidents i WHERE 1=1", []
    if not include_resolved:
        sql += " AND i.status != 'Résolu'"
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
               AND status!='Résolu' AND lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?""",
            (net, kind, now - MERGE_WINDOW_MS, body.lat - dlat, body.lat + dlat, body.lng - dlng, body.lng + dlng),
        ).fetchall()
        near = [r for r in rows if geo.haversine_m(body.lat, body.lng, r["lat"], r["lng"]) <= MERGE_RADIUS_M]
        if near:
            inc = min(near, key=lambda r: geo.haversine_m(body.lat, body.lng, r["lat"], r["lng"]))
            seen = c.execute("SELECT 1 FROM reporters WHERE incident_id=? AND user_id=?", (inc["id"], user["id"])).fetchone()
            if not seen:
                c.execute("INSERT INTO reporters(incident_id,user_id) VALUES(?,?)", (inc["id"], user["id"]))
                users = inc["users"] + 1
                c.execute("UPDATE incidents SET users=?, level=?, updated_at=? WHERE id=?",
                          (users, _level_for(users), now, inc["id"]))
            row = c.execute("SELECT * FROM incidents WHERE id=?", (inc["id"],)).fetchone()
            # l'incident existant a été créé à la position d'un AUTRE citoyen : on la floute
            result = {"incident": db.row_to_public_incident(row, True), "merged": True}
            event = {"type": "incident_updated", "id": inc["id"]}
        else:
            cur = c.execute(
                """INSERT INTO incidents(net,kind,src,gov,place,lat,lng,level,users,eta,status,description,created_at,updated_at)
                   VALUES(?,?,'citizen',?,?,?,?,'low',1,'Non estimé','En attente de vérification',?,?,?)""",
                (net, kind, geo.nearest_gov(body.lat, body.lng), "Signalement citoyen",
                 body.lat, body.lng, body.description.strip() or "Aucune description.", now, now),
            )
            c.execute("INSERT INTO reporters(incident_id,user_id) VALUES(?,?)", (cur.lastrowid, user["id"]))
            row = c.execute("SELECT * FROM incidents WHERE id=?", (cur.lastrowid,)).fetchone()
            result = {"incident": db.row_to_public_incident(row, True), "merged": False}
            event = {"type": "incident_created", "id": cur.lastrowid}
    notify(event)
    return result
