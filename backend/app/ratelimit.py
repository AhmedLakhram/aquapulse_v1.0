"""Limiteurs de débit partagés entre toutes les instances de l'API (table `rate_hits`).

AQUAPULSE_RATE_LIMIT : db (défaut) | memory (un seul processus, ex. outils en ligne de commande).
Même interface que security.RateLimiter : allow, blocked, record, clear, reset.
Les clés (IP, e-mail) sont stockées hachées. Fenêtre glissante exacte : on compte les appels des `window_s` dernières secondes.
Si la base est momentanément injoignable, on retombe sur un compteur en mémoire plutôt que de
bloquer tout le monde (et l'incident est journalisé).
"""
import hashlib
import logging
import os
import random

from . import db
from .security import RateLimiter

log = logging.getLogger("aquapulse.ratelimit")


class DbRateLimiter:
    def __init__(self, name: str, limit: int, window_s: int):
        self.name, self.limit, self.window = name, limit, window_s
        self._fallback = RateLimiter(limit, window_s)

    def _bucket(self, key: str) -> str:
        # la clé (adresse IP, e-mail) est hachée : aucune donnée personnelle en clair dans la table
        return f"{self.name}:" + hashlib.sha256(key.encode()).hexdigest()[:32]

    def _since(self) -> int:
        return db.now_ms() - self.window * 1000

    def _count(self, c, bucket: str) -> int:
        return c.execute("SELECT COUNT(*) FROM rate_hits WHERE bucket=? AND at>?", (bucket, self._since())).scalar()

    def _prune(self, c, bucket: str) -> None:
        c.execute("DELETE FROM rate_hits WHERE bucket=? AND at<=?", (bucket, self._since()))
        if random.random() < 0.01:          # ménage global de temps en temps (clés qui ne reviennent jamais)
            c.execute("DELETE FROM rate_hits WHERE at<=?", (db.now_ms() - 86_400_000,))

    def allow(self, key: str) -> bool:
        """Compte l'appel et dit s'il est autorisé."""
        b = self._bucket(key)
        try:
            with db.conn() as c:
                self._prune(c, b)
                if self._count(c, b) >= self.limit:
                    return False
                c.execute("INSERT INTO rate_hits(bucket,at) VALUES(?,?)", (b, db.now_ms()))
                return True
        except Exception:  # noqa: BLE001
            log.exception("limiteur %s : base indisponible, compteur en mémoire", self.name)
            return self._fallback.allow(key)

    def blocked(self, key: str) -> bool:
        try:
            with db.conn() as c:
                return self._count(c, self._bucket(key)) >= self.limit
        except Exception:  # noqa: BLE001
            return self._fallback.blocked(key)

    def record(self, key: str) -> None:
        try:
            with db.conn() as c:
                c.execute("INSERT INTO rate_hits(bucket,at) VALUES(?,?)", (self._bucket(key), db.now_ms()))
        except Exception:  # noqa: BLE001
            self._fallback.record(key)

    def clear(self, key: str) -> None:
        try:
            with db.conn() as c:
                c.execute("DELETE FROM rate_hits WHERE bucket=?", (self._bucket(key),))
        except Exception:  # noqa: BLE001
            pass
        self._fallback.clear(key)

    def reset(self) -> None:
        """Vide ce limiteur (tests)."""
        try:
            with db.conn() as c:
                c.execute("DELETE FROM rate_hits WHERE bucket LIKE ?", (self.name + ":%",))
        except Exception:  # noqa: BLE001 — table pas encore créée
            pass
        self._fallback.reset()


def limiter(name: str, limit: int, window_s: int):
    if os.environ.get("AQUAPULSE_RATE_LIMIT", "db") == "memory":
        return RateLimiter(limit, window_s)
    return DbRateLimiter(name, limit, window_s)
