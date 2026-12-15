from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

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

def set_cell_margins(cell, top=34, bottom=34, left=30, right=30):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)

def add_three_line_table(title_prefix, title_text, headers, rows, note_text,
                         bold_rows=None, subheader_rows=None, col_widths=None, font_sz=7.0):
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
        set_cell_margins(cell, top=42, bottom=42, left=24, right=24)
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
            set_cell_margins(merged, top=30, bottom=20, left=24, right=24)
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
                top={"sz": 6} if is_bold and is_last else None,
                bottom={"sz": 12} if is_last else None,
            )
            set_cell_margins(cell, top=26, bottom=26, left=24, right=24)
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
# 3. Title Page & Structured Abstract (V2.1 Revised)
# =========================================================
p_title = doc.add_paragraph()
p_title.paragraph_format.line_spacing = 1.3
p_title.paragraph_format.space_after = Pt(8)
rt = p_title.add_run(
    "A Delay-Aware, Multi-Scale, Cross-City Machine Learning Framework for Operational "
    "Dengue Forecasting: A 14-Year Longitudinal Study in Brazil"
)
rt.bold = True
rt.font.size = Pt(15)

p_sub = doc.add_paragraph()
p_sub.paragraph_format.space_after = Pt(12)
rs = p_sub.add_run("Running Title: Delay-Aware and Cross-City Machine Learning for Operational Dengue Forecasting")
rs.italic = True
rs.font.size = Pt(10.5)

doc.add_heading("Abstract", level=1)
add_body(
    "Accurate daily municipal dengue forecasting is essential for vector control and hospital surge planning, yet operational deployment is hindered by severe underprediction from surveillance reporting delays (right truncation), unverified generalization to unseen municipalities, and under-coverage of prediction intervals during epidemic peaks.",
    bold_prefix="Background: ", indent=0
)
add_body(
    "To develop and validate a five-module operational forecasting framework integrating rolling empirical-Bayes nowcasting, multi-scale and distributed lag non-linear meteorological (DLNM) ablation, leave-one-city-out cross-validation (LOCO-CV), and rolling-window conformal calibration within a population-offset global panel XGBoost architecture.",
    bold_prefix="Objective: ", indent=0
)
add_body(
    "We analyzed 1,635,729 harmonized confirmed dengue cases (2010–2023) across eight major Brazilian municipalities spanning six Köppen climate zones (40,904 city-days), aligned with ECMWF ERA5-Land/ERA5 meteorology and IBGE population offsets. Using 2010–2021 for development/validation and 2022–2023 as a locked holdout set (5,784 city-days), we evaluated: (1) rolling empirical-Bayes nowcasting and a five-track reporting-delay benchmark (M0–M4); (2) 1–28 day DLNM cross-basis meteorological ablation (W0–W5); (3) 8-fold LOCO-CV zero-shot and 1-year few-shot transfer; (4) five 95% prediction interval methods (U0–U4), including a 35-day label-maturity embargo sensitivity analysis; and (5) city-stratified 14-day block bootstrap (B = 1,000) 95% confidence intervals (CIs) with Holm–Bonferroni correction.",
    bold_prefix="Methods: ", indent=0
)
add_body(
    "On the 2022–2023 holdout set: (1) Rolling Bayesian nowcasting reduced trailing 7-day case reconstruction WAPE from 52.99% to 17.09%. Plugging nowcasts into a settled model (M3) cut Naive Deployment (M1) WAPE from 67.72% (95% CI 65.01%–70.10%) to 31.95% (29.85%–34.18%; MAE diff -101.80 cases, p_holm = 0.005) while nearly eliminating bias (-1.18 cases), whereas end-to-end delay-aware training (M4/M2) further lowered WAPE to 24.16% (22.34%–25.85%) and 24.14% (22.14%–26.02%; M4 vs. M3 p_holm = 0.005; M4 vs. M2 p_holm = 0.968). (2) In 8-fold LOCO-CV, zero-shot transfer achieved 15.64% (14.68%–16.59%) Micro-WAPE versus the 14.24% (13.50%–15.03%) in-domain benchmark, with 5 of 8 cities showing non-significant transfer gaps; zero-shot Macro-WAPE (20.29%, 19.36%–21.46%) numerically outperformed 7-day persistence (21.91%) without reaching statistical significance (p_holm = 0.432). One-year few-shot retraining reduced São Paulo WAPE from 17.41% to 15.35%. (3) Rolling 90-day Poisson conformal intervals (U3) substantially improved Peak coverage from 70.19% (64.95%–75.92%) in static split conformal (U0) to 86.98% (82.18%–91.13%) under a 7-day embargo (Winkler_95 diff -70.71, 95% CI -115.08 to -30.18) and 80.32% (74.89%–85.65%) under a strict 35-day reporting-maturity embargo (Winkler_95 diff -29.13, -65.79 to +3.89), while remaining below nominal 95%. (4) High-dimensional DLNM cross-bases (W4, 14.15% WAPE) did not outperform parsimonious 14-feature multi-scale meteorology (W1, 14.15%; W4 vs. W0 p_holm = 0.632).",
    bold_prefix="Results: ", indent=0
)
add_body(
    "Integrating delay-aware training, transferable city priors, and rolling-window conformal calibration substantially enhances forecasting resilience under real-time reporting delays, unseen-city transfer, and epidemic surges, while highlighting the remaining gap to nominal 95% peak coverage under reporting-maturity constraints.",
    bold_prefix="Conclusions: ", indent=0
)
add_body(
    "Dengue fever; Real-time forecasting; Bayesian nowcasting; Reporting delay; Leave-one-city-out cross-validation; Conformal prediction; Distributed lag non-linear models; XGBoost; Brazil.",
    bold_prefix="Keywords: ", indent=0
)

doc.add_page_break()

# =========================================================
# 4. Introduction
# =========================================================
doc.add_heading("Introduction", level=1)
add_body(
    "Dengue fever is among the fastest-expanding arboviral threats globally, with Brazil bearing a disproportionate share of endemic transmission and recurrent urban epidemics [1, 2]. Timely daily municipal forecasting is critical for operational public health decisions, including targeted vector control, clinical triage staffing, and inpatient surge capacity planning [2, 3]. Although machine learning (ML) models achieve strong accuracy on retrospective surveillance benchmarks [3, 4], translating them into routine municipal early-warning systems remains impeded by four methodological bottlenecks."
)
add_body(
    "First, surveillance reporting delays (right truncation) induce severe real-time deployment failure [9, 10]. In Brazil's Sistema de Informação de Agravos de Notificação (SINAN) [22], multi-day lags between symptom onset (DT_SIN_PRI) and notification (DT_NOTIFIC) leave recent daily counts severely incomplete. Deploying models trained on finalized historical records directly onto right-truncated feeds causes systematic underprediction during accelerating outbreaks; yet systematic, leakage-free comparisons between two-stage plug-in Bayesian nowcasting and end-to-end delay-aware training remain scarce [10, 11]."
)
add_body(
    "Second, the external generalizability of global panel forecasting models to unseen municipalities is rarely established. While pooling multi-city data mitigates single-city overfitting [4, 5], reliance on city one-hot fixed effects prevents transfer to new jurisdictions. Rigorous leave-one-city-out cross-validation (LOCO-CV) is needed to distinguish in-domain multi-city pooling from true zero-shot and few-shot cross-city transfer."
)
add_body(
    "Third, predictive uncertainty calibration frequently breaks down during epidemic peaks. Extreme overdispersion and regime shifts during dengue surges violate the exchangeability assumption of standard split conformal prediction [14], causing severe peak-phase under-coverage. Conversely, direct quantile regression and conformalized quantile regression (CQR) can produce excessively wide intervals under heavy-tailed count distributions, limiting clinical utility [19, 20]. Moreover, operational conformal updating must account for label maturity caused by both forecast horizons and surveillance reporting delays."
)
add_body(
    "Fourth, ambient temperature, humidity, and precipitation exhibit nonlinear lagged associations with Aedes aegypti dynamics and viral extrinsic incubation periods [6, 7]. Whether high-dimensional distributed lag non-linear model (DLNM) spline cross-basis representations [21] outperform parsimonious multi-scale lag summaries within gradient boosted trees warrants formal ablation."
)
add_body(
    "Following the TRIPOD+AI statement [12], we developed and validated a five-module operational forecasting framework across eight major Brazilian municipalities over 14 years (2010–2023; 1,635,729 confirmed cases): (1) rolling empirical-Bayes reporting-delay nowcasting with a five-track benchmark (M0–M4); (2) multi-scale and 1–28 day DLNM meteorological feature representation and ablation (W0–W5); (3) 8-fold LOCO-CV zero-shot and 1-year few-shot transfer; (4) comparison of five 95% interval calibration strategies (U0–U4) including a 35-day reporting-maturity embargo sensitivity analysis; and (5) city-stratified 14-day block bootstrap inference with Holm–Bonferroni correction."
)

# =========================================================
# 5. Methods (V2.1 Revised with Full Math & Maturity Rules)
# =========================================================
doc.add_heading("Methods", level=1)

doc.add_heading("Study Cohort, Data Harmonization, and Temporal Partitioning", level=2)
add_body(
    "We analyzed daily dengue surveillance across eight major Brazilian municipalities from January 1, 2010, through December 31, 2023 (40,904 city-days): Manaus (Af), Fortaleza (As), Recife (Am), Belo Horizonte (Cwa), Rio de Janeiro (Aw), São Paulo (Cfa), Goiânia (Aw), and Brasília (Aw), spanning four macro-regions, six Köppen climate zones, and 30,214,846 residents (Table 1; Figure 1). From 2,188,237 raw SINAN records obtained via Brazil's Ministry of Health (DATASUS) [22], confirmed cases were harmonized across the 2014 classification transition (2010–2013: CLASSI_FIN in {1, 2, 3, 4}; 2014–2023: CLASSI_FIN in {10, 11, 12}); excluding discarded/inconclusive records, out-of-range dates, and negative reporting lags yielded 1,635,729 confirmed cases (38.9% laboratory-confirmed, CRITERIO = 1)."
)
add_body(
    "Daily 2-m mean, maximum, and minimum air temperature and 2-m dewpoint temperature were extracted from ECMWF ERA5-Land (0.1° spatial resolution) [15], with daily relative humidity (RH, %) derived via the Magnus–Tetens saturation vapor pressure approximation from 2-m temperature (T) and dewpoint (T_d): RH = 100 * exp(17.625 * T_d / (243.04 + T_d)) / exp(17.625 * T / (243.04 + T)). Daily total precipitation was extracted from ERA5 (0.25°) [16], and annual municipal population denominators were obtained from IBGE."
)
add_body(
    "The study was partitioned into a development/validation period (2010–2021, with 5-fold expanding rolling-origin CV over 2017–2021; Table S1) and a strictly locked independent holdout test set (2022–2023; 5,784 city-days). City-specific epidemic phase thresholds were frozen on 2010–2020 7-day backward moving-average cases (cases_ma7): Peak (>= Q90; 691 holdout city-days), Ramp-up (Q75 <= cases_ma7 < Q90 with 7-day growth > 15%; 411 city-days), and Baseline (4,682 city-days). The primary target was 7-day cumulative confirmed cases over [t+1, t+7]. The core forecaster was a global panel Poisson XGBoost model (count:poisson) [18] with a centered population log-offset passed explicitly via base_margin = log(Pop_i * r_train), where r_train = sum(y_train) / sum(Pop_i)."
)

doc.add_heading("Module 1: Rolling Empirical-Bayes Nowcasting and Five-Track Delay Benchmark (M0–M4)", level=2)
add_body(
    "At every forecast origin t, strictly causal right-truncated case counts R_{i,s}^{(a)} for city i, symptom-onset date s = t - a, and reporting lag a in {0, 1, ..., 28} were reconstructed from individual SINAN records by retaining only notifications with DT_NOTIFIC <= t. Let N_{i,s} denote the latent total confirmed cases for onset date s reported within a maximum truncation horizon D_max = 28 days. Conditional on N_{i,s} and the city- and month-specific cumulative reporting completeness probability F_{i,m}(a) = P(D <= a | D <= 28, i, m), observed counts follow a binomial reporting likelihood:"
)
add_equation("R_{i,s}^{(a)} | N_{i,s} ~ Binomial(N_{i,s}, F_{i,m}(a))")
add_body(
    "To eliminate look-ahead leakage, F_{i,m}(a) was updated on the first day of each calendar month m using only historical onset dates within [t - 365 d, t - 29 d], whose 0–28 day reporting window had elapsed by origin t. Municipal completeness estimates were stabilized via empirical-Bayes shrinkage toward the pooled 8-city rolling completeness curve F_pool,m(a) with prior weight w_0 = 200:"
)
add_equation("F_{i,m}(a) = (n_{i,m} * F_hat_{i,m}(a) + w_0 * F_pool,m(a)) / (n_{i,m} + w_0)")
add_body(
    "where n_{i,m} is the number of historical cases in city i within [t - 365 d, t - 29 d]. Because cases notified after 28 days (> D_max) are excluded from the finite-horizon denominator of F_{i,m}(a), the nowcaster targets 28-day settled counts without parametric survival extrapolation of the extreme right tail; this finite-horizon truncation assumption is explicitly noted in the Limitations. Placing a weakly informative conjugate Gamma prior on the latent rate lambda_{i,s} ~ Gamma(alpha_0, beta_{i,t}) with shape alpha_0 = 1.5 and rate beta_{i,t} = alpha_0 / mu_{i,t} (where mu_{i,t} is city i's trailing 14–28 day mean observed daily cases), the Poisson–Gamma–Binomial conjugacy yields a closed-form Gamma posterior for lambda_{i,s} with parameters alpha_post = alpha_0 + R_{i,s}^{(a)} and beta_post = beta_{i,t} + F_{i,m}(a). The posterior expected nowcast and 95% credible interval for N_{i,s} are:"
)
add_equation("E[N_{i,s} | R_{i,s}^{(a)}] = R_{i,s}^{(a)} + (1 - F_{i,m}(a)) * (alpha_0 + R_{i,s}^{(a)}) / (beta_{i,t} + F_{i,m}(a))")
add_body(
    "with credible bounds derived from the corresponding Negative Binomial predictive distribution for unreported cases U_{i,s} = N_{i,s} - R_{i,s}^{(a)}. From these outputs, we extracted nowcast_mean, 95% credible bounds, real-time completeness (0 d, 3 d, 7 d), and relative delay uncertainty."
)
add_body(
    "We evaluated five operational tracks on 2022–2023: M0 (Ideal Settled benchmark), M1 (Naive Deployment: trained on settled, tested on right-truncated), M2 (Delay-Aware XGBoost: trained and tested on right-truncated), M3 (Bayesian Nowcasting + Settled XGBoost: plug-in nowcast inputs without retraining), and M4 (Bayesian Nowcasting + Delay-Aware XGBoost: joint training on raw right-truncated features, nowcast features, completeness, and uncertainty)."
)

doc.add_heading("Module 2: Multi-Scale Meteorological Feature Representation and Ablation (W0–W5)", level=2)
add_body(
    "To test whether high-dimensional exposure-lag spline representations improve short-term forecasting over parsimonious window summaries, we fitted quadratic B-spline knots strictly on 2010–2021 training data and constructed causal 1–28 day DLNM cross-basis matrices for mean temperature, relative humidity, and log1p(precipitation) [21]. Six configurations were ablated: W0 (no weather, Model A), W1 (parsimonious 14-feature multi-scale window summaries over 1–7, 8–14, and 15–28 days, Model B), W2 (DLNM temperature), W3 (DLNM temperature + humidity), W4 (DLNM temperature + humidity + precipitation), and W5 (W1 + W4 + temperature-humidity and temperature-precipitation interactions)."
)

doc.add_heading("Module 3: 8-Fold Leave-One-City-Out Cross-Validation (LOCO-CV)", level=2)
add_body(
    "To evaluate external generalization to unseen municipalities, city one-hot fixed effects were removed and replaced with six transferable static priors available for any jurisdiction (latitude, longitude, tropical/savanna/subtropical climate indicators, and log-population). Across 8 LOCO folds, each city was excluded from 2010–2021 training and evaluated on 2022–2023 under: (1) Zero-Shot Transfer (no target-city cases); (2) Few-Shot Calibration (jointly retraining the global model by appending 1 year [2021] of target-city training data to the 7-city pool); and (3) the 8-city In-Domain benchmark (trained on all 8 cities with city indicators) and 7-day Persistence."
)

doc.add_heading("Module 4: Uncertainty Calibration and Reporting-Maturity Embargo (U0–U4)", level=2)
add_body(
    "To address Peak-phase under-coverage (70.19% in U0), we compared five 95% interval methods: U0 (Poisson-scaled split conformal), U1 (incidence-space XGBoost quantile regression, alpha = 0.025/0.50/0.975), U2 (incidence-space conformalized quantile regression, CQR) [19], U3 (rolling 90-day Poisson-scaled conformal), and U4 (online Adaptive Conformal Inference on CQR, step size gamma = 0.025) [20]."
)
add_body(
    "Because non-overlapping 7-day forecast horizons do not guarantee that surveillance counts have finished reporting, we explicitly evaluated two label-maturity embargo rules for U3: (1) a 7-day horizon embargo (assuming settled labels are available once [t-6, t] closes, corresponding to the M0 settled track) and (2) a strict 35-day reporting-maturity embargo (7-day forecast horizon + 28-day reporting-delay maturity window), ensuring that every residual entering the 90-day rolling calibration buffer at origin t is fully settled under real-world reporting delays. Performance was assessed via overall/Ramp-up/Peak coverage, mean and median width, 95% Winkler score, and Weighted Interval Score (WIS)."
)

doc.add_heading("Module 5: Integrated Statistical Validation", level=2)
add_body(
    "Prespecified primary endpoints were 7-day cumulative MAE and Micro-WAPE for M4 vs. M3 and M3 vs. M1 (Module 1), city-level and pooled WAPE for LOCO Zero-Shot vs. In-Domain benchmark (Module 3), and Peak coverage and 95% Winkler score difference for U3 vs. U0 (Module 4). Alongside Newey–West HAC Diebold–Mariano tests (lag = 6) [13], we computed 95% CIs for all primary metrics (city-level WAPE, Micro-WAPE, Macro-WAPE, Peak coverage, and Winkler_95 differences) using city-stratified 14-day non-overlapping block bootstrap resampling (B = 1,000) and applied Holm–Bonferroni multiple-testing correction."
)

# =========================================================
# 6. Results (V2.1 Revised with Full 95% CIs & Nuanced Claims)
# =========================================================
doc.add_heading("Results", level=1)

doc.add_heading("Reporting-Delay Nowcasting and Five-Track Benchmark (Module 1)", level=2)
add_body(
    "Across 2010–2023, median reporting delay was 3.0 days (IQR 1.0–6.0 d), with real-time completeness averaging 12.1% at lag 0 d, 57.6% at lag 3 d, and 84.6% at lag 7 d (Figure 2). On the 2022–2023 holdout set, rolling empirical-Bayes nowcasting reduced trailing 7-day case reconstruction WAPE from 52.99% (bias -150.0 cases) to 17.09% (bias +6.1 cases)."
)
add_body(
    "In the 7-day forecasting benchmark (Table 2; Figure 3), M0 (Ideal Settled: 14.24% Micro-WAPE, 95% CI 13.49%–15.03%) and M1 (Naive Deployment: 67.72%, 95% CI 65.01%–70.10%; bias -191.88 cases) replicated the baseline deployment cliff. Plug-in Bayesian nowcasting without retraining (M3) cut overall WAPE to 31.95% (95% CI 29.85%–34.18%; MAE difference -101.80 cases, 95% CI -127.03 to -78.99, p_holm = 0.005) and nearly eliminated systematic bias (-1.18 cases). End-to-end delay-aware training (M4: 24.16%, 95% CI 22.34%–25.85%; M2: 24.14%, 95% CI 22.14%–26.02%) significantly outperformed plug-in M3 (M4 vs. M3 MAE difference -22.18 cases, 95% CI -28.04 to -16.38, p_holm = 0.005). Notably, M4 and M2 performed equivalently (p_holm = 0.968), indicating that adding explicit nowcasting inputs to an already delay-aware XGBoost model does not yield additional point-accuracy gains, whereas M3 offers a practical retrofit for legacy systems."
)

doc.add_heading("Cross-City Generalization via 8-Fold LOCO-CV (Module 3)", level=2)
add_body(
    "In 8-fold LOCO-CV (Table 3; Figure 4), Zero-Shot transfer to completely unseen cities achieved a pooled Micro-WAPE of 15.64% (95% CI 14.68%–16.59%) versus the 8-city In-Domain benchmark of 14.24% (95% CI 13.50%–15.03%). Disaggregated city-level block bootstrap CIs showed that 5 of 8 municipalities—Fortaleza (+0.14%, 95% CI -0.33% to +0.63%), Recife (+0.89%, -0.04% to +1.99%), Belo Horizonte (-1.26%, -3.44% to +0.79%), Rio de Janeiro (+0.89%, -0.18% to +2.05%), and Brasília (+0.62%, -0.43% to +1.46%)—exhibited statistically non-significant transfer gaps relative to the In-Domain benchmark. Zero-shot Macro-WAPE (20.29%, 95% CI 19.36%–21.46%) numerically outperformed 7-day Persistence (21.91%), though the pooled MAE difference did not reach statistical significance (-3.24 cases, 95% CI -7.90 to +1.18, p_holm = 0.432). Significant positive transfer gaps occurred in Manaus (+3.47%), Goiânia (+2.40%), and climatically distinct São Paulo (+4.19%), where 1-year Few-Shot retraining reduced WAPE from 17.41% to 15.35%."
)

doc.add_heading("Peak-Phase Uncertainty Calibration and Label-Maturity Sensitivity (Module 4)", level=2)
add_body(
    "Uncertainty calibration results are summarized in Table 4 (Panel B) and Figure 5. Static Poisson split conformal intervals (U0) achieved 92.31% overall coverage but dropped to 70.19% (95% CI 64.95%–75.92%) during epidemic peaks (mean width 139.67, median 98.88, Winkler_95 = 417.86, WIS = 20.47). Direct quantile regression (U1), CQR (U2), and ACI-CQR (U4) raised Peak coverage to 94.36%–94.65% but suffered severe interval inflation under heavy-tailed counts (mean width 889–920 cases; median 531–555), degrading Winkler_95 to 952–955 and WIS to 31.6."
)
add_body(
    "By contrast, 90-day rolling-window Poisson conformal calibration (U3) substantially improved Peak coverage while trading a moderate increase in mean width for narrower median width: under a 7-day horizon embargo, Peak coverage rose to 86.98% (95% CI 82.18%–91.13%; mean width 194.07, median 89.71) with a statistically significant Winkler_95 reduction of -70.71 (95% CI -115.08 to -30.18; Winkler_95 = 347.15). Under the strict 35-day reporting-maturity embargo (7-day horizon + 28-day delay maturity), U3 still improved Peak coverage by +10.13 percentage points to 80.32% (95% CI 74.89%–85.65%; mean width 179.99, median 94.69) and lowered Winkler_95 by -29.13 (95% CI -65.79 to +3.89; Winkler_95 = 388.74). Nonetheless, empirical Peak and Ramp-up coverage remained below the nominal 95% target across both embargo settings."
)

doc.add_heading("Multi-Scale Meteorological Feature Representation and Ablation (Module 2)", level=2)
add_body(
    "In meteorological ablation (Table 4, Panel A), full 1–28 day DLNM cross-basis features (W4: 14.15% Micro-WAPE, MAE 40.26, Peak 12.37%) did not outperform the parsimonious 14-feature multi-scale summary W1 (MAE 40.28, WAPE 14.15%, Peak 12.37%). Combining both with interactions (W5) yielded minor overall redundancy (14.26%). Comparing W4 against no-weather W0 yielded a non-significant 7-day settled MAE difference of -0.58 cases (95% CI -1.69 to +0.52, p_holm = 0.632), confirming that endogenous case autocorrelation dominates finalized 7-day forecasts. Although TreeSHAP attribution indicated that meteorological feature share increased from 4.04% in Week 1 to 7.07% in Week 2 (Figure 6), this reflects predictive attribution within the tree ensemble rather than causal mediation or statistically significant 7-day accuracy gains."
)

# =========================================================
# 7. Discussion & Conclusions (V2.1 Revised)
# =========================================================
doc.add_heading("Discussion", level=1)

doc.add_heading("Methodological Advances and Operational Implications", level=2)
add_body(
    "This study addresses four operational barriers to municipal dengue forecasting. First, our M0–M4 benchmark delineates two distinct deployment pathways: plug-in empirical-Bayes nowcasting (M3) eliminates reporting-delay bias (-1.18 cases) without retraining existing models, offering a rapid retrofit for legacy pipelines, whereas end-to-end delay-aware training (M2/M4) suppresses variance propagation from noisy near-term nowcasts and cuts WAPE by an additional 7.8 percentage points (p_holm = 0.005). Because M4 did not outperform M2 (p_holm = 0.968), operational teams building new delay-aware tree ensembles can deploy M2 directly without maintaining a separate nowcasting layer."
)
add_body(
    "Second, 8-fold LOCO-CV demonstrates promising cross-city transferability using only static geographic and climatic priors, with 5 of 8 cities showing statistically non-significant gaps relative to the In-Domain benchmark and 1-year few-shot retraining halving the gap in São Paulo. However, because zero-shot Macro-WAPE did not significantly beat 7-day persistence (p_holm = 0.432) and only eight major cities were evaluated, broader multi-region validation remains essential. Third, our U0–U4 comparison shows that while direct quantile regression and CQR inflate intervals beyond 900 cases under heavy-tailed dengue counts, 90-day rolling Poisson conformal calibration (U3) substantially improves Peak coverage and Winkler_95—even under a strict 35-day reporting-maturity embargo—though it does not yet guarantee nominal 95% peak coverage. Fourth, our meteorological ablation confirms that parsimonious 14-feature multi-scale summaries match high-dimensional DLNM spline cross-bases within XGBoost."
)

doc.add_heading("Limitations", level=2)
add_body(
    "Several limitations warrant consideration. First, our empirical-Bayes nowcaster truncates reporting delays at D_max = 28 days without survival-analytic right-censoring adjustment for notifications arriving after day 28; extreme late-reporting tails may slightly bias completeness estimates during health-system shocks. Second, although U3 improved Peak coverage to 86.98% (7-day embargo) and 80.32% (35-day maturity embargo), coverage remained below nominal 95%, reflecting unmodeled drivers such as dengue serotype shifts (DENV-1 to DENV-4), population immunity, human mobility, and vector-control interventions. Third, LOCO-CV was restricted to eight large Brazilian municipalities, limiting immediate generalization to rural towns or other endemic countries. Fourth, operational deployment requires near-real-time meteorological analyses rather than historical ERA5 reanalysis."
)

doc.add_heading("Conclusions", level=1)
add_body(
    "Integrating delay-aware training, transferable city priors, and rolling-window conformal calibration within a population-offset global panel XGBoost framework substantially improves municipal dengue forecasting resilience under real-time reporting delays, unseen-city transfer, and epidemic surges, while transparent label-maturity and bootstrap audits clarify the exact operational boundaries of each component."
)

# =========================================================
# 8. Declarations & References (Added Formal SINAN Citation)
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
# 9. Tables 1–4 (V2.1 Upgraded with Full 95% CIs & 35d Embargo)
# =========================================================
doc.add_heading("Tables", level=1)

add_three_line_table(
    "Table 1. ",
    "Baseline demographic, dengue surveillance, reporting delay, and meteorological characteristics across eight Brazilian municipalities (2010–2023; N = 1,635,729 confirmed cases).",
    ["City (IBGE)", "Clim.", "2022 Pop.", "Total Cases", "Inc (/100k)", "Temp (°C)", "RH (%)", "Precip (mm/yr)", "Delay Med (IQR, d)", "Lab (%)"],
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
    "Pooled daily incidence (1.06/100k) is population-weighted across 40,904 city-days; pooled meteorological metrics are unweighted 8-city averages; pooled delay and lab-confirmed share are computed across all 1,635,729 events.",
    bold_rows=[8], col_widths=[1.22, 0.36, 0.66, 0.62, 0.54, 0.48, 0.46, 0.66, 0.96, 0.54], font_sz=6.9
)

add_three_line_table(
    "Table 2. ",
    "Five-track right-truncated reporting-delay evaluation (M0–M4) with 95% block bootstrap confidence intervals and Holm-corrected tests (2022–2023 holdout set).",
    ["Track & Model", "MAE", "Micro-WAPE (95% CI)", "Macro-WAPE", "Bias", "Ramp WAPE", "Peak WAPE", "Block Bootstrap MAE Diff (p_holm)"],
    [
        ["M0: Ideal Settled (Benchmark)",     "40.53",  "14.24% (13.49–15.03)", "18.87%", "−9.51",   "13.14%", "12.51%", "—"],
        ["M1: Naive Deployment",              "192.73", "67.72% (65.01–70.10)", "61.19%", "−191.88", "62.79%", "76.54%", "—"],
        ["M2: Delay-Aware XGBoost (V1)",      "68.69",  "24.14% (22.14–26.02)", "27.07%", "−19.91",  "23.59%", "23.85%", "—"],
        ["M3: Bayes Nowcast + Settled XGB",   "90.93",  "31.95% (29.85–34.18)", "32.41%", "−1.18",   "36.22%", "28.91%", "vs M1: −101.80 (0.005)"],
        ["M4: Bayes Nowcast + Delay-Aware",   "68.75",  "24.16% (22.34–25.85)", "27.15%", "−21.66",  "24.64%", "23.72%", "vs M3: −22.18 (0.005); vs M2: 0.968"],
    ],
    "Rolling empirical-Bayes nowcasting reduced trailing 7-day case reconstruction WAPE from 52.99% to 17.09%. 95% CIs and Holm-adjusted p-values were derived via city-stratified 14-day block bootstrap (B = 1,000).",
    bold_rows=[2, 4], col_widths=[1.48, 0.44, 1.12, 0.56, 0.50, 0.52, 0.52, 1.36], font_sz=6.9
)

add_three_line_table(
    "Table 3. ",
    "8-fold leave-one-city-out cross-validation (LOCO-CV) zero-shot and 1-year few-shot transfer accuracy with 95% block bootstrap confidence intervals (2022–2023 holdout set).",
    ["Held-out City", "Persist WAPE", "In-Domain Benchmark (95% CI)", "LOCO Zero-Shot (95% CI)", "Few-Shot (1-yr)", "Zero-Shot − In-Domain (95% CI)"],
    [
        ["Manaus (Af)",         "36.32%", "35.60% (30.88–40.61)", "39.07% (34.21–44.10)", "38.00%", "+3.47% (+1.65 to +5.57)"],
        ["Fortaleza (As)",      "19.75%", "15.96% (13.70–18.62)", "16.11% (14.04–18.58)", "16.21%", "+0.14% (−0.33 to +0.63)"],
        ["Recife (Am)",         "28.99%", "28.84% (26.19–31.75)", "29.74% (26.77–33.31)", "29.40%", "+0.89% (−0.04 to +1.99)"],
        ["Belo Horizonte (Cwa)","23.46%", "16.72% (13.44–20.55)", "15.46% (12.83–19.60)", "15.85%", "−1.26% (−3.44 to +0.79)"],
        ["Rio de Janeiro (Aw)", "16.46%", "13.69% (11.68–16.38)", "14.58% (12.63–17.18)", "14.40%", "+0.89% (−0.18 to +2.05)"],
        ["São Paulo (Cfa)",     "22.05%", "13.23% (11.04–16.12)", "17.41% (14.70–20.31)", "15.35%", "+4.19% (+1.72 to +6.84)"],
        ["Goiânia (Aw)",        "13.01%", "13.58% (12.35–14.85)", "15.99% (13.92–18.36)", "16.31%", "+2.40% (+0.89 to +4.04)"],
        ["Brasília (Aw)",       "15.26%", "13.35% (11.99–14.92)", "13.97% (12.36–15.73)", "14.14%", "+0.62% (−0.43 to +1.46)"],
        ["Macro-Average",       "21.91%", "18.87%",               "20.29% (19.36–21.46)", "19.96%", "+1.42% (vs Persist p_holm=0.432)"],
        ["Micro-Average",       "—",      "14.24% (13.50–15.03)", "15.64% (14.68–16.59)", "15.56%", "+1.39%"],
    ],
    "LOCO models excluded city one-hot encodings and used six transferable static priors. Few-Shot calibration jointly retrained the model by appending 1 year (2021) of target-city data. 95% CIs derived via 14-day block bootstrap (B = 1,000).",
    bold_rows=[8, 9], col_widths=[1.16, 0.66, 1.18, 1.18, 0.72, 1.60], font_sz=6.9
)

add_three_line_table(
    "Table 4. ",
    "Multi-scale meteorological feature ablation (W0–W5) and 95% prediction interval calibration including 35-day reporting-maturity embargo (U0–U4, 2022–2023 holdout set).",
    ["Configuration / Method", "Metric 1", "Metric 2", "Metric 3", "Metric 4", "Metric 5", "Metric 6"],
    [
        ["Panel A: Meteorological Ablation (MAE / Micro-WAPE / Macro-WAPE / Ramp WAPE / Peak WAPE / Note)"],
        ["W0: No Weather (Model A)",          "40.84", "14.35%", "19.11%", "13.10%", "12.80%", "Baseline"],
        ["W1: Parsimonious 14-Feat (Model B)","40.28", "14.15%", "18.83%", "13.20%", "12.37%", "Parsimonious best"],
        ["W2: DLNM Temp",                     "40.31", "14.17%", "18.88%", "13.20%", "12.47%", "—"],
        ["W3: DLNM Temp + Humid",             "40.89", "14.37%", "18.88%", "13.09%", "12.81%", "—"],
        ["W4: DLNM Temp + Humid + Precip",    "40.26", "14.15%", "18.84%", "13.13%", "12.37%", "vs W0: p_holm=0.632"],
        ["W5: W1 + W4 + Interactions",        "40.59", "14.26%", "18.83%", "12.91%", "12.70%", "Lowest Ramp-up"],
        ["Panel B: 95% Interval Calibration (All Cov / Peak Cov (95% CI) / Mean Width / Median Width / Winkler_95 / Diff vs U0 (95% CI))"],
        ["U0: Split Poisson Conformal (V1)",  "92.31%", "70.19% (64.95–75.92)", "139.67", "98.88",  "417.86", "Reference (WIS 20.47)"],
        ["U1: XGBoost Quantile Regression",   "98.50%", "94.65%",               "920.23", "555.29", "955.09", "+537.23 (WIS 31.63)"],
        ["U2: Incidence-Space CQR",           "97.94%", "94.65%",               "917.09", "553.26", "952.73", "+534.87 (WIS 31.59)"],
        ["U3: 90-d Rolling (7-d Embargo)",    "92.58%", "86.98% (82.18–91.13)", "194.07", "89.71",  "347.15", "−70.71 (−115.08 to −30.18)"],
        ["U3: 90-d Rolling (35-d Maturity)",  "91.80%", "80.32% (74.89–85.65)", "179.99", "94.69",  "388.74", "−29.13 (−65.79 to +3.89)"],
        ["U4: Online ACI (CQR)",              "92.10%", "94.36%",               "889.01", "531.26", "953.79", "+535.93 (WIS 31.61)"],
    ],
    "35-day maturity embargo combines the 7-day forecast horizon and 28-day reporting-delay maturity window. 95% CIs derived via city-stratified 14-day block bootstrap (B = 1,000).",
    bold_rows=[2, 5, 11, 12], subheader_rows=[0, 7], col_widths=[1.68, 0.56, 1.04, 0.58, 0.58, 0.62, 1.44], font_sz=6.8
)

doc.add_page_break()

# =========================================================
# 10. Figures 1–6 (Auto-Embedded 300 DPI + Full English Legends)
# =========================================================
doc.add_heading("Figures and Figure Legends", level=1)

v1_fig_dir = Path(r"C:\Users\Adrien\dengue_br_forecast\outputs\figures")
v2_fig_dir = Path("outputs/figures")

figures_meta = [
    (
        "Figure 1. ",
        "Spatial distribution, Köppen climate zones, and cumulative dengue burden across the eight study municipalities in Brazil (2010–2023; N = 1,635,729 confirmed cases). Circle area scales proportionally with total harmonized cases; colors denote tropical rainforest/monsoon (Manaus Af, Recife Am), tropical savanna/dry-summer (Fortaleza As, Rio de Janeiro Aw, Goiânia Aw, Brasília Aw), and humid subtropical (Belo Horizonte Cwa, São Paulo Cfa) climates.",
        v1_fig_dir / "Figure_Map_8cities_Brazil.png",
        5.2
    ),
    (
        "Figure 2. ",
        "Long-term municipal dengue incidence dynamics, frozen epidemic phases, and surveillance reporting-delay distributions (2010–2023). (A) Seven-day backward moving average of daily incidence per 100,000 inhabitants with Ramp-up (amber) and Peak (red) phases shaded and the January 1, 2022 holdout split marked by dashed lines. (B) Reporting-delay density (DT_NOTIFIC - DT_SIN_PRI, 0–30 days; median 3.0 days, IQR 1.0–6.0 d). (C) Empirical cumulative distribution functions (ECDF) of real-time case completeness by city (day 0: 12.1%, day 3: 57.6%, day 7: 84.6%).",
        v1_fig_dir / "Figure2_epidemiology_and_delay.png",
        6.3
    ),
    (
        "Figure 3. ",
        "Five-track right-truncated reporting-delay benchmark (M0–M4) and real-time outbreak trajectories on the 2022–2023 holdout set. (A) Overall, Ramp-up, and Peak WAPE (%) across M0–M4 with city-stratified 14-day block bootstrap Holm-adjusted significance (M3 vs. M1 and M4 vs. M3: p_holm = 0.005). (B) Observed settled 7-day cumulative cases versus M1 (Naive), M3 (Bayesian Nowcast), and M4 (Nowcast + Delay-Aware) trajectories during the 2022 outbreak wave in the highest-volume test municipality.",
        v2_fig_dir / "V2_Figure_Nowcasting_M0_M4.png",
        6.3
    ),
    (
        "Figure 4. ",
        "8-fold leave-one-city-out cross-validation (LOCO-CV) cross-city generalization performance (2022–2023 holdout set). (A) City-level and Macro-Average 7-day WAPE (%) comparing 7-day Persistence, LOCO Zero-Shot (unseen city), LOCO Few-Shot (1-year retraining), and the In-Domain Global benchmark. (B) Transfer gap relative to the In-Domain benchmark (Δ WAPE, %), highlighting 1-year few-shot recovery in climatically distinct São Paulo (Cfa).",
        v2_fig_dir / "V2_Figure_LOCO_CrossCity.png",
        6.3
    ),
    (
        "Figure 5. ",
        "95% prediction interval calibration comparison (U0–U4) on the 2022–2023 holdout set. (A) Overall, Ramp-up, and Peak empirical coverage (%) alongside 95% Winkler scores, illustrating substantial Peak-coverage gains from 90-day rolling-window Poisson conformal calibration (U3) over static split conformal (U0). (B) Peak-phase 95% interval envelopes comparing U3 (blue shading) against U0 (orange shading) during the 2022 outbreak wave.",
        v2_fig_dir / "V2_Figure_Uncertainty_U0_U4.png",
        6.3
    ),
    (
        "Figure 6. ",
        "Exact TreeSHAP predictive attribution shift across epidemic phases and forecast horizons in Global XGBoost Model B. (A) Stacked non-endogenous mean |SHAP| share across Week 1 phases and Week 2 (t+8 to t+14), showing meteorological attribution rising from 4.04% to 7.07%. (B) Individual meteorological feature share shift from short-term temperature (tmean_w1_7) to 15–28 day cumulative precipitation (precip_sum_w15_28) and temperature (tmean_w15_28). (C, D) Nonlinear TreeSHAP dependence curves in log-count space colored by epidemic phase.",
        v1_fig_dir / "Figure4_shap_interpretability.png",
        6.3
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

out_path = Path("outputs/reports/Full_Manuscript_Dengue_Brazil_V2.1_EN_6Figs.docx")
doc.save(out_path)
print(f"\nDone! V2.1 Revised English 6-Figure Manuscript saved to:\n  {out_path.resolve()}")
