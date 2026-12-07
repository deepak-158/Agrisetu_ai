"""
FastAPI router exposing the AI engine. Used standalone (ml/api.py) and inside the main backend.

POST /api/predict/crop        Model 1 - crop recommendation (Kaggle-format inputs)
POST /api/predict/yield       Model 2 - yield for a crop in a state/district
POST /api/predict/fertilizer  fertiliser plan
POST /api/calculate/cost      cost of cultivation
POST /api/calculate/profit    production, revenue, profit
POST /api/calculate/share     sharing scenarios for given revenue & costs
POST /api/farm-plan           the full pipeline
GET  /api/meta/...            states, districts, crops, sharing templates, model reports
"""
import json
import os
from typing import Dict, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .datasets import REPORTS
from .economics import COST_HEADS, economics, estimate_costs
from .farm_plan import FarmPlanError, farm_plan
from .fertilizer import fertiliser_plan
from .predictors import crop_recommender, yield_predictor
from .reference import CROPS, HA_PER_ACRE
from .sharing import DISCLAIMER, TEMPLATES, sharing_analysis

router = APIRouter(prefix="/api", tags=["AI engine"])

Season = Literal["kharif", "rabi", "zaid"]
Soil = Literal["alluvial", "black", "red", "laterite", "sandy", "loamy", "clay"]
Irrigation = Literal["none", "limited", "canal", "borewell", "drip"]


class CropIn(BaseModel):
    N: Optional[float] = Field(None, description="Kaggle dataset scale (0-140)", examples=[90])
    P: Optional[float] = Field(None, examples=[42])
    K: Optional[float] = Field(None, examples=[43])
    temperature: float = Field(..., examples=[20.9])
    humidity: float = Field(..., examples=[82])
    ph: float = Field(..., examples=[6.5])
    rainfall: float = Field(..., description="Kaggle dataset scale (mm)", examples=[203])
    top_k: int = 3


class YieldIn(BaseModel):
    crop: str = Field(..., examples=["wheat"])
    state: str = Field(..., examples=["Madhya Pradesh"])
    district: Optional[str] = Field(None, examples=["Sehore"])
    season: Season
    land_size_acres: float = Field(1, gt=0)
    rainfall_mm: Optional[float] = Field(None, description="Expected seasonal rainfall; IMD normal if empty")


class FertIn(BaseModel):
    crop: str = Field(..., examples=["wheat"])
    land_size_acres: float = Field(..., gt=0)
    nitrogen: Optional[float] = Field(None, description="Soil Health Card available N, kg/ha")
    phosphorus: Optional[float] = Field(None, description="available P, kg/ha")
    potassium: Optional[float] = Field(None, description="available K, kg/ha")
    ph: Optional[float] = None
    organic_carbon: Optional[float] = None


class CostIn(FertIn):
    irrigation: Irrigation = "none"
    cost_overrides_per_acre: Optional[Dict[str, float]] = Field(None, description=f"any of {COST_HEADS}")


class ProfitIn(CostIn):
    yield_q_per_ha: float = Field(..., gt=0)
    yield_q_per_ha_low: Optional[float] = None
    yield_q_per_ha_high: Optional[float] = None
    market_price: Optional[float] = None


class ShareIn(BaseModel):
    gross_revenue_rs: float
    costs_rs: Dict[str, float] = Field(..., description=f"total cost per head: {COST_HEADS}")
    land_value_rs: float = Field(..., description="value of the land for the season (e.g. lease rent)")
    farmer_share: Optional[float] = Field(None, description="e.g. 75 or 0.75")
    custom_owner_pays: Optional[Dict[str, float]] = Field(None, description="fraction of each head paid by owner")


class FarmPlanIn(BaseModel):
    state: str = Field(..., examples=["Madhya Pradesh"])
    district: Optional[str] = Field(None, examples=["Sehore"])
    season: Season
    land_size_acres: float = Field(..., gt=0, examples=[5])
    soil_type: Soil
    irrigation: Irrigation = "none"
    temperature: float = Field(..., description="average season temperature, deg C", examples=[27.5])
    humidity: Optional[float] = Field(None, examples=[78])
    rainfall_mm: Optional[float] = Field(None, description="expected seasonal rainfall (IMD normal if empty)",
                                         examples=[950])
    ph: Optional[float] = Field(None, examples=[7.6])
    nitrogen: Optional[float] = Field(None, description="Soil Health Card N kg/ha", examples=[240])
    phosphorus: Optional[float] = Field(None, examples=[14])
    potassium: Optional[float] = Field(None, examples=[320])
    organic_carbon: Optional[float] = Field(None, examples=[0.45])
    crop: Optional[str] = Field(None, description="force a crop; empty = AI chooses")
    market_price: Optional[float] = Field(None, description="Rs/quintal for the forced crop")
    market_prices: Optional[Dict[str, float]] = None
    cost_overrides_per_acre: Optional[Dict[str, float]] = None
    farmer_share: Optional[float] = Field(None, description="75 or 0.75; empty = AI recommends")
    custom_owner_pays: Optional[Dict[str, float]] = None
    land_rent_per_acre_year: Optional[float] = None


def _check_crop(crop):
    if crop not in CROPS:
        raise HTTPException(422, f"crop must be one of {sorted(CROPS)}")


@router.post("/predict/crop")
def predict_crop(inp: CropIn):
    variant = "full" if None not in (inp.N, inp.P, inp.K) else "climate_only"
    try:
        return crop_recommender(variant).predict(inp.model_dump(), top_k=inp.top_k)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/predict/yield")
def predict_yield(inp: YieldIn):
    _check_crop(inp.crop)
    if inp.season not in CROPS[inp.crop]["seasons"]:
        raise HTTPException(422, f"{inp.crop} is grown in {CROPS[inp.crop]['seasons']}")
    try:
        r = yield_predictor().predict(inp.crop, inp.state, inp.season, inp.district, inp.rainfall_mm)
    except ValueError as e:
        raise HTTPException(422, str(e))
    ha = inp.land_size_acres * HA_PER_ACRE
    r["expected_yield_q_per_acre"] = round(r["yield_q_per_ha"] * HA_PER_ACRE, 2)
    r["total_production_quintal"] = round(r["yield_q_per_ha"] * ha, 1)
    r["range_total_quintal"] = [round(r["yield_q_per_ha_low"] * ha, 1), round(r["yield_q_per_ha_high"] * ha, 1)]
    r["note"] = "Area-level (district/state) expected yield. /api/farm-plan also adjusts it for your plot."
    return r


@router.post("/predict/fertilizer")
def predict_fertilizer(inp: FertIn):
    _check_crop(inp.crop)
    return fertiliser_plan(inp.crop, inp.land_size_acres, inp.nitrogen, inp.phosphorus, inp.potassium,
                           inp.ph, inp.organic_carbon)


def _costs(inp: CostIn):
    fert = fertiliser_plan(inp.crop, inp.land_size_acres, inp.nitrogen, inp.phosphorus, inp.potassium,
                           inp.ph, inp.organic_carbon)
    ref = yield_predictor().reference_yield.get(inp.crop, 10)
    return estimate_costs(inp.crop, inp.land_size_acres, inp.irrigation, fert["total_cost_rs"], ref,
                          inp.cost_overrides_per_acre)


@router.post("/calculate/cost")
def calculate_cost(inp: CostIn):
    _check_crop(inp.crop)
    return _costs(inp)


@router.post("/calculate/profit")
def calculate_profit(inp: ProfitIn):
    _check_crop(inp.crop)
    c = _costs(inp)
    lo = inp.yield_q_per_ha_low or inp.yield_q_per_ha * 0.8
    hi = inp.yield_q_per_ha_high or inp.yield_q_per_ha * 1.15
    e = economics(inp.crop, inp.land_size_acres, inp.yield_q_per_ha, lo, hi, c, inp.market_price)
    return {k: v for k, v in e.items() if not k.startswith("_")} | {"cost_estimation": c}


@router.post("/calculate/share")
def calculate_share(inp: ShareIn):
    costs = {h: float(inp.costs_rs.get(h, 0)) for h in COST_HEADS}
    fs = inp.farmer_share
    if fs is not None:
        fs = int(round(fs * 100 if fs <= 1 else fs))
    return sharing_analysis(inp.gross_revenue_rs, costs, inp.land_value_rs, fs, inp.custom_owner_pays)


@router.post("/farm-plan")
def farm_plan_endpoint(inp: FarmPlanIn):
    try:
        return farm_plan(inp.model_dump())
    except FarmPlanError as e:
        raise HTTPException(422, str(e))


@router.get("/meta/states")
def states():
    return yield_predictor().states()


@router.get("/meta/districts")
def districts(state: str):
    return yield_predictor().districts(state)


@router.get("/meta/crops")
def crops():
    return {k: {"hindi": v["hindi"], "seasons": v["seasons"], "price_rs_per_quintal": v["price"],
                "price_source": v["price_src"], "duration_days": v["duration"]} for k, v in CROPS.items()}


@router.get("/meta/sharing-templates")
def templates():
    return {"templates": TEMPLATES, "cost_heads": COST_HEADS, "disclaimer": DISCLAIMER}


@router.get("/meta/model-reports")
def model_reports():
    out = {}
    for name in ("crop_model_report.json", "yield_model_report.json"):
        p = os.path.join(REPORTS, name)
        if os.path.exists(p):
            with open(p) as f:
                out[name.replace(".json", "")] = json.load(f)
    return out
