"""Request / response schemas (input validation lives here)."""
from datetime import date, datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Role = Literal["FARMER", "LANDOWNER"]
Soil = Literal["alluvial", "black", "red", "laterite", "sandy", "loamy", "clay"]
Irrigation = Literal["none", "limited", "canal", "borewell", "drip"]
Season = Literal["kharif", "rabi", "zaid"]
Head = Literal["seeds", "fertilizer", "pesticide", "labour", "irrigation", "machinery", "other"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------ auth
class RegisterIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(None, pattern=r"^[0-9+\- ]{7,20}$")
    password: str = Field(..., min_length=8, max_length=72)
    role: Role
    language: Literal["en", "hi"] = "en"

    @field_validator("password")
    @classmethod
    def strong(cls, v):
        if not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("password must contain letters and digits")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(ORM):
    id: int
    name: str
    email: str
    phone: Optional[str] = None
    role: str
    language: str
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ------------------------------------------------------------------ profiles
class FarmerProfileIn(BaseModel):
    experience_years: int = Field(0, ge=0, le=80)
    preferred_crops: List[str] = []
    soil_preference: List[Soil] = []
    desired_area_min: Optional[float] = Field(None, ge=0)
    desired_area_max: Optional[float] = Field(None, ge=0)
    preferred_state: Optional[str] = None
    preferred_district: Optional[str] = None
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lng: Optional[float] = Field(None, ge=-180, le=180)
    max_distance_km: Optional[float] = Field(50, gt=0, le=2000)
    irrigation_required: bool = False
    budget_max_rent_per_acre: Optional[float] = Field(None, ge=0)
    investment_capacity_rs: Optional[float] = Field(None, ge=0)
    preferred_farmer_share: Optional[int] = Field(None, ge=10, le=90)
    bio: Optional[str] = Field(None, max_length=2000)


class FarmerProfileOut(FarmerProfileIn, ORM):
    id: int
    user_id: int


class OwnerProfileIn(BaseModel):
    address: Optional[str] = Field(None, max_length=500)
    city: Optional[str] = None
    bio: Optional[str] = Field(None, max_length=2000)


class OwnerProfileOut(OwnerProfileIn, ORM):
    id: int
    user_id: int


# ------------------------------------------------------------------ lands
class SoilIn(BaseModel):
    ph: Optional[float] = Field(None, ge=3, le=10)
    nitrogen: Optional[float] = Field(None, ge=0, le=2000, description="kg/ha (Soil Health Card)")
    phosphorus: Optional[float] = Field(None, ge=0, le=500)
    potassium: Optional[float] = Field(None, ge=0, le=2000)
    organic_carbon: Optional[float] = Field(None, ge=0, le=10)
    tested_on: Optional[date] = None
    source: Literal["SOIL_HEALTH_CARD", "LAB", "SELF", "UNKNOWN"] = "UNKNOWN"


class SoilOut(SoilIn, ORM):
    pass


class LandIn(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    description: Optional[str] = Field(None, max_length=4000)
    state: str
    district: Optional[str] = None
    village: Optional[str] = None
    lat: Optional[float] = Field(None, ge=6, le=38, description="India bounds")
    lng: Optional[float] = Field(None, ge=68, le=98)
    area_acres: float = Field(..., gt=0, le=1000)
    soil_type: Soil
    irrigation: Irrigation
    water_notes: Optional[str] = None
    expected_rent_per_acre_year: Optional[float] = Field(None, ge=0)
    preferred_farmer_share: Optional[int] = Field(None, ge=10, le=90)
    lease_type: Literal["share", "rent", "either"] = "either"
    available_from: Optional[date] = None
    min_lease_months: int = Field(6, ge=1, le=120)
    soil: Optional[SoilIn] = None


class LandUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    area_acres: Optional[float] = Field(None, gt=0, le=1000)
    soil_type: Optional[Soil] = None
    irrigation: Optional[Irrigation] = None
    water_notes: Optional[str] = None
    expected_rent_per_acre_year: Optional[float] = Field(None, ge=0)
    preferred_farmer_share: Optional[int] = Field(None, ge=10, le=90)
    lease_type: Optional[Literal["share", "rent", "either"]] = None
    available_from: Optional[date] = None
    min_lease_months: Optional[int] = Field(None, ge=1, le=120)
    status: Optional[Literal["AVAILABLE", "INACTIVE"]] = None
    soil: Optional[SoilIn] = None


class LandOut(ORM):
    id: int
    owner_id: int
    owner_name: Optional[str] = None
    title: str
    description: Optional[str]
    state: str
    district: Optional[str]
    village: Optional[str]
    lat: Optional[float]
    lng: Optional[float]
    location_is_approximate: bool = False
    distance_km: Optional[float] = None
    area_acres: float
    soil_type: str
    irrigation: str
    water_notes: Optional[str]
    expected_rent_per_acre_year: Optional[float]
    preferred_farmer_share: Optional[int]
    lease_type: str
    available_from: Optional[date]
    min_lease_months: int
    status: str
    soil: Optional[SoilOut] = None
    images: List[str] = []
    created_at: datetime


# ------------------------------------------------------------------ AI on a land
class LandPlanIn(BaseModel):
    season: Season
    temperature: Optional[float] = Field(None, description="empty = seasonal normal / weather service")
    humidity: Optional[float] = None
    rainfall_mm: Optional[float] = None
    crop: Optional[str] = None
    farmer_share: Optional[float] = None
    market_price: Optional[float] = None
    land_size_acres: Optional[float] = Field(None, gt=0, description="default = whole land")


# ------------------------------------------------------------------ lease requests / agreements
class LeaseRequestIn(BaseModel):
    land_id: int
    season: Season
    proposed_crop: Optional[str] = None
    proposed_farmer_share: int = Field(..., ge=10, le=90)
    settlement_mode: Literal["produce_share", "profit_share"] = "produce_share"
    message: Optional[str] = Field(None, max_length=2000)


class LeaseRequestOut(ORM):
    id: int
    land_id: int
    land_title: Optional[str] = None
    farmer_id: int
    farmer_name: Optional[str] = None
    season: str
    proposed_crop: Optional[str]
    proposed_farmer_share: int
    settlement_mode: str
    message: Optional[str]
    farm_plan_id: Optional[int]
    status: str
    response_note: Optional[str]
    created_at: datetime


class RespondIn(BaseModel):
    accept: bool
    note: Optional[str] = Field(None, max_length=2000)
    start_date: Optional[date] = None
    custom_owner_pays: Optional[Dict[Head, float]] = None


class AgreementOut(ORM):
    id: int
    request_id: Optional[int]
    land_id: int
    farmer_id: int
    owner_id: int
    crop: str
    season: str
    start_date: date
    end_date: date
    farmer_share_pct: int
    settlement_mode: str
    owner_pays: dict
    terms: dict
    status: str
    owner_accepted_at: Optional[datetime]
    farmer_accepted_at: Optional[datetime]
    harvest_quantity_q: Optional[float]
    sale_price_per_q: Optional[float]
    settlement: Optional[dict]
    created_at: datetime


class ExpenseIn(BaseModel):
    head: Head
    amount_rs: float = Field(..., gt=0, le=1e8)
    paid_by: Literal["OWNER", "FARMER"]
    spent_on: date
    note: Optional[str] = Field(None, max_length=500)


class ExpenseOut(ExpenseIn, ORM):
    id: int
    agreement_id: int
    created_by: int
    created_at: datetime


class HarvestIn(BaseModel):
    harvest_quantity_q: float = Field(..., gt=0)
    sale_price_per_q: float = Field(..., gt=0)


class NotificationOut(ORM):
    id: int
    title: str
    body: str
    kind: str
    link: Optional[str]
    read: bool
    created_at: datetime


class ComplaintIn(BaseModel):
    subject: str = Field(..., min_length=3, max_length=200)
    body: str = Field(..., min_length=5, max_length=4000)
    entity: Optional[Literal["land", "agreement", "user", "request"]] = None
    entity_id: Optional[int] = None


class ComplaintOut(ComplaintIn, ORM):
    id: int
    user_id: int
    status: str
    resolution: Optional[str]
    created_at: datetime
