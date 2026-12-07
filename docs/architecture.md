# Architecture

```
            ┌──────────────────────── Mobile app (React Native / Expo) ─────────────────────────┐
            │  Farmer tabs        Landowner tabs        Admin tabs        (Android · iOS · Web)  │
            └──────────────────────────────────┬────────────────────────────────────────────────┘
                                               │ HTTPS + JSON, JWT bearer token
┌──────────────────────────────────────────────▼────────────────────────────────────────────────┐
│ FastAPI backend (backend/app)                                                                  │
│  routers: auth · profiles · lands · leasing (requests, agreements, expenses) · misc (weather,  │
│           notifications, complaints, dashboard) · admin · AI engine (/api/farm-plan …)         │
│  services: plans (AI plan per land, cached) · land_match (AI land recommendation)              │
│            settlement · agreement_pdf (reportlab) · weather (Open-Meteo + alerts) · geo        │
│  security: bcrypt passwords · JWT · role checks · audit log · input validation (pydantic)      │
└───────┬────────────────────────────────┬────────────────────────────────┬─────────────────────┘
        │ SQLAlchemy                     │ in-process import              │ HTTPS
┌───────▼──────────┐   ┌─────────────────▼───────────────────────┐   ┌────▼───────────────┐
│ PostgreSQL 16    │   │ AI engine (ml/src/agrisetu_ml)           │   │ Open-Meteo weather  │
│ 14 tables        │   │  Model 1 crop classifier (Kaggle)        │   │ Google Maps (app)   │
│ (SQLite in dev)  │   │  Model 2 yield (HistGB, govt. data)      │   └────────────────────┘
└──────────────────┘   │  agronomy · fertiliser · economics ·    │
                       │  sharing · farm_plan pipeline            │
                       └─────────────────────────────────────────┘
```

## Data model (database/schema.sql)

users ─┬─ farmer_profiles · landowner_profiles
       ├─ lands ─┬─ soil_profiles · land_images · farm_plans
       │         └─ lease_requests ── lease_agreements ── expenses
       ├─ notifications · complaints · audit_logs
weather_records (forecast cache)

## Main flows

1. **Owner lists land** (location, soil card, irrigation, rent, preferred share). Public views show a location rounded to ~2 km and hide the village.
2. **Farmer discovers land** – filters, distance search, or **AI recommendations**: profile × land (location, area, soil, irrigation, budget, share) + AI crop suitability & profit for the land → 0-100 score with explanations.
3. **AI farm plan** for a land or any plot → crop, yield, fertiliser, cost, profit, 5 sharing scenarios × 2 settlement modes.
4. **Lease request** (season, share, settlement mode, crop) with an attached AI plan → owner notified.
5. **Owner accepts** → contact details unlocked, draft agreement created (responsibilities from the share template or a custom split) → **both parties accept digitally** → ACTIVE, land LEASED → PDF.
6. **During the season** both record expenses (head, amount, who paid).
7. **Harvest** → actual quantity × sale price → settlement computed from actual expenses (produce-share with balancing transfer, or cost-adjusted profit share) → COMPLETED, land available again.
8. **Admin** monitors stats, moderates users/lands, resolves complaints, reads the audit log.

## Security
bcrypt password hashes (never returned) · JWT (HS256, secret from env) · role-based route guards on server and app · owners can edit only their lands, parties only their agreements · contact and exact location revealed only after acceptance · upload type/size checks with server-generated filenames · all secrets via environment variables (`.env.example`) · audit log of key actions.

## Deployment (AWS)
`docker-compose.yml` runs PostgreSQL + backend locally. Production: backend image on ECS Fargate (or EC2) behind an ALB with HTTPS; RDS PostgreSQL; S3 for land photos (replace the local `UPLOAD_DIR`); Secrets Manager for `JWT_SECRET`/DB password; CloudWatch logs. The app is built with EAS; the web build (`npx expo export -p web`) can be hosted on S3 + CloudFront.

## Scale notes
Distance search uses an SQL bounding box + exact haversine; switch to PostGIS `ST_DWithin` for large datasets. AI plans are cached per land/season for 7 days. Use Alembic migrations once the schema starts changing in production.
