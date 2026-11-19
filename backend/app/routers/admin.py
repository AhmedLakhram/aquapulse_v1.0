"""Espace administrateur : validation des comptes, utilisateurs, audit, statistiques."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from .. import auth_tokens, db
from ..deps import login_fail_limiter, require
from ..security import hash_password
from ..schemas import ApproveIn, ReviewIn

router = APIRouter(prefix="/api/admin")
admin_only = require("admin")


def _target(c, uid: int, admin: dict):
    t = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not t:
        raise HTTPException(404, "Utilisateur introuvable")
    if t["id"] == admin["id"] or t["role"] == "admin":
        raise HTTPException(403, "Action impossible sur un compte administrateur")
    return t


def _set_status(c, admin, t, new_status: str, note: str, govs: list[str] | None, action: str):
    sql = "UPDATE users SET status=?, reviewed_by=?, reviewed_at=?, review_note=?"
    args = [new_status, admin["email"], db.now_ms(), note or None]
    if govs is not None:
        sql += ", govs=?"
        args.append(",".join(govs))
    c.execute(sql + " WHERE id=?", (*args, t["id"]))
    db.audit(c, admin["email"], action, str(t["id"]), f"{t['email']} ({t['role']})" + (f" — {note}" if note else ""))
    return db.row_to_user(c.execute("SELECT * FROM users WHERE id=?", (t["id"],)).fetchone())


@router.get("/users")
def list_users(status: Literal["active", "pending", "rejected", "suspended"] | None = None,
               role: Literal["citizen", "steg", "sonede", "admin"] | None = None,
               admin: dict = Depends(admin_only)):
    sql, args = "SELECT * FROM users WHERE 1=1", []
    if status:
        sql += " AND status=?"
        args.append(status)
    if role:
        sql += " AND role=?"
        args.append(role)
    sql += " ORDER BY created_at DESC LIMIT 500"
    with db.conn() as c:
        return [db.row_to_user(r) for r in c.execute(sql, args)]


@router.post("/users/{uid}/approve")
def approve(uid: int, body: ApproveIn, admin: dict = Depends(admin_only)):
    with db.conn() as c:
        t = _target(c, uid, admin)
        if t["status"] != "pending" or t["role"] not in ("steg", "sonede"):
            raise HTTPException(409, "Seules les demandes d'agents en attente peuvent être validées")
        return _set_status(c, admin, t, "active", "", body.govs, "agent.approve")


@router.post("/users/{uid}/reject")
def reject(uid: int, body: ReviewIn, admin: dict = Depends(admin_only)):
    with db.conn() as c:
        t = _target(c, uid, admin)
        if t["status"] != "pending":
            raise HTTPException(409, "Seules les demandes en attente peuvent être refusées")
        return _set_status(c, admin, t, "rejected", body.note, None, "agent.reject")


@router.post("/users/{uid}/suspend")
def suspend(uid: int, body: ReviewIn, admin: dict = Depends(admin_only)):
    with db.conn() as c:
        t = _target(c, uid, admin)
        if t["status"] != "active":
            raise HTTPException(409, "Seul un compte actif peut être suspendu")
        auth_tokens.revoke_all(c, t["id"])              # sessions fermées tout de suite
        return _set_status(c, admin, t, "suspended", body.note, None, "user.suspend")


@router.post("/users/{uid}/reactivate")
def reactivate(uid: int, admin: dict = Depends(admin_only)):
    with db.conn() as c:
        t = _target(c, uid, admin)
        if t["status"] != "suspended":
            raise HTTPException(409, "Seul un compte suspendu peut être réactivé")
        return _set_status(c, admin, t, "active", "", None, "user.reactivate")


@router.post("/users/{uid}/mfa-reset")
def mfa_reset(uid: int, admin: dict = Depends(admin_only)):
    """Agent qui a perdu son téléphone : la double authentification est retirée, il pourra la réactiver."""
    with db.conn() as c:
        t = _target(c, uid, admin)
        c.execute("UPDATE users SET mfa_enabled=0, mfa_secret=NULL WHERE id=?", (uid,))
        auth_tokens.revoke_all(c, uid)
        db.audit(c, admin["email"], "mfa.reset", str(uid), t["email"])
        return db.row_to_user(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())


@router.post("/users/{uid}/temp-password")
def temp_password(uid: int, admin: dict = Depends(admin_only)):
    """Mot de passe provisoire (utilisateur qui a oublié le sien quand les e-mails ne partent pas).
    Affiché UNE fois à l'administrateur, qui le transmet à la personne ; jamais stocké en clair ni journalisé.
    Les sessions ouvertes de ce compte sont fermées. L'adresse est considérée comme vérifiée (comme après
    « mot de passe oublié ») : l'administrateur a transmis le mot de passe lui-même à la personne."""
    import secrets
    import string
    alphabet = string.ascii_letters + string.digits
    while True:
        pwd = "".join(secrets.choice(alphabet) for _ in range(12))
        if any(ch.isdigit() for ch in pwd) and any(ch.isalpha() for ch in pwd):
            break
    with db.conn() as c:
        t = _target(c, uid, admin)
        h, s = hash_password(pwd)
        c.execute("UPDATE users SET pw_hash=?, salt=?, email_verified=1 WHERE id=?", (h, s, uid))
        auth_tokens.revoke_all(c, uid)
        db.audit(c, admin["email"], "password.temp", str(uid), t["email"])
    login_fail_limiter.clear(t["email"])       # débloque un compte verrouillé après trop d'échecs
    return {"password": pwd, "email": t["email"]}


@router.put("/users/{uid}/govs")
def set_perimeter(uid: int, body: ApproveIn, admin: dict = Depends(admin_only)):
    with db.conn() as c:
        t = _target(c, uid, admin)
        if t["role"] not in ("steg", "sonede"):
            raise HTTPException(409, "Le périmètre ne concerne que les agents")
        c.execute("UPDATE users SET govs=? WHERE id=?", (",".join(body.govs), uid))
        db.audit(c, admin["email"], "agent.perimeter", str(uid), ", ".join(body.govs) or "toute la Tunisie")
        return db.row_to_user(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())


@router.get("/audit")
def audit_log(admin: dict = Depends(admin_only)):
    with db.conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 200")]


@router.get("/stats")
def stats(admin: dict = Depends(admin_only)):
    with db.conn() as c:
        users = {"citizen": 0, "steg": 0, "sonede": 0, "admin": 0}
        for r in c.execute("SELECT role, COUNT(*) n FROM users WHERE status='active' GROUP BY role"):
            users[r["role"]] = r["n"]
        pending = c.execute("SELECT COUNT(*) FROM users WHERE status='pending'").fetchone()[0]
        one = lambda sql: c.execute(sql).fetchone()[0]          # noqa: E731
        return {
            "pending_users": pending,
            "users": users,
            "incidents": {
                "open": one("SELECT COUNT(*) FROM incidents WHERE src!='ai' AND state NOT IN ('resolved','rejected')"),
                "unconfirmed_reports": one("SELECT COUNT(*) FROM incidents WHERE src='citizen' AND state IN ('reported','verifying')"),
                "high": one("SELECT COUNT(*) FROM incidents WHERE src!='ai' AND state NOT IN ('resolved','rejected') AND level='high'"),
                "resolved": one("SELECT COUNT(*) FROM incidents WHERE state='resolved'"),
                "elec": one("SELECT COUNT(*) FROM incidents WHERE src!='ai' AND state NOT IN ('resolved','rejected') AND net='elec'"),
                "water": one("SELECT COUNT(*) FROM incidents WHERE src!='ai' AND state NOT IN ('resolved','rejected') AND net='water'"),
                "rejected": one("SELECT COUNT(*) FROM incidents WHERE state='rejected'"),
                "ai_forecasts": one("SELECT COUNT(*) FROM incidents WHERE src='ai'"),
            },
            "scheduled": c.execute("SELECT COUNT(*) FROM scheduled WHERE ends_at>=?", (db.now_ms(),)).fetchone()[0],
        }
