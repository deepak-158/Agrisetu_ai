"""Settings from environment variables (never hard-code secrets)."""
import os
import secrets


class Settings:
    APP_NAME = "AgriSetu AI"
    # PostgreSQL in docker-compose / production; SQLite fallback for local development and tests
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./agrisetu.db")
    JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(32)   # set it in production!
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",")]
    UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
    WEATHER_API_URL = os.getenv("WEATHER_API_URL", "https://api.open-meteo.com/v1/forecast")   # no key needed
    WEATHER_CACHE_MINUTES = int(os.getenv("WEATHER_CACHE_MINUTES", "60"))
    GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")     # used by the mobile app only
    SEED_DEMO_DATA = os.getenv("SEED_DEMO_DATA", "true").lower() == "true"
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@agrisetu.in")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin@12345")    # change in production


settings = Settings()
