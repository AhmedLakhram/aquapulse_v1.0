"""Mots de passe, jetons d'accès (JWT), jetons à usage unique, double authentification, limitation de débit.

- Mots de passe : Argon2id. Les anciens hachages PBKDF2-SHA256 (v0.3) restent valides et sont remplacés
  par un hachage Argon2 à la connexion suivante (`needs_rehash`).
- Jeton d'accès : JWT HS256 de 15 minutes, signé avec AQUAPULSE_SECRET. Il ne contient que l'identifiant :
  rôle et statut sont relus en base à chaque requête (une suspension prend effet immédiatement).
- Jetons de renouvellement et liens envoyés par e-mail : 32 octets aléatoires ; seule leur empreinte
  SHA-256 est enregistrée en base.
"""
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# En production, AQUAPULSE_SECRET est obligatoire (settings.check) ; en local une clé aléatoire suffit.
SECRET = os.environ.get("AQUAPULSE_SECRET") or secrets.token_hex(32)
ACCESS_TTL = int(os.environ.get("AQUAPULSE_ACCESS_TTL", 15 * 60))            # secondes
REFRESH_TTL = int(os.environ.get("AQUAPULSE_REFRESH_TTL", 30 * 24 * 3600))   # secondes
JWT_ALG = "HS256"
JWT_ISSUER = "aquapulse-tn"

_ph = PasswordHasher()          # Argon2id, paramètres recommandés par argon2-cffi


# ---------- Mots de passe ----------
def hash_password(password: str) -> tuple[str, str]:
    """Renvoie (hachage, sel). Avec Argon2 le sel est inclus dans le hachage : la colonne salt reste vide."""
    return _ph.hash(password), ""


def _pbkdf2(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()


def verify_password(password: str, pw_hash: str, salt: str) -> bool:
    if pw_hash.startswith("$argon2"):
        try:
            return _ph.verify(pw_hash, password)
        except (VerificationError, InvalidHashError):
            return False
    try:                                            # ancien format v0.3
        return hmac.compare_digest(_pbkdf2(password, salt), pw_hash)
    except ValueError:
        return False


def needs_rehash(pw_hash: str) -> bool:
    return not pw_hash.startswith("$argon2") or _ph.check_needs_rehash(pw_hash)


# ---------- Jeton d'accès (JWT) ----------
def make_token(uid: int) -> str:
    now = int(time.time())
    body = {"sub": str(uid), "iat": now, "exp": now + ACCESS_TTL, "iss": JWT_ISSUER, "typ": "access"}
    return jwt.encode(body, SECRET, algorithm=JWT_ALG)


def read_token_claims(token: str) -> tuple[int, int] | None:
    """(identifiant, expiration en secondes) d'un jeton d'accès valide, sinon None."""
    try:
        body = jwt.decode(token, SECRET, algorithms=[JWT_ALG], issuer=JWT_ISSUER,
                          options={"require": ["exp", "iat", "sub", "iss"]})
        if body.get("typ") != "access":
            return None
        return int(body["sub"]), int(body["exp"])
    except (jwt.PyJWTError, ValueError, TypeError):
        return None


def read_token(token: str) -> int | None:
    claims = read_token_claims(token)
    return claims[0] if claims else None


# ---------- Jetons opaques (renouvellement, liens e-mail) ----------
def new_opaque_token() -> tuple[str, str]:
    """Renvoie (jeton à donner au client, empreinte à stocker)."""
    t = secrets.token_urlsafe(32)
    return t, token_digest(t)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---------- Double authentification (TOTP, RFC 6238) ----------
MFA_ISSUER = "AquaPulse TN"


def new_mfa_secret() -> str:
    return pyotp.random_base32()


def mfa_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=MFA_ISSUER)


def verify_mfa(secret: str | None, code: str | None) -> bool:
    if not secret or not code:
        return False
    code = code.strip().replace(" ", "")
    if not (code.isdigit() and len(code) == 6):
        return False
    return pyotp.TOTP(secret).verify(code, valid_window=1)     # tolère ±30 s de décalage d'horloge


# ---------- Limitation de débit (mémoire du processus) ----------
class RateLimiter:
    def __init__(self, limit: int, window_s: int):
        self.limit, self.window = limit, window_s
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, key: str, now: float) -> deque:
        q = self._hits[key]
        while q and q[0] < now - self.window:
            q.popleft()
        return q

    def allow(self, key: str) -> bool:
        """Compte l'appel et dit s'il est autorisé."""
        now = time.time()
        with self._lock:
            q = self._prune(key, now)
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True

    def blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._prune(key, time.time())) >= self.limit

    def record(self, key: str) -> None:
        with self._lock:
            self._prune(key, time.time()).append(time.time())

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
