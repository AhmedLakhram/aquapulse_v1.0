"""Stockage privé des pièces jointes.

Les fichiers ne sont JAMAIS servis comme fichiers statiques : ils passent par
GET /api/attachments/{id}/file, qui vérifie les droits à chaque lecture.

AQUAPULSE_STORAGE :
- local (défaut) : dossier AQUAPULSE_UPLOAD_DIR (par défaut backend/uploads, hors de Git et hors du site) ;
- supabase : bucket PRIVÉ de Supabase Storage (production : le disque de Render est effacé à chaque
  redémarrage). Variables : AQUAPULSE_SUPABASE_URL (https://xxxx.supabase.co),
  AQUAPULSE_SUPABASE_SERVICE_KEY (clé secrète « sb_secret_… » ou ancienne « service_role » : serveur uniquement,
  jamais dans le site ni l'appli),
  AQUAPULSE_SUPABASE_BUCKET (défaut : ecoalert-private). Les gros fichiers (APK) sont donnés par une URL
  signée Supabase valable quelques minutes.
Les clés sont générées par le serveur (jamais à partir d'un nom de fichier envoyé par l'utilisateur).
"""
import os
import re
import secrets
import shutil
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
_KEY_RE = re.compile(r"^[0-9a-f]{32}\.[a-z0-9]{2,5}$")


class LocalStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        if not _KEY_RE.match(key):                  # défense en profondeur contre ../
            raise ValueError("clé de stockage invalide")
        return self.root / key[:2] / key

    def put(self, key: str, data: bytes) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".part")
        tmp.write_bytes(data)
        tmp.replace(p)

    def put_file(self, key: str, src: str | Path) -> None:
        """Range un fichier déjà écrit sur disque (gros fichiers : APK), sans le charger en mémoire."""
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), p)              # fonctionne aussi d'un disque à l'autre

    def temp_path(self) -> Path:
        """Fichier temporaire dans le dossier du stockage (même disque : rangement instantané)."""
        d = self.root / ".tmp"
        d.mkdir(parents=True, exist_ok=True)
        return d / (secrets.token_hex(16) + ".part")

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def local_path(self, key: str) -> Path:
        """Chemin local (envoi en flux d'un gros fichier). Un stockage distant renverra une URL signée."""
        return self._path(key)

    def delete(self, key: str) -> None:
        try:
            self._path(key).unlink()
        except FileNotFoundError:
            pass


def new_key(ext: str) -> str:
    return secrets.token_hex(16) + "." + ext


class StorageError(Exception):
    """Le stockage a refusé ou n'a pas pu enregistrer un fichier. `too_large` : limite de taille dépassée."""

    def __init__(self, message: str, too_large: bool = False) -> None:
        super().__init__(message)
        self.too_large = too_large


class SupabaseStorage:
    """Même interface que LocalStorage, sur l'API REST de Supabase Storage (bucket privé)."""

    def __init__(self, url: str, key: str, bucket: str, client=None) -> None:
        import httpx
        self.base = url.rstrip("/") + "/storage/v1"
        self.bucket = bucket
        # Nouvelle clé secrète Supabase (sb_secret_…) : en-tête apikey seulement (ce n'est pas un JWT).
        # Ancienne clé service_role (JWT) : apikey + Authorization: Bearer.
        headers = {"apikey": key} if key.startswith("sb_") else {"apikey": key, "Authorization": f"Bearer {key}"}
        self.http = client or httpx.Client(timeout=120, headers=headers)

    def _obj(self, key: str) -> str:
        if not _KEY_RE.match(key):
            raise ValueError("clé de stockage invalide")
        return f"{self.base}/object/{self.bucket}/{key}"

    @staticmethod
    def _mime(key: str) -> str:
        return {"webp": "image/webp", "apk": "application/vnd.android.package-archive"}.get(
            key.rsplit(".", 1)[-1], "application/octet-stream")

    @staticmethod
    def _check(r) -> None:
        """Traduit un refus de Supabase en message compréhensible (sans jamais y mettre la clé)."""
        if r.status_code < 400:
            return
        try:
            body = r.json()
            detail = str(body.get("message") or body.get("error") or "")
            code = str(body.get("statusCode") or r.status_code)
        except ValueError:
            detail, code = r.text[:200], str(r.status_code)
        if code == "413" or r.status_code == 413 or "maximum allowed size" in detail:
            raise StorageError("Fichier trop gros pour le stockage Supabase (limite de taille des fichiers du projet)",
                               too_large=True)
        raise StorageError(f"Stockage Supabase : refus {code} ({detail or 'sans détail'})")

    def _post(self, key: str, content) -> None:
        import httpx
        try:
            r = self.http.post(self._obj(key), content=content, headers={"Content-Type": self._mime(key), "x-upsert": "false"})
        except httpx.HTTPError as e:
            raise StorageError(f"Stockage Supabase injoignable ({type(e).__name__})") from None
        self._check(r)

    def put(self, key: str, data: bytes) -> None:
        self._post(key, data)

    def put_file(self, key: str, src: str | Path) -> None:
        try:
            with open(src, "rb") as f:                   # envoyé en flux
                self._post(key, f)
        finally:
            os.remove(src)

    def temp_path(self) -> Path:
        import tempfile
        return Path(tempfile.gettempdir()) / (secrets.token_hex(16) + ".part")

    def get(self, key: str) -> bytes:
        r = self.http.get(self._obj(key))
        if r.status_code in (400, 404):
            raise FileNotFoundError(key)
        r.raise_for_status()
        return r.content

    def delete(self, key: str) -> None:
        r = self.http.request("DELETE", f"{self.base}/object/{self.bucket}", json={"prefixes": [key]})
        if r.status_code not in (200, 404):
            r.raise_for_status()

    def signed_url(self, key: str, seconds: int, filename: str | None = None) -> str:
        r = self.http.post(f"{self.base}/object/sign/{self.bucket}/{key}", json={"expiresIn": seconds})
        r.raise_for_status()
        url = self.base + r.json()["signedURL"]
        return url + (f"&download={filename}" if filename else "")


_backend = None


def backend():
    """Stockage choisi par AQUAPULSE_STORAGE (une seule instance pour Supabase : connexions réutilisées)."""
    global _backend
    kind = os.environ.get("AQUAPULSE_STORAGE", "local")
    if kind == "local":
        return LocalStorage(os.environ.get("AQUAPULSE_UPLOAD_DIR", str(BACKEND_DIR / "uploads")))
    if kind == "supabase":
        if _backend is None:
            _backend = SupabaseStorage(os.environ["AQUAPULSE_SUPABASE_URL"], os.environ["AQUAPULSE_SUPABASE_SERVICE_KEY"],
                                       os.environ.get("AQUAPULSE_SUPABASE_BUCKET", "ecoalert-private"))
        return _backend
    raise RuntimeError(f"AQUAPULSE_STORAGE inconnu : {kind} (local ou supabase)")
