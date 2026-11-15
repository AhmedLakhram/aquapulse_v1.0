"""Mots de passe, jetons signés et limitation de débit."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

# En production, définir AQUAPULSE_SECRET (sinon les jetons expirent à chaque redémarrage).
SECRET = os.environ.get("AQUAPULSE_SECRET") or secrets.token_hex(32)
TOKEN_TTL = 8 * 3600


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return digest, salt


def verify_password(password: str, pw_hash: str, salt: str) -> bool:
    return hmac.compare_digest(hash_password(password, salt)[0], pw_hash)


def _sign(payload: str) -> str:
    return hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()


def make_token(uid: int) -> str:
    """Le jeton ne contient que l'identifiant : rôle et statut sont relus en base à chaque requête,
    donc une suspension ou un changement de rôle prend effet immédiatement."""
    body = {"u": uid, "exp": int(time.time()) + TOKEN_TTL}
    payload = base64.urlsafe_b64encode(json.dumps(body).encode()).decode()
    return f"{payload}.{_sign(payload)}"


def read_token(token: str) -> int | None:
    try:
        payload, sig = token.rsplit(".", 1)
        if not hmac.compare_digest(sig, _sign(payload)):
            return None
        body = json.loads(base64.urlsafe_b64decode(payload.encode()))
        if body["exp"] < time.time():
            return None
        return int(body["u"])
    except Exception:
        return None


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
