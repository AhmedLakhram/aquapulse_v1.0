import itertools
import os
import sys
import tempfile
from pathlib import Path

# Environnement de test isolé, défini AVANT l'import de l'application
_tmp = tempfile.mkdtemp()
os.environ["AQUAPULSE_DB"] = str(Path(_tmp) / "test.db")
os.environ["AQUAPULSE_SECRET"] = "test-secret"
os.environ["AQUAPULSE_ADMIN_EMAIL"] = "admin@test.tn"
os.environ["AQUAPULSE_ADMIN_PASSWORD"] = "Admin-pass-123"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app import deps, main

ADMIN = ("admin@test.tn", "Admin-pass-123")
_n = itertools.count(1)


@pytest.fixture()
def client():
    for lim in deps.ALL_LIMITERS:
        lim.reset()
    with TestClient(main.app) as c:
        yield c


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return auth(r.json()["token"])


@pytest.fixture()
def admin(client):
    return login(client, *ADMIN)


def new_citizen(client):
    n = next(_n)
    email, pwd = f"citoyen{n}@test.tn", f"Citoyen-pass-{n}"
    r = client.post("/api/auth/register", json={"name": f"Citoyen {n}", "email": email, "password": pwd})
    assert r.status_code == 201, r.text
    return {"id": r.json()["id"], "email": email, "password": pwd, "headers": login(client, email, pwd)}


def new_agent(client, admin_headers, org, govs=None):
    n = next(_n)
    email, pwd = f"agent{n}@test.tn", f"Agent-pass-{n}x"
    r = client.post("/api/auth/register-agent", json={
        "name": f"Agent {n}", "email": email, "password": pwd, "org": org, "matricule": f"{org[:4]}-{n:05d}"})
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    a = client.post(f"/api/admin/users/{uid}/approve", json={"govs": govs or []}, headers=admin_headers)
    assert a.status_code == 200, a.text
    return {"id": uid, "email": email, "password": pwd, "headers": login(client, email, pwd)}


@pytest.fixture()
def citizen(client):
    return new_citizen(client)


@pytest.fixture()
def steg(client, admin):
    return new_agent(client, admin, "steg")


@pytest.fixture()
def sonede(client, admin):
    return new_agent(client, admin, "sonede")
