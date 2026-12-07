# AgriSetu AI 🌱
**Smart agricultural land leasing & farm intelligence platform**

AgriSetu AI connects landowners who cannot farm their land with farmers who need land, and adds an AI engine that tells both sides **what to grow, how much it will produce, which fertiliser to use, what it will cost and earn, and how to split the income fairly – including who provides what.**

| Layer | What | Tech |
|---|---|---|
| 🌱 Agricultural intelligence | crop recommendation, yield prediction on real govt. data, fertiliser plan | Python, scikit-learn, XGBoost |
| 💰 Economic intelligence | cost (CACP A2+FL), revenue (MSP 2026-27), profit, sharing scenarios, settlement | deterministic engine |
| 🌐 Platform | marketplace, AI land matching, lease agreements (PDF), weather alerts, dashboards, admin | FastAPI, PostgreSQL, React Native (Expo), Docker |

## Repository
```
ml/        AI engine – real datasets, training, models, reports, 4 notebooks, tests   → ml/README.md
backend/   FastAPI API (auth, lands, leasing, agreements, weather, admin) + AI routes → backend/README.md
mobile/    React Native / Expo app for farmers, landowners, admins                 → mobile/README.md
database/  schema.sql (PostgreSQL, generated from the models) + seed.sql
docs/      TEST_REPORT.md · real_world_validation.md · architecture.md · methodology.md · api.md · openapi.json
docker-compose.yml   PostgreSQL + backend
```

## Quick start
```bash
# 1. backend (+ AI engine)
cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
#    → http://localhost:8000/docs

# 2. app
cd mobile && npm install && cp .env.example .env && npx expo start      # press w for web
```
Demo logins: `farmer@demo.in` / `owner@demo.in` (password `Demo@1234`), `admin@agrisetu.in` / `Admin@12345`.

Only the AI engine: `cd ml && pip install -r requirements.txt && python demo.py`.

## What was verified
| Part | Check |
|---|---|
| ML | 292 tests (+5 slow: retraining, back-tests, all-India sweep of 3,430 district-season plans) incl. property-based and wrong-type fuzzing; every MSP crop's default price checked against Sep 2026 mandi data; back-test on recorded 2016-19 yields (11.7 % error) and held-out 2019 (9.3 %); every normal/reference value audited against published data |
| Backend | 92 tests (security, IDOR, state machines, validation, weather, PDF, schema) – pass on SQLite **and** PostgreSQL 16; 94 % coverage |
| App | TypeScript + ESLint clean; web build; 95-check browser e2e across all screens of all 3 roles, 0 JS errors |
| One command | `./run_all_tests.sh [--slow] [--postgres URL]` – full report in `docs/TEST_REPORT.md` |
| Not tested here | Docker image build (Docker Hub blocked in the build environment), live Google Maps / Open-Meteo calls, native device builds |

## Honest limitations
See `ml/README.md` → *Known limitations* and `docs/methodology.md` §9. Estimates are for planning, not guarantees; generated agreements are drafts, not registered legal contracts.
