"""Shared helpers for routers."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Land, LeaseAgreement, LeaseRequest, User
from .schemas import LandOut, SoilOut
from .services.geo import approximate, haversine_km


def get_or_404(db: Session, model, obj_id: int, what: str):
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(404, f"{what} not found")
    return obj


def can_see_exact_location(db: Session, land: Land, viewer: User | None) -> bool:
    if viewer is None:
        return False
    if viewer.role == "ADMIN" or viewer.id == land.owner_id:
        return True
    accepted = db.scalars(select(LeaseRequest.id).where(LeaseRequest.land_id == land.id,
                                                        LeaseRequest.farmer_id == viewer.id,
                                                        LeaseRequest.status == "ACCEPTED")).first()
    return accepted is not None


def land_out(db: Session, land: Land, viewer: User | None = None, near=None) -> LandOut:
    exact = can_see_exact_location(db, land, viewer)
    lat, lng = (land.lat, land.lng) if exact else approximate(land.lat, land.lng)
    dist = haversine_km(near[0], near[1], land.lat, land.lng) if near else None
    return LandOut(
        id=land.id, owner_id=land.owner_id, owner_name=land.owner.name if land.owner else None, title=land.title,
        description=land.description, state=land.state, district=land.district, village=land.village if exact else None,
        lat=lat, lng=lng, location_is_approximate=not exact, distance_km=dist, area_acres=land.area_acres,
        soil_type=land.soil_type, irrigation=land.irrigation, water_notes=land.water_notes,
        expected_rent_per_acre_year=land.expected_rent_per_acre_year, preferred_farmer_share=land.preferred_farmer_share,
        lease_type=land.lease_type, available_from=land.available_from, min_lease_months=land.min_lease_months,
        status=land.status, soil=SoilOut.model_validate(land.soil) if land.soil else None,
        images=[f"/uploads/{img.path}" for img in land.images], created_at=land.created_at)


def ensure_party(ag: LeaseAgreement, user: User):
    if user.role != "ADMIN" and user.id not in (ag.owner_id, ag.farmer_id):
        raise HTTPException(403, "Only the parties to this agreement can do this")
