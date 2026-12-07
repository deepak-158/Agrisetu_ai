"""Geography helpers: distance and location privacy."""
import math

APPROX_DEG = 0.02    # ~2 km: public listings show a rounded location until a lease request is accepted


def haversine_km(lat1, lng1, lat2, lng2):
    if None in (lat1, lng1, lat2, lng2):
        return None
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def approximate(lat, lng):
    if lat is None or lng is None:
        return lat, lng
    return round(round(lat / APPROX_DEG) * APPROX_DEG, 4), round(round(lng / APPROX_DEG) * APPROX_DEG, 4)


def bounding_box(lat, lng, km):
    dlat = km / 111.0
    dlng = km / (111.0 * max(math.cos(math.radians(lat)), 0.01))
    return lat - dlat, lat + dlat, lng - dlng, lng + dlng
