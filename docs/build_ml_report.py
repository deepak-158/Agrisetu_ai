"""Builds docs/AgriSetu_ML_Model_Report.pdf from the model reports and figures.

    cd ml/src && python -m agrisetu_ml.report_figures      # figures + training curves (~3 min)
    python docs/build_ml_report.py                          # this PDF
"""
import json
import os

import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REP = os.path.join(ROOT, "ml", "reports")
FIG = os.path.join(REP, "figures")
OUT = os.path.join(ROOT, "docs", "AgriSetu_ML_Model_Report.pdf")

FONT_DIR = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
pdfmetrics.registerFont(TTFont("DV", os.path.join(FONT_DIR, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DVI", os.path.join(FONT_DIR, "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("DVBI", os.path.join(FONT_DIR, "DejaVuSans-BoldOblique.ttf")))
pdfmetrics.registerFont(TTFont("DVM", os.path.join(FONT_DIR, "DejaVuSansMono.ttf")))
from reportlab.pdfbase.pdfmetrics import registerFontFamily  # noqa: E402

registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVBI")

INK, INK2, MUTED, RULE = colors.HexColor("#0b0b0b"), colors.HexColor("#52514e"), colors.HexColor("#898781"), \
    colors.HexColor("#e6e5e1")
ACCENT, ACCENT_BG, GOOD_BG, WARN_BG = colors.HexColor("#1c5cab"), colors.HexColor("#eef4fc"), \
    colors.HexColor("#eaf6ef"), colors.HexColor("#fdf3e3")

S = {
    "body": ParagraphStyle("body", fontName="DV", fontSize=9.6, leading=14, textColor=INK, spaceAfter=6),
    "small": ParagraphStyle("small", fontName="DV", fontSize=8.2, leading=11, textColor=INK2),
    "cap": ParagraphStyle("cap", fontName="DVI", fontSize=8.4, leading=11.5, textColor=INK2, spaceBefore=3,
                          spaceAfter=12),
    "h1": ParagraphStyle("h1", fontName="DVB", fontSize=17, leading=22, textColor=ACCENT, spaceBefore=4,
                         spaceAfter=10, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="DVB", fontSize=12.5, leading=16, textColor=INK, spaceBefore=12,
                         spaceAfter=6, keepWithNext=1),
    "h3": ParagraphStyle("h3", fontName="DVB", fontSize=10.5, leading=14, textColor=INK, spaceBefore=8,
                         spaceAfter=4, keepWithNext=1),
    "bullet": ParagraphStyle("bullet", fontName="DV", fontSize=9.6, leading=14, textColor=INK, leftIndent=14,
                             bulletIndent=4, spaceAfter=3),
    "q": ParagraphStyle("q", fontName="DVB", fontSize=9.6, leading=13.5, textColor=ACCENT, spaceBefore=7,
                        spaceAfter=2),
    "a": ParagraphStyle("a", fontName="DV", fontSize=9.4, leading=13.5, textColor=INK, leftIndent=10,
                        spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=8.4, leading=11, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="DVB", fontSize=8.4, leading=11, textColor=INK),
    "code": ParagraphStyle("code", fontName="DVM", fontSize=8, leading=11, textColor=INK, leftIndent=8,
                           backColor=colors.HexColor("#f4f3f0"), borderPadding=5, spaceBefore=4, spaceAfter=8),
    "title": ParagraphStyle("title", fontName="DVB", fontSize=28, leading=34, textColor=ACCENT, alignment=TA_CENTER),
    "subtitle": ParagraphStyle("subtitle", fontName="DV", fontSize=13, leading=18, textColor=INK2,
                               alignment=TA_CENTER),
    "lead": ParagraphStyle("lead", fontName="DV", fontSize=9.6, leading=14, textColor=INK, spaceAfter=4,
                           keepWithNext=1),
    "contents": ParagraphStyle("contents", fontName="DVB", fontSize=17, leading=22, textColor=ACCENT,
                               spaceAfter=10),
    "toc1": ParagraphStyle("toc1", fontName="DVB", fontSize=10, leading=16, leftIndent=0),
    "toc2": ParagraphStyle("toc2", fontName="DV", fontSize=9, leading=13, leftIndent=14, textColor=INK2),
}

TC = json.load(open(os.path.join(REP, "training_curves.json")))
YR = json.load(open(os.path.join(REP, "yield_model_report.json")))
CR = json.load(open(os.path.join(REP, "crop_model_report.json")))
BT = json.load(open(os.path.join(REP, "real_world_backtest.json")))
TV = json.load(open(os.path.join(REP, "trend_validation.json")))
SW = json.load(open(os.path.join(REP, "sweep_summary.json")))

story = []


class Doc(BaseDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            level = 0 if f.style.name == "h1" else 1
            text = f.getPlainText()
            key = f"k{id(f)}"
            self.canv.bookmarkPage(key)
            self.notify("TOCEntry", (level, text, self.page, key))
            self.canv.addOutlineEntry(text, key, level=level, closed=level > 0)


def on_page(c, d):
    c.saveState()
    c.setFont("DV", 7.5)
    c.setFillColor(MUTED)
    c.drawString(2 * cm, 1.2 * cm, "AgriSetu AI - ML model report")
    c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {d.page}")
    c.setStrokeColor(RULE)
    c.line(2 * cm, 1.5 * cm, A4[0] - 2 * cm, 1.5 * cm)
    c.restoreState()


def P(t, st="body"):
    story.append(Paragraph(t, S[st]))


def H1(t):
    story.append(PageBreak())
    P(t, "h1")


def H2(t):
    P(t, "h2")


def H3(t):
    P(t, "h3")


def B(items):
    for it in items:
        story.append(Paragraph(it, S["bullet"], bulletText="•"))
    story.append(Spacer(1, 4))


def fig(name, caption, width=16.5):
    path = os.path.join(FIG, name) if not os.path.isabs(name) else name
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(path).getSize()
    w = width * cm
    h = w * ih / iw
    if h > 15 * cm:
        h = 15 * cm
        w = h * iw / ih
    story.append(KeepTogether([Image(path, width=w, height=h), Paragraph(caption, S["cap"])]))


def table(rows, widths, header=True, highlight_row=None, zebra=True):
    data = [[Paragraph(str(c), S["cellb" if (header and i == 0) else "cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK2),
          ("LINEBELOW", (0, -1), (-1, -1), 0.5, RULE), ("TOPPADDING", (0, 0), (-1, -1), 3.5),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5), ("LEFTPADDING", (0, 0), (-1, -1), 5)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f0ec")))
    if zebra:
        for i in range(1 + header, len(rows), 2):
            st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#fafaf8")))
    if highlight_row is not None:
        st.append(("BACKGROUND", (0, highlight_row), (-1, highlight_row), ACCENT_BG))
    t.setStyle(TableStyle(st))
    story.append(t)
    story.append(Spacer(1, 10))


def box(text, bg=ACCENT_BG, title=None):
    content = []
    if title:
        content.append(Paragraph(f"<b>{title}</b>", S["body"]))
    content.append(Paragraph(text, S["body"]))
    t = Table([[content]], colWidths=[17 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story.append(t)
    story.append(Spacer(1, 10))


def QA(pairs):
    for q, a in pairs:
        story.append(KeepTogether([Paragraph(f"Q. {q}", S["q"]), Paragraph(a, S["a"])]))


mc = YR["model_comparison"]
tc = TC["training_curve"]
lh = YR["long_horizon_test"]
ted = TC["test_error_distribution"]
full, clim = CR["full"], CR["climate_only"]

# ============================================================================================ title
story.append(Spacer(1, 4.5 * cm))
P("AgriSetu AI", "title")
story.append(Spacer(1, 6))
P("Machine-Learning Model Report", "subtitle")
story.append(Spacer(1, 4))
P("Crop recommendation, yield prediction and the farm-economics engine", "subtitle")
story.append(Spacer(1, 2.2 * cm))
table([["What the model takes", "What the model gives"],
       ["Temperature, rainfall / water (irrigation), soil (type, pH, N, P, K, organic carbon), land size, "
        "state, district, season",
        "Recommended crop, expected production, fertiliser required (Urea / DAP / MOP, bags, schedule), cost, "
        "profit, owner : farmer split and who provides what at each split"]], [8.5, 8.5], zebra=False)
story.append(Spacer(1, 1.5 * cm))
table([["Headline result", "Value"],
       ["Crop recommendation - test accuracy (all inputs / climate only)",
        f"{full['test']['accuracy'] * 100:.2f} % / {clim['test']['accuracy'] * 100:.2f} %"],
       ["Yield prediction - median error on unseen years 2013-15", f"{mc['hist_gradient_boosting']['test']['median_abs_pct_error']} %  (R² = {mc['hist_gradient_boosting']['test']['r2_log']} on log yield)"],
       ["Yield prediction - real-world back-test on recorded 2016-19 state yields",
        f"{BT['median_abs_pct_error']} % median error, {BT['within_20pct']:.0f} % within ±20 %"],
       ["Soybean, Madhya Pradesh: model vs SOPA 2024", "10.67 vs 10.65 q/ha (+0.2 %)"],
       ["All-India sweep: every district × season, irrigated and rain-fed", f"{SW['plans']:,} plans, 0 errors"],
       ["Automated tests on the ML engine", "292 tests + 5 slow tests (retraining, full sweep), all passing"]], [11, 6])
story.append(Spacer(1, 1.2 * cm))
P("Prepared October 2026 · all numbers in this report are produced by the code in <font name='DVM'>ml/</font> "
  "and can be regenerated (Appendix C).", "small")

# ============================================================================================ contents
story.append(PageBreak())
P("Contents", "contents")
toc = TableOfContents()
toc.levelStyles = [S["toc1"], S["toc2"]]
story.append(toc)

# ============================================================================================ 1
H1("1. Problem and objective")
P("Across India, many landowners cannot farm their land (they live in cities, are old, or have other work) "
  "while skilled farmers do not have enough land. Leasing happens informally: nobody knows what the land "
  "will produce, what it will cost, what profit is realistic, or what a fair share is. AgriSetu AI is a "
  "leasing platform with an AI engine that answers those questions for a specific plot.")
H2("1.1 What our guide asked for")
table([["Required input", "How it is taken"],
       ["Temperature", "Season-average temperature (°C); checked against the IMD 1991-2020 normal of the state"],
       ["Water", "Seasonal rainfall (mm) + irrigation source (none / limited / canal / borewell / drip)"],
       ["Soil information", "Soil type, pH, N, P, K (kg/ha, Soil Health Card), organic carbon (%)"],
       ["Land size", "Acres"],
       ["Other (necessary)", "State, district, season (kharif / rabi / zaid); optional local price, rent, own costs"]],
      [4, 13])
table([["Required output", "Where it comes from"],
       ["Expected produce", "Yield model (ML) × plot adjustment × land size"],
       ["Fertiliser required", "Soil-test based ICAR dose → Urea / DAP / MOP kg, bags, cost, timing"],
       ["Profit", "Revenue (production × expected price) − cost of cultivation; plus a bad-year profit"],
       ["Owner : farmer split", "Five standard templates (40/50/60/67/75 % farmer) + any custom ratio; a fair "
                                "split is recommended"],
       ["What the owner provides", "Each template defines which cost heads the owner pays (e.g. 75 % farmer → "
                                   "owner gives land only; 40 % farmer → owner gives land and all inputs)"]],
      [4, 13])
H2("1.2 Design principle")
box("<b>ML predicts the agriculture; transparent calculations compute the money.</b> A model that "
    "\"predicts profit\" directly cannot be checked, and profit depends on prices and costs that change every "
    "year. So machine learning is used where patterns must be learned from data (which crop, how much yield), "
    "and every rupee is computed by a formula from official numbers that anyone can verify.")
P("The full pipeline:", "lead")
table([["Step", "What happens", "Type"],
       ["1  Candidate crops", "Crops actually grown in that district and season (government records)", "Data"],
       ["2  Suitability", "ICAR temperature, water, pH and soil ranges → score 0-100 + limiting factors", "Rules"],
       ["3  Yield", "HistGradientBoosting on 1.08 lakh district-year records → district yield, "
                    "× trend factor × plot adjustment", "<b>ML</b>"],
       ["4  Fertiliser", "ICAR dose adjusted by Soil Health Card class → Urea, DAP, MOP", "Rules"],
       ["5  Cost", "CACP A2+FL cost of cultivation (2026-27), split into 7 cost heads", "Official data"],
       ["6  Revenue & profit", "Production × (MSP × mandi realisation, or your price); bad year = P10 yield + "
                               "price fall", "Calculation"],
       ["7  Ranking", "Risk-adjusted profit per 120 days of land use; top pick must be established locally",
        "Calculation"],
       ["8  Sharing", "5 templates × 2 settlement modes; fair split = most equal return on contribution",
        "Calculation"],
       ["(side)  Crop classifier", "Kaggle crop-recommendation model shown as a second opinion", "<b>ML</b>"]],
      [3.3, 11.2, 2.5])

# ============================================================================================ 2
H1("2. Data")
P("All data is real and public. Nothing is synthetic. One public dataset was found to contain fabricated "
  "columns, and those columns were excluded (2.3).")
table([["Dataset", "Source", "Size", "Used for"],
       ["District crop production 1997-2015", "data.gov.in (Ministry of Agriculture)",
        "2.46 lakh rows, 640+ districts", "Yield target and history features"],
       ["Sub-division monthly rainfall 1901-2015", "IMD via data.gov.in", "36 sub-divisions × 115 years",
        "Seasonal rainfall and anomalies"],
       ["District rainfall normals", "IMD", "641 districts", "Local normal; plot rain → anomaly"],
       ["Station temperature normals 1991-2020", "IMD (climate tables)", "19 states", "Input plausibility check"],
       ["State crop yield 1997-2020", "Kaggle (from Ministry data)", "State × crop × year",
        "Recent trend factor only"],
       ["Crop recommendation", "Kaggle", "2,200 rows, 22 crops", "Model 1 (crop classifier)"],
       ["MSP, A2+FL cost 2026-27", "PIB / CACP", "21 crops", "Price and cost"],
       ["Mandi prices (Sep 2026)", "Agmarknet (via farmer.in, CommodityOnline)", "19 MSP crops",
        "Realistic selling price"]],
      [4.2, 4.4, 3.6, 4.8])
H2("2.1 Cleaning the yield data")
B(["Crop names standardised (e.g. \"Arhar/Tur\" → arhar) and limited to 21 crops that have an MSP or a "
   "reliable price.",
   "<b>Units converted:</b> rice is recorded as milled rice and converted to paddy (÷ 0.67); cotton is recorded "
   "in bales of lint and converted to kapas (seed cotton) in quintals; sugarcane in tonnes.",
   "Rows with tiny area (&lt; 20 ha) removed; they give unstable yields.",
   "Recording errors removed: per crop, yields below the 0.5th or above the 99.5th percentile are dropped.",
   "Seasons mapped (Autumn → kharif, Winter → rabi, Summer → zaid; sugarcane is \"Whole Year\").",
   "<b>'Winter' rice is kharif rice.</b> In the government data, aman / aghani paddy (transplanted Jun-Aug, harvested "
   "Nov-Dec) is labelled 'Winter' - 73-80 % of the rice area of Assam, Bihar, Odisha and West Bengal. It is relabelled "
   "kharif (an early version treated it as rabi and lost most of eastern India's paddy - found by the all-India sweep, §6.2).",
   "Whole series with physically impossible yields removed (sugarcane below 20 t/ha, potato below 5 t/ha - e.g. "
   "Chhattisgarh sugarcane recorded at 2-3 t/ha, a unit error).",
   "Result: <b>108,437 district × crop × season × year records</b>, 644 districts, 33 states/UTs, 21 crops "
   "(1998-2015; 1997 rows have no history and are dropped)."])
H2("2.2 Leakage-safe features")
P("For every row, history features are computed only from <b>earlier years</b> (the series is shifted by one "
  "year before any rolling mean). A unit test checks this row by row. Without this, the model would see "
  "the answer and the test score would be meaningless.")
H2("2.3 A data-quality finding")
box("The popular Kaggle <i>state crop yield</i> file has <b>Fertilizer</b> and <b>Pesticide</b> columns that "
    "are not real measurements: Fertilizer ÷ Area is the same number for every crop and every state within a "
    "year (e.g. 95.17 kg/ha in 1997), i.e. Area × a national constant. They were excluded. Only Area and Production (which match government data) are used, "
    "and only to compute a recent trend factor.", bg=WARN_BG, title="Fabricated columns detected and removed")

# ============================================================================================ 3
H1("3. Model 1 - Crop recommendation (classifier)")
H2("3.1 Data and set-up")
au = CR["dataset_audit"]
P(f"Kaggle crop-recommendation dataset: <b>{au['rows']:,} rows, {au['classes']} crops, exactly "
  f"{au['rows_per_class']} rows per crop</b>, {au['missing_values']} missing values, {au['duplicate_rows']} "
  "duplicates. Inputs: N, P, K, temperature, humidity, pH, rainfall. Two variants were trained:")
B(["<b>Full</b> - all 7 inputs.",
   "<b>Climate only</b> - temperature, humidity, pH, rainfall (for users without a soil test)."])
P("Method: an 80 / 20 stratified split. The 80 % part is used for <b>5-fold stratified cross-validation</b> "
  "of 7 algorithms; the best one (highest mean F1, tie → lowest variance) is trained on the 80 % and "
  "scored <b>once</b> on the untouched 20 % test set. The deployed model is then refitted on all rows.")
table([["Algorithm", "Settings"],
       ["Logistic Regression", "standardised inputs, max_iter 3000"],
       ["K-Nearest Neighbours", "k = 5, standardised"],
       ["SVM (RBF kernel)", "C = 10, gamma = scale, standardised"],
       ["Decision Tree", "default (fully grown)"],
       ["Random Forest", "300 trees"],
       ["Gaussian Naive Bayes", "default"],
       ["XGBoost", "300 trees, learning rate 0.1, max depth 5"]], [5, 12])
H2("3.2 Results")
names = {"logistic_regression": "Logistic Regression", "knn": "KNN", "svm_rbf": "SVM (RBF)",
         "decision_tree": "Decision Tree", "random_forest": "Random Forest", "naive_bayes": "Naive Bayes",
         "xgboost": "XGBoost"}
rows = [["Algorithm", "Full: CV accuracy", "Full: CV F1", "Climate only: CV accuracy", "Climate only: CV F1"]]
for a, n in names.items():
    f, c = full["cv_comparison"][a], clim["cv_comparison"][a]
    rows.append([n, f"{f['cv_accuracy'] * 100:.2f} % ± {f['cv_accuracy_std'] * 100:.1f}", f"{f['cv_f1_macro']:.4f}",
                 f"{c['cv_accuracy'] * 100:.2f} % ± {c['cv_accuracy_std'] * 100:.1f}", f"{c['cv_f1_macro']:.4f}"])
table(rows, [3.6, 3.6, 2.5, 4.3, 3])
fig("c1_algorithm_comparison.png", "Figure 3.1 - Mean 5-fold cross-validation accuracy of the 7 algorithms "
    "(error bar = standard deviation across folds). The selected algorithm is blue.")
table([["Final test (untouched 20 %, 440 rows)", "Accuracy", "Precision (macro)", "Recall (macro)", "F1 (macro)"],
       [f"Full - {names[full['selected']]}", f"{full['test']['accuracy'] * 100:.2f} %",
        f"{full['test']['precision_macro'] * 100:.2f} %", f"{full['test']['recall_macro'] * 100:.2f} %",
        f"{full['test']['f1_macro'] * 100:.2f} %"],
       [f"Climate only - {names[clim['selected']]}", f"{clim['test']['accuracy'] * 100:.2f} %",
        f"{clim['test']['precision_macro'] * 100:.2f} %", f"{clim['test']['recall_macro'] * 100:.2f} %",
        f"{clim['test']['f1_macro'] * 100:.2f} %"]], [5.4, 2.6, 3.2, 3, 2.8])
fig("c2_learning_curves.png", "Figure 3.2 - Learning curves (accuracy vs number of training rows, 5-fold CV, "
    "band = ±1 standard deviation). Naive Bayes reaches ~99 % with only 400 rows. Random Forest (climate only) "
    "keeps improving up to ~1,500 rows and fits the training data perfectly (100 %), so its gap to the CV "
    "curve (~4 points) is the amount of overfitting.")
lc = TC["learning_curve_crop"]
P(f"Reading the learning curves: with all inputs, cross-validation accuracy is already "
  f"{lc['full']['cv_acc'][1] * 100:.1f} % at {lc['full']['rows'][1]} rows and flat after that, so more data "
  "would not help. The climate-only Random Forest rises from "
  f"{lc['climate_only']['cv_acc'][0] * 100:.1f} % ({lc['climate_only']['rows'][0]} rows) to "
  f"{lc['climate_only']['cv_acc'][-1] * 100:.1f} % ({lc['climate_only']['rows'][-1]} rows) and is levelling off.")
fig(os.path.join(REP, "crop_confusion_climate_only.png"),
    "Figure 3.3 - Confusion matrix on the test set (climate-only model). Each row is the true crop, each column "
    "the predicted crop; numbers off the diagonal are mistakes. The lowest F1 scores are for orange, "
    "pomegranate and papaya (Figure 3.4).", width=14)
fig("c3_f1_per_crop.png", "Figure 3.4 - F1 score per crop (climate-only model, test set).", width=14)
pi_f, pi_c = full["permutation_importance"], clim["permutation_importance"]
P("<b>Feature importance</b> (permutation importance = fall in test accuracy when one input is shuffled): "
  "full model - " + ", ".join(f"{k} {v:.2f}" for k, v in pi_f.items()) + "; climate-only model - "
  + ", ".join(f"{k} {v:.2f}" for k, v in pi_c.items()) + ". Humidity and rainfall separate crops best; "
  "temperature and pH matter less.")
H2("3.3 Critical analysis - why this model is only a \"second opinion\"")
box("99.5 % accuracy looks excellent but must not be over-sold. The dataset has exactly 100 rows per crop, "
    "N/P/K values in an undocumented 0-140 scale (Soil Health Cards use 0-600+ kg/ha), and Naive Bayes - which "
    "assumes features are independent - wins. That pattern suggests the rows were generated independently per "
    "crop from simple distributions. The model therefore learns the dataset, not real farms. In AgriSetu the "
    "crop is chosen by profit using real district data (Model 2); this classifier is shown only as a second "
    "opinion and warns when inputs are outside its training range.", bg=WARN_BG, title="Honest limitation")

# ============================================================================================ 4
H1("4. Model 2 - Yield prediction (the main model)")
H2("4.1 What exactly is predicted")
P("Target: yield in the farmer's unit (quintal per hectare; tonnes for sugarcane) of a district × crop × season "
  "× year. Yields span 0.5 to 900+ q/ha across crops, and errors are proportional (10 % of a big yield is "
  "more quintals than 10 % of a small one), so the model works on <b>log(yield)</b>.")
P("The model does not predict the yield from scratch. It predicts the <b>change from a reference</b>:")
story.append(Paragraph("target = log(yield) − ref,     ref = last recorded log-yield of this district-crop-season "
                       "(fallbacks: district history → state history → national crop median)", S["code"]))
P("This residual set-up is important. A model trained on the raw yield had to re-learn that \"Punjab wheat is "
  "high\" from scratch and could not beat the simple baseline \"same as last year\". Predicting the change "
  "from the reference lets the trees spend all their capacity on what changes from year to year.")
H2("4.2 Features (19)")
table([["Group", "Features", "Meaning"],
       ["Categorical (3)", "crop, season, state", "Native categorical splits in the trees"],
       ["District history (8)", "hist_mean, hist_std, lag1, lag2, lag_mean3, slope5, n_hist, years_since_last",
        "Long-run mean and spread, last two years, 3-year mean, 5-year trend slope, number of past records, gap"],
       ["State history (2)", "state_hist_mean, state_lag1", "Area-weighted state yield in earlier years"],
       ["Scale (1)", "log_area", "Large areas are averages over many farms (less noisy)"],
       ["Rainfall (4)", "rain_season, rain_monsoon, rain_season_anom, rain_monsoon_anom",
        "Seasonal and Jun-Sep rainfall of the IMD sub-division, and % deviation from normal"],
       ["Reference (1)", "ref", "The base the target is measured from"]], [3.3, 6.2, 7.5])
H2("4.3 Time-based split (no random split)")
ds = YR["dataset"]
table([["Part", "Years", "Rows", "Purpose"],
       ["Train", "1998-2010", f"{ds['train_rows']:,}", "Fit the models"],
       ["Validation", "2011-2012", f"{ds['val_rows']:,}", "Choose the model, build uncertainty bands"],
       ["Test", "2013-2015", f"{ds['test_rows']:,}", "Final score - never used for any decision"]],
      [3, 3, 3, 8])
P("A random split would put rows from 2014 in training and 2013 in test; neighbouring years and districts "
  "share weather, so the model would look better than it is. In use, the model always predicts a future "
  "season, so the test also has to be future years.")
H2("4.4 Algorithms and hyperparameters")
table([["Model", "Key settings", "Train time"],
       ["Naive: same as last year", "prediction = ref", "-"],
       ["Naive: 3-year average", "prediction = mean of last 3 records", "-"],
       ["Ridge regression", "one-hot categories, standardised numbers, alpha = 1", f"{mc['ridge']['train_seconds']} s"],
       ["Random Forest", "250 trees, min 3 samples per leaf, 50 % features per split",
        f"{mc['random_forest']['train_seconds']} s"],
       ["<b>HistGradientBoosting</b>", "<b>700 iterations, learning rate 0.05, 63 leaves per tree, min 30 samples per "
                                       "leaf, L2 = 1.0, loss = absolute error, native categorical features</b>",
        f"{mc['hist_gradient_boosting']['train_seconds']} s"],
       ["XGBoost", "700 trees, learning rate 0.05, depth 7, subsample 0.8, col-sample 0.8, absolute-error objective",
        f"{mc['xgboost']['train_seconds']} s"]], [4, 10.5, 2.5], highlight_row=5)
P("<b>Why absolute-error loss?</b> Yield data has heavy tails (crop failures, recording errors). Squared error "
  "would let a few disasters dominate training; absolute error targets the median and is robust to them.")

H2("4.5 Training curve - the \"epoch\" question")
box("Tree models have no epochs. An epoch (one full pass over the data, repeated many times) belongs to neural "
    "networks trained by gradient descent. Gradient boosting builds the model by adding one tree per "
    "<b>iteration</b>; each new tree corrects the remaining errors of the previous ones. Plotting the error "
    "after every iteration gives exactly the same kind of curve as an epoch curve, and is read the same way.",
    title="Epochs vs boosting iterations")
fig("y1_training_curve.png", "Figure 4.1 - Mean absolute error (log yield) after each boosting iteration on the "
    "training, validation and test years.")
a1, ab, ae = tc["mae_log_at_1"], tc["mae_log_at_best"], tc["mae_log_at_end"]
table([["", "Iteration 1", f"Iteration {tc['best_validation_iteration']} (best validation)",
        f"Iteration {tc['iterations_total']} (final)"],
       ["Train MAE (log)", a1["train"], ab["train"], ae["train"]],
       ["Validation MAE (log)", a1["validation"], ab["validation"], ae["validation"]],
       ["Test MAE (log)", a1["test"], ab["test"], ae["test"]]], [4, 3.5, 5, 4.5])
P("How to read it:", "lead")
B([f"<b>Training error keeps falling</b> ({a1['train']} → {ae['train']}): the trees keep memorising more "
   "detail of the training years.",
   f"<b>Validation error is lowest at iteration {tc['best_validation_iteration']}</b> ({ab['validation']}) and "
   f"then rises slightly to {ae['validation']} (+{(ae['validation'] / ab['validation'] - 1) * 100:.1f} %). "
   "This is mild overfitting: what is learned after that point does not carry over to new years.",
   f"<b>The test curve is flat</b>: {ab['test']} at iteration {tc['best_validation_iteration']} and "
   f"{ae['test']} at {tc['iterations_total']}. After ~50 iterations nothing more is learned that carries over to "
   "new years.",
   "The large gap between the training and validation curves shows that year-to-year yield variation "
   "(weather, pests, prices) cannot be learned from history - it is noise for this model."])
P("<b>Early stopping.</b> scikit-learn's automatic early stopping was active: it holds out a <i>random</i> 10 % "
  "of the training rows and stops when that score stops improving. It never stopped (all 700 iterations ran) "
  "because a random hold-out contains the same years as training and keeps improving. Our time-based "
  "validation shows that this extra improvement does not transfer to new years. A good improvement would be "
  "early stopping on the time-based validation set (≈ 50-100 iterations): the model would be smaller and "
  "faster with practically the same accuracy.")

H2("4.6 Learning curve")
fig("y2_learning_curve.png", "Figure 4.2 - Median % error on validation and test years when the model is "
    "trained on 5 % ... 100 % of the training rows.")
lcy = TC["learning_curve_yield"]
P(f"The error is practically the same with {lcy['train_rows'][0]:,} rows ({lcy['validation_median_pct'][0]} % "
  f"on validation) as with {lcy['train_rows'][-1]:,} rows ({lcy['validation_median_pct'][-1]} %). The model "
  "is <b>not limited by the amount of data</b> but by the information in the features: most of the "
  "predictable part of a yield is the district's own history, which even a small sample captures. More rows "
  "of the same kind will not help; new kinds of information would - district-level weather, satellite "
  "vegetation indices (NDVI), irrigation share, seed variety.")

H2("4.7 Model comparison and selection")
rows = [["Model", "Val: median % error", "Test: median % error", "Test: within ±20 %", "Test: RMSE (log)",
         "Test: R² (log)", "Test: MAE q/ha"]]
order = ["naive_last_year", "naive_3yr_average", "ridge", "random_forest", "hist_gradient_boosting", "xgboost"]
labels = {"naive_last_year": "Naive: last year", "naive_3yr_average": "Naive: 3-yr average", "ridge": "Ridge",
          "random_forest": "Random Forest", "hist_gradient_boosting": "HistGradientBoosting", "xgboost": "XGBoost"}
for k in order:
    v, t = mc[k]["val"], mc[k]["test"]
    rows.append([labels[k], f"{v['median_abs_pct_error']} %", f"{t['median_abs_pct_error']} %",
                 f"{t['within_20pct']} %", t["rmse_log"], t["r2_log"], t["mae_q_per_ha"]])
table(rows, [3.6, 2.4, 2.4, 2.3, 2.1, 2.1, 2.1], highlight_row=5)
fig("y5_model_comparison.png", "Figure 4.3 - Median absolute % error on the test years. Lower is better.")
hg, n3 = mc["hist_gradient_boosting"]["test"], mc["naive_3yr_average"]["test"]
P("Selection rule: lowest validation RMSE (log) - HistGradientBoosting. Honest reading of the test years: for "
  f"<b>next-season</b> forecasts it <b>ties</b> the best naive baseline on median error ({hg['median_abs_pct_error']} % "
  f"vs {n3['median_abs_pct_error']} %) and is better on RMSE ({hg['rmse_log']} vs {n3['rmse_log']}), R² and the share "
  "within ±20 %. District yield history already explains most of next year's yield. The model earns its place "
  "where deployment needs it: forecasting many years after the last record, especially after a bad year "
  "(§4.11: 33.9 % vs 61.8 % error for 'same as the last record'), and on the real 2016-19 yields (§4.13).")

H2("4.8 Accuracy in detail")
fig("y3_pred_vs_actual.png", "Figure 4.4 - Predicted vs actual yield for all 10,872 test rows (log-log). "
    "Points between the dashed lines are within ±20 %.", width=12.5)
fig("y4_error_distribution.png", "Figure 4.5 - Distribution of % errors on the test set.")
table([["Test-set error statistic", "Value"],
       ["Median absolute % error", f"{ted['median_abs_pct']} %"],
       ["Within ±10 % / ±20 % / ±30 %", f"{ted['within_10pct']} % / {ted['within_20pct']} % / {ted['within_30pct']} %"],
       ["Median bias", f"{ted['median_bias_pct']:+} %  (no systematic over- or under-prediction)"],
       ["Error by year", ", ".join(f"{y}: {e} %" for y, e in TC["test_error_by_year"].items())],
       ["R² on log yield", f"{mc['hist_gradient_boosting']['test']['r2_log']}"]], [7, 10])
P("The long right tail (errors of +100 % and more) are <b>crop failures</b>: drought or flood years in which "
  "the actual yield collapsed and no history-based model could have known. That is why AgriSetu shows a "
  "<b>bad-year profit</b> (P10 yield) next to the expected profit.")
fig("y6_error_by_crop.png", "Figure 4.6 - Median % error by crop on the test years.", width=14)
pc = YR["test_per_crop"]
best4 = sorted(pc, key=lambda c: pc[c]["median_abs_pct_error"])[:4]
worst4 = sorted(pc, key=lambda c: -pc[c]["median_abs_pct_error"])[:4]
P("Irrigated, stable crops are predicted best (" + ", ".join(f"{c} {pc[c]['median_abs_pct_error']} %" for c in best4) +
  "); mostly rain-fed crops are hardest (" + ", ".join(f"{c} {pc[c]['median_abs_pct_error']} %" for c in worst4) +
  ") because their yield swings with the monsoon.")
H2("4.9 Which inputs matter")
fig("y7_feature_importance.png", "Figure 4.7 - Permutation importance on the test set.")
P("History dominates: the reference yield and last year's yield carry most of the signal. Rainfall features "
  "add almost nothing. This is an honest finding, not a bug: the only historical rainfall available for every "
  "year is at IMD sub-division level (36 regions for the whole country), which is too coarse to explain "
  "district yields. District-level daily weather is the most valuable future addition.")

H2("4.10 Uncertainty: P10-P90 range")
P("Each prediction comes with a low (P10) and high (P90) value using <b>split-conformal prediction</b>: the "
  "10th and 90th percentile of the model's own errors on the validation years, per crop, are added to the "
  "prediction. On the untouched test years the 80 % band covered "
  f"<b>{YR['uncertainty_band_p10_p90_coverage_on_test_pct']:.0f} %</b> of the actual yields (target 80 %), "
  "i.e. the range is slightly too narrow - stated openly in the plan. The P10 yield drives the bad-year profit.")

H2("4.11 The deployment problem and the normal-year model")
P("District data ends in 2015, but a plan is made for 2026. The model above predicts the <i>next</i> season "
  "from the last one; 11 years later, \"change from the last record\" is the wrong frame. A real user test "
  "exposed this: Sehore's last soybean record is 2013, the excess-rain disaster year (4.8 q/ha), and the "
  "model anchored on it.")
P("Fix: a second <b>normal-year model</b> (same algorithm and settings) that predicts from the <b>median of "
  "the last 5 records</b> and does not see the single last record. It is used whenever the season to plan is "
  "≥ 3 years after the last record - always in deployment. It was tested on a long-horizon set: history only "
  "up to 2008, forecast 2013-15.")
fig("y8_long_horizon.png", "Figure 4.8 - Long-horizon test (history ≤ 2008, forecasts for 2013-15).")
la, lb = lh["all"], lh["last_record_was_a_bad_year"]
P(f"Overall both models score {la['normal_year_model']['median_abs_pct_error']} %. Where the last record was "
  f"a bad year ({lb['rows']:,} rows) the normal-year model is clearly better: "
  f"{lb['normal_year_model']['median_abs_pct_error']} % vs {lb['next_season_model']['median_abs_pct_error']} % "
  "for the next-season model and "
  f"{lb['naive_last_record']['median_abs_pct_error']} % for the naive 'last record'. "
  "This is exactly the deployment situation.")
P("<b>Limit on the model's change.</b> The normal-year model was trained to forecast one season ahead. Used 10+ "
  "years later, a steep 2010-14 rise can be extrapolated too far (the all-India sweep found Coimbatore maize at "
  "+60 % over its own base). Its change versus the 5-record median is therefore limited to ±30 %; on the "
  f"long-horizon test this leaves the median error unchanged ({la['normal_year_model']['median_abs_pct_error']} %).")
P("<b>Plausible-range cap.</b> No expected yield may exceed the highest yield recorded for that crop: the 99.5th "
  "percentile of all district records 1998-2015, raised to 1.15 × the best state record of 2016-20 where yields have "
  "grown since (Tamil Nadu maize reached 92 q/ha in 2017). A capped value is reported with a warning.")

H2("4.12 Trend factor (2015 → today)")
P("District data ends in 2015, and yields changed after that. The factor that brings a forecast to today went "
  "through three versions, each found wrong by a real check:")
B(["<b>v1 - all seasons together:</b> state yield 2016-20 ÷ 2009-14. A Purnia user test showed Bihar <i>kharif</i> "
   "maize inflated by a third because <i>rabi</i> maize had boomed (≈38 → 74 q/ha) while kharif fell (≈26 → 22).",
   "<b>v2 - per season</b> where a crop grows in several seasons. The all-India sweep then showed Odisha and Bihar "
   "kharif paddy ~37 % too high: the ratio's old window (2009-14) differs from the model's base (median of the last "
   "5 records, mostly 2011-15), and the model already carries part of the recent slope - trend counted twice.",
   "<b>v3 - calibrated against the model (deployed):</b> factor = recorded 2016-20 state yield of the same crop and "
   "season ÷ the model's own state-level forecast without any factor; only where the crop covers ≥ 20,000 ha a "
   "year, clipped to 0.6-1.6; elsewhere v2 is used. The ML still decides how districts differ from each other; the "
   "state level is anchored to what was actually harvested recently."])
P("Validation: every version was built from 2016-18 only and used to predict the recorded 2019 yield of "
  f"{TV['pairs']} state × crop × season combinations (≥ 50,000 ha) - data none of them saw.")
fig("y10_trend_validation.png", "Figure 4.9 - Error on held-out 2019 yields for each version of the factor.",
    width=13)
table([["Held-out 2019 check", "Median % error", "Median bias", "Within ±20 %"]] +
      [[n, f"{TV[k]['median_abs_pct_error']} %", f"{TV[k]['median_bias_pct']} %", f"{TV[k]['within_20pct']} %"]
       for k, n in (("no_trend", "No factor"), ("all_season_trend", "v1 all seasons"),
                    ("season_ratio_trend", "v2 per season"), ("with_trend", "v3 calibrated (deployed)"))],
      [6, 3.5, 3.5, 4], highlight_row=4)
H2("4.13 Real-world back-test")
P(f"The deployed pipeline (history ≤ 2015, no trend factor) predicted the recorded 2016-19 yields of the "
  f"{BT['pairs']} largest state-crop pairs - data the model never saw.")
fig("y9_backtest_2016_19.png", "Figure 4.10 - Back-test: recorded 2016-19 state yields vs model predictions.",
    width=12.5)
table([["Back-test result", "Value"],
       ["Median absolute % error", f"{BT['median_abs_pct_error']} %"],
       ["Within ±20 %", f"{BT['within_20pct']} %"],
       ["Median bias", f"{BT['median_bias_pct']} % (yields kept rising; the trend factor corrects this)"],
       ["Soybean, Madhya Pradesh", "model 10.67 q/ha vs SOPA 2024: 10.65 q/ha (+0.2 %)"],
       ["Soybean, India", "model 11.15 q/ha vs SOPA 2024: 10.63 q/ha (+4.9 %)"],
       ["Mustard, India", "model 14.78 vs SEA 2025-26: 12.71 q/ha (+16 %, known deviation: Rajasthan has no "
                          "post-2015 district data)"]], [5, 12])

# ============================================================================================ 5
H1("5. From yield to money: fertiliser, economics and sharing")
P("These parts are deliberately <b>not</b> machine learning. They are short, transparent formulas built on "
  "official numbers, so every value can be checked by hand.")
H2("5.1 Plot adjustment and suitability")
P("Suitability = product of factor scores for temperature, water (rain + irrigation), pH and soil type, each "
  "1.0 inside the ICAR/SAU optimum range and falling outside it (0-100). District yields are averages over "
  "many farms, and a typical farm scores about 0.85, so <b>plot yield = district yield × (score / 0.85)</b>, "
  "kept within 0.5-1.10.")
P("Crops that outlive one season (> 150 days: arhar, cotton, sugarcane) are judged on the normal rain of every "
  "month they stand in the field (IMD district monthly normals) and on irrigation over their whole duration. Spring "
  "sugarcane was earlier judged on March-May rain alone - suitability 28 with canal water, yield halved - found by "
  "the all-India sweep.")
H2("5.2 Fertiliser")
B(["Start from the ICAR recommended dose of N, P<sub>2</sub>O<sub>5</sub>, K<sub>2</sub>O (kg/ha) for the crop.",
   "Adjust by the Soil Health Card class of each nutrient: <b>low +25 %, medium 0, high −25 %</b>.",
   "P<sub>2</sub>O<sub>5</sub> from DAP (18-46-0, which also supplies N), remaining N from Urea (46 % N), "
   "K<sub>2</sub>O from MOP (60 %).",
   "Bags (Urea 45 kg ₹266.50, DAP 50 kg ₹1,350, MOP 50 kg ₹1,700) and a split schedule; legumes get all N at "
   "sowing plus Rhizobium."])
H2("5.3 Cost, price, profit")
B(["Cost = CACP A2+FL cost of cultivation 2026-27 (PIB), split into seeds, fertiliser, pesticide, labour, "
   "irrigation, machinery, other; the fertiliser head comes from 5.2. Users can override any head.",
   "Costs per hectare rise with productivity but less than proportionally: the non-fertiliser heads are scaled by "
   "(expected yield ÷ all-India yield)<super>0.5</super>, limited to 0.6-1.4. The 0.5 comes from CACP state costs "
   "(maize: Jharkhand ₹24.7k vs Bihar ₹32.3k per ha at ~20 vs 36 q/ha; paddy: UP ₹58k vs Punjab ₹76k at ~40 vs 65 "
   "q/ha). With one all-India cost, 31 % of districts' main crops looked loss-making in the sweep; now 7 %.",
   "Price = MSP 2026-27 × <b>mandi realisation</b> (e.g. jowar 0.92, soybean 0.82, maize 0.80) from Sep 2026 "
   "mandi data; crops trading above MSP or procured at MSP stay at 1.0. A user's own price always wins.",
   "Profit = production × price − cost. <b>Bad-year profit</b> = P10 yield and a crop-specific price fall. "
   "<b>Break-even</b> price and yield are reported.",
   "Ranking = 0.5 × profit + 0.5 × bad-year profit, per 120 days of land use (so a 330-day sugarcane crop is "
   "compared fairly with 4-month crops). The top pick must cover ≥ 5 % of the local area."])
H2("5.4 Owner : farmer split")
table([["Farmer : owner", "Owner provides", "Farmer provides"],
       ["40 : 60", "Land, seeds, fertiliser, pesticides, irrigation, machinery, other", "Labour"],
       ["50 : 50", "Land, irrigation, 50 % of seeds / fertiliser / pesticides / other", "Labour, machinery, other 50 %"],
       ["60 : 40", "Land, irrigation, 50 % fertiliser", "Labour, machinery, seeds, pesticides, 50 % fertiliser"],
       ["67 : 33", "Land, irrigation", "Everything else"],
       ["75 : 25", "Land only", "Everything"]], [3, 7, 7])
P("Two settlement modes: <b>produce share</b> (gross produce split by the ratio, each side bears what it paid) "
  "and <b>profit share</b> (revenue first repays each side's expenses, then net profit is split). The "
  "recommended split is the one where both sides get the most similar return on what they contribute "
  "(land valued at local lease rent, labour at wage value). If no split is profitable for both, the plan says so.")
H2("5.5 Worked example (user test case)")
P("Sehore (MP), kharif, 5 acres, black soil, borewell, 30 °C, pH 7.2, soybean, 75 : 25 split, default price:")
table([["Output", "Value"],
       ["Expected yield", "4.06 q/acre (10.0 q/ha; MP recorded 10.65) → 20.3 q in total (range 14.8-30.4 q)"],
       ["Price used", "₹4,681/q = MSP ₹5,708 × 0.82 (Indore mandi, Sep 2026)"],
       ["Net profit", "₹17,798 (₹3,560/acre, ROI 23 %); bad year −₹18,330"],
       ["Break-even", "price ₹3,804/q or yield 3.3 q/acre"],
       ["75 : 25 split", "owner gives land only and nets ₹23,756; farmer pays ₹77,225 and nets −₹5,958 (₹20,884 "
                         "take-home if the family does the labour)"],
       ["AI recommendation", "40 % farmer (owner finances the inputs) - 75 : 25 on a thin-margin crop leaves the "
                             "farmer without income"]], [4, 13])

# ============================================================================================ 6
H1("6. Testing and validation")
table([["Test group", "Tests", "What it proves"],
       ["Data integrity", "24", "Raw files complete; unit conversions; no future leakage (row by row); district "
                               "normal matching covers 99.8 % of cropped area"],
       ["All-India sweep", "5 (+1 slow)", "60 random district-seasons every run (full sweep in the slow suite): no errors, "
                                          "yields inside the plausible range, ML change ≤ ±30 %, profits plausible"],
       ["Models", "34", "Artefacts load; accuracy thresholds; beats both baselines; long-horizon and back-test "
                        "thresholds; P10 ≤ mean ≤ P90 for all crops; drought lowers yield"],
       ["Property-based (hypothesis)", "9 × 120-150 random cases",
        "Fertiliser monotonic in soil N; profit = revenue − cost; money conserved in every split; no crash on "
        "any valid farm"],
       ["Type-confusion fuzzing", "39 (~520 random wrong-type inputs)",
        "Any junk input gives a plan or a clean error, never a crash"],
       ["Reference audit", "83", "Every MSP, cost, fertiliser price, rainfall / temperature normal, rent and mandi "
                                 "price factor matches its published source"],
       ["Validation & API", "59", "26 kinds of bad values rejected; all endpoints; no HTTP 500"],
       ["Engine regression", "39", "Real user cases pinned (Sehore soybean, Purnia maize, loss case, rare-crop rule, "
                                   "prices) and every sweep finding"],
       ["Slow", "5", "Retrain both models from raw data, re-run every back-test and the full all-India sweep"]], [4.2, 3.6, 9.2])
P("<b>Total: 292 fast tests + 5 slow tests (full retraining, back-tests, all-India sweep), all passing.</b> Bugs "
  "found and fixed include rainfall normals 20 %+ off in 47 % of districts, temperature normals up to 4.5 °C off, "
  "seven input fields that crashed on wrong types, jowar priced at full MSP although mandis pay ~8 % less, and the "
  "seven findings of the all-India sweep below.")

H2("6.2 All-India sweep")
P("Individual test cases kept finding errors that the average scores hid (each district is a small part of the "
  "national median). So the whole engine was run for <b>every district × season in the data, once irrigated and once "
  f"rain-fed: {SW['plans']:,} farm plans and {SW['crop_evaluations']:,} crop evaluations</b>, with typical inputs "
  "(state-dominant soil, IMD temperature and rainfall normals, pH 7). Every result was checked automatically:")
table([["Check", "What is flagged"],
       ["Y1", "State-level forecast vs the recorded 2016-20 state yield of the same crop and season off by > 25 %"],
       ["Y2", "The model's change vs the district's own last-5 median beyond ±40 %"],
       ["Y3", "Plot yield above the plausible maximum (+15 %) or far below anything recorded"],
       ["P1", "Profit above ₹60,000 per acre per season for a field crop, or ROI above 250 %"],
       ["P2", "The district's main crop (≥ 50 % of the season's area) loses money in a normal year"],
       ["R1", "A minor crop (< 10 %) is the top pick while one crop covers ≥ 50 % (review, not an error)"],
       ["E1", "Any crash"]], [2, 15])
table([["Problem found by the sweep", "Fix", "Effect"],
       ["'Winter' (aman) rice treated as rabi - most of eastern India's paddy missing", "Relabelled kharif",
        "+1,600 records; Bihar/Odisha kharif paddy now from the main crop"],
       ["Spring sugarcane judged on Mar-May rain only", "Whole-life rain and irrigation for crops > 150 days",
        "Main crops losing money 486 → 253"],
       ["Unit errors (Chhattisgarh sugarcane 2-3 t/ha)", "Impossible series removed", "-"],
       ["Trend counted twice / window mismatch (Odisha paddy +37 %)", "Factor calibrated against the model",
        f"Held-out 2019 error {TV['season_ratio_trend']['median_abs_pct_error']} → {TV['with_trend']['median_abs_pct_error']} %"],
       ["ML extrapolation (Coimbatore maize +60 %)", "Normal-year change limited to ±30 %", "Y2 flags 283 → 0"],
       ["Yields above anything recorded", "Plausible-range cap", "Y3 flags 28 → 17"],
       ["One all-India cost per hectare", "Cost scales with yield (elasticity 0.5)", "Main crops losing money 281 → 109 (7 %)"]],
      [6.3, 5.2, 5.5])
fl = SW["flags_by_check"]
P(f"Final sweep: <b>0 errors</b>; state-level forecasts within 25 % of the recorded 2016-20 yield in "
  f"{SW['state_level_within_25pct']} % of {SW['state_level_pairs_compared']} large state-crop-seasons (this is "
  "expected after calibration - the independent check is the held-out 2019 test in §4.12); flags left: Y3 "
  f"{fl.get('Y3', 0)}, P1 {fl.get('P1', 0)}, P2 {fl.get('P2', 0)}, R1 {fl.get('R1', 0)}. Reviewed: the remaining P2 cases "
  "are crops that really earn little on paper - Odisha mustard (3-4 q/ha), western-Rajasthan bajra, hill maize in "
  "J&K, Sikkim and Arunachal - where cost includes family labour at wage value and straw/fodder is not counted. "
  "R1 cases are mostly real economics (e.g. moong above bajra in Jhunjhunu, where bajra sells 28 % below MSP). The "
  "remaining Y3/P1 cases come from one known limitation (next section). A sample of the sweep runs in every test "
  "run and the full sweep in the slow suite, so these classes of error cannot come back unnoticed.")

# ============================================================================================ 7
H1("7. Limitations and future work")
table([["Limitation", "Effect", "Future work"],
       ["District yield data ends in 2015", "2016+ comes from a state-level calibration", "Newer district data "
                                                                                          "(DES / UPAg portal)"],
       ["The state factor is applied equally to every district", "Districts far above their state average get "
                                                                 "too high (Krishna groundnut ~43 q/ha; Sehore jowar)",
        "District-level recent yields"],
       ["Rainfall only at sub-division level", "Weather adds little to the model", "District daily weather, "
                                                                                   "NDVI from Sentinel-2"],
       ["All-India A2+FL cost, scaled by yield", "State wage and input prices differ", "State-wise CACP cost data"],
       ["One national mandi factor per crop", "Local prices differ", "Live Agmarknet prices per district"],
       ["Rent defaults are assumptions (except Punjab)", "Fair split depends on rent", "Ask the user; state "
                                                                                       "rent surveys"],
       ["Suitability ranges and plot adjustment are rules", "Not learned from data", "Learn from harvests recorded "
                                                                                     "in the app"],
       ["Kaggle classifier is curated", "99 % does not transfer to real farms", "Train on real field data"],
       ["P10-P90 band covers 76 % (target 80 %)", "Bad years a little too optimistic", "Wider / adaptive "
                                                                                       "conformal bands"],
       ["Early stopping uses a random hold-out", "700 trees where ~50-100 would do", "Early stopping on "
                                                                                     "time-based validation"]],
      [5.5, 5.5, 6])
P("Not a guarantee: all numbers are estimates for planning. Users can and should enter their own price, "
  "costs and rent.")

# ============================================================================================ 8 Q&A
H1("8. Viva questions and answers")
P("Grouped by topic. Answers are short enough to say aloud; numbers refer to the sections above.")

H2("8.1 Project and objective")
QA([
    ("What problem does your project solve?",
     "Landowners who cannot farm and farmers who need land have no reliable way to estimate what a plot will "
     "produce and earn, or what a fair share is. AgriSetu gives both sides a data-based farm plan: crop, "
     "production, fertiliser, cost, profit and a fair split with clear responsibilities."),
    ("What are the inputs and outputs of your model?",
     "Inputs: temperature, rainfall and irrigation (water), soil type, pH, N, P, K, organic carbon, land size, "
     "plus state, district and season. Outputs: recommended crop with confidence, expected production, "
     "fertiliser (Urea/DAP/MOP, bags, schedule), cost, revenue, profit, bad-year profit, break-even, and five "
     "owner:farmer split scenarios with who provides what."),
    ("Is profit predicted by machine learning?",
     "No, on purpose. ML predicts the agricultural quantities (crop, yield). Money is calculated with "
     "transparent formulas from official prices and costs, so every rupee can be checked and updated when "
     "prices change. A black-box profit model could not be verified."),
    ("Why is this an AI project if half of it is rules?",
     "The hardest unknown - how much a plot will produce - is learned from 1.08 lakh real records with a "
     "validated model. Good AI systems combine learned components with explicit domain knowledge; using ML "
     "where rules are known and official (MSP, fertiliser content) would only add error."),
    ("What does the split percentage decide?",
     "Which costs each side pays. At 75 % farmer, the owner gives only land and the farmer pays everything; at "
     "40 % farmer, the owner pays all inputs and the farmer gives labour. The engine shows the money each side "
     "puts in and takes out for every split, and recommends the fairest one."),
])
H2("8.2 Data")
QA([
    ("Where does your data come from? Is it real?",
     "All real and public: data.gov.in district crop production 1997-2015, IMD rainfall and temperature "
     "normals, PIB/CACP MSP and cost 2026-27, Agmarknet mandi prices, and the Kaggle crop-recommendation "
     "dataset for the classifier."),
    ("How many records did you train on?",
     f"108,437 district × crop × season × year records (644 districts, 33 states, 21 crops). Train "
     f"{ds['train_rows']:,}, validation {ds['val_rows']:,}, test {ds['test_rows']:,}."),
    ("Why does your data stop in 2015?",
     "That is the latest district-level crop production release on data.gov.in. We correct for later years with "
     "a state trend factor built from 2016-20 data and validated on held-out 2019 yields."),
    ("What cleaning did you do?",
     "Standardised crop names, converted units (milled rice → paddy, lint bales → kapas), removed tiny areas "
     "and the extreme 0.5 % yields per crop, mapped season labels, and built history features using only past years."),
    ("What is data leakage and how did you avoid it?",
     "Leakage is when the model sees information it would not have at prediction time, e.g. this year's yield "
     "inside a 'historical average'. All history features are shifted by one year before averaging, the split "
     "is by year, and a unit test checks every row."),
    ("Did you find any problem in the datasets?",
     "Yes. In the Kaggle state-yield file, Fertilizer ÷ Area is the same for every crop and state in a year "
     "(Area × a national constant) - not a measurement - so Fertilizer and Pesticide were excluded. The Kaggle crop dataset is also suspiciously clean "
     "(exactly 100 rows per crop), which is why its 99 % accuracy is not trusted for real farms."),
    ("How did you handle missing values?",
     "History features are missing for a district's first years; HistGradientBoosting handles missing values "
     "natively, and the reference yield uses fallbacks (district → state → national median)."),
    ("Why log of yield?",
     "Yields range from about 1 to 900 q/ha across crops and errors are proportional. Log makes a 10 % error "
     "count the same for every crop and makes the distribution closer to normal."),
])
H2("8.3 Crop recommendation model")
QA([
    ("Which algorithm did you use for crop recommendation and why?",
     f"We compared 7 algorithms with 5-fold stratified CV. Naive Bayes was best with all inputs "
     f"({full['test']['accuracy'] * 100:.2f} % test accuracy) and Random Forest without N/P/K "
     f"({clim['test']['accuracy'] * 100:.2f} %). The winner was chosen by mean CV F1 score."),
    ("What is the accuracy of your model?",
     f"Crop classifier: {full['test']['accuracy'] * 100:.2f} % (all inputs), {clim['test']['accuracy'] * 100:.2f} % "
     "(climate only) on an untouched 20 % test set. Yield model is regression, so it has error, not accuracy: "
     f"{mc['hist_gradient_boosting']['test']['median_abs_pct_error']} % median error on unseen years, R² 0.93 "
     f"on log yield, and {BT['median_abs_pct_error']} % on recorded 2016-19 yields."),
    ("Isn't 99.5 % accuracy suspicious?",
     "Yes, and we say so. The dataset is curated and nearly separable; Naive Bayes winning suggests features "
     "were generated independently per crop. So it is used only as a second opinion; the real recommendation "
     "uses profit from real district data."),
    ("Why did Naive Bayes beat Random Forest and XGBoost?",
     "Naive Bayes assumes each feature is independent given the crop. If the dataset was generated that way, "
     "Naive Bayes matches the generating process exactly. On real farm data, where features are correlated, "
     "tree ensembles usually win."),
    ("What is cross-validation? Why 5 folds?",
     "The training part is split into 5 parts; each part is used once for validation while the model trains on "
     "the other 4, and the 5 scores are averaged. It gives a more reliable estimate than one split. Five folds "
     "is the standard balance between reliability and compute."),
    ("Why stratified?",
     "Each fold keeps the same proportion of every crop, so no fold is missing a class."),
    ("What are precision, recall and F1?",
     "Precision: of the times the model said 'rice', how often it was rice. Recall: of the real rice rows, how "
     "many it found. F1 is their harmonic mean. 'Macro' averages over crops equally."),
    ("Explain the confusion matrix.",
     "Rows are true crops, columns predicted crops; the diagonal is correct predictions. Off-diagonal cells show "
     "which crops get confused; in our climate-only model orange, pomegranate and papaya have the lowest F1."),
    ("Does the classifier overfit?",
     "Random Forest reaches 100 % on training rows but about 96 % in cross-validation, so it overfits a little; "
     "the CV/test score is what we report. Naive Bayes has almost no train-test gap (Figure 3.2)."),
])
H2("8.4 Yield model")
QA([
    ("Which algorithm predicts yield, and why that one?",
     "HistGradientBoosting (scikit-learn), selected from Ridge, Random Forest, XGBoost and two naive baselines by "
     "validation RMSE. It tied with XGBoost on validation, was better on test, trains in 8 seconds and handles "
     "categorical features and missing values natively."),
    ("What is gradient boosting?",
     "An ensemble of small decision trees built one after another. Each new tree is fitted to the remaining "
     "errors (gradients of the loss) of the trees before it, and its prediction is added with a small weight "
     "(learning rate). Many weak trees together form a strong model."),
    ("What does 'Hist' mean in HistGradientBoosting?",
     "Numeric features are first bucketed into at most 255 bins (a histogram). Split search then works on bins "
     "instead of every value, which makes training on 83,000 rows very fast (same idea as LightGBM)."),
    ("How many epochs did you train for?",
     "There are no epochs - that term is for neural networks. Boosting adds one tree per iteration; we used 700 "
     "iterations at learning rate 0.05. The training curve (Figure 4.1) is the equivalent of an epoch curve: "
     f"validation error is lowest at iteration {tc['best_validation_iteration']} and flat afterwards."),
    ("Why did you not use deep learning / a neural network?",
     "For tabular data of this size, gradient-boosted trees consistently match or beat neural networks, need no "
     "feature scaling, handle missing values and categories, train in seconds and are easier to explain. A "
     "neural network would add complexity without expected gain."),
    ("Explain your hyperparameters.",
     "700 iterations (trees), learning rate 0.05 (each tree's contribution is shrunk to avoid overfitting), 63 "
     "leaves per tree (tree complexity), at least 30 samples per leaf (no leaf from a handful of rows), L2 "
     "regularisation 1.0 (shrinks leaf values), absolute-error loss (robust to crop-failure outliers)."),
    ("Did you tune the hyperparameters?",
     "They were set from standard practice and compared on the validation years; a full grid search was not "
     "done. The training curve shows that fewer trees (~50-100) would give the same accuracy - a clear "
     "improvement for the future."),
    ("Is your model overfitting?",
     f"Mildly after ~{tc['best_validation_iteration']} iterations: training error keeps falling while validation "
     f"error rises by about {(ae['validation'] / ab['validation'] - 1) * 100:.1f} %; test error is flat. The "
     "decisive check is that all reported scores are on future years the model never saw, and the real-world "
     f"back-test on 2016-19 is even better ({BT['median_abs_pct_error']} %)."),
    ("What is early stopping, and did you use it?",
     "Stopping training when the validation score stops improving. scikit-learn's automatic early stopping was "
     "on, but it uses a random 10 % of the training rows, which share years with training, so it never "
     "triggered. Early stopping on the time-based validation set would be better and is listed as future work."),
    ("Why predict the change from last year instead of the yield itself?",
     "The level of the yield (Punjab wheat is high) is already known from history. Predicting only the change "
     "lets the trees focus on what varies, and this is what made the model beat the naive baselines."),
    ("Why compare with naive baselines?",
     "'Same as last year' is surprisingly hard to beat for yields. A model that cannot beat it has learned "
     "nothing useful. For next-season forecasts ours ties the 3-year average on median error and is better on RMSE "
     "and R²; for forecasts years ahead - what deployment does - it is clearly better, above all after a bad year."),
    ("The improvement over the baseline is small. Is the model useful?",
     "For next season the gain is small (equal median error, better RMSE) because year-to-year weather cannot be predicted from "
     "history. The model's real value is: it works for every district-crop-season, it handles missing history, "
     "it produces calibrated P10/P90 ranges, and the normal-year version is much better than the naive approach "
     "after a bad year (34 % vs 62 % error)."),
    ("Why a time-based split and not a random 80/20 split?",
     "In use, the model always forecasts a future season. Neighbouring years share weather, so a random split "
     "leaks information and inflates scores. Train 1998-2010, validate 2011-12, test 2013-15."),
    ("What metrics did you use for regression and why?",
     "Median absolute % error (easy to explain, robust), share within ±20 %, RMSE and R² on log yield (standard "
     "fit measures) and MAE in q/ha (in the farmer's unit)."),
    ("What does R² = 0.93 mean?",
     "93 % of the variation in log yield across all test rows is explained by the model. Much of that comes from "
     "differences between crops and districts; the median % error is the more honest measure of a single "
     "prediction."),
    ("What are the most important features?",
     "The reference (last) yield and last year's yield, then older history, crop and state history. Rainfall "
     "adds little because only sub-division-level rainfall exists for all years - too coarse for districts."),
    ("How do you give a range instead of one number?",
     "Split-conformal prediction: the 10th and 90th percentile of the model's validation errors per crop are "
     "added to each prediction. On test years the band covered 76 % of outcomes for an 80 % target."),
    ("What is the normal-year model and why do you need two models?",
     "The next-season model is right one season after the data; a 2026 plan is 11 years later. The normal-year "
     "model uses the median of the last 5 records and ignores the single last record, so one disaster year "
     "cannot become the base. It is used whenever the gap is ≥ 3 years."),
    ("Did a real test ever show the model was wrong?",
     "Yes, several times, and each became a fix and a test. Example: for Purnia kharif maize the model said 39 q/ha; "
     "Bihar's recorded kharif maize is 21-26 q/ha. The cause was a trend factor mixing seasons (rabi maize boomed, "
     "kharif fell). After the fix: 23 q/ha, and paddy - what Purnia actually grows in kharif - is recommended. "
     "After that we stopped waiting for such cases and ran the whole engine for every district of India (§6.2)."),
    ("How do you know it works for districts you never tested by hand?",
     f"We ran it for every district and season in India - {SW['plans']:,} plans, irrigated and rain-fed - and "
     "checked every output automatically against recorded yields and plausibility limits. That sweep found seven "
     "classes of error (for example 'Winter' rice treated as rabi), all fixed, and a sample of it runs in every test."),
    ("Isn't calibrating to 2016-20 state yields cheating?",
     "No: it is like correcting a forecast's bias with recent observations. It was validated the honest way - "
     "factors built from 2016-18 only, tested on 2019, which they never saw: 9.3 % median error against 11.6 % for "
     "the ratio method and 14.0 % without any factor. The ML still decides how each district differs."),
    ("Why does the cost per acre change with the yield?",
     "Because real costs do: a 65 q/ha paddy farm in Punjab spends more on fertiliser, harvesting and transport "
     "than a 40 q/ha farm in UP. CACP state costs show cost rising with roughly the square root of yield, so we "
     "use an elasticity of 0.5."),
    ("How do you account for yields after 2015?",
     "The model's own state-level forecast is calibrated to the recorded 2016-20 state yield of the same crop and "
     "season (factor clipped 0.6-1.6); where that is not available, a per-season ratio of recorded yields. On "
     f"{TV['pairs']} held-out 2019 yields: {TV['no_trend']['median_abs_pct_error']} % error without a factor, "
     f"{TV['all_season_trend']['median_abs_pct_error']} % with the first (all-season) version, "
     f"{TV['with_trend']['median_abs_pct_error']} % with the deployed one."),
    ("How did you validate against the real world?",
     f"Predicted 2016-19 state yields with history up to 2015: {BT['median_abs_pct_error']} % median error, "
     f"{BT['within_20pct']:.0f} % within ±20 %. MP soybean 10.67 q/ha vs SOPA 2024 10.65 (+0.2 %). And an all-India "
     f"sweep of {SW['plans']:,} plans checked against recorded yields and plausibility limits (§6.2)."),
    ("Where is your model weakest?",
     "Rain-fed crops (soybean, masoor, jowar, gram: ~20-24 % median error vs 9-15 % for sugarcane, rice, "
     "wheat, potato), crop-failure years, and districts far above their state's average (the post-2015 state factor "
     "is applied to every district alike). Mustard nationally is +16 % "
     "because Rajasthan has no post-2015 district data. These are documented."),
    ("How does a district average become a prediction for one plot?",
     "The agronomic suitability score of the plot (temperature, water, pH, soil) is compared with a typical "
     "farm (0.85): plot yield = district yield × score / 0.85, limited to 0.5-1.10."),
])
H2("8.5 Fertiliser, economics and sharing")
QA([
    ("How is the fertiliser quantity calculated?",
     "ICAR recommended N-P-K dose for the crop, adjusted ±25 % by the Soil Health Card class of each nutrient; "
     "P from DAP (which also gives N), remaining N from Urea, K from MOP; converted to kg, bags and cost, with a "
     "split schedule."),
    ("Why is fertiliser not predicted by ML?",
     "There is no reliable public dataset of fertiliser use and outcome per field (the Kaggle one is fabricated). "
     "The agronomic recommendation is official and explainable; ML would only add error."),
    ("How do you calculate cost?",
     "CACP A2+FL cost of cultivation for 2026-27 (all paid-out costs plus family labour), published with MSP, "
     "split into seven heads. The fertiliser head comes from our own fertiliser plan."),
    ("Which price do you use - MSP?",
     "No. Farmers often get less than MSP. Price = MSP × a mandi realisation factor from Sep 2026 market data "
     "(e.g. soybean 0.82, jowar 0.92); paddy and wheat stay at MSP because of government procurement. A user's "
     "own price always overrides it."),
    ("What is the 'bad-year profit'?",
     "Profit if the yield is at its 10th percentile and the price falls by a crop-specific risk (e.g. 15 % for "
     "soybean). It shows the downside risk."),
    ("How do you rank crops?",
     "0.5 × expected profit + 0.5 × bad-year profit, divided by months of land use (per 120 days). The top pick "
     "must be grown on ≥ 5 % of the local area; more profitable rare crops are shown as opportunities with a "
     "caution."),
    ("How do you decide the fair split?",
     "For each template we compute each side's contribution (land at lease-rent value, inputs paid, labour at "
     "wage value) and its income. The recommended split gives both the most similar return on contribution."),
    ("What if the farm makes a loss?",
     "The plan says plainly that no split is profitable for both, shows each side's loss, and suggests a "
     "different crop, a lower cost or a fixed-rent lease."),
])
H2("8.6 Testing, deployment and ethics")
QA([
    ("How did you test the ML engine?",
     "292 automated tests (plus 5 slow ones that retrain everything and sweep all of India): data integrity, leakage, model thresholds, property-based tests with ~1,300 random "
     "farms, ~520 random wrong-type inputs, an audit of every reference value against its published source, and "
     "regression tests of real user cases."),
    ("What is property-based testing?",
     "Instead of a few hand-written examples, the library (hypothesis) generates hundreds of random inputs and "
     "checks rules that must always hold - e.g. more soil nitrogen never means more nitrogen fertiliser, and the "
     "owner's and farmer's money always add up to the total."),
    ("How is the model served?",
     "The trained models are saved with joblib and loaded once by a FastAPI service; a farm plan takes under 2 "
     "seconds. The same engine runs in the backend used by the app."),
    ("How do you retrain it?",
     "Two commands rebuild everything from the raw data: train_crop_model and train_yield_model (about 4 "
     "minutes). A slow test suite retrains and re-checks all thresholds."),
    ("Can the model be biased?",
     "It reflects historical yields, so districts with few records get state-level estimates, and crops grown "
     "rarely are uncertain - that is why rare crops are never the top pick and every plan shows a range and its "
     "sources. Estimates are for planning, not guarantees."),
    ("What would you add next?",
     "District daily weather and satellite NDVI, live Agmarknet prices, state-wise costs, early stopping on "
     "time-based validation, and learning from actual harvests that users record in the app."),
])
H2("8.7 Quick definitions")
table([["Term", "Meaning in one line"],
       ["Epoch", "One full pass over the data in neural-network training (not used by tree models)"],
       ["Boosting iteration", "One tree added to a gradient-boosting model (our 'epoch' equivalent)"],
       ["Learning rate", "How much each new tree's prediction is shrunk before adding (0.05 here)"],
       ["Overfitting", "Model memorises training data; training error ≪ validation error"],
       ["Cross-validation", "Rotate which part of the data is held out and average the scores"],
       ["Accuracy", "Share of correct class predictions (classification only)"],
       ["MAE / RMSE", "Average absolute / root-mean-square error"],
       ["R²", "Share of the variance explained by the model (1 = perfect)"],
       ["Median absolute % error", "Typical size of an error, in % of the actual value"],
       ["Permutation importance", "Drop in performance when one feature's values are shuffled"],
       ["Conformal prediction", "Turning past validation errors into a prediction range with a target coverage"],
       ["MSP", "Minimum Support Price announced by the Government of India"],
       ["A2+FL", "CACP cost of cultivation: all paid-out costs + value of family labour"]], [4.5, 12.5])

# ============================================================================================ appendices
H1("Appendix A - Full metric tables")
rows = [["Crop", "Median % error", "Within ±20 %", "MAE q/ha", "R² (log)"]]
for c, v in sorted(YR["test_per_crop"].items()):
    rows.append([c, f"{v['median_abs_pct_error']} %", f"{v['within_20pct']} %", v["mae_q_per_ha"], v["r2_log"]])
P("Yield model, per crop, test years 2013-15:", "h3")
table(rows, [4, 3.2, 3.2, 3.2, 3.4])
P("R² within a single crop is lower than overall because the large differences between crops are removed; "
  "gram's 0.04 means its year-to-year swings are almost unpredictable from history. Soybean is negative "
  "(−0.15): within 2013-15 the model did worse than simply using the average soybean yield of those years, "
  "because 2013 was the excess-rain failure year in Madhya Pradesh that no history could foresee - the reason "
  "the normal-year model and the bad-year profit exist.", "small")
P("Crop classifier, F1 per crop (test set):", "h3")
rows = [["Crop", "F1 (all inputs)", "F1 (climate only)"]]
for c in sorted(full["per_class_f1"]):
    rows.append([c, full["per_class_f1"][c], clim["per_class_f1"][c]])
table(rows, [5, 4, 4])

H1("Appendix B - Files")
table([["File", "Content"],
       ["ml/reports/yield_model_report.json", "All yield-model metrics (comparison, per crop, importance, "
                                              "long-horizon)"],
       ["ml/reports/crop_model_report.json", "All classifier metrics (CV, test, per crop, importance)"],
       ["ml/reports/training_curves.json", "Training and learning curves used in this report"],
       ["ml/reports/real_world_backtest*.{json,csv}", "2016-19 back-test"],
       ["ml/reports/trend_validation.json", "Held-out 2019 trend check"],
       ["ml/reports/reference_audit.json", "Every reference value vs its published source"],
       ["ml/reports/figures/*.png", "All figures of this report"],
       ["ml/notebooks/01-04", "Executed walkthrough notebooks"],
       ["docs/TEST_REPORT.md, docs/real_world_validation.md", "Testing and real-world validation details"]],
      [7.5, 9.5])
H1("Appendix C - Reproduce everything")
story.append(Paragraph("cd ml<br/>pip install -r requirements.txt<br/>cd src<br/>"
                       "python -m agrisetu_ml.train_crop_model      # ~1 min<br/>"
                       "python -m agrisetu_ml.train_yield_model     # ~3 min<br/>"
                       "python -m agrisetu_ml.backtest              # real-world back-test<br/>"
                       "python -m agrisetu_ml.report_figures        # figures + training curves (~3 min)<br/>"
                       "cd ../.. &amp;&amp; python docs/build_ml_report.py   # this PDF<br/>"
                       "python -m agrisetu_ml.sweep_audit        # all-India sweep (~5 min)<br/>"
                       "cd ml &amp;&amp; python -m pytest -q             # 292 tests", S["code"]))

# ============================================================================================ build
doc = Doc(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm,
          title="AgriSetu AI - ML Model Report", author="AgriSetu AI team")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
doc.addPageTemplates([PageTemplate(id="cover", frames=[frame]),
                      PageTemplate(id="normal", frames=[frame], onPage=on_page)])
story.insert(0, NextPageTemplate("normal"))
doc.multiBuild(story)
print("wrote", OUT)
