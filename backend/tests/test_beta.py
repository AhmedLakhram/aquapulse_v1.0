"""Phase 3, étape 6 — bêta privée Android : testeurs, versions, liens signés courts, retours."""
import hashlib
import io
import time
import zipfile
from urllib.parse import parse_qs, urlparse

from app.routers import beta
from conftest import new_citizen

APK_TYPE = "application/vnd.android.package-archive"


def _fake_apk(marker: bytes = b"v1") -> bytes:
    """Archive ayant la structure minimale d'un APK (manifeste + code). Ce n'est pas une vraie application."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00manifest-binaire-de-test")
        z.writestr("classes.dex", b"dex\n035\x00" + marker)
        z.writestr("META-INF/CERT.SF", b"test")
    return out.getvalue()


def _upload(client, admin, data, code=1, name="0.1.0", ctype=APK_TYPE):
    return client.post("/api/admin/beta/releases", params={"version_name": name, "version_code": code, "notes": "Essai"},
                       content=data, headers={**admin, "Content-Type": ctype})


def _published(client, admin, code=1, name="0.1.0"):
    data = _fake_apk(str(code).encode())
    r = _upload(client, admin, data, code, name)
    assert r.status_code == 201, r.text
    rel = r.json()
    assert rel["published"] is False and rel["sha256"] == hashlib.sha256(data).hexdigest()
    assert client.patch(f"/api/admin/beta/releases/{rel['id']}", json={"published": True}, headers=admin).json()["published"]
    return rel, data


def _tester(client, admin):
    who = new_citizen(client)
    assert client.post("/api/admin/beta/testers", json={"email": who["email"]}, headers=admin).status_code == 201
    return who


def test_request_and_approval_flow(client, admin):
    who = new_citizen(client)
    assert client.get("/api/beta/me", headers=who["headers"]).json() == {"status": None, "releases": []}
    assert client.post("/api/beta/request", json={"note": "Samsung A14"}, headers=who["headers"]).json()["status"] == "requested"
    _published(client, admin)
    assert client.get("/api/beta/me", headers=who["headers"]).json()["releases"] == []        # pas encore accepté
    testers = client.get("/api/admin/beta/testers", headers=admin).json()
    t = next(x for x in testers if x["email"] == who["email"])
    assert t["status"] == "requested" and t["note"] == "Samsung A14"
    assert client.patch(f"/api/admin/beta/testers/{t['id']}", json={"status": "active"}, headers=admin).json()["status"] == "active"
    assert len(client.get("/api/beta/me", headers=who["headers"]).json()["releases"]) >= 1
    client.patch(f"/api/admin/beta/testers/{t['id']}", json={"status": "revoked"}, headers=admin)
    assert client.post("/api/beta/request", json={}, headers=who["headers"]).status_code == 403
    assert client.get("/api/admin/beta/testers", headers=who["headers"]).status_code == 403


def test_signed_link_downloads_the_exact_file_and_is_logged(client, admin):
    rel, data = _published(client, admin, code=10, name="0.2.0")
    who = _tester(client, admin)
    link = client.get(f"/api/beta/releases/{rel['id']}/link", headers=who["headers"]).json()
    assert link["sha256"] == hashlib.sha256(data).hexdigest()
    assert link["expires_at"] <= (time.time() + beta.LINK_TTL + 5) * 1000
    r = client.get(link["url"])                        # sans en-tête de connexion : ouvert par le téléphone
    assert r.status_code == 200 and r.content == data
    assert r.headers["content-type"] == APK_TYPE and "aquapulse-tn-0.2.0.apk" in r.headers["content-disposition"]
    assert "no-store" in r.headers["cache-control"]
    rels = client.get("/api/admin/beta/releases", headers=admin).json()
    assert next(x for x in rels if x["id"] == rel["id"])["downloads"] == 1


def test_link_cannot_be_forged_reused_after_expiry_or_shared(client, admin):
    rel, _ = _published(client, admin, code=20, name="0.3.0")
    who, other = _tester(client, admin), _tester(client, admin)
    url = client.get(f"/api/beta/releases/{rel['id']}/link", headers=who["headers"]).json()["url"]
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    base = urlparse(url).path
    # signature modifiée, autre testeur, autre version, expiration repoussée : refusés
    assert client.get(base, params={**q, "s": "0" * 64}).status_code == 403
    assert client.get(base, params={**q, "u": other["id"] if "id" in other else 999}).status_code == 403
    assert client.get(base, params={**q, "e": int(q["e"]) + 3600}).status_code == 403
    other_rel, _ = _published(client, admin, code=21, name="0.3.1")
    assert client.get(f"/api/beta/download/{other_rel['id']}", params=q).status_code == 403
    # lien expiré (signature valide mais date passée)
    old = int(time.time()) - 5
    assert client.get(base, params={**q, "e": old, "s": beta.sign(rel["id"], int(q["u"]), old)}).status_code == 410
    # testeur retiré ou version dépubliée : le lien encore valide ne marche plus
    t = next(x for x in client.get("/api/admin/beta/testers", headers=admin).json() if x["email"] == who["email"])
    client.patch(f"/api/admin/beta/testers/{t['id']}", json={"status": "revoked"}, headers=admin)
    assert client.get(url).status_code == 403
    client.patch(f"/api/admin/beta/testers/{t['id']}", json={"status": "active"}, headers=admin)
    client.patch(f"/api/admin/beta/releases/{rel['id']}", json={"published": False}, headers=admin)
    assert client.get(url).status_code == 404


def test_only_active_testers_get_links(client, admin):
    rel, _ = _published(client, admin, code=30, name="0.4.0")
    assert client.get(f"/api/beta/releases/{rel['id']}/link", headers=new_citizen(client)["headers"]).status_code == 403
    assert client.get(f"/api/beta/releases/{rel['id']}/link").status_code == 401
    unpublished = _upload(client, admin, _fake_apk(b"x"), code=31, name="0.4.1").json()
    who = _tester(client, admin)
    assert client.get(f"/api/beta/releases/{unpublished['id']}/link", headers=who["headers"]).status_code == 404


def test_apk_upload_is_checked(client, admin, citizen):
    assert _upload(client, admin, b"pas une archive", code=40).status_code == 422
    no_manifest = io.BytesIO()
    with zipfile.ZipFile(no_manifest, "w") as z:
        z.writestr("readme.txt", "x")
    assert _upload(client, admin, no_manifest.getvalue(), code=41).status_code == 422
    assert _upload(client, admin, _fake_apk(), code=42, ctype="text/html").status_code == 415
    assert _upload(client, admin, b"", code=43).status_code == 422
    assert _upload(client, admin, _fake_apk(), code=44).status_code == 201
    assert _upload(client, admin, _fake_apk(), code=44).status_code == 409             # versionCode déjà utilisé
    r = client.post("/api/admin/beta/releases", params={"version_name": "../x", "version_code": 45},
                    content=_fake_apk(), headers={**admin, "Content-Type": APK_TYPE})
    assert r.status_code == 422                                                         # nom de version contrôlé
    assert _upload(client, citizen["headers"], _fake_apk(), code=46).status_code == 403


def test_public_latest_shows_only_version_and_fingerprint(client, admin):
    rel, data = _published(client, admin, code=1000, name="1.0.0")
    _upload(client, admin, _fake_apk(b"brouillon"), code=1001, name="1.0.1")           # non publiée
    latest = client.get("/api/beta/latest").json()
    assert latest["available"] and latest["version_code"] == 1000
    assert latest["sha256"] == hashlib.sha256(data).hexdigest() and "url" not in latest and "storage_key" not in latest


def test_feedback(client, admin):
    rel, _ = _published(client, admin, code=50, name="0.5.0")
    who = _tester(client, admin)
    stranger = new_citizen(client)
    body = {"release_id": rel["id"], "rating": 4, "message": "La carte se charge lentement", "device": "Android 14"}
    assert client.post("/api/beta/feedback", json=body, headers=stranger["headers"]).status_code == 403
    assert client.post("/api/beta/feedback", json=dict(body, rating=6), headers=who["headers"]).status_code == 422
    assert client.post("/api/beta/feedback", json=dict(body, release_id=99999), headers=who["headers"]).status_code == 422
    fid = client.post("/api/beta/feedback", json=body, headers=who["headers"]).json()["id"]
    items = client.get("/api/admin/beta/feedback", params={"status": "new"}, headers=admin).json()
    item = next(x for x in items if x["id"] == fid)
    assert item["release"] == "0.5.0" and item["rating"] == 4 and item["email"] == who["email"]
    assert client.patch(f"/api/admin/beta/feedback/{fid}", json={"status": "closed"}, headers=admin).json()["status"] == "closed"
