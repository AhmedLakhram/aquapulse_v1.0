"""Mesures réelles du fonctionnement du serveur (Green IT, phase 7).

Tout est mesuré, rien n'est estimé : nombre de requêtes HTTP, durée, octets réellement envoyés (après
compression), réponses « 304 Non modifié » (cache du navigateur), requêtes SQL et leur durée, mémoire et
temps processeur du processus. Les valeurs vivent en mémoire depuis le dernier démarrage du serveur
(Render redémarre le service après un déploiement ou une mise en veille) : la page l'indique toujours.
"""
import os
import re
import threading
import time

STARTED = time.time()
_lock = threading.Lock()
_routes: dict[tuple[str, str], dict] = {}
_static = {"requests": 0, "not_modified": 0, "bytes": 0, "compressed": 0}
_sql: dict[str, dict] = {}
_sql_total = {"count": 0, "ms": 0.0}
MAX_SAMPLES = 400            # durées gardées par route (les plus récentes), pour la médiane et le 95e centile
MAX_SQL_SHAPES = 300

_ID = re.compile(r"/\d+(?=/|$)")
_SKIP_GZIP = ("/api/attachments/", "/api/beta/download/")     # photos WebP et APK : déjà compressés


def route_key(path: str) -> str:
    """/api/incidents/42/history → /api/incidents/{id}/history (regroupe les mesures sans garder les identifiants)."""
    return _ID.sub("/{id}", path)


def reset() -> None:
    """Remet les compteurs à zéro (tests)."""
    global STARTED
    with _lock:
        _routes.clear()
        _sql.clear()
        _sql_total.update(count=0, ms=0.0)
        _static.update(requests=0, not_modified=0, bytes=0, compressed=0)
        STARTED = time.time()


def record_http(method: str, path: str, status: int, ms: float, nbytes: int, compressed: bool) -> None:
    with _lock:
        if path.startswith("/static/"):
            _static["requests"] += 1
            _static["not_modified"] += status == 304
            _static["bytes"] += nbytes
            _static["compressed"] += compressed
            return
        key = (method, route_key(path) if path.startswith("/api/") else "pages")
        r = _routes.setdefault(key, {"count": 0, "errors": 0, "bytes": 0, "compressed": 0, "ms": []})
        r["count"] += 1
        r["errors"] += status >= 500
        r["bytes"] += nbytes
        r["compressed"] += compressed
        r["ms"].append(ms)
        if len(r["ms"]) > MAX_SAMPLES:
            del r["ms"][: len(r["ms"]) - MAX_SAMPLES]


def record_sql(statement: str, ms: float) -> None:
    shape = " ".join(statement.split())[:120]
    with _lock:
        _sql_total["count"] += 1
        _sql_total["ms"] += ms
        s = _sql.get(shape)
        if s is None:
            if len(_sql) >= MAX_SQL_SHAPES:
                return
            s = _sql[shape] = {"count": 0, "ms": 0.0, "max_ms": 0.0}
        s["count"] += 1
        s["ms"] += ms
        s["max_ms"] = max(s["max_ms"], ms)


def instrument_engine(engine) -> None:
    """Chronomètre chaque requête SQL (événements SQLAlchemy, aucun changement des requêtes)."""
    from sqlalchemy import event

    @event.listens_for(engine, "before_cursor_execute")
    def _before(conn, cursor, statement, parameters, context, executemany):  # noqa: ARG001
        conn.info.setdefault("_t0", []).append(time.perf_counter())

    @event.listens_for(engine, "after_cursor_execute")
    def _after(conn, cursor, statement, parameters, context, executemany):  # noqa: ARG001
        t0 = conn.info["_t0"].pop()
        record_sql(statement, (time.perf_counter() - t0) * 1000)


def _pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    v = sorted(values)
    return round(v[min(len(v) - 1, int(round(p * (len(v) - 1))))], 1)


def _memory_mb() -> float | None:
    """Mémoire résidente du processus (Linux : /proc) ; None si le système ne la donne pas."""
    try:
        with open("/proc/self/status", encoding="ascii") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024, 1)
    except OSError:
        return None
    return None


def snapshot(details: bool = False) -> dict:
    with _lock:
        routes = []
        for (method, path), r in _routes.items():
            routes.append({"method": method, "route": path, "count": r["count"], "errors": r["errors"],
                           "bytes": r["bytes"], "compressed": r["compressed"],
                           "p50_ms": _pct(r["ms"], 0.5), "p95_ms": _pct(r["ms"], 0.95)})
        all_ms = [m for r in _routes.values() for m in r["ms"]]
        total_req = sum(r["count"] for r in _routes.values())
        total_bytes = sum(r["bytes"] for r in _routes.values())
        static = dict(_static)
        sql_count, sql_ms = _sql_total["count"], _sql_total["ms"]
        slow = sorted(({"sql": k, **{kk: round(vv, 2) if isinstance(vv, float) else vv for kk, vv in v.items()}}
                       for k, v in _sql.items()), key=lambda x: -x["max_ms"])[:10] if details else None
    cpu = os.times()
    out = {
        "since": int(STARTED * 1000),
        "uptime_s": int(time.time() - STARTED),
        "http": {
            "requests": total_req, "bytes": total_bytes,
            "p50_ms": _pct(all_ms, 0.5), "p95_ms": _pct(all_ms, 0.95),
            "routes": sorted(routes, key=lambda r: -r["count"])[:15],
        },
        "static": {**static, "cache_rate": round(static["not_modified"] / static["requests"], 3) if static["requests"] else None},
        "sql": {"queries": sql_count, "total_ms": round(sql_ms, 1),
                "avg_ms": round(sql_ms / sql_count, 2) if sql_count else None},
        "process": {"memory_mb": _memory_mb(), "cpu_s": round(cpu.user + cpu.system, 1)},
    }
    if details:
        out["sql"]["slowest"] = slow
    return out


class MetricsMiddleware:
    """Middleware ASGI : mesure chaque réponse HTTP (octets réellement envoyés, après compression)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        t0 = time.perf_counter()
        state = {"status": 500, "bytes": 0, "gzip": False}

        async def _send(message):
            if message["type"] == "http.response.start":
                state["status"] = message["status"]
                state["gzip"] = any(k.lower() == b"content-encoding" for k, _ in message.get("headers", []))
            elif message["type"] == "http.response.body":
                state["bytes"] += len(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, receive, _send)
        finally:
            record_http(scope["method"], scope["path"], state["status"], (time.perf_counter() - t0) * 1000,
                        state["bytes"], state["gzip"])


class SelectiveGZip:
    """Compression gzip des réponses texte (HTML, JS, CSS, JSON), sauf photos et APK déjà compressés."""

    def __init__(self, app, minimum_size: int = 800):
        from starlette.middleware.gzip import GZipMiddleware
        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=minimum_size, compresslevel=6)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not scope["path"].startswith(_SKIP_GZIP):
            return await self.gzip(scope, receive, send)
        return await self.app(scope, receive, send)
