"""AgriSetu AI - backend entry point.   uvicorn app.main:app --reload"""
import os
import sys
from contextlib import asynccontextmanager

# make the ML engine importable when running from the repo (Docker sets PYTHONPATH instead)
_ML_SRC = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ml", "src"))
if os.path.isdir(_ML_SRC) and _ML_SRC not in sys.path:
    sys.path.insert(0, _ML_SRC)

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from agrisetu_ml.api_router import router as ai_router  # noqa: E402

from .config import settings  # noqa: E402
from .db import Base, SessionLocal, engine  # noqa: E402
from .routers import auth, lands, leasing, misc, profiles  # noqa: E402
from .seed import seed  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)       # use database/schema.sql (or Alembic) for managed production DBs
    with SessionLocal() as db:
        seed(db)
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    yield


app = FastAPI(title="AgriSetu AI API", version="2.0", lifespan=lifespan,
              description="Smart agricultural land leasing & farm intelligence platform. "
                          "Login with /api/auth/login, then use the Authorize button (Bearer token).")
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

for r in (auth.router, profiles.router, lands.router, leasing.router, misc.router, misc.admin, ai_router):
    app.include_router(r)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "app": settings.APP_NAME}
