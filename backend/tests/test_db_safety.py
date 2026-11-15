import sqlite3

import pytest

from app import db


def test_foreign_users_table_is_never_modified(tmp_path, monkeypatch):
    """Une base d'un autre projet (table users différente) ne doit être ni modifiée ni écrasée."""
    path = tmp_path / "other_project.db"
    raw = sqlite3.connect(path)
    raw.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, login TEXT, hash TEXT)")
    raw.execute("INSERT INTO users(login, hash) VALUES('sami', 'abc')")
    raw.commit(); raw.close()

    monkeypatch.setattr(db, "DATABASE_URL", None)   # ce test vise SQLite

    monkeypatch.setattr(db, "DB_PATH", str(path))
    with pytest.raises(db.IncompatibleDatabase) as err:
        db.init_db()
    assert "users" in str(err.value) and "AQUAPULSE_DB" in str(err.value)

    raw = sqlite3.connect(path)
    assert raw.execute("SELECT login, hash FROM users").fetchall() == [("sami", "abc")]
    tables = {r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "incidents" not in tables           # rien n'a été créé à côté
    raw.close()


def test_init_is_idempotent_on_its_own_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE_URL", None)   # ce test vise SQLite
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "ap.db"))
    monkeypatch.setenv("AQUAPULSE_ADMIN_PASSWORD", "Admin-pass-123")
    db.init_db()
    db.init_db()                                # un second démarrage ne duplique ni ne casse rien
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] == 1
        assert c.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 18
