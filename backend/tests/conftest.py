import itertools
import os
import sys
import tempfile
from pathlib import Path

# Environnement de test isolé, défini AVANT l'import de l'application
_tmp = tempfile.mkdtemp()
os.environ["AQUAPULSE_DB"] = str(Path(_tmp) / "test.db")
os.environ["AQUAPULSE_UPLOAD_DIR"] = str(Path(_tmp) / "uploads")
os.environ.pop("AQUAPULSE_STORAGE", None)
# Tests sur PostgreSQL : AQUAPULSE_TEST_DATABASE_URL=postgresql+psycopg://…/aquapulse_test (voir infra/).
# La base doit s'appeler *_test : ses tables AquaPulse sont supprimées au début de chaque lancement.
_PG = os.environ.get("AQUAPULSE_TEST_DATABASE_URL")
if _PG:
    os.environ["AQUAPULSE_DATABASE_URL"] = _PG
else:
    os.environ.pop("AQUAPULSE_DATABASE_URL", None)
os.environ["AQUAPULSE_SECRET"] = "clé-de-test-uniquement-0123456789-abcdefghij"
os.environ["AQUAPULSE_ADMIN_EMAIL"] = "admin@test.tn"
os.environ["AQUAPULSE_ADMIN_PASSWORD"] = "Admin-pass-123"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app import deps, main

ADMIN = ("admin@test.tn", "Admin-pass-123")
_n = itertools.count(1)


def _reset_test_postgres(url: str) -> None:
    from sqlalchemy import create_engine, make_url, text

    from app import models
    if not (make_url(url).database or "").endswith("_test"):
        raise RuntimeError("AQUAPULSE_TEST_DATABASE_URL doit viser une base dont le nom finit par _test")
    e = create_engine(url)
    with e.begin() as c:
        models.metadata.drop_all(c)
        c.execute(text("DROP TABLE IF EXISTS alembic_version"))
    e.dispose()


if _PG:
    _reset_test_postgres(_PG)


def pytest_report_header(config):
    from app import db
    return f"base de test : {db.display_url()}"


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
