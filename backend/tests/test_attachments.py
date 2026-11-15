"""Phase 3, étape 3 — photos : stockage privé, métadonnées GPS supprimées, droits d'accès."""
import io
import os
from pathlib import Path

from PIL import Image

from app import media
from conftest import new_citizen

REPORT = {"type": "water", "description": "Fuite", "lat": 35.80, "lng": 10.60}


def _jpeg_with_gps(size=(640, 480), orientation=None) -> bytes:
    """JPEG avec un bloc EXIF contenant une position GPS (Tunis) et un modèle d'appareil."""
    img = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    exif[0x0110] = "Telephone-Test"                   # Model
    if orientation:
        exif[0x0112] = orientation
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2] = "N", (36.0, 48.0, 22.0)
    gps[3], gps[4] = "E", (10.0, 10.0, 51.0)
    out = io.BytesIO()
    img.save(out, "JPEG", exif=exif.tobytes(), quality=90)
    return out.getvalue()


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (50, 40), (0, 0, 255, 120)).save(out, "PNG")
    return out.getvalue()


def _up(client, inc_id, data, headers, ctype="image/jpeg", **params):
    return client.post(f"/api/incidents/{inc_id}/attachments", content=data, params=params,
                       headers={**headers, "Content-Type": ctype})


def _report(client, who, **kw):
    return client.post("/api/reports", json=dict(REPORT, **kw), headers=who["headers"]).json()["incident"]


def test_gps_and_all_metadata_are_removed(client, citizen, sonede):
    original = _jpeg_with_gps()
    assert Image.open(io.BytesIO(original)).getexif().get_ifd(0x8825)       # la photo d'origine contient bien le GPS
    inc = _report(client, citizen)
    r = _up(client, inc["id"], original, citizen["headers"])
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["mime"] == "image/webp" and a["visibility"] == "agents" and (a["width"], a["height"]) == (640, 480)
    f = client.get(a["url"], headers=sonede["headers"])
    assert f.status_code == 200 and f.headers["content-type"] == "image/webp"
    assert "private" in f.headers["cache-control"] and f.headers["x-content-type-options"] == "nosniff"
    stored = Image.open(io.BytesIO(f.content))
    assert stored.format == "WEBP"
    assert not stored.getexif() and "exif" not in stored.info and "xmp" not in stored.info and "icc_profile" not in stored.info
    assert b"Telephone-Test" not in f.content and b"GPS" not in f.content


def test_orientation_is_applied_before_metadata_removal():
    # orientation 6 = photo prise en portrait : les pixels sont tournés, plus besoin de l'EXIF
    out = media.clean_image(_jpeg_with_gps(size=(400, 300), orientation=6), "image/jpeg")
    assert (out["width"], out["height"]) == (300, 400)


def test_large_photos_are_reduced():
    out = media.clean_image(_jpeg_with_gps(size=(4000, 3000)), "image/jpeg")
    assert max(out["width"], out["height"]) == 2560


def test_files_are_checked_by_content_not_by_name(client, citizen):
    inc = _report(client, citizen, lat=35.82)
    h = citizen["headers"]
    assert _up(client, inc["id"], b"%PDF-1.7 pas une image", h, "application/pdf").status_code == 415
    assert _up(client, inc["id"], b"<script>alert(1)</script>", h, "image/jpeg").status_code == 422
    assert _up(client, inc["id"], _png(), h, "image/jpeg").status_code == 422          # PNG annoncé comme JPEG
    assert _up(client, inc["id"], b"", h).status_code == 422
    assert _up(client, inc["id"], _png(), h, "image/png").status_code == 201
    too_big = b"\xff\xd8" + b"0" * (media.MAX_BYTES + 10)
    assert _up(client, inc["id"], too_big, h).status_code == 413
    assert _up(client, inc["id"], _png(), h, "image/png", caption="x" * 201).status_code == 422


def test_files_are_stored_outside_the_website(client, citizen):
    inc = _report(client, citizen, lat=35.84)
    a = _up(client, inc["id"], _png(), citizen["headers"], "image/png").json()
    root = Path(os.environ["AQUAPULSE_UPLOAD_DIR"])
    files = [p for p in root.rglob("*.webp")]
    assert files and all("frontend" not in str(p) for p in files)
    assert client.get(a["url"]).status_code == 401                                     # jamais sans connexion
    assert client.get("/static/uploads/" + files[0].name).status_code == 404


def test_who_sees_what(client, sonede, steg):
    author, other = new_citizen(client), new_citizen(client)
    inc = _report(client, author, lat=35.86)
    citizen_photo = _up(client, inc["id"], _png(), author["headers"], "image/png", visibility="reporters").json()
    assert citizen_photo["visibility"] == "agents"                 # un citoyen ne publie pas pour les autres citoyens
    # un deuxième citoyen confirme l'incident : il devient « concerné » mais ne voit pas la photo du premier
    client.post(f"/api/incidents/{inc['id']}/confirm", headers=other["headers"])
    assert client.get(citizen_photo["url"], headers=other["headers"]).status_code == 404
    proof = _up(client, inc["id"], _png(), sonede["headers"], "image/png", visibility="reporters",
                caption="Conduite réparée").json()
    internal = _up(client, inc["id"], _png(), sonede["headers"], "image/png").json()
    ids = lambda h: [a["id"] for a in client.get(f"/api/incidents/{inc['id']}/attachments", headers=h).json()]  # noqa: E731
    assert ids(sonede["headers"]) == [citizen_photo["id"], proof["id"], internal["id"]]
    assert ids(author["headers"]) == [citizen_photo["id"], proof["id"]]
    assert ids(other["headers"]) == [proof["id"]]
    assert client.get(internal["url"], headers=author["headers"]).status_code == 404
    assert client.get(f"/api/incidents/{inc['id']}/attachments", headers=new_citizen(client)["headers"]).status_code == 403
    assert client.get(proof["url"], headers=steg["headers"]).status_code == 403            # autre organisme
    assert _up(client, inc["id"], _png(), steg["headers"], "image/png").status_code == 403


def test_delete_rights_and_history(client, sonede):
    author, other = new_citizen(client), new_citizen(client)
    inc = _report(client, author, lat=35.88)
    client.post(f"/api/incidents/{inc['id']}/confirm", headers=other["headers"])
    a = _up(client, inc["id"], _png(), author["headers"], "image/png").json()
    b = _up(client, inc["id"], _png(), other["headers"], "image/png").json()
    assert client.delete(f"/api/attachments/{b['id']}", headers=author["headers"]).status_code == 404
    assert client.delete(f"/api/attachments/{a['id']}", headers=author["headers"]).status_code == 204
    assert client.get(a["url"], headers=sonede["headers"]).status_code == 404
    assert client.delete(f"/api/attachments/{b['id']}", headers=sonede["headers"]).status_code == 204   # modération
    hist = client.get(f"/api/incidents/{inc['id']}/history", headers=sonede["headers"]).json()["events"]
    photos = [e["changes"]["photo"] for e in hist if e["changes"] and "photo" in e["changes"]]
    assert photos == [[None, a["id"]], [None, b["id"]], [a["id"], None], [b["id"], None]]
    log = client.get("/api/admin/audit", headers=_admin(client)).json()
    assert sum(e["action"] == "attachment.delete" for e in log) >= 2


def _admin(client):
    from conftest import ADMIN, login
    return login(client, *ADMIN)


def test_limits(client, sonede):
    author = new_citizen(client)
    inc = _report(client, author, lat=35.90)
    for _ in range(5):
        assert _up(client, inc["id"], _png(), author["headers"], "image/png").status_code == 201
    assert _up(client, inc["id"], _png(), author["headers"], "image/png").status_code == 409
    client.post(f"/api/incidents/{inc['id']}/transition", json={"to": "rejected", "note": "Doublon"}, headers=sonede["headers"])
    other = _report(client, author, lat=35.95)
    client.post(f"/api/incidents/{other['id']}/transition", json={"to": "rejected", "note": "Doublon"}, headers=sonede["headers"])
    assert _up(client, other["id"], _png(), author["headers"], "image/png").status_code == 409     # incident clos
