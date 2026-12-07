"""Authentication, authorisation (roles + object ownership / IDOR), token tampering, uploads, data exposure."""
import base64
import json
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import settings
from conftest import lease, login, new_land, new_user


def b64(d):
    return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()


# ------------------------------------------------------------------ tokens
def test_token_tampering(client):
    h, user = new_user(client, "FARMER")
    token = h["Authorization"].split()[1]
    header, payload, sig = token.split(".")
    forged_payload = b64({"sub": str(user["id"]), "role": "ADMIN", "exp": 9999999999})
    cases = {
        "alg none": f"{b64({'alg': 'none', 'typ': 'JWT'})}.{forged_payload}.",
        "payload swapped": f"{header}.{forged_payload}.{sig}",
        "wrong secret": jwt.encode({"sub": "1", "role": "ADMIN", "exp": 9999999999}, "not-the-secret-" * 3, "HS256"),
        "expired": jwt.encode({"sub": str(user["id"]), "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                              settings.JWT_SECRET, "HS256"),
        "garbage": "abc.def.ghi", "empty": "",
    }
    for name, t in cases.items():
        r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"})
        assert r.status_code in (401, 403), name
    assert client.get("/api/admin/stats", headers={"Authorization": f"Bearer {cases['alg none']}"}).status_code == 401


def test_token_for_deleted_or_deactivated_user_is_useless(client):
    admin = login(client, "admin@agrisetu.in", "Admin@12345")
    h, user = new_user(client, "FARMER")
    assert client.get("/api/auth/me", headers=h).status_code == 200
    client.patch(f"/api/admin/users/{user['id']}", params={"is_active": False}, headers=admin)
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_role_is_taken_from_database_not_token(client):
    """A valid token whose 'role' claim says ADMIN must not grant admin rights."""
    _, user = new_user(client, "FARMER")
    t = jwt.encode({"sub": str(user["id"]), "role": "ADMIN", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                   settings.JWT_SECRET, "HS256")
    assert client.get("/api/admin/stats", headers={"Authorization": f"Bearer {t}"}).status_code == 403


# ------------------------------------------------------------------ passwords & registration
def test_password_rules_and_no_leak(client):
    for pw in ("short1", "allletters", "12345678", "x" * 73):
        r = client.post("/api/auth/register", json={"name": "Weak", "email": f"w{len(pw)}@t.in", "password": pw,
                                                     "role": "FARMER"})
        assert r.status_code == 422, pw
    h, user = new_user(client, "LANDOWNER")
    for path in ("/api/auth/me", "/api/admin/users"):
        body = client.get(path, headers=h if path == "/api/auth/me" else login(client, "admin@agrisetu.in", "Admin@12345")).text
        assert "password" not in body.lower() and "$2b$" not in body


def test_cannot_self_register_as_admin_and_email_is_case_insensitive(client):
    assert client.post("/api/auth/register", json={"name": "X", "email": "boss@t.in", "password": "Secret123",
                                                    "role": "ADMIN"}).status_code == 422
    new = client.post("/api/auth/register", json={"name": "Case", "email": "Case.Test@T.in", "password": "Secret123",
                                                   "role": "FARMER"})
    assert new.status_code == 201
    assert client.post("/api/auth/register", json={"name": "Case2", "email": "case.test@t.in", "password": "Secret123",
                                                    "role": "FARMER"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "CASE.TEST@t.in", "password": "Secret123"}).status_code == 200


def test_login_errors_do_not_reveal_which_part_is_wrong(client):
    a = client.post("/api/auth/login", json={"email": "nobody@t.in", "password": "Secret123"})
    b = client.post("/api/auth/login", json={"email": "farmer@demo.in", "password": "Wrong1234"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_change_password(client):
    h, user = new_user(client, "FARMER")
    assert client.post("/api/auth/change-password", json={"old_password": "nope", "new_password": "NewSecret1"},
                       headers=h).status_code == 400
    assert client.post("/api/auth/change-password", json={"old_password": "Secret123", "new_password": "NewSecret1"},
                       headers=h).status_code == 200
    assert client.post("/api/auth/login", json={"email": user["email"], "password": "NewSecret1"}).status_code == 200


# ------------------------------------------------------------------ role guards on every protected route
ROLE_ONLY = [("post", "/api/lands", "LANDOWNER"), ("get", "/api/lands/mine", "LANDOWNER"),
             ("get", "/api/lands/recommended", "FARMER"), ("post", "/api/lease-requests", "FARMER"),
             ("get", "/api/profile/farmer", "FARMER"), ("get", "/api/profile/owner", "LANDOWNER"),
             ("get", "/api/admin/stats", "ADMIN"), ("get", "/api/admin/users", "ADMIN"),
             ("get", "/api/admin/audit-logs", "ADMIN"), ("get", "/api/admin/complaints", "ADMIN"),
             ("get", "/api/admin/agreements", "ADMIN"), ("get", "/api/admin/farm-plans", "ADMIN")]


@pytest.mark.parametrize("method,path,role", ROLE_ONLY)
def test_role_guards(client, method, path, role):
    headers = {"FARMER": new_user(client, "FARMER")[0], "LANDOWNER": new_user(client, "LANDOWNER")[0],
               "ADMIN": login(client, "admin@agrisetu.in", "Admin@12345")}
    for r, h in headers.items():
        resp = getattr(client, method)(path, headers=h, **({"json": {}} if method == "post" else {}))
        if r == role:
            assert resp.status_code != 403, (r, path)
        else:
            assert resp.status_code == 403, (r, path)
    assert getattr(client, method)(path).status_code == 401


# ------------------------------------------------------------------ object-level access (IDOR)
def test_idor_everywhere(client):
    owner, _ = new_user(client, "LANDOWNER")
    other_owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    outsider, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    req, ag = lease(client, owner, farmer, land["id"])
    # another owner cannot edit / delete / upload to this land
    assert client.patch(f"/api/lands/{land['id']}", json={"title": "mine now"}, headers=other_owner).status_code == 403
    assert client.delete(f"/api/lands/{land['id']}", headers=other_owner).status_code == 403
    assert client.post(f"/api/lands/{land['id']}/images", headers=other_owner,
                       files={"file": ("a.png", b"\x89PNG" + b"0" * 10, "image/png")}).status_code == 403
    # outsider cannot see the request, agreement, PDF, expenses, settlement
    for path in (f"/api/lease-requests/{req['id']}", f"/api/agreements/{ag}", f"/api/agreements/{ag}/pdf",
                 f"/api/agreements/{ag}/expenses"):
        assert client.get(path, headers=outsider).status_code == 403, path
    assert client.get(f"/api/agreements/{ag}/settlement-preview", params={"harvest_quantity_q": 1, "sale_price_per_q": 1},
                      headers=outsider).status_code == 403
    for path, body in ((f"/api/agreements/{ag}/expenses", {"head": "seeds", "amount_rs": 1, "paid_by": "FARMER",
                                                          "spent_on": "2026-10-01"}),
                       (f"/api/agreements/{ag}/harvest", {"harvest_quantity_q": 1, "sale_price_per_q": 1}),
                       (f"/api/agreements/{ag}/accept", None)):
        assert client.post(path, json=body, headers=outsider).status_code == 403, path
    assert client.post(f"/api/agreements/{ag}/terminate", params={"reason": "x"}, headers=outsider).status_code == 403
    # lists never include other people's items
    assert all(a["id"] != ag for a in client.get("/api/agreements", headers=outsider).json())
    assert all(r["id"] != req["id"] for r in client.get("/api/lease-requests", headers=outsider).json())
    assert all(r["id"] != req["id"] for r in client.get("/api/lease-requests", headers=other_owner).json())
    # notifications belong to their owner
    n = client.get("/api/notifications", headers=farmer).json()[0]
    assert client.post(f"/api/notifications/{n['id']}/read", headers=outsider).status_code == 403
    # farmer cannot answer his own request as if he were the owner
    req2 = client.post("/api/lease-requests", json={"land_id": new_land(client, owner)["id"], "season": "kharif",
                                                    "proposed_farmer_share": 60}, headers=farmer).json()
    assert client.post(f"/api/lease-requests/{req2['id']}/respond", json={"accept": True},
                       headers=farmer).status_code == 403
    assert client.post(f"/api/lease-requests/{req2['id']}/respond", json={"accept": True},
                       headers=other_owner).status_code == 403


def test_location_and_contact_privacy(client):
    owner, owner_user = new_user(client, "LANDOWNER")
    farmer, farmer_user = new_user(client, "FARMER")
    stranger, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    for h in (None, stranger, farmer):
        pub = client.get(f"/api/lands/{land['id']}", headers=h or {}).json()
        assert pub["location_is_approximate"] and pub["village"] is None
        assert abs(pub["lat"] - land["lat"]) < 0.02 and pub["lat"] != land["lat"]
    search = client.get("/api/lands", params={"district": "Sehore", "page_size": 100}).json()["items"]
    assert all(i["village"] is None for i in search)
    assert client.get(f"/api/profile/users/{farmer_user['id']}", headers=owner).json()["contact_visible"] is False
    lease(client, owner, farmer, land["id"], activate=False)
    assert client.get(f"/api/lands/{land['id']}", headers=farmer).json()["village"] == "Hidden Village"
    assert client.get(f"/api/lands/{land['id']}", headers=stranger).json()["village"] is None
    assert client.get(f"/api/profile/users/{farmer_user['id']}", headers=owner).json()["contact_visible"] is True
    assert "phone" not in client.get(f"/api/profile/users/{owner_user['id']}", headers=stranger).json()


# ------------------------------------------------------------------ uploads
def test_upload_hardening(client):
    owner, _ = new_user(client, "LANDOWNER")
    land = new_land(client, owner)
    url = f"/api/lands/{land['id']}/images"
    assert client.post(url, headers=owner, files={"file": ("x.php", b"<?php ?>", "application/x-php")}).status_code == 415
    assert client.post(url, headers=owner, files={"file": ("x.svg", b"<svg onload=alert(1)>", "image/svg+xml")}).status_code == 415
    big = b"\x89PNG" + b"0" * (settings.MAX_UPLOAD_MB * 1024 * 1024 + 10)
    assert client.post(url, headers=owner, files={"file": ("big.png", big, "image/png")}).status_code == 413
    r = client.post(url, headers=owner, files={"file": ("../../../etc/passwd.png", b"\x89PNG" + b"0" * 50, "image/png")})
    assert r.status_code == 200
    path = r.json()["images"][-1]
    assert ".." not in path and "passwd" not in path and path.startswith(f"/uploads/land{land['id']}_")
    assert client.get(path).status_code == 200


def test_injection_strings_are_inert(client):
    for s in ("' OR 1=1 --", "%", "_", "Punjab'; DROP TABLE lands; --", "<script>alert(1)</script>"):
        r = client.get("/api/lands", params={"state": s, "district": s})
        assert r.status_code == 200 and r.json()["total"] == 0
    assert client.get("/api/lands").json()["total"] > 0                    # table still there
    h, _ = new_user(client, "LANDOWNER")
    land = new_land(client, h, title="<script>alert(1)</script>")
    assert client.get(f"/api/lands/{land['id']}").json()["title"] == "<script>alert(1)</script>"   # stored as text,
    # returned as JSON (the app renders it as text, never as HTML)
