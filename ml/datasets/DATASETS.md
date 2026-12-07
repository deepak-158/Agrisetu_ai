# Datasets – data dictionary, provenance and limitations

Every dataset used is **real and public**. Nothing is fabricated. Copies are in `raw/` (so the project runs offline); they were obtained from public GitHub mirrors of the original sources (commit hashes below) because Kaggle / data.gov.in downloads need a login.

| # | File | Original source | Licence | Rows | Period | Used for |
|---|---|---|---|---|---|---|
| 1 | `district_crop_production_1997_2015.csv` | Directorate of Economics & Statistics, Ministry of Agriculture – "District-wise, season-wise crop production statistics", published on **data.gov.in** | Government Open Data Licence – India | 246,091 | 1997–2015 | **Yield model** (target + history features) |
| 2 | `imd_subdivision_rainfall_1901_2015.csv` | **India Meteorological Department** – sub-division-wise monthly rainfall, published on data.gov.in | GODL – India | 4,116 | 1901–2015 | Seasonal rainfall features + 1961–2010 normals |
| 3 | `state_crop_yield_1997_2020.csv` | Kaggle "Crop Yield in Indian States Dataset" (A. Gupta), compiled from the same government statistics | see Kaggle dataset page | 19,689 | 1997–2020 | Only Area & Production → yield **trend 2013-15 → 2018-20** and all-India reference yields |
| 4 | `crop_recommendation.csv` | Kaggle "Crop Recommendation Dataset" (Atharva Ingle) | see Kaggle dataset page | 2,200 | – | **Crop classifier** (Model 1) |
| 6 | `imd_district_rainfall_normal.csv` | **India Meteorological Department** – district-wise rainfall normals (monthly + seasonal mm), published on data.gov.in | GODL – India | 641 | normals | Default rainfall, input checks, rainfall anomaly vs the **district** normal |
| 7 | `../reference/imd_station_temperature_normals.csv` | IMD 1991-2020 station normals (one representative station per state), as tabulated on Wikipedia climate tables citing IMD | – | 19 | 1991-2020 | Seasonal temperature normals |
| 5 | `crop_npk_requirement.csv` | Harvestify project (Gladiator07) | GPL-3.0 | 1,843 | – | Reference only (not used by the models) |

Mirrors: `github.com/Gladiator07/Harvestify` @ `aac427c` (files 1, 4, 5), `github.com/mituljn14/crop-yield-rainfall-predictor` @ `e4d7081` (files 2, 3), `github.com/syedrabiyathul/India_Rainfall_Dashboard` (file 6).

**Why district normals matter:** a state normal averages very different places (Maharashtra 1,303 mm includes the Konkan coast; Latur's own normal is 752 mm). For 47 % of districts the state figure is more than 20 % off. District names are matched with aliases for renamed, truncated and newly created districts (99.8 % of cropped area matched) – see `src/agrisetu_ml/climate_normals.py`.

Official figures used by the economic engine (not files): MSP 2026-27 and CACP A2+FL cost of production from the PIB Kharif release (13 May 2026) and Rabi release (1 Oct 2025), sugarcane FRP 2026-27 (Rs 365/q, A2+FL Rs 182/q). See `src/agrisetu_ml/reference.py`.

## 1 · District crop production

| Column | Meaning |
|---|---|
| State_Name, District_Name | location (646 districts, 33 states/UTs) |
| Crop_Year | agricultural year |
| Season | Kharif / Rabi / Autumn / Winter / Summer / Whole Year |
| Crop | 124 crop names |
| Area | hectares |
| Production | tonnes (**rice = milled rice**, **cotton = bales of 170 kg lint**, coconut = nuts) |

Target: `yield = Production / Area`. Cleaning: strip padded labels, keep our 21 crops, drop missing production (3,730 rows), area < 20 ha, zero production, and yields outside the 0.5–99.5 percentile per crop (recording errors). Unit conversions: paddy = rice ÷ 0.67; kapas = lint bales × 170 kg ÷ 0.34.
Limitations: 2015 is almost empty; district boundaries changed over time; some states changed season labels (handled at prediction time).

## 2 · IMD rainfall

Columns: SUBDIVISION, YEAR, JAN…DEC, ANNUAL and seasonal totals (mm). States are mapped to the IMD sub-divisions covering them (mean of sub-divisions for multi-division states – `datasets.py`). Season rainfall: Kharif = Jun–Sep, Rabi = Oct–Dec, Summer = Mar–May, Whole Year = annual.
Limitation: state-level rainfall is coarse; in the yield model these features have near-zero importance (reported honestly).

## 3 · State crop yield (Kaggle)

Columns: Crop, Crop_Year, Season, State, Area, Production, Annual_Rainfall, Fertilizer, Pesticide, Yield.
**Not used: Fertilizer and Pesticide.** Fertilizer ÷ Area is the same number for every crop and state within a year (e.g. 95.17 kg/ha in 1997) – it is `Area × national constant`, not a measurement (see notebook 01).

## 4 · Crop recommendation (Kaggle)

Columns: N, P, K, temperature (°C), humidity (%), ph, rainfall, label (22 crops × 100 rows).
Limitations: author-built ("custom") dataset; units of N/P/K and rainfall are not documented; classes are perfectly balanced and nearly separable, so ~99 % accuracy here is **not** a real-world accuracy. It includes fruits (apple, mango…) and lacks wheat, soybean, mustard, sugarcane, groundnut. For these reasons the farm plan uses it only as a second opinion; crop ranking relies on datasets 1–3 plus official economics.

## How datasets are combined (and why it is safe)

* Rainfall joins production on **(state, year)** – same geography and year definition; no column-name matching.
* The Kaggle state file is used only as an aggregate **ratio** (2018-20 yield ÷ 2013-15 yield) per state-crop, so unit differences cancel out.
* The crop-recommendation dataset is never merged with the others.
