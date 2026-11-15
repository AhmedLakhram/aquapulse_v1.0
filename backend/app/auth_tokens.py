"""Jetons de renouvellement (sessions) et jetons envoyés par e-mail — logique séparée des routes.

Renouvellement (refresh) :
- chaque connexion ouvre une « famille » ; chaque utilisation remplace le jeton par un nouveau (rotation) ;
- un jeton déjà remplacé qui revient = vol probable : toute la famille est révoquée (déconnexion forcée) ;
- changement de mot de passe, suspension ou déconnexion : révocation.
"""
import secrets

from . import db
from .security import REFRESH_TTL, new_opaque_token, token_digest

VERIFY_TTL_MS = 48 * 3600_000
RESET_TTL_MS = 3600_000


class RefreshError(Exception):
    """Jeton absent, inconnu, expiré ou révoqué."""


def issue_refresh(c, uid: int, family: str | None = None) -> str:
    token, digest = new_opaque_token()
    now = db.now_ms()
    c.execute("INSERT INTO refresh_tokens(user_id,token_hash,family,created_at,expires_at) VALUES(?,?,?,?,?)",
              (uid, digest, family or secrets.token_hex(16), now, now + REFRESH_TTL * 1000))
    return token


def rotate_refresh(c, token: str) -> tuple[int, str]:
    """Renvoie (identifiant de l'utilisateur, nouveau jeton)."""
    row = c.execute("SELECT * FROM refresh_tokens WHERE token_hash=?", (token_digest(token),)).fetchone()
    now = db.now_ms()
    if not row:
        raise RefreshError
    if row["revoked_at"] is not None:
        # réutilisation d'un ancien jeton : on coupe toute la chaîne
        c.execute("UPDATE refresh_tokens SET revoked_at=? WHERE family=? AND revoked_at IS NULL", (now, row["family"]))
        raise RefreshError
    if row["expires_at"] < now:
        raise RefreshError
    c.execute("UPDATE refresh_tokens SET revoked_at=? WHERE id=?", (now, row["id"]))
    return row["user_id"], issue_refresh(c, row["user_id"], row["family"])


def revoke_refresh(c, token: str) -> None:
    row = c.execute("SELECT family FROM refresh_tokens WHERE token_hash=?", (token_digest(token),)).fetchone()
    if row:
        c.execute("UPDATE refresh_tokens SET revoked_at=? WHERE family=? AND revoked_at IS NULL",
                  (db.now_ms(), row["family"]))


def revoke_all(c, uid: int) -> None:
    c.execute("UPDATE refresh_tokens SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL", (db.now_ms(), uid))


def create_link_token(c, uid: int, purpose: str) -> str:
    """Lien à usage unique (vérification d'e-mail ou mot de passe oublié). Les liens précédents du même
    type pour ce compte deviennent invalides."""
    now = db.now_ms()
    c.execute("UPDATE auth_tokens SET used_at=? WHERE user_id=? AND purpose=? AND used_at IS NULL", (now, uid, purpose))
    token, digest = new_opaque_token()
    ttl = VERIFY_TTL_MS if purpose == "verify_email" else RESET_TTL_MS
    c.execute("INSERT INTO auth_tokens(user_id,purpose,token_hash,created_at,expires_at) VALUES(?,?,?,?,?)",
              (uid, purpose, digest, now, now + ttl))
    return token


def consume_link_token(c, token: str, purpose: str) -> int | None:
    row = c.execute("SELECT * FROM auth_tokens WHERE token_hash=? AND purpose=?",
                    (token_digest(token), purpose)).fetchone()
    now = db.now_ms()
    if not row or row["used_at"] is not None or row["expires_at"] < now:
        return None
    c.execute("UPDATE auth_tokens SET used_at=? WHERE id=?", (now, row["id"]))
    return row["user_id"]
