"""Builds and executes the project notebooks.   cd ml/notebooks && python _build_notebooks.py"""
import nbformat as nbf
from nbconvert.preprocessors import ExecutePreprocessor

SETUP = """import sys, os, json
sys.path.insert(0, os.path.abspath('../src'))
import pandas as pd, numpy as np, matplotlib.pyplot as plt
pd.set_option('display.width', 160); pd.set_option('display.max_columns', 30)
RAW = '../datasets/raw'"""

NB = {
"01_datasets_and_eda.ipynb": [
("md", "# 01 · Datasets & exploratory analysis\nAll data here is **real, public data** (see `datasets/DATASETS.md` for sources, licences and limitations). This notebook checks quality: missing values, duplicates, outliers, units — and documents what we **cannot** use."),
("code", SETUP),
("md", "## 1. District-wise crop production (data.gov.in, 1997–2015)\nThe core dataset for the yield model."),
("code", """d = pd.read_csv(f'{RAW}/district_crop_production_1997_2015.csv')
print(d.shape); print('missing values:\\n', d.isna().sum()); print('duplicate rows:', d.duplicated().sum())
d.head()"""),
("code", """for c in ['State_Name','District_Name','Season','Crop']: d[c]=d[c].str.strip()
print('states', d.State_Name.nunique(), '| districts', d.District_Name.nunique(), '| crops', d.Crop.nunique(), '| years', d.Crop_Year.min(), '-', d.Crop_Year.max())
d.Crop_Year.value_counts().sort_index().plot.bar(figsize=(10,3), title='Records per year (2015 is incomplete)'); plt.show()"""),
("code", """from agrisetu_ml.datasets import load_district_production
y = load_district_production()
print('after cleaning (our 21 crops, area >= 20 ha, production > 0, 0.5-99.5 pct outliers removed):', y.shape)
fig, ax = plt.subplots(figsize=(12,4))
y.boxplot(column='yield_q_ha', by='crop', ax=ax, rot=45, showfliers=False); ax.set_yscale('log'); ax.set_ylabel('q/ha (log)')
plt.suptitle(''); ax.set_title('District yields by crop (rice as paddy, cotton as kapas)'); plt.show()"""),
("md", "**Units matter:** government data records rice as *milled rice* (we convert to paddy ÷ 0.67 because MSP is paid on paddy) and cotton as *bales of 170 kg lint* (converted to kapas at 34 % ginning out-turn)."),
("md", "## 2. IMD sub-division rainfall (1901–2015)"),
("code", """r = pd.read_csv(f'{RAW}/imd_subdivision_rainfall_1901_2015.csv'); print(r.shape, '| missing cells:', int(r.isna().sum().sum()))
from agrisetu_ml.datasets import season_rainfall_table
rain, normals = season_rainfall_table()
normals[['rain_monsoon','rain_Rabi']].sort_values('rain_monsoon').plot.barh(figsize=(8,9), title='1961-2010 normal rainfall by state (mm)'); plt.show()"""),
("md", "## 3. State-level crop yield (Kaggle, 1997–2020) — and why we do NOT use its fertilizer/pesticide columns"),
("code", """s = pd.read_csv(f'{RAW}/state_crop_yield_1997_2020.csv')
s['fert_per_ha'] = (s.Fertilizer / s.Area).round(2)
s.groupby('Crop_Year').fert_per_ha.agg(['min','max','nunique']).head(8)   # nunique = 1 in every year"""),
("md", "Fertilizer per hectare is **identical for every crop and every state within a year** → the column is `area × a national constant`, not a measurement. Using it would be fake signal, so it is excluded. We use this file only for Area/Production to measure the 2013-15 → 2018-20 yield trend."),
("md", "## 4. Crop recommendation dataset (Kaggle)"),
("code", """c = pd.read_csv(f'{RAW}/crop_recommendation.csv')
print(c.shape, '| classes:', c.label.nunique(), '| rows per class:', c.label.value_counts().unique(), '| missing:', int(c.isna().sum().sum()), '| duplicates:', c.duplicated().sum())
c.describe().round(1)"""),
("code", """fig, axes = plt.subplots(1, 3, figsize=(15,4))
for ax, f in zip(axes, ['rainfall','K','temperature']):
    c.boxplot(column=f, by='label', ax=ax, rot=90); ax.set_title(f)
plt.suptitle('Each crop occupies its own narrow box -> the data is very separable'); plt.tight_layout(); plt.show()"""),
("md", "Perfectly balanced classes (100 each) and narrow, non-overlapping ranges show this is a **curated/augmented** dataset. Units of N/P/K and rainfall are not documented. It is fine for demonstrating classification, but its accuracy does not transfer to real farms — which is why the farm plan relies on the real production data."),
],
"02_crop_recommendation.ipynb": [
("md", "# 02 · Model 1 — Crop recommendation (classification)\nSeven algorithms, stratified 5-fold cross-validation on 80 % of the data, final check on the untouched 20 %."),
("code", SETUP),
("code", """from agrisetu_ml import train_crop_model
train_crop_model.main()
rep = json.load(open('../reports/crop_model_report.json'))"""),
("code", """for v in ['full','climate_only']:
    print(f"\\n=== {v}: features {rep[v]['features']}")
    display(pd.DataFrame(rep[v]['cv_comparison']).T.sort_values('cv_f1_macro', ascending=False))
    print('selected:', rep[v]['selected'], '| held-out test:', rep[v]['test'])"""),
("code", """from IPython.display import Image
display(Image('../reports/crop_confusion_full.png', width=700))
display(Image('../reports/crop_feature_importance_full.png', width=500))"""),
("md", "### Interpretation\n* **Naive Bayes wins** on the full feature set. NB assumes features are independent within a class — it winning with ~99.5 % suggests the dataset was generated class-by-class with independent features.\n* Without N/P/K (climate-only), accuracy drops to ~96 %: rainfall and humidity carry most of the signal.\n* A near-perfect score on this dataset is **not** a real-world accuracy claim."),
("code", """from agrisetu_ml.predictors import crop_recommender
crop_recommender('full').predict(dict(N=90, P=42, K=43, temperature=20.9, humidity=82, ph=6.5, rainfall=203))"""),
],
"03_yield_prediction.ipynb": [
("md", "# 03 · Model 2 — Yield prediction on real district data\nTime-based validation: train 1998-2010, validation 2011-12, **test 2013-15 (never seen during training or model selection)**. Every history feature uses only earlier years.\n\nTo retrain: `cd ml/src && python -m agrisetu_ml.train_yield_model` (~3 min). This notebook reads the saved report."),
("code", SETUP),
("code", """rep = json.load(open('../reports/yield_model_report.json'))
print(rep['dataset'])
tab = pd.DataFrame({k: v['test'] for k, v in rep['model_comparison'].items()}).T
tab.sort_values('median_abs_pct_error')"""),
("md", "`naive_last_year` (\"same as last season\") and `naive_3yr_average` are **strong baselines** for yield. A model is only useful if it beats them on unseen years."),
("code", """from IPython.display import Image
for f in ['yield_model_comparison.png', 'yield_pred_vs_actual.png', 'yield_feature_importance.png']:
    display(Image('../reports/' + f, width=650))"""),
("code", """pd.DataFrame(rep['test_per_crop']).T.sort_values('median_abs_pct_error')"""),
("md", "## Deployment reality: forecasting years after the data ends\nThe district data ends in 2015, so a 2026 plan is a *long-horizon* forecast. Test: history up to 2008 -> forecast 2013-15."),
("code", """lh = rep['long_horizon_test']
print(lh['setup']); print(lh['decision'])
pd.DataFrame({k: {m: v[m]['median_abs_pct_error'] for m in v if m != 'rows'} for k, v in lh.items() if isinstance(v, dict) and 'rows' in v}).T"""),
("md", "## Real-world back-test: recorded 2016-19 state yields (never seen by the model)"),
("code", """bt = json.load(open('../reports/real_world_backtest.json')); print(bt)
pd.read_csv('../reports/real_world_backtest_2016_2019.csv').sort_values('pct_error').head(15)"""),
("md", "### Honest findings\n* The selected model beats both naive baselines on median % error, RMSE and share of predictions within 20 %, but the margin is modest — season-to-season yield variation is large.\n* **Rainfall features add almost nothing** at state level (one value for a whole state is too coarse). District-level daily weather would be the next data upgrade.\n* The P10–P90 band covers about 76 % of test outcomes (target 80 %), so it is slightly narrow."),
("code", """from agrisetu_ml.predictors import yield_predictor
yp = yield_predictor()
pd.DataFrame([yp.predict(c, s, se, d) | {'query': f'{c} / {s} / {d or "state"}'} for c, s, se, d in [
    ('wheat','Punjab','rabi',None), ('wheat','Madhya Pradesh','rabi','Sehore'), ('soybean','Madhya Pradesh','kharif','Sehore'),
    ('rice','Punjab','kharif',None), ('sugarcane','Uttar Pradesh','kharif',None)]])[['query','yield_q_per_ha','yield_q_per_ha_low','yield_q_per_ha_high','level']]"""),
],
"04_farm_plan_demo.ipynb": [
("md", "# 04 · End-to-end AI farm plan\nInput → crop → yield → fertiliser → cost → revenue → profit → sharing scenarios → responsibilities."),
("code", SETUP),
("code", """from agrisetu_ml.farm_plan import farm_plan
plan = farm_plan(dict(state='Madhya Pradesh', district='Sehore', season='rabi', land_size_acres=5, soil_type='black',
                      irrigation='borewell', temperature=19, humidity=55, rainfall_mm=40, ph=7.6,
                      nitrogen=240, phosphorus=14, potassium=320, organic_carbon=0.45))
cr = plan['crop_recommendation']
print('Recommended:', cr['recommended_crop'], f"({cr['hindi_name']})", '| confidence', cr['confidence'], '| suitability', cr['suitability_score'])
pd.DataFrame(cr['alternatives'])"""),
("code", """y = plan['yield_prediction']; print({k: y[k] for k in ['expected_yield_q_per_acre','total_production_quintal','range_total_quintal','plot_adjustment_factor']})
print(plan['explainability']['yield_reasoning'])
pd.DataFrame(plan['fertilizer_recommendation']['fertilizer_recommendations'])"""),
("code", """print('Revenue', plan['revenue_estimation']['gross_revenue_rs'], '| Cost', plan['cost_estimation']['total_cost_rs'], '| Profit', plan['profit_estimation']['net_profit_rs'])
pd.Series(plan['cost_estimation']['cost_breakdown_rs']).plot.pie(figsize=(5,5), autopct='%1.0f%%', title='Cost breakdown'); plt.ylabel(''); plt.show()"""),
("code", """rows = []
for s in plan['profit_sharing']['scenarios']:
    rows.append({'farmer:owner': f"{s['farmer_share_pct']}:{s['owner_share_pct']}", 'owner pays': s['owner_expenses_rs'], 'farmer pays': s['farmer_expenses_rs'],
                 'owner net (produce share)': s['produce_share_mode']['owner_net_rs'], 'farmer net (produce share)': s['produce_share_mode']['farmer_net_rs'],
                 'owner settlement (profit share)': s['profit_share_mode']['owner_final_settlement_rs'], 'farmer settlement (profit share)': s['profit_share_mode']['farmer_final_settlement_rs']})
print('Recommended farmer share:', plan['profit_sharing']['recommended_farmer_share_pct'], '% -', plan['profit_sharing']['recommendation_reason'])
pd.DataFrame(rows)"""),
("code", """plan['responsibility_allocation'], plan['value_sources'], plan['warnings']"""),
],
}

if __name__ == "__main__":
    for name, cells in NB.items():
        nb = nbf.v4.new_notebook()
        nb.cells = [nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src) for kind, src in cells]
        ExecutePreprocessor(timeout=900, kernel_name="python3").preprocess(nb, {"metadata": {"path": "."}})
        nbf.write(nb, name)
        print("built", name)
