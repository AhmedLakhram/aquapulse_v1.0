"""Phase 3, étape 4 — WebSocket authentifié et filtré, limiteur de débit partagé en base."""
import pytest

from app import db, deps
from app.ratelimit import DbRateLimiter
from app.security import make_token
from conftest import new_agent, new_citizen

REPORT = {"type": "elec", "description": "Coupure", "lat": 36.85, "lng": 10.20}       # Tunis / Ariana


def _hello(ws):
    assert ws.receive_json() == {"type": "hello", "auth": False}


def _auth(ws, headers):
    ws.send_json({"type": "auth", "token": headers["Authorization"][7:]})
    return ws.receive_json()


def _next_event(ws, types=("incident_created", "incident_updated", "comment_added", "attachment_added",
                           "notification", "scheduled_created")):
    while True:
        m = ws.receive_json()
        if m["type"] in types:
            return m


def test_events_carry_no_position_or_text(client, citizen):
    with client.websocket_connect("/ws") as ws:
        _hello(ws)
        inc = client.post("/api/reports", json=REPORT, headers=citizen["headers"]).json()["incident"]
        m = _next_event(ws)
        assert m == {"type": "incident_created", "id": inc["id"], "net": "elec", "gov": inc["gov"]}


def test_token_goes_in_a_message_and_is_checked(client, steg):
    with client.websocket_connect("/ws") as ws:
        _hello(ws)
        assert _auth(ws, {"Authorization": "Bearer faux"}) == {"type": "auth", "ok": False, "role": None}
        assert _auth(ws, steg["headers"]) == {"type": "auth", "ok": True, "role": "steg"}
        ws.send_text("pas du json")                       # ignoré, la connexion reste ouverte
        ws.send_json({"type": "subscribe", "nets": ["elec", "gaz"], "govs": ["Tunis", "Paris"]})
        assert ws.receive_json() == {"type": "subscribed", "nets": ["elec"], "govs": ["Tunis"]}


def test_subscription_filters_by_network(client, citizen):
    with client.websocket_connect("/ws") as ws:
        _hello(ws)
        ws.send_json({"type": "subscribe", "nets": ["water"]})
        ws.receive_json()
        client.post("/api/reports", json=REPORT, headers=citizen["headers"])                    # électricité : filtré
        water = client.post("/api/reports", json=dict(REPORT, type="leak", lat=36.4), headers=citizen["headers"]).json()
        assert _next_event(ws)["id"] == water["incident"]["id"]


def test_agent_only_events_reach_only_the_right_agents(client, steg, sonede, admin):
    author = new_citizen(client)
    inc = client.post("/api/reports", json=dict(REPORT, lat=36.9), headers=author["headers"]).json()["incident"]
    sfax_agent = new_agent(client, admin, "steg", govs=["Sfax"])
    with client.websocket_connect("/ws") as anon, client.websocket_connect("/ws") as wrong_org, \
            client.websocket_connect("/ws") as wrong_area, client.websocket_connect("/ws") as good:
        for ws, who in ((anon, None), (wrong_org, sonede), (wrong_area, sfax_agent), (good, steg)):
            _hello(ws)
            if who:
                assert _auth(ws, who["headers"])["ok"]
        client.post(f"/api/incidents/{inc['id']}/comments", json={"body": "Interne"}, headers=steg["headers"])
        assert _next_event(good) == {"type": "comment_added", "id": inc["id"], "net": "elec", "gov": inc["gov"]}
        # un événement public ensuite : c'est le premier que reçoivent les autres connexions
        client.post("/api/reports", json=dict(REPORT, lat=33.0, lng=10.0), headers=new_citizen(client)["headers"])
        for ws in (anon, wrong_org, wrong_area):
            assert _next_event(ws)["type"] == "incident_created"


def test_personal_notifications_reach_only_their_owner(client, steg):
    author, other = new_citizen(client), new_citizen(client)
    inc = client.post("/api/reports", json=dict(REPORT, lat=37.0), headers=author["headers"]).json()["incident"]
    with client.websocket_connect("/ws") as mine, client.websocket_connect("/ws") as theirs:
        _hello(mine), _hello(theirs)
        _auth(mine, author["headers"]), _auth(theirs, other["headers"])
        client.post(f"/api/incidents/{inc['id']}/transition", json={"to": "verifying"}, headers=steg["headers"])
        assert _next_event(mine, ("notification",)) == {"type": "notification", "id": inc["id"]}
        assert _next_event(theirs)["type"] == "incident_updated"          # pas de notification pour l'autre


def test_expired_token_falls_back_to_anonymous(client, steg, monkeypatch):
    import app.security as sec
    monkeypatch.setattr(sec, "ACCESS_TTL", -10)
    expired = make_token(steg["id"])
    with client.websocket_connect("/ws") as ws:
        _hello(ws)
        assert _auth(ws, {"Authorization": "Bearer " + expired})["ok"] is False


def test_suspended_account_cannot_authenticate_the_socket(client, admin):
    agent = new_agent(client, admin, "sonede")
    client.post(f"/api/admin/users/{agent['id']}/suspend", json={"note": "test"}, headers=admin)
    with client.websocket_connect("/ws") as ws:
        _hello(ws)
        assert _auth(ws, agent["headers"])["ok"] is False


def test_foreign_browser_origin_is_refused(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"origin": "https://site-pirate.example"}) as ws:
            ws.receive_json()
    with client.websocket_connect("/ws", headers={"origin": "http://testserver"}) as ws:
        _hello(ws)


# ---------- Limiteur partagé ----------
def test_limits_are_shared_between_instances(client):
    a, b = DbRateLimiter("essai", 3, 60), DbRateLimiter("essai", 3, 60)       # deux « processus »
    a.reset()
    assert [a.allow("1.2.3.4"), b.allow("1.2.3.4"), a.allow("1.2.3.4")] == [True, True, True]
    assert b.allow("1.2.3.4") is False and a.blocked("1.2.3.4")
    assert a.allow("5.6.7.8") is True
    b.clear("1.2.3.4")
    assert a.allow("1.2.3.4") is True
    with db.conn() as c:
        buckets = [r["bucket"] for r in c.execute("SELECT bucket FROM rate_hits WHERE bucket LIKE 'essai:%'")]
    assert buckets and all("1.2.3.4" not in x and "5.6.7.8" not in x for x in buckets)     # clés hachées
    a.reset()


def test_window_slides(client, monkeypatch):
    lim = DbRateLimiter("fenetre", 2, 60)
    lim.reset()
    t = [1_000_000_000_000]
    monkeypatch.setattr(db, "now_ms", lambda: t[0])
    assert lim.allow("k") and lim.allow("k") and not lim.allow("k")
    t[0] += 61_000
    assert lim.allow("k")
    with db.conn() as c:                              # les appels sortis de la fenêtre ont été effacés
        assert c.execute("SELECT COUNT(*) FROM rate_hits WHERE bucket LIKE 'fenetre:%'").scalar() == 1
    lim.reset()


def test_login_lockout_survives_a_restart(client, citizen):
    """Les échecs de connexion sont en base : un redémarrage (nouveau processus) ne les efface pas."""
    for _ in range(5):
        client.post("/api/auth/login", json={"email": citizen["email"], "password": "mauvais-1"})
    fresh = DbRateLimiter("login_fail", 5, 900)      # comme un nouveau processus
    assert fresh.blocked(citizen["email"])
    assert deps.login_fail_limiter.__class__ is DbRateLimiter
