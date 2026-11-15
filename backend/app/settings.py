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
    if problems:
        raise ConfigError(f"Configuration refusée pour AQUAPULSE_ENV={env_name()} :\n- " + "\n- ".join(problems))
