import os
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, os.path.join(HERE, ".."))

import pytest  # noqa: E402

BASE_PLAN = dict(state="Madhya Pradesh", district="Sehore", season="kharif", land_size_acres=5, soil_type="black",
                 irrigation="borewell", temperature=27.5, humidity=78, rainfall_mm=950, ph=7.6,
                 nitrogen=240, phosphorus=14, potassium=320, organic_carbon=0.45)


@pytest.fixture
def base_plan():
    return dict(BASE_PLAN)
