from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_or_404
from ..models import FarmerProfile, LandownerProfile, LeaseRequest, User
from ..schemas import FarmerProfileIn, FarmerProfileOut, OwnerProfileIn, OwnerProfileOut
from ..security import get_current_user, require_roles

router = APIRouter(prefix="/api/profile", tags=["profiles"])


@router.get("/farmer", response_model=FarmerProfileOut)
def get_farmer(user: User = Depends(require_roles("FARMER")), db: Session = Depends(get_db)):
    if user.farmer_profile is None:
        user.farmer_profile = FarmerProfile()
        db.commit()
    return user.farmer_profile


@router.put("/farmer", response_model=FarmerProfileOut)
def put_farmer(inp: FarmerProfileIn, user: User = Depends(require_roles("FARMER")), db: Session = Depends(get_db)):
    p = user.farmer_profile or FarmerProfile(user_id=user.id)
    for k, v in inp.model_dump().items():
        setattr(p, k, v)
    p.preferred_crops = [c.lower().strip() for c in inp.preferred_crops]
    db.add(p)
    db.commit()
    return p


@router.get("/owner", response_model=OwnerProfileOut)
def get_owner(user: User = Depends(require_roles("LANDOWNER")), db: Session = Depends(get_db)):
    if user.owner_profile is None:
        user.owner_profile = LandownerProfile()
        db.commit()
    return user.owner_profile


@router.put("/owner", response_model=OwnerProfileOut)
def put_owner(inp: OwnerProfileIn, user: User = Depends(require_roles("LANDOWNER")), db: Session = Depends(get_db)):
    p = user.owner_profile or LandownerProfile(user_id=user.id)
    for k, v in inp.model_dump().items():
        setattr(p, k, v)
    db.add(p)
    db.commit()
    return p


@router.get("/users/{user_id}")
def public_profile(user_id: int, viewer: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Public view of another user. Contact details only after a lease request between them is accepted."""
    u = get_or_404(db, User, user_id, "User")
    out = {"id": u.id, "name": u.name, "role": u.role, "member_since": u.created_at}
    if u.role == "FARMER" and u.farmer_profile:
        fp = u.farmer_profile
        out |= {"experience_years": fp.experience_years, "preferred_crops": fp.preferred_crops, "bio": fp.bio}
    connected = viewer.role == "ADMIN" or viewer.id == u.id or db.scalars(select(LeaseRequest.id).join(
        LeaseRequest.land).where(LeaseRequest.status == "ACCEPTED").where(
        ((LeaseRequest.farmer_id == u.id) & (LeaseRequest.land.has(owner_id=viewer.id))) |
        ((LeaseRequest.farmer_id == viewer.id) & (LeaseRequest.land.has(owner_id=u.id))))).first() is not None
    if connected:
        out |= {"email": u.email, "phone": u.phone}
    out["contact_visible"] = connected
    if u.role == "LANDOWNER" and u.owner_profile:
        out |= {"city": u.owner_profile.city, "bio": u.owner_profile.bio}
    return out


_ = LandownerProfile  # imported for type clarity
