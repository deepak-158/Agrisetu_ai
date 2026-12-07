"""End-to-end API tests.   cd backend && python -m pytest -q"""
import os
import sys
import tempfile

import pytest

_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
# set TEST_DATABASE_URL=postgresql+psycopg2://... to run the suite against PostgreSQL (fresh, empty DB)
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", f"sqlite:///{_db.name}")
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp()
os.environ["JWT_SECRET"] = "test-secret-key-that-is-long-enough-32b"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import weather as weather_svc  # noqa: E402
from app.services.settlement import compute_settlement  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def auth(client, email, password="Demo@1234"):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ----------------------------------------------------------------------- auth
def test_register_login_validation(client):
    r = client.post("/api/auth/register", json={"name": "Test Farmer", "email": "t1@x.in", "password": "abc",
                                                 "role": "FARMER"})
    assert r.status_code == 422                                      # weak password
    r = client.post("/api/auth/register", json={"name": "Test Farmer", "email": "t1@x.in", "password": "Secret123",
                                                 "role": "FARMER"})
    assert r.status_code == 201 and "password" not in r.text.lower().replace("password_hash", "")
    assert client.post("/api/auth/register", json={"name": "Dup", "email": "t1@x.in", "password": "Secret123",
                                                    "role": "FARMER"}).status_code == 409
    assert client.post("/api/auth/register", json={"name": "Hack", "email": "h@x.in", "password": "Secret123",
                                                    "role": "ADMIN"}).status_code == 422   # cannot self-register admin
    assert client.post("/api/auth/login", json={"email": "t1@x.in", "password": "wrong123"}).status_code == 401
    h = auth(client, "t1@x.in", "Secret123")
    assert client.get("/api/auth/me", headers=h).json()["role"] == "FARMER"
    assert client.get("/api/auth/me").status_code == 401


# ----------------------------------------------------------------------- lands
def test_land_crud_permissions_and_privacy(client):
    owner, farmer = auth(client, "owner@demo.in"), auth(client, "farmer@demo.in")
    body = {"title": "Test plot", "state": "Madhya Pradesh", "district": "Sehore", "village": "Secret Village",
            "lat": 23.1234, "lng": 77.0567, "area_acres": 3, "soil_type": "black", "irrigation": "borewell",
            "soil": {"ph": 7.5, "nitrogen": 250, "phosphorus": 12, "potassium": 300, "source": "SOIL_HEALTH_CARD"}}
    assert client.post("/api/lands", json=body, headers=farmer).status_code == 403
    r = client.post("/api/lands", json=body, headers=owner)
    assert r.status_code == 201
    land = r.json()
    assert land["lat"] == 23.1234 and land["village"] == "Secret Village"          # owner sees exact
    pub = client.get(f"/api/lands/{land['id']}", headers=farmer).json()
    assert pub["location_is_approximate"] and pub["village"] is None and pub["lat"] != 23.1234
    assert client.patch(f"/api/lands/{land['id']}", json={"area_acres": 4}, headers=farmer).status_code == 403
    assert client.patch(f"/api/lands/{land['id']}", json={"area_acres": 4}, headers=owner).json()["area_acres"] == 4
    # image upload: type check
    r = client.post(f"/api/lands/{land['id']}/images", headers=owner, files={"file": ("x.txt", b"hello", "text/plain")})
    assert r.status_code == 415
    r = client.post(f"/api/lands/{land['id']}/images", headers=owner,
                    files={"file": ("a.png", b"\x89PNG\r\n\x1a\n" + b"0" * 100, "image/png")})
    assert r.status_code == 200 and r.json()["images"][0].startswith("/uploads/land")


def test_search_filters(client):
    r = client.get("/api/lands", params={"state": "Madhya Pradesh", "soil_type": "black", "min_area": 5}).json()
    assert r["total"] >= 2 and all(i["area_acres"] >= 5 and i["soil_type"] == "black" for i in r["items"])
    r = client.get("/api/lands", params={"near_lat": 23.2, "near_lng": 77.1, "radius_km": 30, "sort": "distance"}).json()
    d = [i["distance_km"] for i in r["items"]]
    assert d == sorted(d) and all(x <= 30 for x in d)
    assert client.get("/api/lands", params={"irrigation": "canal", "state": "Punjab"}).json()["total"] >= 1


# ----------------------------------------------------------------------- AI on lands
def test_land_farm_plan_and_recommendations(client):
    farmer = auth(client, "farmer@demo.in")
    lands = client.get("/api/lands", params={"district": "Sehore"}).json()["items"]
    r = client.post(f"/api/lands/{lands[0]['id']}/farm-plan", json={"season": "rabi"}, headers=farmer)
    assert r.status_code == 200
    plan = r.json()["plan"]
    assert plan["crop_recommendation"]["recommended_crop"] in ("gram", "wheat", "masoor")
    rec = client.get("/api/lands/recommended", params={"season": "rabi"}, headers=farmer).json()
    scores = [x["suitability_score"] for x in rec["results"]]
    assert scores == sorted(scores, reverse=True) and rec["results"][0]["breakdown"]
    assert rec["results"][0]["land"]["state"] == "Madhya Pradesh"            # farmer is in MP
    s = client.get(f"/api/lands/{lands[0]['id']}/suitability", params={"season": "rabi"}, headers=farmer).json()
    assert 0 <= s["suitability_score"] <= 100 and len(s["breakdown"]) == 7


# ----------------------------------------------------------------------- full leasing flow
def test_full_leasing_flow(client):
    owner, farmer = auth(client, "owner@demo.in"), auth(client, "farmer@demo.in")
    land = next(l for l in client.get("/api/lands/mine", headers=owner).json() if l["title"].startswith("Black soil"))
    r = client.post("/api/lease-requests", json={"land_id": land["id"], "season": "rabi", "proposed_crop": "gram",
                                                 "proposed_farmer_share": 75, "message": "I have 12 years experience"},
                    headers=farmer)
    assert r.status_code == 201, r.text
    req = r.json()
    assert req["farm_plan_id"]
    assert client.post("/api/lease-requests", json={"land_id": land["id"], "season": "rabi",
                                                    "proposed_farmer_share": 75}, headers=farmer).status_code == 409
    notes = client.get("/api/notifications", headers=owner).json()
    assert any(n["kind"] == "lease_request" for n in notes)
    # contact hidden before acceptance
    farmer_id = req["farmer_id"]
    assert client.get(f"/api/profile/users/{farmer_id}", headers=owner).json()["contact_visible"] is False
    # farmer cannot respond; owner accepts
    assert client.post(f"/api/lease-requests/{req['id']}/respond", json={"accept": True}, headers=farmer).status_code == 403
    r = client.post(f"/api/lease-requests/{req['id']}/respond", json={"accept": True, "note": "Welcome"}, headers=owner)
    ag_id = r.json()["agreement_id"]
    assert client.get(f"/api/profile/users/{farmer_id}", headers=owner).json()["contact_visible"] is True
    ag = client.get(f"/api/agreements/{ag_id}", headers=farmer).json()["agreement"]
    assert ag["status"] == "PENDING_SIGNATURES" and ag["farmer_share_pct"] == 75 and ag["crop"] == "gram"
    assert all(v == 0 for v in ag["owner_pays"].values())                 # 75% template: owner gives land only
    # expenses not allowed before activation
    exp = {"head": "seeds", "amount_rs": 8000, "paid_by": "FARMER", "spent_on": "2026-10-20"}
    assert client.post(f"/api/agreements/{ag_id}/expenses", json=exp, headers=farmer).status_code == 409
    client.post(f"/api/agreements/{ag_id}/accept", headers=owner)
    ag = client.post(f"/api/agreements/{ag_id}/accept", headers=farmer).json()
    assert ag["status"] == "ACTIVE"
    assert client.get(f"/api/lands/{land['id']}", headers=owner).json()["status"] == "LEASED"
    # PDF
    pdf = client.get(f"/api/agreements/{ag_id}/pdf", headers=farmer)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    other = auth(client, "farmer2@demo.in")
    assert client.get(f"/api/agreements/{ag_id}/pdf", headers=other).status_code == 403
    # expenses: owner pays irrigation although the template says farmer pays -> balancing transfer
    for e in [exp, {"head": "labour", "amount_rs": 20000, "paid_by": "FARMER", "spent_on": "2026-11-01"}]:
        assert client.post(f"/api/agreements/{ag_id}/expenses", json=e, headers=farmer).status_code == 201
    owner_exp = {"head": "irrigation", "amount_rs": 5000, "paid_by": "OWNER", "spent_on": "2026-12-01"}
    assert client.post(f"/api/agreements/{ag_id}/expenses", json=owner_exp, headers=farmer).status_code == 403
    assert client.post(f"/api/agreements/{ag_id}/expenses", json=owner_exp, headers=owner).status_code == 201
    prev = client.get(f"/api/agreements/{ag_id}/settlement-preview",
                      params={"harvest_quantity_q": 30, "sale_price_per_q": 5875}, headers=owner).json()
    ps = prev["produce_share"]
    assert ps["final_payout_from_sale"]["owner_rs"] + ps["final_payout_from_sale"]["farmer_rs"] == pytest.approx(176250, abs=2)
    assert ps["balancing_transfer_owner_to_farmer_rs"] == -5000        # farmer owes owner the irrigation he paid
    r = client.post(f"/api/agreements/{ag_id}/harvest", json={"harvest_quantity_q": 30, "sale_price_per_q": 5875},
                    headers=farmer).json()
    assert r["status"] == "COMPLETED" and r["settlement"]["mode"] == "produce_share"
    assert client.get(f"/api/lands/{land['id']}", headers=owner).json()["status"] == "AVAILABLE"
    dash = client.get("/api/dashboard", headers=owner).json()
    assert dash["settled_earnings_rs"] > 0


# ----------------------------------------------------------------------- settlement maths
def test_settlement_modes():
    exp = [{"head": "seeds", "amount_rs": 10000, "paid_by": "FARMER"},
           {"head": "labour", "amount_rs": 20000, "paid_by": "FARMER"},
           {"head": "fertilizer", "amount_rs": 15000, "paid_by": "OWNER"}]
    owner_pays = {"seeds": 0, "labour": 0, "fertilizer": 1}
    p = compute_settlement(95000 + 45000, 75, owner_pays, exp, "profit_share")
    assert p["net_distributable_profit_rs"] == 95000
    assert p["final_payout_from_sale"] == {"owner_rs": 15000 + 23750, "farmer_rs": 30000 + 71250}
    s = compute_settlement(140000, 60, {"seeds": 0.5, "labour": 0, "fertilizer": 1}, exp, "produce_share")
    assert s["balancing_transfer_owner_to_farmer_rs"] == 5000          # owner owed half the seeds
    assert sum(s["final_payout_from_sale"].values()) == 140000


# ----------------------------------------------------------------------- weather
FAKE = {"current": {"temperature_2m": 31},
        "daily": {"time": [f"2026-10-0{i}" for i in range(1, 8)],
                  "temperature_2m_max": [41, 30, 30, 30, 30, 30, 30], "temperature_2m_min": [22] * 7,
                  "precipitation_sum": [0, 80, 0, 0, 0, 0, 0], "precipitation_probability_max": [10] * 7,
                  "wind_speed_10m_max": [10] * 7, "relative_humidity_2m_mean": [60, 90, 90, 90, 60, 60, 60]}}


def test_weather_alerts_and_cache(client, monkeypatch):
    calls = []
    monkeypatch.setattr(weather_svc, "fetch_forecast", lambda lat, lng: calls.append(1) or FAKE)
    h = auth(client, "farmer@demo.in")
    r = client.get("/api/weather", params={"lat": 23.2, "lng": 77.08, "season": "rabi"}, headers=h).json()
    types = {a["type"] for a in r["alerts"]}
    assert {"heatwave", "heavy_rain", "disease_risk"} <= types and r["next_7_days_rain_mm"] == 80
    r2 = client.get("/api/weather", params={"lat": 23.2, "lng": 77.08}, headers=h).json()
    assert r2["cached"] is True and len(calls) == 1


# ----------------------------------------------------------------------- admin
def test_admin(client):
    admin = auth(client, "admin@agrisetu.in", "Admin@12345")
    farmer = auth(client, "farmer@demo.in")
    assert client.get("/api/admin/stats", headers=farmer).status_code == 403
    st = client.get("/api/admin/stats", headers=admin).json()
    assert st["farmers"] >= 2 and st["lands_total"] >= 7 and st["farm_plans_generated"] >= 1
    c = client.post("/api/complaints", json={"subject": "Wrong info", "body": "The land area is wrong"},
                    headers=farmer).json()
    assert client.patch(f"/api/admin/complaints/{c['id']}", params={"resolution": "Fixed"}, headers=admin).json()[
        "status"] == "RESOLVED"
    uid = next(u["id"] for u in client.get("/api/admin/users", params={"q": "t1@x.in"}, headers=admin).json())
    client.patch(f"/api/admin/users/{uid}", params={"is_active": False}, headers=admin)
    assert client.post("/api/auth/login", json={"email": "t1@x.in", "password": "Secret123"}).status_code == 403
    assert len(client.get("/api/admin/audit-logs", headers=admin).json()) > 5


def test_ai_engine_mounted(client):
    r = client.post("/api/farm-plan", json={"state": "Punjab", "season": "rabi", "land_size_acres": 10,
                                            "soil_type": "alluvial", "irrigation": "canal", "temperature": 17})
    assert r.status_code == 200 and r.json()["crop_recommendation"]["recommended_crop"] == "wheat"
