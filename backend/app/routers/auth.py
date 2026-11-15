"""Inscription, connexion et espace personnel."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request

from .. import db
from ..deps import (DUMMY_HASH, client_ip, current_user, login_fail_limiter, login_limiter,
                    register_limiter)
from ..schemas import LoginIn, RegisterAgentIn, RegisterIn
from ..security import make_token, verify_password

router = APIRouter()


@router.post("/api/auth/register", status_code=201)
def register_citizen(body: RegisterIn, request: Request):
    """Compte citoyen : actif immédiatement (pas de vérification d'e-mail pour l'instant)."""
    if not register_limiter.allow(client_ip(request)):
        raise HTTPException(429, "Trop de créations de compte. Réessayez plus tard.")
    try:
        with db.conn() as c:
            if c.execute("SELECT 1 FROM users WHERE email=?", (body.email,)).fetchone():
                raise HTTPException(409, "Un compte existe déjà avec cet e-mail")
            uid = db.insert_user(c, body.email, body.name, body.password, "citizen")
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Un compte existe déjà avec cet e-mail")
    return {"id": uid, "status": "active", "message": "Compte créé. Vous pouvez vous connecter."}


@router.post("/api/auth/register-agent", status_code=201)
def register_agent(body: RegisterAgentIn, request: Request):
    """Demande de compte agent : matricule obligatoire, compte en attente jusqu'à validation par l'administrateur."""
    if not register_limiter.allow(client_ip(request)):
        raise HTTPException(429, "Trop de demandes. Réessayez plus tard.")
    try:
        with db.conn() as c:
            if c.execute("SELECT 1 FROM users WHERE email=?", (body.email,)).fetchone():
                raise HTTPException(409, "Un compte existe déjà avec cet e-mail")
            if c.execute("SELECT 1 FROM users WHERE role=? AND matricule=? AND status!='rejected'",
                         (body.org, body.matricule)).fetchone():
                raise HTTPException(409, "Ce matricule est déjà associé à un compte")
            uid = db.insert_user(c, body.email, body.name, body.password, body.org, "pending", body.matricule)
            db.audit(c, body.email, "agent.register", str(uid), f"{body.org} {body.matricule}")
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Compte ou matricule déjà enregistré")
    return {"id": uid, "status": "pending",
            "message": "Demande envoyée. Votre compte sera activé après validation par l'administrateur."}


@router.post("/api/auth/login")
def login(body: LoginIn, request: Request):
    if not login_limiter.allow(client_ip(request)):
        raise HTTPException(429, "Trop de tentatives. Patientez une minute.")
    if login_fail_limiter.blocked(body.email):
        raise HTTPException(429, "Trop d'échecs pour ce compte. Réessayez dans 15 minutes.")
    with db.conn() as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (body.email,)).fetchone()
    if u:
        ok = verify_password(body.password, u["pw_hash"], u["salt"])
    else:
        verify_password(body.password, *DUMMY_HASH)
        ok = False
    if not ok:
        login_fail_limiter.record(body.email)
        raise HTTPException(401, "E-mail ou mot de passe incorrect")
    login_fail_limiter.clear(body.email)
    # Le statut n'est révélé qu'avec le bon mot de passe
    if u["status"] == "pending":
        raise HTTPException(403, "Votre compte est en attente de validation par l'administrateur.")
    if u["status"] == "rejected":
        raise HTTPException(403, "Votre demande de compte a été refusée. Contactez l'administrateur.")
    if u["status"] == "suspended":
        raise HTTPException(403, "Ce compte est suspendu. Contactez l'administrateur.")
    return {"token": make_token(u["id"]), "user": _public(db.row_to_user(u))}


def _public(u: dict) -> dict:
    return {k: u[k] for k in ("id", "email", "name", "role", "status", "govs", "matricule")}


@router.get("/api/me")
def me(user: dict = Depends(current_user)):
    return _public(user)


@router.get("/api/me/reports")
def my_reports(user: dict = Depends(current_user)):
    with db.conn() as c:
        rows = c.execute(
            """SELECT i.* FROM incidents i JOIN reporters r ON r.incident_id=i.id
               WHERE r.user_id=? ORDER BY i.created_at DESC LIMIT 100""", (user["id"],))
        # un incident regroupé peut porter la position d'un autre citoyen : floutée aussi
        return [db.row_to_public_incident(r, True) for r in rows]


@router.get("/api/me/notifications")
def my_notifications(user: dict = Depends(current_user)):
    with db.conn() as c:
        rows = c.execute(
            "SELECT id, incident_id, message, created_at, is_read FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 50",
            (user["id"],))
        return [{"id": r["id"], "incident_id": r["incident_id"], "message": r["message"],
                 "created_at": r["created_at"], "read": bool(r["is_read"])} for r in rows]


@router.post("/api/me/notifications/read")
def mark_notifications_read(user: dict = Depends(current_user)):
    with db.conn() as c:
        c.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (user["id"],))
    return {"ok": True}
