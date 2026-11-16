import time

from conftest import ADMIN, auth, login, new_agent, new_citizen

REPORT = {"type": "elec", "description": "Plus de courant", "lat": 36.50, "lng": 10.30}


def incidents(client, **params):
    return client.get("/api/incidents", params=params).json()


def first(client, net, src):
    return next(i for i in incidents(client) if i["net"] == net and i["src"] == src)


# ---------- Public ----------
def test_health_and_public_data(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    data = incidents(client)
    assert len(data) >= 15 and any(i["src"] == "ai" for i in data)
    assert all(set(i).isdisjoint({"email", "user_id", "client_id"}) for i in data)
    assert len(client.get("/api/governorates").json()) == 24
    sched = client.get("/api/scheduled").json()
    assert sched and all(s["ends_at"] > s["starts_at"] for s in sched)


def test_security_headers(client):
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"


# ---------- Comptes citoyens ----------
def test_citizen_register_and_login(client):
    body = {"name": "Sami Ben Ali", "email": "Sami@Test.tn", "password": "Secret-123x"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    r = client.post("/api/auth/login", json={"email": "sami@test.tn", "password": "Secret-123x"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "citizen"
    me = client.get("/api/me", headers=auth(r.json()["token"])).json()
    assert me["email"] == "sami@test.tn" and "pw_hash" not in me


def test_register_validation(client):
    ok = {"name": "Test Test", "email": "v@test.tn", "password": "Secret-123x"}
    assert client.post("/api/auth/register", json=dict(ok, password="court1")).status_code == 422
    assert client.post("/api/auth/register", json=dict(ok, password="seulement-des-lettres")).status_code == 422
    assert client.post("/api/auth/register", json=dict(ok, email="pas-un-email")).status_code == 422
    assert client.post("/api/auth/register", json=dict(ok, name="A")).status_code == 422
    assert client.post("/api/auth/register", json=ok).status_code == 201
    assert client.post("/api/auth/register", json=ok).status_code == 409          # e-mail déjà pris


def test_login_errors_do_not_leak_which_part_is_wrong(client, citizen):
    wrong_pw = client.post("/api/auth/login", json={"email": citizen["email"], "password": "faux-mdp-1"})
    unknown = client.post("/api/auth/login", json={"email": "inconnu@test.tn", "password": "faux-mdp-1"})
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.json() == unknown.json()


def test_login_lockout_after_repeated_failures(client, citizen):
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": citizen["email"], "password": "faux-mdp-1"}).status_code == 401
    # même avec le bon mot de passe, le compte est verrouillé quelques minutes
    assert client.post("/api/auth/login", json={"email": citizen["email"], "password": citizen["password"]}).status_code == 429


def test_login_ip_rate_limit(client):
    codes = [client.post("/api/auth/login", json={"email": f"x{n}@test.tn", "password": "faux-mdp-1"}).status_code for n in range(12)]
    assert codes[-1] == 429


def test_token_tampering_rejected(client, citizen):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers=auth("faux.jeton")).status_code == 401
    tok = citizen["headers"]["Authorization"].split()[1]
    assert client.get("/api/me", headers=auth(tok[:-3] + "abc")).status_code == 401


# ---------- Comptes agents : matricule + validation admin ----------
def agent_payload(n, **kw):
    base = {"name": "Agent Test", "email": f"ag{n}@test.tn", "password": "Agent-pass-1x", "org": "steg", "matricule": f"STEG-9{n:04d}"}
    return {**base, **kw}


def test_agent_needs_admin_approval(client, admin):
    r = client.post("/api/auth/register-agent", json=agent_payload(1))
    assert r.status_code == 201 and r.json()["status"] == "pending"
    blocked = client.post("/api/auth/login", json={"email": "ag1@test.tn", "password": "Agent-pass-1x"})
    assert blocked.status_code == 403 and "validation" in blocked.json()["detail"]
    assert "token" not in blocked.json()
    uid = r.json()["id"]
    assert client.post(f"/api/admin/users/{uid}/approve", json={}, headers=admin).status_code == 200
    ok = client.post("/api/auth/login", json={"email": "ag1@test.tn", "password": "Agent-pass-1x"})
    assert ok.status_code == 200 and ok.json()["user"]["role"] == "steg" and ok.json()["user"]["matricule"] == "STEG-90001"


def test_agent_registration_requires_valid_matricule(client):
    assert client.post("/api/auth/register-agent", json=agent_payload(2, matricule="")).status_code == 422
    assert client.post("/api/auth/register-agent", json=agent_payload(2, matricule="ab")).status_code == 422
    assert client.post("/api/auth/register-agent", json=agent_payload(2, matricule="STEG 123 !")).status_code == 422
    assert client.post("/api/auth/register-agent", json=agent_payload(2, org="police")).status_code == 422
    body = {k: v for k, v in agent_payload(2).items() if k != "matricule"}
    assert client.post("/api/auth/register-agent", json=body).status_code == 422
    assert client.post("/api/auth/register-agent", json=agent_payload(2, matricule="steg-90002")).status_code == 201  # mis en majuscules


def test_matricule_must_be_unique_per_organisation(client):
    assert client.post("/api/auth/register-agent", json=agent_payload(3, matricule="UNIQ-0003")).status_code == 201
    assert client.post("/api/auth/register-agent", json=agent_payload(4, matricule="UNIQ-0003")).status_code == 409
    assert client.post("/api/auth/register-agent", json=agent_payload(4, matricule="UNIQ-0003", org="sonede")).status_code == 201


def test_public_registration_cannot_create_admin(client):
    r = client.post("/api/auth/register", json={"name": "Pirate", "email": "pirate@test.tn", "password": "Secret-123x", "role": "admin"})
    assert r.status_code == 201
    assert client.post("/api/auth/login", json={"email": "pirate@test.tn", "password": "Secret-123x"}).json()["user"]["role"] == "citizen"


def test_each_account_has_its_own_password(client, admin, steg, sonede, citizen):
    pwds = {ADMIN[1], steg["password"], sonede["password"], citizen["password"]}
    assert len(pwds) == 4
    # le mot de passe d'un compte n'ouvre pas les autres
    assert client.post("/api/auth/login", json={"email": steg["email"], "password": ADMIN[1]}).status_code == 401
    assert client.post("/api/auth/login", json={"email": ADMIN[0], "password": steg["password"]}).status_code == 401


# ---------- Administration ----------
def test_admin_routes_are_admin_only(client, citizen, steg):
    for h in (citizen["headers"], steg["headers"], {}):
        assert client.get("/api/admin/users", headers=h).status_code in (401, 403)
        assert client.get("/api/admin/audit", headers=h).status_code in (401, 403)
        assert client.get("/api/admin/stats", headers=h).status_code in (401, 403)


def test_reject_suspend_reactivate(client, admin):
    r = client.post("/api/auth/register-agent", json=agent_payload(5))
    uid = r.json()["id"]
    assert client.post(f"/api/admin/users/{uid}/reject", json={"note": "Matricule inconnu"}, headers=admin).status_code == 200
    denied = client.post("/api/auth/login", json={"email": "ag5@test.tn", "password": "Agent-pass-1x"})
    assert denied.status_code == 403 and "refusée" in denied.json()["detail"]
    assert client.post(f"/api/admin/users/{uid}/approve", json={}, headers=admin).status_code == 409     # déjà traité

    agent = new_agent(client, admin, "sonede")
    assert client.get("/api/me", headers=agent["headers"]).status_code == 200
    assert client.post(f"/api/admin/users/{agent['id']}/suspend", json={"note": "Départ"}, headers=admin).status_code == 200
    # la suspension coupe l'accès tout de suite, sans attendre l'expiration du jeton
    assert client.get("/api/me", headers=agent["headers"]).status_code == 403
    assert client.post("/api/auth/login", json={"email": agent["email"], "password": agent["password"]}).status_code == 403
    assert client.post(f"/api/admin/users/{agent['id']}/reactivate", headers=admin).status_code == 200
    assert client.get("/api/me", headers=agent["headers"]).status_code == 200


def test_admin_cannot_touch_admin_accounts(client, admin):
    me = client.get("/api/me", headers=admin).json()
    assert client.post(f"/api/admin/users/{me['id']}/suspend", json={}, headers=admin).status_code == 403
    assert client.post("/api/admin/users/999999/suspend", json={}, headers=admin).status_code == 404


def test_approve_with_perimeter_validates_governorates(client, admin):
    r = client.post("/api/auth/register-agent", json=agent_payload(6))
    uid = r.json()["id"]
    assert client.post(f"/api/admin/users/{uid}/approve", json={"govs": ["Atlantide"]}, headers=admin).status_code == 422
    ok = client.post(f"/api/admin/users/{uid}/approve", json={"govs": ["Tunis", "Ariana"]}, headers=admin)
    assert ok.status_code == 200 and ok.json()["govs"] == ["Tunis", "Ariana"]


def test_user_list_and_stats(client, admin, citizen):
    users = client.get("/api/admin/users", headers=admin).json()
    assert any(u["email"] == citizen["email"] for u in users)
    assert all("pw_hash" not in u and "salt" not in u for u in users)
    assert all(u["status"] == "pending" for u in client.get("/api/admin/users?status=pending", headers=admin).json())
    s = client.get("/api/admin/stats", headers=admin).json()
    assert s["users"]["admin"] == 1 and s["incidents"]["open"] > 0


def test_audit_log(client, admin, steg):
    elec = first(client, "elec", "official")
    client.patch(f"/api/incidents/{elec['id']}", json={"eta": "Audit 1 h"}, headers=steg["headers"])
    log = client.get("/api/admin/audit", headers=admin).json()
    assert any(e["action"] == "incident.update" and e["username"] == steg["email"] for e in log)
    assert any(e["action"] == "agent.approve" for e in log) and any(e["action"] == "agent.register" for e in log)


# ---------- Signalements ----------
def test_report_requires_account(client):
    assert client.post("/api/reports", json=REPORT).status_code == 401


def test_report_creates_unconfirmed_incident_linked_to_account(client, citizen):
    r = client.post("/api/reports", json=REPORT, headers=citizen["headers"])
    assert r.status_code == 200 and r.json()["merged"] is False
    inc = r.json()["incident"]
    assert inc["src"] == "citizen" and inc["status"] == "Signalé" and inc["state"] == "reported" and inc["users"] == 1
    mine = client.get("/api/me/reports", headers=citizen["headers"]).json()
    assert [m["id"] for m in mine] == [inc["id"]]


def test_nearby_reports_merge_by_distinct_accounts(client):
    base = dict(REPORT, lat=35.20, lng=9.00)
    a, b, c = new_citizen(client), new_citizen(client), new_citizen(client)
    first_inc = client.post("/api/reports", json=base, headers=a["headers"]).json()["incident"]
    r2 = client.post("/api/reports", json=dict(base, lat=35.2003), headers=b["headers"]).json()
    assert r2["merged"] and r2["incident"]["id"] == first_inc["id"] and r2["incident"]["users"] == 2
    assert client.post("/api/reports", json=base, headers=b["headers"]).json()["incident"]["users"] == 2   # pas de double compte
    far = client.post("/api/reports", json=dict(base, lat=35.30), headers=c["headers"]).json()
    assert far["merged"] is False and far["incident"]["id"] != first_inc["id"]


def test_level_rises_only_with_many_distinct_people(client):
    base = dict(REPORT, type="water", lat=34.10, lng=9.70)
    inc = None
    for _ in range(6):
        inc = client.post("/api/reports", json=base, headers=new_citizen(client)["headers"]).json()["incident"]
    assert inc["users"] == 6 and inc["level"] == "mid"


def test_report_validation_and_rate_limit(client, citizen):
    h = citizen["headers"]
    assert client.post("/api/reports", json=dict(REPORT, lat=48.8, lng=2.3), headers=h).status_code == 422
    assert client.post("/api/reports", json=dict(REPORT, type="gaz"), headers=h).status_code == 422
    assert client.post("/api/reports", json=dict(REPORT, description="a" * 501), headers=h).status_code == 422
    codes = [client.post("/api/reports", json=dict(REPORT, lat=33.0 + n * 0.1), headers=h).status_code for n in range(12)]
    assert codes[:10] == [200] * 10 and codes[10:] == [429, 429]


def test_report_text_is_stored_raw_so_the_client_must_escape(client, citizen):
    # le backend ne « nettoie » pas : l'échappement est fait à l'affichage (esc() dans le frontend)
    r = client.post("/api/reports", json=dict(REPORT, description="<b>x</b>", lat=32.0, lng=9.0), headers=citizen["headers"])
    assert r.json()["incident"]["desc"] == "<b>x</b>"


# ---------- Agents : rôles, périmètre, notifications ----------
def test_citizen_cannot_use_agent_routes(client, citizen):
    h = citizen["headers"]
    elec = first(client, "elec", "official")
    assert client.patch(f"/api/incidents/{elec['id']}", json={"eta": "x"}, headers=h).status_code == 403
    assert client.get("/api/agent/incidents", headers=h).status_code == 403
    assert client.patch(f"/api/incidents/{elec['id']}", json={"eta": "x"}).status_code == 401


def test_agent_scope_by_organisation(client, steg, sonede):
    water, elec = first(client, "water", "official"), first(client, "elec", "official")
    assert client.patch(f"/api/incidents/{water['id']}", json={"eta": "T"}, headers=steg["headers"]).status_code == 403
    assert client.patch(f"/api/incidents/{elec['id']}", json={"eta": "T"}, headers=sonede["headers"]).status_code == 403
    r = client.patch(f"/api/incidents/{elec['id']}", json={"eta": "Dans 1 h"}, headers=steg["headers"])
    assert r.status_code == 200 and r.json()["agent"] == "STEG"
    assert {i["net"] for i in client.get("/api/agent/incidents", headers=steg["headers"]).json()} == {"elec"}
    assert {i["net"] for i in client.get("/api/agent/incidents", headers=sonede["headers"]).json()} == {"water"}


def test_agent_geographic_perimeter(client, admin):
    agent = new_agent(client, admin, "steg", govs=["Sfax"])
    in_sfax = [i for i in client.get("/api/agent/incidents", headers=agent["headers"]).json()]
    assert in_sfax and all(i["gov"] == "Sfax" for i in in_sfax)
    tunis = next(i for i in incidents(client) if i["net"] == "elec" and i["gov"] == "Tunis" and i["src"] == "official")
    assert client.patch(f"/api/incidents/{tunis['id']}", json={"eta": "T"}, headers=agent["headers"]).status_code == 403
    ok = next(i for i in in_sfax if i["src"] != "ai")
    assert client.patch(f"/api/incidents/{ok['id']}", json={"eta": "Dans 2 h"}, headers=agent["headers"]).status_code == 200


def test_agent_confirms_citizen_report_and_citizen_is_notified(client, steg):
    author, other = new_citizen(client), new_citizen(client)
    inc = client.post("/api/reports", json=dict(REPORT, lat=36.0, lng=8.5), headers=author["headers"]).json()["incident"]
    r = client.patch(f"/api/incidents/{inc['id']}", json={"src": "confirmed", "eta": "2 h"}, headers=steg["headers"])
    assert r.status_code == 200 and r.json()["src"] == "confirmed"
    notifs = client.get("/api/me/notifications", headers=author["headers"]).json()
    assert len(notifs) == 1 and "confirmé" in notifs[0]["message"] and not notifs[0]["read"]
    assert client.get("/api/me/notifications", headers=other["headers"]).json() == []
    client.post("/api/me/notifications/read", headers=author["headers"])
    assert client.get("/api/me/notifications", headers=author["headers"]).json()[0]["read"] is True


def test_ai_prediction_cannot_become_an_incident(client, steg):
    ai = first(client, "elec", "ai")
    assert client.patch(f"/api/incidents/{ai['id']}", json={"src": "confirmed"}, headers=steg["headers"]).status_code == 409


def test_patch_validation(client, steg):
    e, h = first(client, "elec", "official"), steg["headers"]
    assert client.patch(f"/api/incidents/{e['id']}", json={}, headers=h).status_code == 422
    assert client.patch(f"/api/incidents/{e['id']}", json={"src": "ai"}, headers=h).status_code == 422
    assert client.patch("/api/incidents/999999", json={"eta": "x"}, headers=h).status_code == 404


def test_resolved_incident_leaves_public_list(client, sonede):
    body = {"net": "water", "kind": "Fuite", "gov": "Tunis", "place": "Lafayette", "lat": 36.81, "lng": 10.18}
    water = client.post("/api/incidents", json=body, headers=sonede["headers"]).json()
    r = client.post(f"/api/incidents/{water['id']}/transition", json={"to": "resolved", "note": "Conduite réparée"},
                    headers=sonede["headers"])
    assert r.status_code == 200 and r.json()["state"] == "resolved"
    assert all(i["id"] != water["id"] for i in incidents(client))
    assert any(i["id"] == water["id"] for i in incidents(client, include_resolved="true"))
    assert any(i["id"] == water["id"] for i in client.get("/api/agent/incidents", headers=sonede["headers"]).json())


def test_publish_incident_and_scheduled(client, steg, sonede):
    body = {"net": "elec", "kind": "Coupure d'urgence", "gov": "Tunis", "place": "Bab Souika", "lat": 36.80, "lng": 10.17, "level": "mid"}
    r = client.post("/api/incidents", json=body, headers=steg["headers"])
    assert r.status_code == 201 and r.json()["src"] == "official" and r.json()["agent"] == "STEG"
    assert client.post("/api/incidents", json=body, headers=sonede["headers"]).status_code == 403
    assert client.post("/api/incidents", json=dict(body, gov="Paris"), headers=steg["headers"]).status_code == 422
    now = int(time.time() * 1000)
    sched = {"net": "elec", "gov": "Tunis", "place": "Bab Souika", "starts_at": now + 3600_000, "ends_at": now + 7200_000,
             "why": "Maintenance", "lat": 36.8, "lng": 10.17}
    assert client.post("/api/scheduled", json=sched, headers=steg["headers"]).status_code == 201
    assert client.post("/api/scheduled", json=dict(sched, ends_at=now), headers=steg["headers"]).status_code == 422


# ---------- Temps réel ----------
def test_websocket_broadcast(client, citizen):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"type": "hello", "auth": False}
        r = client.post("/api/reports", json=dict(REPORT, lat=33.5, lng=9.5), headers=citizen["headers"])
        msg = ws.receive_json()
        assert msg["type"] == "incident_created" and msg["id"] == r.json()["incident"]["id"]


# ---------- Pages ----------
def test_pages_are_served(client):
    for path in ("/", "/carte", "/electricite", "/eau", "/ia", "/interruptions", "/a-propos", "/login", "/agent", "/admin", "/mobile-app"):
        r = client.get(path)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"], path
    for asset in ("common.js", "site.js", "site.css", "data.js", "ai.js", "sector.js"):
        assert client.get("/static/assets/" + asset).status_code == 200, asset
