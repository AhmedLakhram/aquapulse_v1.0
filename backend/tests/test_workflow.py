"""Phase 3, étape 1 — cycle de vie des incidents et historique."""
import shutil
import sqlite3
from pathlib import Path

import pytest

from app import db, workflow
from conftest import new_citizen

REAL_V03_DB = Path(__file__).resolve().parents[1] / "aquapulse_v2.db"
REPORT = {"type": "elec", "description": "Plus de courant", "lat": 36.70, "lng": 10.10}


def _report(client, who, **kw):
    return client.post("/api/reports", json=dict(REPORT, **kw), headers=who["headers"]).json()["incident"]


def _go(client, inc_id, to, headers, note=""):
    return client.post(f"/api/incidents/{inc_id}/transition", json={"to": to, "note": note}, headers=headers)


def _public(client, **params):
    return client.get("/api/incidents", params=params).json()


def test_full_lifecycle_with_history_and_notifications(client, steg):
    author = new_citizen(client)
    inc = _report(client, author)
    h = steg["headers"]
    assert inc["state"] == "reported"
    for to in ("verifying", "accepted"):
        r = _go(client, inc["id"], to, h)
        assert r.status_code == 200 and r.json()["state"] == to and r.json()["status"] == workflow.LABELS[to]
    assert _go(client, inc["id"], "assigned", h).json()["detail"]["code"] == "intervention_required"
    team = client.post("/api/teams", json={"name": "Équipe Ariana 1"}, headers=h).json()
    assert client.post(f"/api/incidents/{inc['id']}/interventions", json={"team_id": team["id"]}, headers=h).status_code == 201
    assert _go(client, inc["id"], "in_progress", h).json()["state"] == "in_progress"
    r = _go(client, inc["id"], "resolved", h, "Câble remplacé, courant rétabli")
    assert r.status_code == 200 and r.json()["state"] == "resolved" and r.json()["next"] == ["in_progress"]

    hist = client.get(f"/api/incidents/{inc['id']}/history", headers=h).json()
    kinds = [(e["kind"], e["from"], e["to"]) for e in hist["events"]]
    assert kinds == [("created", None, "reported"), ("state", "reported", "verifying"),
                     ("state", "verifying", "accepted"), ("update", None, None), ("state", "accepted", "assigned"),
                     ("state", "assigned", "in_progress"), ("state", "in_progress", "resolved")]
    assert hist["events"][-1]["note"] == "Câble remplacé, courant rétabli"
    assert hist["events"][1]["actor"].startswith("STEG") and hist["events"][0]["actor"] == "Citoyen"

    notifs = client.get("/api/me/notifications", headers=author["headers"]).json()
    assert len(notifs) == 5 and "Résolu" in notifs[0]["message"] and "Câble remplacé" in notifs[0]["message"]

    log = client.get("/api/admin/audit", headers=_admin(client)).json()
    assert any(e["action"] == "incident.transition" and "in_progress → resolved" in (e["detail"] or "") for e in log)


def _admin(client):
    from conftest import ADMIN, login
    return login(client, *ADMIN)


def test_forbidden_jumps_and_required_notes(client, steg):
    inc = _report(client, new_citizen(client), lat=36.72)
    h = steg["headers"]
    r = _go(client, inc["id"], "resolved", h, "trop tôt")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "transition_refused"
    assert r.json()["detail"]["allowed"] == ["verifying", "accepted", "rejected"]
    assert _go(client, inc["id"], "reported", h).status_code == 409                  # déjà dans cet état
    assert _go(client, inc["id"], "rejected", h).status_code == 422                  # motif obligatoire
    assert _go(client, inc["id"], "gaz", h).status_code == 422
    assert _go(client, inc["id"], "rejected", h, "Doublon de l'incident voisin").status_code == 200
    # réouverture d'un rejet : administrateur uniquement, avec une raison
    assert _go(client, inc["id"], "reported", h, "Erreur de tri").status_code == 409
    admin = _admin(client)
    assert _go(client, inc["id"], "reported", admin).status_code == 422
    assert _go(client, inc["id"], "reported", admin, "Erreur de tri").status_code == 200


def test_reopening_a_resolved_incident_needs_a_reason(client, steg):
    body = {"net": "elec", "kind": "Coupure", "gov": "Tunis", "place": "Bardo", "lat": 36.80, "lng": 10.13}
    inc = client.post("/api/incidents", json=body, headers=steg["headers"]).json()
    assert inc["state"] == "in_progress"
    assert _go(client, inc["id"], "resolved", steg["headers"], "Rétabli").status_code == 200
    assert _go(client, inc["id"], "in_progress", steg["headers"]).status_code == 422
    assert _go(client, inc["id"], "in_progress", steg["headers"], "Nouvelle coupure").status_code == 200


def test_transition_rights(client, steg, sonede, citizen):
    inc = _report(client, new_citizen(client), lat=36.74)
    assert _go(client, inc["id"], "verifying", sonede["headers"]).status_code == 403    # autre organisme
    assert _go(client, inc["id"], "verifying", citizen["headers"]).status_code == 403
    assert client.post(f"/api/incidents/{inc['id']}/transition", json={"to": "verifying"}).status_code == 401
    assert _go(client, 999999, "verifying", steg["headers"]).status_code == 404
    ai = next(i for i in _public(client) if i["src"] == "ai" and i["net"] == "elec")
    assert ai["state"] == "forecast"
    assert _go(client, ai["id"], "accepted", steg["headers"]).status_code == 409


def test_publish_initial_state_is_restricted(client, steg):
    body = {"net": "elec", "kind": "Coupure", "gov": "Tunis", "place": "Bardo", "lat": 36.80, "lng": 10.13}
    assert client.post("/api/incidents", json=dict(body, state="accepted"), headers=steg["headers"]).json()["state"] == "accepted"
    # « Assigné » passe par la création d'une intervention
    assert client.post("/api/incidents", json=dict(body, state="assigned"), headers=steg["headers"]).status_code == 422
    assert client.post("/api/incidents", json=dict(body, state="resolved"), headers=steg["headers"]).status_code == 422
    assert client.post("/api/incidents", json=dict(body, status="Libre"), headers=steg["headers"]).status_code == 201
    # l'état ne se change plus par PATCH
    inc = client.post("/api/incidents", json=body, headers=steg["headers"]).json()
    assert client.patch(f"/api/incidents/{inc['id']}", json={"state": "resolved"}, headers=steg["headers"]).status_code == 422


def test_rejected_reports_are_never_public(client, steg):
    inc = _report(client, new_citizen(client), lat=36.76)
    _go(client, inc["id"], "rejected", steg["headers"], "Faux signalement")
    assert all(i["id"] != inc["id"] for i in _public(client, include_resolved="true"))
    assert any(i["id"] == inc["id"] for i in client.get("/api/agent/incidents", headers=steg["headers"]).json())
    # un nouveau signalement au même endroit ne fusionne pas avec un rejet
    again = client.post("/api/reports", json=dict(REPORT, lat=36.76), headers=new_citizen(client)["headers"]).json()
    assert again["merged"] is False


def test_citizen_confirms_existing_incident_instead_of_duplicate(client, steg):
    author, other = new_citizen(client), new_citizen(client)
    inc = _report(client, author, lat=36.78)
    r = client.post(f"/api/incidents/{inc['id']}/confirm", headers=other["headers"])
    assert r.status_code == 200 and r.json()["already"] is False and r.json()["incident"]["users"] == 2
    assert r.json()["incident"]["approx"] is True                                     # position floutée
    again = client.post(f"/api/incidents/{inc['id']}/confirm", headers=other["headers"]).json()
    assert again["already"] is True and again["incident"]["users"] == 2
    assert client.post(f"/api/incidents/{inc['id']}/confirm", headers=steg["headers"]).status_code == 403
    assert client.post(f"/api/incidents/{inc['id']}/confirm").status_code == 401
    hist = client.get(f"/api/incidents/{inc['id']}/history", headers=steg["headers"]).json()
    assert [e["kind"] for e in hist["events"]] == ["created", "confirm"]
    _go(client, inc["id"], "rejected", steg["headers"], "Doublon")
    assert client.post(f"/api/incidents/{inc['id']}/confirm", headers=new_citizen(client)["headers"]).status_code == 404


def test_history_visibility(client, steg, sonede):
    author, stranger = new_citizen(client), new_citizen(client)
    inc = _report(client, author, lat=36.79)
    client.patch(f"/api/incidents/{inc['id']}", json={"eta": "Dans 2 h"}, headers=steg["headers"])
    _go(client, inc["id"], "verifying", steg["headers"])
    full = client.get(f"/api/incidents/{inc['id']}/history", headers=steg["headers"]).json()["events"]
    assert [e["kind"] for e in full] == ["created", "update", "state"]
    assert full[1]["changes"] == {"eta": ["Non estimé", "Dans 2 h"]}
    mine = client.get(f"/api/incidents/{inc['id']}/history", headers=author["headers"]).json()["events"]
    assert [e["kind"] for e in mine] == ["created", "state"]
    assert all("actor" not in e and "changes" not in e for e in mine)
    assert client.get(f"/api/incidents/{inc['id']}/history", headers=stranger["headers"]).status_code == 403
    assert client.get(f"/api/incidents/{inc['id']}/history", headers=sonede["headers"]).status_code == 403


def test_patch_records_only_real_changes(client, steg):
    body = {"net": "elec", "kind": "Coupure", "gov": "Tunis", "place": "Bardo", "lat": 36.80, "lng": 10.13, "eta": "1 h"}
    inc = client.post("/api/incidents", json=body, headers=steg["headers"]).json()
    client.patch(f"/api/incidents/{inc['id']}", json={"eta": "1 h"}, headers=steg["headers"])
    hist = client.get(f"/api/incidents/{inc['id']}/history", headers=steg["headers"]).json()["events"]
    assert [e["kind"] for e in hist] == ["created"]
    assert client.patch(f"/api/incidents/{inc['id']}", json={"src": "confirmed"}, headers=steg["headers"]).status_code == 409


def test_legacy_labels_mapping():
    assert workflow.legacy_state("Équipe en route", "official") == "assigned"
    assert workflow.legacy_state("Texte libre d'un agent", "official") == "in_progress"
    assert workflow.legacy_state("Texte libre", "citizen") == "reported"
    assert workflow.legacy_state("Signalé", "ai") == "forecast"


@pytest.mark.skipif(not REAL_V03_DB.exists(), reason="aquapulse_v2.db absent (non versionnée)")
def test_real_v03_statuses_are_mapped_without_rewriting(tmp_path, monkeypatch):
    """Sur une COPIE de aquapulse_v2.db : chaque ancien libellé reçoit un état, le libellé est conservé."""
    copy = tmp_path / "copie_v2.db"
    shutil.copyfile(REAL_V03_DB, copy)
    src = sqlite3.connect(f"file:{REAL_V03_DB}?mode=ro", uri=True)
    before = dict(src.execute("SELECT id, status FROM incidents").fetchall())
    srcs = dict(src.execute("SELECT id, src FROM incidents").fetchall())
    src.close()
    monkeypatch.setattr(db, "DATABASE_URL", None)
    monkeypatch.setattr(db, "DB_PATH", str(copy))
    monkeypatch.setenv("AQUAPULSE_SEED", "0")
    db.init_db()
    with db.conn() as c:
        rows = {r["id"]: (r["status"], r["state"]) for r in c.execute("SELECT id, status, state FROM incidents")}
        assert c.execute("SELECT COUNT(*) FROM incident_events").scalar() == 0      # aucun événement inventé
    assert {i: s for i, (s, _) in rows.items()} == before
    for i, (status, state) in rows.items():
        assert state == workflow.legacy_state(status, srcs[i]), (status, state)
