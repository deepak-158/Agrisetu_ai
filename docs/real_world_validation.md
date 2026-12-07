# Real-world validation

## 1. The test case that exposed the problems (Sehore, MP, kharif soybean)

Input: `--state "Madhya Pradesh" --district Sehore --season kharif --acres 5 --soil black --irrigation borewell --temp 30 --rain 75 --ph 7.2 --n 80 --p 40 --k 50 --oc 0.8 --crop soybean --price 4500 --share 75`

| | Before fix | After fix | Real world | Source |
|---|---|---|---|---|
| Soybean yield | 2.53 q/acre (6.3 q/ha) | **4.09 q/acre (10.1 q/ha)** | MP 2024: 55.40 lakh t / 52 lakh ha = **10.65 q/ha** | SOPA via Business Standard, Oct 2024 |
| Cost of cultivation (A2+FL) | ₹37.9k/ha | ₹37.9k/ha (unchanged) | MP, Gujarat, Rajasthan… **₹30,000–45,000/ha** | KrishiSadhana, citing CACP |
| Selling price used | ₹4,500 (user) | ₹4,500 (user); default now ₹4,681 = MSP ₹5,708 × 0.82 | Indore APMC **₹4,700** (24 Sep 2026); MP mandi ₹4,080 vs MSP ₹5,328 (Sep 2025) | Agmarknet via CommodityOnline; Global Agriculture |
| Net profit, 5 acres | −₹19,865 | **+₹15,192** at your ₹4,500 (break-even price ₹3,757/q) | "Thin to no margin at ₹4,000-4,500" – consistent with farmer complaints | – |
| Confidence (user-chosen crop) | 1.0 (meaningless) | 0.17 = chance it beats the best other local crop | – | – |
| 75:25 split | Farmer −₹34k, owner +₹14k | Farmer −₹7.8k, owner +₹23k; AI suggests 40:60 (owner finances inputs) | 75:25 on thin-margin soybean leaves the farmer at a loss | – |

### What was wrong and how it was fixed
1. **Anchored on a disaster year.** Sehore's last soybean record is 2013 (4.8 q/ha) – the MP excess-rain failure. The next-season model uses "change from last record", which is right one season later but wrong 13 years later.
   → A **normal-year model** (median of the last 5 records, no single-year anchor) is used whenever the planned season is ≥ 3 years after the last record (always in deployment). Tested on a *long-horizon* set (history ≤ 2008, forecast 2013-15): same overall error (20.3 %) and better where the last record was a bad year (34.2 % vs 38.7 %, bias −11 % vs −18 %).
2. **Drought counted twice on an irrigated plot.** The district model learnt the effect of rain on (mostly rainfed) area averages. For irrigated plots, rain + irrigation (up to normal) is now fed to the model, and anomalies are capped to the range seen in training (−60 % … +50 % for kharif) instead of extrapolating.
3. **Input unit mix-ups** now produce warnings: rainfall < 40 % of the IMD seasonal normal ("enter the seasonal total, not monthly"), soil N < 150 kg/ha ("looks like Kaggle 0-140 scale").
4. **MSP is not the mandi price.** Default price = MSP × realisation. Re-checked for every MSP crop in Sep 2026 (the 2023 evidence had gone stale after large MSP rises – jowar was at the full MSP although mandis pay ~8 % less): jowar 0.92, soybean 0.82, maize 0.80, bajra 0.72, ragi 0.63, tur 0.85, urad 0.87, moong 0.85, groundnut 0.95, sunflower 0.87, gram 0.85, masoor 0.87; cotton, mustard, sesamum, barley (trading above MSP), paddy/wheat (procurement) and sugarcane (FRP) stay at MSP. A test forces a dated source for every crop. User prices always win. Full table: `TEST_REPORT.md` §4.
5. **Rare crops topping the list.** Jowar (0.3 % of Sehore's kharif area) came out on top. The top pick must now be established locally (≥ 5 % of the season's area); more profitable rare crops are listed as *opportunities* with a caution.
6. **Local area shares** are now area-weighted, and whole-year crops (sugarcane) are compared with the season's area (sugarcane used to look like 100 % of its own "Whole Year" season → West Bengal got sugarcane instead of rice).
7. **Trend factor** = median yield 2016-20 / median 2009-14 (was mean 2018-20 / mean 2013-15, which a drought window inflated, e.g. Maharashtra soybean 1.57 → 0.91), kept within ±0.2 of the national factor to avoid composition effects (MP jowar 1.38 → 1.14).
8. **Rice water need** set to the standard 1,200-2,000 mm (was 1,000-1,800) – rainfed paddy on Sehore's black soil is no longer ranked above soybean.
9. Loss cases now say plainly that **no split is profitable for both**, and a user-chosen crop reports its rank among local crops.

## 2. Systematic back-test against real recorded yields
Deployed model with history up to 2015, predicting 2016-2019 **state** yields for the 60 largest state-crop pairs, compared with the recorded yields (never seen by the model; trend factor off, since it is built from these years):

| Metric | Value |
|---|---|
| Median absolute % error | **11.7 %** |
| Within ±20 % | **71.7 %** |
| Median bias | -3.9 % (yields kept rising after 2015; deployment applies the trend factor) |

Largest misses (in `ml/reports/real_world_backtest_2016_2019.csv`): Jharkhand paddy, MP masoor/maize, UP gram – crops whose yields jumped after 2015 – and Haryana/Andhra cotton (pink bollworm years). Reproduce: `cd ml/src && python -m agrisetu_ml.backtest`.

## 3. Regression tests
`ml/tests/test_engine.py` now pins these real-world cases: the Sehore user case, disaster-year robustness, MP state soybean within 20 % of SOPA 2024, established-crop top pick (Sehore, West Bengal), loss-case message, mandi-adjusted soybean price.

## 4. Audit of every "normal" value (Sep 2026)
Rainfall normals were state averages and differed from the IMD district normals by > 20 % in 47 % of districts; temperature normals were hand-typed (up to 4.5 °C off); Punjab rent was a third of the published rate. All fixed and now covered by tests – see [`TEST_REPORT.md`](TEST_REPORT.md) §3-4.

## Sources
- SOPA 2024 soybean estimate – Business Standard: https://www.business-standard.com/industry/agriculture/india-s-soybean-production-reaches-1-26-million-tonnes-trade-body-124101500369_1.html
- Soybean cost of cultivation – KrishiSadhana: https://krishisadhana.com/?p=4268
- Soybean prices below MSP, kharif 2025 – Global Agriculture: https://www.global-agriculture.com/india-region/soybean-prices-slide-below-msp-despite-lower-acreage-in-kharif-2025/
- Kharif prices vs MSP, 2023 (superseded) – Krishi Jagran: https://krishijagran.com/news/msp-maize-moong-bajra-and-ragi-prices-lag-behind-in-contrast-to-upward-trend-for-major-kharif-commodities/
- Live mandi prices, Sep 2026 – farmer.in: https://www.farmer.in/mandi-bhav/jowar/ (and /arhar, /maize, /bajra, …); Indore soybean – https://www.commodityonline.com/mandiprices/soyabean/madhya-pradesh/indore
- Rabi crops below MSP, Apr 2026 – Down To Earth: https://www.downtoearth.org.in/agriculture/most-rabi-crops-being-sold-at-prices-lower-than-minimum-support-price

## 5. User test: Purnia (Bihar), kharif maize, 6 acres (Oct 2026)

| | Before fix | After fix | Real world | Source |
|---|---|---|---|---|
| Kharif maize yield | 39.2 q/ha (15.9 q/acre) | **23 q/ha** (9.3 q/acre) | Bihar kharif maize 2016-19: 20.8-25.9 q/ha; Purnia 2010-14 median 27 q/ha; India kharif ≈ 27 q/ha | Ministry state data; data.gov.in; CornIndia |
| Post-2015 factor | 1.334 (all seasons) | 0.74 (calibrated to Bihar kharif maize 2016-20) | Bihar kharif 26 → 22 q/ha, rabi 38 → 74 q/ha (2009-14 → 2016-19) | Ministry state data |
| Recommended crop (no crop forced) | maize | **paddy** (90 % of kharif area once aman paddy is counted) | Seemanchal: paddy in kharif, maize mainly in rabi | data.gov.in area shares |
| Kharif sunflower offered | yes (records end 2005) | no | Purnia sunflower is rabi-only since 2006 | data.gov.in |
| Default maize price | ₹1,928 (MSP × 0.80) | same | Purnea mandi ₹2,037 (5 Oct 2026) | CommodityOnline (Agmarknet) |
| Cost of cultivation | ₹51.7k/ha (A2+FL 2026-27) | same | UP kharif maize 2019-20: A2 ₹25.9k, C2 ₹45.7k/ha (before 6 years of inflation) | BIO Web of Conferences 2024 |
| Profit, maize at your ₹2,100/q | ₹57.7k (normal rain) | **≈ ₹10k** on 6 acres - kharif maize barely pays here | Kharif maize is a low-margin crop; rabi maize earns ≈ 2× (same study) | – |

## 6. All-India sweep (Oct 2026)
Instead of waiting for the next manual test, the engine was run for every district × season (3,430 plans) and every result compared with recorded data and plausibility limits. Seven classes of error were found and fixed (TEST_REPORT.md bugs 13-19), including 'Winter' (aman) paddy being treated as rabi and lost from training. After the fixes: real-world back-test 2016-19 **11.7 %** median error (71.7 % within ±20 %); held-out 2019 with the calibrated post-2015 factor **9.3 %**; MP soybean 10.67 q/ha vs SOPA 10.65.
