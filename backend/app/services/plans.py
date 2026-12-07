"""Run the AI farm plan for a listed land (inputs from the land, its soil card and climate normals), with caching."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from agrisetu_ml.farm_plan import FarmPlanError, farm_plan

from ..models import FarmPlan, Land, User
from .climate import seasonal_temperature

CACHE_DAYS = 7


def land_inputs(land: Land, season: str, overrides: dict | None = None):
    o = {k: v for k, v in (overrides or {}).items() if v is not None}
    s = land.soil
    x = {
        "state": land.state, "district": land.district, "season": season,
        "land_size_acres": land.area_acres, "soil_type": land.soil_type, "irrigation": land.irrigation,
        "temperature": seasonal_temperature(land.state, season),
        "ph": s.ph if s else None, "nitrogen": s.nitrogen if s else None, "phosphorus": s.phosphorus if s else None,
        "potassium": s.potassium if s else None, "organic_carbon": s.organic_carbon if s else None,
        "land_rent_per_acre_year": land.expected_rent_per_acre_year,
        "farmer_share": land.preferred_farmer_share,
    }
    x.update(o)
    return x


def plan_for_land(db: Session, land: Land, season: str, user: User | None = None, overrides: dict | None = None,
                  use_cache=True):
    inputs = land_inputs(land, season, overrides)
    if use_cache and not overrides:
        cutoff = datetime.now(timezone.utc) - timedelta(days=CACHE_DAYS)
        cached = db.scalars(select(FarmPlan).where(FarmPlan.land_id == land.id, FarmPlan.season == season)
                            .order_by(FarmPlan.created_at.desc())).first()
        if cached:
            ts = cached.created_at if cached.created_at.tzinfo else cached.created_at.replace(tzinfo=timezone.utc)
            if ts >= cutoff and cached.inputs == inputs:
                return cached
    result = farm_plan(inputs)
    fp = FarmPlan(user_id=user.id if user else None, land_id=land.id, season=season, inputs=inputs, result=result,
                  recommended_crop=result["crop_recommendation"]["recommended_crop"],
                  expected_profit_rs=result["profit_estimation"]["net_profit_rs"])
    db.add(fp)
    db.commit()
    return fp


__all__ = ["plan_for_land", "land_inputs", "FarmPlanError"]
