"""AquaPulse TN — assemblage de l'application FastAPI."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import db, settings
from .realtime import hub
from .routers import admin, agent, attachments, auth, operations, public

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="AquaPulse TN API", version="1.0.0-dev", lifespan=lifespan)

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


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["X-Frame-Options"] = "DENY"
    return resp


app.include_router(public.router)
app.include_router(auth.router)
app.include_router(agent.router)
app.include_router(operations.router)
app.include_router(attachments.router)
app.include_router(admin.router)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await hub.connect(ws)
    try:
        await ws.send_json({"type": "hello"})
        while True:
            await ws.receive_text()   # messages entrants ignorés (maintien de la connexion)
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

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
