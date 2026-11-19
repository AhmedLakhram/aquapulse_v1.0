"""Phase 7 : Green Impact (mesures réelles) et détection d'anomalies explicable."""
import pytest

from app import anomalies, db, green, metrics
from conftest import new_agent

DAY = 86_400_000
FUT = None          # « maintenant » fictif, loin dans le futur : les incidents de démonstration sont hors période
_created: list[int] = []


def _inc(c, net="water", kind="Fuite d'eau", gov="Tunis", state="reported", src="citizen", age_days=1.0,
         resolved_after_h=None, delegation=None, lat=36.80, lng=10.18, now=None):
    now = now or db.now_ms()
    t = int(now - age_days * DAY)
    iid = c.insert(
        """INSERT INTO incidents(net,kind,src,gov,delegation,place,lat,lng,level,users,eta,status,state,description,created_at,updated_at)
           VALUES(?,?,?,?,?,?,?,?,'low',1,'Non estimé',?,?,'',?,?)""",
        (net, kind, src, gov, delegation, "Test", lat, lng, state, state, t, t))
    _created.append(iid)
    if resolved_after_h is not None:
        c.execute("""INSERT INTO incident_events(incident_id,at,kind,from_state,to_state,note)
                     VALUES(?,?,'state','in_progress','resolved','ok')""", (iid, t + int(resolved_after_h * 3_600_000)))
    return iid


@pytest.fixture()
def clean(client):
    """Les incidents créés par le test sont effacés ensuite (les autres tests utilisent la base de démonstration)."""
    global FUT
    FUT = db.now_ms() + 3000 * DAY
    metrics.reset()
    yield
    with db.conn() as c:
        for iid in _created:
            c.execute("DELETE FROM incidents WHERE id=?", (iid,))
    _created.clear()


# ---------- Green Impact ----------
def test_water_and_energy_impact_use_only_real_records(client, clean):
    with db.conn() as c:
        _inc(c, state="resolved", resolved_after_h=2, now=FUT)
        _inc(c, state="resolved", resolved_after_h=10, now=FUT)
        _inc(c, state="resolved", now=FUT)                         # résolu sans historique (import v0.3) : pas de durée
        _inc(c, state="in_progress", kind="Coupure d'eau", gov="Ariana", now=FUT)
        _inc(c, state="rejected", now=FUT)
        _inc(c, state="reported", age_days=200, now=FUT)           # hors période
        _inc(c, src="ai", state="forecast", now=FUT)               # prévision IA : jamais comptée
        _inc(c, net="elec", kind="Coupure d'électricité", state="resolved", resolved_after_h=4, now=FUT)
        d = {"water": green.water_impact(c, 90, FUT), "elec": green.energy_impact(c, 90, FUT)}
    api = client.get("/api/green?days=90").json()
    assert api["days"] == 90 and {"water", "elec", "digital"} <= set(api)
    w = d["water"]
    assert (w["incidents"], w["resolved"], w["open"], w["rejected"]) == (4, 3, 1, 1)
    assert w["leaks"] == {"reported": 3, "resolved": 3}
    assert w["repair_hours"] == {"samples": 2, "median": 6.0, "p90": 10.0}
    assert w["water_saved_liters"] is None and "aucun débit" in w["water_saved_note"]
    assert {g["gov"]: g["total"] for g in w["by_gov"]} == {"Tunis": 3, "Ariana": 1}
    assert sum(x["created"] for x in w["weekly"]) == 4
    e = d["elec"]
    assert e["incidents"] == 1 and e["repair_hours"]["median"] == 4.0
    assert e["consumption_kwh"] is None and e["consumption_note"]


def test_digital_measures_page_weight_compression_and_server(client, clean):
    page = client.get("/carte")
    assert page.headers.get("content-encoding") == "gzip"            # pages compressées
    js = client.get("/static/assets/common.js")
    again = client.get("/static/assets/common.js", headers={"If-None-Match": js.headers["etag"]})
    assert again.status_code == 304                                   # cache du navigateur
    assert js.headers["cache-control"] == "no-cache" and page.headers["cache-control"] == "no-cache"
    d = client.get("/api/green").json()["digital"]
    carte = next(p for p in d["pages"] if p["route"] == "/carte")
    assert 0 < carte["gzip_bytes"] < carte["bytes"] and carte["files"] >= 3
    assert "cdnjs.cloudflare.com" in carte["external"]
    with db.conn() as c:
        n = c.execute("SELECT COUNT(*) FROM attachments").scalar()
    assert d["photos"]["count"] == n and (d["photos"]["avg_bytes"] is None) == (n == 0)
    s = d["server"]
    assert s["http"]["requests"] >= 1 and s["static"]["not_modified"] == 1 and s["sql"]["queries"] > 0
    assert "slowest" not in s["sql"]                                  # requêtes SQL : administrateur seulement


def test_server_details_admin_only(client, admin, citizen):
    assert client.get("/api/admin/green/server", headers=citizen["headers"]).status_code == 403
    r = client.get("/api/admin/green/server", headers=admin).json()
    assert isinstance(r["sql"]["slowest"], list)


def test_photos_and_apk_are_not_gzipped_again():
    assert metrics.route_key("/api/incidents/12/history") == "/api/incidents/{id}/history"
    assert "/api/attachments/" in metrics._SKIP_GZIP and "/api/beta/download/" in metrics._SKIP_GZIP


# ---------- Anomalies ----------
def test_poisson_tail():
    assert anomalies.poisson_sf(0, 2) == 1.0
    assert abs(anomalies.poisson_sf(1, 2) - (1 - 2.718281828 ** -2)) < 1e-6
    assert anomalies.poisson_sf(10, 1) < 1e-6


def test_surge_waits_for_enough_history(client, clean, monkeypatch):
    monkeypatch.setattr(anomalies, "SURGE_HISTORY_WEEKS", 100_000)     # plateforme « trop récente »
    with db.conn() as c:
        for _ in range(8):
            _inc(c, age_days=1, now=FUT)
        r = anomalies.detect(c, ["water"], now=FUT)
    assert r["surge_ready"] is False and not [a for a in r["anomalies"] if a["type"] == "surge"]


def test_surge_repeat_cluster_and_rejections(client, clean):
    now = FUT
    with db.conn() as c:
        for w in range(1, 9):                                         # 1 incident par semaine à Sousse
            _inc(c, gov="Sousse", age_days=7 * w + 2, now=now, state="resolved")
        for i in range(7):                                            # puis 7 en une semaine : hausse
            _inc(c, gov="Sousse", age_days=1 + i * 0.5, now=now, state="resolved", lat=35.8 + i * 0.1)
        for i in range(3):                                            # même délégation, 3 fois en 30 jours
            _inc(c, gov="Nabeul", delegation="Hammamet", age_days=5 + i * 5, now=now, state="resolved", lat=36.4 + i * 0.1)
        for i in range(3):                                            # 3 signalements ouverts à moins de 1 km
            _inc(c, gov="Tunis", age_days=0.1, now=now, lat=36.800 + i * 0.003, lng=10.180)
        for i in range(6):                                            # 4 rejetés sur 6 à Gabès
            _inc(c, gov="Gabès", age_days=3 + i, now=now, state="rejected" if i < 4 else "resolved", lat=33.0 + i * 0.1)
        r = anomalies.detect(c, ["water"], now=now)
        steg_view = anomalies.detect(c, ["elec"], now=now)
    kinds = {(a["type"], a["gov"]) for a in r["anomalies"]}
    assert r["surge_ready"] is True
    assert ("surge", "Sousse") in kinds
    assert ("repeat", "Nabeul") in kinds
    assert ("cluster", "Tunis") in kinds
    assert ("rejections", "Gabès") in kinds
    assert ("surge", "Gabès") not in kinds                            # les rejetés ne font pas une hausse
    assert ("surge", "Tunis") in kinds                                # 3 incidents contre 0 avant : inhabituel aussi
    surge = next(a for a in r["anomalies"] if a["type"] == "surge")
    assert surge["count"] == 7 and surge["baseline"] == 1.0 and "7 incidents" in surge["explanation"]
    assert steg_view["anomalies"] == []                               # réseau électrique : rien


def test_anomalies_endpoint_respects_role_and_perimeter(client, admin, citizen, clean):
    now = db.now_ms()
    with db.conn() as c:
        tunis = [_inc(c, gov="Tunis", age_days=0.05, now=now, lat=36.900 + i * 0.003, lng=10.30) for i in range(3)]
        sfax = [_inc(c, gov="Sfax", age_days=0.05, now=now, lat=34.70 + i * 0.003, lng=10.70) for i in range(3)]
    sonede_tunis = new_agent(client, admin, "sonede", ["Tunis"])
    steg = new_agent(client, admin, "steg")
    assert client.get("/api/agent/anomalies", headers=citizen["headers"]).status_code == 403
    mine = client.get("/api/agent/anomalies", headers=sonede_tunis["headers"]).json()["anomalies"]
    assert {a["gov"] for a in mine} == {"Tunis"} and {a["net"] for a in mine} == {"water"}
    ids = lambda lst: {i for a in lst if a["type"] == "cluster" for i in a["incident_ids"]}   # noqa: E731
    assert set(tunis) <= ids(mine) and not set(sfax) & ids(mine)
    assert all(a["net"] == "elec" for a in client.get("/api/agent/anomalies", headers=steg["headers"]).json()["anomalies"])
    all_ = client.get("/api/agent/anomalies", headers=admin).json()
    assert set(tunis + sfax) <= ids(all_["anomalies"]) and len(all_["rules"]) == 4
