"""
Season helpers. Seasonal temperature normals come from IMD 1991-2020 station normals
(ml/datasets/reference/imd_station_temperature_normals.csv via agrisetu_ml.climate_normals).
"""
from datetime import date

from agrisetu_ml.climate_normals import seasonal_temperature as _imd_seasonal_temperature


def seasonal_temperature(state, season):
    return _imd_seasonal_temperature(state, season)[0]


def upcoming_season(today: date | None = None):
    """The next season a farmer can still plan for."""
    m = (today or date.today()).month
    if 4 <= m <= 6:
        return "kharif"
    if 7 <= m <= 10:
        return "rabi"
    return "zaid"


SEASON_DATES = {"kharif": ((6, 1), 5), "rabi": ((10, 15), 5), "zaid": ((3, 1), 4)}   # typical start, months


def season_window(season, year):
    (m, d), months = SEASON_DATES[season]
    start = date(year, m, d)
    em, ey = m + months, year
    while em > 12:
        em, ey = em - 12, ey + 1
    return start, date(ey, em, min(d, 28))
