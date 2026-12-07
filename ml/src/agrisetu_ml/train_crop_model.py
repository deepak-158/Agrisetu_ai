"""
Crop recommendation classifier (Model 1).

Dataset: Kaggle "Crop Recommendation Dataset" (Atharva Ingle) - 2,200 rows, 22 crops, 100 rows each,
features N, P, K, temperature, humidity, ph, rainfall. See DATASETS.md for its limitations
(units of N/P/K and rainfall are not documented by the author; the data is known to be very
separable, so near-perfect accuracy here does NOT mean real-world accuracy).

Two variants are trained:
  full         : N, P, K, temperature, humidity, ph, rainfall   (exposed as POST /api/predict/crop)
  climate_only : temperature, humidity, ph, rainfall             (used inside the farm plan, because the
                 dataset's N/P/K scale cannot be mapped to Soil Health Card kg/ha values)

Algorithms compared with stratified 5-fold CV on the 80 % training split, then a final check on the
untouched 20 % test split: Logistic Regression, KNN, SVM, Decision Tree, Random Forest, Naive Bayes,
XGBoost.

Run from ml/src:   python -m agrisetu_ml.train_crop_model
"""
import json
import os

import joblib
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, classification_report,  # noqa: E402
                             confusion_matrix, precision_recall_fscore_support)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split  # noqa: E402
from sklearn.naive_bayes import GaussianNB  # noqa: E402
from sklearn.neighbors import KNeighborsClassifier  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import LabelEncoder, StandardScaler  # noqa: E402
from sklearn.svm import SVC  # noqa: E402
from sklearn.tree import DecisionTreeClassifier  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

from .datasets import MODELS, RAW, REPORTS

VARIANTS = {
    "full": ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"],
    "climate_only": ["temperature", "humidity", "ph", "rainfall"],
}


def candidates():
    scaled = lambda m: Pipeline([("sc", StandardScaler()), ("m", m)])
    return {
        "logistic_regression": scaled(LogisticRegression(max_iter=3000)),
        "knn": scaled(KNeighborsClassifier(n_neighbors=5)),
        "svm_rbf": scaled(SVC(C=10, gamma="scale", probability=True, random_state=0)),
        "decision_tree": DecisionTreeClassifier(random_state=0),
        "random_forest": RandomForestClassifier(n_estimators=300, random_state=0, n_jobs=-1),
        "naive_bayes": GaussianNB(),
        "xgboost": XGBClassifier(n_estimators=300, learning_rate=0.1, max_depth=5, random_state=0,
                                 n_jobs=-1, eval_metric="mlogloss"),
    }


def train_variant(df, name, feats):
    le = LabelEncoder().fit(df.label)
    X, y = df[feats], le.transform(df.label)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scoring = ["accuracy", "precision_macro", "recall_macro", "f1_macro"]
    comparison = {}
    for algo, model in candidates().items():
        s = cross_validate(model, X_tr, y_tr, cv=cv, scoring=scoring, n_jobs=1)
        comparison[algo] = {k.replace("test_", "cv_"): round(float(np.mean(v)), 4)
                            for k, v in s.items() if k.startswith("test_")}
        comparison[algo]["cv_accuracy_std"] = round(float(np.std(s["test_accuracy"])), 4)
    best = max(comparison, key=lambda a: (comparison[a]["cv_f1_macro"], -comparison[a]["cv_accuracy_std"]))
    model = candidates()[best].fit(X_tr, y_tr)
    pred = model.predict(X_te)
    p, r, f, _ = precision_recall_fscore_support(y_te, pred, average="macro")
    test = {"accuracy": round(accuracy_score(y_te, pred), 4), "precision_macro": round(p, 4),
            "recall_macro": round(r, 4), "f1_macro": round(f, 4)}
    per_class = classification_report(y_te, pred, target_names=le.classes_, output_dict=True)

    cm = confusion_matrix(y_te, pred)
    fig, ax = plt.subplots(figsize=(11, 10))
    ConfusionMatrixDisplay(cm, display_labels=le.classes_).plot(ax=ax, xticks_rotation=90, colorbar=False)
    ax.set_title(f"Crop recommendation ({name}, {best}) - test set, accuracy {test['accuracy']:.3f}")
    plt.tight_layout(), plt.savefig(os.path.join(REPORTS, f"crop_confusion_{name}.png"), dpi=110), plt.close()

    pi = permutation_importance(model, X_te, y_te, n_repeats=10, random_state=0, scoring="accuracy")
    importance = dict(sorted({f: round(float(v), 4) for f, v in zip(feats, pi.importances_mean)}.items(),
                             key=lambda kv: -kv[1]))
    plt.figure(figsize=(6, 4)), pd.Series(importance).sort_values().plot.barh(color="#4a8")
    plt.xlabel("Drop in accuracy when feature is shuffled"), plt.title(f"Crop model ({name}) - feature importance")
    plt.tight_layout(), plt.savefig(os.path.join(REPORTS, f"crop_feature_importance_{name}.png"), dpi=130)
    plt.close()

    # final model on all rows for deployment
    final = candidates()[best].fit(X, y)
    class_profile = df.groupby("label")[feats].agg(["mean", "std"]).round(2)
    profile = {c: {f: {"mean": float(class_profile.loc[c, (f, "mean")]), "std": float(class_profile.loc[c, (f, "std")])}
                   for f in feats} for c in class_profile.index}
    bundle = {"model": final, "algorithm": best, "features": feats, "labels": list(le.classes_),
              "class_profile": profile, "feature_ranges": {f: [float(df[f].min()), float(df[f].max())] for f in feats}}
    joblib.dump(bundle, os.path.join(MODELS, f"crop_model_{name}.joblib"), compress=3)
    return {"features": feats, "cv_comparison": comparison, "selected": best, "test": test,
            "per_class_f1": {c: round(v["f1-score"], 3) for c, v in per_class.items() if c in le.classes_},
            "permutation_importance": importance}


def main():
    os.makedirs(MODELS, exist_ok=True), os.makedirs(REPORTS, exist_ok=True)
    df = pd.read_csv(os.path.join(RAW, "crop_recommendation.csv"))
    audit = {"rows": int(len(df)), "classes": int(df.label.nunique()), "rows_per_class": int(df.label.value_counts().iloc[0]),
             "missing_values": int(df.isna().sum().sum()), "duplicate_rows": int(df.duplicated().sum()),
             "ranges": {c: [float(df[c].min()), float(df[c].max())] for c in df.columns if c != "label"}}
    report = {"dataset_audit": audit}
    for name, feats in VARIANTS.items():
        report[name] = train_variant(df, name, feats)
        print(name, report[name]["selected"], report[name]["test"])
    with open(os.path.join(REPORTS, "crop_model_report.json"), "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps({k: {a: v["cv_f1_macro"] for a, v in report[k]["cv_comparison"].items()} for k in VARIANTS}, indent=2))


if __name__ == "__main__":
    main()
