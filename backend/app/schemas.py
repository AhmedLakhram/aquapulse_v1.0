"""Modèles de validation des requêtes."""
import os
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from . import geo

# Format de matricule par organisme (à adapter aux vrais formats STEG / SONEDE via l'environnement)
MATRICULE_PATTERNS = {
    "steg": os.environ.get("AQUAPULSE_MATRICULE_STEG", r"^[A-Z0-9/-]{4,20}$"),
    "sonede": os.environ.get("AQUAPULSE_MATRICULE_SONEDE", r"^[A-Z0-9/-]{4,20}$"),
}

EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$"


def _norm(v):
    return v.strip() if isinstance(v, str) else v


def _check_password(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Le mot de passe doit contenir au moins 8 caractères")
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Le mot de passe doit contenir au moins une lettre et un chiffre")
    return v


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=254, pattern=EMAIL_RE)
    password: str = Field(max_length=128)

    @field_validator("name", mode="before")
    @classmethod
    def _n(cls, v):
        return _norm(v)

    @field_validator("email", mode="before")
    @classmethod
    def _e(cls, v):
        return _norm(v).lower() if isinstance(v, str) else v

    @field_validator("password")
    @classmethod
    def _p(cls, v):
        return _check_password(v)


class RegisterAgentIn(RegisterIn):
    org: Literal["steg", "sonede"]
    matricule: str = Field(min_length=4, max_length=20)

    @field_validator("matricule", mode="before")
    @classmethod
    def _m(cls, v):
        return _norm(v).upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _format(self):
        if not re.match(MATRICULE_PATTERNS[self.org], self.matricule):
            raise ValueError(f"Format de matricule invalide pour {self.org.upper()}")
        return self


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)
    otp: str | None = Field(default=None, max_length=12)          # code de double authentification
    # web : jeton de renouvellement en cookie HttpOnly · mobile : renvoyé dans la réponse (stockage sécurisé)
    client: Literal["web", "mobile"] = "web"

    @field_validator("email", mode="before")
    @classmethod
    def _e(cls, v):
        return _norm(v).lower() if isinstance(v, str) else v


class EmailIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email", mode="before")
    @classmethod
    def _e(cls, v):
        return _norm(v).lower() if isinstance(v, str) else v


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class RefreshIn(BaseModel):
    refresh_token: str | None = Field(default=None, min_length=20, max_length=200)


class ResetPasswordIn(TokenIn):
    password: str = Field(max_length=128)

    @field_validator("password")
    @classmethod
    def _p(cls, v):
        return _check_password(v)


class MfaCodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class MfaDisableIn(MfaCodeIn):
    password: str = Field(min_length=1, max_length=200)


class DeleteAccountIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)      # confirmation : le mot de passe actuel


class ReportIn(BaseModel):
    type: Literal["elec", "water", "leak"]
    description: str = Field(default="", max_length=500)
    lat: float = Field(ge=geo.LAT_MIN, le=geo.LAT_MAX)
    lng: float = Field(ge=geo.LNG_MIN, le=geo.LNG_MAX)


class IncidentPatch(BaseModel):
    """Champs descriptifs. L'état se change par POST /api/incidents/{id}/transition."""
    eta: str | None = Field(default=None, min_length=1, max_length=120)
    level: Literal["low", "mid", "high"] | None = None
    src: Literal["confirmed", "official"] | None = None
    description: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def not_empty(self):
        if all(v is None for v in (self.eta, self.level, self.src, self.description)):
            raise ValueError("Aucune modification fournie")
        return self


class IncidentIn(BaseModel):
    net: Literal["elec", "water"]
    kind: str = Field(min_length=3, max_length=80)
    gov: str
    place: str = Field(min_length=2, max_length=80)
    lat: float = Field(ge=geo.LAT_MIN, le=geo.LAT_MAX)
    lng: float = Field(ge=geo.LNG_MIN, le=geo.LNG_MAX)
    level: Literal["low", "mid", "high"] = "mid"
    eta: str = Field(default="Non estimé", max_length=120)
    state: Literal["accepted", "in_progress"] = "in_progress"
    description: str = Field(default="", max_length=500)
    src: Literal["official", "confirmed"] = "official"

    @model_validator(mode="after")
    def known_gov(self):
        if self.gov not in geo.GOV:
            raise ValueError("Gouvernorat inconnu")
        return self


class TransitionIn(BaseModel):
    to: Literal["reported", "verifying", "accepted", "assigned", "in_progress", "resolved", "rejected"]
    note: str = Field(default="", max_length=1000)


def _check_eta(v):
    if v is None:
        return v
    import time
    now = int(time.time() * 1000)
    if not (now - 86_400_000 <= v <= now + 366 * 86_400_000):
        raise ValueError("Date prévue hors limites (de hier à un an)")
    return v


class TeamIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    gov: str | None = None
    org: Literal["steg", "sonede"] | None = None          # administrateur seulement

    _n = field_validator("name", mode="before")(_norm)

    @field_validator("gov")
    @classmethod
    def _g(cls, v):
        if v is not None and v not in geo.GOV:
            raise ValueError("Gouvernorat inconnu")
        return v


class TeamPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    active: bool | None = None

    _n = field_validator("name", mode="before")(_norm)


class InterventionIn(BaseModel):
    team_id: int
    lead_id: int | None = None
    description: str = Field(default="", max_length=1000)
    eta_at: int | None = None

    _e = field_validator("eta_at")(_check_eta)


class InterventionPatch(BaseModel):
    team_id: int | None = None
    lead_id: int | None = None
    description: str | None = Field(default=None, max_length=1000)
    eta_at: int | None = None

    _e = field_validator("eta_at")(_check_eta)

    @model_validator(mode="after")
    def not_empty(self):
        if not self.model_fields_set:
            raise ValueError("Aucune modification fournie")
        return self


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=1000)
    internal: bool = True

    _n = field_validator("body", mode="before")(_norm)


class ScheduledIn(BaseModel):
    net: Literal["elec", "water"]
    gov: str
    place: str = Field(min_length=2, max_length=80)
    starts_at: int = Field(gt=0)
    ends_at: int = Field(gt=0)
    why: str = Field(min_length=3, max_length=200)
    lat: float = Field(ge=geo.LAT_MIN, le=geo.LAT_MAX)
    lng: float = Field(ge=geo.LNG_MIN, le=geo.LNG_MAX)

    @model_validator(mode="after")
    def check(self):
        if self.gov not in geo.GOV:
            raise ValueError("Gouvernorat inconnu")
        if self.ends_at <= self.starts_at:
            raise ValueError("La fin doit suivre le début")
        return self


class ApproveIn(BaseModel):
    govs: list[str] = Field(default_factory=list, max_length=24)

    @field_validator("govs")
    @classmethod
    def _g(cls, v):
        bad = [g for g in v if g not in geo.GOV]
        if bad:
            raise ValueError("Gouvernorat inconnu : " + ", ".join(bad))
        return list(dict.fromkeys(v))


class ReviewIn(BaseModel):
    note: str = Field(default="", max_length=200)
