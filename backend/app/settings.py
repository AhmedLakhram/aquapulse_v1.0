"""Configuration par environnement.

AQUAPULSE_ENV = local (par défaut) | test | staging | production

- local / test : démarrage facile (clé aléatoire possible, données de démonstration par défaut).
- staging / production : mode strict. L'application REFUSE de démarrer s'il manque un réglage
  indispensable, plutôt que de tourner avec une configuration dangereuse.
"""
import os

STRICT_ENVS = {"staging", "production"}


class ConfigError(RuntimeError):
    """Configuration incomplète ou dangereuse pour l'environnement choisi."""


def env_name() -> str:
    return os.environ.get("AQUAPULSE_ENV", "local").strip().lower() or "local"


def is_strict() -> bool:
    return env_name() in STRICT_ENVS


def seed_enabled() -> bool:
    """Données de démonstration : actives par défaut en local, désactivées par défaut en staging/production."""
    default = "0" if is_strict() else "1"
    return os.environ.get("AQUAPULSE_SEED", default) != "0"


def cors_origins() -> list[str]:
    """Origines autorisées à appeler l'API depuis un navigateur (ex. le site Cloudflare Pages).
    Liste séparée par des virgules dans AQUAPULSE_CORS_ORIGINS. Vide = même origine uniquement."""
    raw = os.environ.get("AQUAPULSE_CORS_ORIGINS", "")
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    return default if raw is None or raw.strip() == "" else raw.strip() not in ("0", "false", "non", "no")


def email_verification_required() -> bool:
    """Connexion refusée tant que l'e-mail n'est pas vérifié. Par défaut : oui en staging/production."""
    return _flag("AQUAPULSE_REQUIRE_EMAIL_VERIFICATION", is_strict())


def mail_backend() -> str:
    """console : les e-mails sont écrits dans le terminal (développement) · smtp : envoi réel."""
    return os.environ.get("AQUAPULSE_MAIL_BACKEND", "console").strip().lower() or "console"


def public_url() -> str:
    """Adresse du site, utilisée dans les liens envoyés par e-mail."""
    return os.environ.get("AQUAPULSE_PUBLIC_URL", "http://127.0.0.1:8000").strip().rstrip("/")


def cookie_secure() -> bool:
    return _flag("AQUAPULSE_COOKIE_SECURE", is_strict())


def cookie_samesite() -> str:
    """lax (site et API sur le même domaine, ex. www. et api.aquapulse.tn) · none (domaines différents,
    ex. *.pages.dev → *.onrender.com ; impose Secure) · strict."""
    v = os.environ.get("AQUAPULSE_COOKIE_SAMESITE", "lax").strip().lower()
    return v if v in ("lax", "strict", "none") else "lax"


def check() -> None:
    """Appelé au démarrage. En mode strict, liste tous les problèmes d'un coup."""
    if not is_strict():
        return
    problems = []
    secret = os.environ.get("AQUAPULSE_SECRET", "")
    if len(secret) < 32:
        problems.append("AQUAPULSE_SECRET doit être défini (au moins 32 caractères aléatoires).")
    if os.environ.get("AQUAPULSE_DEMO_USERS") == "1":
        problems.append("AQUAPULSE_DEMO_USERS=1 est interdit hors environnement local.")
    if seed_enabled():
        problems.append("AQUAPULSE_SEED=1 est interdit hors environnement local "
                        "(les incidents de démonstration passeraient pour de vrais incidents).")
    origins = cors_origins()
    if "*" in origins:
        problems.append("AQUAPULSE_CORS_ORIGINS ne doit pas contenir « * » : listez les domaines du site.")
    bad = [o for o in origins if o != "*" and not o.startswith("https://")]
    if bad:
        problems.append("Origines CORS non HTTPS refusées en production : " + ", ".join(bad))
    if mail_backend() == "console":
        problems.append("AQUAPULSE_MAIL_BACKEND=smtp est obligatoire hors environnement local "
                        "(sinon les e-mails de vérification et de mot de passe oublié ne partent jamais).")
    elif mail_backend() == "smtp":
        missing = [k for k in ("AQUAPULSE_SMTP_HOST", "AQUAPULSE_MAIL_FROM") if not os.environ.get(k)]
        if missing:
            problems.append("Envoi d'e-mails : définir " + ", ".join(missing) + ".")
    else:
        problems.append(f"AQUAPULSE_MAIL_BACKEND inconnu : {mail_backend()} (console ou smtp).")
    if not public_url().startswith("https://"):
        problems.append("AQUAPULSE_PUBLIC_URL doit être l'adresse HTTPS du site (liens envoyés par e-mail).")
    storage = os.environ.get("AQUAPULSE_STORAGE", "local")
    if storage == "local":
        problems.append("AQUAPULSE_STORAGE=supabase est obligatoire hors environnement local "
                        "(le disque d'un hébergeur comme Render est effacé à chaque redémarrage : photos et APK perdus).")
    elif storage == "supabase":
        missing = [k for k in ("AQUAPULSE_SUPABASE_URL", "AQUAPULSE_SUPABASE_SERVICE_KEY") if not os.environ.get(k)]
        if missing:
            problems.append("Stockage Supabase : définir " + ", ".join(missing) + ".")
    if cookie_samesite() == "none" and not cookie_secure():
        problems.append("AQUAPULSE_COOKIE_SAMESITE=none impose AQUAPULSE_COOKIE_SECURE=1.")
    if problems:
        raise ConfigError(f"Configuration refusée pour AQUAPULSE_ENV={env_name()} :\n- " + "\n- ".join(problems))
