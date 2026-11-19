"""Phase 2 — authentification renforcée : JWT court, renouvellement avec rotation, vérification d'e-mail,
mot de passe oublié, double authentification (TOTP), Argon2 et reprise des anciens mots de passe PBKDF2."""
import re
import time

import jwt
import pyotp
import pytest

from app import db, mailer, security
from conftest import ADMIN, auth, new_agent, new_citizen

PWD = "Nouveau-pass-42"


def _login(tc, email, password, **extra):
    return tc.post("/api/auth/login", json={"email": email, "password": password, **extra})


def _last_link(kind: str) -> str:
    body = mailer.outbox[-1]["body"]
    return re.search(rf"/login\?{kind}=([\w-]+)", body).group(1)


# ---------- Jetons d'accès ----------
def test_access_token_is_a_short_jwt(client, citizen):
    tok = citizen["headers"]["Authorization"].split()[1]
    body = jwt.decode(tok, options={"verify_signature": False})
    assert body["typ"] == "access" and body["exp"] - body["iat"] == 15 * 60


def test_expired_or_forged_access_tokens_are_refused(client, citizen, monkeypatch):
    monkeypatch.setattr(security, "ACCESS_TTL", -10)
    expired = security.make_token(citizen["id"])
    assert client.get("/api/me", headers=auth(expired)).status_code == 401
    now = int(time.time())
    claims = {"sub": str(citizen["id"]), "iat": now, "exp": now + 600, "iss": "aquapulse-tn", "typ": "access"}
    assert client.get("/api/me", headers=auth(jwt.encode(claims, "autre-cle-" * 4, "HS256"))).status_code == 401
    unsigned = jwt.encode(claims, None, algorithm="none")
    assert client.get("/api/me", headers=auth(unsigned)).status_code == 401
    wrong_type = jwt.encode(dict(claims, typ="refresh"), security.SECRET, "HS256")
    assert client.get("/api/me", headers=auth(wrong_type)).status_code == 401


# ---------- Renouvellement ----------
def test_web_login_sets_httponly_refresh_cookie(client, citizen):
    r = _login(client, citizen["email"], citizen["password"])
    assert r.status_code == 200 and "refresh_token" not in r.json()
    cookie = r.headers["set-cookie"]
    assert "ap_refresh=" in cookie and "HttpOnly" in cookie and "Path=/api/auth" in cookie
    assert "samesite=lax" in cookie.lower()
    again = client.post("/api/auth/refresh")
    assert again.status_code == 200
    assert client.get("/api/me", headers=auth(again.json()["access_token"])).status_code == 200


def test_mobile_login_returns_refresh_token_in_body(client, citizen):
    r = _login(client, citizen["email"], citizen["password"], client="mobile")
    assert r.status_code == 200 and r.json()["refresh_token"] and "set-cookie" not in r.headers
    n = client.post("/api/auth/refresh", json={"refresh_token": r.json()["refresh_token"]})
    assert n.status_code == 200 and n.json()["refresh_token"] != r.json()["refresh_token"]


def test_reused_refresh_token_revokes_the_whole_session(client, citizen):
    first = _login(client, citizen["email"], citizen["password"], client="mobile").json()["refresh_token"]
    second = client.post("/api/auth/refresh", json={"refresh_token": first}).json()["refresh_token"]
    assert client.post("/api/auth/refresh", json={"refresh_token": first}).status_code == 401   # rejoué : vol probable
    assert client.post("/api/auth/refresh", json={"refresh_token": second}).status_code == 401  # toute la chaîne coupée


def test_refresh_tokens_are_stored_hashed(client, citizen):
    tok = _login(client, citizen["email"], citizen["password"], client="mobile").json()["refresh_token"]
    with db.conn() as c:
        stored = [r["token_hash"] for r in c.execute("SELECT token_hash FROM refresh_tokens WHERE user_id=?",
                                                     (citizen["id"],))]
    assert tok not in stored and security.token_digest(tok) in stored


def test_logout_revokes_refresh(client, citizen):
    tok = _login(client, citizen["email"], citizen["password"], client="mobile").json()["refresh_token"]
    assert client.post("/api/auth/logout", json={"refresh_token": tok}).status_code == 200
    assert client.post("/api/auth/refresh", json={"refresh_token": tok}).status_code == 401


def test_suspension_closes_sessions(client, admin):
    cit = new_citizen(client)
    tok = _login(client, cit["email"], cit["password"], client="mobile").json()["refresh_token"]
    assert client.post(f"/api/admin/users/{cit['id']}/suspend", json={"note": "test"}, headers=admin).status_code == 200
    assert client.post("/api/auth/refresh", json={"refresh_token": tok}).status_code == 401


def test_refresh_without_token_is_refused(client):
    assert client.post("/api/auth/refresh").status_code == 401


# ---------- Mots de passe ----------
def test_new_passwords_use_argon2(client, citizen):
    with db.conn() as c:
        h = c.execute("SELECT pw_hash FROM users WHERE id=?", (citizen["id"],)).scalar()
    assert h.startswith("$argon2id$")


def test_legacy_pbkdf2_password_still_works_and_is_upgraded(client):
    salt = "00112233445566778899aabbccddeeff"
    legacy = security._pbkdf2("Ancien-pass-1", salt)
    with db.conn() as c:
        uid = c.insert("INSERT INTO users(email,name,pw_hash,salt,role,status,created_at,email_verified)"
                       " VALUES(?,?,?,?,?,?,?,1)", ("ancien@test.tn", "Ancien", legacy, salt, "citizen", "active", 1))
    assert _login(client, "ancien@test.tn", "faux-mdp-1").status_code == 401
    assert _login(client, "ancien@test.tn", "Ancien-pass-1").status_code == 200
    with db.conn() as c:
        h = c.execute("SELECT pw_hash FROM users WHERE id=?", (uid,)).scalar()
    assert h.startswith("$argon2id$")
    assert _login(client, "ancien@test.tn", "Ancien-pass-1").status_code == 200


# ---------- Vérification d'e-mail ----------
@pytest.fixture()
def verification_on(monkeypatch):
    monkeypatch.setenv("AQUAPULSE_REQUIRE_EMAIL_VERIFICATION", "1")


def test_email_must_be_verified_when_required(client, verification_on):
    r = client.post("/api/auth/register", json={"name": "Vérif", "email": "verif@test.tn", "password": PWD})
    assert r.status_code == 201 and r.json()["email_verification"] is True
    token = _last_link("verify")
    assert mailer.outbox[-1]["to"] == "verif@test.tn"
    blocked = _login(client, "verif@test.tn", PWD)
    assert blocked.status_code == 403 and blocked.json()["detail"]["code"] == "email_unverified"
    assert "token" not in blocked.json()
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    assert _login(client, "verif@test.tn", PWD).status_code == 200
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 400   # usage unique


def test_verification_link_is_never_stored_in_clear(client):
    client.post("/api/auth/register", json={"name": "Clair", "email": "clair@test.tn", "password": PWD})
    token = _last_link("verify")
    with db.conn() as c:
        rows = [r["token_hash"] for r in c.execute("SELECT token_hash FROM auth_tokens")]
    assert token not in rows and security.token_digest(token) in rows


def test_resend_verification_does_not_reveal_accounts(client, verification_on):
    client.post("/api/auth/register", json={"name": "Renvoi", "email": "renvoi@test.tn", "password": PWD})
    old = _last_link("verify")
    known = client.post("/api/auth/resend-verification", json={"email": "renvoi@test.tn"})
    unknown = client.post("/api/auth/resend-verification", json={"email": "personne@test.tn"})
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()
    new = _last_link("verify")
    assert new != old
    assert client.post("/api/auth/verify-email", json={"token": old}).status_code == 400       # remplacé
    assert client.post("/api/auth/verify-email", json={"token": new}).status_code == 200


def test_existing_accounts_are_verified_by_migration(client):
    with db.conn() as c:
        admin = c.execute("SELECT email_verified FROM users WHERE email=?", (ADMIN[0],)).scalar()
    assert admin == 1


# ---------- Mot de passe oublié ----------
def test_forgot_and_reset_password(client, citizen):
    session = _login(client, citizen["email"], citizen["password"], client="mobile").json()["refresh_token"]
    a = client.post("/api/auth/forgot-password", json={"email": citizen["email"]})
    b = client.post("/api/auth/forgot-password", json={"email": "inconnu@test.tn"})
    assert a.status_code == b.status_code == 200 and a.json() == b.json()
    token = _last_link("reset")
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "court"}).status_code == 422
    assert client.post("/api/auth/reset-password", json={"token": token, "password": PWD}).status_code == 200
    assert _login(client, citizen["email"], citizen["password"]).status_code == 401
    assert _login(client, citizen["email"], PWD).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": token, "password": PWD}).status_code == 400
    assert client.post("/api/auth/refresh", json={"refresh_token": session}).status_code == 401  # sessions fermées


def test_expired_reset_link_is_refused(client, citizen):
    client.post("/api/auth/forgot-password", json={"email": citizen["email"]})
    token = _last_link("reset")
    with db.conn() as c:
        c.execute("UPDATE auth_tokens SET expires_at=? WHERE token_hash=?", (db.now_ms() - 1, security.token_digest(token)))
    assert client.post("/api/auth/reset-password", json={"token": token, "password": PWD}).status_code == 400


def test_reset_link_cannot_verify_email_and_vice_versa(client, citizen):
    client.post("/api/auth/forgot-password", json={"email": citizen["email"]})
    assert client.post("/api/auth/verify-email", json={"token": _last_link("reset")}).status_code == 400


# ---------- Double authentification ----------
def _enable_mfa(client, headers) -> str:
    setup = client.post("/api/auth/mfa/setup", headers=headers)
    assert setup.status_code == 200 and setup.json()["otpauth_uri"].startswith("otpauth://totp/")
    secret = setup.json()["secret"]
    assert client.post("/api/auth/mfa/enable", json={"code": "000000"}, headers=headers).status_code == 400
    assert client.post("/api/auth/mfa/enable", json={"code": pyotp.TOTP(secret).now()}, headers=headers).status_code == 200
    return secret


def test_citizens_cannot_enable_mfa(client, citizen):
    assert client.post("/api/auth/mfa/setup", headers=citizen["headers"]).status_code == 403


def test_agent_with_mfa_needs_a_valid_code(client, steg):
    secret = _enable_mfa(client, steg["headers"])
    need = _login(client, steg["email"], steg["password"])
    assert need.status_code == 401 and need.json()["detail"]["code"] == "mfa_required" and "token" not in need.json()
    bad = _login(client, steg["email"], steg["password"], otp="123456")
    assert bad.status_code == 401 and bad.json()["detail"]["code"] == "mfa_invalid"
    ok = _login(client, steg["email"], steg["password"], otp=pyotp.TOTP(secret).now())
    assert ok.status_code == 200 and ok.json()["user"]["mfa_enabled"] is True


def test_mfa_code_without_password_is_useless(client, sonede):
    secret = _enable_mfa(client, sonede["headers"])
    assert _login(client, sonede["email"], "faux-mdp-1", otp=pyotp.TOTP(secret).now()).status_code == 401


def test_disable_mfa_requires_password_and_code(client, sonede):
    secret = _enable_mfa(client, sonede["headers"])
    h = sonede["headers"]
    code = pyotp.TOTP(secret).now()
    assert client.post("/api/auth/mfa/disable", json={"code": code, "password": "faux-mdp-1"}, headers=h).status_code == 400
    assert client.post("/api/auth/mfa/disable", json={"code": code, "password": sonede["password"]}, headers=h).status_code == 200
    assert _login(client, sonede["email"], sonede["password"]).status_code == 200


def test_admin_can_reset_a_lost_mfa(client, admin):
    agent = new_agent(client, admin, "steg")
    _enable_mfa(client, agent["headers"])
    assert client.post(f"/api/admin/users/{agent['id']}/mfa-reset", headers=admin).status_code == 200
    assert _login(client, agent["email"], agent["password"]).status_code == 200
    audit = client.get("/api/admin/audit", headers=admin).json()
    assert any(a["action"] == "mfa.reset" for a in audit) and any(a["action"] == "mfa.enable" for a in audit)


def test_mfa_secret_is_never_returned_by_the_api(client, admin, steg):
    secret = _enable_mfa(client, steg["headers"])
    me = client.get("/api/me", headers=steg["headers"]).json()
    users = client.get("/api/admin/users", headers=admin).json()
    assert me["mfa_enabled"] is True and "mfa_secret" not in me and secret not in str(me)
    assert all("mfa_secret" not in u for u in users) and secret not in str(users)


def test_console_mail_survives_a_windows_console(monkeypatch):
    """Console Windows en cp1252 : l'arabe du message ne doit pas faire échouer l'envoi (bug vu en local)."""
    import io
    import sys
    fake = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", fake)
    mailer.send("x@test.tn", *mailer.reset_email("Test", "http://lien"))
    assert mailer.outbox[-1]["to"] == "x@test.tn"


def test_admin_temporary_password(client, admin, citizen):
    """Quand les e-mails ne partent pas : l'admin donne un mot de passe provisoire (affiché une fois)."""
    for _ in range(5):                                       # compte verrouillé par des échecs
        client.post("/api/auth/login", json={"email": citizen["email"], "password": "faux-123"})
    r = client.post(f"/api/admin/users/{citizen['id']}/temp-password", headers=admin)
    assert r.status_code == 200
    pwd = r.json()["password"]
    assert len(pwd) == 12 and any(ch.isdigit() for ch in pwd)
    assert client.get("/api/me", headers=citizen["headers"]).status_code == 200            # jeton d'accès encore valable 15 min
    assert client.post("/api/auth/login", json={"email": citizen["email"], "password": citizen["password"]}).status_code == 401
    assert client.post("/api/auth/login", json={"email": citizen["email"], "password": pwd}).status_code == 200
    log = client.get("/api/admin/audit", headers=admin).json()
    assert any(e["action"] == "password.temp" and pwd not in (e["detail"] or "") for e in log)
    admin_id = client.get("/api/me", headers=admin).json()["id"]
    assert client.post(f"/api/admin/users/{admin_id}/temp-password", headers=admin).status_code == 403
    assert client.post(f"/api/admin/users/{citizen['id']}/temp-password", headers=citizen["headers"]).status_code in (401, 403)


def test_temporary_password_unblocks_an_unverified_account(client, admin, verification_on):
    """Vérification d'e-mail active et e-mail jamais reçu : le mot de passe provisoire suffit à se connecter."""
    client.post("/api/auth/register", json={"name": "Sans mail", "email": "sansmail@test.tn", "password": PWD})
    assert _login(client, "sansmail@test.tn", PWD).status_code == 403
    uid = next(u["id"] for u in client.get("/api/admin/users", headers=admin).json() if u["email"] == "sansmail@test.tn")
    pwd = client.post(f"/api/admin/users/{uid}/temp-password", headers=admin).json()["password"]
    assert _login(client, "sansmail@test.tn", pwd).status_code == 200
