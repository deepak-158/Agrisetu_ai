"""State machines and business rules of the leasing workflow."""
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.services.settlement import compute_settlement
from conftest import lease, login, new_land, new_user

HEADS = ["seeds", "fertilizer", "pesticide", "labour", "irrigation", "machinery", "other"]


def test_one_land_one_farmer_per_season(client):
    owner, _ = new_user(client, "LANDOWNER")
    f1, _ = new_user(client, "FARMER")
    f2, _ = new_user(client, "FARMER")
    f3, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    r1 = client.post("/api/lease-requests", json={"land_id": land["id"], "season": "rabi", "proposed_farmer_share": 75},
                     headers=f1).json()
    r2 = client.post("/api/lease-requests", json={"land_id": land["id"], "season": "rabi", "proposed_farmer_share": 60},
                     headers=f2).json()
    r_kharif = client.post("/api/lease-requests", json={"land_id": land["id"], "season": "kharif",
                                                        "proposed_farmer_share": 60}, headers=f3).json()
    acc = client.post(f"/api/lease-requests/{r1['id']}/respond", json={"accept": True}, headers=owner).json()
    assert r2["id"] in acc["auto_declined_requests"] and r_kharif["id"] not in acc["auto_declined_requests"]
    assert client.post(f"/api/lease-requests/{r2['id']}/respond", json={"accept": True},
                       headers=owner).status_code == 409                     # already closed
    assert any(n["title"] == "Lease request closed" for n in client.get("/api/notifications", headers=f2).json())
    # no new requests for the taken season; another season is still open
    assert client.post("/api/lease-requests", json={"land_id": land["id"], "season": "rabi", "proposed_farmer_share": 50},
                       headers=f3).status_code == 409
    assert client.post(f"/api/lease-requests/{r_kharif['id']}/respond", json={"accept": True},
                       headers=owner).status_code == 200


def test_request_state_machine(client):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    body = {"land_id": land["id"], "season": "rabi", "proposed_farmer_share": 75}
    r = client.post("/api/lease-requests", json=body, headers=farmer).json()
    assert client.post("/api/lease-requests", json=body, headers=farmer).status_code == 409          # duplicate
    assert client.post(f"/api/lease-requests/{r['id']}/withdraw", headers=farmer).json()["status"] == "WITHDRAWN"
    assert client.post(f"/api/lease-requests/{r['id']}/withdraw", headers=farmer).status_code == 409
    assert client.post(f"/api/lease-requests/{r['id']}/respond", json={"accept": True}, headers=owner).status_code == 409
    r2 = client.post("/api/lease-requests", json=body, headers=farmer).json()                        # allowed again
    assert client.post(f"/api/lease-requests/{r2['id']}/respond", json={"accept": False, "note": "no"},
                       headers=owner).json()["request"]["status"] == "REJECTED"
    assert client.post(f"/api/lease-requests/{r2['id']}/respond", json={"accept": True}, headers=owner).status_code == 409
    assert client.post("/api/lease-requests", json={**body, "proposed_crop": "banana"}, headers=farmer).status_code == 422
    assert client.post("/api/lease-requests", json={**body, "land_id": 999999}, headers=farmer).status_code == 404


def test_agreement_state_machine(client):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    _, ag = lease(client, owner, farmer, land["id"], activate=False)
    exp = {"head": "seeds", "amount_rs": 1000, "paid_by": "FARMER", "spent_on": "2026-10-20"}
    assert client.post(f"/api/agreements/{ag}/expenses", json=exp, headers=farmer).status_code == 409   # not active
    assert client.post(f"/api/agreements/{ag}/harvest", json={"harvest_quantity_q": 1, "sale_price_per_q": 1},
                       headers=farmer).status_code == 409
    client.post(f"/api/agreements/{ag}/accept", headers=owner)
    a = client.post(f"/api/agreements/{ag}/accept", headers=owner).json()          # idempotent, still pending
    assert a["status"] == "PENDING_SIGNATURES"
    assert client.post(f"/api/agreements/{ag}/accept", headers=farmer).json()["status"] == "ACTIVE"
    assert client.post(f"/api/agreements/{ag}/accept", headers=farmer).status_code == 409
    assert client.get(f"/api/lands/{land['id']}", headers=owner).json()["status"] == "LEASED"
    assert client.patch(f"/api/lands/{land['id']}", json={"status": "INACTIVE"}, headers=owner).status_code == 409
    assert client.post("/api/lease-requests", json={"land_id": land["id"], "season": "zaid",
                                                    "proposed_farmer_share": 60}, headers=farmer).status_code == 409
    assert client.post(f"/api/agreements/{ag}/expenses", json=exp, headers=farmer).status_code == 201
    done = client.post(f"/api/agreements/{ag}/harvest", json={"harvest_quantity_q": 20, "sale_price_per_q": 5000},
                       headers=owner).json()
    assert done["status"] == "COMPLETED" and done["settlement"]["revenue_rs"] == 100000
    for path, kw in ((f"/api/agreements/{ag}/harvest", {"json": {"harvest_quantity_q": 1, "sale_price_per_q": 1}}),
                     (f"/api/agreements/{ag}/expenses", {"json": exp}),
                     (f"/api/agreements/{ag}/terminate", {"params": {"reason": "x"}})):
        assert client.post(path, headers=farmer, **kw).status_code == 409, path
    assert client.get(f"/api/lands/{land['id']}", headers=owner).json()["status"] == "AVAILABLE"


def test_terminate_frees_land(client):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    _, ag = lease(client, owner, farmer, land["id"])
    t = client.post(f"/api/agreements/{ag}/terminate", params={"reason": "flood"}, headers=farmer).json()
    assert t["status"] == "TERMINATED" and t["terms"]["termination"]["reason"] == "flood"
    assert client.get(f"/api/lands/{land['id']}", headers=owner).json()["status"] == "AVAILABLE"
    f2, _ = new_user(client, "FARMER")
    lease(client, owner, f2, land["id"])                            # same season can be leased again


def test_only_own_expenses(client):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    _, ag = lease(client, owner, farmer, land["id"])
    e = lambda who: {"head": "labour", "amount_rs": 5000, "paid_by": who, "spent_on": "2026-11-01"}  # noqa: E731
    assert client.post(f"/api/agreements/{ag}/expenses", json=e("OWNER"), headers=farmer).status_code == 403
    assert client.post(f"/api/agreements/{ag}/expenses", json=e("FARMER"), headers=owner).status_code == 403
    assert client.post(f"/api/agreements/{ag}/expenses", json=e("FARMER"), headers=farmer).status_code == 201
    assert client.post(f"/api/agreements/{ag}/expenses", json=e("OWNER"), headers=owner).status_code == 201
    assert any("Expense recorded" == n["title"] for n in client.get("/api/notifications", headers=owner).json())


def test_land_delete_keeps_history(client):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    fresh = new_land(client, owner)
    assert "deleted" in client.delete(f"/api/lands/{fresh['id']}", headers=owner).json()["message"]
    assert client.get(f"/api/lands/{fresh['id']}", headers=owner).status_code == 404
    used = new_land(client, owner)
    _, ag = lease(client, owner, farmer, used["id"])
    client.post(f"/api/agreements/{ag}/terminate", params={"reason": "x"}, headers=owner)
    assert "deactivated" in client.delete(f"/api/lands/{used['id']}", headers=owner).json()["message"]
    assert client.get(f"/api/agreements/{ag}", headers=farmer).status_code == 200      # history intact


def test_hidden_land_not_public(client):
    owner, _ = new_user(client, "LANDOWNER")
    land = new_land(client, owner)
    client.patch(f"/api/lands/{land['id']}", json={"status": "INACTIVE"}, headers=owner)
    assert client.get(f"/api/lands/{land['id']}").status_code == 404
    assert client.get(f"/api/lands/{land['id']}", headers=owner).status_code == 200
    assert all(i["id"] != land["id"] for i in client.get("/api/lands", params={"page_size": 100}).json()["items"])


def test_agreement_uses_template_or_custom_split(client):
    owner, _ = new_user(client, "LANDOWNER")
    farmer, _ = new_user(client, "FARMER")
    land = new_land(client, owner)
    req = client.post("/api/lease-requests", json={"land_id": land["id"], "season": "rabi", "proposed_farmer_share": 50,
                                                   "proposed_crop": "wheat"}, headers=farmer).json()
    custom = {h: 0.3 for h in HEADS}
    ag = client.post(f"/api/lease-requests/{req['id']}/respond", json={"accept": True, "custom_owner_pays": custom},
                     headers=owner).json()["agreement_id"]
    a = client.get(f"/api/agreements/{ag}", headers=farmer).json()["agreement"]
    assert a["owner_pays"] == custom and a["crop"] == "wheat" and a["farmer_share_pct"] == 50
    assert a["start_date"] < a["end_date"]


def test_recommendations_are_ranked_and_explained(client):
    farmer = login(client, "farmer@demo.in")
    r = client.get("/api/lands/recommended", params={"season": "rabi"}, headers=farmer).json()
    scores = [x["suitability_score"] for x in r["results"]]
    assert scores == sorted(scores, reverse=True) and all(0 <= s <= 100 for s in scores)
    for x in r["results"]:
        assert {b["factor"] for b in x["breakdown"]} == {"location", "crop_suitability", "area", "irrigation",
                                                         "budget", "soil", "agreement"}
        assert sum(b["weight"] for b in x["breakdown"]) == 100


def test_dashboards(client):
    for email in ("farmer@demo.in", "owner@demo.in"):
        d = client.get("/api/dashboard", headers=login(client, email)).json()
        assert d["upcoming_season"] in ("kharif", "rabi", "zaid")


# ------------------------------------------------------------------ settlement maths (property based)
exp_st = st.lists(st.fixed_dictionaries({"head": st.sampled_from(HEADS), "amount_rs": st.floats(1, 1e5),
                                         "paid_by": st.sampled_from(["OWNER", "FARMER"])}), max_size=25)
pays_st = st.fixed_dictionaries({h: st.floats(0, 1) for h in HEADS})


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(rev=st.floats(0, 5e6), pct=st.integers(10, 90), pays=pays_st, exps=exp_st,
       mode=st.sampled_from(["produce_share", "profit_share"]))
def test_settlement_always_pays_out_exactly_the_revenue(rev, pct, pays, exps, mode):
    s = compute_settlement(rev, pct, pays, exps, mode)
    assert abs(s["final_payout_from_sale"]["owner_rs"] + s["final_payout_from_sale"]["farmer_rs"] - rev) <= 2
    total = sum(e["amount_rs"] for e in exps)
    assert abs(s["total_expenses_rs"] - total) <= 1
    net = s["net_profit"]["owner_rs"] + s["net_profit"]["farmer_rs"]
    assert abs(net - (rev - total)) <= 3                      # both modes split the same real profit
    if mode == "produce_share" and not exps:
        assert s["balancing_transfer_owner_to_farmer_rs"] == 0


@pytest.mark.parametrize("mode", ["produce_share", "profit_share"])
def test_settlement_worked_example(mode):
    exps = [{"head": "seeds", "amount_rs": 10000, "paid_by": "FARMER"},
            {"head": "labour", "amount_rs": 20000, "paid_by": "FARMER"},
            {"head": "fertilizer", "amount_rs": 15000, "paid_by": "OWNER"}]
    s = compute_settlement(140000, 75, {"seeds": 0, "labour": 0, "fertilizer": 1}, exps, mode)
    if mode == "profit_share":
        assert s["final_payout_from_sale"] == {"owner_rs": 15000 + 23750, "farmer_rs": 30000 + 71250}
    else:
        assert s["final_payout_from_sale"] == {"owner_rs": 35000, "farmer_rs": 105000}
        assert s["net_profit"] == {"owner_rs": 20000, "farmer_rs": 75000}
