from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

docx_path = Path("outputs/reports/Supplementary_Materials_Dengue_Brazil_V2_EN.docx")
if not docx_path.exists():
    raise FileNotFoundError(f"未找到文件：{docx_path.resolve()}，请先运行 v2_step9_assemble_supplementary_en.py")

doc = Document(docx_path)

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

def set_cell_margins(cell, top=32, bottom=32, left=34, right=34):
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

# 分页后追加 Table S5
doc.add_page_break()

p_cap = doc.add_paragraph()
p_cap.paragraph_format.space_before = Pt(4)
p_cap.paragraph_format.space_after = Pt(4)
p_cap.paragraph_format.line_spacing = 1.2
p_cap.paragraph_format.keep_with_next = True
r1 = p_cap.add_run("Table S5. ")
r1.bold = True
r1.font.name = "Times New Roman"
r1.font.size = Pt(9.5)
r2 = p_cap.add_run("TRIPOD+AI Checklist for Prediction Model Development and Validation.")
r2.font.name = "Times New Roman"
r2.font.size = Pt(9.5)

headers = ["Section / Topic", "Item", "TRIPOD+AI Checklist Item", "Reported in Manuscript (Section / Table / Figure)"]
col_widths = [1.10, 0.42, 2.53, 2.45]

rows = [
    ["Title", "1", "Identify the study as developing or evaluating the performance of a multivariable prediction model, the target population, and the outcome to be predicted.", "Title Page: Identifies the operational ML forecasting framework, target population (8 Brazilian municipalities, 2010–2023), and dengue forecasting outcome."],
    ["Abstract", "2", "See TRIPOD+AI for Abstracts checklist (objectives, study design, setting, participants, sample size, predictors, outcome, statistical analysis, results, conclusions).", "Abstract: Structured abstract (Background, Objective, Methods, Results, Conclusions) reporting all core metrics (M0–M4, LOCO-CV, U0–U4, W0–W5)."],
    ["Introduction", "3a", "Explain the healthcare context and rationale for developing or evaluating the prediction model, including references to existing models.", "Introduction (¶1–5): Details municipal dengue early-warning needs, reporting-delay cliffs, unseen-city transfer gaps, peak-phase interval under-coverage, and prior models [1–11, 19–21]."],
    ["", "3b", "Describe the target population and the intended use of the prediction model (who will use it, when, and for what purpose).", "Introduction (¶1, ¶5); Discussion: Intended for municipal public health agencies and hospital planners for 7-day operational vector control and surge capacity planning."],
    ["", "3c", "Specify the study objectives, including whether the study describes the development or validation of a model, or both.", "Introduction (¶5): Explicitly specifies development and prospective/cross-city validation of a five-module forecasting framework."],
    ["Methods: Data", "4", "Describe the sources of data separately for the development and evaluation datasets, including dates of data collection.", "Methods (Study Cohort): SINAN (2010–2023), ECMWF ERA5-Land (0.1°), ERA5 (0.25°), and IBGE population data; development/CV (2010–2021) vs. locked holdout (2022–2023)."],
    ["Methods: Participants", "5a", "Specify key elements of the study setting (e.g., primary care, secondary care, general population) including number and location of centers.", "Methods (Study Cohort); Table 1; Figure 1: Population-level municipal surveillance across 8 major Brazilian cities spanning 4 macro-regions and 6 Köppen climate zones (30.2M residents)."],
    ["", "5b", "Describe eligibility criteria for participants.", "Methods (Study Cohort): Harmonized confirmed dengue notifications (2010–2013: CLASSI_FIN 1–4; 2014–2023: CLASSI_FIN 10–12); excluded discarded/inconclusive cases, out-of-range dates, and negative lags."],
    ["", "5c", "Give details of any treatments received and how they were handled during model development or evaluation.", "N/A: Population-level epidemiological surveillance forecasting (no individual-level clinical treatment intervention)."],
    ["Methods: Data Prep.", "6", "Describe any data pre-processing and quality checking, including whether this was similar across relevant sociodemographic groups.", "Methods (Study Cohort; Module 1): Harmonization across 2014 SINAN coding transition, removal of negative reporting lags, and identical city-level daily aggregation across all 8 municipalities."],
    ["Methods: Outcome", "7a", "Clearly define the outcome that is being predicted and the time horizon, including how and when assessed.", "Methods (Study Cohort): Primary outcome is 7-day cumulative confirmed dengue cases over [t+1, t+7] indexed by symptom onset date (DT_SIN_PRI); Week 2 ([t+8, t+14]) and daily horizons (t+1 to t+7) in secondary analyses."],
    ["", "7b", "Report any actions to blind assessment of the outcome to be predicted.", "Methods (Study Cohort; Module 1): Strictly causal temporal partitioning; holdout (2022–2023) locked prior to evaluation; right-truncated features use only notifications with DT_NOTIFIC <= t."],
    ["Methods: Predictors", "8a", "Describe the choice of initial predictors and any rationale for including them.", "Methods (Modules 1–3): Endogenous incidence lags/growth, calendar seasonality, multi-scale/DLNM meteorological exposures (temperature, humidity, precipitation), Bayesian nowcast/completeness features, and transferable static city priors."],
    ["", "8b", "Clearly define all predictors used in developing or evaluating the prediction model, including how and when they were measured.", "Methods (Modules 1–3): All predictors strictly measured at or before forecast origin t; reporting-delay completeness curves estimated monthly using [t-365 d, t-29 d]."],
    ["Methods: Sample Size", "9", "Describe how the study size was arrived at (including justification of sample size for development and evaluation).", "Methods (Study Cohort); Table 1: Complete 14-year census of eligible confirmed notifications across 8 cities (1,635,729 cases; 40,904 city-days total; 5,784 holdout city-days; 411 Ramp-up and 691 Peak city-days)."],
    ["Methods: Missing Data", "10", "Describe how missing data were handled (e.g., complete-case analysis, imputation) with details of any imputation method.", "Methods (Study Cohort; Module 1): Reanalysis meteorology and IBGE denominators have complete daily coverage; incomplete real-time case counts (right truncation) are explicitly modeled via rolling empirical-Bayes Gamma–Poisson nowcasting."],
    ["Methods: Analytical", "11a", "Describe how predictors were handled in the analyses (e.g., transformations, splines, encoding).", "Methods (Study Cohort; Modules 2–3): Centered population log-offset (base_margin), quadratic B-spline DLNM cross-bases fit strictly on 2010–2021, log1p precipitation transform, and static geographic/climate priors replacing one-hot encodings in LOCO-CV."],
    ["", "11b", "Specify the type of model, rationale, all model-building steps (including hyperparameter tuning), and method for internal validation.", "Methods (Study Cohort; Modules 1–4); Table S1: Global panel Poisson XGBoost (count:poisson) tuned via 5-fold expanding rolling-origin CV (2017–2021); conformal/CQR/ACI interval calibration (U0–U4) with strict 7-day target embargo."],
    ["", "11c", "Describe how the model's predictions were calculated (e.g., equation, software, or code).", "Methods (Study Cohort; Modules 1 & 4): Explicit base_margin = log(Pop_i * r_train) offset, closed-form Gamma–Poisson nowcasting posterior, and rolling-window conformal quantile formulas; deterministic Python pipeline."],
    ["", "11d", "Specify all measures used to evaluate model performance (discrimination, calibration, clinical utility) and how uncertainty was quantified.", "Methods (Modules 4–5): Micro-WAPE, Macro-WAPE, city-specific WAPE, MAE, signed bias, 95% interval coverage (overall/Ramp-up/Peak), mean/median width, Winkler_95, WIS, Newey–West HAC DM tests, and city-stratified 14-day block bootstrap (B = 1,000) with Holm–Bonferroni correction."],
    ["", "11e", "Describe any model updating (e.g., recalibration) arising from the validation, if done.", "Methods (Modules 1, 3, 4): Monthly rolling empirical-Bayes delay recalibration, 1-year few-shot city calibration in LOCO-CV, and strictly causal 90-day rolling-window conformal updating (U3)."],
    ["Methods: Fairness", "12a", "Describe how class imbalance was handled, if applicable.", "Methods (Study Cohort; Module 4): Continuous count outcome with right-skewed epidemic surges; handled via Poisson objective, frozen phase stratification (Baseline/Ramp-up/Peak), and incidence-space/Poisson-scaled conformal calibration."],
    ["", "12b", "Describe any methods used to evaluate fairness or performance heterogeneity across subgroups.", "Methods (Modules 3 & 5); Table 3; Table S2: Disaggregated evaluation across all 8 municipalities (6 Köppen climate zones), Macro- vs. Micro-WAPE comparison, and epidemic phase stratification."],
    ["Methods: Output", "13", "Describe how the model outputs are intended to be used (e.g., risk groups, thresholds, decision rules).", "Discussion (Operational Implications): Actionable 7-day point forecasts and 95% U3 prediction intervals mapped to epidemic phases (Ramp-up vector control; Peak hospital surge planning)."],
    ["Open Science", "14a", "Give the source of funding and the role of the funders for the present study.", "Declarations (Funding): Placeholder included for final submission disclosure."],
    ["", "14b", "Declare any conflicts of interest and financial disclosures for all authors.", "Declarations (Conflict of Interest): All authors declare no competing financial or non-financial interests."],
    ["", "14c", "Indicate where the study protocol can be accessed, or state that a protocol was not prepared.", "Methods: Prespecified analytical plan (primary contrast M4 vs. M2/M3, locked 2022–2023 holdout) detailed in Methods; no separate external protocol registered."],
    ["", "14d", "Provide registration information for the study, including register name and registration number, or state that the study was not registered.", "Declarations: Retrospective observational surveillance study using public data; not registered in a clinical trials registry."],
    ["", "14e", "Provide details of the availability of the study data.", "Declarations (Data and Code Availability): Publicly available via DATASUS/SINAN, Copernicus CDS (ERA5/ERA5-Land), and IBGE."],
    ["", "14f", "Provide details of the availability of the analytical code.", "Declarations (Data and Code Availability): End-to-end deterministic Python scripts to be archived at GitHub/Zenodo upon acceptance."],
    ["PPI", "15", "State whether patients and the public were involved in the study design, conduct, reporting, or dissemination.", "Declarations (Ethics Approval): Secondary analysis of de-identified public health surveillance records; no direct patient or public involvement."],
    ["Results: Participants", "16", "Describe the flow of participants through the study, including the number of participants with and without the outcome, and summarize baseline characteristics.", "Methods (Study Cohort); Table 1; Figure 1–2: 2,188,237 raw SINAN records harmonized to 1,635,729 confirmed cases across 8 cities; city-level demographics, incidence, climate, and reporting delays summarized in Table 1."],
    ["Results: Performance", "17", "Report performance measures (with confidence intervals) for the prediction model overall and in relevant subgroups.", "Results (§3.1–3.4); Tables 2–4; Tables S2–S4; Figures 3–6: Complete overall, phase-stratified, city-level, LOCO-CV, and sensitivity metrics with block bootstrap 95% CIs and Holm-adjusted p-values."],
    ["Results: Updating", "18", "If applicable, report the results from any model updating (including the updated model and subsequent performance).", "Results (§3.1–3.3); Tables 2–4: Reports gains from rolling empirical-Bayes nowcasting (M3/M4), 1-year few-shot LOCO calibration (São Paulo: 17.41% to 15.35%), and 90-day rolling conformal calibration (U3 Peak coverage: 70.19% to 88.42%)."],
    ["Discussion", "19a", "Give an overall interpretation of the main results, including issues of fairness in the context of the objectives and previous studies.", "Discussion (Methodological Advances): Interprets trade-offs between plug-in nowcasting vs. delay-aware training, cross-city transferability, U3 vs. CQR under heavy-tailed counts, and DLNM vs. parsimonious meteorology."],
    ["", "19b", "Discuss any limitations of the study (e.g., non-representative sample, missing data, unmeasured confounders, overfitting).", "Discussion (Limitations): Addresses generalization beyond 8 major cities, remaining ~6.6% peak coverage gap (unmodeled DENV serotypes, immunity, mobility), non-stationary reporting delays, and ERA5 vs. real-time weather feeds."],
    ["", "19c", "Discuss the usability of the model in the context of current care (e.g., integration into clinical/public health workflows, required resources).", "Discussion (Operational Implications): Outlines a three-tier operational workflow for municipal health departments (delay audit/nowcasting retrofit, zero-shot cold-start + 1-year calibration, U3 surge-interval planning)."],
]

table = doc.add_table(rows=1 + len(rows), cols=4)
table.alignment = WD_TABLE_ALIGNMENT.CENTER
table.autofit = False

# Header Row
set_row_repeat_header(table.rows[0])
set_row_cant_split(table.rows[0])
for j, h_text in enumerate(headers):
    cell = table.rows[0].cells[j]
    cell.width = Inches(col_widths[j])
    set_cell_border(cell, top={"sz": 12}, bottom={"sz": 6})
    set_cell_margins(cell, top=42, bottom=42, left=30, right=30)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j == 1 else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.05
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(h_text)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(7.5)

# Data Rows
for i, r_data in enumerate(rows):
    row = table.rows[i + 1]
    set_row_cant_split(row)
    is_last = (i == len(rows) - 1)
    for j, val in enumerate(r_data):
        cell = row.cells[j]
        cell.width = Inches(col_widths[j])
        set_cell_border(
            cell,
            top={"sz": 2, "color": "E5E7EB"} if (i > 0 and r_data[0] != "") else None,
            bottom={"sz": 12} if is_last else None,
        )
        set_cell_margins(cell, top=26, bottom=26, left=30, right=30)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j == 1 else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(val)
        run.font.name = "Times New Roman"
        run.font.size = Pt(7.2)
        if j in (0, 1) and val != "":
            run.bold = True

p_note = doc.add_paragraph()
p_note.paragraph_format.space_before = Pt(3)
p_note.paragraph_format.space_after = Pt(10)
p_note.paragraph_format.line_spacing = 1.15
rn1 = p_note.add_run("Notes: ")
rn1.bold = True
rn1.italic = True
rn1.font.name = "Times New Roman"
rn1.font.size = Pt(7.8)
rn2 = p_note.add_run("Adapted from Collins et al. (BMJ 2024;385:e078378). Exact page and line numbers can be updated upon final journal-formatted PDF compilation.")
rn2.font.name = "Times New Roman"
rn2.font.size = Pt(7.8)

doc.save(docx_path)
print(f"\nDone! Table S5 (TRIPOD+AI Checklist) appended to:\n  {docx_path.resolve()}")
