"""Espace agents STEG / SONEDE : publication, cycle de vie et historique des incidents."""
from fastapi import APIRouter, Depends, HTTPException

from .. import boundaries, db, workflow
from ..deps import agent_label, check_scope, current_user, require
from ..realtime import incident_event, notify
from ..schemas import IncidentIn, IncidentPatch, ScheduledIn, TransitionIn

router = APIRouter()
agent_only = require("steg", "sonede", "admin")


def notify_reporters(c, row, parts: list[str]) -> None:
    """Prévient les citoyens qui ont signalé cet incident."""
    if not parts:
        return
    msg = f"Votre signalement « {row['kind']} » ({row['gov']}) : " + ", ".join(parts) + "."
    now = db.now_ms()
    ids = [r["user_id"] for r in c.execute("SELECT user_id FROM reporters WHERE incident_id=?", (row["id"],)).fetchall()]
    for uid in ids:
        c.execute("INSERT INTO notifications(user_id,incident_id,message,created_at) VALUES(?,?,?,?)",
                  (uid, row["id"], msg, now))
    if ids:
        # prévient en direct les comptes concernés, une fois la transaction validée
        c.after_commit(lambda: notify({"type": "notification", "id": row["id"]}, ("users", ids)))


def _agent_view(r, user: dict) -> dict:
    d = db.row_to_incident(r)
    d["next"] = [] if r["src"] == "ai" else workflow.allowed_next(r["state"], user["role"])
    return d


def _get(c, incident_id: int):
    row = c.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Incident introuvable")
    return row


@router.get("/api/agent/incidents")
def agent_incidents(include_resolved: bool = True, user: dict = Depends(agent_only)):
    """Incidents du réseau et du périmètre de l'agent (y compris les résolus et rejetés)."""
    sql, args = "SELECT * FROM incidents WHERE 1=1", []
    if user["role"] == "steg":
        sql += " AND net='elec'"
    elif user["role"] == "sonede":
        sql += " AND net='water'"
    if user["govs"]:
        sql += f" AND gov IN ({','.join('?' * len(user['govs']))})"
        args += user["govs"]
    if not include_resolved:
        sql += " AND state NOT IN ('resolved','rejected')"
    sql += " ORDER BY updated_at DESC LIMIT 2000"
    with db.conn() as c:
        return [_agent_view(r, user) for r in c.execute(sql, args)]


@router.post("/api/incidents", status_code=201)
def publish_incident(body: IncidentIn, user: dict = Depends(agent_only)):
    check_scope(user, body.net, body.gov)
    now = db.now_ms()
    with db.conn() as c:
        loc = boundaries.locate(body.lat, body.lng, c)
        if loc["exact"] and loc["gov"] != body.gov:
            # sinon un agent pourrait publier hors de son périmètre en déclarant un autre gouvernorat
            raise HTTPException(422, {"code": "gov_mismatch", "gov": loc["gov"],
                                      "message": f"La position indiquée se trouve dans le gouvernorat de {loc['gov']}"})
        new_id = c.insert(
            """INSERT INTO incidents(net,kind,src,gov,delegation,place,lat,lng,level,users,eta,status,state,description,agent,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,0,?,?,?,?,?,?,?)""",
            (body.net, body.kind, body.src, body.gov, loc["delegation"], body.place, body.lat, body.lng, body.level,
             body.eta, workflow.LABELS[body.state], body.state, body.description, agent_label(user), now, now),
        )
        workflow.record(c, new_id, user, "created", None, body.state)
        db.audit(c, user["email"], "incident.create", str(new_id), body.kind)
        row = _get(c, new_id)
        out = _agent_view(row, user)
    notify(incident_event("incident_created", row))
    return out


@router.patch("/api/incidents/{incident_id}")
def update_incident(incident_id: int, body: IncidentPatch, user: dict = Depends(agent_only)):
    """Champs descriptifs (délai, niveau, source, description). L'état passe par /transition."""
    with db.conn() as c:
        row = _get(c, incident_id)
        if row["src"] == "ai":
            raise HTTPException(409, "Une prévision IA n'est pas un incident et ne peut pas être modifiée ici")
        check_scope(user, row["net"], row["gov"])
        changes = body.model_dump(exclude_none=True)
        if changes.get("src") == "confirmed" and row["src"] != "citizen":
            raise HTTPException(409, "Seul un signalement citoyen peut être « confirmé »")
        col = {"description": "description"}
        before = {k: row[col.get(k, k)] for k in changes}
        diff = {k: [before[k], v] for k, v in changes.items() if before[k] != v}
        if diff:
            sets = ", ".join(f"{k}=?" for k in diff)          # clés issues du modèle : jamais du client
            c.execute(f"UPDATE incidents SET {sets}, agent=?, updated_at=? WHERE id=?",
                      (*(v[1] for v in diff.values()), agent_label(user), db.now_ms(), incident_id))
            workflow.record(c, incident_id, user, "update", changes=diff)
            db.audit(c, user["email"], "incident.update", str(incident_id), ", ".join(diff))
            parts = []
            if "src" in diff:
                parts.append("confirmé par l'organisme" if diff["src"][1] == "confirmed" else "annoncé officiellement")
            if "eta" in diff:
                parts.append(f"délai estimé : {diff['eta'][1]}")
            notify_reporters(c, row, parts)
        row = _get(c, incident_id)
        out = _agent_view(row, user)
    if diff:
        notify(incident_event("incident_updated", row))
    return out


@router.post("/api/incidents/{incident_id}/transition")
def transition_incident(incident_id: int, body: TransitionIn, user: dict = Depends(agent_only)):
    """Change l'état selon le cycle de vie. Motif obligatoire pour un rejet, compte rendu pour une
    résolution, raison pour une réouverture."""
    with db.conn() as c:
        row = _get(c, incident_id)
        check_scope(user, row["net"], row["gov"])
        prev = row["state"]
        workflow.transition(c, row, body.to, user, body.note)
        c.execute("UPDATE incidents SET agent=? WHERE id=?", (agent_label(user), incident_id))
        db.audit(c, user["email"], "incident.transition", str(incident_id), f"{prev} → {body.to}")
        part = f"statut « {workflow.LABELS[body.to]} »"
        if body.to in workflow.CLOSED and body.note.strip():
            part += f" ({body.note.strip()[:200]})"
        notify_reporters(c, row, [part])
        out = _agent_view(_get(c, incident_id), user)
    notify(incident_event("incident_updated", row))
    return out


@router.get("/api/incidents/{incident_id}/history")
def incident_history(incident_id: int, user: dict = Depends(current_user)):
    """Historique complet pour les agents habilités et l'administrateur ; pour un citoyen ayant signalé
    l'incident : les changements d'état seulement, sans l'identité des agents."""
    with db.conn() as c:
        row = _get(c, incident_id)
        if user["role"] in ("steg", "sonede", "admin"):
            check_scope(user, row["net"], row["gov"])
            full = True
        else:
            if not c.execute("SELECT 1 FROM reporters WHERE incident_id=? AND user_id=?",
                             (incident_id, user["id"])).fetchone():
                raise HTTPException(403, "Historique réservé aux personnes ayant signalé cet incident")
            full = False
        sql = "SELECT * FROM incident_events WHERE incident_id=?"
        if not full:
            sql += " AND kind IN ('created','state')"
        events = [workflow.event_to_dict(r, full) for r in c.execute(sql + " ORDER BY at, id", (incident_id,))]
    return {"incident_id": incident_id, "state": row["state"], "status": workflow.LABELS.get(row["state"]),
            "events": events}


@router.post("/api/scheduled", status_code=201)
def publish_scheduled(body: ScheduledIn, user: dict = Depends(agent_only)):
    check_scope(user, body.net, body.gov)
    with db.conn() as c:
        new_id = c.insert(
            "INSERT INTO scheduled(net,gov,place,starts_at,ends_at,why,lat,lng,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (body.net, body.gov, body.place, body.starts_at, body.ends_at, body.why, body.lat, body.lng, db.now_ms()),
        )
        db.audit(c, user["email"], "scheduled.create", str(new_id), body.place)
        row = c.execute("SELECT * FROM scheduled WHERE id=?", (new_id,)).fetchone()
    notify({"type": "scheduled_created", "id": new_id, "net": body.net, "gov": body.gov})
    return db.row_to_scheduled(row)
