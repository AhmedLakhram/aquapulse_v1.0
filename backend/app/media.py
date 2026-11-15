"""Contrôle et nettoyage des photos envoyées.

Toute image est DÉCODÉE puis RÉENCODÉE en WebP par Pillow :
- les métadonnées (EXIF dont la position GPS, XMP, IPTC, profils, commentaires) ne sont pas recopiées ;
- un fichier qui n'est pas réellement une image JPEG / PNG / WebP est refusé, quel que soit son nom ou son type annoncé ;
- l'orientation EXIF est appliquée aux pixels avant d'être supprimée (photo de téléphone droite) ;
- la taille est limitée (côté le plus long : 2560 px) et le fichier réduit (Green IT).
"""
import hashlib
import io
import warnings

from PIL import Image, ImageOps

ALLOWED = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
MAX_BYTES = 8 * 1024 * 1024
MAX_SIDE = 2560
MAX_PIXELS = 40_000_000           # protège contre les « bombes de décompression »


class MediaError(ValueError):
    pass


def clean_image(data: bytes, declared: str) -> dict:
    if declared not in ALLOWED:
        raise MediaError("Format non accepté : photo JPEG, PNG ou WebP uniquement")
    if not data:
        raise MediaError("Fichier vide")
    if len(data) > MAX_BYTES:
        raise MediaError("Photo trop lourde (8 Mo au maximum)")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(data))
            if img.format != ALLOWED[declared]:
                raise MediaError("Le contenu du fichier ne correspond pas à son type")
            if img.width * img.height > MAX_PIXELS:
                raise MediaError("Image trop grande")
            img.load()
    except MediaError:
        raise
    except (Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise MediaError("Image trop grande") from None
    except Exception:  # noqa: BLE001 — fichier corrompu ou qui n'est pas une image
        raise MediaError("Fichier illisible : ce n'est pas une image valide") from None

    img = ImageOps.exif_transpose(img)
    if getattr(img, "n_frames", 1) > 1:
        img.seek(0)
    alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    img = img.convert("RGBA" if alpha else "RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    # Aucune option exif= / icc_profile= / xmp= : rien n'est recopié
    img.save(out, "WEBP", quality=80, method=4)
    clean = out.getvalue()
    return {"data": clean, "mime": "image/webp", "ext": "webp", "width": img.width, "height": img.height,
            "size": len(clean), "sha256": hashlib.sha256(clean).hexdigest()}
