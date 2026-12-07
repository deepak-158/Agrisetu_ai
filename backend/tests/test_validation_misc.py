"""Input validation on every write endpoint, pagination/search, weather, PDF, admin, notifications, schema."""
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest

from app.models import WeatherRecord
from app.services import weather as W
from conftest import LAND, lease, login, new_land, new_user


@pytest.mark.parametrize("patch", [
    {"area_acres": 0}, {"area_acres": -1}, {"area_acres": 5000}, {"soil_type": "gold"}, {"irrigation": "magic"},
    {"lat": 51.5, "lng": -0.1},                      # London is not in India
    {"lat": 91}, {"preferred_farmer_share": 5}, {"preferred_farmer_share": 95}, {"expected_rent_per_acre_year": -1},
    {"title": "ab"}, {"title": "x" * 200}, {"lease_type": "forever"}, {"min_lease_months": 0},
    {"soil": {"ph": 15}}, {"soil": {"nitrogen": -1}}, {"soil": {"source": "HEARSAY"}},
])
def test_land_validation(client, patch):
    owner, _ = new_user(client, "LANDOWNER")
    assert client.post("/api/lands", json={**LAND, **patch}, headers=owner).status_code == 422


@pytest.mark.parametrize("body", [
    {"proposed_farmer_share": 5}, {"proposed_farmer_share": 95}, {"season": "monsoon"},
    {"settlement_mode": "whatever"}, {"message": "x" * 3000},
])
def test_request_validation(client, body):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    base = {"land_id": land["id"], "season": "rabi", "proposed_farmer_share": 75}
    assert client.post("/api/lease-requests", json={**base, **body}, headers=farmer).status_code == 422


@pytest.mark.parametrize("body", [
    {"amount_rs": 0}, {"amount_rs": -5}, {"amount_rs": 1e9}, {"head": "gold"}, {"paid_by": "BANK"},
    {"spent_on": "yesterday"},
])
def test_expense_validation(client, body):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    _, ag = lease(client, owner, farmer, new_land(client, owner)["id"])
    base = {"head": "seeds", "amount_rs": 100, "paid_by": "FARMER", "spent_on": "2026-10-01"}
    assert client.post(f"/api/agreements/{ag}/expenses", json={**base, **body}, headers=farmer).status_code == 422


def test_profile_validation(client):
    farmer, _ = new_user(client, "FARMER")
    for bad in ({"experience_years": -1}, {"lat": 100}, {"max_distance_km": 0}, {"soil_preference": ["gold"]},
                {"preferred_farmer_share": 99}):
        assert client.put("/api/profile/farmer", json=bad, headers=farmer).status_code == 422, bad
    ok = client.put("/api/profile/farmer", json={"preferred_crops": [" Wheat ", "GRAM"]}, headers=farmer).json()
    assert ok["preferred_crops"] == ["wheat", "gram"]


def test_pagination_and_search(client):
    assert client.get("/api/lands", params={"page_size": 101}).status_code == 422
    assert client.get("/api/lands", params={"page": 0}).status_code == 422
    total = client.get("/api/lands", params={"page_size": 1}).json()["total"]
    ids = set()
    for p in range(1, total + 1):
        items = client.get("/api/lands", params={"page": p, "page_size": 1}).json()["items"]
        assert len(items) == 1
        ids.add(items[0]["id"])
    assert len(ids) == total                                               # no duplicates across pages
    near = client.get("/api/lands", params={"near_lat": 23.2, "near_lng": 77.08, "radius_km": 25, "sort": "distance",
                                            "page_size": 100}).json()["items"]
    d = [i["distance_km"] for i in near]
    assert d == sorted(d) and all(x <= 25 for x in d)
    many = client.get("/api/lands", params=[("soil_type", "black"), ("soil_type", "alluvial"), ("page_size", 100)]).json()
    assert {i["soil_type"] for i in many["items"]} <= {"black", "alluvial"}
    rent = client.get("/api/lands", params={"max_rent": 15000, "page_size": 100}).json()["items"]
    assert all(i["expected_rent_per_acre_year"] is None or i["expected_rent_per_acre_year"] <= 15000 for i in rent)


def test_land_farm_plan_uses_listing_and_overrides(client):
    owner, _ = new_user(client, "LANDOWNER")
    land = new_land(client, owner, state="Punjab", district="Ludhiana", soil_type="alluvial", irrigation="canal",
                    lat=30.9, lng=75.85, expected_rent_per_acre_year=55000)
    r = client.post(f"/api/lands/{land['id']}/farm-plan", json={"season": "rabi"}, headers=owner).json()
    assert r["inputs"]["land_size_acres"] == 4 and r["inputs"]["land_rent_per_acre_year"] == 55000
    assert r["inputs"]["nitrogen"] == 250                                  # from the soil card
    assert r["plan"]["crop_recommendation"]["recommended_crop"] == "wheat"
    assert 13 <= r["inputs"]["temperature"] <= 18                          # IMD rabi normal for Punjab (Ludhiana)
    forced = client.post(f"/api/lands/{land['id']}/farm-plan", json={"season": "rabi", "crop": "mustard",
                                                                     "land_size_acres": 1}, headers=owner).json()
    assert forced["plan"]["crop_recommendation"]["recommended_crop"] == "mustard"
    assert client.post(f"/api/lands/{land['id']}/farm-plan", json={"season": "rabi", "crop": "rice"},
                       headers=owner).status_code == 422


# ------------------------------------------------------------------ weather
def forecast(**over):
    days = [f"2026-10-{i:02d}" for i in range(1, 11)]
    base = {"temperature_2m_max": [30] * 10, "temperature_2m_min": [20] * 10, "precipitation_sum": [5] * 10,
            "precipitation_probability_max": [10] * 10, "wind_speed_10m_max": [10] * 10,
            "relative_humidity_2m_mean": [60] * 10}
    base.update(over)
    return {"current": {"temperature_2m": 28}, "daily": {"time": days, **base}}


@pytest.mark.parametrize("over,season,expected", [
    ({"precipitation_sum": [64.5] + [5] * 9}, None, {"heavy_rain"}),
    ({"precipitation_sum": [64.4] + [5] * 9}, None, set()),
    ({"precipitation_sum": [115.6] + [5] * 9}, None, {"very_heavy_rain"}),
    ({"temperature_2m_max": [40] + [30] * 9}, None, {"heatwave"}),
    ({"temperature_2m_min": [4] + [20] * 9}, None, {"frost_risk"}),
    ({"wind_speed_10m_max": [40] + [10] * 9}, None, {"strong_wind"}),
    ({"relative_humidity_2m_mean": [90, 90, 90] + [60] * 7}, None, {"disease_risk"}),
    ({"relative_humidity_2m_mean": [90, 90, 60] * 3 + [60]}, None, set()),
    ({"precipitation_sum": [0] * 10}, "kharif", {"dry_spell"}),
    ({"precipitation_sum": [0] * 10}, "rabi", set()),
])
def test_weather_alert_thresholds(over, season, expected):
    types = {a["type"] for a in W.derive_alerts(forecast(**over), season)}
    assert types == expected


def test_weather_cache_expiry_and_outage(client, monkeypatch):
    from app.db import SessionLocal
    calls = []
    monkeypatch.setattr(W, "fetch_forecast", lambda la, ln: calls.append(1) or forecast())
    h, _ = new_user(client, "FARMER")
    q = {"lat": 22.5, "lng": 75.5}
    client.get("/api/weather", params=q, headers=h)
    client.get("/api/weather", params=q, headers=h)
    assert len(calls) == 1
    with SessionLocal() as db:                                            # age the cache beyond its lifetime
        for rec in db.query(WeatherRecord).filter(WeatherRecord.lat_round == 22.5):
            rec.fetched_at = datetime.now(timezone.utc) - timedelta(hours=5)
        db.commit()
    client.get("/api/weather", params=q, headers=h)
    assert len(calls) == 2

    def down(la, ln):
        raise W.WeatherUnavailable("service down")
    monkeypatch.setattr(W, "fetch_forecast", down)
    assert client.get("/api/weather", params={"lat": 21.0, "lng": 79.0}, headers=h).status_code == 503
    assert client.get("/api/weather", params={"lat": 51.0, "lng": 0.0}, headers=h).status_code == 422


# ------------------------------------------------------------------ PDF
def test_agreement_pdf_content(client, tmp_path):
    owner, ou = new_user(client, "LANDOWNER")
    farmer, fu = new_user(client, "FARMER")
    _, ag = lease(client, owner, farmer, new_land(client, owner)["id"], share=60)
    pdf = client.get(f"/api/agreements/{ag}/pdf", headers=owner)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf" and pdf.content[:4] == b"%PDF"
    f = tmp_path / "a.pdf"
    f.write_bytes(pdf.content)
    text = " ".join(subprocess.run(["pdftotext", str(f), "-"], capture_output=True, text=True).stdout.split())
    for must in (ou["name"], fu["name"], "Farmer 60%", "Landowner 40%", "NOT automatically a legally valid",
                 f"AGS-{ag:05d}", "Hidden Village"):
        assert must in text, must


# ------------------------------------------------------------------ admin & misc
def test_admin_moderation(client):
    admin = login(client, "admin@agrisetu.in", "Admin@12345")
    owner, _ = new_user(client, "LANDOWNER")
    land = new_land(client, owner)
    assert client.patch(f"/api/admin/lands/{land['id']}/status", params={"status": "DELETED"}, headers=admin).status_code == 422
    client.patch(f"/api/admin/lands/{land['id']}/status", params={"status": "INACTIVE"}, headers=admin)
    assert client.get(f"/api/lands/{land['id']}").status_code == 404
    me = client.get("/api/auth/me", headers=admin).json()
    assert client.patch(f"/api/admin/users/{me['id']}", params={"is_active": False}, headers=admin).status_code == 400
    stats = client.get("/api/admin/stats", headers=admin).json()
    for k in ("total_users", "farmers", "landowners", "lands_total", "active_agreements", "crop_distribution_ai_plans"):
        assert k in stats
    logs = client.get("/api/admin/audit-logs", params={"action": "create_land"}, headers=admin).json()
    assert logs and all(l["action"] == "create_land" for l in logs)


def test_notifications_read_all(client):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    lease(client, owner, farmer, new_land(client, owner)["id"], activate=False)
    assert client.get("/api/notifications", params={"unread_only": True}, headers=owner).json()
    client.post("/api/notifications/read-all", headers=owner)
    assert client.get("/api/notifications", params={"unread_only": True}, headers=owner).json() == []


def test_no_500s_on_malformed_bodies(client):
    h, _ = new_user(client, "LANDOWNER")
    for path in ("/api/lands", "/api/auth/login", "/api/auth/register", "/api/lease-requests", "/api/farm-plan"):
        for body in ([], "x", {"x": [1, 2]}, None):
            r = client.post(path, json=body, headers=h)
            assert r.status_code in (400, 401, 403, 404, 409, 422), (path, body, r.status_code)


def test_schema_sql_is_in_sync_with_models(tmp_path):
    here = os.path.dirname(__file__)
    schema = os.path.join(here, "..", "..", "database", "schema.sql")
    before = open(schema).read()
    subprocess.run([sys.executable, os.path.join(here, "..", "scripts", "export_schema.py")], check=True,
                   capture_output=True)
    assert open(schema).read() == before, "database/schema.sql is out of date - run scripts/export_schema.py"
