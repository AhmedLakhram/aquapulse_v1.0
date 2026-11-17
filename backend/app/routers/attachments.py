"""Photos des incidents : envoi contrôlé, stockage privé, lecture selon les droits.

Envoi : POST /api/incidents/{id}/attachments avec le fichier BRUT comme corps de la requête
(Content-Type: image/jpeg | image/png | image/webp), pas de formulaire multipart.
"""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from .. import db, media, storage, workflow
from ..deps import check_scope, current_user, upload_limiter
from ..realtime import incident_event, notify

router = APIRouter()
AGENT_ROLES = ("steg", "sonede", "admin")
MAX_PER_INCIDENT = 20
MAX_PER_CITIZEN = 5


def _to_dict(r) -> dict:
    return {"id": r["id"], "incident_id": r["incident_id"], "mime": r["mime"], "size": r["size"],
            "width": r["width"], "height": r["height"], "visibility": r["visibility"], "caption": r["caption"],
            "uploader_role": r["uploader_role"], "created_at": r["created_at"],
            "url": f"/api/attachments/{r['id']}/file"}


def _access(c, incident_id: int, user: dict) -> tuple:
    """(incident, rôle d'accès) : 'agent' (périmètre vérifié) ou 'reporter'. Sinon 403/404."""
    row = c.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Incident introuvable")
    if user["role"] in AGENT_ROLES:
        check_scope(user, row["net"], row["gov"])
        return row, "agent"
    if c.execute("SELECT 1 FROM reporters WHERE incident_id=? AND user_id=?", (incident_id, user["id"])).fetchone():
        return row, "reporter"
    raise HTTPException(403, "Photos réservées aux personnes ayant signalé cet incident")


async def _read_body(request: Request) -> bytes:
    """Lit le corps en s'arrêtant dès que la limite est dépassée (pas de chargement d'un fichier énorme)."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > media.MAX_BYTES:
        raise HTTPException(413, "Photo trop lourde (8 Mo au maximum)")
    chunks, total = [], 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > media.MAX_BYTES:
            raise HTTPException(413, "Photo trop lourde (8 Mo au maximum)")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/api/incidents/{incident_id}/attachments", status_code=201)
async def upload(incident_id: int, request: Request, visibility: Literal["agents", "reporters"] = "agents",
                 caption: str = "", user: dict = Depends(current_user)):
    if len(caption) > 200:
        raise HTTPException(422, "Légende trop longue (200 caractères au maximum)")
    if not upload_limiter.allow(f"u{user['id']}"):
        raise HTTPException(429, "Trop de photos envoyées. Réessayez plus tard.")
    with db.conn() as c:                    # contrôle des droits AVANT de lire le fichier
        row, access = _access(c, incident_id, user)
        if row["src"] == "ai":
            raise HTTPException(409, "Une prévision IA n'est pas un incident")
        if access == "reporter":
            if row["state"] in workflow.CLOSED:
                raise HTTPException(409, "Cet incident est clos : faites un nouveau signalement si le problème continue")
            visibility = "agents"           # photo d'un citoyen : jamais montrée aux autres citoyens
            mine = c.execute("SELECT COUNT(*) FROM attachments WHERE incident_id=? AND uploader_id=?",
                             (incident_id, user["id"])).scalar()
            if mine >= MAX_PER_CITIZEN:
                raise HTTPException(409, f"{MAX_PER_CITIZEN} photos au maximum par personne pour un incident")
        if c.execute("SELECT COUNT(*) FROM attachments WHERE incident_id=?", (incident_id,)).scalar() >= MAX_PER_INCIDENT:
            raise HTTPException(409, f"{MAX_PER_INCIDENT} photos au maximum par incident")

    data = await _read_body(request)
    ctype = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    try:
        img = media.clean_image(data, ctype)
    except media.MediaError as e:
        raise HTTPException(415 if "Format" in str(e) else 422, str(e)) from None

    key = storage.new_key(img["ext"])
    store = storage.backend()
    try:
        store.put(key, img["data"])
    except storage.StorageError as e:
        raise HTTPException(413 if e.too_large else 502, str(e)) from None
    try:
        with db.conn() as c:
            aid = c.insert(
                """INSERT INTO attachments(incident_id,uploader_id,uploader_role,storage_key,mime,size,width,height,sha256,visibility,caption,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (incident_id, user["id"], user["role"], key, img["mime"], img["size"], img["width"], img["height"],
                 img["sha256"], visibility, caption.strip(), db.now_ms()))
            workflow.record(c, incident_id, user, "update", changes={"photo": [None, aid]})
            db.audit(c, user["email"], "attachment.upload", str(aid), f"incident {incident_id}")
            out = _to_dict(c.execute("SELECT * FROM attachments WHERE id=?", (aid,)).fetchone())
    except Exception:
        store.delete(key)                   # pas de fichier orphelin si l'écriture en base échoue
        raise
    notify(incident_event("attachment_added", row), "agents")
    return out


@router.get("/api/incidents/{incident_id}/attachments")
def list_attachments(incident_id: int, user: dict = Depends(current_user)):
    with db.conn() as c:
        _, access = _access(c, incident_id, user)
        if access == "agent":
            rows = c.execute("SELECT * FROM attachments WHERE incident_id=? ORDER BY created_at, id", (incident_id,))
        else:
            rows = c.execute("""SELECT * FROM attachments WHERE incident_id=? AND (uploader_id=? OR visibility='reporters')
                                ORDER BY created_at, id""", (incident_id, user["id"]))
        return [_to_dict(r) for r in rows]


def _get_visible(c, attachment_id: int, user: dict):
    a = c.execute("SELECT * FROM attachments WHERE id=?", (attachment_id,)).fetchone()
    if not a:
        raise HTTPException(404, "Photo introuvable")
    _, access = _access(c, a["incident_id"], user)
    if access == "reporter" and a["uploader_id"] != user["id"] and a["visibility"] != "reporters":
        raise HTTPException(404, "Photo introuvable")
    return a, access


@router.get("/api/attachments/{attachment_id}/file")
def get_file(attachment_id: int, user: dict = Depends(current_user)):
    with db.conn() as c:
        a, _ = _get_visible(c, attachment_id, user)
    try:
        data = storage.backend().get(a["storage_key"])
    except FileNotFoundError:
        raise HTTPException(404, "Fichier absent du stockage") from None
    return Response(data, media_type=a["mime"], headers={
        "Cache-Control": "private, max-age=300",
        "Content-Disposition": f'inline; filename="aquapulse-{a["id"]}.{a["mime"].split("/")[1]}"',
        "X-Content-Type-Options": "nosniff",
    })


@router.delete("/api/attachments/{attachment_id}", status_code=204)
def delete_attachment(attachment_id: int, user: dict = Depends(current_user)):
    """Auteur de la photo, agents habilités (modération) ou administrateur."""
    with db.conn() as c:
        a, access = _get_visible(c, attachment_id, user)
        if access != "agent" and a["uploader_id"] != user["id"]:
            raise HTTPException(403, "Vous ne pouvez supprimer que vos propres photos")
        c.execute("DELETE FROM attachments WHERE id=?", (attachment_id,))
        workflow.record(c, a["incident_id"], user, "update", changes={"photo": [attachment_id, None]})
        db.audit(c, user["email"], "attachment.delete", str(attachment_id), f"incident {a['incident_id']}")
    storage.backend().delete(a["storage_key"])
    return Response(status_code=204)
