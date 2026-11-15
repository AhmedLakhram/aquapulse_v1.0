"""Cycle de vie d'un incident (phase 3).

    reported → verifying → accepted → assigned → in_progress → resolved
                 ↘ rejected (doublon, faux signalement)

- `state` (code) est la seule source de vérité ; la colonne `status` garde le libellé français du
  code, pour l'affichage et la compatibilité avec la v0.3.
- Les prévisions IA (`src='ai'`) ont l'état `forecast` : ce ne sont pas des incidents, aucune
  transition n'est possible.
- Chaque changement est écrit dans `incident_events` (avant / après, auteur, date, note).
"""
import json

from fastapi import HTTPException

from . import db

STATES = ("reported", "verifying", "accepted", "assigned", "in_progress", "resolved", "rejected")
FORECAST = "forecast"
CLOSED = ("resolved", "rejected")

LABELS = {
    "reported": "Signalé",
    "verifying": "En vérification",
    "accepted": "Accepté",
    "assigned": "Assigné",
    "in_progress": "En cours d'intervention",
    "resolved": "Résolu",
    "rejected": "Rejeté",
    FORECAST: "Prévision expérimentale",
}

# Transitions permises aux agents de l'organisme (dans leur périmètre) et à l'administrateur
TRANSITIONS = {
    "reported": {"verifying", "accepted", "rejected"},
    "verifying": {"accepted", "rejected"},
    "accepted": {"assigned", "in_progress", "rejected"},
    "assigned": {"in_progress", "accepted"},
    "in_progress": {"resolved", "assigned"},
    "resolved": {"in_progress"},      # réouverture
    "rejected": {"reported"},         # réouverture : administrateur uniquement
}
ADMIN_ONLY = {("rejected", "reported")}
NOTE_REQUIRED = {"rejected", "resolved"}          # motif du rejet / compte rendu de résolution
REOPEN = {("resolved", "in_progress"), ("rejected", "reported")}

# États qu'un agent peut choisir en publiant lui-même un incident officiel
INITIAL_OFFICIAL = ("accepted", "in_progress")      # « Assigné » passe par la création d'une intervention

# Libellés libres de la v0.3 → code (révision 0003). Tout libellé inconnu : voir legacy_state().
LEGACY_LABELS = {
    "Signalé": "reported",
    "En attente de vérification": "reported",
    "En cours d'analyse": "verifying",
    "Planifié": "accepted",
    "Équipe en route": "assigned",
    "En cours d'intervention": "in_progress",
    "Résolu": "resolved",
    "Prévision expérimentale": FORECAST,
}


def legacy_state(status: str, src: str) -> str:
    if src == "ai":
        return FORECAST
    if status in LEGACY_LABELS:
        return LEGACY_LABELS[status]
    # Libellé saisi librement par un agent en v0.3 : un incident officiel était en cours, un signalement
    # citoyen restait à vérifier.
    return "in_progress" if src in ("official", "confirmed") else "reported"


def allowed_next(state: str, role: str) -> list[str]:
    """Dans l'ordre du cycle de vie, le rejet en dernier (ordre des boutons)."""
    nxt = TRANSITIONS.get(state, set())
    return sorted((s for s in nxt if role == "admin" or (state, s) not in ADMIN_ONLY), key=STATES.index)


def record(c, incident_id: int, actor: dict | None, kind: str, from_state: str | None = None,
           to_state: str | None = None, changes: dict | None = None, note: str = "") -> None:
    c.execute(
        """INSERT INTO incident_events(incident_id,at,actor_id,actor_role,actor_label,kind,from_state,to_state,changes,note)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (incident_id, db.now_ms(), actor["id"] if actor else None, actor["role"] if actor else None,
         _label(actor), kind, from_state, to_state,
         json.dumps(changes, ensure_ascii=False) if changes else None, note or ""))


def _label(actor: dict | None) -> str | None:
    if not actor:
        return None
    if actor["role"] == "citizen":
        return "Citoyen"                       # le nom du citoyen n'est pas recopié dans l'historique
    if actor["role"] in ("steg", "sonede"):
        return f"{actor['role'].upper()} · {actor.get('matricule') or actor['name']}"
    return actor["name"]


def transition(c, row, to: str, actor: dict, note: str = "") -> None:
    """Change l'état d'un incident (droits déjà vérifiés pour le périmètre). Lève HTTPException 409/422."""
    cur = row["state"]
    if cur == FORECAST:
        raise HTTPException(409, "Une prévision IA n'est pas un incident : son état ne change pas")
    if to not in STATES:
        raise HTTPException(422, "État inconnu")
    if to == cur:
        raise HTTPException(409, f"L'incident est déjà « {LABELS[cur]} »")
    if to not in allowed_next(cur, actor["role"]):
        raise HTTPException(409, {
            "code": "transition_refused",
            "message": f"Passage de « {LABELS[cur]} » à « {LABELS[to]} » non autorisé",
            "allowed": allowed_next(cur, actor["role"]),
        })
    note = (note or "").strip()
    if to in NOTE_REQUIRED and len(note) < 5:
        what = "le motif du rejet" if to == "rejected" else "le compte rendu de résolution"
        raise HTTPException(422, f"Indiquez {what} (5 caractères au moins)")
    if (cur, to) in REOPEN and len(note) < 5:
        raise HTTPException(422, "Indiquez la raison de la réouverture (5 caractères au moins)")
    _sync_intervention(c, row["id"], cur, to, note)
    c.execute("UPDATE incidents SET state=?, status=?, updated_at=? WHERE id=?",
              (to, LABELS[to], db.now_ms(), row["id"]))
    record(c, row["id"], actor, "state", cur, to, note=note)


def open_intervention(c, incident_id: int):
    return c.execute("SELECT * FROM interventions WHERE incident_id=? AND status IN ('planned','in_progress')",
                     (incident_id,)).fetchone()


def _sync_intervention(c, incident_id: int, cur: str, to: str, note: str) -> None:
    """L'intervention ouverte suit l'état de l'incident (début, fin, compte rendu, annulation)."""
    iv = open_intervention(c, incident_id)
    now = db.now_ms()
    if to == "assigned":
        if not iv:
            raise HTTPException(422, {"code": "intervention_required",
                                      "message": "Créez d'abord l'intervention (équipe, responsable, date prévue)"})
        c.execute("UPDATE interventions SET status='planned', updated_at=? WHERE id=?", (now, iv["id"]))
    elif not iv:
        return
    elif to == "in_progress":
        c.execute("UPDATE interventions SET status='in_progress', started_at=COALESCE(started_at, ?), updated_at=? WHERE id=?",
                  (now, now, iv["id"]))
    elif to == "resolved":
        c.execute("UPDATE interventions SET status='done', ended_at=?, report=?, updated_at=? WHERE id=?",
                  (now, note, now, iv["id"]))
    elif to in ("accepted", "rejected"):
        c.execute("UPDATE interventions SET status='cancelled', ended_at=?, updated_at=? WHERE id=?", (now, now, iv["id"]))


def event_to_dict(r, full: bool) -> dict:
    """full=False (citoyen ayant signalé) : ni l'identité de l'agent ni le détail des champs."""
    d = {"id": r["id"], "at": r["at"], "kind": r["kind"], "from": r["from_state"], "to": r["to_state"],
         "from_label": LABELS.get(r["from_state"]) if r["from_state"] else None,
         "to_label": LABELS.get(r["to_state"]) if r["to_state"] else None}
    if full:
        d.update(actor=r["actor_label"], actor_role=r["actor_role"], note=r["note"],
                 changes=json.loads(r["changes"]) if r["changes"] else None)
    elif r["kind"] == "state" and r["to_state"] in CLOSED:
        d["note"] = r["note"]          # motif du rejet / compte rendu : utile au citoyen
    return d
