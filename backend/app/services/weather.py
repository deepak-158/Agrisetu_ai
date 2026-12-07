"""
Weather service: Open-Meteo forecast (free, no API key) + farm alerts, cached in weather_records.

Alert thresholds (IMD-style):
  heavy rain  >= 64.5 mm/day      very heavy >= 115.6 mm/day
  heatwave    max temp >= 40 C
  cold / frost min temp <= 4 C
  strong wind  >= 40 km/h
  disease risk mean humidity >= 85 % with max temp 20-32 C for 3+ days
  dry spell    no day >= 2.5 mm in the next 7 days (during kharif)
"""
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import WeatherRecord

DAILY = ["temperature_2m_max", "temperature_2m_min", "precipitation_sum", "precipitation_probability_max",
         "wind_speed_10m_max", "relative_humidity_2m_mean"]
CURRENT = ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m"]


class WeatherUnavailable(RuntimeError):
    pass


def fetch_forecast(lat, lng):
    params = {"latitude": lat, "longitude": lng, "daily": ",".join(DAILY), "current": ",".join(CURRENT),
              "timezone": "Asia/Kolkata", "forecast_days": 10}
    try:
        r = httpx.get(settings.WEATHER_API_URL, params=params, timeout=10)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as e:
        raise WeatherUnavailable(f"weather service unreachable: {e}") from e


def derive_alerts(forecast: dict, season: str | None = None):
    d = forecast.get("daily", {})
    days = d.get("time", [])
    alerts = []

    def val(key, i):
        v = d.get(key, [None] * len(days))
        return v[i] if i < len(v) else None

    humid_streak = 0
    for i, day in enumerate(days):
        rain, tmax, tmin = val("precipitation_sum", i), val("temperature_2m_max", i), val("temperature_2m_min", i)
        wind, hum = val("wind_speed_10m_max", i), val("relative_humidity_2m_mean", i)
        if rain is not None and rain >= 115.6:
            alerts.append({"date": day, "type": "very_heavy_rain", "severity": "high",
                           "message": f"Very heavy rain ({rain:.0f} mm) expected - ensure field drainage, delay spraying."})
        elif rain is not None and rain >= 64.5:
            alerts.append({"date": day, "type": "heavy_rain", "severity": "medium",
                           "message": f"Heavy rain ({rain:.0f} mm) expected - avoid fertiliser/pesticide application."})
        if tmax is not None and tmax >= 40:
            alerts.append({"date": day, "type": "heatwave", "severity": "high",
                           "message": f"Heat stress ({tmax:.0f} C) - irrigate in the evening, protect young plants."})
        if tmin is not None and tmin <= 4:
            alerts.append({"date": day, "type": "frost_risk", "severity": "high",
                           "message": f"Cold night ({tmin:.0f} C) - light irrigation / smoke to protect from frost."})
        if wind is not None and wind >= 40:
            alerts.append({"date": day, "type": "strong_wind", "severity": "medium",
                           "message": f"Strong wind ({wind:.0f} km/h) - postpone spraying, support tall crops."})
        if hum is not None and hum >= 85 and tmax is not None and 20 <= tmax <= 32:
            humid_streak += 1
            if humid_streak == 3:
                alerts.append({"date": day, "type": "disease_risk", "severity": "medium",
                               "message": "3+ humid days - high fungal disease risk; scout fields, plan preventive spray."})
        else:
            humid_streak = 0
    rains = [r for r in d.get("precipitation_sum", [])[:7] if r is not None]
    if season == "kharif" and len(rains) >= 7 and max(rains) < 2.5:
        alerts.append({"date": days[0] if days else None, "type": "dry_spell", "severity": "medium",
                       "message": "No meaningful rain in the next 7 days - plan protective irrigation."})
    return alerts


def summarise(forecast: dict):
    d = forecast.get("daily", {})
    out = []
    for i, day in enumerate(d.get("time", [])):
        out.append({k: (d.get(k) or [None] * (i + 1))[i] for k in DAILY} | {"date": day})
    return {"current": forecast.get("current"), "daily": out,
            "next_7_days_rain_mm": round(sum(x for x in d.get("precipitation_sum", [])[:7] if x is not None), 1)}


def get_weather(db: Session, lat: float, lng: float, season: str | None = None, fetcher=None):
    lat_r, lng_r = round(lat, 2), round(lng, 2)
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=settings.WEATHER_CACHE_MINUTES)
    rec = db.scalars(select(WeatherRecord).where(WeatherRecord.lat_round == lat_r, WeatherRecord.lng_round == lng_r)
                     .order_by(WeatherRecord.fetched_at.desc())).first()
    fetched = rec.fetched_at if rec else None
    if fetched is not None and fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    if rec and fetched >= cutoff:
        forecast, cached = rec.payload, True
    else:
        forecast, cached = (fetcher or fetch_forecast)(lat_r, lng_r), False
        db.add(WeatherRecord(lat_round=lat_r, lng_round=lng_r, payload=forecast))
        db.commit()
    return {"location": {"lat": lat_r, "lng": lng_r}, "cached": cached, "source": "Open-Meteo (open-meteo.com)",
            **summarise(forecast), "alerts": derive_alerts(forecast, season)}
