"""All-India sweep: run the farm-plan engine for every district x season (irrigated and rain-fed) and flag
every result that disagrees with recorded reality or common sense.

    cd ml/src && python -m agrisetu_ml.sweep_audit            # ~10-15 min, writes ml/reports/sweep_*.{csv,json}

Checks
  Y1  state-level yield (area-weighted over districts, before plot adjustment) vs the RECORDED 2016-20 state
      yield of the same crop and season (Ministry data). Consistency check: the trend factor comes from the same
      data, so a big gap means something in the pipeline (normal-year model, district mix, units) is off.
  Y2  district yield (before plot adjustment) vs the district's own last-5 median x trend factor: the ML
      adjustment should be modest.
  Y3  plot yield outside the plausible range for the crop (+15 % above / 40 % below).
  P1  profit per acre implausibly high (> Rs 60,000 for field crops) or ROI > 250 %.
  P2  the district's dominant crop (>= 50 % of the season's area) loses money under normal conditions.
  R1  top pick is a minor crop (< 10 %) while one crop covers >= 50 % of the season's area.
  E1  the engine raised an error.
"""
import json
import os
import time
import traceback
from multiprocessing import Pool

import numpy as np
import pandas as pd

from .climate_normals import seasonal_temperature
from .datasets import REPORTS, load_state_production
from .farm_plan import MIN_LOCAL_SHARE, _validate, evaluate_crop, farm_plan
from .predictors import yield_predictor
from .reference import CROPS
from .trend import _user_season

# rough dominant soil per state (only affects the rule-based suitability score; documented assumption)
STATE_SOIL = {"Maharashtra": "black", "Madhya Pradesh": "black", "Gujarat": "black", "Telangana": "black",
              "Karnataka": "red", "Tamil Nadu": "red", "Andhra Pradesh": "red", "Odisha": "red",
              "Jharkhand": "red", "Chhattisgarh": "red", "Rajasthan": "sandy", "Kerala": "laterite",
              "Goa": "laterite"}
SEASONS = ["kharif", "rabi", "zaid"]
FIELD_CROP_PROFIT_CAP = 60000          # Rs per acre per season
HIGH_VALUE = {"sugarcane", "potato", "onion"}


def recorded_state_yields():
    """Median recorded 2016-20 yield (q/ha, our units) per state x crop x user season."""
    s = load_state_production()
    s["useason"] = [_user_season(ds, c) for ds, c in zip(s.Season, s.crop)]
    s = s[s.useason.notna() & (s.year >= 2016)]
    g = s.groupby(["state", "crop", "useason", "year"])[["production", "area"]].sum().reset_index()
    g = g[g.area >= 5000]
    g["y"] = g.production / g.area * g.crop.map(lambda c: CROPS[c]["q_per_unit"])
    out = g.groupby(["state", "crop", "useason"]).agg(rec_y=("y", "median"), rec_area=("area", "median"))
    return out.reset_index().rename(columns={"useason": "season"})


def crop_yield_bounds():
    """Plausible yield range per crop (q/ha) - the same bounds the model uses (district 1998-2015 records, upper
    bound raised to 1.15 x the best 2016-20 state record)."""
    return yield_predictor().yield_bounds


def _jobs():
    yp = yield_predictor()
    jobs = []
    for (st, dist), _ in yp.profiles.groupby(["state", "district"]):
        for se in SEASONS:
            if yp.locally_grown(st, dist, se):
                for irr in ("canal", "none"):
                    jobs.append((st, dist, se, irr))
    return jobs


def _run(job):
    st, dist, se, irr = job
    t_start = time.time()
    try:
        t, _ = seasonal_temperature(st, se)
        x = dict(state=st, district=dist, season=se, land_size_acres=1, soil_type=STATE_SOIL.get(st, "alluvial"),
                 irrigation=irr, temperature=t, ph=7.0)
        plan = farm_plan(x)
        yp = yield_predictor()
        vx = _validate(dict(x))
        local = yp.locally_grown(st, dist, se)
        rain, _ = yp.local_rain_normal(st, dist, se)
        rows = []
        for c, share in local.items():
            if se not in CROPS[c]["seasons"] or share < MIN_LOCAL_SHARE:
                continue
            e = evaluate_crop(vx, c, yp, float(rain), share)
            y = e["yield"]
            h = y.get("history") or {}
            pe = e["eco"]["profit_estimation"]
            rows.append({"state": st, "district": dist, "season": se, "irrigation": irr, "crop": c,
                         "local_share": share, "suitability": e["suitability"]["score"],
                         "area_yield_q_ha": y["yield_q_per_ha"], "plot_yield_q_ha": e["yield_q_ha"][0],
                         "base_med5_q_ha": h.get("median_last_5_records_q_per_ha"),
                         "trend": h.get("trend_factor_to_2020"), "ml_change_pct": h.get("ml_change_vs_base_pct"),
                         "level": y["level"], "profit_per_acre": pe["net_profit_rs"], "roi_pct": pe["roi_pct"],
                         "bad_year_per_acre": pe["bad_year_profit_rs"],
                         "is_top_pick": c == plan["crop_recommendation"]["recommended_crop"]})
        el = time.time() - t_start
        if el > 10:
            print(f"SLOW {el:.0f}s {job}", flush=True)
        return rows, None
    except Exception as exc:  # noqa: BLE001 - every failure is a finding
        return [], {"state": st, "district": dist, "season": se, "irrigation": irr, "error": repr(exc),
                    "trace": traceback.format_exc()[-800:]}


def run_sweep(processes=2):
    jobs = _jobs()
    t0 = time.time()
    results = []
    with Pool(processes) as pool:
        for i, r in enumerate(pool.imap_unordered(_run, jobs, chunksize=4), 1):
            results.append(r)
            if i % 200 == 0:
                print(f"{i}/{len(jobs)} done, {time.time() - t0:.0f} s", flush=True)
    rows = [r for rs, _ in results for r in rs]
    errors = [e for _, e in results if e]
    print(f"{len(jobs)} plans, {len(rows)} crop evaluations, {len(errors)} errors, {time.time() - t0:.0f} s")
    return pd.DataFrame(rows), errors, len(jobs)


def flag(df, errors, n_jobs):
    rec = recorded_state_yields()
    bounds = crop_yield_bounds()
    flags = []

    # Y1 - state-level consistency (irrigation does not change area yield much; use rain-fed run = no irrigation
    # top-up, i.e. the plain normal-rainfall prediction)
    base = df[df.irrigation == "none"].copy()
    base["w"] = 1.0
    prof = yield_predictor().profiles
    area = prof.assign(season_u=[_user_season(s, c) for s, c in zip(prof.season, prof.crop)])
    area = area.groupby(["state", "district", "crop", "season_u"]).area_last.sum().rename("dist_area").reset_index()
    base = base.merge(area, left_on=["state", "district", "crop", "season"],
                      right_on=["state", "district", "crop", "season_u"], how="left")
    base["dist_area"] = base.dist_area.fillna(1.0)
    st = base.groupby(["state", "crop", "season"]).apply(
        lambda g: pd.Series({"pred_y": np.average(g.area_yield_q_ha, weights=g.dist_area),
                             "districts": len(g)}), include_groups=False).reset_index()
    st = st.merge(rec, on=["state", "crop", "season"], how="inner")
    st["ratio"] = st.pred_y / st.rec_y
    for r in st.itertuples():
        if r.rec_area >= 20000 and not 0.75 <= r.ratio <= 1.33:
            flags.append({"check": "Y1", "state": r.state, "crop": r.crop, "season": r.season,
                          "detail": f"predicted {r.pred_y:.1f} vs recorded 2016-20 {r.rec_y:.1f} q/ha "
                                    f"(x{r.ratio:.2f}, {r.districts} districts, {r.rec_area / 1000:.0f}k ha)"})

    # Y2 - ML change vs the district's own base
    for r in df[df.irrigation == "none"].itertuples():
        if r.ml_change_pct is not None and r.ml_change_pct == r.ml_change_pct and abs(r.ml_change_pct) > 40:
            flags.append({"check": "Y2", "state": r.state, "district": r.district, "crop": r.crop, "season": r.season,
                          "detail": f"ML change {r.ml_change_pct:+.0f}% vs own last-5 median {r.base_med5_q_ha}"})
    # Y3 - plot yield outside anything ever recorded
    for r in df.itertuples():
        lo, hi = bounds.get(r.crop, (0, 1e9))
        if r.plot_yield_q_ha > hi * 1.15 or r.plot_yield_q_ha < lo * 0.6:
            flags.append({"check": "Y3", "state": r.state, "district": r.district, "crop": r.crop, "season": r.season,
                          "irrigation": r.irrigation,
                          "detail": f"plot yield {r.plot_yield_q_ha:.1f} q/ha outside recorded {lo:.1f}-{hi:.1f}"})
    # P1 - implausible profit
    for r in df.itertuples():
        if r.crop not in HIGH_VALUE and (r.profit_per_acre > FIELD_CROP_PROFIT_CAP or r.roi_pct > 250):
            flags.append({"check": "P1", "state": r.state, "district": r.district, "crop": r.crop, "season": r.season,
                          "irrigation": r.irrigation, "share": r.local_share,
                          "detail": f"profit Rs {r.profit_per_acre:,.0f}/acre, ROI {r.roi_pct:.0f}%"})
    # P2 - dominant crop loses money (irrigated, normal year)
    for r in df[(df.irrigation == "canal") & (df.local_share >= 0.5)].itertuples():
        if r.profit_per_acre < 0:
            flags.append({"check": "P2", "state": r.state, "district": r.district, "crop": r.crop, "season": r.season,
                          "detail": f"{r.local_share:.0%} of area but profit Rs {r.profit_per_acre:,.0f}/acre "
                                    f"(yield {r.plot_yield_q_ha:.1f} q/ha)"})
    # R1 - minor crop on top while one crop dominates
    for (s, d, se, irr), g in df.groupby(["state", "district", "season", "irrigation"]):
        top = g[g.is_top_pick]
        if len(top) and top.local_share.iloc[0] < 0.10 and g.local_share.max() >= 0.5:
            dom = g.loc[g.local_share.idxmax()]
            flags.append({"check": "R1", "state": s, "district": d, "season": se, "irrigation": irr,
                          "crop": top.crop.iloc[0],
                          "detail": f"top pick {top.crop.iloc[0]} ({top.local_share.iloc[0]:.0%}) over {dom.crop} "
                                    f"({dom.local_share:.0%})"})
    for e in errors:
        flags.append({"check": "E1", **{k: e[k] for k in ("state", "district", "season", "irrigation")},
                      "detail": e["error"]})
    fl = pd.DataFrame(flags)
    summary = {"plans": n_jobs, "crop_evaluations": int(len(df)), "errors": len(errors),
               "flags_by_check": fl.check.value_counts().to_dict() if len(fl) else {},
               "state_level_pairs_compared": int((st.rec_area >= 20000).sum()),
               "state_level_median_abs_pct_gap": round(float((st[st.rec_area >= 20000].ratio - 1).abs().median() * 100), 1),
               "state_level_within_25pct": round(float(((st[st.rec_area >= 20000].ratio - 1).abs() <= 0.25).mean() * 100), 1)}
    return fl, st, summary


def main():
    df, errors, n = run_sweep()
    df.to_csv(os.path.join(REPORTS, "sweep_results.csv.gz"), index=False)
    fl, st, summary = flag(df, errors, n)
    fl.to_csv(os.path.join(REPORTS, "sweep_flags.csv"), index=False)
    st.to_csv(os.path.join(REPORTS, "sweep_state_vs_recorded.csv"), index=False)
    with open(os.path.join(REPORTS, "sweep_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
