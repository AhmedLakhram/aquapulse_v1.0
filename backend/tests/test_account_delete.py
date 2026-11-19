"""Droit à l'effacement : un citoyen supprime lui-même son compte (POST /api/me/delete)."""
from app import db
from conftest import ADMIN, login, new_citizen

REPORT = {"type": "water", "description": "Fuite devant l'école", "lat": 36.80, "lng": 10.18}


def _delete(client, who, password):
    return client.post("/api/me/delete", json={"password": password}, headers=who["headers"])


def test_citizen_deletes_account_and_reports_stay_anonymous(client, admin, steg):
    cit = new_citizen(client)
    inc = client.post("/api/reports", json=REPORT, headers=cit["headers"]).json()["incident"]
    r = client.post(f"/api/incidents/{inc['id']}/comments", json={"body": "Toujours là ce matin"}, headers=cit["headers"])
    assert r.status_code == 201
    client.post(f"/api/admin/users/{cit['id']}/temp-password", headers=admin)       # e-mail dans le journal d'audit
    pwd = client.post(f"/api/admin/users/{cit['id']}/temp-password", headers=admin).json()["password"]
    cit["headers"] = login(client, cit["email"], pwd)

    assert _delete(client, cit, "mauvais-mot-de-passe").status_code == 400
    assert client.get("/api/me", headers=cit["headers"]).status_code == 200          # rien n'a été supprimé
    assert _delete(client, cit, pwd).status_code == 200

    # le compte n'existe plus : ni session, ni connexion
    assert client.get("/api/me", headers=cit["headers"]).status_code == 401
    assert client.post("/api/auth/login", json={"email": cit["email"], "password": pwd}).status_code == 401
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM users WHERE id=?", (cit["id"],)).scalar() == 0
        for table in ("reporters", "notifications", "refresh_tokens", "auth_tokens"):
            assert c.execute(f"SELECT COUNT(*) FROM {table} WHERE user_id=?", (cit["id"],)).scalar() == 0
        # l'incident et le message restent, sans lien avec la personne
        assert c.execute("SELECT COUNT(*) FROM incidents WHERE id=?", (inc["id"],)).scalar() == 1
        com = c.execute("SELECT author_id, author_label FROM comments WHERE incident_id=?", (inc["id"],)).fetchone()
        assert com["author_id"] is None and com["author_label"] == "Citoyen"
        ev = c.execute("SELECT actor_id FROM incident_events WHERE incident_id=? AND kind='created'", (inc["id"],)).fetchone()
        assert ev is None or ev["actor_id"] is None
        log = c.execute("SELECT username, action, detail FROM audit").fetchall()
    assert not any(cit["email"] in (e["username"] or "") + (e["detail"] or "") for e in log)
    assert any(e["action"] == "account.delete" and e["username"] == f"compte supprimé #{cit['id']}" for e in log)
    assert any(e["action"] == "password.temp" and e["detail"] == f"compte supprimé #{cit['id']}" for e in log)

    # la même adresse peut servir à un nouveau compte
    again = client.post("/api/auth/register", json={"name": "Retour", "email": cit["email"], "password": "Retour-pass-42"})
    assert again.status_code == 201


def test_agents_and_admin_cannot_delete_themselves(client, admin, steg):
    assert _delete(client, steg, steg["password"]).status_code == 403
    assert client.post("/api/me/delete", json={"password": ADMIN[1]}, headers=admin).status_code == 403
    assert client.get("/api/me", headers=steg["headers"]).status_code == 200


def test_delete_requires_login(client):
    assert client.post("/api/me/delete", json={"password": "x"}).status_code == 401
