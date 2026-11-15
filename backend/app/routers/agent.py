"""Espace agents STEG / SONEDE : publication et suivi des incidents."""
from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..deps import agent_label, check_scope, require
from ..realtime import notify
from ..schemas import IncidentIn, IncidentPatch, ScheduledIn

router = APIRouter()
agent_only = require("steg", "sonede", "admin")


def _notify_reporters(c, row, changes: dict) -> None:
    """Prévient les citoyens qui ont signalé cet incident."""
    parts = []
    if "src" in changes:
        parts.append("confirmé par l'organisme" if changes["src"] == "confirmed" else "annoncé officiellement")
    if "status" in changes:
        parts.append(f"statut « {changes['status']} »")
    if "eta" in changes:
        parts.append(f"délai estimé : {changes['eta']}")
    if not parts:
        return
    msg = f"Votre signalement « {row['kind']} » ({row['gov']}) : " + ", ".join(parts) + "."
    now = db.now_ms()
    for r in c.execute("SELECT user_id FROM reporters WHERE incident_id=?", (row["id"],)).fetchall():
        c.execute("INSERT INTO notifications(user_id,incident_id,message,created_at) VALUES(?,?,?,?)",
                  (r["user_id"], row["id"], msg, now))


@router.get("/api/agent/incidents")
def agent_incidents(include_resolved: bool = True, user: dict = Depends(agent_only)):
    """Incidents du réseau et du périmètre de l'agent (y compris les résolus)."""
    sql, args = "SELECT * FROM incidents WHERE 1=1", []
    if user["role"] == "steg":
        sql += " AND net='elec'"
    elif user["role"] == "sonede":
        sql += " AND net='water'"
    if user["govs"]:
        sql += f" AND gov IN ({','.join('?' * len(user['govs']))})"
        args += user["govs"]
    if not include_resolved:
        sql += " AND status != 'Résolu'"
    sql += " ORDER BY updated_at DESC LIMIT 2000"
    with db.conn() as c:
        return [db.row_to_incident(r) for r in c.execute(sql, args)]


@router.post("/api/incidents", status_code=201)
def publish_incident(body: IncidentIn, user: dict = Depends(agent_only)):
    check_scope(user, body.net, body.gov)
    now = db.now_ms()
    with db.conn() as c:
        cur = c.execute(
            """INSERT INTO incidents(net,kind,src,gov,place,lat,lng,level,users,eta,status,description,agent,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,0,?,?,?,?,?,?)""",
            (body.net, body.kind, body.src, body.gov, body.place, body.lat, body.lng, body.level,
             body.eta, body.status, body.description, agent_label(user), now, now),
        )
        db.audit(c, user["email"], "incident.create", str(cur.lastrowid), body.kind)
        row = c.execute("SELECT * FROM incidents WHERE id=?", (cur.lastrowid,)).fetchone()
    notify({"type": "incident_created", "id": cur.lastrowid})
    return db.row_to_incident(row)


@router.patch("/api/incidents/{incident_id}")
def update_incident(incident_id: int, body: IncidentPatch, user: dict = Depends(agent_only)):
    with db.conn() as c:
        row = c.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Incident introuvable")
        if row["src"] == "ai":
            raise HTTPException(409, "Une prévision IA n'est pas un incident et ne peut pas être modifiée ici")
        check_scope(user, row["net"], row["gov"])
        changes = body.model_dump(exclude_none=True)
        sets = ", ".join(f"{k}=?" for k in changes)          # clés issues du modèle : jamais du client
        c.execute(f"UPDATE incidents SET {sets}, agent=?, updated_at=? WHERE id=?",
                  (*changes.values(), agent_label(user), db.now_ms(), incident_id))
        db.audit(c, user["email"], "incident.update", str(incident_id), ", ".join(changes))
        _notify_reporters(c, row, changes)
        row = c.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
    notify({"type": "incident_updated", "id": incident_id})
    return db.row_to_incident(row)


@router.post("/api/scheduled", status_code=201)
def publish_scheduled(body: ScheduledIn, user: dict = Depends(agent_only)):
    check_scope(user, body.net, body.gov)
    with db.conn() as c:
        cur = c.execute(
            "INSERT INTO scheduled(net,gov,place,starts_at,ends_at,why,lat,lng,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (body.net, body.gov, body.place, body.starts_at, body.ends_at, body.why, body.lat, body.lng, db.now_ms()),
        )
        db.audit(c, user["email"], "scheduled.create", str(cur.lastrowid), body.place)
        row = c.execute("SELECT * FROM scheduled WHERE id=?", (cur.lastrowid,)).fetchone()
    notify({"type": "scheduled_created", "id": cur.lastrowid})
    return db.row_to_scheduled(row)
