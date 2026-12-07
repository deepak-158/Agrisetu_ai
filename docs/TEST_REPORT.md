# AgriSetu AI – Test report

Run everything: `./run_all_tests.sh [--slow] [--postgres URL]` (repo root). Date of this run: 27 Sep 2026.

## 1. Summary

| Layer | What is tested | Result |
|---|---|---|
| AI engine – fast suite | 292 tests (9 files) incl. ~1,300 random valid cases + ~520 random **wrong-type** cases (hypothesis) | **292 / 292 pass** (91 s) |
| AI engine – slow pipeline | retrain both models from raw data, re-run back-tests, reference audit and the **all-India sweep** (3,430 plans) | **5 / 5 pass** (9 min) |
| Backend on SQLite | 92 tests (4 files) incl. 300 random settlements | **92 / 92 pass** |
| Backend on PostgreSQL 16 | the same 92 tests on a real PostgreSQL server | **92 / 92 pass** |
| Mobile app – static | TypeScript strict type-check, ESLint (expo config), web production build | **clean / clean / builds** |
| End-to-end (browser) | 95 checks: every screen of all 3 roles, full leasing flow through the UI, Hindi, 3 screen sizes | **95 / 95 pass, 0 JS errors, 0 HTTP 5xx** |
| Coverage | runtime AI engine code / backend | **94.1 % / 94 %** |

Not tested in this environment: Docker image build (Docker Hub blocked), live Open-Meteo and Google Maps calls (network blocked – weather is tested with recorded forecasts and an outage simulation), native Android/iOS builds.

## 2. What each suite covers

**AI engine (`ml/tests`)**
- *Data integrity (24):* raw files complete; cleaning rules; unit conversions (paddy/kapas/cane); no future leakage in history features (checked row by row); IMD district-normal matching incl. renamed / truncated / newly created districts – covers **99.8 %** of cropped area; temperature normals from IMD.
- *Models (34):* artefacts load; crop-model accuracy; yield model beats both naive baselines; long-horizon model better after bad years; real-world back-test ≤ 15 % error; trend factor validated on held-out 2019 yields; deterministic predictions; ordered P10 ≤ mean ≤ P90 for all 21 crops; horizon switch; drought lowers yield; anomaly measured against the district normal; extreme rain capped.
- *Properties (9 × 120-150 random cases):* fertiliser monotonic in soil N and linear in area, nutrient balance; profit = revenue − cost; break-even price reproduces cost; cost overrides used verbatim; money conserved in every sharing scenario and mode; templates ordered; suitability bounded; irrigation never hurts; whole farm plan never crashes and stays internally consistent for random states/seasons/soils/inputs.
- *Type-confusion fuzzing (39, new):* every input field fed random junk – text, bytes, bool, NaN/±inf, 10^15, nested lists/dicts, unknown keys – one field and several at once, direct calls and over HTTP. Contract: a plan or a clean `FarmPlanError` (HTTP 422), never another exception or a 500. Plus 28 named cases that crashed before, non-object input, bool ≠ number, lenient-but-unambiguous forms (" Kharif ", "5", "Soybean"), caller's dict not mutated.
- *Reference audit (83):* every MSP crop has exactly one dated, sourced price decision (discount or reason for full MSP); each discount recomputes from the cited mandi price ÷ cited MSP; jowar discounted, cotton at MSP, user price wins; MSP (19 crops) and A2+FL cost vs PIB; fertiliser prices and nutrient contents vs IFFCO; soybean vs SOPA 2024 (MP and India); mustard vs SEA 2025-26; rent defaults vs published ranges; default rainfall = district normal; no false drought warning at normal rain; temperature warning uses the IMD normal.
- *Validation & API (59):* 26 kinds of bad values rejected, required fields, case/whitespace tolerance, boundaries, unknown district fallback, performance (< 2 s per plan), every endpoint 200 / 422, no 500 on garbage.
- *All-India sweep (5 + 1 slow):* 60 random district-seasons per run - no errors, yields inside the plausible range, ML change within ±30 %, plausible profits, main crops mostly profitable; the slow test runs every district and season.
- *Engine regression (39):* the Sehore and Purnia user cases, disaster-year robustness, established-crop top pick, loss-case message, mandi-adjusted price, 8 type-confusion regressions, and the original end-to-end checks.

**Backend (`backend/tests`)**
- *Security (23):* forged tokens (alg=none, swapped payload, wrong secret, expired, garbage); deactivated user's token; role taken from the database, not the token; password rules and no hash leakage; no admin self-registration; case-insensitive email; identical login errors; change password; role guards on 12 protected routes; IDOR on lands, requests, agreements, PDFs, expenses, settlements, notifications; location/contact privacy before and after acceptance; upload hardening (type, SVG, size, path traversal); injection strings inert.
- *Business rules (13 incl. 300 random settlements):* one land – one farmer per season; request and agreement state machines; terminate frees land; only own expenses; delete keeps history; hidden land not public; template vs custom split; recommendations ranked and explained; settlement always pays out exactly the revenue.
- *Validation & misc (47):* land / request / expense / profile validation; pagination without duplicates; distance sort; multi-value filters; land farm plan uses listing + soil card + IMD temperature; weather alert thresholds at exact boundaries; cache expiry; weather outage → 503; agreement PDF text; admin moderation; notifications; no 500 on malformed bodies; `schema.sql` in sync with the models.
- *Original end-to-end (9).*

**End-to-end (`mobile/e2e/app.e2e.py`)** – logged-out guard, login errors, registration; farmer: dashboard, search + map, AI planner → plan (split & mode switching), land detail, send request, deals, profile save, Hindi toggle, complaint; owner: dashboard, list land, requests, accept, sign; farmer signs, adds expense, settlement preview; owner agreements, profile, notifications; admin: dashboard, users, lands, resolve complaint, 4 log tabs; role isolation; layouts at 360 / 768 / 1280 px with no horizontal scrolling.

## 3. Bugs found by these tests and fixed

| # | Found by | Problem | Fix |
|---|---|---|---|
| 1 | Reference audit | **Rainfall "normal" was a state average** (mean of IMD sub-divisions). For 47 % of districts it was > 20 % off the district's own normal (Latur 752 mm vs 1,303 mm used; Mandya 285 vs 1,445; Jaisalmer 158 vs 418). A normal monsoon in Latur looked like a 46 % drought to the model. | IMD district normals added (641 districts, 99.8 % of cropped area matched). Plot rainfall → anomaly vs the district normal → applied to the state scale the model was trained on. Defaults and warnings use the district normal. |
| 2 | Reference audit | Seasonal temperature normals were hand-typed; zaid was up to 4.5 °C too hot (Punjab 32 vs 27.5 °C). | Replaced by IMD 1991-2020 station normals for 19 states; warning when a user's value is > 5 °C off. |
| 3 | Reference audit | Punjab land rent assumed ₹15-16k/acre; published ₹45-65k. Rent decides the fair split. | Punjab ₹55k (Tribune 2023); other defaults labelled as assumptions with the published range, and a warning asks for the local rent. |
| 4 | Business-rule probe | **Same land could be leased to two farmers for the same season** (both agreements ACTIVE). | Accepting one request auto-declines the others for that season (with notification); new requests and second activations are blocked. |
| 5 | Business-rule probe | A party could record an expense "paid by" the other party (e.g. farmer claims owner paid ₹50,000), distorting the settlement. | Each party can record only what it paid (403 otherwise). |
| 6 | Validation tests | The planner accepted negative rainfall, pH 14, humidity 150 %, negative N/P/K, negative prices and rent. | Physical ranges enforced for every numeric input (clear 422 messages). |
| 7 | Security tests | Land search treated `%` / `_` as wildcards (`state=%` returned every land). Not an injection – but wrong results. | Exact, case-insensitive match. |
| 8 | Property tests | Production rounded to 0.1 q: a 0.125-acre plot showed 0.1 q instead of 0.05 q (100 % off). | Rounded to 0.01 q. |
| 9 | Type-confusion fuzzing | **7 input fields crashed on the wrong type** instead of giving a clean error: `farmer_share="abc"` (ValueError), `state=123` / `district=7` (AttributeError), `crop=["soybean"]` (TypeError), `market_prices=[4500]`, `cost_overrides_per_acre=5000`, `custom_owner_pays=0.5` (AttributeError). Also `land_size_acres=True` was silently read as 1 acre, and misspelt keys (`{"seed": 1000}`, `{"soyabean": 4500}`) were silently ignored. | One strict validator per kind (number / text / enum / {name: number}); bool, NaN, inf rejected; unknown keys named in the error. |
| 11 | User test (Purnia, Bihar, kharif maize) | **Kharif maize predicted 39 q/ha; Bihar's recorded kharif maize is 21-26 q/ha.** The post-2015 trend factor was per state × crop over all seasons; Bihar's rabi maize boomed (≈38 → 74 q/ha) while kharif fell (≈26 → 22), so kharif got +33 %. | Trend factor per season wherever a crop is grown in several seasons (< 80 % of its area in one season). Purnia kharif maize now 25 q/ha. Held-out 2019 check: 12.4 % → 11.5 % median error. |
| 12 | User test (Purnia) | Kharif **sunflower** offered as a local crop with a ₹1.9 lakh profit - Purnia's kharif sunflower records end in 2005 (rabi only since 2006). | Crop-seasons with no record in the 5 years before the district's latest data no longer count as "grown here" (1,828 of 10,463 series, 6 % of area). Purnia kharif now recommends paddy - what the district actually grows. |
| 13 | All-India sweep | **'Winter' rice (aman/aghani paddy, 73-80 % of rice area in Assam, Bihar, Odisha, West Bengal) treated as rabi** - and rice is kharif-only, so it was dropped: eastern India's kharif paddy came from the small low-yield 'Autumn' crop. | Relabelled kharif in district and state data (+1,600 records); model retrained. |
| 14 | All-India sweep | Spring sugarcane (330 days) judged on Mar-May rain only: suitability 28 with canal water, plot yield halved; arhar/cotton lost their Oct-Nov rain. | Crops > 150 days get the normal rain (IMD district monthly normals) and irrigation of their whole life. |
| 15 | All-India sweep | Unit errors (Chhattisgarh sugarcane 2-3 t/ha). | Series with impossible median yields removed (sugarcane < 20 t/ha, potato < 5 t/ha). |
| 16 | All-India sweep | Odisha/Bihar kharif paddy ~37 % above the 2016-20 record: the trend ratio's window (2009-14) ≠ the model's base (2011-15 median) and the model already carries part of the slope. | Post-2015 factor calibrated against the model's own state forecast (recorded 2016-20 ÷ model, ≥ 20,000 ha, clipped 0.6-1.6). Held-out 2019: 11.6 % → **9.3 %**. |
| 17 | All-India sweep | Normal-year model extrapolating steep 2010-14 rises (Coimbatore maize +60 %). | Change vs the 5-record median limited to ±30 % (long-horizon median error unchanged). |
| 18 | All-India sweep | Yields above anything ever recorded. | Cap: district 99.5th percentile, raised to 1.15 × the best 2016-20 state record. |
| 19 | All-India sweep | One all-India cost per hectare: 31 % of districts' main crops looked loss-making, high-yield districts implausibly profitable. | Non-fertiliser costs scale with (yield / all-India yield)^0.5 (CACP state costs); loss-making main crops → 7 %. |
| 10 | Price audit | **Jowar defaulted to the full MSP** (₹4,023) though mandis pay ~₹3,700 – the 2023 evidence (above the old MSP) was out of date after a big MSP rise. Checking all crops found the same for tur, urad, groundnut, sunflower, gram, masoor, and 2023 discounts that no longer matched (soybean, maize, bajra, ragi, moong). | Every MSP crop re-checked against Sep 2026 mandi data (Apr 2026 harvest data for rabi crops); new audit test forces a dated source for every crop – see §4. |

Earlier rounds (see `real_world_validation.md`) had already fixed the disaster-year anchoring, double-counted drought on irrigated plots, rare crops topping the list, whole-year area shares and the trend-factor definition.

## 3b. All-India sweep (`ml/src/agrisetu_ml/sweep_audit.py`)
Every district × season in the data, irrigated and rain-fed: **3,430 farm plans, 13,446 crop evaluations, 0 errors**. Each output is checked against the recorded 2016-20 state yield, the district's own history, the plausible yield range, profit plausibility and whether the district's main crop pays. Findings 13-19 above came from it. Remaining flags (reviewed): R1 365, P2 109, P1 27, Y3 17, Y1 1 - mostly crops that really earn little on paper (Odisha mustard, western-Rajasthan bajra, hill maize) and districts far above their state average (the state-level post-2015 factor is applied to every district alike - documented limitation). Full lists: `ml/reports/sweep_flags.csv`, `sweep_results.csv.gz`.

## 4. "Normal" values vs real values – final state

| Value | System now | Real / published | Status |
|---|---|---|---|
| MSP 2026-27 (19 crops) | exact | PIB 13 May 2026 / 1 Oct 2025 / FRP | ✅ equal |
| A2+FL cost (19 crops) | exact (rabi derived from official margins) | PIB | ✅ equal |
| Urea / DAP / MOP | ₹266.50 / ₹1,350 / ₹1,700 per bag | IFFCO Jan 2025 / farmer.in Jun 2026 | ✅ equal |
| Rainfall normal (Sehore kharif) | 1,068 mm (IMD district) | IMD district normal | ✅ (was 941 mm) |
| Temperature normal (Punjab zaid) | 27.5 °C | IMD 1991-2020 Ludhiana | ✅ (was 32 °C) |
| Soybean yield, MP | 10.67 q/ha | SOPA 2024: 10.65 | ✅ +0.2 % |
| Soybean yield, India | 11.15 q/ha | SOPA 2024: 10.63 | ✅ +4.9 % |
| Mustard yield, India | 14.76 q/ha | SEA 2025-26: 12.71 | ⚠️ +16 % – Rajasthan (largest producer) has no post-2015 record in the data, so it gets the national trend factor |
| State yields 2016-19 (60 pairs) | median error 11.7 % | recorded state yields | ✅ |
| Held-out 2019 yields (181 state-crop-season) | median error 9.3 %, bias -2.7 % | recorded | ✅ (14.0 % without a factor) |
| Default selling price (all 19 MSP crops) | MSP × realisation, see table below | Agmarknet mandi rates, Sep 2026 | ✅ each factor = cited price ÷ MSP (test-enforced); user price always wins |
| Rent (non-Punjab, irrigated) | ₹15-18k | range ₹30-80k in high-rent regions; no state survey found | ⚠️ assumption, flagged in every plan |

### Default price = MSP × mandi realisation (checked Sep 2026)

| Crop | Factor | Evidence (mandi price vs MSP) |
|---|---|---|
| Jowar | **0.92** | ₹3,705 median of 26 mandis vs ₹4,023 (25 Sep 2026); Maharashtra ₹3,195 (0.79) |
| Soybean | 0.82 (was 0.77) | Indore APMC ₹4,700 vs ₹5,708 (24 Sep 2026) |
| Maize | 0.80 (was 0.93) | ₹1,940, 69 mandis vs ₹2,410 |
| Bajra | 0.72 (was 0.88) | ₹2,100, 32 mandis vs ₹2,900 |
| Ragi | 0.63 (was 0.83) | ₹3,092 vs ₹4,886 (Crop Weather Watch Group, Apr 2026) |
| Tur/arhar | 0.85 (was 1.0) | ₹7,168, 40 mandis vs ₹8,450 |
| Urad | 0.87 (was 1.0) | ₹7,100, 33 mandis vs ₹8,200 |
| Moong | 0.85 (was 0.91) | ₹7,435 vs ₹8,780 |
| Groundnut | 0.95 (was 1.0) | ₹7,112, 35 mandis vs ₹7,517 |
| Sunflower | 0.87 (was 1.0) | ₹7,264 vs ₹8,343 |
| Gram | 0.85 (was 1.0) | ₹5,000 vs ₹5,875 at the Apr 2026 harvest |
| Masoor | 0.87 (was 1.0) | ₹6,100 (UP) / ₹6,120 (Damoh) vs ₹7,000, Feb 2026 |
| Cotton, mustard, sesamum, barley | 1.0 | trading above MSP (₹8,785 / 7,000 / 11,954 / 2,235); CCI buys cotton at MSP |
| Paddy, wheat | 1.0 | open-ended government procurement at MSP (PIB, Oct 2025); open-market wheat was ₹2,000-2,100 at the 2026 harvest where procurement is weak – enter the local price there |
| Sugarcane | 1.0 | FRP legally binding on mills |

Kharif figures are late-September (pre-harvest) snapshots; harvest-time prices are usually lower, so these defaults are not pessimistic. Known limitation: one national factor per crop (state-wise factors would need Agmarknet history, blocked in this environment).

Full machine-readable audit: `ml/reports/reference_audit.json` (`cd ml/src && python -m agrisetu_ml.audit_reference`).

## 5. Sources
- IMD district rainfall normals (data.gov.in, via github.com/syedrabiyathul/India_Rainfall_Dashboard)
- IMD 1991-2020 station temperature normals (Wikipedia climate tables citing IMD) – `ml/datasets/reference/imd_station_temperature_normals.csv`
- PIB MSP releases; PIB MSP backgrounder (10 Oct 2025); IFFCO price list (Jan 2025); farmer.in fertiliser prices (Jun 2026)
- Mandi prices (Agmarknet feed): farmer.in/mandi-bhav (jowar, maize, bajra, arhar, urad, moong, groundnut, sunflower, cotton, mustard, barley), CommodityOnline (Indore soybean, masoor), kisandeals (Maharashtra jowar, sesamum); Down To Earth, 24 Apr 2026 (Crop Weather Watch Group)
- SOPA 2024 (Business Standard, Oct 2024); SEA 2025-26 (Outlook Business)
- Tribune (Jul 2023) Punjab lease rents; Swasya (2025) lease-rent ranges
