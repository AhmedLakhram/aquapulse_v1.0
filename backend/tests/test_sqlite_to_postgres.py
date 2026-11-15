"""Phase 2 — script de migration SQLite (lecture seule) → PostgreSQL.

Cible : une base PostgreSQL temporaire si AQUAPULSE_TEST_DATABASE_URL est défini, sinon un fichier SQLite.
"""
import hashlib
import os
import shutil
import sqlite3
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, make_url, text

from app import db, migrations, sqlite_to_postgres as m2p
from legacy_schema import SCHEMA as LEGACY_SCHEMA

REAL_V03_DB = Path(__file__).resolve().parents[1] / "aquapulse_v2.db"


def _sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _make_source(path) -> Path:
    """Base v0.3 : jeu de démonstration + un vrai compte avec un vrai signalement et une notification."""
    c = sqlite3.connect(path)
    c.executescript(LEGACY_SCHEMA)
    for i, s in enumerate(db._SEED, start=1):
        net, kind, src, gov, place, lat, lng, level, users, eta, status, desc, agent, prob, _ = s
        c.execute("INSERT INTO incidents(net,kind,src,gov,place,lat,lng,level,users,eta,status,description,agent,prob,"
                  "created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (net, kind, src, gov, place, lat, lng, level, users, eta, status, desc, agent, prob,
                   1_700_000_000_000 + i, 1_700_000_000_000 + i))
    for s in db._SEED_SCHEDULED:
        net, gov, place, lat, lng, _, _, why = s
        c.execute("INSERT INTO scheduled(net,gov,place,starts_at,ends_at,why,lat,lng,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                  (net, gov, place, 1, 2, why, lat, lng, 1))
    c.execute("INSERT INTO users(email,name,pw_hash,salt,role,status,created_at) VALUES"
              "('vrai@exemple.tn','Vrai','h','s','citizen','active',1700000000000)")
    c.execute("INSERT INTO users(email,name,pw_hash,salt,role,status,created_at) VALUES"
              "('citoyen@demo.tn','Démo','h','s','citizen','active',1700000000000)")
    c.execute("INSERT INTO incidents(net,kind,src,gov,place,lat,lng,level,users,status,created_at,updated_at) VALUES"
              "('water','Coupure d''eau','citizen','Tunis','Signalement citoyen',36.81234,10.18765,'low',1,"
              "'En attente de vérification',1700000999999,1700000999999)")
    c.execute("INSERT INTO reporters VALUES((SELECT MAX(id) FROM incidents), 1)")
    c.execute("INSERT INTO notifications(user_id,incident_id,message,created_at) VALUES(1,(SELECT MAX(id) FROM incidents),'m',1)")
    c.execute("INSERT INTO audit(ts,username,action) VALUES(1,'admin','test')")
    c.commit()
    c.close()
    return Path(path)


@pytest.fixture()
def target_url(tmp_path):
    pg = os.environ.get("AQUAPULSE_TEST_DATABASE_URL")
    if not pg:
        yield f"sqlite:///{tmp_path / 'cible.db'}"
        return
    name = f"aquapulse_test_mig_{uuid.uuid4().hex[:8]}"
    admin = create_engine(pg, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        yield make_url(pg).set(database=name).render_as_string(hide_password=False)
    finally:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _counts(url) -> dict:
    e = create_engine(url)
    with e.connect() as c:
        out = {t: c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in m2p.models.TABLE_ORDER}
    e.dispose()
    return out


def test_full_copy_matches_source_and_never_writes_source(tmp_path, target_url):
    src = _make_source(tmp_path / "source.db")
    before = _sha(src)
    r = m2p.migrate(src, target_url)
    assert r.committed and r.target_counts == r.source_counts
    assert _counts(target_url) == r.source_counts
    assert _sha(src) == before                                   # la source n'a pas bougé d'un octet
    e = create_engine(target_url)
    from alembic.script import ScriptDirectory
    head = ScriptDirectory.from_config(migrations._config()).get_current_head()
    assert migrations.current_revision(e) == head                # schéma à la dernière révision
    with e.connect() as c:
        lat = c.execute(text("SELECT lat FROM incidents WHERE place='Signalement citoyen'")).scalar()
        assert lat == pytest.approx(36.81234, abs=1e-9)           # précision des coordonnées conservée
        if e.dialect.name == "postgresql":                        # les séquences reprennent après le dernier id
            new = c.execute(text("INSERT INTO audit(ts,username,action) VALUES(2,'x','y') RETURNING id")).scalar()
            assert new == r.source_counts["audit"] + 1
    e.dispose()


def test_skip_demo_leaves_out_seed_data_and_dependents(tmp_path, target_url):
    src = _make_source(tmp_path / "source.db")
    r = m2p.migrate(src, target_url, skip_demo=True)
    assert r.expected["incidents"] == 1 and r.skipped["incidents"] == len(db._SEED)
    assert r.expected["scheduled"] == 0 and r.expected["users"] == 1
    assert r.expected["reporters"] == 1 and r.expected["notifications"] == 1 and r.expected["audit"] == 1
    assert _counts(target_url) == r.expected


def test_dry_run_writes_nothing(tmp_path, target_url):
    src = _make_source(tmp_path / "source.db")
    r = m2p.migrate(src, target_url, dry_run=True)
    assert not r.committed and r.target_counts == r.source_counts
    e = create_engine(target_url)
    with e.connect() as c:
        m2p.check_target_is_new(c)                               # toujours neuve
    e.dispose()


def test_refuses_a_target_that_is_not_new(tmp_path, target_url):
    src = _make_source(tmp_path / "source.db")
    m2p.migrate(src, target_url)
    before = _counts(target_url)
    with pytest.raises(m2p.MigrationError, match="pas neuve"):
        m2p.migrate(src, target_url)
    assert _counts(target_url) == before


def test_refuses_foreign_source(tmp_path, target_url):
    p = tmp_path / "autre.db"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, login TEXT)")
    c.close()
    with pytest.raises(m2p.MigrationError):
        m2p.migrate(p, target_url)


def test_source_is_opened_read_only(tmp_path):
    src = _make_source(tmp_path / "source.db")
    c = m2p.open_source_readonly(src)
    with pytest.raises(sqlite3.OperationalError):
        c.execute("DELETE FROM audit")
    c.close()


@pytest.mark.skipif(not REAL_V03_DB.exists(), reason="aquapulse_v2.db absent (non versionnée)")
def test_real_v03_database_dry_run(tmp_path, target_url):
    """Simulation sur une copie de aquapulse_v2.db ; l'original reste identique."""
    before = _sha(REAL_V03_DB)
    copy = tmp_path / "copie.db"
    shutil.copyfile(REAL_V03_DB, copy)
    r = m2p.migrate(copy, target_url, dry_run=True)
    assert r.target_counts == r.source_counts
    assert _sha(REAL_V03_DB) == before
