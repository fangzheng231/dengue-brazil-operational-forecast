import shutil
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

rep_dir = Path("outputs/reports")
fig_dir = Path("outputs/figures")
v1_fig_dir = Path(r"C:\Users\Adrien\dengue_br_forecast\outputs\figures")
pkg_dir = Path("Submission_Package_Dengue_Brazil_V4.0/01_Manuscript")
pkg_ms_v41 = pkg_dir / "Manuscript_Dengue_Forecasting_Brazil_V4.2.docx"
pkg_ms_old = pkg_dir / "Manuscript_Dengue_Forecasting_Brazil_V4.1.docx"
rep_dir.mkdir(parents=True, exist_ok=True)

doc = Document()

# =========================================================
# 1. Page Setup: Letter, 1-inch margins, continuous line numbers, page numbers
# =========================================================
section = doc.sections[0]
section.page_width = Inches(8.5)
section.page_height = Inches(11.0)
section.top_margin = Inches(1.0)
section.bottom_margin = Inches(1.0)
section.left_margin = Inches(1.0)
section.right_margin = Inches(1.0)

sectPr = section._sectPr
lnNumType = OxmlElement("w:lnNumType")
lnNumType.set(qn("w:countBy"), "1")
lnNumType.set(qn("w:restart"), "continuous")
sectPr.append(lnNumType)

footer = section.footer
fp = footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fldSimple = OxmlElement("w:fldSimple")
fldSimple.set(qn("w:instr"), "PAGE")
fp._p.append(fldSimple)

# =========================================================
# 2. Styles: Times New Roman + Built-in Heading 1/2/3
# =========================================================
normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(11)
normal.font.color.rgb = RGBColor(0, 0, 0)
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_after = Pt(6)

for lvl, sz, italic in [(1, 13, False), (2, 11.5, True), (3, 11, True)]:
    st = doc.styles[f"Heading {lvl}"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(sz)
    st.font.bold = True
    st.font.italic = italic
    st.font.color.rgb = RGBColor(0, 0, 0)
    st.paragraph_format.space_before = Pt(12 if lvl == 1 else 8)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.keep_with_next = True

def add_body(text, bold_prefix=None, indent=0.3):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(6)
    if indent:
        p.paragraph_format.first_line_indent = Inches(indent)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
    p.add_run(text)
    return p

def add_equation(eq_text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(eq_text)
    r.italic = True
    r.font.size = Pt(10.5)
    return p

def set_cell_border(cell, **kwargs):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = tcPr.first_child_found_in("w:tcBorders")
    if tcBorders is None:
        tcBorders = OxmlElement("w:tcBorders")
        tcPr.append(tcBorders)
    for edge in ("top", "left", "bottom", "right"):
        edge_data = kwargs.get(edge)
        tag = f"w:{edge}"
        element = tcBorders.find(qn(tag))
        if element is not None:
            tcBorders.remove(element)
        element = OxmlElement(tag)
        if edge_data:
            element.set(qn("w:val"), edge_data.get("val", "single"))
            element.set(qn("w:sz"), str(edge_data.get("sz", 4)))
            element.set(qn("w:space"), "0")
            element.set(qn("w:color"), edge_data.get("color", "000000"))
        else:
            element.set(qn("w:val"), "none")
        tcBorders.append(element)

def set_cell_margins(cell, top=28, bottom=28, left=22, right=22):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)

def add_three_line_table(title_prefix, title_text, headers, rows, note_text,
                         bold_rows=None, subheader_rows=None, col_widths=None, font_sz=6.7):
    bold_rows = set(bold_rows or [])
    subheader_rows = set(subheader_rows or [])

    p_cap = doc.add_paragraph()
    p_cap.paragraph_format.space_before = Pt(8)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.line_spacing = 1.2
    p_cap.paragraph_format.keep_with_next = True
    r1 = p_cap.add_run(title_prefix)
    r1.bold = True
    r1.font.size = Pt(9.5)
    r2 = p_cap.add_run(title_text)
    r2.font.size = Pt(9.5)

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    for j, h_text in enumerate(headers):
        cell = table.rows[0].cells[j]
        if col_widths:
            cell.width = Inches(col_widths[j])
        set_cell_border(cell, top={"sz": 12}, bottom={"sz": 6})
        set_cell_margins(cell, top=36, bottom=36, left=18, right=18)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(h_text)
        run.bold = True
        run.font.size = Pt(font_sz)

    for i, row_data in enumerate(rows):
        row_cells = table.rows[i + 1].cells
        is_last = (i == len(rows) - 1)
        is_bold = (i in bold_rows)
        is_subhdr = (i in subheader_rows)

        if is_subhdr:
            merged = row_cells[0].merge(row_cells[-1])
            set_cell_border(merged, top={"sz": 4, "color": "CCCCCC"} if i > 0 else None,
                            bottom={"sz": 12} if is_last else None)
            set_cell_margins(merged, top=26, bottom=18, left=18, right=18)
            p = merged.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(row_data[0])
            run.bold = True
            run.italic = True
            run.font.size = Pt(font_sz)
            continue

        for j, val in enumerate(row_data):
            cell = row_cells[j]
            if col_widths:
                cell.width = Inches(col_widths[j])
            set_cell_border(
                cell,
                top={"sz": 6} if (is_bold and is_last) else None,
                bottom={"sz": 12} if is_last else None,
            )
            set_cell_margins(cell, top=22, bottom=22, left=18, right=18)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(val))
            run.bold = is_bold
            run.font.size = Pt(font_sz)

    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_before = Pt(3)
    p_note.paragraph_format.space_after = Pt(10)
    p_note.paragraph_format.line_spacing = 1.15
    rn1 = p_note.add_run("Notes: ")
    rn1.bold = True
    rn1.italic = True
    rn1.font.size = Pt(7.8)
    rn2 = p_note.add_run(note_text)
    rn2.font.size = Pt(7.8)

# =========================================================
# 3. Title Page & Concise Structured Abstract (<= 350 words)
# =========================================================
p_title = doc.add_paragraph()
p_title.paragraph_format.line_spacing = 1.3
p_title.paragraph_format.space_after = Pt(8)
rt = p_title.add_run(
    "Short-Term Dengue Forecasting Under Real-World Surveillance Constraints: "
    "Reporting-Delay Awareness, Cross-City Generalization, and Uncertainty Calibration"
)
rt.bold = True
rt.font.size = Pt(15)

p_sub = doc.add_paragraph()
p_sub.paragraph_format.space_after = Pt(12)
rs = p_sub.add_run("Running Title: Dengue Forecasting Under Real-World Surveillance Constraints")
rs.italic = True
rs.font.size = Pt(10.5)

doc.add_heading("Abstract", level=1)
add_body(
    "Machine learning models achieve high accuracy on finalized dengue surveillance records, yet operational municipal forecasting is challenged by reporting-delay right truncation, spatial heterogeneity across held-out municipalities, and prediction-interval undercoverage during overdispersed epidemic peaks.",
    bold_prefix="Background: ", indent=0
)
add_body(
    "To develop and evaluate an availability-aware operational dengue forecasting framework integrating reporting-delay handling, cross-city generalization, negative-binomial-inspired conformal calibration, and outbreak early warning within a global panel Poisson XGBoost architecture.",
    bold_prefix="Objective: ", indent=0
)
add_body(
    "We harmonized 1,635,729 confirmed dengue cases (2010–2023) across eight Brazilian municipalities spanning six Köppen climate zones, aligned with ERA5-Land/ERA5 meteorology and IBGE population offsets. Using 2010–2021 for development and 2022–2023 (5,784 city-days) as a retrospective exploratory temporal holdout cohort, we evaluated: (1) pseudo-prospective reporting-delay replay comparing real-time persistence baselines, plug-in empirical-Bayes nowcasting, and delay-aware training; (2) 8-fold leave-one-city-out cross-validation (LOCO-CV) under finalized and right-truncated surveillance; (3) 95% interval calibration under a 35-day operational label-availability embargo (28-day reporting-window assumption), introducing negative-binomial-inspired adaptive residual scaling (U7) with source-city and online local calibration; (4) outbreak early warning against frozen city-specific Q90 thresholds (11 waves); and (5) Week 1 and Week 2 meteorological ablations.",
    bold_prefix="Methods: ", indent=0
)
add_body(
    "Under pseudo-prospective right truncation, delay-aware training (M2) reduced Micro-WAPE from 67.72% (Naive Deployment, M1) and 53.37% (real-time persistence) to 24.14%, while nowcast-adjusted persistence achieved 25.33% (p = 0.444 vs. M2). Under real-time LOCO-CV, 1-year local retraining (E6) reduced zero-shot Micro-WAPE (E5) from 26.87% to 25.49% (p_holm = 0.030), with no statistically significant difference detected relative to in-domain M2 (p_holm = 0.168). Under the 35-day availability embargo, U7 improved peak-phase coverage from 74.10% to 92.19% on real-time M2 (Winkler_95: 811.18 to 492.31), achieved 89.58% peak coverage under source-city cold-start calibration (E5-NB-Global; Winkler_95: 459.92), and reached 93.63% under online local calibration (E5-NB-Local). Combining E3-NB upper bounds (11/11 waves detected in-cohort; 12.0-day median lead time) with M2 point forecasts (79.27% precision; 3.22% false alarm rate) supported two-tier early warning. Meteorological features yielded no significant out-of-sample gains at Week 1 or Week 2.",
    bold_prefix="Results: ", indent=0
)
add_body(
    "Reporting-delay- and overdispersion-aware forecasting substantially mitigated real-time error and peak-phase interval undercoverage across both in-domain and held-out municipalities, warranting prospective validation before routine operational deployment.",
    bold_prefix="Conclusions: ", indent=0
)
add_body(
    "Dengue fever; Operational forecasting; Reporting delay; Bayesian nowcasting; Leave-one-city-out cross-validation; Conformal prediction; Overdispersion; Early warning; Brazil.",
    bold_prefix="Keywords: ", indent=0
)

doc.add_page_break()

# =========================================================
# 4. Introduction
# =========================================================
doc.add_heading("1. Introduction", level=1)
add_body(
    "Dengue fever is among the fastest-expanding arboviral threats globally, with Brazil bearing a disproportionate share of endemic transmission and recurrent urban epidemics [1, 2]. Timely municipal short-term forecasting is vital for operational public health decisions, including targeted vector control, clinical triage staffing, and inpatient surge capacity planning [2, 3]. Although machine learning (ML) models achieve strong accuracy on retrospective, finalized surveillance benchmarks [3, 4], translating them into routine municipal early-warning systems remains impeded by a fundamental gap between idealized retrospective evaluation and real-world surveillance constraints."
)
add_body(
    "This study addresses an overarching operational question: how can short-term municipal dengue forecasting maintain accuracy, spatial transferability, and uncertainty reliability under coupled real-world surveillance constraints? We structure our investigation around three progressive research questions (Figure 1):"
)
add_body(
    "First (RQ1 — Data Reliability under Reporting Delays): In Brazil's Sistema de Informação de Agravos de Notificação (SINAN) [22], multi-day lags between symptom onset (DT_SIN_PRI) and notification (DT_NOTIFIC) cause severe right truncation of recent daily counts [9, 10]. Deploying models trained on finalized data onto right-truncated feeds triggers severe underprediction during accelerating outbreaks. Benchmarking two-stage plug-in Bayesian nowcasting and end-to-end delay-aware training against realistic real-time persistence baselines is necessary to clarify both legacy-system retrofits and new deployments [10, 11]."
)
add_body(
    "Second (RQ2 — Spatial Generalization to Held-Out Municipalities): Pooling multi-city data mitigates single-city overfitting [4, 5], yet reliance on city one-hot fixed effects prevents transfer to new jurisdictions. Rigorous leave-one-city-out cross-validation (LOCO-CV)—evaluated under both finalized and right-truncated real-time surveillance—is needed to quantify inter-city transfer heterogeneity and assess how limited local data adapt global models to climatically and operationally distinct municipalities."
)
add_body(
    "Third (RQ3 — Forecast Reliability, Overdispersed Uncertainty Calibration, and Early Warning): Extreme overdispersion and regime shifts during dengue surges violate the exchangeability assumption of static split conformal prediction [14], causing severe peak-phase interval undercoverage. Conversely, direct quantile regression and conformalized quantile regression (CQR) often produce impractically wide intervals under heavy-tailed counts [19, 20]. Crucially, operational rolling conformal calibration must respect label availability: for a 7-day forecast target subject to a 28-day reporting-window assumption, historical residuals require 7 + 28 = 35 days before operational maturation. Whether negative-binomial-inspired adaptive residual scaling can improve peak-phase coverage under a 35-day operational label-availability embargo—including on held-out municipalities—and support decision-oriented outbreak early warning remains underexplored."
)
add_body(
    "As supporting analyses, we also evaluate the incremental out-of-sample value of parsimonious multi-scale and distributed lag non-linear model (DLNM) meteorological representations [6, 7, 21] across Week 1 (t+1 to t+7) and Week 2 (t+8 to t+14) horizons. Following the TRIPOD+AI statement [12], we conduct this evaluation across 1,635,729 confirmed dengue cases over 14 years (2010–2023) in eight Brazilian municipalities."
)

# =========================================================
# 5. Materials and Methods (2.1 - 2.9 with standalone Statistical Analysis)
# =========================================================
doc.add_heading("2. Materials and Methods", level=1)

doc.add_heading("2.1 Study Setting and Data Sources", level=2)
add_body(
    "We analyzed daily dengue surveillance across eight major Brazilian municipalities from January 1, 2010, through December 31, 2023 (40,904 city-days): Manaus (Af), Fortaleza (As), Recife (Am), Belo Horizonte (Cwa), Rio de Janeiro (Aw), São Paulo (Cfa), Goiânia (Aw), and Brasília (Aw), spanning four macro-regions, six Köppen climate zones, and 30,214,846 residents (Table 1; Figure 2). From 2,188,237 raw SINAN records obtained via Brazil's Ministry of Health (DATASUS) [22], confirmed cases were harmonized across the 2014 classification transition (2010–2013: CLASSI_FIN in {1, 2, 3, 4}; 2014–2023: CLASSI_FIN in {10, 11, 12}); excluding discarded/inconclusive records, out-of-range dates, and negative reporting lags yielded 1,635,729 confirmed cases (38.9% laboratory-confirmed, CRITERIO = 1)."
)
add_body(
    "Daily 2-m mean, maximum, and minimum air temperature and 2-m dewpoint temperature were extracted from ECMWF ERA5-Land (0.1° resolution) [15], with daily relative humidity (RH, %) derived via the Magnus–Tetens approximation: RH = 100 * exp(17.625 * T_d / (243.04 + T_d)) / exp(17.625 * T / (243.04 + T)). Daily total precipitation was extracted from ERA5 (0.25°) [16], and annual municipal population denominators were obtained from IBGE."
)

doc.add_heading("2.2 Forecasting Targets and Information Availability", level=2)
add_body(
    "The cohort was partitioned chronologically into a development/validation period (2010–2021, with 5-fold expanding rolling-origin CV over 2017–2021; Table S1) and a temporal holdout period (2022–2023). Because iterative V4.0/V4.1 model refinements (U7, E5/E6, and Week 2 ablations) were evaluated on 2022–2023, these additions constitute a retrospective exploratory evaluation on a temporal holdout cohort rather than a locked prospective validation. Across the 730 calendar days of 2022–2023, the final 7 days of December 2023 lack complete [t+1, t+7] targets, yielding 723 evaluation days per city and 5,784 holdout city-days (5,840 minus 56 boundary city-days). City-specific epidemic phase thresholds were frozen on 2010–2020 7-day backward moving-average daily cases (cases_ma7): Peak (>= Q90; 691 holdout city-days), Ramp-up (Q75 <= cases_ma7 < Q90 with 7-day growth > 15%; 411 city-days), and Baseline (4,682 city-days). The primary target was 7-day cumulative confirmed cases over [t+1, t+7], with Week 2 cumulative cases over [t+8, t+14] (5,728 city-days) evaluated in meteorological ablations."
)

doc.add_heading("2.3 Reporting-Delay Replay and Nowcasting (RQ1)", level=2)
add_body(
    "Because historical SINAN microdata provide final case classification (CLASSI_FIN) alongside notification dates (DT_NOTIFIC) without archived daily diagnostic-revision snapshots, filtering finalized confirmed cases by DT_NOTIFIC <= t represents a pseudo-prospective reporting-delay replay rather than a full diagnostic-revision replay. At every forecast origin t, right-truncated counts R_{i,s}^{(a)} for city i, symptom-onset date s = t - a, and lag a in {0, 1, ..., 28} were reconstructed strictly from notifications with DT_NOTIFIC <= t. Let N_{i,s} denote latent confirmed cases for onset date s reported within a finite operational horizon D_max = 28 days. Conditional on N_{i,s} and the city- and month-specific cumulative reporting completeness F_{i,m}(a) = P(D <= a | D <= 28, i, m), observed counts follow:"
)
add_equation("R_{i,s}^{(a)} | N_{i,s} ~ Binomial(N_{i,s}, F_{i,m}(a))")
add_body(
    "To enforce temporal information-availability constraints, F_{i,m}(a) was updated monthly using only historical onset dates within [t - 365 d, t - 29 d] whose 0–28 day reporting window had elapsed by t, stabilized via empirical-Bayes shrinkage toward the pooled 8-city curve F_pool,m(a) with prior weight w_0 = 200:"
)
add_equation("F_{i,m}(a) = (n_{i,m} * F_hat_{i,m}(a) + w_0 * F_pool,m(a)) / (n_{i,m} + w_0)")
add_body(
    "Placing a conjugate Gamma prior lambda_{i,s} ~ Gamma(alpha_0, beta_{i,t}) with alpha_0 = 1.5 and beta_{i,t} = alpha_0 / mu_{i,t} (trailing 14–28 day mean observed daily cases) yields the closed-form posterior expected nowcast:"
)
add_equation("E[N_{i,s} | R_{i,s}^{(a)}] = R_{i,s}^{(a)} + (1 - F_{i,m}(a)) * (alpha_0 + R_{i,s}^{(a)}) / (beta_{i,t} + F_{i,m}(a))")
add_body(
    "with 95% credible bounds derived from the Negative Binomial predictive distribution for unreported cases U_{i,s} = N_{i,s} - R_{i,s}^{(a)}."
)

doc.add_heading("2.4 Global Forecasting Architecture and Real-Time Baselines", level=2)
add_body(
    "The core forecaster was a global panel Poisson XGBoost model (count:poisson) [18] with a centered population log-offset passed via base_margin = log(Pop_i * r_train), where r_train = sum(y_train) / sum(Pop_i). Five operational tracks were benchmarked: M0 (Ideal Settled benchmark), M1 (Naive Deployment: settled training, right-truncated testing), M2 (Delay-Aware XGBoost: right-truncated training and testing), M3 (Plug-in Bayesian Nowcasting + Settled XGBoost without retraining), and M4 (Joint Bayesian Nowcasting + Delay-Aware XGBoost). To ensure comparison against realistic operational baselines under identical information-availability constraints, we additionally evaluated: (1) Raw Real-Time 7-Day Persistence (trailing 7-day right-truncated cases as-of t), and (2) Nowcast-Adjusted 7-Day Persistence (trailing 7-day empirical-Bayes nowcasted cases as-of t)."
)

doc.add_heading("2.5 Spatial Transfer and Local Adaptation (RQ2)", level=2)
add_body(
    "To evaluate spatial generalization to held-out municipalities, city one-hot fixed effects were replaced with six transferable static priors (latitude, longitude, tropical/savanna/subtropical climate indicators, and log-population). Across 8 LOCO folds, each held-out city was excluded from 2010–2021 model training and evaluated on 2022–2023 under: (1) Zero-Shot Model Transfer (zero target-city cases during training; recent local surveillance lags provided at inference time); and (2) Few-Shot Retraining (appending 1 year [2021] of target-city training data to the 7-city pool). We executed this 8-fold LOCO-CV protocol under both finalized surveillance (benchmarked against settled M0) and pseudo-prospective right-truncated real-time surveillance (E5: Real-Time Zero-Shot M2-LOCO; E6: Real-Time 1-Year Few-Shot M2-LOCO, benchmarked against in-domain delay-aware M2)."
)

doc.add_heading("2.6 Maturity-Aware Overdispersion-Scaled Conformal Prediction (RQ3)", level=2)
add_body(
    "Under a 28-day reporting-window assumption, historical residuals for a 7-day forecast target [t+1, t+7] require 7 + 28 = 35 days before reaching operational maturity. We therefore enforced a 35-day operational label-availability embargo as the primary calibration setting (with 7-, 42-, and 60-day embargoes and 30–120 day windows examined in Supplementary Tables S5–S6). Note that this 35-day embargo governs operational availability under a 28-day reporting-window assumption and does not guarantee complete resolution of rare >28-day reporting tails."
)
add_body(
    "Alongside static split Poisson conformal (U0), XGBoost quantile regression (U1), incidence-space CQR (U2) [19], 90-day rolling Poisson conformal (U3), and online ACI-CQR (U4) [20], we implemented negative-binomial-inspired adaptive residual scaling (U7). For city i at forecast origin t, let C_{i,t} = {j : t - 124 <= j <= t - 35} denote the rolling calibration set of up to 90 temporally available matured forecast origins. A temporally constrained method-of-moments overdispersion parameter phi_hat_{i,t} is estimated from C_{i,t} (requiring >= 14 matured points, else cold-start prior phi_0 = 0.05):"
)
add_equation("phi_hat_{i,t} = clip( sum_{j in C_{i,t}} [(y_{i,j} - mu_hat_{i,j})^2 - mu_hat_{i,j}] / (sum_{j in C_{i,t}} mu_hat_{i,j}^2 + delta), 0, 2.0 )")
add_body(
    "where delta = 10^-6 and the upper clip of 2.0 prevents extreme variance spikes during small-sample transitions. Using smoothing constant eps = 10 to stabilize near-zero counts, the adaptive scale is sigma_{i,t} = sqrt(mu_hat_{i,t} + phi_hat_{i,t} * mu_hat_{i,t}^2 + eps). Historical nonconformity scores s_{i,j} = |y_{i,j} - mu_hat_{i,j}| / sigma_{i,j} are computed sequentially as each origin j matures, and the 95% prediction interval is [max(0, mu_hat_{i,t} - q_{i,t} * sigma_{i,t}), mu_hat_{i,t} + q_{i,t} * sigma_{i,t}], where q_{i,t} is the 95th empirical quantile of the trailing 90 matured scores (initialized prior to day 35 via a conservative pooled prior). To distinguish true zero-shot cold-start calibration from online local adaptation on held-out cities, we evaluated four E5/E6 calibration controls: E5-Pois (local rolling Poisson), E5-NB-Global (true zero-shot probabilistic transfer using only the 7 source cities' matured M2 residuals in C_source,t), E5-NB-Local (zero-shot model transfer with online local calibration), and E6-NB (1-year few-shot retraining with online local calibration). We also evaluated Nowcast-Adjusted 7-Day Persistence paired with Poisson (B1-U3) and NB-inspired (B1-U7) conformal calibration. Because nonconformity scores are updated sequentially upon label maturity under serial dependence and delayed feedback, we do not claim formal finite-sample split-conformal coverage guarantees."
)

doc.add_heading("2.7 Outbreak Early-Warning Evaluation", level=2)
add_body(
    "City-specific 7-day outbreak thresholds were defined as 7 * Q90_ma7 frozen on 2010–2020 (yielding 696 outbreak city-days and 11 independent outbreak waves separated by >= 14 days in 2022–2023). We evaluated point forecasts (M0, M1, M2, M3) and end-to-end 95% upper bounds (E3, E3-NB) using Sensitivity, Precision, False Alarm Rate (FAR = FP / [FP + TN]), AUPRC (via continuous predicted-to-threshold ratio), Missed Waves, and Median/Mean Warning Lead Time (days prior to wave onset within a 14-day pre-onset search window)."
)

doc.add_heading("2.8 Meteorological Feature Ablation", level=2)
add_body(
    "We compared W0 (no weather), W1 (parsimonious 14-feature multi-scale summaries over 1–7, 8–14, and 15–28 days), and W4 (1–28 day quadratic B-spline DLNM cross-bases for temperature, humidity, and log1p-precipitation fit strictly on 2010–2021) [21] at both Week 1 (t+1..t+7) and Week 2 (t+8..t+14) horizons."
)

doc.add_heading("2.9 Statistical Analysis", level=2)
add_body(
    "All uncertainty intervals for performance metrics and paired model contrasts were estimated using city-stratified 14-day moving-block bootstrap (B = 1,000 resamples; fixed random seed) to account for serial autocorrelation in overlapping 7-day cumulative targets. Reported 95% confidence intervals represent unadjusted marginal percentile intervals, whereas hypothesis tests within each pre-specified comparison family (reporting-delay tracks, LOCO-CV contrasts, and meteorological ablations) were adjusted for multiple testing using the Holm–Bonferroni procedure (p_holm); consequently, an unadjusted 95% CI excluding zero may occasionally correspond to p_holm > 0.05. To test whether reporting delays significantly amplified cross-city transfer losses, we estimated the interaction contrast Delta_int = (WAPE_E5 - WAPE_M2) - (WAPE_LOCO - WAPE_M0) via paired block bootstrap. Non-significant p-values were not interpreted as formal statistical equivalence."
)

# =========================================================
# 6. Results (V4.1 Integrated)
# =========================================================
doc.add_heading("3. Results", level=1)

doc.add_heading("3.1 Cohort and Reporting-Delay Characteristics", level=2)
add_body(
    "Across 2010–2023 (1,635,729 confirmed cases; Table 1; Figure 2), median reporting delay was 3.0 days (IQR 1.0–6.0 d), varying from 2.0 days (IQR 1.0–4.0) in Belo Horizonte to 5.0 days in São Paulo (IQR 2.0–7.0) and Recife (IQR 2.0–12.0). Real-time completeness averaged 12.1% at lag 0 d, 57.6% at lag 3 d, and 84.6% at lag 7 d (Figure 3). Rolling empirical-Bayes nowcasting reduced trailing 7-day case reconstruction WAPE from 52.99% (bias -150.0 cases) to 17.09% (bias +6.1 cases)."
)

doc.add_heading("3.2 Forecast Degradation, Real-Time Baselines, and Delay-Aware Recovery (RQ1)", level=2)
add_body(
    "In 7-day forecasting (Table 2; Figure 4), M0 (Ideal Settled: 14.24% Micro-WAPE, 95% CI 13.49%–15.03%) degraded to 67.72% (65.01%–70.10%; bias -191.88 cases) under Naive Deployment (M1), performing worse than even Raw Real-Time 7-Day Persistence (53.37%, 95% CI 51.31%–55.34%; MAE 151.88). Plug-in Bayesian nowcasting without retraining (M3) reduced WAPE to 31.95% (29.85%–34.18%; MAE diff vs. M1 -101.80 cases, p_holm = 0.005) and nearly eliminated bias (-1.18 cases). Nowcast-Adjusted 7-Day Persistence achieved 25.33% Micro-WAPE (23.27%–27.63%; MAE 72.09, Peak 21.55%), outperforming M3 and underscoring the primary importance of delay correction. End-to-end delay-aware training (M2: 24.14%, 95% CI 22.14%–26.02%; M4: 24.16%, 22.34%–25.85%) achieved the lowest overall error, significantly outperforming Raw Real-Time Persistence (-29.23 pp, 95% CI -31.40 to -27.11, p_raw = 0.001) and M3 (M4 vs. M3 MAE diff -22.18, p_holm = 0.005), while showing a non-significant -1.20 pp numerical improvement over Nowcast-Adjusted Persistence (95% CI -4.60 to +1.80, p_raw = 0.444). No statistically significant additional point-forecasting gain was detected for M4 over M2 (p_holm = 0.968)."
)

doc.add_heading("3.3 Cross-City Transfer Under Finalized and Real-Time Constraints (RQ2)", level=2)
add_body(
    "Under finalized surveillance (Table 3, Panel A; Figure 5), 8-fold LOCO-CV zero-shot model transfer achieved 15.64% (95% CI 14.68%–16.59%) Micro-WAPE versus 14.24% (13.50%–15.03%) for in-domain M0 (+1.39 pp, 95% CI +0.82 to +2.01, p_holm = 0.003), with non-significant transfer gaps in 5 of 8 cities. Appending 1 year (2021) of local training data reduced São Paulo WAPE from 17.41% to 15.35% (-2.06 pp, 95% CI -4.18 to -0.12)."
)
add_body(
    "Under right-truncated real-time surveillance (Table 3, Panel B), pooled Micro-WAPE was 26.87% (24.93%–28.90%) for real-time zero-shot transfer (E5) versus 24.14% (22.25%–26.10%) for in-domain M2 (+2.74 pp; unadjusted 95% CI +0.44 to +5.14; p_holm = 0.052). Although the observed real-time transfer gap (+2.74 pp) was numerically larger than the finalized gap (+1.39 pp), the formal delay-by-spatial interaction contrast was not statistically significant (Delta_int = +1.34 pp, 95% CI -1.23 to +3.86, p_raw = 0.320) and is therefore interpreted as an observed numerical trend. Appending 1 year (2021) of local right-truncated data (E6) significantly reduced pooled Micro-WAPE by -1.38 pp (95% CI -2.48 to -0.36, p_holm = 0.030) to 25.49% (23.70%–27.39%), reducing the observed transfer gap such that no statistically significant difference was detected relative to 12-year in-domain M2 (+1.36 pp, 95% CI -0.71 to +3.46, p_holm = 0.168). City-level adaptation was heterogeneous: E6 reduced real-time WAPE by -12.86 pp in Manaus (66.64% to 53.78%) and -10.22 pp in São Paulo (32.70% to 22.48%), whereas Recife increased by +7.84 pp (35.36% to 43.20%)."
)

doc.add_heading("3.4 End-to-End Probabilistic Forecasting Under Label-Availability Constraints (RQ3)", level=2)
add_body(
    "Under the 35-day operational label-availability embargo (Table 5; Figure 6), static split Poisson conformal (U0) exhibited severe peak-phase undercoverage (70.19%; Winkler_95 = 417.86), whereas quantile regression (U1) and CQR (U2) inflated mean widths to 917–920 cases (Winkler_95 = 953–955). Poisson rolling conformal (U3) achieved only 75.25% Peak coverage on settled M0 (Winkler_95 = 424.53), 74.10% on delay-aware M2 (E3: Winkler_95 = 811.18), and 65.41% on held-out real-time E5 (E5-Pois: Winkler_95 = 791.00)."
)
add_body(
    "Negative-binomial-inspired adaptive residual scaling (U7) improved peak-phase coverage and interval scores across three operational tiers. First, for in-domain real-time forecasting, E3-NB raised Peak coverage from 74.10% (E3) to 92.19% (+18.09 pp, 95% CI +11.78 to +26.32) and reduced Winkler_95 by -318.87 (-551.23 to -155.57) to 492.31 (settled M0+U7: 95.51% Peak, Winkler_95 = 320.54). Critically, although Nowcast-Adjusted Persistence with U7 (B1-U7) reached 97.97% Peak coverage, it required substantially wider intervals (mean width 525.66 vs. 342.86 for E3-NB); E3-NB significantly outperformed B1-U7 in Winkler_95 (-130.92, 95% CI -213.17 to -55.42, p_raw = 0.001) and median width (-22.94, -36.64 to -11.61, p_raw = 0.001). Second, for spatial cold-start calibration on held-out municipalities, source-city calibration (E5-NB-Global) significantly outperformed E5-Pois across overall coverage (+6.66 pp, +4.45 to +8.82), Peak coverage (+24.17 pp, +15.91 to +32.55; 89.58% vs. 65.41%), and Winkler_95 (-331.08, -510.42 to -195.37; 459.92 vs. 791.00; all p_raw = 0.001). Third, for online local adaptation, transitioning to E5-NB-Local yielded a non-significant Peak coverage increase (+4.05 pp, -1.48 to +9.83, p_raw = 0.174; 93.63%) while significantly widening median intervals (+21.39, +4.36 to +35.47, p_raw = 0.012) and increasing Winkler_95 (+94.56, +37.19 to +157.95, p_raw = 0.001). Appending 1 year of local training data (E6-NB) significantly improved Ramp-up coverage over E5-NB-Local (+6.33 pp, +0.25 to +13.53, p_raw = 0.048; 91.24%) and reduced Winkler_95 (-51.61, -83.93 to -16.83, p_raw = 0.006; 502.86)."
)

doc.add_heading("3.5 Outbreak Early-Warning Performance", level=2)
add_body(
    "Across 11 independent outbreak waves (696 outbreak city-days) in 2022–2023 (Table 6; Figure 7), Naive Deployment (M1) detected only 0.29% of outbreak city-days and missed 9 of 11 waves. Plug-in Bayesian nowcasting (M3) detected all 11 waves in the evaluation cohort (77.73% sensitivity, 73.31% precision, AUPRC 0.850). Delay-aware M2 point forecasts improved sensitivity to 90.09%, precision to 79.27%, and AUPRC to 0.911 at a 3.22% false alarm rate and 5.0-day median lead time (1/11 missed wave). Using the end-to-end E3-NB 95% upper bound as a preparedness signal achieved 99.14% sensitivity, no missed waves in the evaluation cohort (11/11; exact two-sided binomial 95% CI lower bound 71.5%), highest real-time AUPRC (0.918), and a 12.0-day median lead time (mean 10.0 days) at a 7.59% false alarm rate. By contrast, Nowcast-Adjusted Persistence (B1) point forecasts provided zero median lead time (0.0 d; mean 0.3 d; 84.48% sensitivity), and B1-U7 upper bounds inflated the false alarm rate to 12.09% (52.91% precision). These complementary operating points demonstrate potential utility for a two-tier early-warning protocol."
)

doc.add_heading("3.6 Meteorological Incremental Value (Week 1 and Week 2)", level=2)
add_body(
    "At Week 1 (t+1..t+7; Table 4), parsimonious 14-feature meteorology (W1: 14.15% Micro-WAPE) and 1–28 day DLNM cross-bases (W4: 14.15%) did not significantly outperform no-weather W0 (14.35%; W4 vs. W0 MAE diff -0.58, p_holm = 0.632). At Week 2 (t+8..t+14; Table 4), despite TreeSHAP meteorological attribution rising from 4.04% to 7.07% (Figure 8), no-weather W0 achieved the lowest error (MAE 64.66, Micro-WAPE 22.69%, Peak 20.93%), significantly outperforming W1 (23.76%; +1.07 pp, 95% CI +0.37 to +1.86, p_holm = 0.018) with no significant difference versus W4 (23.29%; +0.60 pp, -0.38 to +1.64, p_holm = 0.524). Because these meteorological ablations were conducted on finalized surveillance records, their findings should not be directly extrapolated to severely right-truncated real-time streams."
)

# =========================================================
# 7. Discussion & Restrained Conclusions (V4.1)
# =========================================================
doc.add_heading("4. Discussion", level=1)

doc.add_heading("4.1 Reporting-Delay Degradation and Real-Time Baselines", level=2)
add_body(
    "Our pseudo-prospective replay demonstrates that failing to account for reporting delays in ML deployment (M1: 67.72% WAPE) is worse than using raw real-time persistence (53.37%). Notably, Nowcast-Adjusted 7-Day Persistence achieved 25.33% WAPE—outperforming plug-in M3 (31.95%) and differing only modestly from delay-aware M2 (24.14%; p_raw = 0.444). This finding highlights that correcting reporting-delay bias is the primary determinant of 7-day real-time point accuracy. Although conformal calibration can also be applied to persistence baselines, paired evaluation revealed clear operational advantages for delay-aware M2: E3-NB achieved significantly sharper intervals and lower Winkler_95 than B1-U7 (-130.92, p = 0.001), M2 point forecasts delivered a 5.0-day median warning lead time versus 0.0 days for B1 persistence, and E3-NB upper bounds substantially reduced false alarms compared with B1-U7 (FAR 7.59% vs. 12.09%). Because no statistically significant additional point-forecasting gain was detected for M4 over M2 (p_holm = 0.968), new deployments can adopt M2 directly, whereas M3 remains a viable low-friction retrofit for legacy dashboards."
)

doc.add_heading("4.2 Spatial Generalization and Adaptation Boundaries", level=2)
add_body(
    "Evaluating LOCO-CV under real-time right truncation revealed an observed numerical trend toward larger transfer gaps (+2.74 pp vs. +1.39 pp under finalized data; interaction +1.34 pp, p = 0.320), likely reflecting combined heterogeneity in climate, seasonality, and local reporting-delay distributions. Appending 1 year of local right-truncated data (E6) significantly reduced aggregate transfer error (-1.38 pp, p_holm = 0.030) and reduced real-time WAPE by over 10 percentage points in Manaus and São Paulo. Conversely, the +7.84 pp degradation in Recife illustrates that adaptation benefits depend on the representativeness of the local training window; whether 2021 surveillance anomalies or Recife's heavy reporting-delay tail (IQR 2.0–12.0 d) drove this shift remains a hypothesis for future investigation. Operational onboarding should therefore monitor local calibration rather than assuming uniform gains from a single year of local data."
)

doc.add_heading("4.3 Overdispersion-Scaled Uncertainty Calibration and Early Warning", level=2)
add_body(
    "Under a 35-day operational label-availability embargo, Poisson-scaled rolling conformal (U3) suffered substantial peak-phase undercoverage (74.10% on M2; 65.41% on E5). Because dengue surges exhibit super-linear variance growth relative to mean incidence, incorporating a temporally constrained quadratic variance term (U7) substantially reduced peak-phase undercoverage (92.19% on E3-NB; 93.63% on E5-NB-Local) while avoiding the width explosion of quantile regression and CQR. Structuring calibration across three operational stages—in-domain (E3-NB), spatial cold-start (E5-NB-Global), and local adaptation (E5-NB-Local / E6-NB)—clarifies deployment pathways. Notably, E5-NB-Global significantly outperformed E5-Pois (Winkler_95 -331.08, p = 0.001) and achieved significantly better interval sharpness than E5-NB-Local (Winkler_95 -94.56, p = 0.001), indicating that source-city pooling is not merely a cold-start fallback but a strong sharpening strategy before local retraining (E6-NB) becomes available."
)
add_body(
    "Coupling E3-NB upper bounds (Tier 1 Preparedness: 11/11 waves detected in-cohort, 12.0-day median lead time) with M2 point forecasts (Tier 2 Surge Activation: 79.27% precision, 3.22% FAR) demonstrates potential utility for municipal decision-making. However, because 11 waves represent a limited sample (binomial 95% CI lower bound 71.5%) and overall interval coverage remained slightly below nominal 95% (90.54% for E3-NB), upper-bound alerts should be viewed as preliminary risk signals rather than guarantees against missed outbreaks."
)

doc.add_heading("4.4 Meteorological Horizons and Prior Literature", level=2)
add_body(
    "Neither parsimonious multi-scale weather summaries (W1) nor 1–28 day DLNM cross-bases (W4) improved out-of-sample accuracy at Week 1 or Week 2, despite Week 2 TreeSHAP meteorological attribution rising to 7.07%. At 1–2 week horizons, endogenous transmission momentum and deterministic seasonality dominate municipal incidence, and elevated post-hoc feature attribution should not be equated with out-of-sample predictive gain. Our work complements Brazilian arbovirus surveillance platforms such as Infodengue [11] and Bayesian delay models [9, 10] by jointly evaluating reporting delays, cross-city LOCO-CV, and overdispersion-scaled conformal calibration under explicit operational label-availability constraints [19, 20]."
)

doc.add_heading("4.5 Limitations", level=2)
add_body(
    "First, filtering finalized confirmed records by DT_NOTIFIC <= t constitutes a pseudo-prospective reporting-delay replay and does not capture diagnostic reclassification delays between initial notification and final laboratory confirmation. Second, our 35-day availability embargo assumes a 28-day reporting window and does not model extreme >28-day reporting tails. Third, because V4.0/V4.1 refinements (U7, E5/E6, and Week 2 ablations) were developed and evaluated on the 2022–2023 holdout period, these results represent a retrospective exploratory evaluation; prospective or independent validation on fully settled 2024–2025 cohorts with frozen parameters is required before routine deployment. Fourth, LOCO-CV was limited to eight large municipalities, and operational deployment requires near-real-time meteorological feeds rather than historical ERA5 reanalysis."
)

doc.add_heading("5. Conclusions", level=1)
add_body(
    "Delay-aware global forecasting substantially mitigated prediction degradation associated with incomplete dengue surveillance records. Under a 35-day operational label-availability constraint, negative-binomial-inspired conformal scaling improved epidemic-peak interval coverage and interval scores, including in held-out municipalities. Limited local retraining reduced aggregate spatial transfer losses, although adaptation benefits varied across cities. Upper-bound-based alerts complemented point forecasts by improving outbreak detection and warning lead time at the cost of additional false alarms. These findings support the potential utility of reporting-delay- and overdispersion-aware forecasting for municipal dengue preparedness. Nevertheless, residual interval undercoverage, diagnostic-revision uncertainty, and the exploratory nature of iterative model development warrant independent temporal and prospective validation before routine operational deployment."
)

# =========================================================
# 8. Declarations & References
# =========================================================
doc.add_heading("Declarations", level=1)
add_body("This study used exclusively de-identified, publicly available surveillance records from Brazil's Ministry of Health (DATASUS/SINAN) and required no institutional review board approval.", bold_prefix="Ethics Approval: ", indent=0)
add_body("[Insert funding grant numbers or state: This research received no specific grant from any funding agency in the public, commercial, or not-for-profit sectors.]", bold_prefix="Funding: ", indent=0)
add_body("The authors declare no competing financial or non-financial interests.", bold_prefix="Conflict of Interest: ", indent=0)
add_body("[Insert CRediT author contributions before submission.]", bold_prefix="Author Contributions: ", indent=0)
add_body("Primary datasets are publicly available via DATASUS/SINAN [22], Copernicus CDS (ERA5/ERA5-Land) [15, 16], and IBGE. End-to-end deterministic Python scripts are archived at https://github.com/fangzheng231/dengue-brazil-operational-forecast.", bold_prefix="Data and Code Availability: ", indent=0)

doc.add_heading("References", level=1)
refs = [
    "[1] World Health Organization. Dengue and severe dengue: Global situation update. Geneva: WHO; 2024.",
    "[2] Codeço CT, Oliveira SS, Ferreira DAC, et al. Fast expansion of dengue in Brazil. Lancet Reg Health Am. 2022;12:100274.",
    "[3] Sylvestre E, Joachim C, Cecilia-Joseph E, et al. Data-driven methods for dengue prediction and surveillance using real-world and Big Data: A systematic review. PLoS Negl Trop Dis. 2022;16(1):e0010056.",
    "[4] Colon-Gonzalez FJ, Bastos LS, Hofmann B, et al. Probabilistic seasonal dengue forecasting in Vietnam: A modelling study using superensembles. PLoS Med. 2021;18(3):e1003542.",
    "[5] Montero-Manso P, Hyndman RJ. Principles and algorithms for forecasting groups of time series: Locality and globality. Int J Forecast. 2021;37(4):1632–1653.",
    "[6] Mordecai EA, Cohen JM, Evans MV, et al. Detecting the impact of temperature on transmission of Zika, dengue, and chikungunya using mechanistic models. PLoS Negl Trop Dis. 2017;11(4):e0005568.",
    "[7] Lowe R, Lee SA, O'Reilly KM, et al. Combined effects of hydrometeorological hazards and urbanisation on dengue risk in Brazil. Lancet Planet Health. 2021;5(4):e209–e219.",
    "[8] Lundberg SM, Erion G, Chen H, et al. From local explanations to global understanding with explainable AI for trees. Nat Mach Intell. 2020;2(1):56–67.",
    "[9] Bastos LS, Economou T, Gomes MFC, et al. A modelling approach for correcting reporting delays in disease surveillance data. Stat Med. 2019;38(22):4363–4377.",
    "[10] McGough SF, Johansson MA, Lipsitch M, Menzies NA. Nowcasting by Bayesian Smoothing: A flexible, generalizable model for real-time epidemic tracking. PLoS Comput Biol. 2020;16(4):e1007735.",
    "[11] Codeço C, Coelho F, Cruz O, et al. Infodengue: A nowcasting system for the surveillance of arboviruses in Brazil. Rev Epidemiol Sante Publique. 2018;66:S386.",
    "[12] Collins GS, Moons KGM, Dhiman P, et al. TRIPOD+AI statement: updated guidance for reporting clinical prediction models. BMJ. 2024;385:e078378.",
    "[13] Diebold FX, Mariano RS. Comparing predictive accuracy. J Bus Econ Stat. 1995;13(3):253–263.",
    "[14] Angelopoulos AN, Bates S. Conformal prediction: A gentle introduction. Found Trends Mach Learn. 2023;16(4):494–591.",
    "[15] Muñoz-Sabater J, Dutra E, Agustí-Panareda A, et al. ERA5-Land: A state-of-the-art global reanalysis dataset for land applications. Earth Syst Sci Data. 2021;13(9):4349–4383.",
    "[16] Hersbach H, Bell B, Berrisford P, et al. The ERA5 global reanalysis. Q J R Meteorol Soc. 2020;146(730):1999–2049.",
    "[17] Ke G, Meng Q, Finley T, et al. LightGBM: A highly efficient gradient boosting decision tree. Adv Neural Inf Process Syst. 2017;30:3146–3154.",
    "[18] Chen T, Guestrin C. XGBoost: A scalable tree boosting system. Proc 22nd ACM SIGKDD. 2016;785–794.",
    "[19] Romano Y, Patterson E, Candès E. Conformalized quantile regression. Adv Neural Inf Process Syst. 2019;32:3543–3553.",
    "[20] Gibbs I, Candès E. Adaptive conformal inference under distribution shift. Adv Neural Inf Process Syst. 2021;34:1660–1672.",
    "[21] Gasparrini A. Distributed lag linear and non-linear models in R: the package dlnm. J Stat Softw. 2011;43(8):1–20.",
    "[22] Ministério da Saúde do Brasil, Departamento de Informática do SUS (DATASUS). Sistema de Informação de Agravos de Notificação (SINAN): Dengue Microdata (2010–2023). Brasília: Ministério da Saúde; 2024. Available from: https://datasus.saude.gov.br/.",
]
for rf in refs:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.3)
    r = p.add_run(rf)
    r.font.size = Pt(9.5)

doc.add_page_break()

# =========================================================
# 9. Tables 1–6 (V4.1 Complete with RT Baselines & E5/E6 Controls)
# =========================================================
doc.add_heading("Tables", level=1)

add_three_line_table(
    "Table 1. ",
    "Baseline demographic, dengue surveillance, reporting delay, and meteorological characteristics across eight Brazilian municipalities (2010–2023; N = 1,635,729 confirmed cases).",
    ["City (IBGE)", "Clim.", "2022 Pop.", "Total Cases", "Inc (/100k/day)", "Temp (°C)", "RH (%)", "Precip (mm/yr)", "Delay Med (IQR, d)", "Lab (%)"],
    [
        ["Manaus (130260)",         "Af",  "2,063,689",  "81,068",    "0.84", "26.74", "84.31", "2,580.89", "3.0 (1.0–5.0)",  "18.9"],
        ["Fortaleza (230440)",      "As",  "2,428,708",  "204,948",   "1.57", "26.76", "76.60", "954.02",   "3.0 (1.0–5.0)",  "14.5"],
        ["Recife (261160)",         "Am",  "1,488,920",  "78,625",    "0.96", "26.03", "76.94", "890.91",   "5.0 (2.0–12.0)", "10.2"],
        ["Belo Horizonte (310620)", "Cwa", "2,315,560",  "461,818",   "3.64", "21.05", "70.05", "1,058.08", "2.0 (1.0–4.0)",  "31.5"],
        ["Rio de Janeiro (330455)", "Aw",  "6,211,223",  "193,159",   "0.59", "23.77", "78.03", "1,538.62", "3.0 (1.0–5.0)",  "34.8"],
        ["São Paulo (355030)",      "Cfa", "11,451,999", "165,127",   "0.27", "19.68", "81.96", "1,207.94", "5.0 (2.0–7.0)",  "87.2"],
        ["Goiânia (520870)",        "Aw",  "1,437,366",  "229,363",   "3.13", "23.73", "63.67", "1,089.18", "3.0 (1.0–7.0)",  "24.9"],
        ["Brasília (530010)",       "Aw",  "2,817,381",  "221,621",   "1.49", "22.04", "65.23", "1,272.60", "3.0 (1.0–6.0)",  "76.5"],
        ["Total / Pooled Cohort",   "—",   "30,214,846", "1,635,729", "1.06", "23.73", "74.60", "1,324.03", "3.0 (1.0–6.0)",  "38.9"],
    ],
    "Daily incidence (cases per 100,000 inhabitants per day) is population-weighted across 40,904 city-days; meteorological metrics are unweighted 8-city averages.",
    bold_rows=[8], col_widths=[1.20, 0.35, 0.64, 0.60, 0.64, 0.46, 0.44, 0.64, 0.96, 0.50], font_sz=6.7
)

add_three_line_table(
    "Table 2. ",
    "Pseudo-prospective reporting-delay evaluation (M0–M4) and operational real-time persistence baselines with unadjusted 95% block bootstrap CIs (2022–2023 holdout set).",
    ["Track / Baseline Model", "MAE", "Micro-WAPE (95% CI)", "Bias", "Peak WAPE", "Paired Contrast (p-value)"],
    [
        ["M0: Ideal Settled (Reference)",             "40.53",  "14.24% (13.49–15.03)", "−9.51",   "12.51%", "Idealized reference"],
        ["Real-Time 7-Day Persistence (Raw RT)",      "151.88", "53.37% (51.31–55.34)", "−151.51", "54.63%", "M2 − Raw RT: −29.23 pp (p_raw=0.001)"],
        ["Nowcast-Adjusted 7-Day Persistence",        "72.09",  "25.33% (23.27–27.63)", "+4.61",   "21.55%", "M2 − Adj Persist: −1.20 pp (p_raw=0.444)"],
        ["M1: Naive Deployment (Settled XGB)",        "192.73", "67.72% (65.01–70.10)", "−191.88", "76.54%", "Worse than Raw RT Persistence"],
        ["M3: Plug-in Bayes Nowcast + Settled XGB",   "90.93",  "31.95% (29.85–34.18)", "−1.18",   "28.91%", "vs M1 MAE: −101.80 (p_holm=0.005)"],
        ["M2: Delay-Aware XGBoost",                   "68.69",  "24.14% (22.14–26.02)", "−19.91",  "23.85%", "Best overall real-time accuracy"],
        ["M4: Bayes Nowcast + Delay-Aware XGBoost",   "68.75",  "24.16% (22.34–25.85)", "−21.66",  "23.72%", "vs M3: −22.18 (0.005); vs M2: p_holm=0.968"],
    ],
    "95% CIs are unadjusted marginal percentile intervals from city-stratified 14-day block bootstrap (B = 1,000); p_holm denotes Holm–Bonferroni-adjusted p-values within the M0–M4 family.",
    bold_rows=[5, 6], col_widths=[1.76, 0.48, 1.18, 0.52, 0.56, 2.00], font_sz=6.8
)

add_three_line_table(
    "Table 3. ",
    "8-fold leave-one-city-out cross-validation (LOCO-CV) under finalized surveillance (Panel A) and pseudo-prospective real-time reporting delays (Panel B: E5 & E6; 2022–2023 holdout set).",
    ["Held-out City", "In-Domain Benchmark (95% CI)", "Zero-Shot Transfer (95% CI)", "Few-Shot 1-yr (95% CI)", "Zero-Shot − In-Domain (95% CI)", "Few-Shot − Zero-Shot (95% CI)"],
    [
        ["Panel A: Finalized Surveillance LOCO-CV (Benchmark: M0 Settled)"],
        ["Manaus (Af)",          "35.60% (30.88–40.61)", "39.07% (34.21–44.10)", "38.00%", "+3.47% (+1.65 to +5.57)", "−1.07%"],
        ["Fortaleza (As)",       "15.96% (13.70–18.62)", "16.11% (14.04–18.58)", "16.21%", "+0.14% (−0.33 to +0.63)", "+0.10%"],
        ["Recife (Am)",          "28.84% (26.19–31.75)", "29.74% (26.77–33.31)", "29.40%", "+0.89% (−0.04 to +1.99)", "−0.34%"],
        ["Belo Horizonte (Cwa)", "16.72% (13.44–20.55)", "15.46% (12.83–19.60)", "15.85%", "−1.26% (−3.44 to +0.79)", "+0.39%"],
        ["Rio de Janeiro (Aw)",  "13.69% (11.68–16.38)", "14.58% (12.63–17.18)", "14.40%", "+0.89% (−0.18 to +2.05)", "−0.18%"],
        ["São Paulo (Cfa)",      "13.23% (11.04–16.12)", "17.41% (14.70–20.31)", "15.35%", "+4.19% (+1.72 to +6.84)", "−2.06% (−4.18 to −0.12)"],
        ["Goiânia (Aw)",         "13.58% (12.35–14.85)", "15.99% (13.92–18.36)", "16.31%", "+2.40% (+0.89 to +4.04)", "+0.32%"],
        ["Brasília (Aw)",        "13.35% (11.99–14.92)", "13.97% (12.36–15.73)", "14.14%", "+0.62% (−0.43 to +1.46)", "+0.17%"],
        ["Pooled Micro-WAPE",    "14.24% (13.50–15.03)", "15.64% (14.68–16.59)", "15.56%", "+1.39 pp (+0.82 to +2.01, p=0.003)", "−0.08 pp (p=0.662)"],
        ["Panel B: Pseudo-Prospective Real-Time Right-Truncated LOCO-CV (Benchmark: M2 Delay-Aware; E5 Zero-Shot, E6 Few-Shot)"],
        ["Manaus (Af)",          "41.45% (34.63–49.46)", "66.64% (57.16–79.70)", "53.78% (45.02–63.94)", "+25.19% (+17.63 to +33.51)", "−12.86% (−17.32 to −9.23)"],
        ["Fortaleza (As)",       "20.88% (17.80–24.42)", "24.96% (21.45–28.31)", "26.31% (22.09–30.46)", "+4.09% (+0.43 to +7.67)",   "+1.34% (−0.63 to +3.09)"],
        ["Recife (Am)",          "36.62% (32.34–41.46)", "35.36% (31.90–39.13)", "43.20% (34.81–53.33)", "−1.26% (−4.58 to +1.44)",   "+7.84% (+0.65 to +15.63)"],
        ["Belo Horizonte (Cwa)", "27.51% (20.01–35.23)", "23.31% (15.33–31.78)", "21.98% (14.69–30.01)", "−4.21% (−8.31 to +0.94)",   "−1.33% (−2.63 to −0.12)"],
        ["Rio de Janeiro (Aw)",  "18.16% (15.28–21.56)", "26.49% (20.79–33.18)", "24.56% (18.92–30.69)", "+8.33% (+3.26 to +13.89)",  "−1.93% (−3.14 to −0.97)"],
        ["São Paulo (Cfa)",      "20.25% (17.63–23.83)", "32.70% (27.96–37.02)", "22.48% (17.35–28.76)", "+12.45% (+7.63 to +16.25)", "−10.22% (−15.38 to −2.83)"],
        ["Goiânia (Aw)",         "28.18% (24.12–31.15)", "25.29% (22.08–29.77)", "26.62% (23.72–30.32)", "−2.89% (−7.62 to +3.82)",   "+1.33% (−0.47 to +3.10)"],
        ["Brasília (Aw)",        "23.50% (19.73–27.87)", "26.34% (22.87–29.96)", "25.01% (21.56–28.61)", "+2.85% (−0.26 to +5.10)",   "−1.33% (−2.33 to −0.20)"],
        ["Pooled Micro-WAPE",    "24.14% (22.25–26.10)", "26.87% (24.93–28.90)", "25.49% (23.70–27.39)", "+2.74 pp (+0.44 to +5.14, p=0.052)", "−1.38 pp (−2.48 to −0.36, p=0.030)"],
    ],
    "In Panel B, E6 vs. M2 showed +1.36 pp (unadjusted 95% CI −0.71 to +3.46, p_holm = 0.168). The delay-by-spatial interaction contrast was +1.34 pp (95% CI −1.23 to +3.86, p_raw = 0.320).",
    bold_rows=[9, 19], subheader_rows=[0, 10], col_widths=[1.04, 1.06, 1.06, 1.06, 1.16, 1.12], font_sz=6.4
)

add_three_line_table(
    "Table 4. ",
    "Multi-horizon meteorological feature ablation at Week 1 (t+1 to t+7) and Week 2 (t+8 to t+14) on the 2022–2023 holdout set.",
    ["Horizon & Configuration", "MAE", "Micro-WAPE", "Macro-WAPE", "Ramp WAPE", "Peak WAPE", "Paired Diff vs W0 (p_holm)"],
    [
        ["Week 1 Forecast (t+1 to t+7; n = 5,784 city-days)"],
        ["W0: No Weather (Model A)",           "40.84", "14.35%", "19.11%", "13.10%", "12.80%", "Reference"],
        ["W1: Parsimonious 14-Feat (Model B)", "40.28", "14.15%", "18.83%", "13.20%", "12.37%", "−0.20 pp"],
        ["W4: 1–28d DLNM Cross-Bases",         "40.26", "14.15%", "18.84%", "13.13%", "12.37%", "MAE −0.58 (p_holm = 0.632)"],
        ["Week 2 Forecast (t+8 to t+14; n = 5,728 city-days)"],
        ["W0: No Weather (Model A)",           "64.66", "22.69%", "27.16%", "22.14%", "20.93%", "Reference (Best Week 2)"],
        ["W1: Parsimonious 14-Feat (Model B)", "67.70", "23.76%", "28.06%", "24.42%", "22.12%", "+1.07 pp (+0.37 to +1.86; p_holm = 0.018)"],
        ["W4: 1–28d DLNM Cross-Bases",         "66.37", "23.29%", "27.57%", "24.50%", "21.41%", "+0.60 pp (−0.38 to +1.64; p_holm = 0.524)"],
    ],
    "Paired 14-day block bootstrap (B = 1,000) with Holm–Bonferroni correction confirms no statistically significant out-of-sample meteorological gain at Week 1 or Week 2.",
    bold_rows=[2, 3, 5], subheader_rows=[0, 4], col_widths=[1.68, 0.52, 0.66, 0.68, 0.64, 0.64, 1.68], font_sz=6.8
)

add_three_line_table(
    "Table 5. ",
    "End-to-end 95% prediction interval calibration under the 35-day operational label-availability embargo (28-day reporting-window assumption; 2022–2023 holdout set).",
    ["Experiment / Method", "All Cov", "Ramp Cov", "Peak Cov", "Mean Width", "Med Width", "Winkler_95", "Notes / Paired Diff vs U3 (95% CI)"],
    [
        ["Ideal Settled Forecast Track (M0)"],
        ["E0: M0 + U0 (Split Pois)",                "92.31%", "89.54%", "70.19%", "139.67", "98.88",  "417.86", "Static baseline (WIS 20.47)"],
        ["M0 + U1 (XGB Quantile)",                  "98.50%", "99.51%", "94.65%", "920.23", "555.29", "955.09", "Severe width inflation"],
        ["M0 + U2 (Incidence CQR)",                 "97.94%", "99.51%", "94.65%", "917.09", "553.26", "952.73", "Severe width inflation"],
        ["M0 + U3 (Rolling Pois 35d)",              "89.63%", "78.83%", "75.25%", "172.26", "88.68",  "424.53", "Reference (35-d embargo)"],
        ["M0 + U7 (NB-MoM 35d)",                    "92.67%", "97.08%", "95.51%", "258.50", "94.59",  "320.54", "Peak +20.26 pp; Wink −103.99 (−172.6 to −49.6)"],
        ["In-Domain Real-Time Right-Truncated Tracks (B1, M2 & M4, 35-day Embargo)"],
        ["B1-U3: Nowcast-Adj Persist + Pois (35d)", "87.64%", "70.32%", "82.05%", "298.53", "134.50", "666.36", "Real-time persistence Poisson control"],
        ["B1-U7: Nowcast-Adj Persist + NB (35d)",   "91.58%", "90.51%", "97.97%", "525.66", "131.12", "623.23", "Wider than E3-NB (Wink +130.92, p=0.001)"],
        ["E3: M2 + U3 (Rolling Pois 35d)",          "85.65%", "62.29%", "74.10%", "240.77", "104.23", "811.18", "Reference (Real-time E3)"],
        ["E3-NB: M2 + U7 (NB-MoM 35d)",             "90.54%", "88.81%", "92.19%", "342.86", "108.18", "492.31", "Peak +18.09 pp; Wink −318.87 (−551.2 to −155.6)"],
        ["E4: M4 + U3 (Rolling Pois 35d)",          "85.96%", "63.75%", "72.50%", "242.74", "107.47", "789.01", "—"],
        ["E4-NB: M4 + U7 (NB-MoM 35d)",             "91.34%", "90.75%", "91.61%", "349.55", "109.21", "475.10", "Lowest in-domain real-time Winkler_95"],
        ["Held-Out Municipality Real-Time Controls (E5 & E6, 35-day Embargo)"],
        ["E5-Pois: E5 + Local Rolling Pois (35d)",  "85.30%", "59.85%", "65.41%", "253.21", "119.48", "791.00", "Held-out Poisson reference"],
        ["E5-NB-Global: E5 + Source-City NB (35d)", "91.96%", "78.35%", "89.58%", "335.76", "105.69", "459.92", "True zero-shot cold-start (best cross-city Wink)"],
        ["E5-NB-Local: E5 + Online Local NB (35d)", "90.04%", "84.91%", "93.63%", "416.93", "127.08", "554.47", "Zero-shot transfer + online local calibration"],
        ["E6-NB: E6 (1-yr) + Online Local NB (35d)","90.21%", "91.24%", "89.58%", "376.80", "128.89", "502.86", "Highest held-out Ramp-up coverage"],
    ],
    "Paired 14-day block bootstrap (B = 1,000) Winkler_95 contrasts: E3-NB − B1-U7 = −130.92 (−213.17 to −55.42, p = 0.001); E5-NB-Global − E5-Pois = −331.08 (−510.42 to −195.37, p = 0.001); E5-NB-Local − E5-NB-Global = +94.56 (+37.19 to +157.95, p = 0.001); E6-NB − E5-NB-Local = −51.61 (−83.93 to −16.83, p = 0.006).",
    bold_rows=[5, 10, 15, 16, 17], subheader_rows=[0, 6, 13], col_widths=[1.64, 0.48, 0.50, 0.50, 0.54, 0.52, 0.56, 1.76], font_sz=6.4
)

add_three_line_table(
    "Table 6. ",
    "Public health outbreak early-warning evaluation against frozen 2010–2020 city-specific Q90 thresholds across 11 independent outbreak waves (696 outbreak city-days; 2022–2023 holdout set).",
    ["Alert Strategy / Protocol Tier", "Sensitivity", "Precision", "FAR", "AUPRC", "Missed Waves", "Median Lead", "Mean Lead"],
    [
        ["M0 Point (Ideal Settled Reference)",         "89.08%", "89.86%", "1.38%", "0.970", "0 / 11", "0.0 d",  "3.1 d"],
        ["M1 Point (Naive Deployment)",                "0.29%",  "33.33%", "0.08%", "0.826", "9 / 11", "6.0 d",  "6.0 d"],
        ["B1 Point (Nowcast-Adj Persistence)",         "84.48%", "77.98%", "3.26%", "0.924", "0 / 11", "0.0 d",  "0.3 d"],
        ["B1-U7 Upper Bound (35d NB-MoM)",             "99.28%", "52.91%", "12.09%","0.936", "0 / 11", "13.0 d", "10.9 d"],
        ["M3 Point (Plug-in Bayes Nowcast)",           "77.73%", "73.31%", "3.87%", "0.850", "0 / 11", "5.0 d",  "4.0 d"],
        ["M2 Point — Tier 2 Surge Activation",         "90.09%", "79.27%", "3.22%", "0.911", "1 / 11", "5.0 d",  "5.7 d"],
        ["E3 Upper Bound (M2 + U3 35d)",               "97.56%", "63.52%", "7.67%", "0.886", "0 / 11", "10.0 d", "6.8 d"],
        ["E3-NB Upper Bound — Tier 1 Preparedness",    "99.14%", "64.13%", "7.59%", "0.918", "0 / 11", "12.0 d", "10.0 d"],
    ],
    "FAR: False Alarm Rate (FP / [FP + TN]). AUPRC computed using the continuous predicted-to-threshold ratio. For 11/11 waves detected, the exact two-sided Clopper–Pearson 95% CI lower bound is 71.5%.",
    bold_rows=[5, 7], col_widths=[2.02, 0.66, 0.64, 0.54, 0.58, 0.74, 0.66, 0.66], font_sz=6.8
)

doc.add_page_break()

# =========================================================
# 10. Figures 1–7
# =========================================================
doc.add_heading("Figures and Figure Legends", level=1)

figures_meta = [
    (
        "Figure 1. ",
        "End-to-end operational dengue forecasting framework under real-world surveillance constraints (V4.1). The architecture integrates multi-source inputs (SINAN, ERA5-Land/ERA5, IBGE), pseudo-prospective right-truncated replay and empirical-Bayes nowcasting (RQ1), transferable feature representation, global panel Poisson XGBoost forecasting and 8-fold LOCO-CV spatial transfer (RQ2), 35-day availability-aware negative-binomial-inspired conformal calibration (U7; RQ3), and a two-tier municipal outbreak early-warning evaluation, supported by cross-cutting temporal validation.",
        fig_dir / "V4_Figure1_Framework.png",
        6.4
    ),
    (
        "Figure 2. ",
        "Spatial distribution, Köppen climate zones, and cumulative dengue burden across the eight study municipalities in Brazil (2010–2023; N = 1,635,729 confirmed cases). Circle area scales proportionally with total harmonized cases; colors denote tropical rainforest/monsoon (Manaus Af, Recife Am), tropical savanna/dry-summer (Fortaleza As, Rio de Janeiro Aw, Goiânia Aw, Brasília Aw), and humid subtropical (Belo Horizonte Cwa, São Paulo Cfa) climates.",
        v1_fig_dir / "Figure_Map_8cities_Brazil.png",
        5.1
    ),
    (
        "Figure 3. ",
        "Long-term municipal dengue incidence dynamics, frozen epidemic phases, and surveillance reporting-delay distributions (2010–2023). (A) Seven-day backward moving average of daily incidence per 100,000 inhabitants with Ramp-up (amber) and Peak (red) phases shaded and the January 1, 2022 holdout split marked by dashed lines. (B) Reporting-delay density (DT_NOTIFIC - DT_SIN_PRI, 0–30 days; median 3.0 days, IQR 1.0–6.0 d). (C) Empirical cumulative distribution functions (ECDF) of real-time case completeness by city (day 0: 12.1%, day 3: 57.6%, day 7: 84.6%).",
        v1_fig_dir / "Figure2_epidemiology_and_delay.png",
        6.2
    ),
    (
        "Figure 4. ",
        "Pseudo-prospective reporting-delay tracks (M0–M4) and real-time persistence baselines on the 2022–2023 holdout set. (A) Overall Micro-WAPE (with 95% block bootstrap CIs) and Epidemic Peak WAPE (%) across M0–M4, Raw Real-Time Persistence (53.37%), and Nowcast-Adjusted Persistence (B1: 25.33%). (B) Observed settled 7-day cumulative cases versus M2 (Delay-Aware XGBoost), B1 (Nowcast-Adjusted Persistence), and M1 (Naive Deployment) during the 2022 outbreak wave.",
        fig_dir / "V2_Figure_Nowcasting_M0_M4.png",
        6.2
    ),
    (
        "Figure 5. ",
        "8-fold leave-one-city-out cross-validation (LOCO-CV) spatial transfer and 1-year local adaptation under finalized and real-time surveillance (2022–2023 holdout set). (A) City-level and pooled zero-shot transfer gaps (Δ WAPE, pp, with 95% CIs) under finalized (LOCO − M0) versus real-time right-truncated surveillance (E5 − M2). (B) Real-time 1-year few-shot adaptation effect (E6 − E5, pp, with 95% CIs; pooled −1.38 pp, p_holm = 0.030), showing substantial gains in Manaus (−12.86 pp) and São Paulo (−10.22 pp) alongside heterogeneity in Recife (+7.84 pp).",
        fig_dir / "V2_Figure_LOCO_CrossCity.png",
        6.2
    ),
    (
        "Figure 6. ",
        "End-to-end 95% prediction interval calibration trade-offs under the 35-day operational label-availability embargo (2022–2023 holdout set). (A) Epidemic Peak-phase empirical coverage (%) versus 95% Winkler interval score across in-domain (M0, B1, M2, M4) and held-out municipality (E5, E6) tracks, illustrating the coverage–sharpness advantage of NB-scaled conformal (U7) and source-city cold-start calibration (E5-NB-Global) over Poisson conformal (U3) and persistence (B1-U7). (B) Real-time 95% interval envelopes comparing E3-NB, E3 (Poisson), and the wider B1-U7 upper bound during the 2022 outbreak wave.",
        fig_dir / "V2_Figure_Uncertainty_U0_U4.png",
        6.2
    ),
    (
        "Figure 7. ",
        "Two-tier municipal outbreak early-warning performance across 11 independent outbreak waves (2022–2023 holdout set; frozen 2010–2020 city-specific Q90 thresholds). (A) Wave-by-wave warning lead time (days prior to wave onset; positive values indicate earlier detection, red crosses denote missed waves) comparing Tier 1 preparedness alerts (E3-NB 95% upper bound: 11/11 waves detected in-cohort, 12.0-day median lead time), Tier 2 surge activation (M2 point forecast: 10/11 waves detected, 5.0-day median lead time), and Naive Deployment (M1: 9/11 waves missed). (B) Aggregate trade-offs across sensitivity, precision, false alarm rate (FAR), and wave detection rate.",
        fig_dir / "V4_1_Figure_EarlyWarning_Waves.png",
        6.2
    ),
    (
        "Figure 8. ",
        "Exact TreeSHAP predictive attribution shift across epidemic phases and forecast horizons in Global XGBoost Model B. (A) Stacked non-endogenous mean |SHAP| share across Week 1 phases and Week 2 (t+8 to t+14), showing meteorological attribution rising from 4.04% to 7.07% despite no out-of-sample Week 2 accuracy gain (Table 4). (B) Individual meteorological feature share shift. (C, D) Nonlinear TreeSHAP dependence curves in log-count space.",
        v1_fig_dir / "Figure4_shap_interpretability.png",
        6.2
    ),
]

for f_prefix, f_legend, f_path, img_w in figures_meta:
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(4)
    p_img.paragraph_format.keep_with_next = True
    if f_path.exists():
        p_img.add_run().add_picture(str(f_path), width=Inches(img_w))
    else:
        r_miss = p_img.add_run(f"[Figure not found: {f_path}]")
        r_miss.bold = True

    p_leg = doc.add_paragraph()
    p_leg.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_leg.paragraph_format.line_spacing = 1.25
    p_leg.paragraph_format.space_after = Pt(14)
    r1 = p_leg.add_run(f_prefix)
    r1.bold = True
    r1.font.size = Pt(9.5)
    r2 = p_leg.add_run(f_legend)
    r2.font.size = Pt(9.5)

out_path = rep_dir / "Full_Manuscript_Dengue_Brazil_V4.2_EN.docx"
doc.save(out_path)
print(f"\nDone! V4.1 Final English Manuscript saved to:\n  {out_path.resolve()}")

if pkg_dir.exists():
    shutil.copy2(out_path, pkg_ms_v41)
    if pkg_ms_old.exists():
        pkg_ms_old.unlink()
    print(f"Synced to Submission Package:\n  {pkg_ms_v41.resolve()}")
