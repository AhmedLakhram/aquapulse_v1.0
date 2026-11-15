"""Authentification différenciée, matricules professionnels et validation par l'administrateur.

v1.0 : ce fichier testait une ancienne version de l'API (connexion par « username », mots de passe
de démonstration fixes, route /api/admin/pending-agents) qui n'existe plus depuis la v0.3.
Les mêmes règles sont vérifiées ici sur l'API actuelle (connexion par e-mail).
"""
from conftest import ADMIN, new_agent, new_citizen


def test_each_account_has_its_own_password(client, admin):
    citizen = new_citizen(client)
    steg = new_agent(client, admin, "steg")
    assert client.get("/api/me", headers=citizen["headers"]).json()["role"] == "citizen"
    assert client.get("/api/me", headers=steg["headers"]).json()["role"] == "steg"
    # le mot de passe d'un compte n'ouvre jamais un autre compte
    r = client.post("/api/auth/login", json={"email": steg["email"], "password": citizen["password"]})
    assert r.status_code == 401
    r = client.post("/api/auth/login", json={"email": steg["email"], "password": ADMIN[1]})
    assert r.status_code == 401


def test_citizen_registration_is_immediately_active(client):
    body = {"name": "Ali Ben Salah", "email": "ali.bensalah@example.com", "password": "Password123"}
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201 and r.json()["status"] == "active"
    r = client.post("/api/auth/login", json={"email": body["email"], "password": body["password"]})
    assert r.status_code == 200 and r.json()["user"]["role"] == "citizen"


def test_agent_registration_requires_matricule(client):
    base = {"name": "Agent Fictif", "email": "agent.sansmat@steg.com.tn", "password": "Password123", "org": "steg"}
    assert client.post("/api/auth/register-agent", json=base).status_code == 422
    assert client.post("/api/auth/register-agent", json=dict(base, matricule="")).status_code == 422
    assert client.post("/api/auth/register-agent", json=dict(base, matricule="ab c!")).status_code == 422


def test_agent_registration_and_admin_approval_workflow(client, admin):
    body = {"name": "Tarak Mansour", "email": "agent.sfax@steg.com.tn", "password": "SecretSteg2026",
            "org": "steg", "matricule": "STEG-SFX-5510"}
    r = client.post("/api/auth/register-agent", json=body)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    uid = r.json()["id"]

    # bloqué tant que l'administrateur n'a pas validé
    r = client.post("/api/auth/login", json={"email": body["email"], "password": body["password"]})
    assert r.status_code == 403 and "attente" in r.json()["detail"]

    # l'administrateur voit la demande avec son matricule
    pending = client.get("/api/admin/users", params={"status": "pending"}, headers=admin).json()
    assert any(u["id"] == uid and u["matricule"] == "STEG-SFX-5510" for u in pending)

    r = client.post(f"/api/admin/users/{uid}/approve", json={"govs": ["Sfax"]}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "active" and r.json()["govs"] == ["Sfax"]

    r = client.post("/api/auth/login", json={"email": body["email"], "password": body["password"]})
    assert r.status_code == 200
    user = r.json()["user"]
    assert user["role"] == "steg" and user["matricule"] == "STEG-SFX-5510"

    # un second compte ne peut pas réutiliser le même matricule
    dup = dict(body, email="autre.agent@steg.com.tn")
    assert client.post("/api/auth/register-agent", json=dup).status_code == 409


def test_steg_agent_cannot_touch_water_network(client, admin):
    steg = new_agent(client, admin, "steg")
    water = {"net": "water", "kind": "Fuite d'eau", "gov": "Tunis", "place": "Centre Ville", "lat": 36.80, "lng": 10.18}
    r = client.post("/api/incidents", json=water, headers=steg["headers"])
    assert r.status_code == 403 and "non autorisée pour votre organisme" in r.json()["detail"]
    sonede = new_agent(client, admin, "sonede")
    assert client.post("/api/incidents", json=water, headers=sonede["headers"]).status_code == 201
