"""Stockage Supabase (production) : testé contre une fausse API Supabase (aucun appel réseau)."""
import json

import httpx
import pytest

from app.storage import SupabaseStorage

KEY = "0123456789abcdef0123456789abcdef.webp"


def _store(handler):
    client = httpx.Client(transport=httpx.MockTransport(handler), headers={"Authorization": "Bearer service"})
    return SupabaseStorage("https://projet.supabase.co/", "service", "ecoalert-private", client=client)


def test_put_get_delete_and_signed_url(tmp_path):
    seen, files = [], {}

    def handler(req: httpx.Request):
        seen.append((req.method, req.url.path))
        assert req.headers["Authorization"] == "Bearer service"
        if req.method == "POST" and "/object/sign/" in req.url.path:
            assert json.loads(req.content) == {"expiresIn": 300}
            return httpx.Response(200, json={"signedURL": "/object/sign/ecoalert-private/x.apk?token=abc"})
        if req.method == "POST":
            files[req.url.path] = req.read()
            assert req.headers["x-upsert"] == "false"
            return httpx.Response(200, json={"Key": "ok"})
        if req.method == "GET":
            return httpx.Response(200, content=files[req.url.path]) if req.url.path in files else httpx.Response(400)
        if req.method == "DELETE":
            assert json.loads(req.content) == {"prefixes": [KEY]}
            return httpx.Response(200, json=[])
        return httpx.Response(500)

    s = _store(handler)
    s.put(KEY, b"image")
    assert s.get(KEY) == b"image"
    s.delete(KEY)
    big = tmp_path / "x.part"
    big.write_bytes(b"PK" * 1000)
    s.put_file("fedcba9876543210fedcba9876543210.apk", big)
    assert not big.exists()                                   # fichier temporaire supprimé après envoi
    url = s.signed_url("fedcba9876543210fedcba9876543210.apk", 300, "ecoalert-tn-1.0.0.apk")
    assert url == "https://projet.supabase.co/storage/v1/object/sign/ecoalert-private/x.apk?token=abc&download=ecoalert-tn-1.0.0.apk"
    assert ("POST", "/storage/v1/object/ecoalert-private/" + KEY) in seen
    with pytest.raises(FileNotFoundError):
        s.get("ffffffffffffffffffffffffffffffff.webp")


def test_keys_cannot_escape_the_bucket():
    s = _store(lambda req: httpx.Response(200))
    with pytest.raises(ValueError):
        s.get("../autre-bucket/secret.webp")
