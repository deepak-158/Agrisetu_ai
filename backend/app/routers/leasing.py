from datetime import date, datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from agrisetu_ml.reference import CROPS
from agrisetu_ml.sharing import TEMPLATES

from ..db import get_db
from ..deps import ensure_party, get_or_404
from ..models import Expense, Land, LeaseAgreement, LeaseRequest, User
from ..schemas import (AgreementOut, ExpenseIn, ExpenseOut, HarvestIn, LeaseRequestIn, LeaseRequestOut, RespondIn)
from ..security import audit, get_current_user, notify, require_roles
from ..services.agreement_pdf import build_agreement_pdf
from ..services.climate import season_window
from ..services.plans import FarmPlanError, plan_for_land
from ..services.settlement import compute_settlement

router = APIRouter(prefix="/api", tags=["lease requests & agreements"])


def _req_out(r: LeaseRequest) -> LeaseRequestOut:
    o = LeaseRequestOut.model_validate(r)
    o.land_title, o.farmer_name = r.land.title if r.land else None, r.farmer.name if r.farmer else None
    return o


def _nearest_template(pct):
    return TEMPLATES[min(TEMPLATES, key=lambda t: abs(t - pct))]["owner_pays"]


def _blocking_agreement(db, land_id, season, exclude_id=None):
    """An agreement that already occupies this land for this season (pending signatures or active)."""
    q = select(LeaseAgreement).where(LeaseAgreement.land_id == land_id, LeaseAgreement.season == season,
                                     LeaseAgreement.status.in_(["PENDING_SIGNATURES", "ACTIVE"]))
    if exclude_id:
        q = q.where(LeaseAgreement.id != exclude_id)
    return db.scalars(q).first()


# ================================================================= lease requests
@router.post("/lease-requests", response_model=LeaseRequestOut, status_code=201)
def create_request(inp: LeaseRequestIn, user: User = Depends(require_roles("FARMER")), db: Session = Depends(get_db)):
    land = get_or_404(db, Land, inp.land_id, "Land")
    if land.status != "AVAILABLE":
        raise HTTPException(409, "Land is not available")
    if _blocking_agreement(db, land.id, inp.season):
        raise HTTPException(409, f"Land already has an agreement for the {inp.season} season")
    if inp.proposed_crop and inp.proposed_crop not in CROPS:
        raise HTTPException(422, f"crop must be one of {sorted(CROPS)}")
    dup = db.scalars(select(LeaseRequest).where(LeaseRequest.land_id == land.id, LeaseRequest.farmer_id == user.id,
                                                LeaseRequest.season == inp.season,
                                                LeaseRequest.status == "PENDING")).first()
    if dup:
        raise HTTPException(409, "You already have a pending request for this land and season")
    plan_id = None
    try:
        fp = plan_for_land(db, land, inp.season, user,
                           {"crop": inp.proposed_crop, "farmer_share": inp.proposed_farmer_share}, use_cache=False)
        plan_id = fp.id
    except FarmPlanError:
        pass
    req = LeaseRequest(**inp.model_dump(), farmer_id=user.id, farm_plan_id=plan_id)
    db.add(req)
    db.flush()
    notify(db, land.owner_id, "New lease request",
           f"{user.name} wants to farm '{land.title}' in {inp.season} at {inp.proposed_farmer_share}% farmer share.",
           "lease_request", f"/requests/{req.id}")
    audit(db, user, "create_lease_request", "request", req.id, land_id=land.id)
    db.commit()
    db.refresh(req)
    return _req_out(req)


@router.get("/lease-requests", response_model=List[LeaseRequestOut])
def list_requests(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(LeaseRequest).order_by(LeaseRequest.created_at.desc())
    if user.role == "FARMER":
        q = q.where(LeaseRequest.farmer_id == user.id)
    elif user.role == "LANDOWNER":
        q = q.join(LeaseRequest.land).where(Land.owner_id == user.id)
    return [_req_out(r) for r in db.scalars(q).all()]


@router.get("/lease-requests/{req_id}")
def get_request(req_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = get_or_404(db, LeaseRequest, req_id, "Request")
    if user.role != "ADMIN" and user.id not in (r.farmer_id, r.land.owner_id):
        raise HTTPException(403, "Not your request")
    from ..models import FarmPlan
    plan = db.get(FarmPlan, r.farm_plan_id).result if r.farm_plan_id else None
    return {"request": _req_out(r).model_dump(), "farm_plan": plan}


@router.post("/lease-requests/{req_id}/withdraw", response_model=LeaseRequestOut)
def withdraw(req_id: int, user: User = Depends(require_roles("FARMER")), db: Session = Depends(get_db)):
    r = get_or_404(db, LeaseRequest, req_id, "Request")
    if r.farmer_id != user.id or r.status != "PENDING":
        raise HTTPException(409, "Only your own pending request can be withdrawn")
    r.status = "WITHDRAWN"
    audit(db, user, "withdraw_request", "request", r.id)
    db.commit()
    return _req_out(r)


@router.post("/lease-requests/{req_id}/respond")
def respond(req_id: int, inp: RespondIn, user: User = Depends(require_roles("LANDOWNER")), db: Session = Depends(get_db)):
    r = get_or_404(db, LeaseRequest, req_id, "Request")
    land = r.land
    if land.owner_id != user.id:
        raise HTTPException(403, "Not your land")
    if r.status != "PENDING":
        raise HTTPException(409, f"Request is already {r.status}")
    if inp.accept and _blocking_agreement(db, land.id, r.season):
        raise HTTPException(409, f"This land already has an agreement for the {r.season} season - decline this "
                                 "request or terminate the other agreement first")
    r.status, r.response_note, r.responded_at = ("ACCEPTED" if inp.accept else "REJECTED"), inp.note, \
        datetime.now(timezone.utc)
    result = {"request": None, "agreement_id": None}
    if inp.accept:
        from ..models import FarmPlan
        plan = db.get(FarmPlan, r.farm_plan_id).result if r.farm_plan_id else None
        crop = r.proposed_crop or (plan["crop_recommendation"]["recommended_crop"] if plan else None)
        if crop is None:
            raise HTTPException(422, "No crop proposed and no AI plan available - ask the farmer to name a crop")
        start, end = season_window(r.season, (inp.start_date or date.today()).year)
        if inp.start_date:
            months = (end - start).days
            start, end = inp.start_date, date.fromordinal(inp.start_date.toordinal() + months)
        owner_pays = inp.custom_owner_pays or _nearest_template(r.proposed_farmer_share)
        snap = {}
        if plan:
            snap = {"total_production_quintal": plan["yield_prediction"]["total_production_quintal"],
                    "gross_revenue_rs": plan["revenue_estimation"]["gross_revenue_rs"],
                    "total_cost_rs": plan["cost_estimation"]["total_cost_rs"],
                    "net_profit_rs": plan["profit_estimation"]["net_profit_rs"],
                    "bad_year_profit_rs": plan["profit_estimation"]["bad_year_profit_rs"],
                    "cost_breakdown_rs": plan["cost_estimation"]["cost_breakdown_rs"]}
        ag = LeaseAgreement(request_id=r.id, land_id=land.id, farmer_id=r.farmer_id, owner_id=user.id, crop=crop,
                            season=r.season, start_date=start, end_date=end, farmer_share_pct=r.proposed_farmer_share,
                            settlement_mode=r.settlement_mode, owner_pays=dict(owner_pays),
                            terms={"note": inp.note} if inp.note else {}, plan_snapshot=snap)
        db.add(ag)
        db.flush()
        result["agreement_id"] = ag.id
        # one land, one farmer per season: close the other pending requests for this land and season
        others = db.scalars(select(LeaseRequest).where(LeaseRequest.land_id == land.id, LeaseRequest.season == r.season,
                                                       LeaseRequest.status == "PENDING", LeaseRequest.id != r.id)).all()
        for o in others:
            o.status, o.response_note, o.responded_at = "REJECTED", "Land was leased to another farmer for this season", \
                datetime.now(timezone.utc)
            notify(db, o.farmer_id, "Lease request closed",
                   f"'{land.title}' was leased to another farmer for {r.season}.", "lease_request", f"/requests/{o.id}")
        result["auto_declined_requests"] = [o.id for o in others]
        notify(db, r.farmer_id, "Lease request accepted",
               f"Your request for '{land.title}' was accepted. Review and accept agreement #{ag.id}.",
               "agreement", f"/agreements/{ag.id}")
        audit(db, user, "accept_request", "request", r.id, agreement_id=ag.id)
    else:
        notify(db, r.farmer_id, "Lease request declined", f"Your request for '{land.title}' was declined.",
               "lease_request", f"/requests/{r.id}")
        audit(db, user, "reject_request", "request", r.id)
    db.commit()
    result["request"] = _req_out(r).model_dump()
    return result


# ================================================================= agreements
@router.get("/agreements", response_model=List[AgreementOut])
def list_agreements(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(LeaseAgreement).order_by(LeaseAgreement.created_at.desc())
    if user.role != "ADMIN":
        q = q.where((LeaseAgreement.farmer_id == user.id) | (LeaseAgreement.owner_id == user.id))
    return db.scalars(q).all()


@router.get("/agreements/{ag_id}")
def get_agreement(ag_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ag = get_or_404(db, LeaseAgreement, ag_id, "Agreement")
    ensure_party(ag, user)
    return {"agreement": AgreementOut.model_validate(ag).model_dump(),
            "land": {"id": ag.land.id, "title": ag.land.title, "state": ag.land.state, "district": ag.land.district,
                     "area_acres": ag.land.area_acres},
            "owner": {"id": ag.owner.id, "name": ag.owner.name, "phone": ag.owner.phone, "email": ag.owner.email},
            "farmer": {"id": ag.farmer.id, "name": ag.farmer.name, "phone": ag.farmer.phone, "email": ag.farmer.email}}


@router.post("/agreements/{ag_id}/accept", response_model=AgreementOut)
def accept_agreement(ag_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ag = get_or_404(db, LeaseAgreement, ag_id, "Agreement")
    if user.id not in (ag.owner_id, ag.farmer_id):
        raise HTTPException(403, "Only the parties can accept")
    if ag.status != "PENDING_SIGNATURES":
        raise HTTPException(409, f"Agreement is {ag.status}")
    now = datetime.now(timezone.utc)
    if user.id == ag.owner_id:
        ag.owner_accepted_at = ag.owner_accepted_at or now
        other = ag.farmer_id
    else:
        ag.farmer_accepted_at = ag.farmer_accepted_at or now
        other = ag.owner_id
    if ag.owner_accepted_at and ag.farmer_accepted_at:
        if _blocking_agreement(db, ag.land_id, ag.season, exclude_id=ag.id):
            raise HTTPException(409, "Another agreement is already active on this land for this season")
        ag.status = "ACTIVE"
        ag.land.status = "LEASED"
        notify(db, other, "Agreement active", f"Agreement #{ag.id} is now active.", "agreement", f"/agreements/{ag.id}")
    else:
        notify(db, other, "Agreement accepted by other party",
               f"{user.name} accepted agreement #{ag.id}. Your acceptance is pending.", "agreement", f"/agreements/{ag.id}")
    audit(db, user, "accept_agreement", "agreement", ag.id)
    db.commit()
    return ag


@router.post("/agreements/{ag_id}/terminate", response_model=AgreementOut)
def terminate(ag_id: int, reason: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ag = get_or_404(db, LeaseAgreement, ag_id, "Agreement")
    ensure_party(ag, user)
    if ag.status in ("COMPLETED", "TERMINATED"):
        raise HTTPException(409, f"Agreement already {ag.status}")
    ag.status = "TERMINATED"
    ag.terms = {**(ag.terms or {}), "termination": {"by": user.id, "reason": reason,
                                                    "at": datetime.now(timezone.utc).isoformat()}}
    ag.land.status = "AVAILABLE"
    for uid in {ag.owner_id, ag.farmer_id} - {user.id}:
        notify(db, uid, "Agreement terminated", f"Agreement #{ag.id} was terminated: {reason}", "agreement")
    audit(db, user, "terminate_agreement", "agreement", ag.id, reason=reason)
    db.commit()
    return ag


@router.get("/agreements/{ag_id}/pdf")
def agreement_pdf(ag_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ag = get_or_404(db, LeaseAgreement, ag_id, "Agreement")
    ensure_party(ag, user)
    pdf = build_agreement_pdf(ag, ag.land, ag.owner, ag.farmer, (ag.plan_snapshot or {}).get("cost_breakdown_rs"))
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="agrisetu_agreement_{ag.id}.pdf"'})


# ================================================================= expenses & settlement
@router.post("/agreements/{ag_id}/expenses", response_model=ExpenseOut, status_code=201)
def add_expense(ag_id: int, inp: ExpenseIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ag = get_or_404(db, LeaseAgreement, ag_id, "Agreement")
    ensure_party(ag, user)
    if ag.status != "ACTIVE":
        raise HTTPException(409, "Expenses can be recorded only on an ACTIVE agreement")
    own_side = "OWNER" if user.id == ag.owner_id else ("FARMER" if user.id == ag.farmer_id else None)
    if own_side and inp.paid_by != own_side:
        raise HTTPException(403, "You can record only expenses that YOU paid; the other party records their own")
    e = Expense(agreement_id=ag.id, created_by=user.id, **inp.model_dump())
    db.add(e)
    other = ag.farmer_id if user.id == ag.owner_id else ag.owner_id
    notify(db, other, "Expense recorded", f"{user.name} recorded Rs {inp.amount_rs:,.0f} for {inp.head} "
                                          f"(paid by {inp.paid_by.lower()}).", "expense", f"/agreements/{ag.id}")
    audit(db, user, "add_expense", "agreement", ag.id, amount=inp.amount_rs, head=inp.head)
    db.commit()
    db.refresh(e)
    return e


@router.get("/agreements/{ag_id}/expenses", response_model=List[ExpenseOut])
def list_expenses(ag_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ag = get_or_404(db, LeaseAgreement, ag_id, "Agreement")
    ensure_party(ag, user)
    return db.scalars(select(Expense).where(Expense.agreement_id == ag.id).order_by(Expense.spent_on)).all()


def _expense_dicts(db, ag):
    return [{"head": e.head, "amount_rs": e.amount_rs, "paid_by": e.paid_by}
            for e in db.scalars(select(Expense).where(Expense.agreement_id == ag.id)).all()]


@router.get("/agreements/{ag_id}/settlement-preview")
def settlement_preview(ag_id: int, harvest_quantity_q: float, sale_price_per_q: float,
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ag = get_or_404(db, LeaseAgreement, ag_id, "Agreement")
    ensure_party(ag, user)
    rev = harvest_quantity_q * sale_price_per_q
    return {"produce_share": compute_settlement(rev, ag.farmer_share_pct, ag.owner_pays, _expense_dicts(db, ag), "produce_share"),
            "profit_share": compute_settlement(rev, ag.farmer_share_pct, ag.owner_pays, _expense_dicts(db, ag), "profit_share"),
            "agreed_mode": ag.settlement_mode}


@router.post("/agreements/{ag_id}/harvest", response_model=AgreementOut)
def record_harvest(ag_id: int, inp: HarvestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Record the actual harvest and sale -> final settlement -> agreement COMPLETED, land available again."""
    ag = get_or_404(db, LeaseAgreement, ag_id, "Agreement")
    ensure_party(ag, user)
    if ag.status != "ACTIVE":
        raise HTTPException(409, "Only an ACTIVE agreement can be settled")
    rev = inp.harvest_quantity_q * inp.sale_price_per_q
    ag.harvest_quantity_q, ag.sale_price_per_q = inp.harvest_quantity_q, inp.sale_price_per_q
    ag.settlement = compute_settlement(rev, ag.farmer_share_pct, ag.owner_pays, _expense_dicts(db, ag),
                                       ag.settlement_mode)
    ag.settlement["planned_vs_actual"] = {
        "planned_production_q": (ag.plan_snapshot or {}).get("total_production_quintal"),
        "actual_production_q": inp.harvest_quantity_q}
    ag.status = "COMPLETED"
    ag.land.status = "AVAILABLE"
    for uid in (ag.owner_id, ag.farmer_id):
        notify(db, uid, "Season settled", f"Agreement #{ag.id} settled. Your payout: Rs "
               f"{ag.settlement['final_payout_from_sale']['owner_rs' if uid == ag.owner_id else 'farmer_rs']:,.0f}",
               "settlement", f"/agreements/{ag.id}")
    audit(db, user, "settle_agreement", "agreement", ag.id, revenue=rev)
    db.commit()
    return ag
