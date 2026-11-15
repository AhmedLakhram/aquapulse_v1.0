"""Base SQLite : schéma, accès et données de démonstration."""
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from . import settings
from .security import hash_password

DB_PATH = os.environ.get("AQUAPULSE_DB", str(Path(__file__).resolve().parent.parent / "aquapulse.db"))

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


def now_ms() -> int:
    return int(time.time() * 1000)


@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def audit(c, username: str, action: str, target: str | None = None, detail: str | None = None) -> None:
    c.execute(
        "INSERT INTO audit(ts,username,action,target,detail) VALUES(?,?,?,?,?)",
        (now_ms(), username, action, target, detail),
    )


def _columns(c, table: str) -> list[str]:
    return [r[1] for r in c.execute(f"PRAGMA table_info({table})")]


class IncompatibleDatabase(RuntimeError):
    """La base contient déjà une table du même nom mais d'une autre structure."""


def _assert_compatible(c) -> None:
    """Ne modifie jamais une table existante. Si une table AquaPulse (users, incidents, …) existe déjà
    avec d'autres colonnes — base d'un autre projet, ou ancienne version —, on s'arrête avec un message clair
    plutôt que d'écraser ou de corrompre des données."""
    ref = sqlite3.connect(":memory:")
    ref.executescript(SCHEMA)
    for (table,) in ref.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        expected = {r[1] for r in ref.execute(f"PRAGMA table_info({table})")}
        actual = set(_columns(c, table))
        if actual and actual != expected:
            raise IncompatibleDatabase(
                f"La table « {table} » de la base {DB_PATH} existe déjà avec une autre structure "
                f"(colonnes : {', '.join(sorted(actual))}). AquaPulse n'y touche pas. "
                "Utilisez un fichier dédié (variable AQUAPULSE_DB=chemin/aquapulse.db) "
                "ou, si c'est une ancienne base de démonstration AquaPulse, supprimez-la.")
    ref.close()


def init_db() -> None:
    settings.check()
    with conn() as c:
        c.execute("PRAGMA journal_mode=WAL")
        _assert_compatible(c)
        c.executescript(SCHEMA)
        if settings.seed_enabled():
            if c.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 0:
                seed_incidents(c)
        seed_admin(c)
        if os.environ.get("AQUAPULSE_DEMO_USERS") == "1":
            seed_demo_users(c)


def insert_user(c, email, name, password, role, status="active", matricule=None, govs="") -> int:
    h, s = hash_password(password)
    cur = c.execute(
        """INSERT INTO users(email,name,pw_hash,salt,role,matricule,status,govs,created_at)
           VALUES(?,?,?,?,?,?,?,?,?)""",
        (email, name, h, s, role, matricule, status, govs, now_ms()),
    )
    return cur.lastrowid


def seed_admin(c) -> None:
    """Le compte administrateur n'existe que par cette création (jamais par inscription publique)."""
    if c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
        return
    email = os.environ.get("AQUAPULSE_ADMIN_EMAIL", "admin@aquapulse.tn").strip().lower()
    pwd = os.environ.get("AQUAPULSE_ADMIN_PASSWORD")
    if not pwd and settings.is_strict():
        # En production on n'imprime jamais de mot de passe dans les logs (visibles sur Render).
        raise settings.ConfigError(
            "Aucun administrateur n'existe encore : définissez AQUAPULSE_ADMIN_EMAIL et "
            "AQUAPULSE_ADMIN_PASSWORD pour le premier démarrage, puis retirez AQUAPULSE_ADMIN_PASSWORD.")
    generated = not pwd
    pwd = pwd or secrets.token_urlsafe(12)
    insert_user(c, email, "Administrateur", pwd, "admin")
    if generated:
        print("\n[AquaPulse] Compte administrateur créé")
        print(f"[AquaPulse]   e-mail        : {email}")
        print(f"[AquaPulse]   mot de passe  : {pwd}   (affiché une seule fois)\n")


def seed_demo_users(c) -> None:
    """Comptes d'essai (AQUAPULSE_DEMO_USERS=1), chacun avec son propre mot de passe aléatoire."""
    demo = [
        ("citoyen@demo.tn", "Citoyen Démo", "citizen", None),
        ("agent.steg@demo.tn", "Agent STEG Démo", "steg", "STEG-00001"),
        ("agent.sonede@demo.tn", "Agent SONEDE Démo", "sonede", "SONEDE-00001"),
    ]
    for email, name, role, matricule in demo:
        if c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            continue
        pwd = secrets.token_urlsafe(9)
        insert_user(c, email, name, pwd, role, "active", matricule)
        print(f"[AquaPulse] Compte de démonstration : {email}  /  {pwd}")


# (net, kind, src, gov, place, lat, lng, level, users, eta, status, description, agent, prob, âge en heures)
_SEED = [
    ("elec", "Coupure d'électricité", "official", "Tunis", "Lac 2", 36.837, 10.236, "high", 142, "Rétablissement vers 18:30", "En cours d'intervention", "Défaut sur un câble moyenne tension. Équipe STEG sur place.", "STEG", None, 3),
    ("water", "Fuite sur conduite", "confirmed", "Ariana", "Ennasr", 36.862, 10.165, "mid", 38, "Réparation sous 5 h", "Équipe en route", "Fuite sur conduite principale DN200, baisse de pression dans le quartier.", "SONEDE", None, 6),
    ("elec", "Coupure d'électricité", "citizen", "Sfax", "Sakiet Ezzit", 34.8, 10.75, "mid", 17, "Non estimé", "En attente de vérification", "Plusieurs habitants signalent une coupure depuis le milieu de matinée.", None, None, 2),
    ("water", "Coupure d'eau", "official", "Sousse", "Hammam Sousse", 35.86, 10.595, "high", 210, "Retour de l'eau vers 20:00", "En cours d'intervention", "Remplacement d'une vanne de réseau, coupure d'eau potable.", "SONEDE", None, 4),
    ("elec", "Coupure d'électricité", "confirmed", "Nabeul", "Hammamet", 36.4, 10.616, "mid", 64, "Rétablissement vers 16:00", "Équipe en route", "Incident sur poste de transformation confirmé par la STEG.", "STEG", None, 5),
    ("water", "Fuite d'eau", "citizen", "Bizerte", "Menzel Bourguiba", 37.153, 9.786, "low", 5, "Non estimé", "Signalé", "Fuite visible sur la chaussée, signalée par 5 utilisateurs distincts.", None, None, 1),
    ("elec", "Coupure d'électricité", "official", "Gabès", "Gabès Ville", 33.888, 10.098, "high", 320, "Rétablissement vers 22:00", "En cours d'intervention", "Défaillance d'un départ HTA, délestage ciblé.", "STEG", None, 8),
    ("water", "Baisse de pression", "confirmed", "Kairouan", "Kairouan Sud", 35.65, 10.09, "mid", 90, "Retour à la normale sous 24 h", "En cours d'analyse", "Pression insuffisante suite à une panne de station de pompage.", "SONEDE", None, 12),
    ("elec", "Risque de surcharge (prévision)", "ai", "Sousse", "Zone littorale", 35.83, 10.64, "mid", 0, "Fenêtre estimée : 18h–21h", "Prévision expérimentale", "Demande élevée attendue avec la chaleur. Indice de risque : 62/100.", None, 62, 1),
    ("water", "Risque de fuite (prévision)", "ai", "Tunis", "Mutuelleville", 36.82, 10.17, "low", 0, "Sur 48 h", "Prévision expérimentale", "Anomalie de pression détectée sur ce secteur. Indice de risque : 41/100.", None, 41, 2),
    ("elec", "Coupure d'électricité", "citizen", "Médenine", "Zarzis", 33.504, 11.112, "low", 8, "Non estimé", "Signalé", "Coupure localisée sur quelques rues.", None, None, 3),
    ("water", "Coupure d'eau", "official", "Gafsa", "Gafsa Nord", 34.44, 8.78, "mid", 120, "Retour vers 14:00", "En cours d'intervention", "Travaux sur la conduite d'adduction.", "SONEDE", None, 9),
    ("elec", "Coupure d'électricité", "confirmed", "Jendouba", "Tabarka", 36.954, 8.758, "mid", 75, "Rétablissement sous 3 h", "Équipe en route", "Arbre tombé sur ligne basse tension après intempéries.", "STEG", None, 2),
    ("water", "Fuite d'eau", "confirmed", "Monastir", "Skanes", 35.757, 10.79, "low", 20, "Réparation sous 8 h", "Planifié", "Fuite sur branchement confirmée par SONEDE.", "SONEDE", None, 20),
    ("elec", "Coupure d'électricité", "citizen", "Kasserine", "Sbeitla", 35.23, 9.12, "low", 6, "Non estimé", "Signalé", "Coupure signalée par plusieurs habitants.", None, None, 30),
    ("water", "Coupure d'eau", "citizen", "Ben Arous", "Mégrine", 36.77, 10.23, "mid", 24, "Non estimé", "En attente de vérification", "Absence d'eau signalée dans plusieurs immeubles.", None, None, 3),
    ("elec", "Risque de délestage (prévision)", "ai", "Sfax", "Grand Sfax", 34.74, 10.76, "high", 0, "Pic attendu 19h–21h", "Prévision expérimentale", "Pic de demande probable. Indice de risque : 71/100. Non confirmé.", None, 71, 1),
    ("water", "Baisse de pression", "official", "Tozeur", "Nefta", 33.873, 7.877, "low", 45, "Normal sous 6 h", "En cours d'intervention", "Maintenance de la station de pompage.", "SONEDE", None, 5),
]

_SEED_SCHEDULED = [
    ("elec", "Tunis", "El Menzah / El Manar", 36.84, 10.15, 24, 4, "Maintenance du réseau HTA"),
    ("water", "Sfax", "Sfax Sud", 34.72, 10.73, 48, 8, "Remplacement de canalisations"),
    ("elec", "Nabeul", "Kelibia", 36.847, 11.094, 72, 4, "Élagage et contrôle des lignes"),
    ("water", "Bizerte", "Ras Jebel", 37.217, 10.12, 96, 7, "Raccordement d'une nouvelle conduite"),
]


def seed_incidents(c) -> None:
    now = now_ms()
    for (net, kind, src, gov, place, lat, lng, level, users, eta, status, desc, agent, prob, age_h) in _SEED:
        t = now - age_h * 3600_000
        c.execute(
            """INSERT INTO incidents(net,kind,src,gov,place,lat,lng,level,users,eta,status,description,agent,prob,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (net, kind, src, gov, place, lat, lng, level, users, eta, status, desc, agent, prob, t, t),
        )
    for (net, gov, place, lat, lng, start_in_h, dur_h, why) in _SEED_SCHEDULED:
        s = now + start_in_h * 3600_000
        c.execute(
            "INSERT INTO scheduled(net,gov,place,starts_at,ends_at,why,lat,lng,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (net, gov, place, s, s + dur_h * 3600_000, why, lat, lng, now),
        )


def row_to_incident(r) -> dict:
    return {
        "id": r["id"], "net": r["net"], "kind": r["kind"], "src": r["src"], "gov": r["gov"],
        "place": r["place"], "lat": r["lat"], "lng": r["lng"], "level": r["level"],
        "users": r["users"], "eta": r["eta"], "status": r["status"], "desc": r["description"],
        "agent": r["agent"], "prob": r["prob"], "t": r["created_at"], "updated": r["updated_at"],
    }


def row_to_public_incident(r, citizen_origin: bool) -> dict:
    """Version publique d'un incident. Si l'incident vient d'un signalement citoyen
    (même s'il a été confirmé depuis par un agent), la position est floutée."""
    from .geo import blur
    d = row_to_incident(r)
    if citizen_origin:
        d["lat"], d["lng"] = blur(d["lat"], d["lng"])
        d["approx"] = True
    else:
        d["approx"] = False
    return d


# Colonne à ajouter aux SELECT publics pour savoir si un incident vient de signalements citoyens
CITIZEN_ORIGIN_SQL = ("(i.src = 'citizen' OR EXISTS(SELECT 1 FROM reporters rp WHERE rp.incident_id = i.id))"
                      " AS citizen_origin")


def row_to_scheduled(r) -> dict:
    return {
        "id": r["id"], "net": r["net"], "gov": r["gov"], "place": r["place"],
        "starts_at": r["starts_at"], "ends_at": r["ends_at"], "why": r["why"],
        "lat": r["lat"], "lng": r["lng"],
    }


def row_to_user(r) -> dict:
    return {
        "id": r["id"], "email": r["email"], "name": r["name"], "role": r["role"],
        "matricule": r["matricule"], "status": r["status"],
        "govs": [g for g in r["govs"].split(",") if g],
        "created_at": r["created_at"], "reviewed_by": r["reviewed_by"],
        "reviewed_at": r["reviewed_at"], "review_note": r["review_note"],
    }
