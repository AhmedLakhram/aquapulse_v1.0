"""Accès à la base : SQLAlchemy 2 (SQLite en local, PostgreSQL en staging/production).

- Le schéma est décrit dans `models.py` et créé/mis à jour par Alembic (`migrations/`).
- `conn()` ouvre une transaction. Les requêtes restent écrites en SQL (`?` comme marqueur de paramètre),
  communes à SQLite et PostgreSQL ; elles passeront progressivement en SQLAlchemy Core/ORM (phase 3).
"""
import os
import re
import secrets
import time
import warnings
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy import exc as sa_exc
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError  # noqa: F401  (réexporté pour les routeurs)
from sqlalchemy.pool import NullPool

from . import models, settings
from .security import hash_password

BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_PATH = os.environ.get("AQUAPULSE_DB", str(BACKEND_DIR / "aquapulse.db"))
# PostgreSQL : postgresql+psycopg://utilisateur:motdepasse@hote:5432/base (jamais écrit dans le code)
DATABASE_URL = os.environ.get("AQUAPULSE_DATABASE_URL") or None


def database_url() -> str:
    return DATABASE_URL or f"sqlite:///{DB_PATH}"


def display_url() -> str:
    """URL sans mot de passe, pour les messages."""
    from sqlalchemy.engine import make_url
    return make_url(database_url()).render_as_string(hide_password=True)


_engines: dict[str, Engine] = {}


def _sqlite_pragmas(dbapi_conn, _record):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


def engine() -> Engine:
    url = database_url()
    if url not in _engines:
        if url.startswith("sqlite"):
            # NullPool : une connexion par transaction, comme en v0.3 (pas de fichier gardé ouvert)
            e = create_engine(url, poolclass=NullPool, connect_args={"timeout": 10})
            event.listen(e, "connect", _sqlite_pragmas)
        else:
            # prepare_threshold=None : pas de requêtes préparées côté serveur, incompatibles avec le
            # « pooler » de Supabase (PgBouncer en mode transaction, port 6543)
            e = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5,
                              connect_args={"prepare_threshold": None} if "+psycopg" in url else {})
        from .metrics import instrument_engine
        instrument_engine(e)                    # durée de chaque requête SQL (page Green Impact)
        _engines[url] = e
    return _engines[url]


class Row(dict):
    """Ligne de résultat : accès par nom (r["email"]) et par position (r[0]), comme sqlite3.Row."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class Result:
    def __init__(self, res):
        self._res = res
        self._rows = None if not res.returns_rows else [Row(m) for m in res.mappings()]

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows or [])

    def __iter__(self):
        return iter(self._rows or [])

    def scalar(self):
        r = self.fetchone()
        return r[0] if r is not None else None

    @property
    def rowcount(self):
        return self._res.rowcount


_QMARK = re.compile(r"\?")


class Conn:
    """Enveloppe d'une connexion SQLAlchemy qui garde l'interface de sqlite3 utilisée par les routeurs."""

    def __init__(self, sa_conn: Connection):
        self.sa = sa_conn
        self._after: list = []

    def after_commit(self, fn) -> None:
        """Action lancée seulement si la transaction est validée (ex. événement temps réel)."""
        self._after.append(fn)

    def execute(self, sql, params=()):
        if not isinstance(sql, str):
            return Result(self.sa.execute(sql, params or {}))
        if isinstance(params, dict):
            return Result(self.sa.execute(text(sql), params))
        params = list(params)
        names = iter(range(len(params)))
        stmt = _QMARK.sub(lambda _: f":p{next(names)}", sql)
        return Result(self.sa.execute(text(stmt), {f"p{i}": v for i, v in enumerate(params)}))

    def insert(self, sql: str, params=()) -> int:
        """INSERT … qui renvoie l'identifiant créé (RETURNING id : SQLite ≥ 3.35 et PostgreSQL)."""
        return self.execute(sql + " RETURNING id", params).scalar()

    @property
    def dialect(self) -> str:
        return self.sa.dialect.name


def now_ms() -> int:
    return int(time.time() * 1000)


@contextmanager
def conn():
    """Transaction : validée à la sortie du bloc, annulée en cas d'erreur."""
    with engine().begin() as sa_conn:
        c = Conn(sa_conn)
        yield c
    for fn in c._after:                     # transaction validée
        fn()


def audit(c, username: str, action: str, target: str | None = None, detail: str | None = None) -> None:
    c.execute(
        "INSERT INTO audit(ts,username,action,target,detail) VALUES(?,?,?,?,?)",
        (now_ms(), username, action, target, detail),
    )


class IncompatibleDatabase(RuntimeError):
    """La base contient déjà une table du même nom mais d'une autre structure."""


def _existing_columns(e: Engine) -> dict[str, set[str]]:
    insp = inspect(e)
    names = set(insp.get_table_names())
    with warnings.catch_warnings():
        # types PostGIS (geography) inconnus de SQLAlchemy : seuls les noms de colonnes nous intéressent
        warnings.filterwarnings("ignore", message="Did not recognize type", category=sa_exc.SAWarning)
        return {t: {c["name"] for c in insp.get_columns(t)} for t in models.metadata.tables if t in names}


def _assert_compatible(e: Engine) -> dict[str, set[str]]:
    """Ne modifie jamais une table étrangère. Si une table EcoAlert (users, incidents, …) existe déjà
    avec d'autres colonnes — base d'un autre projet —, on s'arrête avec un message clair plutôt que
    d'écraser ou de corrompre des données. Une table est reconnue si elle contient au moins les colonnes
    de la v0.3 et rien d'autre que des colonnes connues d'EcoAlert."""
    existing = _existing_columns(e)
    for table, actual in existing.items():
        declared = set(models.metadata.tables[table].c.keys())
        expected = declared | models.POSTGRES_ONLY.get(table, set())      # colonnes PostGIS calculées
        legacy = set(models.LEGACY_COLUMNS.get(table, declared))
        if not (legacy <= actual <= expected):
            raise IncompatibleDatabase(
                f"La table « {table} » de la base {display_url()} existe déjà avec une autre structure "
                f"(colonnes : {', '.join(sorted(actual))}). EcoAlert n'y touche pas. "
                "Utilisez un fichier dédié (variable AQUAPULSE_DB=chemin/aquapulse.db) "
                "ou, si c'est une ancienne base de démonstration EcoAlert, supprimez-la.")
    return existing


def migrate(e: Engine | None = None) -> None:
    """Met le schéma à jour avec Alembic. Une base créée par la v0.3 (sans table alembic_version)
    est reconnue et marquée « révision 0001 » avant la mise à jour."""
    from . import migrations
    e = e or engine()
    existing = _assert_compatible(e)
    legacy = set(models.LEGACY_COLUMNS)
    if existing and not migrations.current_revision(e):
        present = set(existing)
        if present != legacy or any(existing[t] != set(models.LEGACY_COLUMNS[t]) for t in legacy):
            raise IncompatibleDatabase(
                f"La base {display_url()} contient une partie seulement des tables EcoAlert "
                f"({', '.join(sorted(present))}) et aucune version de schéma. EcoAlert n'y touche pas.")
        migrations.stamp(e, "0001")
    migrations.upgrade(e)


def init_db() -> None:
    settings.check()
    e = engine()
    _assert_compatible(e)          # avant toute écriture, même le mode WAL
    if e.dialect.name == "sqlite":
        with e.connect() as c:
            c.exec_driver_sql("PRAGMA journal_mode=WAL")
    migrate(e)
    with conn() as c:
        if settings.seed_enabled():
            if c.execute("SELECT COUNT(*) FROM incidents").scalar() == 0:
                seed_incidents(c)
        seed_admin(c)
        if os.environ.get("AQUAPULSE_DEMO_USERS") == "1":
            seed_demo_users(c)
        from . import boundaries
        if boundaries.enabled():
            boundaries.load(c)          # limites administratives réelles, une seule fois


def insert_user(c, email, name, password, role, status="active", matricule=None, govs="",
                email_verified=False) -> int:
    h, s = hash_password(password)
    return c.insert(
        """INSERT INTO users(email,name,pw_hash,salt,role,matricule,status,govs,created_at,email_verified)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (email, name, h, s, role, matricule, status, govs, now_ms(), 1 if email_verified else 0),
    )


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
    insert_user(c, email, "Administrateur", pwd, "admin", email_verified=True)   # adresse choisie par l'exploitant
    if generated:
        print("\n[EcoAlert] Compte administrateur créé")
        print(f"[EcoAlert]   e-mail        : {email}")
        print(f"[EcoAlert]   mot de passe  : {pwd}   (affiché une seule fois)\n")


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
        insert_user(c, email, name, pwd, role, "active", matricule, email_verified=True)
        print(f"[EcoAlert] Compte de démonstration : {email}  /  {pwd}")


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
    from .workflow import LABELS, legacy_state
    now = now_ms()
    for (net, kind, src, gov, place, lat, lng, level, users, eta, status, desc, agent, prob, age_h) in _SEED:
        t = now - age_h * 3600_000
        state = legacy_state(status, src)
        c.execute(
            """INSERT INTO incidents(net,kind,src,gov,place,lat,lng,level,users,eta,status,state,description,agent,prob,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (net, kind, src, gov, place, lat, lng, level, users, eta, LABELS[state], state, desc, agent, prob, t, t),
        )
    for (net, gov, place, lat, lng, start_in_h, dur_h, why) in _SEED_SCHEDULED:
        s = now + start_in_h * 3600_000
        c.execute(
            "INSERT INTO scheduled(net,gov,place,starts_at,ends_at,why,lat,lng,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (net, gov, place, s, s + dur_h * 3600_000, why, lat, lng, now),
        )


def row_to_incident(r) -> dict:
    from .workflow import LABELS
    return {
        "id": r["id"], "net": r["net"], "kind": r["kind"], "src": r["src"], "gov": r["gov"],
        "place": r["place"], "lat": r["lat"], "lng": r["lng"], "level": r["level"],
        "users": r["users"], "eta": r["eta"], "eta_at": r["eta_at"], "state": r["state"],
        "delegation": r["delegation"],
        "status": LABELS.get(r["state"], r["status"]), "desc": r["description"],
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
        "email_verified": bool(r["email_verified"]), "mfa_enabled": bool(r["mfa_enabled"]),
    }
