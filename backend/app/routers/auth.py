"""Inscription, connexion, sessions, vérification d'e-mail, mot de passe oublié, double authentification,
et espace personnel."""
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response

from .. import auth_tokens, db, mailer, settings
from ..deps import (DUMMY_HASH, client_ip, current_user, email_limiter, login_fail_limiter, login_limiter,
                    refresh_limiter, register_limiter, require)
from ..schemas import (DeleteAccountIn, EmailIn, LoginIn, MfaCodeIn, MfaDisableIn, RefreshIn, RegisterAgentIn, RegisterIn,
                       ResetPasswordIn, TokenIn)
from ..security import (ACCESS_TTL, REFRESH_TTL, hash_password, make_token, mfa_uri, needs_rehash,
                        new_mfa_secret, verify_mfa, verify_password)

router = APIRouter()
REFRESH_COOKIE = "ap_refresh"
COOKIE_PATH = "/api/auth"
privileged = require("steg", "sonede", "admin")


# ---------- Outils ----------
def _set_refresh_cookie(resp: Response, token: str) -> None:
    resp.set_cookie(REFRESH_COOKIE, token, max_age=REFRESH_TTL, path=COOKIE_PATH, httponly=True,
                    secure=settings.cookie_secure(), samesite=settings.cookie_samesite())


def _clear_refresh_cookie(resp: Response) -> None:
    resp.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH, httponly=True,
                       secure=settings.cookie_secure(), samesite=settings.cookie_samesite())


def _session(resp: Response, user_row, refresh: str, mobile: bool) -> dict:
    """Réponse de connexion / renouvellement. Web : jeton de renouvellement en cookie HttpOnly (illisible par
    JavaScript). Mobile : dans la réponse, à garder dans le stockage sécurisé du téléphone."""
    access = make_token(user_row["id"])
    out = {"token": access, "access_token": access, "token_type": "bearer", "expires_in": ACCESS_TTL,
           "user": _public(db.row_to_user(user_row))}
    if mobile:
        out["refresh_token"] = refresh
    else:
        _set_refresh_cookie(resp, refresh)
    return out


def _send_verification(uid: int, email: str, name: str) -> None:
    with db.conn() as c:
        token = auth_tokens.create_link_token(c, uid, "verify_email")
    mailer.send_safely(email, *mailer.verification_email(name, f"{settings.public_url()}/login?verify={token}"))


def _registered_message() -> str:
    if settings.email_verification_required():
        return "Compte créé. Ouvrez le lien envoyé à votre adresse e-mail pour l'activer."
    return "Compte créé. Vous pouvez vous connecter."


def _status_error(u) -> HTTPException | None:
    if u["status"] == "pending":
        return HTTPException(403, "Votre compte est en attente de validation par l'administrateur.")
    if u["status"] == "rejected":
        return HTTPException(403, "Votre demande de compte a été refusée. Contactez l'administrateur.")
    if u["status"] == "suspended":
        return HTTPException(403, "Ce compte est suspendu. Contactez l'administrateur.")
    if settings.email_verification_required() and not u["email_verified"]:
        return HTTPException(403, {"code": "email_unverified", "message":
                                   "Adresse e-mail non vérifiée. Ouvrez le lien reçu par e-mail "
                                   "ou demandez un nouvel envoi."})
    return None


def _public(u: dict) -> dict:
    return {k: u[k] for k in ("id", "email", "name", "role", "status", "govs", "matricule",
                              "email_verified", "mfa_enabled")}


# ---------- Inscription ----------
@router.post("/api/auth/register", status_code=201)
def register_citizen(body: RegisterIn, request: Request):
    """Compte citoyen : actif, avec vérification de l'adresse e-mail (obligatoire en production)."""
    if not register_limiter.allow(client_ip(request)):
        raise HTTPException(429, "Trop de créations de compte. Réessayez plus tard.")
    try:
        with db.conn() as c:
            if c.execute("SELECT 1 FROM users WHERE email=?", (body.email,)).fetchone():
                raise HTTPException(409, "Un compte existe déjà avec cet e-mail")
            uid = db.insert_user(c, body.email, body.name, body.password, "citizen")
    except db.IntegrityError:
        raise HTTPException(409, "Un compte existe déjà avec cet e-mail")
    _send_verification(uid, body.email, body.name)
    return {"id": uid, "status": "active", "email_verification": settings.email_verification_required(),
            "message": _registered_message()}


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
    except db.IntegrityError:
        raise HTTPException(409, "Compte ou matricule déjà enregistré")
    _send_verification(uid, body.email, body.name)
    return {"id": uid, "status": "pending",
            "message": "Demande envoyée. Votre compte sera activé après validation par l'administrateur."}


# ---------- Connexion et sessions ----------
@router.post("/api/auth/login")
def login(body: LoginIn, request: Request, response: Response):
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
    # Le statut n'est révélé qu'avec le bon mot de passe
    err = _status_error(u)
    if err:
        login_fail_limiter.clear(body.email)
        raise err
    if u["mfa_enabled"]:
        if not body.otp:
            raise HTTPException(401, {"code": "mfa_required", "message":
                                      "Saisissez le code à 6 chiffres de votre application d'authentification."})
        if not verify_mfa(u["mfa_secret"], body.otp):
            login_fail_limiter.record(body.email)
            raise HTTPException(401, {"code": "mfa_invalid", "message": "Code de double authentification incorrect."})
    login_fail_limiter.clear(body.email)
    with db.conn() as c:
        if needs_rehash(u["pw_hash"]):          # ancien hachage PBKDF2 → Argon2, sans rien demander à l'utilisateur
            h, s = hash_password(body.password)
            c.execute("UPDATE users SET pw_hash=?, salt=? WHERE id=?", (h, s, u["id"]))
        refresh = auth_tokens.issue_refresh(c, u["id"])
    return _session(response, u, refresh, body.client == "mobile")


@router.post("/api/auth/refresh")
def refresh(request: Request, response: Response, body: RefreshIn | None = None,
            ap_refresh: str | None = Cookie(default=None)):
    """Nouveau jeton d'accès (15 min) à partir du jeton de renouvellement, qui est remplacé à chaque appel."""
    if not refresh_limiter.allow(client_ip(request)):
        raise HTTPException(429, "Trop de demandes. Patientez une minute.")
    from_body = bool(body and body.refresh_token)
    token = body.refresh_token if from_body else ap_refresh
    if not token:
        raise HTTPException(401, "Session expirée. Reconnectez-vous.")
    # Aucune exception ne sort du bloc : la révocation d'une famille réutilisée doit être validée, pas annulée.
    with db.conn() as c:
        try:
            uid, new = auth_tokens.rotate_refresh(c, token)
        except auth_tokens.RefreshError:
            uid, new = None, None
        if uid is not None:
            u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if not u or _status_error(u):
                auth_tokens.revoke_all(c, uid)
                new = None
    if new is None:
        if not from_body:
            _clear_refresh_cookie(response)
        raise HTTPException(401, "Session expirée. Reconnectez-vous.")
    return _session(response, u, new, from_body)


@router.post("/api/auth/logout")
def logout(response: Response, body: RefreshIn | None = None, ap_refresh: str | None = Cookie(default=None)):
    token = (body.refresh_token if body else None) or ap_refresh
    if token:
        with db.conn() as c:
            auth_tokens.revoke_refresh(c, token)
    _clear_refresh_cookie(response)
    return {"ok": True}


# ---------- Vérification d'e-mail ----------
_SAME_ANSWER = "Si un compte correspond à cette adresse, un e-mail vient d'être envoyé."


@router.post("/api/auth/verify-email")
def verify_email(body: TokenIn):
    with db.conn() as c:
        uid = auth_tokens.consume_link_token(c, body.token, "verify_email")
        if uid is not None:
            c.execute("UPDATE users SET email_verified=1 WHERE id=?", (uid,))
            u = c.execute("SELECT email FROM users WHERE id=?", (uid,)).fetchone()
            db.audit(c, u["email"], "email.verify", str(uid))
    if uid is None:
        raise HTTPException(400, "Lien invalide ou expiré. Demandez un nouvel envoi.")
    return {"ok": True, "message": "Adresse e-mail confirmée. Vous pouvez vous connecter."}


@router.post("/api/auth/resend-verification")
def resend_verification(body: EmailIn, request: Request):
    """Réponse identique que le compte existe ou non (pas de divulgation des adresses inscrites)."""
    if not email_limiter.allow(client_ip(request)) or not email_limiter.allow("e:" + body.email):
        raise HTTPException(429, "Trop de demandes. Réessayez plus tard.")
    with db.conn() as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (body.email,)).fetchone()
    if u and not u["email_verified"] and u["status"] in ("active", "pending"):
        _send_verification(u["id"], u["email"], u["name"])
    return {"ok": True, "message": _SAME_ANSWER}


# ---------- Mot de passe oublié ----------
@router.post("/api/auth/forgot-password")
def forgot_password(body: EmailIn, request: Request):
    if not email_limiter.allow(client_ip(request)) or not email_limiter.allow("e:" + body.email):
        raise HTTPException(429, "Trop de demandes. Réessayez plus tard.")
    with db.conn() as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (body.email,)).fetchone()
        token = (auth_tokens.create_link_token(c, u["id"], "reset_password")
                 if u and u["status"] in ("active", "pending") else None)
    if token:
        mailer.send_safely(u["email"], *mailer.reset_email(u["name"], f"{settings.public_url()}/login?reset={token}"))
    return {"ok": True, "message": _SAME_ANSWER}


@router.post("/api/auth/reset-password")
def reset_password(body: ResetPasswordIn):
    with db.conn() as c:
        uid = auth_tokens.consume_link_token(c, body.token, "reset_password")
        if uid is not None:
            h, s = hash_password(body.password)
            # le lien reçu par e-mail prouve aussi que l'adresse est bien la sienne
            c.execute("UPDATE users SET pw_hash=?, salt=?, email_verified=1 WHERE id=?", (h, s, uid))
            auth_tokens.revoke_all(c, uid)                # toutes les sessions ouvertes sont fermées
            u = c.execute("SELECT email FROM users WHERE id=?", (uid,)).fetchone()
            db.audit(c, u["email"], "password.reset", str(uid))
    if uid is None:
        raise HTTPException(400, "Lien invalide ou expiré. Refaites une demande de mot de passe oublié.")
    login_fail_limiter.clear(u["email"])
    return {"ok": True, "message": "Mot de passe modifié. Vous pouvez vous connecter."}


# ---------- Double authentification (agents et administrateur) ----------
@router.get("/api/auth/mfa")
def mfa_status(user: dict = Depends(privileged)):
    return {"enabled": user["mfa_enabled"]}


@router.post("/api/auth/mfa/setup")
def mfa_setup(user: dict = Depends(privileged)):
    """Crée une nouvelle clé (pas encore active), à saisir dans une application d'authentification
    (Google Authenticator, Microsoft Authenticator, FreeOTP…), puis à confirmer avec /mfa/enable."""
    if user["mfa_enabled"]:
        raise HTTPException(409, "La double authentification est déjà active.")
    secret = new_mfa_secret()
    with db.conn() as c:
        c.execute("UPDATE users SET mfa_secret=? WHERE id=?", (secret, user["id"]))
    return {"secret": secret, "otpauth_uri": mfa_uri(secret, user["email"])}


@router.post("/api/auth/mfa/enable")
def mfa_enable(body: MfaCodeIn, user: dict = Depends(privileged)):
    with db.conn() as c:
        u = c.execute("SELECT mfa_secret, mfa_enabled FROM users WHERE id=?", (user["id"],)).fetchone()
        if u["mfa_enabled"]:
            raise HTTPException(409, "La double authentification est déjà active.")
        if not u["mfa_secret"]:
            raise HTTPException(409, "Générez d'abord une clé.")
        if not verify_mfa(u["mfa_secret"], body.code):
            raise HTTPException(400, "Code incorrect. Vérifiez l'heure du téléphone et réessayez.")
        c.execute("UPDATE users SET mfa_enabled=1 WHERE id=?", (user["id"],))
        db.audit(c, user["email"], "mfa.enable", str(user["id"]))
    return {"enabled": True}


@router.post("/api/auth/mfa/disable")
def mfa_disable(body: MfaDisableIn, user: dict = Depends(privileged)):
    with db.conn() as c:
        u = c.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()
        if not u["mfa_enabled"]:
            raise HTTPException(409, "La double authentification n'est pas active.")
        ok = verify_password(body.password, u["pw_hash"], u["salt"]) and verify_mfa(u["mfa_secret"], body.code)
        if ok:
            c.execute("UPDATE users SET mfa_enabled=0, mfa_secret=NULL WHERE id=?", (user["id"],))
            db.audit(c, user["email"], "mfa.disable", str(user["id"]))
    if not ok:
        raise HTTPException(400, "Mot de passe ou code incorrect.")
    return {"enabled": False}


# ---------- Espace personnel ----------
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


@router.post("/api/me/delete")
def delete_my_account(body: DeleteAccountIn, response: Response,
                      user: dict = Depends(current_user)):
    """Droit à l'effacement (loi organique 2004-63) : un citoyen supprime lui-même son compte.
    Effacés : nom, e-mail, mot de passe, sessions, liens, notifications, lien avec ses signalements, accès bêta
    (suppression en cascade). Conservés sans aucun lien avec la personne : les incidents, leurs photos (EXIF/GPS
    déjà retirés), les messages et l'historique, signés « Citoyen », dont les agents ont besoin pour réparer.
    Le journal d'audit garde la trace des actions, l'adresse e-mail y est remplacée par « compte supprimé #id ».
    Agents et administrateur : demande à l'administrateur (historique des interventions)."""
    if user["role"] != "citizen":
        raise HTTPException(403, "Les comptes d'agent ou d'administrateur sont supprimés par l'administrateur : contactez-le.")
    if login_fail_limiter.blocked(user["email"]):
        raise HTTPException(429, "Trop d'échecs pour ce compte. Réessayez dans 15 minutes.")
    with db.conn() as c:
        u = c.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()
        if not verify_password(body.password, u["pw_hash"], u["salt"]):
            login_fail_limiter.record(user["email"])
            raise HTTPException(400, "Mot de passe incorrect.")
        uid, email = u["id"], u["email"]
        ghost = f"compte supprimé #{uid}"
        # retirer l'adresse du journal d'audit (filtre exact en Python : « _ » et « % » sont des jokers en SQL)
        rows = c.execute("SELECT id, username, detail FROM audit WHERE username=? OR detail LIKE ?",
                         (email, f"%{email}%")).fetchall()
        for r in rows:
            name = ghost if r["username"] == email else r["username"]
            detail = r["detail"].replace(email, ghost) if r["detail"] else r["detail"]
            if (name, detail) != (r["username"], r["detail"]):
                c.execute("UPDATE audit SET username=?, detail=? WHERE id=?", (name, detail, r["id"]))
        c.execute("DELETE FROM users WHERE id=?", (uid,))
        db.audit(c, ghost, "account.delete", str(uid))
    login_fail_limiter.clear(email)
    _clear_refresh_cookie(response)
    return {"ok": True}
