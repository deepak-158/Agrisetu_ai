from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_or_404
from ..models import (AuditLog, Complaint, FarmPlan, Land, LeaseAgreement, LeaseRequest, Notification, User)
from ..schemas import ComplaintIn, ComplaintOut, NotificationOut
from ..security import audit, get_current_user, require_roles
from ..services.climate import upcoming_season
from ..services.weather import WeatherUnavailable, get_weather

router = APIRouter(prefix="/api", tags=["weather, notifications, complaints, dashboard"])


@router.get("/weather")
def weather(lat: float = Query(..., ge=6, le=38), lng: float = Query(..., ge=68, le=98), season: Optional[str] = None,
            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return get_weather(db, lat, lng, season or upcoming_season())
    except WeatherUnavailable as e:
        raise HTTPException(503, str(e))


@router.get("/notifications", response_model=List[NotificationOut])
def notifications(unread_only: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(100)
    if unread_only:
        q = q.where(Notification.read.is_(False))
    return db.scalars(q).all()


@router.post("/notifications/{nid}/read")
def mark_read(nid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = get_or_404(db, Notification, nid, "Notification")
    if n.user_id != user.id:
        raise HTTPException(403, "Not yours")
    n.read = True
    db.commit()
    return {"ok": True}


@router.post("/notifications/read-all")
def mark_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read.is_(False))):
        n.read = True
    db.commit()
    return {"ok": True}


@router.post("/complaints", response_model=ComplaintOut, status_code=201)
def complain(inp: ComplaintIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = Complaint(user_id=user.id, **inp.model_dump())
    db.add(c)
    db.flush()
    audit(db, user, "create_complaint", "complaint", c.id)
    db.commit()
    return c


@router.get("/complaints", response_model=List[ComplaintOut])
def my_complaints(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Complaint).where(Complaint.user_id == user.id).order_by(Complaint.created_at.desc())).all()


@router.get("/dashboard")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    unread = db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == user.id, Notification.read.is_(False)))
    out = {"role": user.role, "name": user.name, "unread_notifications": unread, "upcoming_season": upcoming_season()}
    if user.role == "FARMER":
        reqs = db.scalars(select(LeaseRequest).where(LeaseRequest.farmer_id == user.id)).all()
        ags = db.scalars(select(LeaseAgreement).where(LeaseAgreement.farmer_id == user.id)).all()
        active = [a for a in ags if a.status == "ACTIVE"]
        out |= {"requests": {s: sum(r.status == s for r in reqs) for s in ("PENDING", "ACCEPTED", "REJECTED")},
                "active_agreements": len(active),
                "farmed_area_acres": round(sum(a.land.area_acres for a in active), 2),
                "expected_income_rs": round(sum(_expected_income(a, "farmer") for a in active)),
                "profile_complete": bool(user.farmer_profile and (user.farmer_profile.preferred_state
                                                                   or user.farmer_profile.lat is not None)),
                "recent_plans": [{"id": p.id, "crop": p.recommended_crop, "profit_rs": p.expected_profit_rs,
                                  "season": p.season, "land_id": p.land_id}
                                 for p in db.scalars(select(FarmPlan).where(FarmPlan.user_id == user.id)
                                                     .order_by(FarmPlan.created_at.desc()).limit(5))]}
    elif user.role == "LANDOWNER":
        lands = db.scalars(select(Land).where(Land.owner_id == user.id)).all()
        ids = [l.id for l in lands]
        pending = db.scalar(select(func.count()).select_from(LeaseRequest).where(
            LeaseRequest.land_id.in_(ids), LeaseRequest.status == "PENDING")) if ids else 0
        ags = db.scalars(select(LeaseAgreement).where(LeaseAgreement.owner_id == user.id)).all()
        active = [a for a in ags if a.status == "ACTIVE"]
        out |= {"lands": len(lands), "lands_available": sum(l.status == "AVAILABLE" for l in lands),
                "lands_leased": sum(l.status == "LEASED" for l in lands),
                "total_area_acres": round(sum(l.area_acres for l in lands), 2), "pending_requests": pending,
                "active_agreements": len(active),
                "expected_income_rs": round(sum(_expected_income(a, "owner") for a in active)),
                "settled_earnings_rs": round(sum((a.settlement or {}).get("final_payout_from_sale", {}).get("owner_rs", 0)
                                                 for a in ags if a.status == "COMPLETED"))}
    return out


def _expected_income(ag: LeaseAgreement, side: str):
    snap = ag.plan_snapshot or {}
    rev, costs = snap.get("gross_revenue_rs"), snap.get("cost_breakdown_rs")
    if not rev or not costs:
        return 0
    s = ag.farmer_share_pct / 100
    owner_cost = sum(v * ag.owner_pays.get(h, 0) for h, v in costs.items())
    farmer_cost = sum(costs.values()) - owner_cost
    return (1 - s) * rev - owner_cost if side == "owner" else s * rev - farmer_cost


# ================================================================= admin
admin = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_roles("ADMIN"))])


@admin.get("/stats")
def stats(db: Session = Depends(get_db)):
    count = lambda q: db.scalar(select(func.count()).select_from(q))
    by_role = dict(db.execute(select(User.role, func.count()).group_by(User.role)).all())
    crops = dict(db.execute(select(LeaseAgreement.crop, func.count()).group_by(LeaseAgreement.crop)).all())
    plan_crops = dict(db.execute(select(FarmPlan.recommended_crop, func.count()).group_by(FarmPlan.recommended_crop)).all())
    lands_by_state = dict(db.execute(select(Land.state, func.count()).group_by(Land.state)).all())
    active_area = db.scalar(select(func.coalesce(func.sum(Land.area_acres), 0)).join(
        LeaseAgreement, LeaseAgreement.land_id == Land.id).where(LeaseAgreement.status == "ACTIVE"))
    return {
        "total_users": count(User), "farmers": by_role.get("FARMER", 0), "landowners": by_role.get("LANDOWNER", 0),
        "admins": by_role.get("ADMIN", 0),
        "lands_total": count(Land),
        "lands_available": db.scalar(select(func.count()).select_from(Land).where(Land.status == "AVAILABLE")),
        "available_area_acres": round(db.scalar(select(func.coalesce(func.sum(Land.area_acres), 0))
                                                .where(Land.status == "AVAILABLE")) or 0, 2),
        "lease_requests_pending": db.scalar(select(func.count()).select_from(LeaseRequest)
                                            .where(LeaseRequest.status == "PENDING")),
        "active_agreements": db.scalar(select(func.count()).select_from(LeaseAgreement)
                                       .where(LeaseAgreement.status == "ACTIVE")),
        "area_under_active_agreements_acres": round(active_area or 0, 2),
        "farm_plans_generated": count(FarmPlan),
        "total_predicted_farming_area_acres": round(db.scalar(select(func.coalesce(func.sum(Land.area_acres), 0))
                                                              .join(FarmPlan, FarmPlan.land_id == Land.id)) or 0, 2),
        "crop_distribution_agreements": crops, "crop_distribution_ai_plans": plan_crops,
        "lands_by_state": lands_by_state,
        "open_complaints": db.scalar(select(func.count()).select_from(Complaint).where(Complaint.status == "OPEN")),
    }


@admin.get("/users")
def users(role: Optional[str] = None, q: Optional[str] = None, db: Session = Depends(get_db)):
    s = select(User).order_by(User.created_at.desc())
    if role:
        s = s.where(User.role == role)
    if q:
        s = s.where(User.name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%"))
    return [{"id": u.id, "name": u.name, "email": u.email, "phone": u.phone, "role": u.role, "is_active": u.is_active,
             "created_at": u.created_at} for u in db.scalars(s.limit(500))]


@admin.patch("/users/{uid}")
def set_user_active(uid: int, is_active: bool, admin_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    u = get_or_404(db, User, uid, "User")
    if u.id == admin_user.id:
        raise HTTPException(400, "You cannot deactivate yourself")
    u.is_active = is_active
    audit(db, admin_user, "admin_set_user_active", "user", uid, is_active=is_active)
    db.commit()
    return {"id": u.id, "is_active": u.is_active}


@admin.get("/lands")
def all_lands(status: Optional[str] = None, db: Session = Depends(get_db)):
    s = select(Land).order_by(Land.created_at.desc())
    if status:
        s = s.where(Land.status == status)
    return [{"id": l.id, "title": l.title, "owner": l.owner.name, "state": l.state, "district": l.district,
             "area_acres": l.area_acres, "status": l.status, "created_at": l.created_at} for l in db.scalars(s.limit(500))]


@admin.patch("/lands/{lid}/status")
def set_land_status(lid: int, status: str, admin_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if status not in ("AVAILABLE", "INACTIVE", "PENDING_REVIEW"):
        raise HTTPException(422, "status must be AVAILABLE, INACTIVE or PENDING_REVIEW")
    l = get_or_404(db, Land, lid, "Land")
    l.status = status
    audit(db, admin_user, "admin_set_land_status", "land", lid, status=status)
    db.commit()
    return {"id": l.id, "status": l.status}


@admin.get("/agreements")
def all_agreements(db: Session = Depends(get_db)):
    return [{"id": a.id, "land": a.land.title, "owner": a.owner.name, "farmer": a.farmer.name, "crop": a.crop,
             "season": a.season, "farmer_share_pct": a.farmer_share_pct, "status": a.status, "created_at": a.created_at}
            for a in db.scalars(select(LeaseAgreement).order_by(LeaseAgreement.created_at.desc()).limit(500))]


@admin.get("/lease-requests")
def all_requests(db: Session = Depends(get_db)):
    return [{"id": r.id, "land": r.land.title, "farmer": r.farmer.name, "season": r.season,
             "proposed_farmer_share": r.proposed_farmer_share, "status": r.status, "created_at": r.created_at}
            for r in db.scalars(select(LeaseRequest).order_by(LeaseRequest.created_at.desc()).limit(500))]


@admin.get("/farm-plans")
def all_plans(db: Session = Depends(get_db)):
    return [{"id": p.id, "land_id": p.land_id, "user_id": p.user_id, "season": p.season, "crop": p.recommended_crop,
             "expected_profit_rs": p.expected_profit_rs, "created_at": p.created_at}
            for p in db.scalars(select(FarmPlan).order_by(FarmPlan.created_at.desc()).limit(500))]


@admin.get("/audit-logs")
def logs(action: Optional[str] = None, limit: int = Query(200, le=1000), db: Session = Depends(get_db)):
    s = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if action:
        s = s.where(AuditLog.action == action)
    return [{"id": a.id, "user_id": a.user_id, "action": a.action, "entity": a.entity, "entity_id": a.entity_id,
             "detail": a.detail, "created_at": a.created_at} for a in db.scalars(s)]


@admin.get("/complaints", response_model=List[ComplaintOut])
def complaints(status: Optional[str] = None, db: Session = Depends(get_db)):
    s = select(Complaint).order_by(Complaint.created_at.desc())
    if status:
        s = s.where(Complaint.status == status)
    return db.scalars(s).all()


@admin.patch("/complaints/{cid}", response_model=ComplaintOut)
def resolve(cid: int, resolution: str, admin_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_or_404(db, Complaint, cid, "Complaint")
    c.status, c.resolution = "RESOLVED", resolution
    from ..security import notify
    notify(db, c.user_id, "Complaint resolved", resolution, "complaint")
    audit(db, admin_user, "resolve_complaint", "complaint", cid)
    db.commit()
    return c
