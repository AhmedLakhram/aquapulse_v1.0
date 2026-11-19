"""EcoAlert TN — assemblage de l'application FastAPI."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import db, metrics, settings
from .realtime import hub
from .security import read_token_claims
from .routers import admin, agent, attachments, auth, beta, green, operations, public

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="EcoAlert TN API", version="1.0.0-dev", lifespan=lifespan)

# Site hébergé ailleurs que l'API (ex. Cloudflare Pages → Render) : origines listées explicitement.
if settings.cors_origins():
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins(),
        allow_credentials=True,                       # cookie HttpOnly du jeton de renouvellement
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )


# Compression gzip puis mesure des octets réellement envoyés (le dernier ajouté enveloppe les autres)
app.add_middleware(metrics.SelectiveGZip)
app.add_middleware(metrics.MetricsMiddleware)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["X-Frame-Options"] = "DENY"
    # Pages et fichiers du site : le navigateur garde sa copie mais redemande toujours si elle a changé
    # (réponse « 304 Non modifié » sans contenu). Sans cette règle, il pouvait garder un ancien script après
    # une mise à jour.
    if "cache-control" not in resp.headers and not request.url.path.startswith(("/api/", "/ws")):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


app.include_router(public.router)
app.include_router(auth.router)
app.include_router(agent.router)
app.include_router(operations.router)
app.include_router(attachments.router)
app.include_router(beta.router)
app.include_router(admin.router)
app.include_router(green.router)


def _ws_authenticate(token: str):
    """Jeton d'accès → (utilisateur actif, expiration) ; None si invalide, expiré ou compte inactif."""
    claims = read_token_claims(token)
    if not claims:
        return None
    with db.conn() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (claims[0],)).fetchone()
    if not row or row["status"] != "active":
        return None
    return db.row_to_user(row), float(claims[1])


def _ws_origin_allowed(ws: WebSocket) -> bool:
    """Navigateurs : l'origine doit être le site lui-même ou une origine CORS déclarée."""
    origin = ws.headers.get("origin")
    if not origin:
        return True                                   # client non navigateur (application mobile, tests)
    host = ws.headers.get("host", "")
    same = origin.split("://", 1)[-1] == host
    return same or origin in settings.cors_origins()


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    if not _ws_origin_allowed(ws):
        await ws.close(code=1008)
        return
    client = await hub.connect(ws)
    if not client:
        return
    try:
        await ws.send_json({"type": "hello", "auth": False})
        while True:
            raw = await ws.receive_text()
            await hub.handle(client, raw, _ws_authenticate)
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(ws)


# ---------- Pages web ----------
def _page(name: str):
    return lambda: FileResponse(FRONTEND_DIR / name)


app.add_api_route("/", _page("index.html"), include_in_schema=False)
app.add_api_route("/carte", _page("carte.html"), include_in_schema=False)
app.add_api_route("/electricite", _page("electricite.html"), include_in_schema=False)
app.add_api_route("/eau", _page("eau.html"), include_in_schema=False)
app.add_api_route("/ia", _page("ia.html"), include_in_schema=False)
app.add_api_route("/interruptions", _page("interruptions.html"), include_in_schema=False)
app.add_api_route("/a-propos", _page("apropos.html"), include_in_schema=False)
app.add_api_route("/login", _page("login.html"), include_in_schema=False)
app.add_api_route("/agent", _page("agent.html"), include_in_schema=False)
app.add_api_route("/admin", _page("admin.html"), include_in_schema=False)
app.add_api_route("/mobile-app", _page("mobile-app.html"), include_in_schema=False)
app.add_api_route("/green-impact", _page("green.html"), include_in_schema=False)

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
