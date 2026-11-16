"""v1.0 — protection des positions GPS et configuration de production."""
import pytest

from app import db, geo, settings
from conftest import new_citizen

REPORT = {"type": "water", "description": "Plus d'eau", "lat": 36.71234, "lng": 9.43219}


# ---------- Positions GPS ----------
def test_blur_hides_exact_position_but_stays_close():
    lat, lng = 36.71234, 9.43219
    b = geo.blur(lat, lng)
    assert b != (lat, lng)
    assert geo.haversine_m(lat, lng, *b) < 400            # reste dans le quartier
    assert geo.blur(36.7101, 9.4301) == geo.blur(36.7149, 9.4349)   # même case = même position affichée


def test_public_list_never_shows_exact_citizen_position(client):
    inc = client.post("/api/reports", json=REPORT, headers=new_citizen(client)["headers"]).json()["incident"]
    public = next(i for i in client.get("/api/incidents").json() if i["id"] == inc["id"])
    assert (public["lat"], public["lng"]) != (REPORT["lat"], REPORT["lng"])
    assert public["approx"] is True


def test_merged_report_does_not_reveal_first_reporter_position(client):
    spot = dict(REPORT, lat=36.41234, lng=9.13219)
    first = client.post("/api/reports", json=spot, headers=new_citizen(client)["headers"]).json()["incident"]
    second = client.post("/api/reports", json=dict(spot, lat=spot["lat"] + 0.0005),
                         headers=new_citizen(client)["headers"]).json()
    assert second["merged"] and second["incident"]["id"] == first["id"]
    assert (second["incident"]["lat"], second["incident"]["lng"]) != (spot["lat"], spot["lng"])


def test_position_stays_blurred_after_agent_confirmation(client, steg):
    body = dict(REPORT, type="elec", lat=36.61234, lng=9.33219)
    inc = client.post("/api/reports", json=body, headers=new_citizen(client)["headers"]).json()["incident"]
    assert client.patch(f"/api/incidents/{inc['id']}", json={"src": "confirmed"}, headers=steg["headers"]).status_code == 200
    public = next(i for i in client.get("/api/incidents").json() if i["id"] == inc["id"])
    assert public["src"] == "confirmed" and public["approx"] is True
    assert (public["lat"], public["lng"]) != (body["lat"], body["lng"])


def test_agent_still_sees_exact_position(client, steg):
    body = dict(REPORT, type="elec", lat=36.51234, lng=9.23219)
    inc = client.post("/api/reports", json=body, headers=new_citizen(client)["headers"]).json()["incident"]
    mine = next(i for i in client.get("/api/agent/incidents", headers=steg["headers"]).json() if i["id"] == inc["id"])
    assert (mine["lat"], mine["lng"]) == (body["lat"], body["lng"])


def test_official_incidents_keep_their_position(client):
    official = [i for i in client.get("/api/incidents").json() if i["src"] == "official"]
    assert official and all(i["approx"] is False for i in official)


# ---------- Configuration de production ----------
@pytest.fixture()
def prod(monkeypatch):
    monkeypatch.setenv("AQUAPULSE_ENV", "production")
    for k in ("AQUAPULSE_SEED", "AQUAPULSE_DEMO_USERS", "AQUAPULSE_CORS_ORIGINS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AQUAPULSE_SECRET", "x" * 40)
    monkeypatch.setenv("AQUAPULSE_MAIL_BACKEND", "smtp")
    monkeypatch.setenv("AQUAPULSE_SMTP_HOST", "smtp.exemple.tn")
    monkeypatch.setenv("AQUAPULSE_MAIL_FROM", "AquaPulse <ne-pas-repondre@exemple.tn>")
    monkeypatch.setenv("AQUAPULSE_PUBLIC_URL", "https://aquapulse.exemple.tn")
    monkeypatch.setenv("AQUAPULSE_STORAGE", "supabase")
    monkeypatch.setenv("AQUAPULSE_SUPABASE_URL", "https://projet.supabase.co")
    monkeypatch.setenv("AQUAPULSE_SUPABASE_SERVICE_KEY", "cle-de-test")
    for k in ("AQUAPULSE_COOKIE_SAMESITE", "AQUAPULSE_COOKIE_SECURE", "AQUAPULSE_REQUIRE_EMAIL_VERIFICATION"):
        monkeypatch.delenv(k, raising=False)
    return monkeypatch


def test_production_disables_demo_data_by_default(prod):
    assert settings.seed_enabled() is False
    settings.check()


def test_production_secures_sessions_by_default(prod):
    assert settings.email_verification_required() is True
    assert settings.cookie_secure() is True


@pytest.mark.parametrize("var,value,expected", [
    ("AQUAPULSE_SECRET", "court", "AQUAPULSE_SECRET"),
    ("AQUAPULSE_SEED", "1", "AQUAPULSE_SEED"),
    ("AQUAPULSE_DEMO_USERS", "1", "AQUAPULSE_DEMO_USERS"),
    ("AQUAPULSE_CORS_ORIGINS", "*", "« * »"),
    ("AQUAPULSE_CORS_ORIGINS", "http://site.tn", "non HTTPS"),
    ("AQUAPULSE_MAIL_BACKEND", "console", "AQUAPULSE_MAIL_BACKEND=smtp"),
    ("AQUAPULSE_SMTP_HOST", "", "AQUAPULSE_SMTP_HOST"),
    ("AQUAPULSE_PUBLIC_URL", "http://aquapulse.tn", "AQUAPULSE_PUBLIC_URL"),
    ("AQUAPULSE_COOKIE_SECURE", "0", "AQUAPULSE_COOKIE_SECURE"),
    ("AQUAPULSE_STORAGE", "local", "AQUAPULSE_STORAGE=supabase"),
    ("AQUAPULSE_SUPABASE_SERVICE_KEY", "", "AQUAPULSE_SUPABASE_SERVICE_KEY"),
])
def test_production_refuses_dangerous_settings(prod, var, value, expected):
    prod.setenv(var, value)
    if var == "AQUAPULSE_COOKIE_SECURE":
        prod.setenv("AQUAPULSE_COOKIE_SAMESITE", "none")
    with pytest.raises(settings.ConfigError) as err:
        settings.check()
    assert expected in str(err.value)


def test_production_never_prints_a_generated_admin_password(prod, tmp_path, capsys):
    prod.setattr(db, "DATABASE_URL", None)   # ce test vise SQLite
    prod.setattr(db, "DB_PATH", str(tmp_path / "prod.db"))
    prod.delenv("AQUAPULSE_ADMIN_PASSWORD", raising=False)
    with pytest.raises(settings.ConfigError):
        db.init_db()
    assert "mot de passe" not in capsys.readouterr().out


def test_local_mode_is_unchanged(monkeypatch):
    monkeypatch.delenv("AQUAPULSE_ENV", raising=False)
    monkeypatch.delenv("AQUAPULSE_SEED", raising=False)
    assert settings.is_strict() is False and settings.seed_enabled() is True
    settings.check()
