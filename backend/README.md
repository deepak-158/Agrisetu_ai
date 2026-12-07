# AgriSetu AI – Backend (FastAPI)

## Run locally (no Docker)
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload          # http://localhost:8000/docs
```
Uses SQLite (`agrisetu.db`) by default and seeds demo data (admin, 3 owners, 2 farmers, 7 lands in MP, Punjab, Maharashtra). The AI engine is imported from `../ml/src`.

Use PostgreSQL: `export DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/agrisetu`.

## Run with Docker (backend + PostgreSQL)
```bash
cp .env.example .env    # from the repo root; change the secrets
docker compose up --build
```

## Tests
```bash
python -m pytest -q                                   # SQLite
TEST_DATABASE_URL=postgresql+psycopg2://... python -m pytest -q   # PostgreSQL (empty DB)
```
92 tests in 4 files – security (forged/expired tokens, role guards, IDOR, uploads, injection), business rules (one farmer per land-season, state machines, own-expenses only, 300 random settlements), validation, weather thresholds, PDF content, admin, schema sync. Same suite passes on PostgreSQL. Details: `../docs/TEST_REPORT.md`.

## Layout
```
app/main.py        app, routers, startup (create tables + seed)
app/models.py      14 tables          app/schemas.py   validation
app/security.py    bcrypt, JWT, roles, audit, notifications
app/routers/       auth, profiles, lands, leasing, misc (weather, notifications, complaints, dashboard, admin)
app/services/      plans, land_match, settlement, agreement_pdf, weather, climate, geo
scripts/export_schema.py   regenerates ../database/schema.sql
```
Full endpoint list: `../docs/api.md`.
