"""Demo data so the app is usable immediately (only when SEED_DEMO_DATA=true and the DB is empty)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import FarmerProfile, Land, LandownerProfile, SoilProfile, User
from .security import hash_password

DEMO_PASSWORD = "Demo@1234"

OWNERS = [
    ("Ramesh Patel", "owner@demo.in", "9876500001", "Bhopal"),
    ("Sunita Verma", "owner2@demo.in", "9876500002", "Indore"),
    ("Gurpreet Singh", "owner3@demo.in", "9876500003", "Ludhiana"),
]
FARMERS = [
    dict(name="Mohan Yadav", email="farmer@demo.in", phone="9876500011", exp=12, crops=["soybean", "wheat", "gram"],
         state="Madhya Pradesh", district="Sehore", lat=23.10, lng=76.90, dist=60, irr=False, rent=15000, share=75,
         soil=["black"], amin=3, amax=15),
    dict(name="Rakesh Jat", email="farmer2@demo.in", phone="9876500012", exp=6, crops=["wheat", "rice"],
         state="Punjab", district="Ludhiana", lat=30.90, lng=75.85, dist=40, irr=True, rent=40000, share=67,
         soil=["alluvial"], amin=5, amax=20),
]
# (owner index, title, state, district, village, lat, lng, acres, soil, irrigation, rent, share, soil card)
LANDS = [
    (0, "Black soil farm near Sehore", "Madhya Pradesh", "Sehore", "Bilkisganj", 23.20, 77.08, 6, "black", "borewell",
     16000, 75, dict(ph=7.6, nitrogen=240, phosphorus=14, potassium=320, organic_carbon=0.45, source="SOIL_HEALTH_CARD")),
    (0, "Rainfed plot, Ashta", "Madhya Pradesh", "Sehore", "Ashta", 23.02, 76.72, 4, "black", "none",
     9000, 67, dict(ph=7.8, nitrogen=210, phosphorus=9, potassium=290, organic_carbon=0.38, source="SOIL_HEALTH_CARD")),
    (1, "Canal-irrigated land, Raisen", "Madhya Pradesh", "Raisen", "Obaidullaganj", 23.00, 77.58, 10, "black", "canal",
     18000, 60, dict(ph=7.4, nitrogen=280, phosphorus=18, potassium=300, organic_carbon=0.55, source="LAB")),
    (1, "Vidisha wheat field", "Madhya Pradesh", "Vidisha", "Gyaraspur", 23.66, 78.11, 8, "black", "borewell",
     17000, 67, dict(ph=7.9, nitrogen=230, phosphorus=12, potassium=310, organic_carbon=0.5, source="SOIL_HEALTH_CARD")),
    (2, "Irrigated farm, Ludhiana", "Punjab", "Ludhiana", "Khanna", 30.70, 76.22, 12, "alluvial", "canal",
     45000, 60, dict(ph=7.9, nitrogen=260, phosphorus=22, potassium=180, organic_carbon=0.42, source="SOIL_HEALTH_CARD")),
    (2, "Tubewell land, Ludhiana", "Punjab", "Ludhiana", "Jagraon", 30.79, 75.47, 7, "loamy", "borewell",
     42000, 67, None),
    (1, "Soybean land, Latur", "Maharashtra", "Latur", "Ausa", 18.25, 76.50, 5, "black", "none",
     12000, 75, dict(ph=8.0, nitrogen=190, phosphorus=11, potassium=350, organic_carbon=0.48, source="SOIL_HEALTH_CARD")),
]


def seed(db: Session):
    if not db.scalars(select(User).where(User.email == settings.ADMIN_EMAIL)).first():
        db.add(User(name="Platform Admin", email=settings.ADMIN_EMAIL, role="ADMIN",
                    password_hash=hash_password(settings.ADMIN_PASSWORD)))
    if not settings.SEED_DEMO_DATA or db.scalars(select(User).where(User.email == "owner@demo.in")).first():
        db.commit()
        return
    owners = []
    for name, email, phone, city in OWNERS:
        u = User(name=name, email=email, phone=phone, role="LANDOWNER", password_hash=hash_password(DEMO_PASSWORD))
        u.owner_profile = LandownerProfile(city=city)
        db.add(u)
        owners.append(u)
    for f in FARMERS:
        u = User(name=f["name"], email=f["email"], phone=f["phone"], role="FARMER",
                 password_hash=hash_password(DEMO_PASSWORD))
        u.farmer_profile = FarmerProfile(experience_years=f["exp"], preferred_crops=f["crops"], soil_preference=f["soil"],
                                         preferred_state=f["state"], preferred_district=f["district"], lat=f["lat"],
                                         lng=f["lng"], max_distance_km=f["dist"], irrigation_required=f["irr"],
                                         budget_max_rent_per_acre=f["rent"], preferred_farmer_share=f["share"],
                                         desired_area_min=f["amin"], desired_area_max=f["amax"])
        db.add(u)
    db.flush()
    for o, title, state, district, village, lat, lng, acres, soil, irr, rent, share, card in LANDS:
        land = Land(owner_id=owners[o].id, title=title, state=state, district=district, village=village, lat=lat, lng=lng,
                    area_acres=acres, soil_type=soil, irrigation=irr, expected_rent_per_acre_year=rent,
                    preferred_farmer_share=share, lease_type="either",
                    description=f"{acres} acres of {soil} soil with {irr} irrigation in {village}, {district}.")
        if card:
            land.soil = SoilProfile(**card)
        db.add(land)
    db.commit()
