"""Figures for the model report (docs/AgriSetu_ML_Model_Report.pdf).

Run:  cd ml/src && python -m agrisetu_ml.report_figures      (~3 min, retrains the yield model once)

Produces ml/reports/figures/*.png and ml/reports/training_curves.json:
  * yield training curve  - error after every boosting iteration (the tree-model equivalent of an epoch curve)
  * yield learning curve  - error vs amount of training data
  * crop learning curve   - accuracy vs amount of training data (5-fold CV)
  * comparisons, per-crop errors, predicted vs actual, residuals, importance, back-tests
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.model_selection import StratifiedKFold, learning_curve  # noqa: E402
from sklearn.naive_bayes import GaussianNB  # noqa: E402

from .datasets import FEATURES, RAW, REPORTS, build_yield_dataset  # noqa: E402
from .reference import CROPS  # noqa: E402
from .train_yield_model import TRAIN_END, VAL_END, hist_gb, metrics  # noqa: E402

FIG = os.path.join(REPORTS, "figures")
# reference palette (validated categorical order) + ink
BLUE, ORANGE, AQUA, YELLOW, GREY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#b9b8b2"
INK, INK2, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e6e5e1", "#fcfcfb"

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "axes.titlecolor": INK, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.labelsize": 10, "xtick.labelsize": 9, "ytick.labelsize": 9,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False, "legend.fontsize": 9,
    "font.family": "DejaVu Sans", "lines.linewidth": 2,
})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, name), dpi=160)
    plt.close(fig)


def pct_err(df, pred_log):
    q = df.crop.map(lambda c: CROPS[c]["q_per_unit"]).values
    t, p = np.exp(df.log_yield.values) * q, np.exp(pred_log) * q
    return (p - t) / t * 100, t, p


# ------------------------------------------------------------------ yield model -----------------------------
def plot_yield_learning_curve(lc):
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(lc["train_rows"], lc["validation_median_pct"], "-o", color=ORANGE, ms=6, label="Validation 2011-12")
    ax.plot(lc["train_rows"], lc["test_median_pct"], "-o", color=AQUA, ms=6, label="Test 2013-15")
    ax.axhline(15.3, color=MUTED, ls="--", lw=1)
    ax.text(lc["train_rows"][0], 15.6, "naive baseline 'same as last year' (test): 15.3 %", color=INK2, fontsize=9)
    ax.set_xscale("log"), ax.set_ylim(0, 20)
    ax.set_xlabel("Training rows (log scale)")
    ax.set_ylabel("Median absolute % error")
    ax.set_title("Yield model - learning curve: flat from ~4,000 rows")
    ax.legend(loc="lower right")
    save(fig, "y2_learning_curve.png")


def yield_figures(out):
    d = build_yield_dataset()
    d = d[d.year >= 1998]
    tr, va, te = d[d.year <= TRAIN_END], d[(d.year > TRAIN_END) & (d.year <= VAL_END)], d[d.year > VAL_END]
    pipe = hist_gb().fit(tr[FEATURES], tr.log_yield - tr.ref)
    pre, m = pipe.named_steps["pre"], pipe.named_steps["m"]

    # 1. training curve: MAE (log) after every iteration, on train / validation / test
    curve = {"iteration": [], "train": [], "validation": [], "test": []}
    stages = {k: m.staged_predict(pre.transform(df[FEATURES])) for k, df in
              (("train", tr), ("validation", va), ("test", te))}
    targets = {"train": (tr.log_yield - tr.ref).values, "validation": (va.log_yield - va.ref).values,
               "test": (te.log_yield - te.ref).values}
    for i, preds in enumerate(zip(*stages.values()), start=1):
        if i % 5 and i != 1:
            continue
        curve["iteration"].append(i)
        for k, p in zip(stages, preds):
            curve[k].append(float(np.mean(np.abs(p - targets[k]))))
    best_it = int(curve["iteration"][int(np.argmin(curve["validation"]))])
    out["training_curve"] = {"iterations_total": int(m.n_iter_), "best_validation_iteration": best_it,
                             "mae_log_at_end": {k: round(curve[k][-1], 4) for k in ("train", "validation", "test")},
                             "mae_log_at_best": {k: round(curve[k][curve["iteration"].index(best_it)], 4)
                                                 for k in ("train", "validation", "test")},
                             "mae_log_at_1": {k: round(curve[k][0], 4) for k in ("train", "validation", "test")}}
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for k, c in (("train", BLUE), ("validation", ORANGE), ("test", AQUA)):
        ax.plot(curve["iteration"], curve[k], color=c, label=k.capitalize())
    ax.axvline(best_it, color=MUTED, lw=1, ls="--")
    ax.text(best_it, ax.get_ylim()[1] * 0.98, f"  best validation: iteration {best_it}", color=INK2, va="top",
            fontsize=9)
    ax.set_xlabel("Boosting iteration (trees added)")
    ax.set_ylabel("Mean absolute error (log yield)")
    ax.set_title("Yield model - training curve (equivalent of an epoch curve)")
    ax.legend(loc="upper right")
    save(fig, "y1_training_curve.png")

    # 2. learning curve: error vs training data size
    rng = np.random.default_rng(0)
    lc = {"fraction": [], "train_rows": [], "validation_median_pct": [], "test_median_pct": []}
    for f in (0.05, 0.1, 0.25, 0.5, 0.75, 1.0):
        sub = tr.iloc[rng.permutation(len(tr))[:int(len(tr) * f)]]
        mm = hist_gb().fit(sub[FEATURES], sub.log_yield - sub.ref)
        lc["fraction"].append(f), lc["train_rows"].append(len(sub))
        lc["validation_median_pct"].append(metrics(va, mm.predict(va[FEATURES]) + va.ref.values)
                                           ["median_abs_pct_error"])
        lc["test_median_pct"].append(metrics(te, mm.predict(te[FEATURES]) + te.ref.values)["median_abs_pct_error"])
    out["learning_curve_yield"] = lc
    plot_yield_learning_curve(lc)

    # 3. predicted vs actual (test) and 4. residual distribution
    pred = pipe.predict(te[FEATURES]) + te.ref.values
    e, t, p = pct_err(te, pred)
    fig, ax = plt.subplots(figsize=(6.2, 6))
    ax.scatter(t, p, s=6, alpha=0.25, color=BLUE, edgecolors="none")
    lim = [max(0.3, np.percentile(t, 0.5)), np.percentile(t, 99.5)]
    ax.plot(lim, lim, color=INK2, lw=1)
    ax.plot(lim, [x * 1.2 for x in lim], color=MUTED, lw=1, ls="--")
    ax.plot(lim, [x * 0.8 for x in lim], color=MUTED, lw=1, ls="--")
    ax.set_xscale("log"), ax.set_yscale("log"), ax.set_xlim(lim), ax.set_ylim(lim)
    ax.set_xlabel("Actual yield (q/ha, log scale)"), ax.set_ylabel("Predicted yield (q/ha, log scale)")
    ax.set_title(f"Predicted vs actual - test 2013-15 ({len(te):,} rows)")
    ax.text(0.03, 0.97, "solid: perfect prediction\ndashed: +/-20 %", transform=ax.transAxes, va="top",
            color=INK2, fontsize=9)
    save(fig, "y3_pred_vs_actual.png")

    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.hist(np.clip(e, -100, 150), bins=100, color=BLUE, edgecolor=SURFACE, linewidth=0.3)
    ax.axvspan(-20, 20, color=AQUA, alpha=0.12, lw=0)
    ax.axvline(0, color=INK2, lw=1)
    w20 = float(np.mean(np.abs(e) <= 20) * 100)
    ax.text(21, ax.get_ylim()[1] * 0.92, f"{w20:.1f} % of predictions within +/-20 %", color=INK2, fontsize=9)
    ax.text(148, ax.get_ylim()[1] * 0.55, ">= +150 %\n(crop failures:\nactual far below\nnormal)", color=INK2, fontsize=8,
            ha="right")
    ax.set_xlabel("Prediction error (%)  (clipped to -100 ... +150)"), ax.set_ylabel("Number of test rows")
    ax.set_title("Error distribution on the test set")
    save(fig, "y4_error_distribution.png")
    out["test_error_distribution"] = {"median_abs_pct": round(float(np.median(np.abs(e))), 1),
                                      "within_20pct": round(w20, 1),
                                      "within_10pct": round(float(np.mean(np.abs(e) <= 10) * 100), 1),
                                      "within_30pct": round(float(np.mean(np.abs(e) <= 30) * 100), 1),
                                      "median_bias_pct": round(float(np.median(e)), 1)}

    # 5. error by year (stability over time)
    yrs = {}
    for y in sorted(te.year.unique()):
        mk = (te.year == y).values
        yrs[int(y)] = round(float(np.median(np.abs(e[mk]))), 1)
    out["test_error_by_year"] = yrs


def yield_report_figures(out):
    rep = json.load(open(os.path.join(REPORTS, "yield_model_report.json")))
    mc = rep["model_comparison"]
    names = {"naive_last_year": "Naive: last year", "naive_3yr_average": "Naive: 3-yr avg", "ridge": "Ridge",
             "random_forest": "Random Forest", "hist_gradient_boosting": "HistGradientBoosting",
             "xgboost": "XGBoost"}
    order = sorted(names, key=lambda k: mc[k]["test"]["median_abs_pct_error"], reverse=True)
    fig, ax = plt.subplots(figsize=(8, 3.8))
    vals = [mc[k]["test"]["median_abs_pct_error"] for k in order]
    cols = [BLUE if k == "hist_gradient_boosting" else GREY for k in order]
    ax.barh([names[k] for k in order], vals, color=cols, height=0.6)
    for i, v in enumerate(vals):
        ax.text(v + 0.1, i, f"{v:.1f} %", va="center", fontsize=9, color=INK2)
    ax.set_xlim(13, 17.5), ax.grid(axis="y", visible=False)
    ax.set_xlabel("Median absolute % error on test 2013-15 (lower is better)")
    ax.set_title("Yield model comparison - selected model in blue")
    save(fig, "y5_model_comparison.png")

    pc = rep["test_per_crop"]
    crops = sorted(pc, key=lambda c: pc[c]["median_abs_pct_error"])
    fig, ax = plt.subplots(figsize=(8, 6))
    v = [pc[c]["median_abs_pct_error"] for c in crops]
    ax.barh(crops, v, color=BLUE, height=0.65)
    for i, x in enumerate(v):
        ax.text(x + 0.3, i, f"{x:.1f}", va="center", fontsize=8, color=INK2)
    ax.invert_yaxis(), ax.grid(axis="y", visible=False)
    ax.set_xlabel("Median absolute % error on test 2013-15")
    ax.set_title("Yield model - error by crop")
    save(fig, "y6_error_by_crop.png")

    pi = rep["permutation_importance_test"]
    keys = [k for k in sorted(pi, key=pi.get, reverse=True)][:12]
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ax.barh(keys[::-1], [pi[k] for k in keys[::-1]], color=BLUE, height=0.6)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Increase in error when the feature is shuffled (permutation importance)")
    ax.set_title("Yield model - which inputs matter")
    save(fig, "y7_feature_importance.png")

    lh = rep["long_horizon_test"]
    groups = [("All rows", lh["all"])] + ([("Last record was a bad year", lh["last_record_was_a_bad_year"])]
                                          if "last_record_was_a_bad_year" in lh else [])
    labels = [("naive_last_record", "Naive: last record", GREY), ("naive_median_last5", "Naive: median of 5", GREY),
              ("next_season_model", "Next-season model", ORANGE), ("normal_year_model", "Normal-year model", BLUE)]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    w = 0.2
    for gi, (gname, g) in enumerate(groups):
        for li, (k, lab, c) in enumerate(labels):
            if k not in g:
                continue
            x = gi + (li - 1.5) * w
            ax.bar(x, g[k]["median_abs_pct_error"], width=w * 0.9, color=c, label=lab if gi == 0 else None,
                   hatch="//" if li == 0 else None, edgecolor=SURFACE)
            ax.text(x, g[k]["median_abs_pct_error"] + 0.4, f"{g[k]['median_abs_pct_error']:.1f}", ha="center",
                    fontsize=8, color=INK2)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups]), ax.grid(axis="x", visible=False)
    ax.set_ylabel("Median absolute % error")
    ax.set_title("Long-horizon test: history <= 2008, forecast 2013-15")
    ax.legend(ncol=2, loc="upper left")
    save(fig, "y8_long_horizon.png")
    out["long_horizon_groups"] = [g[0] for g in groups]

    bt = pd.read_csv(os.path.join(REPORTS, "real_world_backtest_2016_2019.csv"))
    fig, ax = plt.subplots(figsize=(6.2, 6))
    ax.scatter(bt.actual_2016_19_q_ha, bt.predicted_q_ha, s=30, color=BLUE, edgecolors=SURFACE, linewidths=1)
    lim = [bt[["actual_2016_19_q_ha", "predicted_q_ha"]].min().min() * 0.8,
           bt[["actual_2016_19_q_ha", "predicted_q_ha"]].max().max() * 1.2]
    ax.plot(lim, lim, color=INK2, lw=1)
    ax.plot(lim, [x * 1.2 for x in lim], color=MUTED, lw=1, ls="--")
    ax.plot(lim, [x * 0.8 for x in lim], color=MUTED, lw=1, ls="--")
    ax.set_xscale("log"), ax.set_yscale("log"), ax.set_xlim(lim), ax.set_ylim(lim)
    ax.set_xlabel("Recorded state yield 2016-19 (q/ha)"), ax.set_ylabel("Model prediction (q/ha)")
    ax.set_title("Real-world back-test: 60 state-crop pairs")
    ax.text(0.03, 0.97, "solid: perfect\ndashed: +/-20 %", transform=ax.transAxes, va="top", color=INK2, fontsize=9)
    save(fig, "y9_backtest_2016_19.png")

    tv = json.load(open(os.path.join(REPORTS, "trend_validation.json")))
    labels = [("no_trend", "No factor", GREY), ("all_season_trend", "v1 all seasons", GREY),
              ("season_ratio_trend", "v2 per season", GREY), ("with_trend", "v3 calibrated\n(deployed)", BLUE)]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    vals = [tv[k]["median_abs_pct_error"] for k, _, _ in labels]
    ax.bar([l for _, l, _ in labels], vals, color=[c for _, _, c in labels], width=0.55,
           hatch=[None, "//", "..", None], edgecolor=SURFACE)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.3, f"{v:.1f} %", ha="center", color=INK2, fontsize=9)
    ax.grid(axis="x", visible=False), ax.set_ylabel("Median absolute % error")
    ax.set_title(f"Trend factor check: {tv['pairs']} held-out 2019 state-crop-season yields")
    save(fig, "y10_trend_validation.png")


# ------------------------------------------------------------------ crop model ------------------------------
def crop_figures(out):
    rep = json.load(open(os.path.join(REPORTS, "crop_model_report.json")))
    names = {"logistic_regression": "Logistic Regression", "knn": "KNN", "svm_rbf": "SVM (RBF)",
             "decision_tree": "Decision Tree", "random_forest": "Random Forest", "naive_bayes": "Naive Bayes",
             "xgboost": "XGBoost"}
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, var, title in ((axes[0], "full", "All 7 inputs"), (axes[1], "climate_only", "Climate only (no N/P/K)")):
        cv = rep[var]["cv_comparison"]
        algos = list(names)
        v = [cv[a]["cv_accuracy"] * 100 for a in algos]
        sel = rep[var]["selected"]
        ax.barh([names[a] for a in algos], v, color=[BLUE if a == sel else GREY for a in algos], height=0.6,
                xerr=[cv[a]["cv_accuracy_std"] * 100 for a in algos], error_kw={"ecolor": INK2, "lw": 1})
        for i, x in enumerate(v):
            ax.text(min(x, 99) - 0.4, i, f"{x:.1f}", va="center", ha="right", fontsize=8, color=SURFACE)
        ax.set_xlim(70, 100), ax.grid(axis="y", visible=False)
        ax.set_xlabel("5-fold CV accuracy (%)"), ax.set_title(title)
    axes[0].invert_yaxis()
    fig.suptitle("Crop recommendation - 7 algorithms compared (selected in blue)", x=0.01, ha="left",
                 fontweight="bold", fontsize=12)
    save(fig, "c1_algorithm_comparison.png")

    df = pd.read_csv(os.path.join(RAW, "crop_recommendation.csv"))
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    out["learning_curve_crop"] = {}
    for ax, (var, feats, model, lab) in zip(axes, (
            ("full", ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"], GaussianNB(), "Naive Bayes, all inputs"),
            ("climate_only", ["temperature", "humidity", "ph", "rainfall"],
             RandomForestClassifier(n_estimators=300, random_state=0, n_jobs=-1), "Random Forest, climate only"))):
        sizes, trs, vas = learning_curve(model, df[feats], df.label, cv=cv, train_sizes=np.linspace(0.1, 1.0, 8),
                                         scoring="accuracy", n_jobs=1, shuffle=True, random_state=0)
        ax.plot(sizes, trs.mean(1) * 100, "-o", color=BLUE, ms=5, label="Training accuracy")
        ax.plot(sizes, vas.mean(1) * 100, "-o", color=ORANGE, ms=5, label="Cross-validation accuracy")
        ax.fill_between(sizes, (vas.mean(1) - vas.std(1)) * 100, (vas.mean(1) + vas.std(1)) * 100,
                        color=ORANGE, alpha=0.15, lw=0)
        ax.set_xlabel("Training rows"), ax.set_title(lab)
        out["learning_curve_crop"][var] = {"rows": sizes.tolist(), "train_acc": np.round(trs.mean(1), 4).tolist(),
                                           "cv_acc": np.round(vas.mean(1), 4).tolist()}
    axes[0].set_ylabel("Accuracy (%)"), axes[0].legend(loc="lower right")
    fig.suptitle("Crop recommendation - learning curves", x=0.01, ha="left", fontweight="bold", fontsize=12)
    save(fig, "c2_learning_curves.png")

    pcf = rep["climate_only"]["per_class_f1"]
    crops = sorted(pcf, key=pcf.get)
    fig, ax = plt.subplots(figsize=(8, 5.4))
    ax.barh(crops, [pcf[c] * 100 for c in crops], color=BLUE, height=0.65)
    ax.set_xlim(80, 100), ax.grid(axis="y", visible=False)
    ax.set_xlabel("F1 score on the 20 % test set (%)")
    ax.set_title("Crop model (climate only) - F1 score per crop")
    save(fig, "c3_f1_per_crop.png")


def main():
    os.makedirs(FIG, exist_ok=True)
    out = {}
    crop_figures(out)
    yield_report_figures(out)
    yield_figures(out)
    with open(os.path.join(REPORTS, "training_curves.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps({k: v for k, v in out.items() if k != "learning_curve_crop"}, indent=1))


if __name__ == "__main__":
    main()
