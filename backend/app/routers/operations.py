"""Opérations des organismes : équipes, interventions et commentaires sur les incidents."""
from fastapi import APIRouter, Depends, HTTPException

from .. import db, workflow
from ..deps import check_scope, current_user, require
from ..realtime import incident_event, notify
from ..schemas import CommentIn, InterventionIn, InterventionPatch, TeamIn, TeamPatch
from .agent import notify_reporters

router = APIRouter()
agent_only = require("steg", "sonede", "admin")
ORG_OF_NET = {"elec": "steg", "water": "sonede"}


def _fmt_date(ms: int | None) -> str:
    """Date affichée dans les notifications (heure de Tunis, UTC+1, sans changement d'heure)."""
    import datetime as dt
    if not ms:
        return ""
    d = dt.datetime.fromtimestamp(ms / 1000, dt.timezone(dt.timedelta(hours=1)))
    return d.strftime("%d/%m/%Y %H:%M")


# ---------- Équipes ----------
def team_to_dict(r) -> dict:
    return {"id": r["id"], "org": r["org"], "name": r["name"], "gov": r["gov"], "active": bool(r["active"]),
            "created_at": r["created_at"]}


def _name_taken(c, org: str, name: str, except_id: int | None = None) -> bool:
    """Comparaison sans casse faite en Python : lower() de SQLite ignore les lettres accentuées (É)."""
    key = " ".join(name.split()).casefold()
    return any(" ".join(r["name"].split()).casefold() == key and r["id"] != except_id
               for r in c.execute("SELECT id, name FROM teams WHERE org=?", (org,)).fetchall())


def _team_org(user: dict, requested: str | None) -> str:
    if user["role"] == "admin":
        if not requested:
            raise HTTPException(422, "Indiquez l'organisme de l'équipe (steg ou sonede)")
        return requested
    return user["role"]


@router.get("/api/teams")
def list_teams(include_inactive: bool = False, user: dict = Depends(agent_only)):
    sql, args = "SELECT * FROM teams WHERE 1=1", []
    if user["role"] != "admin":
        sql += " AND org=?"
        args.append(user["role"])
    if not include_inactive:
        sql += " AND active=1"
    with db.conn() as c:
        return [team_to_dict(r) for r in c.execute(sql + " ORDER BY org, name", args)]


@router.post("/api/teams", status_code=201)
def create_team(body: TeamIn, user: dict = Depends(agent_only)):
    org = _team_org(user, body.org)
    if body.gov and user["govs"] and body.gov not in user["govs"]:
        raise HTTPException(403, "Hors de votre périmètre géographique")
    with db.conn() as c:
        if _name_taken(c, org, body.name):
            raise HTTPException(409, "Une équipe porte déjà ce nom")
        tid = c.insert("INSERT INTO teams(org,name,gov,active,created_at) VALUES(?,?,?,1,?)",
                       (org, body.name, body.gov, db.now_ms()))
        db.audit(c, user["email"], "team.create", str(tid), f"{org} · {body.name}")
        return team_to_dict(c.execute("SELECT * FROM teams WHERE id=?", (tid,)).fetchone())


@router.patch("/api/teams/{team_id}")
def update_team(team_id: int, body: TeamPatch, user: dict = Depends(agent_only)):
    with db.conn() as c:
        t = c.execute("SELECT * FROM teams WHERE id=?", (team_id,)).fetchone()
        if not t or (user["role"] != "admin" and t["org"] != user["role"]):
            raise HTTPException(404, "Équipe introuvable")
        if body.name and _name_taken(c, t["org"], body.name, team_id):
            raise HTTPException(409, "Une équipe porte déjà ce nom")
        name = body.name or t["name"]
        active = t["active"] if body.active is None else int(body.active)
        c.execute("UPDATE teams SET name=?, active=? WHERE id=?", (name, active, team_id))
        db.audit(c, user["email"], "team.update", str(team_id), name + ("" if active else " (désactivée)"))
        return team_to_dict(c.execute("SELECT * FROM teams WHERE id=?", (team_id,)).fetchone())


@router.get("/api/agent/colleagues")
def colleagues(net: str | None = None, user: dict = Depends(agent_only)):
    """Agents actifs pouvant être responsables d'une intervention (même organisme)."""
    org = user["role"] if user["role"] != "admin" else ORG_OF_NET.get(net or "")
    sql, args = "SELECT id, name, matricule, role, govs FROM users WHERE status='active'", []
    if org:
        sql += " AND role=?"
        args.append(org)
    else:
        sql += " AND role IN ('steg','sonede')"
    with db.conn() as c:
        return [{"id": r["id"], "name": r["name"], "matricule": r["matricule"], "org": r["role"],
                 "govs": [g for g in r["govs"].split(",") if g]} for r in c.execute(sql + " ORDER BY name", args)]


# ---------- Interventions ----------
def intervention_to_dict(c, r) -> dict:
    team = c.execute("SELECT name FROM teams WHERE id=?", (r["team_id"],)).fetchone() if r["team_id"] else None
    lead = c.execute("SELECT name, matricule FROM users WHERE id=?", (r["lead_id"],)).fetchone() if r["lead_id"] else None
    return {
        "id": r["id"], "incident_id": r["incident_id"], "status": r["status"],
        "team_id": r["team_id"], "team": team["name"] if team else None,
        "lead_id": r["lead_id"], "lead": (f"{lead['name']} · {lead['matricule']}" if lead and lead["matricule"]
                                          else lead["name"] if lead else None),
        "description": r["description"], "eta_at": r["eta_at"], "started_at": r["started_at"],
        "ended_at": r["ended_at"], "report": r["report"], "created_at": r["created_at"], "updated_at": r["updated_at"],
    }


def _incident_for_agent(c, incident_id: int, user: dict):
    row = c.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Incident introuvable")
    check_scope(user, row["net"], row["gov"])
    if row["src"] == "ai":
        raise HTTPException(409, "Une prévision IA n'est pas un incident")
    return row


def _check_team_and_lead(c, row, team_id: int | None, lead_id: int | None) -> None:
    org = ORG_OF_NET[row["net"]]
    if team_id is not None:
        t = c.execute("SELECT * FROM teams WHERE id=?", (team_id,)).fetchone()
        if not t or t["org"] != org or not t["active"]:
            raise HTTPException(422, "Équipe inconnue, inactive ou d'un autre organisme")
    if lead_id is not None:
        u = c.execute("SELECT role, status FROM users WHERE id=?", (lead_id,)).fetchone()
        if not u or u["role"] != org or u["status"] != "active":
            raise HTTPException(422, "Le responsable doit être un agent actif de l'organisme")


def _changes_label(c, diff: dict) -> dict:
    """Valeurs lisibles pour l'historique (nom d'équipe plutôt qu'identifiant)."""
    out = {}
    for k, (a, b) in diff.items():
        if k == "team_id":
            name = lambda i: (c.execute("SELECT name FROM teams WHERE id=?", (i,)).fetchone() or {"name": None})["name"] if i else None  # noqa: E731
            out["team"] = [name(a), name(b)]
        elif k == "lead_id":
            name = lambda i: (c.execute("SELECT name FROM users WHERE id=?", (i,)).fetchone() or {"name": None})["name"] if i else None  # noqa: E731
            out["lead"] = [name(a), name(b)]
        else:
            out[k] = [a, b]
    return out


@router.get("/api/incidents/{incident_id}/interventions")
def list_interventions(incident_id: int, user: dict = Depends(agent_only)):
    with db.conn() as c:
        _incident_for_agent(c, incident_id, user)
        rows = c.execute("SELECT * FROM interventions WHERE incident_id=? ORDER BY created_at DESC, id DESC", (incident_id,))
        return [intervention_to_dict(c, r) for r in rows.fetchall()]


@router.post("/api/incidents/{incident_id}/interventions", status_code=201)
def create_intervention(incident_id: int, body: InterventionIn, user: dict = Depends(agent_only)):
    """Crée l'intervention de l'incident. Un incident « Accepté » passe automatiquement à « Assigné »."""
    with db.conn() as c:
        row = _incident_for_agent(c, incident_id, user)
        if row["state"] not in ("accepted", "assigned", "in_progress"):
            raise HTTPException(409, "Acceptez d'abord l'incident avant de créer une intervention")
        if workflow.open_intervention(c, incident_id):
            raise HTTPException(409, "Une intervention est déjà ouverte pour cet incident")
        _check_team_and_lead(c, row, body.team_id, body.lead_id)
        now = db.now_ms()
        running = row["state"] == "in_progress"
        iid = c.insert(
            """INSERT INTO interventions(incident_id,team_id,lead_id,status,description,eta_at,started_at,created_by,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (incident_id, body.team_id, body.lead_id, "in_progress" if running else "planned",
             body.description.strip(), body.eta_at, now if running else None, user["id"], now, now))
        diff = _changes_label(c, {"team_id": [None, body.team_id], "lead_id": [None, body.lead_id]})
        if body.eta_at:
            diff["eta_at"] = [row["eta_at"], body.eta_at]
            c.execute("UPDATE incidents SET eta_at=?, updated_at=? WHERE id=?", (body.eta_at, now, incident_id))
        workflow.record(c, incident_id, user, "update", changes={"intervention": [None, iid], **diff})
        parts = []
        if row["state"] == "accepted":
            workflow.transition(c, row, "assigned", user, "")
            db.audit(c, user["email"], "incident.transition", str(incident_id), "accepted → assigned")
            parts.append(f"statut « {workflow.LABELS['assigned']} »")
        db.audit(c, user["email"], "intervention.create", str(iid), f"incident {incident_id}")
        if body.eta_at:
            parts.append(f"fin estimée le {_fmt_date(body.eta_at)}")
        notify_reporters(c, row, parts)
        out = intervention_to_dict(c, c.execute("SELECT * FROM interventions WHERE id=?", (iid,)).fetchone())
    notify(incident_event("incident_updated", row))
    return out


@router.patch("/api/interventions/{intervention_id}")
def update_intervention(intervention_id: int, body: InterventionPatch, user: dict = Depends(agent_only)):
    with db.conn() as c:
        iv = c.execute("SELECT * FROM interventions WHERE id=?", (intervention_id,)).fetchone()
        if not iv:
            raise HTTPException(404, "Intervention introuvable")
        row = _incident_for_agent(c, iv["incident_id"], user)
        if iv["status"] not in ("planned", "in_progress"):
            raise HTTPException(409, "Intervention terminée ou annulée : elle ne peut plus être modifiée")
        changes = {k: getattr(body, k) for k in body.model_fields_set}
        if "team_id" in changes and changes["team_id"] is None:
            raise HTTPException(422, "Une intervention garde toujours une équipe")
        _check_team_and_lead(c, row, changes.get("team_id"), changes.get("lead_id"))
        if "description" in changes:
            changes["description"] = (changes["description"] or "").strip()
        diff = {k: [iv[k], v] for k, v in changes.items() if iv[k] != v}
        now = db.now_ms()
        if diff:
            sets = ", ".join(f"{k}=?" for k in diff)              # clés issues du modèle : jamais du client
            c.execute(f"UPDATE interventions SET {sets}, updated_at=? WHERE id=?",
                      (*(v[1] for v in diff.values()), now, intervention_id))
            if "eta_at" in diff:
                c.execute("UPDATE incidents SET eta_at=?, updated_at=? WHERE id=?", (diff["eta_at"][1], now, row["id"]))
                if diff["eta_at"][1]:
                    notify_reporters(c, row, [f"fin estimée le {_fmt_date(diff['eta_at'][1])}"])
            workflow.record(c, row["id"], user, "update", changes=_changes_label(c, diff))
            db.audit(c, user["email"], "intervention.update", str(intervention_id), ", ".join(diff))
        out = intervention_to_dict(c, c.execute("SELECT * FROM interventions WHERE id=?", (intervention_id,)).fetchone())
    if diff:
        notify(incident_event("incident_updated", row))
    return out


# ---------- Commentaires ----------
def comment_to_dict(r, full: bool) -> dict:
    d = {"id": r["id"], "body": r["body"], "created_at": r["created_at"], "internal": bool(r["internal"]),
         "author_role": r["author_role"]}
    # pour un citoyen : « Agent STEG » plutôt que le nom de l'agent ; jamais le nom d'un autre citoyen
    if full:
        d["author"] = r["author_label"]
    else:
        d["author"] = {"steg": "STEG", "sonede": "SONEDE", "admin": "Administration"}.get(r["author_role"], "Citoyen")
    return d


def _reporter(c, incident_id: int, user: dict) -> bool:
    return bool(c.execute("SELECT 1 FROM reporters WHERE incident_id=? AND user_id=?",
                          (incident_id, user["id"])).fetchone())


@router.get("/api/incidents/{incident_id}/comments")
def list_comments(incident_id: int, user: dict = Depends(current_user)):
    with db.conn() as c:
        row = c.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Incident introuvable")
        if user["role"] in ("steg", "sonede", "admin"):
            check_scope(user, row["net"], row["gov"])
            full, sql = True, "SELECT * FROM comments WHERE incident_id=?"
        elif _reporter(c, incident_id, user):
            full, sql = False, "SELECT * FROM comments WHERE incident_id=? AND internal=0"
        else:
            raise HTTPException(403, "Commentaires réservés aux personnes ayant signalé cet incident")
        return [comment_to_dict(r, full) for r in c.execute(sql + " ORDER BY created_at, id", (incident_id,))]


@router.post("/api/incidents/{incident_id}/comments", status_code=201)
def add_comment(incident_id: int, body: CommentIn, user: dict = Depends(current_user)):
    """Agents : commentaire interne (par défaut) ou visible des citoyens concernés.
    Citoyen ayant signalé l'incident : commentaire visible des agents (jamais « interne »)."""
    with db.conn() as c:
        row = c.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Incident introuvable")
        if user["role"] in ("steg", "sonede", "admin"):
            check_scope(user, row["net"], row["gov"])
            internal = body.internal
            label = workflow._label(user)
        elif _reporter(c, incident_id, user):
            if row["state"] in workflow.CLOSED:
                raise HTTPException(409, "Cet incident est clos : faites un nouveau signalement si le problème continue")
            internal, label = False, "Citoyen"
        else:
            raise HTTPException(403, "Commentaires réservés aux personnes ayant signalé cet incident")
        cid = c.insert(
            "INSERT INTO comments(incident_id,author_id,author_role,author_label,body,internal,created_at) VALUES(?,?,?,?,?,?,?)",
            (incident_id, user["id"], user["role"], label, body.body, int(internal), db.now_ms()))
        if user["role"] != "citizen" and not internal:
            notify_reporters(c, row, ["nouveau message de l'organisme"])
        out = comment_to_dict(c.execute("SELECT * FROM comments WHERE id=?", (cid,)).fetchone(),
                              user["role"] != "citizen")
    notify(incident_event("comment_added", row), "agents")
    return out
