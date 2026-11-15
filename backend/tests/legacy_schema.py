"""Schéma SQL exact de la v0.3 (ancien db.SCHEMA), gardé comme référence pour les tests de migration."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS incidents(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  net TEXT NOT NULL CHECK(net IN ('elec','water')),
  kind TEXT NOT NULL,
  src TEXT NOT NULL CHECK(src IN ('official','confirmed','citizen','ai')),
  gov TEXT NOT NULL,
  place TEXT NOT NULL,
  lat REAL NOT NULL,
  lng REAL NOT NULL,
  level TEXT NOT NULL CHECK(level IN ('low','mid','high')),
  users INTEGER NOT NULL DEFAULT 0,
  eta TEXT NOT NULL DEFAULT 'Non estimé',
  status TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  agent TEXT,
  prob INTEGER,
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inc_lookup ON incidents(src, net, created_at);
CREATE TABLE IF NOT EXISTS reporters(
  incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  PRIMARY KEY(incident_id, user_id)
);
CREATE TABLE IF NOT EXISTS notifications(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  incident_id INTEGER,
  message TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  is_read INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, is_read);
CREATE TABLE IF NOT EXISTS scheduled(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  net TEXT NOT NULL CHECK(net IN ('elec','water')),
  gov TEXT NOT NULL,
  place TEXT NOT NULL,
  starts_at INTEGER NOT NULL,
  ends_at INTEGER NOT NULL,
  why TEXT NOT NULL,
  lat REAL NOT NULL,
  lng REAL NOT NULL,
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  pw_hash TEXT NOT NULL,
  salt TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('citizen','steg','sonede','admin')),
  matricule TEXT,
  status TEXT NOT NULL CHECK(status IN ('active','pending','rejected','suspended')),
  govs TEXT NOT NULL DEFAULT '',
  created_at INTEGER NOT NULL,
  reviewed_by TEXT,
  reviewed_at INTEGER,
  review_note TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_matricule ON users(role, matricule)
  WHERE matricule IS NOT NULL AND status != 'rejected';
CREATE TABLE IF NOT EXISTS audit(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts INTEGER NOT NULL,
  username TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT,
  detail TEXT
);
"""
