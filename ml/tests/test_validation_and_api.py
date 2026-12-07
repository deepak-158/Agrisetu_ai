"""Input validation (every field, boundaries, junk) and the HTTP contract of the AI engine."""
import time

import pytest
from fastapi.testclient import TestClient

from agrisetu_ml.farm_plan import FarmPlanError, farm_plan
from api import app
from conftest import BASE_PLAN

client = TestClient(app)


@pytest.mark.parametrize("field,value", [
    ("season", "monsoon"), ("soil_type", "gold"), ("irrigation", "rain dance"), ("land_size_acres", 0),
    ("land_size_acres", -3), ("land_size_acres", 5000), ("state", "Atlantis"), ("crop", "banana"),
    ("farmer_share", 5), ("farmer_share", 95), ("farmer_share", -0.5),
    ("rainfall_mm", -10), ("rainfall_mm", 20000), ("temperature", -40), ("temperature", 80),
    ("ph", 1), ("ph", 14), ("humidity", 150), ("humidity", -1), ("nitrogen", -5), ("phosphorus", -1),
    ("potassium", -1), ("organic_carbon", -0.1), ("organic_carbon", 25), ("market_price", -100),
    ("land_rent_per_acre_year", -1),
])
def test_bad_values_are_rejected(field, value):
    with pytest.raises(FarmPlanError):
        farm_plan({**BASE_PLAN, field: value})


@pytest.mark.parametrize("missing", ["state", "season", "land_size_acres", "soil_type", "temperature"])
def test_required_fields(missing):
    with pytest.raises(FarmPlanError):
        farm_plan({k: v for k, v in BASE_PLAN.items() if k != missing})


def test_case_and_whitespace_tolerance():
    p = farm_plan({**BASE_PLAN, "state": "  madhya pradesh ", "season": "KHARIF", "soil_type": "Black"})
    assert p["crop_recommendation"]["recommended_crop"]


def test_boundaries_accepted():
    for v in (0.01, 1000):
        farm_plan({**BASE_PLAN, "land_size_acres": v})
    for s in (10, 90, 0.1, 0.9):
        farm_plan({**BASE_PLAN, "farmer_share": s})


def test_unknown_district_falls_back_with_warning():
    p = farm_plan({**BASE_PLAN, "district": "Nowhereville"})
    assert any("state average" in w or "No soybean record" in w or "record for district" in w for w in p["warnings"])


def test_crop_season_mismatch():
    with pytest.raises(FarmPlanError):
        farm_plan({**BASE_PLAN, "crop": "wheat"})


def test_performance_farm_plan_under_2s():
    farm_plan(BASE_PLAN)                              # warm-up (loads models)
    t = time.time()
    for _ in range(5):
        farm_plan(BASE_PLAN)
    assert (time.time() - t) / 5 < 2.0


# ------------------------------------------------------------------ HTTP contract
ENDPOINTS_OK = [
    ("post", "/api/farm-plan", BASE_PLAN),
    ("post", "/api/predict/crop", dict(N=90, P=42, K=43, temperature=21, humidity=82, ph=6.5, rainfall=203)),
    ("post", "/api/predict/crop", dict(temperature=21, humidity=82, ph=6.5, rainfall=203)),     # climate-only
    ("post", "/api/predict/yield", dict(crop="wheat", state="Punjab", district="Ludhiana", season="rabi")),
    ("post", "/api/predict/fertilizer", dict(crop="wheat", land_size_acres=2, nitrogen=300)),
    ("post", "/api/calculate/cost", dict(crop="wheat", land_size_acres=2, irrigation="canal")),
    ("post", "/api/calculate/profit", dict(crop="wheat", land_size_acres=2, yield_q_per_ha=40, market_price=2600)),
    ("post", "/api/calculate/share", dict(gross_revenue_rs=100000, land_value_rs=10000, farmer_share=75,
                                          costs_rs={"seeds": 5000, "labour": 20000})),
    ("get", "/api/meta/states", None), ("get", "/api/meta/districts?state=Punjab", None),
    ("get", "/api/meta/crops", None), ("get", "/api/meta/sharing-templates", None),
    ("get", "/api/meta/model-reports", None), ("get", "/health", None),
]


@pytest.mark.parametrize("method,path,body", ENDPOINTS_OK)
def test_endpoints_ok(method, path, body):
    r = getattr(client, method)(path, json=body) if body is not None else getattr(client, method)(path)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/json")


@pytest.mark.parametrize("path,body", [
    ("/api/farm-plan", {**BASE_PLAN, "season": "monsoon"}),
    ("/api/farm-plan", {**BASE_PLAN, "rainfall_mm": -5}),
    ("/api/farm-plan", {k: v for k, v in BASE_PLAN.items() if k != "state"}),
    ("/api/farm-plan", {**BASE_PLAN, "land_size_acres": "five"}),
    ("/api/predict/yield", dict(crop="wheat", state="Punjab", season="kharif")),
    ("/api/predict/yield", dict(crop="unobtainium", state="Punjab", season="rabi")),
    ("/api/predict/fertilizer", dict(crop="wheat", land_size_acres=0)),
    ("/api/predict/crop", dict(N=90, temperature=21)),
])
def test_endpoints_reject_bad_input_with_422(path, body):
    assert client.post(path, json=body).status_code == 422


def test_no_server_errors_on_garbage():
    for body in ([], "x", {"state": None}, {"land_size_acres": 1e308}, {"a" * 1000: 1}):
        assert client.post("/api/farm-plan", json=body).status_code in (400, 422)
