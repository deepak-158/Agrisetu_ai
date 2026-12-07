"""Every reference / "normal" value the system uses, checked against a published real value."""
import pytest

from agrisetu_ml.audit_reference import PUBLISHED, national_yield
from agrisetu_ml.climate_normals import district_rain_normal
from agrisetu_ml.farm_plan import farm_plan
from agrisetu_ml.predictors import yield_predictor
import re

from agrisetu_ml.reference import CROPS, FERTILISER, PRICE_AT_MSP, PRICE_REALISATION
from agrisetu_ml.sharing import default_rent


@pytest.mark.parametrize("crop,msp", PUBLISHED["msp_2026_27"].items())
def test_msp_matches_pib(crop, msp):
    assert CROPS[crop]["price"] == msp


@pytest.mark.parametrize("crop,cost", PUBLISHED["a2fl_cost_2026_27"].items())
def test_a2fl_cost_matches_pib(crop, cost):
    assert abs(CROPS[crop]["cost_q"] - cost) <= 1
    assert CROPS[crop]["cost_q"] < CROPS[crop]["price"]            # MSP is always above A2+FL cost


@pytest.mark.parametrize("name,spec", PUBLISHED["fertiliser_rs_per_bag"].items())
def test_fertiliser_prices(name, spec):
    price, bag, _ = spec
    assert FERTILISER[name]["price_per_kg"] * bag == pytest.approx(price, abs=0.5)
    assert FERTILISER[name]["bag_kg"] == bag


def test_nutrient_contents():
    assert FERTILISER["urea"]["N"] == 0.46 and FERTILISER["dap"]["N"] == 0.18
    assert FERTILISER["dap"]["P"] == 0.46 and FERTILISER["mop"]["K"] == 0.60


def test_soybean_mp_matches_sopa_2024():
    v = yield_predictor().predict("soybean", "Madhya Pradesh", "kharif")["yield_q_per_ha"]
    assert v == pytest.approx(10.65, rel=0.10)


def test_soybean_india_matches_sopa_2024():
    assert national_yield("soybean", "kharif") == pytest.approx(10.63, rel=0.10)


def test_mustard_india_within_20pct_of_sea():
    """Known deviation (+~16 %): Rajasthan, the largest mustard state, has no post-2015 record in the data,
    so it gets the national trend factor. Documented in docs/real_world_validation.md."""
    assert national_yield("mustard", "rabi") == pytest.approx(12.71, rel=0.20)


def test_default_rent_inside_published_ranges():
    lo, hi = PUBLISHED["rent_range_rs_acre_year"]["rainfed"]
    assert lo <= default_rent("none")[0] <= hi
    v, src_type, _ = default_rent("canal", "Punjab")
    assert 45000 <= v <= 65000 and src_type == "EXTERNAL_DATA"


def test_default_rainfall_is_the_district_normal():
    p = farm_plan(dict(state="Maharashtra", district="Latur", season="kharif", land_size_acres=2, soil_type="black",
                       temperature=27))
    assert any("752 mm" in w and "Latur" in w for w in p["warnings"])


def test_normal_rain_gives_no_drought_warning():
    for st_, d in [("Maharashtra", "Latur"), ("Karnataka", "Mandya"), ("Rajasthan", "Jaisalmer")]:
        normal = district_rain_normal(st_, d, "kharif")
        p = farm_plan(dict(state=st_, district=d, season="kharif", land_size_acres=2, soil_type="black",
                           temperature=28, rainfall_mm=normal))
        assert not any("of the normal here" in w for w in p["warnings"]), (st_, d)


def test_temperature_warning_uses_imd_normal():
    p = farm_plan(dict(state="Punjab", season="rabi", land_size_acres=2, soil_type="alluvial", irrigation="canal",
                       temperature=30))
    assert any("differs by" in w and "IMD normal" in w for w in p["warnings"])


# ---------------------------------------------------------------- mandi price realisation (MSP is not the price)
MSP_CROPS = [c for c, d in CROPS.items() if not d["price_src"].startswith("ASSUMPTION")]


@pytest.mark.parametrize("crop", MSP_CROPS)
def test_every_msp_crop_has_exactly_one_sourced_price_decision(crop):
    """No crop may silently default to the full MSP: either a sourced discount or a sourced reason for MSP."""
    assert (crop in PRICE_REALISATION) != (crop in PRICE_AT_MSP), crop
    src = PRICE_REALISATION[crop][1] if crop in PRICE_REALISATION else PRICE_AT_MSP[crop]
    assert len(src) > 30
    if crop != "sugarcane":                       # FRP is statutory, not dated market evidence
        assert re.search(r"20(2[5-9])", src), f"{crop}: evidence must be dated 2025 or later"


def _rs(txt):
    return float(txt.replace(",", ""))


@pytest.mark.parametrize("crop", sorted(PRICE_REALISATION))
def test_discount_recomputes_from_cited_prices(crop):
    """The factor must equal (cited mandi price) / (cited MSP) - no hand-tuned numbers."""
    f, src = PRICE_REALISATION[crop]
    m = re.search(r"Rs ([\d,]+).*?vs MSP Rs ([\d,]+)", src)
    assert m, src
    assert 0.5 < f < 1
    assert _rs(m.group(1)) / _rs(m.group(2)) == pytest.approx(f, abs=0.006)


def test_jowar_is_discounted_below_msp():
    """Jowar was the crop behind the original ranking bug; at MSP Rs 4,023 its mandi price is ~8 % lower."""
    f, _ = PRICE_REALISATION["jowar"]
    assert f < 1
    p = farm_plan(dict(state="Maharashtra", district="Solapur", season="rabi", land_size_acres=5, soil_type="black",
                       irrigation="none", temperature=24, ph=7.8, crop="jowar"))
    rev = p["revenue_estimation"]
    assert rev["price_per_quintal_rs"] == round(CROPS["jowar"]["price"] * f) < rev["msp_rs"]
    assert rev["price_source"] == "EXTERNAL_DATA (adjusted)" and "jowar" not in PRICE_AT_MSP


def test_cotton_stays_at_msp():
    assert "cotton" in PRICE_AT_MSP and "cotton" not in PRICE_REALISATION
    p = farm_plan(dict(state="Maharashtra", district="Yavatmal", season="kharif", land_size_acres=5,
                       soil_type="black", irrigation="none", temperature=28, crop="cotton"))
    assert p["revenue_estimation"]["price_per_quintal_rs"] == CROPS["cotton"]["price"]
    assert "CCI" in p["revenue_estimation"]["price_note"]


def test_user_price_always_wins_over_realisation():
    p = farm_plan(dict(state="Maharashtra", district="Solapur", season="rabi", land_size_acres=5, soil_type="black",
                       irrigation="none", temperature=24, crop="jowar", market_price=5000))
    assert p["revenue_estimation"]["price_per_quintal_rs"] == 5000
    assert p["revenue_estimation"]["price_source"] == "USER_INPUT"
