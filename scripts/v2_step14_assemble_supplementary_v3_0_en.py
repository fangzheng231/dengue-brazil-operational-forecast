from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

rep_dir = Path("outputs/reports")
rep_dir.mkdir(parents=True, exist_ok=True)
v1_fig_dir = Path(r"C:\Users\Adrien\dengue_br_forecast\outputs\figures")

doc = Document()

# =========================================================
# 1. Page Setup: Letter, 1-inch margins, centered page numbers
# =========================================================
section = doc.sections[0]
section.page_width = Inches(8.5)
section.page_height = Inches(11.0)
section.top_margin = Inches(1.0)
section.bottom_margin = Inches(1.0)
section.left_margin = Inches(1.0)
section.right_margin = Inches(1.0)

footer = section.footer
fp = footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fldSimple = OxmlElement("w:fldSimple")
fldSimple.set(qn("w:instr"), "PAGE")
fp._p.append(fldSimple)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(11)
normal.font.color.rgb = RGBColor(0, 0, 0)
normal.paragraph_format.line_spacing = 1.4
normal.paragraph_format.space_after = Pt(5)

for lvl, sz in [(1, 13.0), (2, 11.5)]:
    st = doc.styles[f"Heading {lvl}"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(sz)
    st.font.bold = True
    st.font.color.rgb = RGBColor(0, 0, 0)
    st.paragraph_format.space_before = Pt(12 if lvl == 1 else 8)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.keep_with_next = True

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

def set_cell_margins(cell, top=32, bottom=32, left=28, right=28):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)

def set_row_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))

def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))

def add_three_line_table(title_prefix, title_text, headers, rows, note_text,
                         bold_rows=None, subheader_rows=None, col_widths=None,
                         font_sz=7.2, repeat_header=False):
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

    if repeat_header:
        set_row_repeat_header(table.rows[0])
    set_row_cant_split(table.rows[0])

    for j, h_text in enumerate(headers):
        cell = table.rows[0].cells[j]
        if col_widths:
            cell.width = Inches(col_widths[j])
        set_cell_border(cell, top={"sz": 12}, bottom={"sz": 6})
        set_cell_margins(cell, top=40, bottom=40, left=24, right=24)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(h_text)
        run.bold = True
        run.font.size = Pt(font_sz)

    for i, row_data in enumerate(rows):
        row = table.rows[i + 1]
        set_row_cant_split(row)
        row_cells = row.cells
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
                top={"sz": 6} if (is_bold and is_last) else None,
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
    p_note.paragraph_format.space_after = Pt(12)
    p_note.paragraph_format.line_spacing = 1.15
    rn1 = p_note.add_run("Notes: ")
    rn1.bold = True
    rn1.italic = True
    rn1.font.size = Pt(8.0)
    rn2 = p_note.add_run(note_text)
    rn2.font.size = Pt(8.0)

# =========================================================
# 2. Title Block
# =========================================================
p_t1 = doc.add_paragraph()
p_t1.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_t1.paragraph_format.space_after = Pt(4)
rt1 = p_t1.add_run("Supplementary Materials (V3.0)")
rt1.bold = True
rt1.font.size = Pt(15)

p_t2 = doc.add_paragraph()
p_t2.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_t2.paragraph_format.space_after = Pt(14)
rt2 = p_t2.add_run(
    "A Delay-Aware, Multi-Scale, Cross-City Machine Learning Framework for Operational "
    "Dengue Forecasting: A 14-Year Longitudinal Study in Brazil"
)
rt2.italic = True
rt2.font.size = Pt(11)

# =========================================================
# 3. Supplementary Tables (Table S1 – Table S8)
# =========================================================
doc.add_heading("Supplementary Tables", level=1)

# Table S1
add_three_line_table(
    "Table S1. ",
    "Expanding rolling-origin cross-validation (2017–2021) and independent holdout split (2022–2023).",
    ["Validation Fold / Split", "Training Period", "Evaluation Period", "Primary Purpose"],
    [
        ["Fold 1", "2010–2016", "2017", "Hyperparameter tuning & conformal residual pool"],
        ["Fold 2", "2010–2017", "2018", "Hyperparameter tuning & conformal residual pool"],
        ["Fold 3", "2010–2018", "2019", "Hyperparameter tuning & conformal residual pool"],
        ["Fold 4", "2010–2019", "2020 (COVID-19 dip)", "Hyperparameter tuning & conformal residual pool"],
        ["Fold 5", "2010–2020", "2021 (COVID-19 dip)", "Hyperparameter tuning & conformal residual pool"],
        ["Final Holdout Test", "2010–2021", "2022–2023 (Locked)", "Independent prospective evaluation (5,784 city-days)"],
    ],
    "Each fold expands the historical training window strictly chronologically; no future observations from validation or holdout years were used for feature scaling, threshold estimation, or model fitting.",
    bold_rows=[5], col_widths=[1.4, 1.2, 1.5, 2.4], font_sz=7.8
)

# Table S2
add_three_line_table(
    "Table S2. ",
    "City-specific frozen epidemic staging thresholds (2010–2020) and disaggregated city-level forecasting performance on the 2022–2023 holdout set (723 days per city).",
    ["City (Climate)", "Q75 (ma7)", "Q90 (ma7)", "Persist WAPE", "XGB-A WAPE", "XGB-B WAPE", "XGB-B MAE", "Naive WAPE", "Delay-Aware WAPE"],
    [
        ["São Paulo (Cfa)",        "15.86", "85.43",  "22.05%", "15.82%", "13.23%", "33.10",  "60.39%", "20.25%"],
        ["Brasília (Aw)",          "30.54", "96.46",  "15.26%", "13.09%", "13.35%", "101.12", "71.62%", "23.50%"],
        ["Goiânia (Aw)",           "48.96", "94.30",  "12.99%", "13.28%", "13.58%", "84.61",  "75.04%", "28.18%"],
        ["Rio de Janeiro (Aw)",    "22.29", "90.17",  "16.46%", "13.85%", "13.69%", "33.94",  "54.69%", "18.16%"],
        ["Fortaleza (As)",         "38.14", "101.30", "19.75%", "15.82%", "15.96%", "33.97",  "62.55%", "20.88%"],
        ["Belo Horizonte (Cwa)",   "17.00", "286.31", "23.46%", "17.49%", "16.72%", "23.61",  "63.19%", "27.51%"],
        ["Recife (Am)",            "15.43", "53.87",  "28.99%", "28.60%", "28.84%", "7.48",   "55.56%", "36.62%"],
        ["Manaus (Af)",            "6.43",  "23.14",  "36.32%", "35.23%", "35.60%", "6.40",   "46.46%", "41.45%"],
        ["Macro-Average (8 Cities)","—",    "—",      "21.91%", "19.15%", "18.87%", "40.53",  "61.19%", "27.07%"],
    ],
    "Q75 and Q90 denote city-specific 75th and 90th percentiles of 7-day moving-average daily cases frozen on 2010–2020. Naive and Delay-Aware columns report Global XGBoost Model B under right-truncated reporting delays.",
    bold_rows=[8], col_widths=[1.30, 0.56, 0.58, 0.65, 0.65, 0.65, 0.62, 0.68, 0.81], font_sz=7.0
)

# Table S3
add_three_line_table(
    "Table S3. ",
    "Sensitivity analyses for laboratory-confirmed case definitions (CRITERIO = 1) and alternative epidemic peak thresholds (Q85 vs. primary Q90) on the 2022–2023 holdout set.",
    ["Sensitivity Analysis & Model", "Overall MAE", "Overall WAPE", "Ramp-up WAPE", "Peak WAPE", "DM Test (B vs A, p-Value)"],
    [
        ["Sensitivity 2a: Laboratory-Confirmed Cases Only (CRITERIO = 1)"],
        ["Lab-Only Persistence (7-day sum)",         "30.78", "18.98%", "19.00%", "16.93%", "—"],
        ["Lab-Only Global XGBoost — Model A",        "28.18", "17.38%", "14.58%", "17.00%", "—"],
        ["Lab-Only Global XGBoost — Model B",        "27.40", "16.90%", "14.36%", "16.24%", "All 0.239 / Ramp 0.461 / Peak 0.110"],
        ["Sensitivity 2b: Alternative Peak Threshold (Q85: Ramp n=284, Peak n=1,096)"],
        ["Q85 Persistence (7-day sum)",              "—",     "—",      "20.22%", "15.02%", "—"],
        ["Q85 Global XGBoost — Model A",             "—",     "—",      "14.50%", "13.05%", "—"],
        ["Q85 Global XGBoost — Model B",             "—",     "—",      "14.22%", "12.69%", "Ramp 0.437 / Peak 0.635"],
    ],
    "Sensitivity 2a restricted both endogenous predictors and 7-day targets to laboratory-confirmed notifications. Sensitivity 2b lowered city-specific frozen 2010–2020 peak thresholds from Q90 to Q85.",
    bold_rows=[3, 7], subheader_rows=[0, 4], col_widths=[2.05, 0.65, 0.72, 0.78, 0.70, 1.60], font_sz=7.2
)

# Table S4
add_three_line_table(
    "Table S4. ",
    "City-stratified 14-day block bootstrap (B = 1,000) and Holm–Bonferroni multiple-testing correction results for baseline prespecified MAE contrasts (2022–2023 holdout set).",
    ["Prespecified Model Comparison (MAE)", "MAE Diff (M2 − M1)", "95% CI Lower", "95% CI Upper", "Raw p-Value", "Holm p-Value"],
    [
        ["M3 (Bayes Nowcast) vs. M1 (Naive Deploy)",        "−101.80", "−127.03", "−78.99", "0.001", "0.005"],
        ["M4 (Nowcast + Delay-Aware) vs. M3 (Nowcast)",     "−22.18",  "−28.04",  "−16.38", "0.001", "0.005"],
        ["M4 (Nowcast + Delay-Aware) vs. M2 (Delay-Aware)", "+0.06",   "−2.77",   "+3.26",  "0.968", "0.968"],
        ["LOCO Zero-Shot vs. 7-Day Persistence",            "−3.24",   "−7.90",   "+1.18",  "0.144", "0.432"],
        ["W4 (Full DLNM) vs. W0 (No Weather)",              "−0.58",   "−1.69",   "+0.52",  "0.316", "0.632"],
    ],
    "Negative MAE difference indicates lower error for the upgraded model (M2). Non-overlapping 14-day blocks were resampled within each municipality (B = 1,000) to preserve temporal autocorrelation.",
    bold_rows=[0, 1], col_widths=[2.35, 0.95, 0.80, 0.80, 0.80, 0.80], font_sz=7.2
)

# Table S5: Label-Maturity Embargo Sensitivity (7d / 35d / 42d / 60d)
mat_csv = rep_dir / "v3_maturity_sensitivity.csv"
if mat_csv.exists():
    mdf = pd.read_csv(mat_csv)
    mat_rows = [
        [
            f"{r['Maturity_Embargo']} embargo",
            f"{r['All_Cov(%)']:.2f}%",
            f"{r['Peak_Cov(%)']:.2f}%",
            f"{r['Mean_Width']:.2f}",
            f"{r['Median_Width']:.2f}",
            f"{r['Winkler_95']:.2f}",
        ]
        for _, r in mdf.iterrows()
    ]
else:
    mat_rows = [
        ["7d embargo",  "92.58%", "86.98%", "194.07", "89.71", "347.15"],
        ["35d embargo", "91.80%", "80.32%", "179.99", "94.69", "388.74"],
        ["42d embargo", "91.77%", "79.88%", "179.35", "94.69", "391.47"],
        ["60d embargo", "91.75%", "79.74%", "178.93", "94.69", "393.19"],
    ]

add_three_line_table(
    "Table S5. ",
    "Label-maturity embargo sensitivity for 90-day rolling-window Poisson conformal calibration (U3) across 7-, 35- (primary), 42-, and 60-day horizons (2022–2023 holdout set).",
    ["Maturity Embargo", "Overall Cov (%)", "Peak Cov (%)", "Mean Width", "Median Width", "Winkler_95"],
    mat_rows,
    "The 35-day primary embargo accounts for the 7-day forecast window plus 28-day reporting-delay maturity; 42- and 60-day embargoes evaluate extended reporting tails.",
    bold_rows=[1], col_widths=[1.35, 1.00, 1.00, 1.05, 1.05, 1.05], font_sz=7.4
)

# Table S6: Rolling Calibration Window Sensitivity (30 / 60 / 90 / 120d under 35d maturity)
win_csv = rep_dir / "v3_window_sensitivity_35d.csv"
if win_csv.exists():
    wdf = pd.read_csv(win_csv)
    win_rows = [
        [
            f"{int(r['Window_Days'])} days",
            f"{r['All_Cov(%)']:.2f}%",
            f"{r['Peak_Cov(%)']:.2f}%",
            f"{r['Mean_Width']:.2f}",
            f"{r['Median_Width']:.2f}",
            f"{r['Winkler_95']:.2f}",
        ]
        for _, r in wdf.iterrows()
    ]
else:
    win_rows = [
        ["30 days",  "—", "—", "—", "—", "—"],
        ["60 days",  "—", "—", "—", "—", "—"],
        ["90 days",  "—", "—", "—", "—", "—"],
        ["120 days", "—", "—", "—", "—", "—"],
    ]

add_three_line_table(
    "Table S6. ",
    "Rolling conformal calibration window length sensitivity (30, 60, 90 [primary], and 120 days) under the 35-day label-maturity embargo (2022–2023 holdout set).",
    ["Rolling Window", "Overall Cov (%)", "Peak Cov (%)", "Mean Width", "Median Width", "Winkler_95"],
    win_rows,
    "All rolling windows were evaluated under a strict causal 35-day label-maturity embargo using city-stratified residual buffers.",
    bold_rows=[2], col_widths=[1.35, 1.00, 1.00, 1.05, 1.05, 1.05], font_sz=7.4
)

# Table S7: Paired Block Bootstrap & Holm Results
pair_csv = rep_dir / "v3_paired_bootstrap_holm.csv"
if pair_csv.exists():
    pdf = pd.read_csv(pair_csv)
    pair_rows = [
        [
            r["Pair"],
            f"{r['Diff']:+.2f}",
            f"{r['CI_Low']:+.2f} to {r['CI_High']:+.2f}",
            f"{r['p_raw']:.4f}" if pd.notna(r["p_raw"]) else "—",
            f"{r['p_holm']:.4f}" if pd.notna(r["p_holm"]) else "—",
        ]
        for _, r in pdf.iterrows()
    ]
else:
    pair_rows = [
        ["U3(35d) - U0 Peak Coverage (pp)", "+10.13", "+4.34 to +16.12", "0.0010", "0.0030"],
        ["LOCO Zero-Shot - In-Domain Micro-WAPE (pp)", "+1.39", "+0.82 to +2.01", "0.0010", "0.0030"],
        ["LOCO Few-Shot(1yr) - Zero-Shot Micro-WAPE (pp)", "−0.08", "−0.45 to +0.29", "0.6620", "0.6620"],
        ["Sao Paulo Few-Shot(1yr) - Zero-Shot WAPE (pp)", "−2.06", "−4.18 to −0.12", "—", "—"],
    ]

add_three_line_table(
    "Table S7. ",
    "Paired city-stratified 14-day block bootstrap (B = 1,000) differences, 95% confidence intervals, and Holm–Bonferroni adjusted p-values (2022–2023 holdout set).",
    ["Paired Contrast", "Paired Diff", "95% CI", "Raw p-Value", "Holm p-Value"],
    pair_rows,
    "Paired contrasts were computed within identical city-stratified 14-day non-overlapping block bootstrap resamples (B = 1,000); Holm–Bonferroni adjustment was applied across city-stratified paired tests.",
    bold_rows=[0, 1], col_widths=[2.50, 0.85, 1.35, 0.90, 0.90], font_sz=7.3
)

doc.add_page_break()

# Table S8: TRIPOD+AI Checklist
tripod_rows = [
    ["Title", "1", "Identify the study as developing or evaluating the performance of a multivariable prediction model, the target population, and the outcome to be predicted.", "Title Page: Identifies the operational ML forecasting framework, target population (8 Brazilian municipalities, 2010–2023), and dengue forecasting outcome."],
    ["Abstract", "2", "See TRIPOD+AI for Abstracts checklist (objectives, study design, setting, participants, sample size, predictors, outcome, statistical analysis, results, conclusions).", "Abstract: Structured abstract reporting all core metrics (M0–M4, LOCO-CV, U0–U4 with 35-d maturity, W0–W5, and 95% CIs)."],
    ["Introduction", "3a", "Explain the healthcare context and rationale for developing or evaluating the prediction model, including references to existing models.", "Introduction (¶1–5): Details municipal dengue early-warning needs, reporting-delay cliffs, unseen-city transfer gaps, peak-phase coverage, and prior models [1–11, 19–21]."],
    ["", "3b", "Describe the target population and the intended use of the prediction model (who will use it, when, and for what purpose).", "Introduction (¶1, ¶5); Discussion: Intended for municipal public health agencies and hospital planners for 7-day operational vector control and surge planning."],
    ["", "3c", "Specify the study objectives, including whether the study describes the development or validation of a model, or both.", "Introduction (¶5): Explicitly specifies development and prospective/cross-city validation of a five-module forecasting framework."],
    ["Methods: Data", "4", "Describe the sources of data separately for the development and evaluation datasets, including dates of data collection.", "Methods (Study Cohort): SINAN (2010–2023) [22], ERA5-Land (0.1°) [15], ERA5 (0.25°) [16], and IBGE population data; development/CV (2010–2021) vs. locked holdout (2022–2023)."],
    ["Methods: Participants", "5a", "Specify key elements of the study setting (e.g., primary care, secondary care, general population) including number and location of centers.", "Methods (Study Cohort); Table 1; Figure 1: Population-level municipal surveillance across 8 major Brazilian cities spanning 4 macro-regions and 6 Köppen climate zones (30.2M residents)."],
    ["", "5b", "Describe eligibility criteria for participants.", "Methods (Study Cohort): Harmonized confirmed dengue notifications (2010–2013: CLASSI_FIN 1–4; 2014–2023: CLASSI_FIN 10–12); excluded discarded/inconclusive cases, out-of-range dates, and negative lags."],
    ["", "5c", "Give details of any treatments received and how they were handled during model development or evaluation.", "N/A: Population-level epidemiological surveillance forecasting (no individual-level clinical treatment intervention)."],
    ["Methods: Data Prep.", "6", "Describe any data pre-processing and quality checking, including whether this was similar across relevant sociodemographic groups.", "Methods (Study Cohort; Module 1): Harmonization across 2014 SINAN coding transition, removal of negative reporting lags, and identical city-level daily aggregation across all 8 cities."],
    ["Methods: Outcome", "7a", "Clearly define the outcome that is being predicted and the time horizon, including how and when assessed.", "Methods (Study Cohort): Primary outcome is 7-day cumulative confirmed dengue cases over [t+1, t+7] indexed by symptom onset date (DT_SIN_PRI)."],
    ["", "7b", "Report any actions to blind assessment of the outcome to be predicted.", "Methods (Study Cohort; Module 1): Strictly causal temporal partitioning; holdout (2022–2023) locked prior to evaluation; right-truncated features retain only DT_NOTIFIC <= t."],
    ["Methods: Predictors", "8a", "Describe the choice of initial predictors and any rationale for including them.", "Methods (Modules 1–3): Endogenous incidence lags/growth, seasonality, multi-scale/DLNM meteorological exposures, Bayesian nowcast/completeness features, and transferable static city priors."],
    ["", "8b", "Clearly define all predictors used in developing or evaluating the prediction model, including how and when they were measured.", "Methods (Modules 1–3): All predictors strictly measured at or before forecast origin t; reporting completeness curves updated monthly using [t-365 d, t-29 d]."],
    ["Methods: Sample Size", "9", "Describe how the study size was arrived at (including justification of sample size for development and evaluation).", "Methods (Study Cohort); Table 1: 1,635,729 confirmed cases across 8 cities (40,904 city-days total; 5,784 holdout city-days; 411 Ramp-up and 691 Peak city-days)."],
    ["Methods: Missing Data", "10", "Describe how missing data were handled (e.g., complete-case analysis, imputation) with details of any imputation method.", "Methods (Study Cohort; Module 1): Reanalysis meteorology and IBGE denominators are complete; right-truncated real-time counts are modeled via empirical-Bayes Gamma–Poisson nowcasting."],
    ["Methods: Analytical", "11a", "Describe how predictors were handled in the analyses (e.g., transformations, splines, encoding).", "Methods (Study Cohort; Modules 2–3): Centered population log-offset (base_margin), quadratic B-spline DLNM cross-bases fit on 2010–2021, Magnus–Tetens RH formula, and static priors in LOCO-CV."],
    ["", "11b", "Specify the type of model, rationale, all model-building steps (including hyperparameter tuning), and method for internal validation.", "Methods (Study Cohort; Modules 1–4); Table S1: Global panel Poisson XGBoost tuned via 5-fold expanding rolling-origin CV (2017–2021); U0–U4 calibration with 35-d primary maturity embargo."],
    ["", "11c", "Describe how the model's predictions were calculated (e.g., equation, software, or code).", "Methods (Study Cohort; Modules 1 & 4): Explicit binomial likelihood, empirical-Bayes shrinkage, closed-form Gamma–Poisson posterior mean, and rolling conformal quantile equations."],
    ["", "11d", "Specify all measures used to evaluate model performance (discrimination, calibration, clinical utility) and how uncertainty was quantified.", "Methods (Modules 4–5): Micro-WAPE, Macro-WAPE, city WAPE, MAE, bias, 95% coverage, mean/median width, Winkler_95, WIS, Newey–West DM tests, and paired 14-day block bootstrap (B = 1,000)."],
    ["", "11e", "Describe any model updating (e.g., recalibration) arising from the validation, if done.", "Methods (Modules 1, 3, 4): Monthly rolling empirical-Bayes delay recalibration, 1-year few-shot retraining in LOCO-CV, and strictly causal 90-day rolling conformal updating (U3)."],
    ["Methods: Fairness", "12a", "Describe how class imbalance was handled, if applicable.", "Methods (Study Cohort; Module 4): Continuous count surges handled via Poisson objective, frozen phase stratification, and Poisson-scaled conformal calibration."],
    ["", "12b", "Describe any methods used to evaluate fairness or performance heterogeneity across subgroups.", "Methods (Modules 3 & 5); Table 3; Table S2: City-level and phase-stratified evaluation across 8 municipalities (6 Köppen climate zones)."],
    ["Methods: Output", "13", "Describe how the model outputs are intended to be used (e.g., risk groups, thresholds, decision rules).", "Discussion (Operational Implications): 7-day forecasts and 95% U3 intervals mapped to Ramp-up vector control and Peak hospital surge planning."],
    ["Open Science", "14a–f", "Funding, conflicts of interest, protocol/registration, and data/code availability.", "Declarations: Funding/author contribution placeholders for submission; public data sources cited; deterministic Python code to be archived upon acceptance."],
    ["PPI", "15", "State whether patients and the public were involved in the study design, conduct, reporting, or dissemination.", "Declarations (Ethics Approval): Secondary analysis of de-identified public health surveillance records; no direct patient or public involvement."],
    ["Results: Participants", "16", "Describe participant flow and baseline characteristics.", "Methods; Table 1; Figures 1–2: 2,188,237 raw SINAN records harmonized to 1,635,729 confirmed cases across 8 cities."],
    ["Results: Performance", "17", "Report performance measures (with confidence intervals) overall and across subgroups.", "Results (§3.1–3.4); Tables 2–4; Tables S2–S7; Figures 3–6: Full metrics with paired/marginal 95% block bootstrap CIs and Holm-adjusted p-values."],
    ["Results: Updating", "18", "Report results from any model updating or sensitivity analyses.", "Results (§3.1–3.4); Tables 2–4; Tables S5–S6: Reports M3/M4, 1-yr LOCO retraining, U3 (35-d primary vs. 7/42/60-d maturity), and 30–120d window sensitivities."],
    ["Discussion", "19a–c", "Overall interpretation, limitations, and operational usability.", "Discussion; Conclusions: Discusses M2/M4 equivalence, LOCO city heterogeneity, 35-d maturity attenuation on U3, parsimonious meteorology, and limitations."],
]

add_three_line_table(
    "Table S8. ",
    "TRIPOD+AI Checklist for Prediction Model Development and Validation.",
    ["Section / Topic", "Item", "TRIPOD+AI Checklist Item", "Reported in Manuscript (Section / Table / Figure)"],
    tripod_rows,
    "Adapted from Collins et al. (BMJ 2024;385:e078378). Exact page and line numbers can be finalized upon journal-formatted PDF proof generation.",
    col_widths=[1.10, 0.42, 2.53, 2.45], font_sz=6.9, repeat_header=True
)

doc.add_page_break()

# =========================================================
# 4. Supplementary Figures (Figure S1 – Figure S2)
# =========================================================
doc.add_heading("Supplementary Figures", level=1)

supp_figs = [
    (
        "Figure S1. ",
        "Daily forecast horizon error decay (t+1 through t+7) and 7-day outbreak trajectories on the 2022–2023 holdout set. (A) Overall Weighted Absolute Percentage Error (WAPE, %) across daily horizons t+1 to t+7 comparing 7-day Persistence, Global XGBoost Model A, and Global XGBoost Model B. (B) Stratified horizon decay during Ramp-up (n = 411) and Peak (n = 691) phases. (C, D) Observed 7-day cumulative cases, Global XGBoost Model B point forecasts, and static V1 95% split conformal intervals for the two highest-volume test municipalities.",
        v1_fig_dir / "Figure3_horizon_and_trajectory.png",
        6.3
    ),
    (
        "Figure S2. ",
        "Sensitivity analyses and V1 dual-track right-truncation baseline on the 2022–2023 holdout set. (A, B) V1 dual-track right-truncation WAPE comparison across epidemic phases and illustrative 2022 outbreak wave trajectory. (C) Sensitivity 2a restricting endogenous predictors and 7-day targets to laboratory-confirmed cases (CRITERIO = 1). (D) Sensitivity 2b lowering city-specific peak thresholds from Q90 to Q85.",
        v1_fig_dir / "Figure5_right_truncation_and_sensitivity.png",
        6.3
    ),
]

for f_prefix, f_legend, f_path, img_w in supp_figs:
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

out_path = rep_dir / "Supplementary_Materials_Dengue_Brazil_V3.0_EN.docx"
doc.save(out_path)
print(f"\nDone! V3.0 English Supplementary Materials saved to:\n  {out_path.resolve()}")
