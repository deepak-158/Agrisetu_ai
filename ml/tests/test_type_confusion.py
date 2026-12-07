"""Type-confusion fuzzing of the farm-plan entry points.

Contract: whatever is passed in - wrong types, NaN/inf, huge numbers, bools, nested junk, unknown keys - the engine
either returns a plan or raises FarmPlanError (the API turns that into HTTP 422). Any other exception
(AttributeError, TypeError, ValueError from float(), KeyError ...) is a crash and fails these tests.
Before this file existed, 7 fields crashed: state, district, crop, market_prices, cost_overrides_per_acre,
custom_owner_pays, farmer_share.
"""
import math

import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from agrisetu_ml.farm_plan import FarmPlanError, farm_plan
from api import app
from conftest import BASE_PLAN

FIELDS = list(BASE_PLAN) + ["crop", "market_price", "market_prices", "cost_overrides_per_acre",
                            "custom_owner_pays", "land_rent_per_acre_year", "monsoon_rainfall_mm", "farmer_share"]

scalar_junk = st.one_of(
    st.none(), st.booleans(), st.integers(-10 ** 15, 10 ** 15),
    st.floats(allow_nan=True, allow_infinity=True), st.text(max_size=25), st.binary(max_size=8),
    st.sampled_from(["", " ", "abc", "5 acres", "1e400", "-0", "NaN", "inf", "75%", "kharif", "Kharif ",
                     "BLACK", "soybean", "0x10", "१०", "None", "null", "[]", "{}"]))
junk = st.recursive(scalar_junk, lambda inner: st.one_of(
    st.lists(inner, max_size=3), st.tuples(inner), st.dictionaries(st.one_of(st.text(max_size=12), st.integers()),
                                                                   inner, max_size=3)), max_leaves=6)
# dicts whose keys are sometimes valid (crop names / cost heads) so the VALUE checks are reached too
dict_junk = st.dictionaries(st.sampled_from(["soybean", "wheat", "seeds", "labour", "fertilizer", "SEEDS ",
                                             "seed", "", 7]), junk, max_size=3)

FUZZ = settings(max_examples=250, deadline=None, suppress_health_check=[HealthCheck.too_slow])


def _run(x):
    try:
        out = farm_plan(x)
    except FarmPlanError as e:
        assert str(e)                      # a readable message, not an empty error
        return None
    assert isinstance(out, dict) and out["crop_recommendation"]["recommended_crop"]
    return out


@FUZZ
@given(field=st.sampled_from(FIELDS), value=st.one_of(junk, dict_junk))
def test_any_junk_in_one_field_gives_plan_or_farmplanerror(field, value):
    x = dict(BASE_PLAN)
    x[field] = value
    _run(x)


@settings(max_examples=120, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(changes=st.dictionaries(st.sampled_from(FIELDS), st.one_of(junk, dict_junk), min_size=2, max_size=6))
def test_junk_in_several_fields_gives_plan_or_farmplanerror(changes):
    x = dict(BASE_PLAN)
    x.update(changes)
    _run(x)


@pytest.mark.parametrize("inputs", [None, [], "state=MP", 42, [("state", "Madhya Pradesh")]])
def test_non_object_input_is_rejected(inputs):
    with pytest.raises(FarmPlanError):
        farm_plan(inputs)


# explicit cases - each of these crashed with a non-FarmPlanError before the fix
@pytest.mark.parametrize("field,value", [
    ("state", 123), ("state", ["Madhya Pradesh"]), ("district", 7), ("district", {"name": "Sehore"}),
    ("district", b"Sehore"), ("crop", ["soybean"]), ("crop", {"soybean": 1}),
    ("market_prices", [4500]), ("market_prices", "4500"), ("market_prices", {"soybean": "abc"}),
    ("market_prices", {"soyabean": 4500}), ("cost_overrides_per_acre", 5000),
    ("cost_overrides_per_acre", {"seed": 1000}), ("cost_overrides_per_acre", {"seeds": [1]}),
    ("custom_owner_pays", 0.5), ("custom_owner_pays", {"labour": "half"}), ("custom_owner_pays", {"land": 1}),
    ("farmer_share", "abc"), ("farmer_share", [75]), ("farmer_share", b"75"), ("farmer_share", float("nan")),
    ("land_size_acres", True), ("temperature", False), ("nitrogen", [240]), ("rainfall_mm", float("inf")),
    ("season", 1), ("soil_type", ["black"]), ("irrigation", True),
])
def test_known_type_confusion_cases_raise_farmplanerror(field, value):
    x = dict(BASE_PLAN, crop="soybean") if field != "crop" else dict(BASE_PLAN)
    x[field] = value
    with pytest.raises(FarmPlanError):
        farm_plan(x)


def test_bool_is_not_a_number():
    """True == 1 in Python; '1 acre' from a checkbox must not silently become a plan."""
    with pytest.raises(FarmPlanError, match="land_size_acres"):
        farm_plan(dict(BASE_PLAN, land_size_acres=True))


def test_lenient_but_unambiguous_forms_are_accepted():
    out = farm_plan(dict(BASE_PLAN, season=" Kharif ", soil_type="BLACK", land_size_acres="5",
                         temperature="27.5", farmer_share="75", crop="Soybean",
                         market_prices={"Soybean ": "4500"}, cost_overrides_per_acre={"Seeds": 3000, "labour": None}))
    assert out["crop_recommendation"]["recommended_crop"] == "soybean"
    assert out["revenue_estimation"]["price_per_quintal_rs"] == 4500
    assert out["profit_sharing"]["selected"]["farmer_share_pct"] == 75


def test_validation_does_not_mutate_caller_dict():
    x = dict(BASE_PLAN, farmer_share="0.75", market_prices={"Soybean": "4500"})
    snapshot = {k: (dict(v) if isinstance(v, dict) else v) for k, v in x.items()}
    farm_plan(x)
    assert x == snapshot


client = TestClient(app, raise_server_exceptions=False)
json_junk = st.recursive(
    st.one_of(st.none(), st.booleans(), st.integers(-10 ** 12, 10 ** 12), st.floats(allow_nan=False, allow_infinity=False),
              st.text(max_size=20)),
    lambda inner: st.one_of(st.lists(inner, max_size=3), st.dictionaries(st.text(max_size=10), inner, max_size=3)),
    max_leaves=5)


@settings(max_examples=150, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(field=st.sampled_from(FIELDS), value=json_junk)
def test_api_never_500_on_type_confusion(field, value):
    body = dict(BASE_PLAN)
    body[field] = value
    r = client.post("/api/farm-plan", json=body)
    assert r.status_code in (200, 422), (field, value, r.status_code, r.text[:300])
    if r.status_code == 422:
        assert "detail" in r.json()
