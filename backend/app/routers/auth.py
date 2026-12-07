from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import FarmerProfile, LandownerProfile, User
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut
from ..security import audit, create_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut, status_code=201)
def register(inp: RegisterIn, db: Session = Depends(get_db)):
    if db.scalars(select(User).where(User.email == inp.email.lower())).first():
        raise HTTPException(409, "Email already registered")
    user = User(name=inp.name.strip(), email=inp.email.lower(), phone=inp.phone, role=inp.role,
                language=inp.language, password_hash=hash_password(inp.password))
    if inp.role == "FARMER":
        user.farmer_profile = FarmerProfile()
    else:
        user.owner_profile = LandownerProfile()
    db.add(user)
    db.flush()
    audit(db, user, "register", "user", user.id, role=user.role)
    db.commit()
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(inp: LoginIn, db: Session = Depends(get_db)):
    user = db.scalars(select(User).where(User.email == inp.email.lower())).first()
    if not user or not verify_password(inp.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    if not user.is_active:
        raise HTTPException(403, "Account deactivated - contact support")
    audit(db, user, "login", "user", user.id)
    db.commit()
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


class MeUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120)
    phone: str | None = Field(None, pattern=r"^[0-9+\- ]{7,20}$")
    language: str | None = Field(None, pattern="^(en|hi)$")


@router.patch("/me", response_model=UserOut)
def update_me(inp: MeUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for k, v in inp.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.add(user)
    db.commit()
    return user


class PasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=8, max_length=72)


@router.post("/change-password")
def change_password(inp: PasswordChange, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(inp.old_password, user.password_hash):
        raise HTTPException(400, "Old password is wrong")
    user.password_hash = hash_password(inp.new_password)
    audit(db, user, "change_password", "user", user.id)
    db.add(user)
    db.commit()
    return {"ok": True}
