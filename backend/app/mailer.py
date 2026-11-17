"""Envoi des e-mails (vérification d'adresse, mot de passe oublié).

AQUAPULSE_MAIL_BACKEND :
- console (défaut, local uniquement) : l'e-mail est écrit dans le terminal et gardé dans `outbox` (tests) ;
- smtp : envoi réel. Variables : AQUAPULSE_SMTP_HOST, AQUAPULSE_SMTP_PORT (587), AQUAPULSE_SMTP_USER,
  AQUAPULSE_SMTP_PASSWORD, AQUAPULSE_SMTP_STARTTLS (1), AQUAPULSE_MAIL_FROM.
  Fonctionne avec tout fournisseur SMTP (Brevo, Resend, Mailjet, serveur de l'organisme…).
"""
import logging
import os
import smtplib
import sys
from email.message import EmailMessage

from . import settings

log = logging.getLogger("aquapulse.mail")
outbox: list[dict] = []          # e-mails « envoyés » par le mode console (consultés par les tests)


def send(to: str, subject: str, body: str) -> None:
    backend = settings.mail_backend()
    if backend == "smtp":
        _send_smtp(to, subject, body)
        return
    outbox.append({"to": to, "subject": subject, "body": body})
    del outbox[:-50]
    text = f"\n[EcoAlert] E-mail (mode console, non envoyé) à {to}\n  Objet : {subject}\n{body}\n"
    # La console Windows (cp1252) ne sait pas afficher l'arabe : caractères remplacés plutôt qu'une erreur
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(text.encode(enc, errors="replace").decode(enc, errors="replace"), flush=True)


def _send_smtp(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = os.environ["AQUAPULSE_MAIL_FROM"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    host = os.environ["AQUAPULSE_SMTP_HOST"]
    port = int(os.environ.get("AQUAPULSE_SMTP_PORT", "587"))
    with smtplib.SMTP(host, port, timeout=15) as s:
        if os.environ.get("AQUAPULSE_SMTP_STARTTLS", "1") != "0":
            s.starttls()
        user = os.environ.get("AQUAPULSE_SMTP_USER")
        if user:
            s.login(user, os.environ.get("AQUAPULSE_SMTP_PASSWORD", ""))
        s.send_message(msg)
    log.info("e-mail envoyé (%s)", subject)


def send_safely(to: str, subject: str, body: str) -> bool:
    """N'interrompt pas la requête si le serveur d'e-mails est indisponible (l'erreur est journalisée)."""
    try:
        send(to, subject, body)
        return True
    except Exception as e:  # noqa: BLE001
        # cause sur la même ligne (recherche facile dans les journaux de Render) ; jamais le mot de passe SMTP
        log.error("échec d'envoi d'e-mail : %s : %s", type(e).__name__, str(e)[:300], exc_info=True)
        return False


def verification_email(name: str, link: str) -> tuple[str, str]:
    return ("EcoAlert TN — confirmez votre adresse e-mail",
            f"Bonjour {name},\n\nPour activer votre compte EcoAlert TN, ouvrez ce lien (valable 48 heures) :\n"
            f"{link}\n\nSi vous n'avez pas créé de compte, ignorez ce message.\n\n"
            "مرحبًا،\nلتفعيل حسابك في EcoAlert TN، افتح الرابط أعلاه (صالح لمدة 48 ساعة).\n"
            "إذا لم تنشئ حسابًا، تجاهل هذه الرسالة.\n")


def reset_email(name: str, link: str) -> tuple[str, str]:
    return ("EcoAlert TN — réinitialisation du mot de passe",
            f"Bonjour {name},\n\nPour choisir un nouveau mot de passe, ouvrez ce lien (valable 1 heure) :\n"
            f"{link}\n\nSi vous n'avez rien demandé, ignorez ce message : votre mot de passe ne change pas.\n\n"
            "مرحبًا،\nلاختيار كلمة مرور جديدة، افتح الرابط أعلاه (صالح لمدة ساعة واحدة).\n"
            "إذا لم تطلب ذلك، تجاهل هذه الرسالة: كلمة المرور لن تتغير.\n")
