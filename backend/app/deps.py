"""Dépendances communes : utilisateur courant, rôles, périmètre, limiteurs de débit."""
from fastapi import Depends, Header, HTTPException, Request

from . import db
from .ratelimit import limiter
from .security import hash_password, read_token

report_limiter = limiter("report", 10, 3600)       # signalements / heure / compte
login_limiter = limiter("login", 10, 60)          # tentatives / minute / IP
login_fail_limiter = limiter("login_fail", 5, 900)     # échecs / 15 min / e-mail
register_limiter = limiter("register", 20, 3600)     # inscriptions / heure / IP
email_limiter = limiter("email", 5, 3600)         # e-mails (vérification, mot de passe) : par IP et par adresse
refresh_limiter = limiter("refresh", 60, 60)        # renouvellements de session / minute / IP
upload_limiter = limiter("upload", 30, 3600)      # photos envoyées / heure / compte
ALL_LIMITERS = (report_limiter, login_limiter, login_fail_limiter, register_limiter, email_limiter, refresh_limiter,
                upload_limiter)

# Sert à faire le même travail de calcul quand l'e-mail n'existe pas (anti-énumération par le temps de réponse)
DUMMY_HASH = hash_password("mot-de-passe-factice-pour-le-timing")


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def current_user(authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentification requise")
    uid = read_token(authorization[7:])
    if uid is None:
        raise HTTPException(401, "Session invalide ou expirée")
    with db.conn() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not row:
        raise HTTPException(401, "Session invalide ou expirée")
    if row["status"] != "active":
        raise HTTPException(403, "Ce compte n'est pas actif")
    return db.row_to_user(row)


def require(*roles: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Accès refusé pour votre type de compte")
        return user
    return dep


def check_scope(user: dict, net: str, gov: str) -> None:
    """Un agent STEG ne touche qu'à l'électricité, un agent SONEDE qu'à l'eau,
    et seulement dans son périmètre géographique s'il en a un. L'admin n'a pas de limite de réseau."""
    role = user["role"]
    if role not in ("steg", "sonede", "admin"):
        raise HTTPException(403, "Accès refusé pour votre type de compte")
    if (role == "steg" and net != "elec") or (role == "sonede" and net != "water"):
        raise HTTPException(403, "Action non autorisée pour votre organisme")
    if user["govs"] and gov not in user["govs"]:
        raise HTTPException(403, "Hors de votre périmètre géographique")


def agent_label(user: dict) -> str:
    return {"steg": "STEG", "sonede": "SONEDE", "admin": "Administration"}.get(user["role"], "—")
