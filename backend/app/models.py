"""Database tables (SQLAlchemy 2.0). Works on PostgreSQL (production) and SQLite (dev/tests)."""
from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), index=True)          # FARMER | LANDOWNER | ADMIN
    language: Mapped[str] = mapped_column(String(10), default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    farmer_profile: Mapped["FarmerProfile | None"] = relationship(back_populates="user", uselist=False,
                                                                  cascade="all, delete-orphan")
    owner_profile: Mapped["LandownerProfile | None"] = relationship(back_populates="user", uselist=False,
                                                                    cascade="all, delete-orphan")


class FarmerProfile(Base):
    __tablename__ = "farmer_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    experience_years: Mapped[int] = mapped_column(Integer, default=0)
    preferred_crops: Mapped[list] = mapped_column(JSON, default=list)
    soil_preference: Mapped[list] = mapped_column(JSON, default=list)
    desired_area_min: Mapped[float | None] = mapped_column(Float)
    desired_area_max: Mapped[float | None] = mapped_column(Float)
    preferred_state: Mapped[str | None] = mapped_column(String(80))
    preferred_district: Mapped[str | None] = mapped_column(String(80))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    max_distance_km: Mapped[float | None] = mapped_column(Float, default=50)
    irrigation_required: Mapped[bool] = mapped_column(Boolean, default=False)
    budget_max_rent_per_acre: Mapped[float | None] = mapped_column(Float)
    investment_capacity_rs: Mapped[float | None] = mapped_column(Float)
    preferred_farmer_share: Mapped[int | None] = mapped_column(Integer)
    bio: Mapped[str | None] = mapped_column(Text)
    user: Mapped[User] = relationship(back_populates="farmer_profile")


class LandownerProfile(Base):
    __tablename__ = "landowner_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(80))
    bio: Mapped[str | None] = mapped_column(Text)
    user: Mapped[User] = relationship(back_populates="owner_profile")


class Land(Base):
    __tablename__ = "lands"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(80), index=True)
    district: Mapped[str | None] = mapped_column(String(80), index=True)
    village: Mapped[str | None] = mapped_column(String(120))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    area_acres: Mapped[float] = mapped_column(Float)
    soil_type: Mapped[str] = mapped_column(String(20), index=True)
    irrigation: Mapped[str] = mapped_column(String(20), index=True)
    water_notes: Mapped[str | None] = mapped_column(Text)
    expected_rent_per_acre_year: Mapped[float | None] = mapped_column(Float)
    preferred_farmer_share: Mapped[int | None] = mapped_column(Integer)
    lease_type: Mapped[str] = mapped_column(String(10), default="either")    # share | rent | either
    available_from: Mapped[date | None] = mapped_column(Date)
    min_lease_months: Mapped[int] = mapped_column(Integer, default=6)
    status: Mapped[str] = mapped_column(String(20), default="AVAILABLE", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)

    owner: Mapped[User] = relationship()
    soil: Mapped["SoilProfile | None"] = relationship(back_populates="land", uselist=False, cascade="all, delete-orphan")
    images: Mapped[list["LandImage"]] = relationship(back_populates="land", cascade="all, delete-orphan")
    __table_args__ = (Index("ix_lands_lat_lng", "lat", "lng"),)


class SoilProfile(Base):
    __tablename__ = "soil_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    land_id: Mapped[int] = mapped_column(ForeignKey("lands.id", ondelete="CASCADE"), unique=True)
    ph: Mapped[float | None] = mapped_column(Float)
    nitrogen: Mapped[float | None] = mapped_column(Float)
    phosphorus: Mapped[float | None] = mapped_column(Float)
    potassium: Mapped[float | None] = mapped_column(Float)
    organic_carbon: Mapped[float | None] = mapped_column(Float)
    tested_on: Mapped[date | None] = mapped_column(Date)
    source: Mapped[str] = mapped_column(String(30), default="UNKNOWN")   # SOIL_HEALTH_CARD | LAB | SELF | UNKNOWN
    land: Mapped[Land] = relationship(back_populates="soil")


class LandImage(Base):
    __tablename__ = "land_images"
    id: Mapped[int] = mapped_column(primary_key=True)
    land_id: Mapped[int] = mapped_column(ForeignKey("lands.id", ondelete="CASCADE"), index=True)
    path: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    land: Mapped[Land] = relationship(back_populates="images")


class WeatherRecord(Base):
    __tablename__ = "weather_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    lat_round: Mapped[float] = mapped_column(Float)
    lng_round: Mapped[float] = mapped_column(Float)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    payload: Mapped[dict] = mapped_column(JSON)
    __table_args__ = (Index("ix_weather_loc", "lat_round", "lng_round"),)


class FarmPlan(Base):
    __tablename__ = "farm_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    land_id: Mapped[int | None] = mapped_column(ForeignKey("lands.id", ondelete="CASCADE"), index=True)
    season: Mapped[str] = mapped_column(String(10))
    inputs: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)
    recommended_crop: Mapped[str] = mapped_column(String(30), index=True)
    expected_profit_rs: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LeaseRequest(Base):
    __tablename__ = "lease_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    land_id: Mapped[int] = mapped_column(ForeignKey("lands.id", ondelete="CASCADE"), index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    season: Mapped[str] = mapped_column(String(10))
    proposed_crop: Mapped[str | None] = mapped_column(String(30))
    proposed_farmer_share: Mapped[int] = mapped_column(Integer)
    settlement_mode: Mapped[str] = mapped_column(String(20), default="produce_share")
    message: Mapped[str | None] = mapped_column(Text)
    farm_plan_id: Mapped[int | None] = mapped_column(ForeignKey("farm_plans.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(15), default="PENDING", index=True)
    response_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    land: Mapped[Land] = relationship()
    farmer: Mapped[User] = relationship()


class LeaseAgreement(Base):
    __tablename__ = "lease_agreements"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("lease_requests.id", ondelete="SET NULL"), unique=True)
    land_id: Mapped[int] = mapped_column(ForeignKey("lands.id", ondelete="CASCADE"), index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    crop: Mapped[str] = mapped_column(String(30))
    season: Mapped[str] = mapped_column(String(10))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    farmer_share_pct: Mapped[int] = mapped_column(Integer)
    settlement_mode: Mapped[str] = mapped_column(String(20))            # produce_share | profit_share
    owner_pays: Mapped[dict] = mapped_column(JSON)                       # fraction of each cost head
    terms: Mapped[dict] = mapped_column(JSON, default=dict)
    plan_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="PENDING_SIGNATURES", index=True)
    owner_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    farmer_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    harvest_quantity_q: Mapped[float | None] = mapped_column(Float)
    sale_price_per_q: Mapped[float | None] = mapped_column(Float)
    settlement: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    land: Mapped[Land] = relationship()
    farmer: Mapped[User] = relationship(foreign_keys=[farmer_id])
    owner: Mapped[User] = relationship(foreign_keys=[owner_id])


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    agreement_id: Mapped[int] = mapped_column(ForeignKey("lease_agreements.id", ondelete="CASCADE"), index=True)
    head: Mapped[str] = mapped_column(String(20))
    amount_rs: Mapped[float] = mapped_column(Float)
    paid_by: Mapped[str] = mapped_column(String(10))                     # OWNER | FARMER
    spent_on: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(30))
    link: Mapped[str | None] = mapped_column(String(200))
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity: Mapped[str | None] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


class Complaint(Base):
    __tablename__ = "complaints"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    entity: Mapped[str | None] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="OPEN", index=True)
    resolution: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


__all__ = ["User", "FarmerProfile", "LandownerProfile", "Land", "SoilProfile", "LandImage", "WeatherRecord",
           "FarmPlan", "LeaseRequest", "LeaseAgreement", "Expense", "Notification", "AuditLog", "Complaint",
           "UniqueConstraint"]
