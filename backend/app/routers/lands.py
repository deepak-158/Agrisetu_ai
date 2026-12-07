import os
import uuid
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import get_or_404, land_out
from ..models import FarmerProfile, Land, LandImage, LeaseAgreement, SoilProfile, User
from ..schemas import LandIn, LandOut, LandPlanIn, LandUpdate
from ..security import audit, get_current_user, optional_user, require_roles
from ..services.climate import upcoming_season
from ..services.geo import bounding_box, haversine_km
from ..services.land_match import match
from ..services.plans import FarmPlanError, plan_for_land
from ..services.weather import WeatherUnavailable, get_weather

router = APIRouter(prefix="/api/lands", tags=["lands"])
ALLOWED_IMAGES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


@router.post("", response_model=LandOut, status_code=201)
def create_land(inp: LandIn, user: User = Depends(require_roles("LANDOWNER")), db: Session = Depends(get_db)):
    data = inp.model_dump(exclude={"soil"})
    land = Land(owner_id=user.id, **data)
    if inp.soil:
        land.soil = SoilProfile(**inp.soil.model_dump())
    db.add(land)
    db.flush()
    audit(db, user, "create_land", "land", land.id, title=land.title)
    db.commit()
    db.refresh(land)
    return land_out(db, land, user)


@router.get("", response_model=dict)
def search_lands(state: Optional[str] = None, district: Optional[str] = None,
                 soil_type: Optional[List[str]] = Query(None), irrigation: Optional[List[str]] = Query(None),
                 min_area: Optional[float] = None, max_area: Optional[float] = None, max_rent: Optional[float] = None,
                 lease_type: Optional[str] = None, min_farmer_share: Optional[int] = None,
                 near_lat: Optional[float] = None, near_lng: Optional[float] = None, radius_km: float = 50,
                 sort: Literal["newest", "distance", "area", "rent"] = "newest",
                 page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                 viewer: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    q = select(Land).where(Land.status == "AVAILABLE")
    # exact, case-insensitive match (no LIKE: '%' or '_' typed by a user must not act as wildcards)
    if state:
        q = q.where(func.lower(Land.state) == state.strip().lower())
    if district:
        q = q.where(func.lower(Land.district) == district.strip().lower())
    if soil_type:
        q = q.where(Land.soil_type.in_(soil_type))
    if irrigation:
        q = q.where(Land.irrigation.in_(irrigation))
    if min_area is not None:
        q = q.where(Land.area_acres >= min_area)
    if max_area is not None:
        q = q.where(Land.area_acres <= max_area)
    if max_rent is not None:
        q = q.where((Land.expected_rent_per_acre_year <= max_rent) | (Land.expected_rent_per_acre_year.is_(None)))
    if lease_type:
        q = q.where(Land.lease_type.in_([lease_type, "either"]))
    if min_farmer_share is not None:
        q = q.where((Land.preferred_farmer_share >= min_farmer_share) | (Land.preferred_farmer_share.is_(None)))
    near = (near_lat, near_lng) if near_lat is not None and near_lng is not None else None
    if near:   # cheap bounding-box pre-filter in SQL, exact distance in Python (PostGIS can replace this at scale)
        a, b, c, d = bounding_box(near_lat, near_lng, radius_km)
        q = q.where(Land.lat.between(a, b), Land.lng.between(c, d))
    lands = list(db.scalars(q).all())
    if near:
        lands = [l for l in lands if (haversine_km(near_lat, near_lng, l.lat, l.lng) or 1e9) <= radius_km]
    key = {"newest": lambda l: l.created_at, "area": lambda l: l.area_acres,
           "rent": lambda l: l.expected_rent_per_acre_year or 0,
           "distance": lambda l: haversine_km(near_lat, near_lng, l.lat, l.lng) if near else 0}[sort]
    lands.sort(key=key, reverse=sort in ("newest", "area"))
    total = len(lands)
    items = lands[(page - 1) * page_size: page * page_size]
    return {"total": total, "page": page, "page_size": page_size,
            "items": [land_out(db, l, viewer, near).model_dump() for l in items]}


@router.get("/mine", response_model=List[LandOut])
def my_lands(user: User = Depends(require_roles("LANDOWNER")), db: Session = Depends(get_db)):
    return [land_out(db, l, user) for l in db.scalars(select(Land).where(Land.owner_id == user.id)
                                                    .order_by(Land.created_at.desc())).all()]


@router.get("/recommended")
def recommended_lands(season: Optional[str] = None, limit: int = Query(10, ge=1, le=30),
                      user: User = Depends(require_roles("FARMER")), db: Session = Depends(get_db)):
    """AI land recommendation for the logged-in farmer (profile x land x AI crop plan)."""
    p = user.farmer_profile or FarmerProfile()
    season = season or upcoming_season()
    q = select(Land).where(Land.status == "AVAILABLE")
    if p.lat is not None and p.lng is not None:
        a, b, c, d = bounding_box(p.lat, p.lng, (p.max_distance_km or 50) * 2)
        q = q.where(Land.lat.between(a, b), Land.lng.between(c, d))
    elif p.preferred_state:
        q = q.where(func.lower(Land.state) == p.preferred_state.strip().lower())
    candidates = list(db.scalars(q.limit(60)).all())
    results = []
    for land in candidates:
        try:
            plan = plan_for_land(db, land, season, user).result
        except FarmPlanError:
            plan = None
        m = match(land, p, plan)
        m["land"] = land_out(db, land, user, (p.lat, p.lng) if p.lat is not None else None).model_dump()
        results.append(m)
    results.sort(key=lambda r: r["suitability_score"], reverse=True)
    return {"season": season, "count": len(results), "results": results[:limit],
            "profile_complete": bool(p.preferred_state or p.lat is not None)}


@router.get("/{land_id}", response_model=LandOut)
def get_land(land_id: int, viewer: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    land = get_or_404(db, Land, land_id, "Land")
    if land.status != "AVAILABLE" and not (viewer and (viewer.role == "ADMIN" or viewer.id == land.owner_id)):
        in_agreement = viewer and db.scalars(select(LeaseAgreement.id).where(
            LeaseAgreement.land_id == land.id, LeaseAgreement.farmer_id == viewer.id)).first()
        if not in_agreement:
            raise HTTPException(404, "Land not found")
    return land_out(db, land, viewer)


def _own(land: Land, user: User):
    if user.role != "ADMIN" and land.owner_id != user.id:
        raise HTTPException(403, "Only the owner can change this land")


@router.patch("/{land_id}", response_model=LandOut)
def update_land(land_id: int, inp: LandUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    land = get_or_404(db, Land, land_id, "Land")
    _own(land, user)
    if land.status == "LEASED" and inp.status:
        raise HTTPException(409, "Land is under an active agreement")
    for k, v in inp.model_dump(exclude_none=True, exclude={"soil"}).items():
        setattr(land, k, v)
    if inp.soil:
        if land.soil:
            for k, v in inp.soil.model_dump().items():
                setattr(land.soil, k, v)
        else:
            land.soil = SoilProfile(**inp.soil.model_dump())
    audit(db, user, "update_land", "land", land.id)
    db.commit()
    db.refresh(land)
    return land_out(db, land, user)


@router.delete("/{land_id}")
def delete_land(land_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    land = get_or_404(db, Land, land_id, "Land")
    _own(land, user)
    has_agreements = db.scalars(select(LeaseAgreement.id).where(LeaseAgreement.land_id == land.id)).first()
    if has_agreements:
        land.status = "INACTIVE"       # keep history for agreements
        msg = "Land has agreement history - it was deactivated instead of deleted"
    else:
        db.delete(land)
        msg = "Land deleted"
    audit(db, user, "delete_land", "land", land_id)
    db.commit()
    return {"ok": True, "message": msg}


@router.post("/{land_id}/images", response_model=LandOut)
async def upload_image(land_id: int, file: UploadFile = File(...), user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    land = get_or_404(db, Land, land_id, "Land")
    _own(land, user)
    if file.content_type not in ALLOWED_IMAGES:
        raise HTTPException(415, "Only JPEG, PNG or WebP images")
    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Image larger than {settings.MAX_UPLOAD_MB} MB")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    name = f"land{land.id}_{uuid.uuid4().hex}{ALLOWED_IMAGES[file.content_type]}"   # never trust the client filename
    with open(os.path.join(settings.UPLOAD_DIR, name), "wb") as f:
        f.write(data)
    land.images.append(LandImage(path=name))
    db.commit()
    db.refresh(land)
    return land_out(db, land, user)


@router.post("/{land_id}/farm-plan")
def land_farm_plan(land_id: int, inp: LandPlanIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Run the AI farm plan for this land (soil card + location from the listing, climate normals if no weather given)."""
    land = get_or_404(db, Land, land_id, "Land")
    overrides = inp.model_dump(exclude={"season"}, exclude_none=True)
    try:
        fp = plan_for_land(db, land, inp.season, user, overrides or None)
    except FarmPlanError as e:
        raise HTTPException(422, str(e))
    return {"farm_plan_id": fp.id, "inputs": fp.inputs, "plan": fp.result}


@router.get("/{land_id}/suitability")
def land_suitability(land_id: int, season: Optional[str] = None, user: User = Depends(require_roles("FARMER")),
                     db: Session = Depends(get_db)):
    land = get_or_404(db, Land, land_id, "Land")
    season = season or upcoming_season()
    try:
        plan = plan_for_land(db, land, season, user).result
    except FarmPlanError:
        plan = None
    return match(land, user.farmer_profile or FarmerProfile(), plan) | {"season": season}


@router.get("/{land_id}/weather")
def land_weather(land_id: int, season: Optional[str] = None, viewer: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    land = get_or_404(db, Land, land_id, "Land")
    if land.lat is None:
        raise HTTPException(422, "Land has no location")
    try:
        return get_weather(db, land.lat, land.lng, season or upcoming_season())
    except WeatherUnavailable as e:
        raise HTTPException(503, str(e))
