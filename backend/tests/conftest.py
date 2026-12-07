import os
import sys
import tempfile
import uuid

_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
# set TEST_DATABASE_URL=postgresql+psycopg2://... to run the whole suite against PostgreSQL (fresh, empty DB)
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", f"sqlite:///{_db.name}")
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp()
os.environ["JWT_SECRET"] = "test-secret-key-that-is-long-enough-32b"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

_client = None


@pytest.fixture(scope="session")
def client():
    global _client
    if _client is None:
        _client = TestClient(app)
        _client.__enter__()          # run startup (create tables, seed)
    return _client


def login(client, email, password="Demo@1234"):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def new_user(client, role, **extra):
    email = f"{role.lower()}_{uuid.uuid4().hex[:8]}@test.in"
    r = client.post("/api/auth/register", json={"name": f"Test {role.title()}", "email": email, "password": "Secret123",
                                                "role": role, "phone": "9000000000", **extra})
    assert r.status_code == 201, r.text
    body = r.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


LAND = {"title": "Test land", "state": "Madhya Pradesh", "district": "Sehore", "village": "Hidden Village",
        "lat": 23.12345, "lng": 77.05678, "area_acres": 4, "soil_type": "black", "irrigation": "borewell",
        "expected_rent_per_acre_year": 16000, "preferred_farmer_share": 75,
        "soil": {"ph": 7.5, "nitrogen": 250, "phosphorus": 12, "potassium": 300, "source": "SOIL_HEALTH_CARD"}}


def new_land(client, owner_headers, **kw):
    r = client.post("/api/lands", json={**LAND, **kw}, headers=owner_headers)
    assert r.status_code == 201, r.text
    return r.json()


def lease(client, owner_h, farmer_h, land_id, season="rabi", share=75, crop="gram", activate=True):
    """request -> accept -> both sign. Returns (request, agreement_id)."""
    req = client.post("/api/lease-requests", json={"land_id": land_id, "season": season, "proposed_farmer_share": share,
                                                   "proposed_crop": crop}, headers=farmer_h)
    assert req.status_code == 201, req.text
    r = client.post(f"/api/lease-requests/{req.json()['id']}/respond", json={"accept": True}, headers=owner_h)
    assert r.status_code == 200, r.text
    ag = r.json()["agreement_id"]
    if activate:
        client.post(f"/api/agreements/{ag}/accept", headers=owner_h)
        assert client.post(f"/api/agreements/{ag}/accept", headers=farmer_h).json()["status"] == "ACTIVE"
    return req.json(), ag
