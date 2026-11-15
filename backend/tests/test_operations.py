"""Phase 3, étape 2 — équipes, interventions, commentaires."""
import time

from conftest import new_agent, new_citizen

REPORT = {"type": "elec", "description": "Plus de courant", "lat": 36.60, "lng": 10.00}
DAY = 86_400_000


def _report(client, who, **kw):
    return client.post("/api/reports", json=dict(REPORT, **kw), headers=who["headers"]).json()["incident"]


def _go(client, inc_id, to, h, note=""):
    return client.post(f"/api/incidents/{inc_id}/transition", json={"to": to, "note": note}, headers=h)


def _accepted(client, steg, **kw):
    author = new_citizen(client)
    inc = _report(client, author, **kw)
    assert _go(client, inc["id"], "accepted", steg["headers"]).status_code == 200
    return inc, author


def _team(client, h, name, **kw):
    r = client.post("/api/teams", json={"name": name, **kw}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_teams_belong_to_one_organisation(client, steg, sonede, admin):
    t = _team(client, steg["headers"], "Équipe Tunis Nord", gov="Tunis")
    assert t["org"] == "steg" and t["gov"] == "Tunis"
    assert client.post("/api/teams", json={"name": "équipe tunis nord"}, headers=steg["headers"]).status_code == 409
    assert _team(client, sonede["headers"], "Équipe Tunis Nord")["org"] == "sonede"      # autre organisme : permis
    assert {x["org"] for x in client.get("/api/teams", headers=steg["headers"]).json()} == {"steg"}
    assert client.post("/api/teams", json={"name": "Sans organisme"}, headers=admin).status_code == 422
    assert _team(client, admin, "Équipe nationale", org="sonede")["org"] == "sonede"
    assert client.patch(f"/api/teams/{t['id']}", json={"active": False}, headers=sonede["headers"]).status_code == 404
    assert client.patch(f"/api/teams/{t['id']}", json={"active": False}, headers=steg["headers"]).json()["active"] is False
    assert all(x["id"] != t["id"] for x in client.get("/api/teams", headers=steg["headers"]).json())
    assert client.post("/api/teams", json={"name": "X"}, headers=new_citizen(client)["headers"]).status_code == 403
    assert client.post("/api/teams", json={"name": "Équipe", "gov": "Paris"}, headers=steg["headers"]).status_code == 422


def test_team_perimeter(client, admin):
    agent = new_agent(client, admin, "steg", govs=["Sfax"])
    assert client.post("/api/teams", json={"name": "Équipe Tunis", "gov": "Tunis"}, headers=agent["headers"]).status_code == 403
    assert client.post("/api/teams", json={"name": "Équipe Sfax", "gov": "Sfax"}, headers=agent["headers"]).status_code == 201


def test_intervention_assigns_and_follows_the_incident(client, steg):
    h = steg["headers"]
    inc, author = _accepted(client, steg)
    team = _team(client, h, "Équipe A")
    eta = int(time.time() * 1000) + 3 * 3600_000
    r = client.post(f"/api/incidents/{inc['id']}/interventions",
                    json={"team_id": team["id"], "lead_id": steg["id"], "description": "Remplacer le câble", "eta_at": eta},
                    headers=h)
    assert r.status_code == 201
    iv = r.json()
    assert iv["status"] == "planned" and iv["team"] == "Équipe A" and iv["lead"].startswith("Agent")
    agent_view = next(i for i in client.get("/api/agent/incidents", headers=h).json() if i["id"] == inc["id"])
    assert agent_view["state"] == "assigned" and agent_view["eta_at"] == eta
    public = next(i for i in client.get("/api/incidents").json() if i["id"] == inc["id"])
    assert public["eta_at"] == eta and public["state"] == "assigned"
    # une seule intervention ouverte
    assert client.post(f"/api/incidents/{inc['id']}/interventions", json={"team_id": team["id"]}, headers=h).status_code == 409

    _go(client, inc["id"], "in_progress", h)
    iv = client.get(f"/api/incidents/{inc['id']}/interventions", headers=h).json()[0]
    assert iv["status"] == "in_progress" and iv["started_at"]
    _go(client, inc["id"], "resolved", h, "Câble remplacé à 14 h")
    iv = client.get(f"/api/incidents/{inc['id']}/interventions", headers=h).json()[0]
    assert iv["status"] == "done" and iv["ended_at"] and iv["report"] == "Câble remplacé à 14 h"
    assert client.patch(f"/api/interventions/{iv['id']}", json={"description": "x"}, headers=h).status_code == 409

    notifs = [n["message"] for n in client.get("/api/me/notifications", headers=author["headers"]).json()]
    assert any("Assigné" in m and "fin estimée le" in m for m in notifs)


def test_unassigning_or_rejecting_cancels_the_intervention(client, steg):
    h = steg["headers"]
    inc, _ = _accepted(client, steg, lat=36.62)
    team = _team(client, h, "Équipe B")
    client.post(f"/api/incidents/{inc['id']}/interventions", json={"team_id": team["id"]}, headers=h)
    assert _go(client, inc["id"], "accepted", h).json()["state"] == "accepted"
    assert client.get(f"/api/incidents/{inc['id']}/interventions", headers=h).json()[0]["status"] == "cancelled"
    # nouvelle intervention possible après annulation
    assert client.post(f"/api/incidents/{inc['id']}/interventions", json={"team_id": team["id"]}, headers=h).status_code == 201
    _go(client, inc["id"], "in_progress", h)
    _go(client, inc["id"], "assigned", h)                   # retour en arrière : l'intervention redevient prévue
    ivs = client.get(f"/api/incidents/{inc['id']}/interventions", headers=h).json()
    assert [i["status"] for i in ivs] == ["planned", "cancelled"]


def test_intervention_rules(client, steg, sonede, admin):
    h = steg["headers"]
    fresh = _report(client, new_citizen(client), lat=36.64)
    team = _team(client, h, "Équipe C")
    water_team = _team(client, sonede["headers"], "Équipe Eau")
    url = f"/api/incidents/{fresh['id']}/interventions"
    assert client.post(url, json={"team_id": team["id"]}, headers=h).status_code == 409         # pas encore accepté
    _go(client, fresh["id"], "accepted", h)
    assert client.post(url, json={"team_id": water_team["id"]}, headers=h).status_code == 422   # équipe d'un autre organisme
    assert client.post(url, json={"team_id": team["id"], "lead_id": sonede["id"]}, headers=h).status_code == 422
    assert client.post(url, json={"team_id": team["id"]}, headers=sonede["headers"]).status_code == 403
    past = int(time.time() * 1000) - 3 * DAY
    assert client.post(url, json={"team_id": team["id"], "eta_at": past}, headers=h).status_code == 422
    other_steg = new_agent(client, admin, "steg")
    r = client.post(url, json={"team_id": team["id"], "lead_id": other_steg["id"]}, headers=h)
    assert r.status_code == 201
    iv = r.json()
    assert client.patch(f"/api/interventions/{iv['id']}", json={"team_id": None}, headers=h).status_code == 422
    assert client.patch(f"/api/interventions/{iv['id']}", json={}, headers=h).status_code == 422
    eta = int(time.time() * 1000) + DAY
    r = client.patch(f"/api/interventions/{iv['id']}", json={"eta_at": eta, "lead_id": steg["id"]}, headers=h)
    assert r.status_code == 200 and r.json()["eta_at"] == eta
    hist = client.get(f"/api/incidents/{fresh['id']}/history", headers=h).json()["events"]
    last = hist[-1]
    assert last["kind"] == "update" and set(last["changes"]) == {"eta_at", "lead"}
    assert last["changes"]["lead"][1].startswith("Agent")
    ai = next(i for i in client.get("/api/incidents").json() if i["src"] == "ai" and i["net"] == "elec")
    assert client.post(f"/api/incidents/{ai['id']}/interventions", json={"team_id": team["id"]}, headers=h).status_code == 409


def test_colleagues_lists_only_own_organisation(client, steg, sonede, admin):
    names = client.get("/api/agent/colleagues", headers=steg["headers"]).json()
    assert names and {x["org"] for x in names} == {"steg"}
    assert all("email" not in x for x in names)
    assert {x["org"] for x in client.get("/api/agent/colleagues?net=water", headers=admin).json()} == {"sonede"}
    assert client.get("/api/agent/colleagues", headers=new_citizen(client)["headers"]).status_code == 403


def test_comments_internal_and_public(client, steg, sonede):
    h = steg["headers"]
    author, stranger = new_citizen(client), new_citizen(client)
    inc = _report(client, author, lat=36.66)
    url = f"/api/incidents/{inc['id']}/comments"
    assert client.post(url, json={"body": "Vérifier le poste 12"}, headers=h).json()["internal"] is True
    r = client.post(url, json={"body": "Une équipe arrive dans l'heure.", "internal": False}, headers=h)
    assert r.status_code == 201 and r.json()["author"].startswith("STEG")
    # le citoyen ne voit que le message public, signé de l'organisme et non de l'agent
    mine = client.get(url, headers=author["headers"]).json()
    assert [m["body"] for m in mine] == ["Une équipe arrive dans l'heure."] and mine[0]["author"] == "STEG"
    assert any("nouveau message" in n["message"] for n in client.get("/api/me/notifications", headers=author["headers"]).json())
    # il peut répondre ; son message n'est jamais interne et ne porte pas son nom
    r = client.post(url, json={"body": "Toujours pas de courant rue 5", "internal": True}, headers=author["headers"])
    assert r.status_code == 201 and r.json()["internal"] is False and r.json()["author"] == "Citoyen"
    agent_view = client.get(url, headers=h).json()
    assert len(agent_view) == 3 and agent_view[-1]["author"] == "Citoyen"
    assert client.get(url, headers=stranger["headers"]).status_code == 403
    assert client.post(url, json={"body": "x"}, headers=stranger["headers"]).status_code == 403
    assert client.get(url, headers=sonede["headers"]).status_code == 403
    assert client.post(url, json={"body": "   "}, headers=h).status_code == 422
    _go(client, inc["id"], "rejected", h, "Doublon")
    assert client.post(url, json={"body": "Encore ?"}, headers=author["headers"]).status_code == 409
