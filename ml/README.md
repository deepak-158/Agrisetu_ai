# AgriSetu AI – Farm Intelligence Engine (ML) 🌱

Input: land size, location (state/district), season, soil (type, pH, N/P/K from Soil Health Card, organic carbon), weather (temperature, humidity, rainfall) and water (irrigation).
Output: **recommended crop + confidence**, **expected production**, **fertiliser (Urea/DAP/MOP, bags, schedule)**, **cost, revenue, profit**, **owner:farmer split scenarios (40/50/60/67/75 % farmer) with who-provides-what**, in two settlement modes, plus explanations and warnings. Every number is tagged `USER_INPUT / MODEL_PREDICTION / CALCULATED / EXTERNAL_DATA / ASSUMPTION`.

Everything is trained and evaluated on **real public data** – see [`datasets/DATASETS.md`](datasets/DATASETS.md).

## Quick test (5 minutes)

```bash
cd ml
pip install -r requirements.txt
python demo.py                          # 3 sample farms, readable report
python -m pytest -q                     # 292 tests incl. ~1,800 random cases (valid + wrong-type) (see ../docs/TEST_REPORT.md)
python -m pytest -q -m slow -o addopts=""   # retrain both models + back-tests + audit (~4 min)
uvicorn api:app --port 8001             # open http://localhost:8001/docs  → try POST /api/farm-plan
```
Your own farm from the terminal:
```bash
python demo.py --state "Madhya Pradesh" --district Sehore --season rabi --acres 5 --soil black \
  --irrigation borewell --temp 19 --rain 40 --ph 7.6 --n 240 --p 14 --k 320 --share 75
```
The trained models are included (`models/`), so no training is needed. To retrain from the raw data:
```bash
cd src
python -m agrisetu_ml.train_crop_model     # ~1 min
python -m agrisetu_ml.train_yield_model    # ~3 min
cd ../notebooks && python _build_notebooks.py   # re-executes the 4 notebooks
```

## Pipeline

```
FARM INPUT
  │  state, district, season, acres, soil, pH, N/P/K, temperature, humidity, rainfall, irrigation
  ▼
1 CANDIDATE CROPS   crops actually grown in this district & season (govt. records), season-appropriate
2 SUITABILITY       ICAR/SAU agronomic ranges → score 0-100 + limiting factors (rule-based, explainable)
3 YIELD  (ML)       HistGradientBoosting on 1.07 lakh real district-year records → district yield
                    × post-2015 factor (calibrated to recorded 2016-20 state yields) × plot adjustment (from suitability)
4 FERTILISER        ICAR dose adjusted by Soil Health Card class → Urea / DAP / MOP, bags, schedule
5 COST              official CACP A2+FL cost (PIB 2026-27) split into heads; fertiliser from step 4
6 REVENUE / PROFIT  production × expected price (MSP/FRP 2026-27 × sourced mandi realisation, or your
                    price); bad-year = P10 yield + price fall; break-even price & yield
7 RANKING           0.5 × profit + 0.5 × bad-year profit, per 120 days of land use; top pick must be
                    established locally (≥5 % of area), rarer profitable crops shown as opportunities
8 SHARING           5 templates × 2 modes (produce share / cost-adjusted profit share); fair split recommended
  ▼
FINAL FARM PLAN (JSON)      + Model 1 (Kaggle crop classifier) shown as a second opinion
```

**What is ML and what is not** – ML predicts the agricultural quantities (crop class, yield). Money is never predicted by ML: cost, revenue, profit and shares are transparent calculations from official prices/costs.

## Model results (real data, honest)

### Model 1 – Crop recommendation (Kaggle dataset, 2,200 rows, 22 crops)
Stratified 5-fold CV on 80 %, final test on untouched 20 %.

| Variant | Best algorithm (of 7) | Test accuracy | Macro F1 |
|---|---|---|---|
| Full (N, P, K, temp, humidity, pH, rainfall) | Naive Bayes | 99.5 % | 0.995 |
| Climate only (no N/P/K) | Random Forest | 96.1 % | 0.961 |

⚠️ This dataset is curated and nearly separable (perfectly balanced, undocumented N/P/K units). Naive Bayes winning suggests features were generated independently per class. **The 99 % does not transfer to real farms**, so the farm plan does not rank crops with it.

### Model 2 – Yield (data.gov.in district data + IMD rainfall)
108,437 district-crop-season-year records, 644 districts, 33 states, 21 crops. **Time-based split:** train 1998-2010, validation 2011-12, **test 2013-15** (never seen). History features use only earlier years (unit-tested for leakage).

| Model (test 2013-15) | Median abs % error | Within ±20 % | RMSE (log) | R² (log) | MAE q/ha |
|---|---|---|---|---|---|
| Naive: same as last year | 15.2 % | 58.0 % | 0.3924 | 0.9122 | 8.9 |
| Naive: 3-year average | 15.1 % | 58.9 % | 0.3678 | 0.9229 | 8.79 |
| Ridge regression | 16.7 % | 57.6 % | 0.3532 | 0.9289 | 9.31 |
| Random Forest | 15.8 % | 58.9 % | 0.3568 | 0.9274 | 10.02 |
| **HistGradientBoosting (selected)** | 15.1 % | 59.6 % | 0.3559 | 0.9278 | 8.96 |
| XGBoost | 15.2 % | 59.4 % | 0.356 | 0.9277 | 9.4 |

**Deployment model – forecasting years after the data ends.** District data ends in 2015, so a 2026 plan must not anchor on one old season (e.g. Sehore's 2013 soybean failure). A *normal-year model* (median of the last 5 records) is used when the season is ≥ 3 years after the last record:

| Long-horizon test (history ≤ 2008 → forecast 2013-15) | Median abs % error | Within ±20 % |
|---|---|---|
| Naive: last record | 22.5 % | 45.5 % |
| Naive: median of last 5 | 22.1 % | 46.0 % |
| Next-season model | 20.6 % | 48.9 % |
| **Normal-year model (deployed)** | **20.4 %** | **49.2 %** |
| …only where the last record was a bad year: next-season / normal-year | 37.8 % / **33.9 %** | 26.0 % / **28.4 %** |

**Real-world back-test** (history ≤ 2015 → recorded 2016-19 state yields, 60 largest state-crop pairs): median error **11.7 %**, **72 %** within ±20 %. MP soybean state estimate 10.67 q/ha vs SOPA 2024 **10.65 q/ha**. **All-India sweep**: every district × season (3,430 plans) checked against recorded data - `python -m agrisetu_ml.sweep_audit`. Details: [`../docs/real_world_validation.md`](../docs/real_world_validation.md).

Honest reading: for next-season forecasts the model ties the 3-year-average baseline on median error and is better on RMSE/R² – yearly yield noise is large. Its value is in deployment-style forecasts years ahead, especially after a bad year. State-level rainfall adds almost nothing (too coarse). The P10–P90 band covers 76 % of test outcomes (target 80 %). Sanity checks against known yields: Punjab wheat ≈ 50 q/ha, MP wheat ≈ 32 q/ha, Punjab paddy ≈ 62 q/ha, UP sugarcane ≈ 84 t/ha.

Charts: `reports/*.png`. Full numbers: `reports/*_report.json`. Walk-through: `notebooks/01…04`.

## API (also mounted in the main backend)

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/farm-plan` | full pipeline (main endpoint) |
| POST | `/api/predict/crop` | Model 1 (Kaggle-format inputs) |
| POST | `/api/predict/yield` | Model 2 for a crop + state/district |
| POST | `/api/predict/fertilizer` | fertiliser plan |
| POST | `/api/calculate/cost` · `/profit` · `/share` | economic engine pieces |
| GET | `/api/meta/states` · `/districts?state=` · `/crops` · `/sharing-templates` · `/model-reports` | lookups |

Example `POST /api/farm-plan`:
```json
{ "state": "Madhya Pradesh", "district": "Sehore", "season": "rabi", "land_size_acres": 5,
  "soil_type": "black", "irrigation": "borewell", "temperature": 19, "humidity": 55, "rainfall_mm": 40,
  "ph": 7.6, "nitrogen": 240, "phosphorus": 14, "potassium": 320, "organic_carbon": 0.45, "farmer_share": 75 }
```
Optional: `crop` (force a crop), `market_price` / `market_prices`, `cost_overrides_per_acre`, `custom_owner_pays` (your own responsibility split), `land_rent_per_acre_year`.

## Sharing engine

| Farmer : Owner | Owner provides | Farmer provides |
|---|---|---|
| 40 : 60 | Land, seeds, fertiliser, pesticides, irrigation, machinery, other | Labour |
| 50 : 50 (Adhiya) | Land, irrigation, 50 % of seeds/fertiliser/pesticides/other | Labour, machinery, other 50 % |
| 60 : 40 | Land, irrigation, 50 % fertiliser | Labour, machinery, seeds, pesticides, 50 % fertiliser |
| 67 : 33 (Tihai) | Land, irrigation | Everything else |
| 75 : 25 | Land only | Everything |

* **Produce-share mode** (traditional): gross revenue split by ratio; each side bears what it paid.
* **Profit-share mode** (cost-adjusted settlement): revenue first repays each side's expenses, then the net profit is split.
* **Recommended ratio**: the template where both sides get the most similar return on what they contribute (land at lease-rent value, labour at wage value).
* Templates are configurable, not legal rules (`sharing.py`); any ratio and a custom allocation are accepted.

## Known limitations (say these in the viva)
1. Yield history ends in 2015 (latest public district-level release); a state trend factor brings it to 2018-20 levels.
2. Costs are all-India CACP A2+FL; state costs differ (e.g. rainfed Rajasthan is cheaper). Users can override every head.
3. Default price = MSP × sourced mandi realisation (every MSP crop checked against Sep 2026 mandi data, e.g. jowar 0.92, soybean 0.82); enter your local price when you know it. Potato/onion have no MSP – their price is an assumption the user should replace.
4. Plot adjustment and suitability ranges are rule-based assumptions, not learned.
5. Not a guarantee of yield, price or profit.

## Layout
```
ml/
  datasets/raw/ (5 real datasets)   datasets/DATASETS.md
  src/agrisetu_ml/
    reference.py       crops, units, MSP/FRP, A2+FL costs, agronomy ranges, fertiliser prices (all sourced)
    datasets.py        loading, cleaning, IMD rainfall mapping, leakage-safe history features
    train_crop_model.py, train_yield_model.py
    predictors.py      model inference (+ explanations)
    agronomy.py        suitability + plot adjustment
    fertilizer.py      soil-test fertiliser plan
    economics.py       cost / revenue / profit
    sharing.py         templates, two settlement modes, fair-split recommendation
    farm_plan.py       end-to-end pipeline
    api_router.py      FastAPI endpoints
  models/ (trained)   reports/ (metrics + charts)   notebooks/ (01-04, executed)   tests/
  api.py  demo.py
```
