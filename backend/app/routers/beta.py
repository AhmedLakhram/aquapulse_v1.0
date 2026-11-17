"""Bêta privée Android : testeurs, versions de l'APK, liens de téléchargement signés, retours.

Règle du projet : AUCUNE publication sur Google Play ni sur l'App Store. L'APK n'est donné qu'aux
testeurs acceptés par l'administrateur, par un lien signé valable LINK_TTL secondes et lié au testeur.

Lien : /api/beta/download/{version}?u={utilisateur}&e={expiration}&s={signature}
- signature = HMAC-SHA256 (clé dérivée de AQUAPULSE_SECRET) de « version:utilisateur:expiration » ;
- refusé si la signature est fausse, si le lien a expiré, si le testeur a été retiré ou la version dépubliée ;
- chaque téléchargement est enregistré (version, testeur, date, adresse IP hachée).
Le lien peut servir plusieurs fois pendant sa courte durée (reprise d'un téléchargement interrompu).
"""
import hashlib
import logging
import hmac
import os
import time
import zipfile
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator

from .. import db, security, storage
from ..deps import client_ip, current_user, require

router = APIRouter()
log = logging.getLogger("aquapulse.beta")
admin_only = require("admin")
LINK_TTL = int(os.environ.get("AQUAPULSE_BETA_LINK_TTL", "600"))           # 10 minutes
APK_MAX = int(os.environ.get("AQUAPULSE_APK_MAX_MB", "100")) * 1024 * 1024
APK_TYPES = ("application/vnd.android.package-archive", "application/octet-stream")


# ---------- Signature des liens ----------
def _key() -> bytes:
    return hashlib.sha256(("aquapulse-beta-download:" + security.SECRET).encode()).digest()


def sign(release_id: int, user_id: int, exp: int) -> str:
    return hmac.new(_key(), f"{release_id}:{user_id}:{exp}".encode(), hashlib.sha256).hexdigest()


def signed_link(release_id: int, user_id: int, now: int | None = None) -> tuple[str, int]:
    exp = int(now or time.time()) + LINK_TTL
    return f"/api/beta/download/{release_id}?u={user_id}&e={exp}&s={sign(release_id, user_id, exp)}", exp


# ---------- Schémas ----------
class BetaRequestIn(BaseModel):
    note: str = Field(default="", max_length=300)


class FeedbackIn(BaseModel):
    release_id: int | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    message: str = Field(min_length=3, max_length=2000)
    device: str = Field(default="", max_length=120)

    @field_validator("message", "device", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class TesterIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)


class TesterPatch(BaseModel):
    status: Literal["active", "revoked"]


class ReleasePatch(BaseModel):
    published: bool | None = None
    notes: str | None = Field(default=None, max_length=2000)


class FeedbackPatch(BaseModel):
    status: Literal["new", "read", "closed"]


# ---------- Mise en forme ----------
def release_to_dict(r, downloads: int | None = None) -> dict:
    d = {"id": r["id"], "platform": r["platform"], "version_name": r["version_name"], "version_code": r["version_code"],
         "size": r["size"], "sha256": r["sha256"], "notes": r["notes"], "published": bool(r["published"]),
         "created_at": r["created_at"], "published_at": r["published_at"]}
    if downloads is not None:
        d["downloads"] = downloads
    return d


def tester_to_dict(r) -> dict:
    return {"id": r["id"], "user_id": r["user_id"], "email": r["email"], "name": r["name"], "role": r["role"],
            "status": r["status"], "note": r["note"], "requested_at": r["requested_at"],
            "reviewed_by": r["reviewed_by"], "reviewed_at": r["reviewed_at"]}


def _tester(c, user_id: int):
    return c.execute("SELECT * FROM beta_testers WHERE user_id=?", (user_id,)).fetchone()


# ---------- Public : empreinte de la dernière version (affichée sur /mobile-app) ----------
@router.get("/api/beta/latest")
def latest():
    """Version publiée la plus récente : numéro et empreinte SHA-256 (pour vérifier l'APK), jamais le fichier."""
    with db.conn() as c:
        r = c.execute("SELECT * FROM app_releases WHERE published=1 ORDER BY version_code DESC LIMIT 1").fetchone()
    if not r:
        return {"available": False}
    return {"available": True, "version_name": r["version_name"], "version_code": r["version_code"],
            "sha256": r["sha256"], "size": r["size"], "published_at": r["published_at"]}


# ---------- Testeurs ----------
@router.post("/api/beta/request", status_code=201)
def request_access(body: BetaRequestIn, user: dict = Depends(current_user)):
    now = db.now_ms()
    with db.conn() as c:
        t = _tester(c, user["id"])
        if t and t["status"] == "active":
            return {"status": "active"}
        if t and t["status"] == "revoked":
            raise HTTPException(403, "Votre accès à la bêta a été retiré. Contactez l'administrateur.")
        if not t:
            c.insert("INSERT INTO beta_testers(user_id,status,note,requested_at,created_at) VALUES(?,?,?,?,?)",
                     (user["id"], "requested", body.note.strip(), now, now))
            db.audit(c, user["email"], "beta.request", str(user["id"]))
    return {"status": "requested"}


@router.get("/api/beta/me")
def my_beta(user: dict = Depends(current_user)):
    with db.conn() as c:
        t = _tester(c, user["id"])
        status = t["status"] if t else None
        releases = []
        if status == "active":
            releases = [release_to_dict(r) for r in c.execute(
                "SELECT * FROM app_releases WHERE published=1 ORDER BY version_code DESC LIMIT 10")]
    return {"status": status, "releases": releases}


@router.get("/api/beta/releases/{release_id}/link")
def download_link(release_id: int, user: dict = Depends(current_user)):
    with db.conn() as c:
        t = _tester(c, user["id"])
        if not t or t["status"] != "active":
            raise HTTPException(403, "Réservé aux testeurs acceptés de la bêta")
        r = c.execute("SELECT * FROM app_releases WHERE id=? AND published=1", (release_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Version introuvable")
    url, exp = signed_link(release_id, user["id"])
    return {"url": url, "expires_at": exp * 1000, "sha256": r["sha256"], "version_name": r["version_name"]}


@router.get("/api/beta/download/{release_id}")
def download(release_id: int, request: Request, u: int = Query(...), e: int = Query(...), s: str = Query(..., max_length=64)):
    """Téléchargement par lien signé (sans en-tête de connexion : le lien s'ouvre dans le navigateur du téléphone)."""
    if not hmac.compare_digest(s, sign(release_id, u, e)):
        raise HTTPException(403, "Lien de téléchargement invalide")
    if e < time.time():
        raise HTTPException(410, "Lien de téléchargement expiré : demandez-en un nouveau")
    with db.conn() as c:
        t = _tester(c, u)
        if not t or t["status"] != "active":
            raise HTTPException(403, "Accès à la bêta retiré")
        r = c.execute("SELECT * FROM app_releases WHERE id=? AND published=1", (release_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Version introuvable")
        c.execute("INSERT INTO app_downloads(release_id,user_id,at,ip_hash) VALUES(?,?,?,?)",
                  (release_id, u, db.now_ms(), hashlib.sha256(client_ip(request).encode()).hexdigest()[:32]))
    store = storage.backend()
    filename = f"ecoalert-tn-{r['version_name']}.apk"
    if hasattr(store, "signed_url"):
        # Supabase : redirection vers une URL signée du bucket privé, valable 5 minutes
        return RedirectResponse(store.signed_url(r["storage_key"], 300, filename), status_code=302,
                                headers={"Cache-Control": "private, no-store"})
    path = store.local_path(r["storage_key"])
    if not path.exists():
        raise HTTPException(404, "Fichier absent du stockage")
    return FileResponse(path, media_type="application/vnd.android.package-archive",
                        filename=filename,
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/api/beta/feedback", status_code=201)
def feedback(body: FeedbackIn, user: dict = Depends(current_user)):
    with db.conn() as c:
        t = _tester(c, user["id"])
        if not t or t["status"] != "active":
            raise HTTPException(403, "Réservé aux testeurs acceptés de la bêta")
        if body.release_id is not None and not c.execute(
                "SELECT 1 FROM app_releases WHERE id=? AND published=1", (body.release_id,)).fetchone():
            raise HTTPException(422, "Version inconnue")
        fid = c.insert("INSERT INTO app_feedback(release_id,user_id,rating,message,device,status,created_at) VALUES(?,?,?,?,?,'new',?)",
                       (body.release_id, user["id"], body.rating, body.message, body.device, db.now_ms()))
    return {"id": fid}


# ---------- Administration ----------
@router.get("/api/admin/beta/testers")
def list_testers(admin: dict = Depends(admin_only)):
    with db.conn() as c:
        return [tester_to_dict(r) for r in c.execute(
            """SELECT b.*, u.email, u.name, u.role FROM beta_testers b JOIN users u ON u.id=b.user_id
               ORDER BY CASE b.status WHEN 'requested' THEN 0 WHEN 'active' THEN 1 ELSE 2 END, b.created_at DESC""")]


@router.post("/api/admin/beta/testers", status_code=201)
def add_tester(body: TesterIn, admin: dict = Depends(admin_only)):
    now = db.now_ms()
    with db.conn() as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (body.email.strip().lower(),)).fetchone()
        if not u or u["status"] != "active":
            raise HTTPException(404, "Aucun compte actif avec cette adresse")
        t = _tester(c, u["id"])
        if t:
            c.execute("UPDATE beta_testers SET status='active', reviewed_by=?, reviewed_at=? WHERE id=?",
                      (admin["email"], now, t["id"]))
        else:
            c.insert("INSERT INTO beta_testers(user_id,status,reviewed_by,reviewed_at,created_at) VALUES(?,?,?,?,?)",
                     (u["id"], "active", admin["email"], now, now))
        db.audit(c, admin["email"], "beta.tester.add", str(u["id"]), u["email"])
        return tester_to_dict(c.execute(
            "SELECT b.*, u.email, u.name, u.role FROM beta_testers b JOIN users u ON u.id=b.user_id WHERE b.user_id=?",
            (u["id"],)).fetchone())


@router.patch("/api/admin/beta/testers/{tester_id}")
def update_tester(tester_id: int, body: TesterPatch, admin: dict = Depends(admin_only)):
    with db.conn() as c:
        t = c.execute("SELECT * FROM beta_testers WHERE id=?", (tester_id,)).fetchone()
        if not t:
            raise HTTPException(404, "Testeur introuvable")
        c.execute("UPDATE beta_testers SET status=?, reviewed_by=?, reviewed_at=? WHERE id=?",
                  (body.status, admin["email"], db.now_ms(), tester_id))
        db.audit(c, admin["email"], f"beta.tester.{body.status}", str(t["user_id"]))
        return tester_to_dict(c.execute(
            "SELECT b.*, u.email, u.name, u.role FROM beta_testers b JOIN users u ON u.id=b.user_id WHERE b.id=?",
            (tester_id,)).fetchone())


def _check_apk(path) -> None:
    """Un APK est une archive ZIP qui contient AndroidManifest.xml et du code (classes*.dex)."""
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
    except (zipfile.BadZipFile, OSError):
        raise HTTPException(422, "Ce fichier n'est pas un APK (archive invalide)") from None
    if "AndroidManifest.xml" not in names or not any(n.startswith("classes") and n.endswith(".dex") for n in names):
        raise HTTPException(422, "Ce fichier n'est pas un APK (AndroidManifest.xml ou classes.dex manquant)")


@router.post("/api/admin/beta/releases", status_code=201)
async def upload_release(request: Request, version_name: str = Query(min_length=1, max_length=40, pattern=r"^[0-9A-Za-z.+-]+$"),
                         version_code: int = Query(ge=1, le=2_100_000_000), notes: str = Query("", max_length=2000),
                         admin: dict = Depends(admin_only)):
    """Envoi de l'APK signé (corps brut). La version n'est PAS publiée : à faire après vérification."""
    ctype = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if ctype not in APK_TYPES:
        raise HTTPException(415, "Type attendu : application/vnd.android.package-archive")
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > APK_MAX:
        raise HTTPException(413, "APK trop lourd")
    with db.conn() as c:
        if c.execute("SELECT 1 FROM app_releases WHERE platform='android' AND version_code=?", (version_code,)).fetchone():
            raise HTTPException(409, "Ce numéro de version (versionCode) existe déjà")
    store = storage.backend()
    tmp = store.temp_path()
    h, size = hashlib.sha256(), 0
    try:
        with open(tmp, "wb") as f:                      # écrit en flux : jamais tout l'APK en mémoire
            async for chunk in request.stream():
                size += len(chunk)
                if size > APK_MAX:
                    raise HTTPException(413, "APK trop lourd")
                h.update(chunk)
                f.write(chunk)
        if size == 0:
            raise HTTPException(422, "Fichier vide")
        _check_apk(tmp)
        key = storage.new_key("apk")
        try:
            store.put_file(key, tmp)
        except storage.StorageError as e:
            log.warning("envoi d'APK refusé par le stockage : %s", e)
            raise HTTPException(413 if e.too_large else 502, str(e)) from None
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    try:
        with db.conn() as c:
            rid = c.insert(
                """INSERT INTO app_releases(platform,version_name,version_code,storage_key,size,sha256,notes,published,created_by,created_at)
                   VALUES('android',?,?,?,?,?,?,0,?,?)""",
                (version_name, version_code, key, size, h.hexdigest(), notes.strip(), admin["email"], db.now_ms()))
            db.audit(c, admin["email"], "beta.release.upload", str(rid), f"{version_name} ({version_code})")
            return release_to_dict(c.execute("SELECT * FROM app_releases WHERE id=?", (rid,)).fetchone(), 0)
    except Exception:
        store.delete(key)
        raise


@router.get("/api/admin/beta/releases")
def list_releases(admin: dict = Depends(admin_only)):
    with db.conn() as c:
        counts = {r["release_id"]: r["n"] for r in c.execute(
            "SELECT release_id, COUNT(*) n FROM app_downloads GROUP BY release_id")}
        return [release_to_dict(r, counts.get(r["id"], 0))
                for r in c.execute("SELECT * FROM app_releases ORDER BY version_code DESC")]


@router.patch("/api/admin/beta/releases/{release_id}")
def update_release(release_id: int, body: ReleasePatch, admin: dict = Depends(admin_only)):
    with db.conn() as c:
        r = c.execute("SELECT * FROM app_releases WHERE id=?", (release_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Version introuvable")
        published = r["published"] if body.published is None else int(body.published)
        notes = r["notes"] if body.notes is None else body.notes.strip()
        pub_at = r["published_at"] or (db.now_ms() if published else None)
        c.execute("UPDATE app_releases SET published=?, notes=?, published_at=? WHERE id=?",
                  (published, notes, pub_at, release_id))
        if body.published is not None and bool(body.published) != bool(r["published"]):
            db.audit(c, admin["email"], "beta.release." + ("publish" if published else "unpublish"), str(release_id),
                     r["version_name"])
        return release_to_dict(c.execute("SELECT * FROM app_releases WHERE id=?", (release_id,)).fetchone())


@router.get("/api/admin/beta/feedback")
def list_feedback(status: Literal["new", "read", "closed"] | None = None, admin: dict = Depends(admin_only)):
    sql, args = """SELECT f.*, u.email, r.version_name FROM app_feedback f
                   LEFT JOIN users u ON u.id=f.user_id LEFT JOIN app_releases r ON r.id=f.release_id""", []
    if status:
        sql += " WHERE f.status=?"
        args.append(status)
    with db.conn() as c:
        return [{"id": r["id"], "release": r["version_name"], "email": r["email"], "rating": r["rating"],
                 "message": r["message"], "device": r["device"], "status": r["status"], "created_at": r["created_at"]}
                for r in c.execute(sql + " ORDER BY f.created_at DESC LIMIT 500", args)]


@router.patch("/api/admin/beta/feedback/{feedback_id}")
def update_feedback(feedback_id: int, body: FeedbackPatch, admin: dict = Depends(admin_only)):
    with db.conn() as c:
        if not c.execute("SELECT 1 FROM app_feedback WHERE id=?", (feedback_id,)).fetchone():
            raise HTTPException(404, "Retour introuvable")
        c.execute("UPDATE app_feedback SET status=? WHERE id=?", (body.status, feedback_id))
    return {"id": feedback_id, "status": body.status}
