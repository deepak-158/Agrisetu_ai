# Methodology (for the report / viva)

## 1. Problem
Idle agricultural land with owners who cannot cultivate it, and skilled farmers without enough land. Leasing is informal, terms are unclear, and neither side can estimate what the land will earn or what is a fair split.

## 2. Objective set by the guide
Input: temperature, water, soil, land size (+ location, season). Output: profit, owner:farmer split %, fertiliser needed, expected production, and — depending on the split — what the owner provides and what the farmer provides.

## 3. Design principle
**ML predicts agriculture; deterministic, transparent logic computes money.** An ML model that "predicts profit" cannot be checked; a pipeline of explainable steps can:

```
input → candidate crops → suitability (rules) → yield (ML) → fertiliser (rules) → cost (official) → revenue (MSP)
      → profit → ranking → sharing scenarios + responsibilities → plan
```

## 4. Data (all real, public – see ml/datasets/DATASETS.md)
- data.gov.in district crop production 1997-2015 (2.46 lakh rows) → yield target
- IMD sub-division monthly rainfall 1901-2015 → seasonal rainfall & normals
- Kaggle state crop yield 1997-2020 → recent trend only (its fertiliser/pesticide columns were found to be fabricated and excluded)
- Kaggle crop recommendation (2,200 rows) → Model 1
- PIB 2026-27 MSP + CACP A2+FL cost, sugarcane FRP → economics

Data quality work: label cleaning, unit conversion (milled rice → paddy, lint bales → kapas), outlier removal, leakage-safe history features, detection of a fabricated column.

## 5. Models
**Model 1 – crop classification.** 7 algorithms, stratified 5-fold CV + 20 % hold-out. Naive Bayes 99.5 % (full), Random Forest 96.1 % (climate only). Critical analysis: curated, nearly separable dataset, so it is shown only as a second opinion.

**Model 2 – yield regression.** 108,437 district-crop-season-years. Time-based split (train 1998-2010, validate 2011-12, test 2013-15). Target = change in log-yield from the last record; features = district history, trend, state history, rainfall and anomalies. Six approaches compared, including two naive baselines. Selected HistGradientBoosting (absolute-error loss): median error 14.9 % vs 15.2-15.3 % for the baselines; R² (log) 0.93. Split-conformal P10-P90 band (76 % coverage). Permutation importance: history dominates, state rainfall adds little.

**Deployment (normal-year) model.** A 2026 plan is 11+ years after the last district record, so "change from the last season" is the wrong frame (a single disaster year such as Sehore soybean 2013 would become the base). A second model works from the median of the last 5 records and is used whenever the gap is ≥ 3 years. Long-horizon test (history ≤ 2008 → 2013-15): 20.3 % median error overall; 34.2 % vs 38.7 % where the last record was a bad year. Real-world back-test on recorded 2016-19 state yields: 11.7 % median error, 72 % within ±20 %; MP soybean 10.67 vs SOPA 2024 10.65 q/ha. Post-2015 factor calibrated to recorded 2016-20 state yields (held-out 2019: 9.3 %). See `real_world_validation.md`.

## 6. Rule-based components (explainable)
Input plausibility checks (rainfall vs IMD normal, Soil Health Card N/P/K scale) · irrigation-aware and range-capped rainfall features · expected price = MSP × sourced mandi realisation · top pick restricted to locally established crops (≥ 5 % of area) with rarer crops as "opportunities" · Agronomic suitability (ICAR ranges for temperature, water incl. residual soil moisture, pH, soil type) · plot adjustment of district yield · Soil-Health-Card-based fertiliser dose → Urea/DAP/MOP · A2+FL cost split into heads · risk-adjusted ranking per 120 days of land use with price-risk by procurement level.

## 7. Sharing engine
Templates 40/50/60/67/75 % farmer based on bataidari practice; each defines the fraction of each cost head the owner pays. Two modes: produce share and cost-adjusted profit share. Recommended ratio = the one giving both parties the most similar return on contribution (land at lease-rent value, labour at wage value). Any ratio or custom allocation is supported; templates are not presented as legal rules.

## 8. Validation
- 292 ML tests (+5 slow incl. an all-India sweep) (+4 slow retraining tests) incl. ~1,300 property-based random cases and ~520 wrong-type fuzz cases · 92 backend tests on SQLite **and PostgreSQL 16** (94 % coverage) · mobile typecheck + lint + web build + 95-check browser e2e. Every reference value (MSP, costs, fertiliser prices, rainfall and temperature normals, rents, yields) audited against published data – `TEST_REPORT.md`.
- Sanity against known yields: Punjab wheat ≈ 50 q/ha, MP wheat ≈ 32 q/ha, Punjab paddy ≈ 62 q/ha, UP sugarcane ≈ 84 t/ha.

## 9. Limitations & future work
District data ends in 2015 (trend-corrected); all-India costs; MSP ≠ mandi price; the yield model's rainfall input is state-level (plot rainfall enters as an anomaly vs the IMD district normal); non-Punjab rent defaults are assumptions; no district weather or satellite data yet. Future: Agmarknet prices, district/daily weather, NDVI from Sentinel-2, disease detection, Hindi voice assistant, IoT soil sensors, feedback loop from actual harvests recorded in the app (the settlement screen already captures them).
