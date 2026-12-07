"""
Climate normals used across the platform - every value comes from a published IMD source.

Rainfall : IMD district-wise rainfall normals (data.gov.in "District wise rainfall normal", 641 districts,
           monthly + seasonal mm). Used for the default rainfall, input checks and to turn a user's plot
           rainfall into an anomaly ("how far from THIS district's normal").
           Why: a state average hides huge differences - Maharashtra's state figure (1,303 mm, Jun-Sep) includes
           the Konkan coast, while Latur's normal is 752 mm; Karnataka 1,445 mm vs Mandya 285 mm.
Temperature: IMD 1991-2020 station normals for one representative station per state
           (datasets/reference/imd_station_temperature_normals.csv).
"""
import difflib
import os
from functools import lru_cache

import pandas as pd

from .datasets import RAW, ROOT

SEASON_MONTHS = {  # our seasons -> months used for rainfall / temperature
    "kharif": ["JUN", "JUL", "AUG", "SEP"],          # IMD south-west monsoon season
    "rabi": ["OCT", "NOV", "DEC"],                   # IMD post-monsoon (sowing-time moisture)
    "zaid": ["MAR", "APR", "MAY"],
}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
SEASON_START = {"kharif": "JUN", "rabi": "OCT", "zaid": "MAR"}
LONG_CROP_DAYS = 150     # crops longer than this (arhar, cotton, sugarcane) outlive their season's rain window
TEMP_MONTHS = {"kharif": ["jun", "jul", "aug", "sep", "oct"], "rabi": ["nov", "dec", "jan", "feb", "mar"],
               "zaid": ["mar", "apr", "may", "jun"]}

# names in the IMD normals file -> names used in the production data
STATE_ALIASES = {"ORISSA": "Odisha", "UTTARANCHAL": "Uttarakhand", "HIMACHAL": "Himachal Pradesh",
                 "CHATISGARH": "Chhattisgarh", "PONDICHERRY": "Puducherry", "DADAR NAGAR HAVELI": "Dadra and Nagar Haveli",
                 "ANDAMAN And NICOBAR ISLANDS": "Andaman and Nicobar Islands", "JAMMU AND KASHMIR": "Jammu and Kashmir"}
# states carved out later: their districts are listed under the parent state in the IMD file
PARENT_STATE = {"Telangana": "Andhra Pradesh"}
# common spelling differences between the two government files
# (production-data name -> IMD file name; the IMD file truncates names to 13 characters)
DISTRICT_ALIASES = {"AHMADNAGAR": "AHMEDNAGAR", "BID": "BEED", "GONDIYA": "GONDIA", "KADAPA": "KUDDAPAH",
                    "SPSR NELLORE": "NELLORE", "KAIMUR (BHABUA)": "BHABUA", "PASHCHIM CHAMPARAN": "WEST CHAMPARAN",
                    "PURBI CHAMPARAN": "EAST CHAMPARAN", "DOHAD": "DAHOD", "KACHCHH": "KUTCH", "MAHESANA": "MEHSANA",
                    "VADODARA": "BARODA", "PANCH MAHALS": "PANCHMAHALS", "SONIPAT": "SONEPAT", "KANNUR": "CANNUR",
                    "THIRUVANANTHAPURAM": "THIRUVANANTHA", "KASARAGOD": "KASARGOD", "BALESHWAR": "BALASORE",
                    "BOUDH": "BOUDHGARH", "KANDHAMAL": "KANDHAMAL/PHU", "KENDUJHAR": "KEONDJHARGARH", "KHORDHA": "KHURDA",
                    "BALANGIR": "BOLANGIR", "SUBARNAPUR": "SONEPUR", "NABARANGPUR": "NAWARANGPUR", "NUAPADA": "NAWAPARA",
                    "FAZILKA": "FEROZEPUR", "PATHANKOT": "GURDASPUR", "S.A.S NAGAR": "SAS NAGAR", "NAWANSHAHR": "NAWANSHAHR",
                    "GANGANAGAR": "SRI GANGANAGA", "TUTICORIN": "THOOTHUKUDI", "THE NILGIRIS": "NILGIRIS",
                    "PAURI GARHWAL": "GARHWAL PAURI", "TEHRI GARHWAL": "GARHWAL TEHRI", "UDAM SINGH NAGAR": "UDHAM SINGH N",
                    "24 PARAGANAS NORTH": "NORTH 24 PARG", "24 PARAGANAS SOUTH": "SOUTH 24 PARG", "BARDHAMAN": "BURDWAN",
                    "MEDINIPUR EAST": "EAST MIDNAPOR", "MEDINIPUR WEST": "WEST MIDNAPOR", "DINAJPUR UTTAR": "NORTH DINAJPUR",
                    "DINAJPUR DAKSHIN": "SOUTH DINAJPUR", "COOCHBEHAR": "COOCH BEHAR", "BUDAUN": "BADAUN",
                    "AMROHA": "JYOTIBA PHULE", "GAUTAM BUDDHA NAGAR": "GAUTAM BUDDHA", "KHERI": "KHERI LAKHIMP",
                    "BENGALURU URBAN": "BANGALORE URB", "BENGALURU RURAL": "BANGALORE RUR", "RAMANAGARA": "RAMNAGAR",
                    "BELAGAVI": "BELGAM", "BELGAUM": "BELGAM", "DAKSHIN KANNAD": "DAKSHIN KANDA", "MYSURU": "MYSORE",
                    "SARAIKELA KHARSAWAN": "SERAIKELA-KHA", "EAST SINGHBUM": "EAST SINGHBHU", "KHUNTI": "KHUNTI",
                    "KABIRDHAM": "KOWARDHA", "UTTAR BASTAR KANKER": "KANKER", "DIMA HASAO": "NORTH CACHAR",
                    "SIVASAGAR": "SIVASAGAR", "KAMRUP METRO": "KAMRUP METROP", "LEH LADAKH": "LEH",
                    # districts created after the normals were published -> parent district's normal
                    "AMETHI": "SULTANPUR", "HATHRAS": "MAHAMAYA NAGA", "KASGANJ": "KANSHIRAM NAG",
                    "SANT KABEER NAGAR": "SANT KABIR NGR", "SAMBHAL": "MORADABAD", "CHITRAKOOT": "SAHUJI MAHARA",
                    "SHAMLI": "MUZAFFARNAGAR", "HAPUR": "GHAZIABAD", "BEMETARA": "DURG", "BALOD": "DURG",
                    "BALODA BAZAR": "RAIPUR", "GARIYABAND": "RAIPUR", "BALRAMPUR": "SURGUJA", "SURAJPUR": "SURGUJA",
                    "MUNGELI": "BILASPUR", "KONDAGAON": "BASTAR", "SUKMA": "DANTEWADA", "KOREA": "KORIYA",
                    "AGAR MALWA": "SHAJAPUR", "ARVALLI": "SABARKANTHA", "BOTAD": "BHAVNAGAR", "CHHOTAUDEPUR": "BARODA",
                    "DEVBHUMI DWARKA": "JAMNAGAR", "GIR SOMNATH": "JUNAGADH", "MAHISAGAR": "PANCHMAHALS",
                    "MORBI": "RAJKOT", "PURNIA": "PURNEA", "PALGHAR": "THANE", "CHARKI DADRI": "BHIWANI"}


def _clean(name):
    """IMD names: drop '(...)' suffixes, keep letters/digits/spaces."""
    name = name.split("(")[0]
    return " ".join("".join(ch if ch.isalnum() else " " for ch in name.upper()).split())


def _state_name(s):
    s = s.strip()
    return STATE_ALIASES.get(s, s.title().replace(" And ", " and "))


@lru_cache(maxsize=1)
def district_rain_normals():
    n = pd.read_csv(os.path.join(RAW, "imd_district_rainfall_normal.csv"))
    n["state"] = n.STATE_UT_NAME.map(_state_name)
    n["district"] = n.DISTRICT.str.strip().str.upper()
    for season, months in SEASON_MONTHS.items():
        n[season] = n[months].sum(axis=1)
    return n[["state", "district", "kharif", "rabi", "zaid", "ANNUAL"] + MONTHS]


def _match(names, district):
    d = district.strip().upper()
    if d in names:                      # exact name first (aliases can collide across states, e.g. BALRAMPUR)
        return d
    d = DISTRICT_ALIASES.get(d, d)
    if d in names:
        return d
    cleaned = {_clean(n): n for n in names}
    cd = _clean(d)
    if cd in cleaned:
        return cleaned[cd]
    for c, orig in cleaned.items():             # truncated IMD names: 'SRI GANGANAGA' vs 'SRI GANGANAGAR'
        if len(c) >= 6 and (cd.startswith(c) or c.startswith(cd)):
            return orig
    close = difflib.get_close_matches(cd, list(cleaned), n=1, cutoff=0.85)
    return cleaned[close[0]] if close else None


def district_rain_normal(state, district, season):
    """Normal seasonal rainfall (mm) for a district, or None if the district cannot be matched."""
    if not district:
        return None
    n = district_rain_normals()
    for st in (state, PARENT_STATE.get(state)):
        if not st:
            continue
        sub = n[n.state.str.lower() == st.lower()]
        hit = _match(list(sub.district), district)
        if hit:
            return float(sub[sub.district == hit][season].iloc[0])
    return None


def rain_after_season(state, district, season, duration_days):
    """Normal rain (mm) that a long-duration crop (> 150 days) receives AFTER its season's own rain window:
    spring sugarcane (Mar) gets the whole monsoon, kharif arhar / cotton get Oct-Nov rain. (mm, months)."""
    if duration_days <= LONG_CROP_DAYS:
        return 0.0, []
    start = MONTHS.index(SEASON_START[season])
    n_months = min(12, round(duration_days / 30.4))
    extra = [MONTHS[(start + i) % 12] for i in range(len(SEASON_MONTHS[season]), n_months)]
    if not extra:
        return 0.0, []
    n = district_rain_normals()
    for st in (state, PARENT_STATE.get(state)):
        if not st:
            continue
        sub = n[n.state.str.lower() == st.lower()]
        if not len(sub):
            continue
        hit = _match(list(sub.district), district) if district else None
        row = sub[sub.district == hit][extra].sum(axis=1) if hit else sub[extra].sum(axis=1)
        return float(row.iloc[0] if hit else row.median()), extra
    return 0.0, extra


def state_rain_normal(state, season, weights=None):
    """Farm-weighted state normal: district normals weighted by cropped area (weights: {DISTRICT: area}).
    Without weights, the median district. None if the state is not in the IMD file."""
    n = district_rain_normals()
    sub = n[n.state.str.lower() == state.lower()]
    if not len(sub) and PARENT_STATE.get(state):
        sub = n[n.state.str.lower() == PARENT_STATE[state].lower()]
    if not len(sub):
        return None
    if weights:
        w = {(_match(list(sub.district), k) or ""): v for k, v in weights.items()}
        w = {k: v for k, v in w.items() if k}
        if w:
            s = sub.set_index("district")[season]
            tot = sum(w.values())
            return float(sum(s[k] * v for k, v in w.items()) / tot)
    return float(sub[season].median())


@lru_cache(maxsize=1)
def station_temperature_normals():
    return pd.read_csv(os.path.join(ROOT, "datasets", "reference", "imd_station_temperature_normals.csv"))


def seasonal_temperature(state, season):
    """(value C, source string). Mean of the IMD 1991-2020 station normals for that state; national median fallback."""
    t = station_temperature_normals()
    sub = t[t.state.str.lower() == (state or "").lower()]
    months = TEMP_MONTHS[season]
    if len(sub):
        v = float(sub[months].values.mean())
        return round(v, 1), f"IMD normal, {', '.join(sub.station)} ({sub.period.iloc[0]})"
    v = float(t[months].mean(axis=1).median())
    return round(v, 1), "ASSUMPTION: national median of IMD station normals (no station for this state)"
