"""Stockage privé des pièces jointes.

Les fichiers ne sont JAMAIS servis comme fichiers statiques : ils passent par
GET /api/attachments/{id}/file, qui vérifie les droits à chaque lecture.

AQUAPULSE_STORAGE :
- local (défaut) : dossier AQUAPULSE_UPLOAD_DIR (par défaut backend/uploads, hors de Git et hors du site) ;
- (phase 8) supabase : bucket privé Supabase Storage, même interface (put / get / delete).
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


def backend():
    kind = os.environ.get("AQUAPULSE_STORAGE", "local")
    if kind != "local":
        raise RuntimeError(f"Stockage « {kind} » non disponible dans cette version (prévu en phase 8)")
    return LocalStorage(os.environ.get("AQUAPULSE_UPLOAD_DIR", str(BACKEND_DIR / "uploads")))
