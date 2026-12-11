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
pkg_ms = Path("Submission_Package_Dengue_Brazil_V4.0/01_Manuscript/Manuscript_Dengue_Forecasting_Brazil_V4.0.docx")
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

def set_cell_margins(cell, top=30, bottom=30, left=24, right=24):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)

def add_three_line_table(title_prefix, title_text, headers, rows, note_text,
                         bold_rows=None, subheader_rows=None, col_widths=None, font_sz=6.8):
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
        set_cell_margins(cell, top=38, bottom=38, left=20, right=20)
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
            set_cell_margins(merged, top=28, bottom=20, left=20, right=20)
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
            set_cell_margins(cell, top=24, bottom=24, left=20, right=20)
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
# 3. Title Page & Structured Abstract (V4.0 + E5/E6)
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
rs = p_sub.add_run("Running Title: Reliable Dengue Forecasting Under Real-World Surveillance Constraints")
rs.italic = True
rs.font.size = Pt(10.5)

doc.add_heading("Abstract", level=1)
add_body(
    "Machine learning models achieve strong accuracy on finalized dengue surveillance datasets, yet operational municipal deployment is undermined by three coupled real-world constraints: reporting-delay right truncation, spatial heterogeneity across unseen municipalities, and severe prediction-interval under-coverage during overdispersed epidemic peaks.",
    bold_prefix="Background: ", indent=0
)
add_body(
    "To develop and validate an end-to-end operational dengue forecasting framework addressing data reliability (reporting delays), spatial generalization (cross-city transfer under both finalized and right-truncated surveillance), and forecast reliability (maturity-aware uncertainty calibration and outbreak early warning) within a population-offset global panel Poisson XGBoost architecture.",
    bold_prefix="Objective: ", indent=0
)
add_body(
    "We harmonized 1,635,729 confirmed dengue cases (2010–2023; 40,904 city-days) across eight major Brazilian municipalities spanning six Köppen climate zones, aligned with ERA5-Land/ERA5 meteorology and IBGE population offsets. Using 2010–2021 for development/validation and 2022–2023 as a holdout evaluation set (5,784 city-days), we conducted: (1) pseudo-prospective reporting-delay replay comparing five tracks (M0–M4) including rolling empirical-Bayes nowcasting; (2) 8-fold leave-one-city-out cross-validation (LOCO-CV) for zero-shot model transfer and 1-year few-shot retraining under both finalized data and right-truncated real-time data (E5/E6); (3) end-to-end uncertainty calibration under a strict 35-day operational label-maturity embargo (7-day horizon + 28-day reporting window), introducing causal rolling Negative Binomial overdispersed conformal scaling (U7) evaluated across settled (M0), delay-aware (E3-NB/E4-NB), and unseen-city real-time (E5-NB) tracks; (4) two-tier outbreak early-warning evaluation against frozen city-specific Q90 thresholds (11 independent waves); and (5) Week 1 (t+1..t+7) and Week 2 (t+8..t+14) meteorological ablations (W0, W1, W4). Inference used paired city-stratified 14-day block bootstrap (B = 1,000) with Holm–Bonferroni correction.",
    bold_prefix="Methods: ", indent=0
)
add_body(
    "Under pseudo-prospective reporting-delay replay: (1) Plug-in Bayesian nowcasting (M3) cut Naive Deployment (M1) Micro-WAPE from 67.72% (95% CI 65.01%–70.10%) to 31.95% (29.85%–34.18%; p_holm = 0.005) and nearly eliminated bias (-1.18 cases), while end-to-end delay-aware training (M2: 24.14%; M4: 24.16%) further outperformed M3 (p_holm = 0.005), with no significant additional point-accuracy gain for M4 over M2 (p_holm = 0.968). (2) In 8-fold LOCO-CV, finalized zero-shot transfer achieved 15.64% Micro-WAPE versus 14.24% in-domain (non-significant gaps in 5/8 cities). Under joint right-truncated real-time LOCO-CV, zero-shot transfer (E5) achieved 26.87% (24.93%–28.90%) versus 24.14% (22.25%–26.10%) for in-domain M2 (+2.74 pp, p_holm = 0.052); adding 1 year of local training data (E6) significantly reduced Micro-WAPE by -1.38 pp (95% CI -2.48 to -0.36, p_holm = 0.030) to 25.49%, closing the gap with 12-year in-domain M2 (+1.36 pp, p_holm = 0.168) and cutting real-time transfer error by -12.86 pp in Manaus and -10.22 pp in São Paulo. (3) Under the 35-day maturity embargo, causal Negative Binomial conformal scaling (U7) substantially outperformed Poisson rolling conformal (U3): Peak coverage rose from 75.25% to 95.51% on settled M0 (Winkler_95 320.54 vs. 424.53), from 74.10% to 92.19% on end-to-end E3-NB (Winkler_95 492.31 vs. 811.18; diff -318.87, -551.23 to -155.57), and reached 93.63% Peak coverage (90.04% overall) under the triple stress test of unseen cities plus reporting delays (E5-NB). (4) For outbreak early warning, M1 missed 9/11 waves (0.29% sensitivity), whereas a two-tier protocol using E3-NB upper bounds (Tier 1 Preparedness: 99.14% sensitivity, 0/11 missed waves, 12.0-day median lead time, AUPRC 0.918) and M2 point forecasts (Tier 2 Surge Activation: 90.09% sensitivity, 79.27% precision, 3.22% false alarm rate) achieved actionable reliability. (5) Meteorological features yielded no significant out-of-sample gains at Week 1 (W4 vs. W0 p_holm = 0.632) or Week 2 (W0 22.69% vs. W1 23.76% [p_holm = 0.018] and W4 23.29% [p_holm = 0.524]).",
    bold_prefix="Results: ", indent=0
)
add_body(
    "Integrating delay-aware global panel forecasting with 35-day maturity-aware Negative Binomial conformal calibration resolves real-time underprediction and peak-phase interval collapse even across unseen municipalities, enabling a zero-miss two-tier municipal dengue early-warning protocol.",
    bold_prefix="Conclusions: ", indent=0
)
add_body(
    "Dengue fever; Operational forecasting; Reporting delay; Bayesian nowcasting; Leave-one-city-out cross-validation; Conformal prediction; Negative Binomial overdispersion; Early warning; Brazil.",
    bold_prefix="Keywords: ", indent=0
)

doc.add_page_break()

# =========================================================
# 4. Introduction
# =========================================================
doc.add_heading("1. Introduction", level=1)
add_body(
    "Dengue fever is among the fastest-expanding arboviral threats globally, with Brazil bearing a disproportionate share of endemic transmission and recurrent urban epidemics [1, 2]. Timely municipal short-term forecasting is vital for operational public health decisions, including targeted vector control, clinical triage staffing, and inpatient surge capacity planning [2, 3]. Although machine learning (ML) models achieve impressive accuracy on retrospective, finalized surveillance benchmarks [3, 4], translating them into routine municipal early-warning systems remains impeded by a fundamental gap between idealized retrospective evaluation and real-world surveillance constraints."
)
add_body(
    "To bridge this gap, this study addresses a single overarching research question: how can we achieve accurate, spatially transferable, and uncertainty-calibrated short-term dengue forecasting under coupled real-world surveillance constraints? We decompose this problem into three progressive research questions (Figure 1):"
)
add_body(
    "First (RQ1 — Data Reliability under Reporting Delays): In Brazil's Sistema de Informação de Agravos de Notificação (SINAN) [22], multi-day lags between symptom onset (DT_SIN_PRI) and notification (DT_NOTIFIC) cause severe right truncation of recent daily counts [9, 10]. Deploying models trained on finalized historical data onto right-truncated feeds triggers severe underprediction during accelerating outbreaks. A systematic, leakage-free comparison between two-stage plug-in Bayesian nowcasting and end-to-end delay-aware training is required to guide both legacy-system retrofits and new deployments [10, 11]."
)
add_body(
    "Second (RQ2 — Spatial Generalization to Unseen Municipalities): Pooling multi-city data mitigates single-city overfitting [4, 5], yet reliance on city one-hot fixed effects prevents transfer to new jurisdictions. Rigorous leave-one-city-out cross-validation (LOCO-CV)—evaluated under both finalized and real-time right-truncated surveillance—is needed to quantify inter-city transfer heterogeneity and determine whether limited local data can adapt global models to climatically distinct municipalities."
)
add_body(
    "Third (RQ3 — Forecast Reliability, Overdispersed Uncertainty Calibration, and Early Warning): Extreme overdispersion and regime shifts during dengue surges violate the exchangeability assumption of static split conformal prediction [14], causing severe peak-phase under-coverage. Conversely, direct quantile regression and conformalized quantile regression (CQR) often produce impractically wide intervals under heavy-tailed counts [19, 20]. Crucially, operational rolling conformal calibration must respect label maturity: for a 7-day forecast target subject to up to 28 days of reporting delay, historical residuals require 7 + 28 = 35 days before maturing. Whether Negative Binomial overdispersed conformal scaling can recover peak-phase coverage under a strict 35-day maturity embargo—even under simultaneous reporting delays and cross-city transfer—and translate into actionable public health outbreak early warning remains untested."
)
add_body(
    "Supporting these three core questions, we also evaluate the incremental out-of-sample value of parsimonious multi-scale and distributed lag non-linear model (DLNM) meteorological representations [6, 7, 21] across both Week 1 (t+1 to t+7) and Week 2 (t+8 to t+14) horizons. Following the TRIPOD+AI statement [12], we validate this end-to-end framework across 1,635,729 confirmed dengue cases over 14 years (2010–2023) in eight major Brazilian municipalities."
)

# =========================================================
# 5. Methods
# =========================================================
doc.add_heading("2. Materials and Methods", level=1)

doc.add_heading("2.1 Study Cohort, Data Harmonization, and Temporal Partitioning", level=2)
add_body(
    "We analyzed daily dengue surveillance across eight major Brazilian municipalities from January 1, 2010, through December 31, 2023 (40,904 city-days): Manaus (Af), Fortaleza (As), Recife (Am), Belo Horizonte (Cwa), Rio de Janeiro (Aw), São Paulo (Cfa), Goiânia (Aw), and Brasília (Aw), spanning four macro-regions, six Köppen climate zones, and 30,214,846 residents (Table 1; Figure 2). From 2,188,237 raw SINAN records obtained via Brazil's Ministry of Health (DATASUS) [22], confirmed cases were harmonized across the 2014 classification transition (2010–2013: CLASSI_FIN in {1, 2, 3, 4}; 2014–2023: CLASSI_FIN in {10, 11, 12}); excluding discarded/inconclusive records, out-of-range dates, and negative reporting lags yielded 1,635,729 confirmed cases (38.9% laboratory-confirmed, CRITERIO = 1)."
)
add_body(
    "Daily 2-m mean, maximum, and minimum air temperature and 2-m dewpoint temperature were extracted from ECMWF ERA5-Land (0.1° spatial resolution) [15], with daily relative humidity (RH, %) derived via the Magnus–Tetens saturation vapor pressure approximation from 2-m temperature (T) and dewpoint (T_d): RH = 100 * exp(17.625 * T_d / (243.04 + T_d)) / exp(17.625 * T / (243.04 + T)). Daily total precipitation was extracted from ERA5 (0.25°) [16], and annual municipal population denominators were obtained from IBGE."
)
add_body(
    "The study was partitioned chronologically into a development/validation period (2010–2021, with 5-fold expanding rolling-origin CV over 2017–2021; Table S1) and a holdout evaluation set (2022–2023). Across the 730 calendar days of 2022–2023, the final 7 days of December 2023 lack complete [t+1, t+7] 7-day cumulative targets, yielding exactly 723 evaluation days per city and 5,784 holdout city-days (5,840 minus 56 boundary city-days). City-specific epidemic phase thresholds were frozen on 2010–2020 7-day backward moving-average daily cases (cases_ma7): Peak (>= Q90; 691 holdout city-days), Ramp-up (Q75 <= cases_ma7 < Q90 with 7-day growth > 15%; 411 city-days), and Baseline (4,682 city-days). The primary forecast target was 7-day cumulative confirmed cases over [t+1, t+7], with Week 2 cumulative cases over [t+8, t+14] (5,728 holdout city-days) evaluated in multi-horizon meteorological ablations. The core forecaster was a global panel Poisson XGBoost model (count:poisson) [18] with a centered population log-offset passed via base_margin = log(Pop_i * r_train), where r_train = sum(y_train) / sum(Pop_i)."
)

doc.add_heading("2.2 Pseudo-Prospective Reporting-Delay Replay and Bayesian Nowcasting (RQ1)", level=2)
add_body(
    "Because historical SINAN microdata provide final case classification (CLASSI_FIN) alongside notification dates (DT_NOTIFIC) without archived daily diagnostic-update snapshots, filtering finalized confirmed cases by DT_NOTIFIC <= t constitutes a pseudo-prospective reporting-delay replay rather than a full diagnostic-revision replay. At every forecast origin t, right-truncated counts R_{i,s}^{(a)} for city i, symptom-onset date s = t - a, and lag a in {0, 1, ..., 28} were reconstructed strictly from notifications with DT_NOTIFIC <= t. Let N_{i,s} denote latent confirmed cases for onset date s reported within a finite operational horizon D_max = 28 days. Conditional on N_{i,s} and the city- and month-specific cumulative reporting completeness F_{i,m}(a) = P(D <= a | D <= 28, i, m), observed counts follow a binomial likelihood:"
)
add_equation("R_{i,s}^{(a)} | N_{i,s} ~ Binomial(N_{i,s}, F_{i,m}(a))")
add_body(
    "To prevent look-ahead leakage, F_{i,m}(a) was updated monthly using only historical onset dates within [t - 365 d, t - 29 d] whose 0–28 day reporting window had elapsed by t, stabilized via empirical-Bayes shrinkage toward the pooled 8-city curve F_pool,m(a) with prior weight w_0 = 200:"
)
add_equation("F_{i,m}(a) = (n_{i,m} * F_hat_{i,m}(a) + w_0 * F_pool,m(a)) / (n_{i,m} + w_0)")
add_body(
    "Placing a conjugate Gamma prior on the latent rate lambda_{i,s} ~ Gamma(alpha_0, beta_{i,t}) with alpha_0 = 1.5 and beta_{i,t} = alpha_0 / mu_{i,t} (where mu_{i,t} is city i's trailing 14–28 day mean observed daily cases) yields a closed-form posterior expected nowcast:"
)
add_equation("E[N_{i,s} | R_{i,s}^{(a)}] = R_{i,s}^{(a)} + (1 - F_{i,m}(a)) * (alpha_0 + R_{i,s}^{(a)}) / (beta_{i,t} + F_{i,m}(a))")
add_body(
    "with 95% credible bounds derived from the corresponding Negative Binomial predictive distribution for unreported cases U_{i,s} = N_{i,s} - R_{i,s}^{(a)}. Five operational tracks were benchmarked: M0 (Ideal Settled benchmark), M1 (Naive Deployment: settled training, right-truncated testing), M2 (Delay-Aware XGBoost: right-truncated training and testing), M3 (Plug-in Bayesian Nowcasting + Settled XGBoost without retraining), and M4 (Joint Bayesian Nowcasting + Delay-Aware XGBoost)."
)

doc.add_heading("2.3 Cross-City Generalization Under Finalized and Real-Time Surveillance (RQ2)", level=2)
add_body(
    "To evaluate spatial generalization to unseen municipalities, city one-hot fixed effects were replaced with six transferable static priors (latitude, longitude, tropical/savanna/subtropical climate indicators, and log-population). Across 8 LOCO folds, each held-out city was completely excluded from 2010–2021 model training and evaluated on 2022–2023 under: (1) Zero-Shot Model Transfer (zero target-city cases during training; recent local surveillance lags provided at inference time); and (2) Few-Shot Retraining (appending 1 year [2021] of target-city training data to the 7-city pool). Crucially, we executed this 8-fold LOCO-CV protocol under both finalized surveillance data (benchmarked against settled M0) and pseudo-prospective right-truncated real-time data (E5: Real-Time Zero-Shot M2-LOCO; E6: Real-Time 1-Year Few-Shot M2-LOCO, benchmarked against in-domain delay-aware M2)."
)

doc.add_heading("2.4 Maturity-Aware Overdispersed Conformal Calibration (RQ3)", level=2)
add_body(
    "For a 7-day forecast target [t+1, t+7] subject to up to 28 days of reporting delay, historical prediction residuals require 7 + 28 = 35 days before labels mature under real-world reporting constraints. We therefore enforced a strictly causal 35-day label-maturity embargo as the primary operational calibration setting (with 7-, 42-, and 60-day embargoes and 30–120 day rolling windows evaluated in Supplementary Tables S5–S6)."
)
add_body(
    "Alongside static split Poisson conformal (U0), XGBoost quantile regression (U1), incidence-space CQR (U2) [19], 90-day rolling Poisson conformal (U3), and online ACI-CQR (U4) [20], we introduced causal rolling Negative Binomial overdispersed conformal scaling (U7). At each forecast origin t, an overdispersion parameter phi_hat_t is estimated causally via method-of-moments over the city's matured 90-day residual buffer: phi_hat_t = clip(mean((y_j - mu_hat_j)^2 - mu_hat_j) / (mean(mu_hat_j^2) + 1e-6), 0, 2.0). The nonconformity score and 95% prediction interval are:"
)
add_equation("s_t = |y_t - mu_hat_t| / sqrt(mu_hat_t + phi_hat_t * mu_hat_t^2 + eps),   [L_t, U_t] = [max(0, mu_hat_t - q_t * sigma_t), mu_hat_t + q_t * sigma_t]")
add_body(
    "where sigma_t = sqrt(mu_hat_t + phi_hat_t * mu_hat_t^2 + eps) (eps = 10) and q_t is the 95th percentile of matured scores in the trailing 90-day buffer. To close the end-to-end operational loop, U3 and U7 were recalibrated directly on the historical residuals of delay-aware M2 (E3 / E3-NB), joint M4 (E4 / E4-NB), and unseen-city real-time E5 (E5-NB triple stress test) in addition to settled M0."
)

doc.add_heading("2.5 Public Health Outbreak Early-Warning Evaluation and Meteorological Ablation", level=2)
add_body(
    "To quantify public health decision value, we defined city-specific 7-day outbreak thresholds as 7 * Q90_ma7 frozen on 2010–2020 (yielding 696 outbreak city-days and 11 independent outbreak waves separated by >= 14 days in 2022–2023). We evaluated point forecasts (M0, M1, M2, M3) and end-to-end 95% upper bounds (E3, E3-NB) using Sensitivity, Precision, False Alarm Rate (FAR), AUPRC (via predicted-to-threshold ratio), Missed Waves, and Median/Mean Warning Lead Time (days prior to wave onset within a 14-day pre-onset search window)."
)
add_body(
    "For meteorological ablation, we compared W0 (no weather), W1 (parsimonious 14-feature multi-scale summaries over 1–7, 8–14, and 15–28 days), and W4 (1–28 day quadratic B-spline DLNM cross-bases for temperature, humidity, and log1p-precipitation fit strictly on 2010–2021) [21] at both Week 1 (t+1..t+7) and Week 2 (t+8..t+14) horizons. All primary contrasts were evaluated via paired city-stratified 14-day block bootstrap (B = 1,000) with Holm–Bonferroni correction."
)

# =========================================================
# 6. Results (V4.0 + E5/E6)
# =========================================================
doc.add_heading("3. Results", level=1)

doc.add_heading("3.1 Data Reliability Under Reporting Delays (RQ1: M0–M4)", level=2)
add_body(
    "Across 2010–2023, median reporting delay was 3.0 days (IQR 1.0–6.0 d), with real-time completeness averaging 12.1% at lag 0 d, 57.6% at lag 3 d, and 84.6% at lag 7 d (Figure 3). Rolling empirical-Bayes nowcasting reduced trailing 7-day case reconstruction WAPE from 52.99% (bias -150.0 cases) to 17.09% (bias +6.1 cases)."
)
add_body(
    "In 7-day forecasting (Table 2; Figure 4), M0 (Ideal Settled: 14.24% Micro-WAPE, 95% CI 13.49%–15.03%) and M1 (Naive Deployment: 67.72%, 95% CI 65.01%–70.10%; bias -191.88 cases) confirmed severe real-time degradation. Plug-in Bayesian nowcasting without retraining (M3) cut overall WAPE to 31.95% (95% CI 29.85%–34.18%; MAE diff -101.80 cases, p_holm = 0.005) and nearly eliminated bias (-1.18 cases). End-to-end delay-aware training (M2: 24.14%, 95% CI 22.14%–26.02%; M4: 24.16%, 95% CI 22.34%–25.85%) significantly outperformed plug-in M3 (M4 vs. M3 MAE diff -22.18 cases, p_holm = 0.005). Under our sample and testing conditions, no statistically significant additional point-forecasting gain was observed for M4 over M2 (p_holm = 0.968)."
)

doc.add_heading("3.2 Cross-City Generalization Under Finalized and Real-Time Surveillance (RQ2: LOCO-CV & E5/E6)", level=2)
add_body(
    "Under finalized surveillance (Table 3, Panel A; Figure 5), 8-fold LOCO-CV zero-shot model transfer achieved 15.64% (95% CI 14.68%–16.59%) Micro-WAPE versus 14.24% (13.50%–15.03%) for the In-Domain benchmark (paired diff +1.39 pp, 95% CI +0.82 to +2.01, p_holm = 0.003). Five of eight cities (Fortaleza, Recife, Belo Horizonte, Rio de Janeiro, and Brasília) showed statistically non-significant transfer gaps, whereas Manaus (+3.47 pp), Goiânia (+2.40 pp), and climatically distinct São Paulo (+4.19 pp) incurred significant losses. Appending 1 year (2021) of local training data reduced São Paulo WAPE from 17.41% to 15.35% (-2.06 pp, 95% CI -4.18 to -0.12)."
)
add_body(
    "Under joint pseudo-prospective right-truncated real-time surveillance (Table 3, Panel B), spatial transfer heterogeneity was amplified, yet 1-year few-shot retraining delivered substantial recovery. Pooled Micro-WAPE was 26.87% (95% CI 24.93%–28.90%) for real-time zero-shot transfer (E5) versus 24.14% (22.25%–26.10%) for 12-year in-domain M2 (paired diff +2.74 pp, 95% CI +0.44 to +5.14, p_holm = 0.052). Four of eight cities—Belo Horizonte (-4.21 pp), Goiânia (-2.89 pp), Recife (-1.26 pp), and Brasília (+2.85 pp, CI crossing zero)—transferred without statistically significant degradation, whereas Manaus (+25.19 pp), São Paulo (+12.45 pp), Rio de Janeiro (+8.33 pp), and Fortaleza (+4.09 pp) experienced significant real-time transfer losses. Appending 1 year (2021) of local right-truncated data (E6) significantly reduced pooled Micro-WAPE by -1.38 pp (95% CI -2.48 to -0.36, p_holm = 0.030) to 25.49% (23.70%–27.39%), eliminating any statistically significant gap relative to 12-year in-domain M2 (+1.36 pp, 95% CI -0.71 to +3.46, p_holm = 0.168). At the city level, E6 cut real-time WAPE by -12.86 pp in Manaus (66.64% to 53.78%) and -10.22 pp in São Paulo (32.70% to 22.48%), while Recife showed a +7.84 pp increase (35.36% to 43.20%) when adapting on 2021 alone."
)

doc.add_heading("3.3 End-to-End Maturity-Aware Uncertainty Calibration (RQ3: U0–U7, E3-NB & E5-NB)", level=2)
add_body(
    "Uncertainty calibration results under the primary 35-day operational label-maturity embargo are summarized in Table 5 and Figure 6. Static split Poisson conformal (U0) collapsed to 70.19% Peak coverage (Winkler_95 = 417.86), while quantile regression (U1), CQR (U2), and ACI-CQR (U4) inflated mean widths to 889–920 cases (Winkler_95 = 952–955). Under the strict 35-day maturity embargo, Poisson rolling conformal (U3) achieved only 75.25% Peak coverage on settled M0 (Winkler_95 = 424.53) and 74.10% on delay-aware M2 (E3: Winkler_95 = 811.18)."
)
add_body(
    "Replacing Poisson scaling with causal rolling Negative Binomial overdispersed scaling (U7) resolved peak-phase under-coverage without interval explosion. On settled M0, U7 raised Peak coverage to 95.51% (+20.26 pp vs. U3, 95% CI +14.27 to +26.57), Ramp-up coverage to 97.08%, and overall coverage to 92.67%, while maintaining a compact median width (94.59 vs. 98.88 in U0) and reducing Winkler_95 by -103.99 (95% CI -172.57 to -49.59) to 320.54. In the end-to-end real-time loop (E3-NB: M2 + U7 35d), Peak coverage surged from 74.10% to 92.19% (+18.09 pp, 95% CI +11.78 to +26.32), Ramp-up coverage rose from 62.29% to 88.81%, and Winkler_95 dropped by -318.87 (95% CI -551.23 to -155.57) to 492.31 (median width 108.18). E4-NB (M4 + U7 35d) achieved comparable reliability (91.34% overall, 91.61% Peak, Winkler_95 = 475.10). Remarkably, under the triple stress test combining unseen cities, real-time reporting delays, and 35-day label maturity (E5-NB: E5 + U7 35d), U7 maintained 90.04% overall coverage and 93.63% Peak coverage (median width 127.08, Winkler_95 = 554.47)."
)

doc.add_heading("3.4 Public Health Outbreak Early-Warning Value (Two-Tier Protocol)", level=2)
add_body(
    "Across 11 independent outbreak waves (696 outbreak city-days) in 2022–2023 (Table 6), Naive Deployment (M1) failed operationally, detecting only 0.29% of outbreak city-days and missing 9 of 11 waves. Plug-in Bayesian nowcasting (M3) recovered 0/11 missed waves (77.73% sensitivity, 73.31% precision, AUPRC 0.850). Delay-aware M2 point forecasts improved sensitivity to 90.09%, precision to 79.27%, and AUPRC to 0.911 with a low 3.22% false alarm rate and 5.0-day median lead time (1/11 missed wave). Using the end-to-end E3-NB 95% upper bound as a preparedness signal achieved 99.14% sensitivity, 0/11 missed waves, highest real-time AUPRC (0.918), and a 12.0-day median lead time (mean 10.0 days) at a 7.59% false alarm rate—supporting a practical Two-Tier Early-Warning Protocol."
)

doc.add_heading("3.5 Multi-Horizon Meteorological Ablation (Week 1 and Week 2)", level=2)
add_body(
    "At Week 1 (t+1..t+7; Table 4), parsimonious 14-feature meteorology (W1: 14.15% Micro-WAPE) and full 1–28 day DLNM cross-bases (W4: 14.15%) did not significantly outperform no-weather W0 (14.35%; W4 vs. W0 MAE diff -0.58, p_holm = 0.632). Extending ablation to Week 2 (t+8..t+14; Table 4) confirmed a cautionary negative finding: despite TreeSHAP meteorological attribution rising from 4.04% in Week 1 to 7.07% in Week 2 (Figure 7), no-weather W0 achieved the lowest Week 2 error (MAE 64.66, Micro-WAPE 22.69%, Peak 20.93%), significantly outperforming W1 (23.76%; diff +1.07 pp, 95% CI +0.37 to +1.86, p_holm = 0.018) and showing no significant difference versus W4 (23.29%; diff +0.60 pp, -0.38 to +1.64, p_holm = 0.524)."
)

# =========================================================
# 7. Expanded Discussion & Conclusions (V4.0)
# =========================================================
doc.add_heading("4. Discussion", level=1)

doc.add_heading("4.1 Reporting-Delay Degradation Mechanisms and Operational Pathways", level=2)
add_body(
    "Our pseudo-prospective replay clarifies both why real-time dengue forecasters fail and why end-to-end delay-aware training outperforms two-stage nowcasting. Under Naive Deployment (M1), right truncation compresses the most recent 1–7 days of observed incidence (completeness 12.1% on day 0 to 84.6% on day 7), creating an artificial downward trajectory that tree ensembles misinterpret as epidemic collapse—resulting in -191.88 cases of systematic bias and 9/11 missed outbreak waves. Plug-in empirical-Bayes nowcasting (M3) corrects this first-order bias (-1.18 cases) and recovers 0/11 missed waves without retraining legacy forecasters, offering an immediate retrofit for existing municipal dashboards. However, because near-term nowcast estimates carry substantial estimation variance during rapid surges, feeding them into a settled-data model that assumes noise-free lags propagates variance into 7-day forecasts (31.95% WAPE). By contrast, end-to-end delay-aware training (M2) allows XGBoost to implicitly down-weight noisy lag-0 to lag-3 counts while leveraging more stable lag-7 to lag-28 momentum and calendar seasonality, cutting WAPE to 24.14%. Because no significant additional point-accuracy gain was observed for M4 over M2 (p_holm = 0.968), new operational deployments can adopt M2 directly, whereas M4 provides modest probabilistic stability (Winkler_95 475.10 vs. 492.31)."
)

doc.add_heading("4.2 Spatial Generalization and Adaptation Boundaries Under Real-Time Constraints", level=2)
add_body(
    "Jointly evaluating cross-city transfer and reporting delays (E5/E6) revealed an important operational insight: spatial transfer gaps are substantially larger under real-time right truncation (+2.74 pp pooled; up to +25.19 pp in Manaus and +12.45 pp in São Paulo) than under finalized surveillance (+1.39 pp pooled). This amplification arises because unseen cities differ not only in climate and seasonal phase (e.g., subtropical Cfa in São Paulo vs. equatorial Af in Manaus), but also in municipal surveillance reporting-delay distributions (median 2.0 days in Belo Horizonte vs. 5.0 days in São Paulo and Recife). Encouragingly, appending just 1 year of local right-truncated data (E6) significantly reduced pooled error (-1.38 pp, p_holm = 0.030), rendered performance statistically indistinguishable from 12-year in-domain M2 (p_holm = 0.168), and slashed real-time transfer error by over 10 percentage points in both Manaus and São Paulo. Conversely, the +7.84 pp degradation observed in Recife when adapting on 2021 alone highlights a practical caveat: adapting on a single epidemiologically anomalous year (2021 COVID-19 disruption) in a city with heavy reporting-delay tails (IQR 2.0–12.0 days) can introduce transient distribution shift. Operational onboarding of new municipalities should therefore monitor local calibration against multi-year or rolling baselines rather than relying blindly on a single atypical year."
)

doc.add_heading("4.3 Overdispersed Uncertainty Calibration and Two-Tier Early Warning", level=2)
add_body(
    "Enforcing a strict 35-day operational label-maturity embargo exposed a critical limitation of Poisson-scaled rolling conformal prediction (U3): Peak coverage dropped to 75.25% on settled M0 and 74.10% on real-time M2. Because dengue transmission is driven by nonlinear amplification and clustered household/neighborhood outbreaks, forecast error variance grows super-linearly with expected incidence rather than proportionally to sqrt(mu). Replacing Poisson scaling with causal rolling Negative Binomial scaling (U7)—which estimates a quadratic overdispersion term (phi_hat_t * mu^2) strictly from matured residuals—resolved peak-phase under-coverage without the interval explosion seen in quantile regression or CQR (mean widths > 900 cases). U7 achieved 95.51% Peak coverage on M0, 92.19% on end-to-end E3-NB (cutting Winkler_95 by -318.87), and 93.63% even under the E5-NB triple stress test of unseen cities plus reporting delays. Translating these calibrated envelopes into a Two-Tier Early-Warning Protocol bridges statistical metrics and municipal governance: Tier 1 Preparedness (E3-NB upper bound >= Q90) achieves 0/11 missed waves and a 12.0-day median lead time to pre-position vector control and staffing, while Tier 2 Surge Activation (M2 point forecast >= Q90) provides 79.27% precision and a 3.22% false alarm rate to trigger costly inpatient bed reallocation."
)

doc.add_heading("4.4 Meteorological Horizons and Feature-Attribution Caution", level=2)
add_body(
    "Our Week 1 and Week 2 meteorological ablations demonstrate that neither parsimonious 14-feature lag summaries (W1) nor 1–28 day DLNM spline cross-bases (W4) yield statistically significant out-of-sample gains over an endogenous-plus-seasonality baseline (W0), with W1 slightly degrading Week 2 accuracy (+1.07 pp, p_holm = 0.018). Epidemiologically, at 1–2 week horizons, the pool of already-infected humans and infectious Aedes aegypti mosquitoes largely determines near-term incidence, whereas ambient weather influences vector recruitment and extrinsic incubation over longer 3–8 week cycles that are partially collinear with deterministic calendar seasonality. Methodologically, the contrast between rising Week 2 TreeSHAP meteorological attribution (4.04% to 7.07%) and absent out-of-sample accuracy gains serves as a cautionary reminder that post-hoc feature attribution measures within-ensemble reliance rather than causal mediation or out-of-sample predictive utility."
)

doc.add_heading("4.5 Comparison with Prior Literature", level=2)
add_body(
    "Our findings complement and extend foundational Brazilian arbovirus nowcasting systems such as Infodengue [11] and hierarchical Bayesian delay models [9, 10]. Whereas prior nowcasting studies primarily focused on reconstructing current-week incidence (t) or evaluated probabilistic forecasts on finalized retrospective datasets [4, 7], our study directly benchmarks two-stage nowcasting (M3) against end-to-end delay-aware ML (M2/M4) for 7-day ahead forecasting and integrates 35-day label-maturity conformal calibration with cross-city LOCO-CV. Our Negative Binomial conformal scaling also addresses a known gap in adaptive conformal prediction literature [19, 20] by tailoring nonconformity scaling to overdispersed epidemiological count data under delayed label feedback."
)

doc.add_heading("4.6 Limitations", level=2)
add_body(
    "Several limitations merit consideration. First, our reporting-delay simulation represents a pseudo-prospective replay using finalized confirmed classifications filtered by DT_NOTIFIC <= t, which does not capture diagnostic reclassification delays between initial suspect notification and final laboratory confirmation. Second, our nowcaster truncates delays at D_max = 28 days without survival-analytic extrapolation of extreme late-reporting tails. Third, because iterative V4.0 model refinements (U7, E5/E6, and Week 2 ablations) were evaluated on the 2022–2023 holdout period, these added analyses should be interpreted as exploratory pending future prospective validation on fully settled 2024–2025 cohorts. Fourth, LOCO-CV was restricted to eight large municipalities, and operational deployment requires near-real-time meteorological analyses rather than historical ERA5 reanalysis."
)

doc.add_heading("5. Conclusions", level=1)
add_body(
    "Integrating delay-aware global panel forecasting with 35-day maturity-aware Negative Binomial conformal calibration substantially improves accuracy, peak-phase uncertainty reliability, and outbreak early-warning performance under coupled real-world surveillance constraints—even when deployed to unseen municipalities—establishing a transparent, reproducible blueprint for municipal dengue preparedness."
)

# =========================================================
# 8. Declarations & References
# =========================================================
doc.add_heading("Declarations", level=1)
add_body("This study used exclusively de-identified, publicly available surveillance records from Brazil's Ministry of Health (DATASUS/SINAN) and required no institutional review board approval.", bold_prefix="Ethics Approval: ", indent=0)
add_body("[Insert funding grant numbers or state: This research received no specific grant from any funding agency in the public, commercial, or not-for-profit sectors.]", bold_prefix="Funding: ", indent=0)
add_body("The authors declare no competing financial or non-financial interests.", bold_prefix="Conflict of Interest: ", indent=0)
add_body("[Insert CRediT author contributions before submission.]", bold_prefix="Author Contributions: ", indent=0)
add_body("Primary datasets are publicly available via DATASUS/SINAN [22], Copernicus CDS (ERA5/ERA5-Land) [15, 16], and IBGE. End-to-end deterministic Python scripts are archived at [Insert public GitHub/Zenodo URL before submission].", bold_prefix="Data and Code Availability: ", indent=0)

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
# 9. Tables 1–6 (Updated Table 3 & Table 5 with E5/E6 & E5-NB)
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
    bold_rows=[8], col_widths=[1.20, 0.35, 0.64, 0.60, 0.64, 0.46, 0.44, 0.64, 0.96, 0.50], font_sz=6.8
)

add_three_line_table(
    "Table 2. ",
    "Five-track pseudo-prospective reporting-delay evaluation (M0–M4) with 95% block bootstrap confidence intervals and Holm-corrected tests (2022–2023 holdout set).",
    ["Track & Model", "MAE", "Micro-WAPE (95% CI)", "Macro-WAPE", "Bias", "Ramp WAPE", "Peak WAPE", "Block Bootstrap MAE Diff (p_holm)"],
    [
        ["M0: Ideal Settled (Benchmark)",     "40.53",  "14.24% (13.49–15.03)", "18.87%", "−9.51",   "13.14%", "12.51%", "—"],
        ["M1: Naive Deployment",              "192.73", "67.72% (65.01–70.10)", "61.19%", "−191.88", "62.79%", "76.54%", "—"],
        ["M2: Delay-Aware XGBoost",           "68.69",  "24.14% (22.14–26.02)", "27.07%", "−19.91",  "23.59%", "23.85%", "—"],
        ["M3: Bayes Nowcast + Settled XGB",   "90.93",  "31.95% (29.85–34.18)", "32.41%", "−1.18",   "36.22%", "28.91%", "vs M1: −101.80 (0.005)"],
        ["M4: Bayes Nowcast + Delay-Aware",   "68.75",  "24.16% (22.34–25.85)", "27.15%", "−21.66",  "24.64%", "23.72%", "vs M3: −22.18 (0.005); vs M2: 0.968"],
    ],
    "Rolling empirical-Bayes nowcasting reduced trailing 7-day reconstruction WAPE from 52.99% to 17.09%. 95% CIs and Holm-adjusted p-values used city-stratified 14-day block bootstrap (B = 1,000).",
    bold_rows=[2, 4], col_widths=[1.48, 0.44, 1.12, 0.56, 0.50, 0.52, 0.52, 1.36], font_sz=6.9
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
    "In Panel B, E6 (1-yr Few-Shot) vs. 12-yr In-Domain M2 showed no statistically significant difference (+1.36 pp, 95% CI −0.71 to +3.46, p_holm = 0.168). All p-values are Holm-adjusted.",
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
    "Paired 14-day block bootstrap (B = 1,000) with Holm–Bonferroni correction confirms that meteorological features do not provide statistically significant out-of-sample gains at Week 1 or Week 2.",
    bold_rows=[2, 3, 5], subheader_rows=[0, 4], col_widths=[1.68, 0.52, 0.66, 0.68, 0.64, 0.64, 1.68], font_sz=6.9
)

add_three_line_table(
    "Table 5. ",
    "End-to-end 95% prediction interval calibration comparing static conformal, quantile methods, Poisson rolling conformal (U3), and causal Negative Binomial overdispersed conformal (U7) under the primary 35-day label-maturity embargo (2022–2023 holdout set).",
    ["Experiment / Method", "All Cov", "Ramp Cov", "Peak Cov", "Mean Width", "Med Width", "Winkler_95", "Paired Diff vs U3 (95% CI)"],
    [
        ["Ideal Settled Forecast Track (M0)"],
        ["E0: M0 + U0 (Split Pois)",       "92.31%", "89.54%", "70.19%", "139.67", "98.88",  "417.86", "Baseline (WIS 20.47)"],
        ["M0 + U1 (XGB Quantile)",         "98.50%", "99.51%", "94.65%", "920.23", "555.29", "955.09", "Severe width inflation"],
        ["M0 + U2 (Incidence CQR)",        "97.94%", "99.51%", "94.65%", "917.09", "553.26", "952.73", "Severe width inflation"],
        ["M0 + U3 (Rolling Pois 35d)",     "89.63%", "78.83%", "75.25%", "172.26", "88.68",  "424.53", "Reference (35-d maturity)"],
        ["M0 + U7 (NB-MoM 35d)",           "92.67%", "97.08%", "95.51%", "258.50", "94.59",  "320.54", "Peak +20.26 pp; Wink −103.99 (−172.6 to −49.6)"],
        ["End-to-End Real-Time Right-Truncated & Unseen-City Tracks (35-day Maturity Embargo)"],
        ["E3: M2 + U3 (Rolling Pois 35d)", "85.65%", "62.29%", "74.10%", "240.77", "104.23", "811.18", "Reference (Real-time E3)"],
        ["E3-NB: M2 + U7 (NB-MoM 35d)",    "90.54%", "88.81%", "92.19%", "342.86", "108.18", "492.31", "Peak +18.09 pp; Wink −318.87 (−551.2 to −155.6)"],
        ["E4: M4 + U3 (Rolling Pois 35d)", "85.96%", "63.75%", "72.50%", "242.74", "107.47", "789.01", "—"],
        ["E4-NB: M4 + U7 (NB-MoM 35d)",    "91.34%", "90.75%", "91.61%", "349.55", "109.21", "475.10", "Lowest real-time Winkler_95"],
        ["E5-NB: E5 (Unseen+RT) + U7 35d", "90.04%", "—",      "93.63%", "416.93", "127.08", "554.47", "Triple stress test (unseen city + RT + 35d)"],
    ],
    "All U3 and U7 intervals enforce a strict 35-day operational label-maturity embargo (7-day horizon + 28-day reporting window). Paired 95% CIs derived via city-stratified 14-day block bootstrap.",
    bold_rows=[5, 8, 10, 11], subheader_rows=[0, 6], col_widths=[1.52, 0.50, 0.52, 0.52, 0.56, 0.54, 0.58, 1.76], font_sz=6.6
)

add_three_line_table(
    "Table 6. ",
    "Public health outbreak early-warning evaluation against frozen 2010–2020 city-specific Q90 thresholds across 11 independent outbreak waves (696 outbreak city-days; 2022–2023 holdout set).",
    ["Alert Strategy / Protocol Tier", "Sensitivity", "Precision", "FAR", "AUPRC", "Missed Waves", "Median Lead", "Mean Lead"],
    [
        ["M0 Point (Ideal Settled Reference)",         "89.08%", "89.86%", "1.38%", "0.970", "0 / 11", "0.0 d",  "3.1 d"],
        ["M1 Point (Naive Deployment)",                "0.29%",  "33.33%", "0.08%", "0.826", "9 / 11", "6.0 d",  "6.0 d"],
        ["M3 Point (Plug-in Bayes Nowcast)",           "77.73%", "73.31%", "3.87%", "0.850", "0 / 11", "5.0 d",  "4.0 d"],
        ["M2 Point — Tier 2 Surge Activation",         "90.09%", "79.27%", "3.22%", "0.911", "1 / 11", "5.0 d",  "5.7 d"],
        ["E3 Upper Bound (M2 + U3 35d)",               "97.56%", "63.52%", "7.67%", "0.886", "0 / 11", "10.0 d", "6.8 d"],
        ["E3-NB Upper Bound — Tier 1 Preparedness",    "99.14%", "64.13%", "7.59%", "0.918", "0 / 11", "12.0 d", "10.0 d"],
    ],
    "FAR: False Alarm Rate. AUPRC computed using the continuous predicted-to-threshold ratio. Lead time measures days prior to wave onset within a 14-day pre-onset search window.",
    bold_rows=[3, 5], col_widths=[2.02, 0.66, 0.64, 0.54, 0.58, 0.74, 0.66, 0.66], font_sz=6.9
)

doc.add_page_break()

# =========================================================
# 10. Figures 1–7
# =========================================================
doc.add_heading("Figures and Figure Legends", level=1)

figures_meta = [
    (
        "Figure 1. ",
        "End-to-end operational dengue forecasting framework under real-world surveillance constraints (V4.0). The architecture integrates multi-source inputs (SINAN, ERA5-Land/ERA5, IBGE), pseudo-prospective right-truncated replay and empirical-Bayes nowcasting (RQ1), transferable feature representation, global panel Poisson XGBoost forecasting and 8-fold LOCO-CV spatial transfer (RQ2), 35-day maturity-aware Negative Binomial conformal calibration (U7; RQ3), and a two-tier municipal outbreak early-warning protocol, supported by cross-cutting causal validation.",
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
        "Five-track pseudo-prospective reporting-delay benchmark (M0–M4) and real-time outbreak trajectories on the 2022–2023 holdout set. (A) Overall, Ramp-up, and Peak WAPE (%) across M0–M4 with city-stratified 14-day block bootstrap Holm-adjusted significance on MAE (M3 vs. M1 and M4 vs. M3: p_holm = 0.005; M4 vs. M2: p_holm = 0.968). (B) Observed settled 7-day cumulative cases versus M1 (Naive), M3 (Bayesian Nowcast), and M4 (Nowcast + Delay-Aware) trajectories during the 2022 outbreak wave.",
        fig_dir / "V2_Figure_Nowcasting_M0_M4.png",
        6.2
    ),
    (
        "Figure 5. ",
        "8-fold leave-one-city-out cross-validation (LOCO-CV) cross-city generalization performance (2022–2023 holdout set). (A) City-level and Macro-Average 7-day WAPE (%) comparing 7-day Persistence, LOCO Zero-Shot model transfer, LOCO Few-Shot (1-year retraining), and the In-Domain Global benchmark. (B) Transfer gap relative to the In-Domain benchmark (Δ WAPE, %), highlighting inter-city heterogeneity and 1-year few-shot recovery in São Paulo (Cfa).",
        fig_dir / "V2_Figure_LOCO_CrossCity.png",
        6.2
    ),
    (
        "Figure 6. ",
        "End-to-end 95% prediction interval calibration under the primary 35-day operational label-maturity embargo (2022–2023 holdout set). (A) Overall, Ramp-up, and Peak empirical coverage (%) alongside 95% Winkler scores comparing static split conformal (E0), quantile/CQR methods (U1, U2), Poisson rolling conformal (U3), and causal Negative Binomial overdispersed conformal scaling (U7) across settled (M0+U7: 95.5% Peak) and real-time delay-aware (E3-NB: 92.2% Peak) tracks. (B) End-to-end real-time 95% interval envelopes comparing E3-NB (M2 + U7 35d, blue shading) against E3 (M2 + U3 35d, orange shading) during the 2022 outbreak wave.",
        fig_dir / "V2_Figure_Uncertainty_U0_U4.png",
        6.2
    ),
    (
        "Figure 7. ",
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

out_path = rep_dir / "Full_Manuscript_Dengue_Brazil_V4.0_EN.docx"
doc.save(out_path)
print(f"\nDone! Updated V4.0 English Manuscript (with E5/E6 & Expanded Discussion) saved to:\n  {out_path.resolve()}")

if pkg_ms.parent.exists():
    shutil.copy2(out_path, pkg_ms)
    print(f"Synced to Submission Package:\n  {pkg_ms.resolve()}")
