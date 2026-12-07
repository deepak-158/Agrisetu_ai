"""
Standalone AI-engine API (for testing the ML without the full backend).

    cd ml
    uvicorn api:app --reload --port 8001      ->  http://localhost:8001/docs
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from agrisetu_ml.api_router import router  # noqa: E402

app = FastAPI(title="AgriSetu AI - Farm Intelligence Engine", version="2.0",
              description="Crop recommendation, yield prediction (real district data), fertiliser, cost, profit "
                          "and owner-farmer sharing. Try POST /api/farm-plan.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
