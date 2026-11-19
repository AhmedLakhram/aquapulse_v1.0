"""Phase 7 : Green Impact (mesures réelles) et détection d'anomalies explicable."""
from pathlib import Path

from fastapi import APIRouter, Depends, Query

from .. import anomalies, db, green, metrics
from ..deps import require

router = APIRouter()
FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend"
agent_only = require("steg", "sonede", "admin")
admin_only = require("admin")


@router.get("/api/green")
def green_impact(days: int = Query(90, ge=7, le=365)):
    """Indicateurs publics des réseaux (incidents réels). Aucune position ni donnée personnelle ; rien
    d'estimé (les volumes non mesurés valent None). Les mesures du site et du serveur sont réservées à
    l'administrateur (/api/admin/green/server)."""
    now = db.now_ms()
    with db.conn() as c:
        water = green.water_impact(c, days, now)
        elec = green.energy_impact(c, days, now)
    return {"days": days, "generated_at": now, "water": water, "elec": elec}


@router.get("/api/admin/green/server")
def green_server_details(admin: dict = Depends(admin_only)):
    """Sobriété numérique (administrateur seulement) : mesures du serveur avec les requêtes SQL les plus
    lentes, poids réel des pages, photos stockées."""
    with db.conn() as c:
        photos = green.photo_stats(c)
    return {**metrics.snapshot(details=True), **green.page_weights(FRONTEND_DIR), "photos": photos}


@router.get("/api/agent/anomalies")
def agent_anomalies(user: dict = Depends(agent_only)):
    """Anomalies du réseau et du périmètre de l'agent (toutes pour l'administrateur)."""
    nets = {"steg": ["elec"], "sonede": ["water"]}.get(user["role"], ["elec", "water"])
    with db.conn() as c:
        return anomalies.detect(c, nets, user["govs"] or None)
