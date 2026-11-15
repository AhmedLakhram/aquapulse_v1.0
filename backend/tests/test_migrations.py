"""Phase 2 — SQLAlchemy + Alembic : le schéma créé par les migrations reproduit celui de la v0.3."""
import shutil
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from app import db, migrations, models
from legacy_schema import SCHEMA as LEGACY_SCHEMA

REAL_V03_DB = Path(__file__).resolve().parents[1] / "aquapulse_v2.db"


def _describe(path) -> dict:
    """Structure d'une base SQLite : colonnes, index, clés étrangères, contraintes CHECK."""
    c = sqlite3.connect(path)
    out = {}
    tables = [r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'alembic_version'")]
    for t in sorted(tables):
        # une clé primaire est toujours NOT NULL : on ne distingue pas « NOT NULL » écrit ou implicite
        cols = [(r[1], r[2].upper(), 1 if r[5] else r[3], r[4], r[5]) for r in c.execute(f"PRAGMA table_info({t})")]
        idx = []
        for r in c.execute(f"PRAGMA index_list({t})"):
            if r[1].startswith("sqlite_autoindex"):
                name = "auto"
            else:
                name = r[1]
            idx.append((name, r[2], tuple(x[2] for x in c.execute(f"PRAGMA index_info('{r[1]}')"))))
        fks = sorted((r[2], r[3], r[4], r[6]) for r in c.execute(f"PRAGMA foreign_key_list({t})"))
        sql = c.execute("SELECT sql FROM sqlite_master WHERE name=?", (t,)).fetchone()[0]
        checks = sorted(s.split("CHECK", 1)[1].strip().rstrip(",").replace(" ", "")
                        for s in sql.replace("\n", " ").split("  ") if "CHECK" in s)
        autoinc = "AUTOINCREMENT" in sql.upper()
        out[t] = {"cols": cols, "idx": sorted(idx), "fks": fks, "checks": checks, "autoinc": autoinc}
    partial = {r[0]: " ".join(r[1].split()) for r in c.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL")}
    c.close()
    out["_partial_matricule"] = partial["idx_users_matricule"].split("WHERE", 1)[1].strip()
    return out


def _alembic_db(path, revision="0001"):
    e = create_engine(f"sqlite:///{path}")
    migrations.upgrade(e, revision)
    e.dispose()


def test_revision_0001_reproduces_v03_schema(tmp_path):
    legacy = tmp_path / "legacy.db"
    c = sqlite3.connect(legacy)
    c.executescript(LEGACY_SCHEMA)
    c.close()
    new = tmp_path / "alembic.db"
    _alembic_db(new, "0001")
    a, b = _describe(legacy), _describe(new)
    assert set(a) == set(b)
    for t in a:
        if t.startswith("_"):
            continue
        assert a[t]["cols"] == b[t]["cols"], t
        assert a[t]["idx"] == b[t]["idx"], t
        assert a[t]["fks"] == b[t]["fks"], t
        assert a[t]["autoinc"] == b[t]["autoinc"], t
        assert len(a[t]["checks"]) == len(b[t]["checks"]), t
    assert a["_partial_matricule"].replace("(", "").replace(")", "") == \
        b["_partial_matricule"].replace("(", "").replace(")", "")


def test_check_constraints_still_enforced(tmp_path):
    path = tmp_path / "ck.db"
    _alembic_db(path, "head")
    c = sqlite3.connect(path)
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("INSERT INTO incidents(net,kind,src,gov,place,lat,lng,level,status,created_at,updated_at)"
                  " VALUES('gaz','x','official','Tunis','p',1,1,'low','s',0,0)")
    c.close()


def test_models_match_migrations(tmp_path):
    """models.py (référence du code) et les migrations ne doivent pas diverger."""
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    path = tmp_path / "head.db"
    _alembic_db(path, "head")
    e = create_engine(f"sqlite:///{path}")
    with e.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), models.metadata)
    e.dispose()
    assert diff == []


def test_v03_database_is_recognised_and_upgraded(tmp_path, monkeypatch):
    """Une base créée par la v0.3 (sans alembic_version) garde ses lignes et passe à la dernière révision."""
    path = tmp_path / "v03.db"
    c = sqlite3.connect(path)
    c.executescript(LEGACY_SCHEMA)
    c.execute("INSERT INTO audit(ts,username,action) VALUES(1,'x','test')")
    c.commit()
    c.close()
    monkeypatch.setattr(db, "DATABASE_URL", None)
    monkeypatch.setattr(db, "DB_PATH", str(path))
    db.init_db()
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM audit WHERE action='test'").scalar() == 1
    assert migrations.current_revision(db.engine()) == _head()


@pytest.mark.skipif(not REAL_V03_DB.exists(), reason="aquapulse_v2.db absent (non versionnée)")
def test_real_v03_database_copy_upgrades_without_loss(tmp_path, monkeypatch):
    """Sur une COPIE de aquapulse_v2.db (l'original n'est jamais ouvert en écriture)."""
    copy = tmp_path / "copie_v2.db"
    shutil.copyfile(REAL_V03_DB, copy)
    src = sqlite3.connect(f"file:{REAL_V03_DB}?mode=ro", uri=True)
    before = {t: src.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in models.LEGACY_COLUMNS}
    src.close()
    monkeypatch.setattr(db, "DATABASE_URL", None)
    monkeypatch.setattr(db, "DB_PATH", str(copy))
    monkeypatch.setenv("AQUAPULSE_SEED", "0")
    db.init_db()
    with db.conn() as c:
        after = {t: c.execute(f"SELECT COUNT(*) FROM {t}").scalar() for t in models.LEGACY_COLUMNS}
    assert after == before


def _head() -> str:
    from alembic.script import ScriptDirectory
    return ScriptDirectory.from_config(migrations._config()).get_current_head()
