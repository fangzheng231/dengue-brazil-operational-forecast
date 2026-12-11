from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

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

def set_cell_margins(cell, top=36, bottom=36, left=30, right=30):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)

def add_three_line_table(title_prefix, title_text, headers, rows, note_text,
                         bold_rows=None, subheader_rows=None, col_widths=None, font_sz=7.5):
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
        set_cell_margins(cell, top=44, bottom=44, left=26, right=26)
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
            set_cell_margins(merged, top=32, bottom=22, left=26, right=26)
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
            set_cell_margins(cell, top=28, bottom=28, left=26, right=26)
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
rt1 = p_t1.add_run("Supplementary Materials")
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
# 3. Supplementary Tables (Table S1 – Table S4)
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
    bold_rows=[5], col_widths=[1.4, 1.2, 1.5, 2.4], font_sz=8.0
)

# Table S2
add_three_line_table(
    "Table S2. ",
    "City-specific frozen epidemic staging thresholds (2010–2020) and disaggregated city-level forecasting performance on the 2022–2023 holdout set (723 days per city).",
    ["City (Climate)", "Q75 (ma7)", "Q90 (ma7)", "Persist WAPE", "XGB-A WAPE", "XGB-B WAPE", "XGB-B MAE", "Naive WAPE", "Delay-Aware WAPE"],
    [
        ["São Paulo (Cfa)",      "15.86", "85.43",  "22.05%", "15.82%", "13.23%", "33.10",  "60.39%", "20.25%"],
        ["Brasília (Aw)",        "30.54", "96.46",  "15.26%", "13.09%", "13.35%", "101.12", "71.62%", "23.50%"],
        ["Goiânia (Aw)",         "48.96", "94.30",  "12.99%", "13.28%", "13.58%", "84.61",  "75.04%", "28.18%"],
        ["Rio de Janeiro (Aw)",  "22.29", "90.17",  "16.46%", "13.85%", "13.69%", "33.94",  "54.69%", "18.16%"],
        ["Fortaleza (As)",       "38.14", "101.30", "19.75%", "15.82%", "15.96%", "33.97",  "62.55%", "20.88%"],
        ["Belo Horizonte (Cwa)", "17.00", "286.31", "23.46%", "17.49%", "16.72%", "23.61",  "63.19%", "27.51%"],
        ["Recife (Am)",          "15.43", "53.87",  "28.99%", "28.60%", "28.84%", "7.48",   "55.56%", "36.62%"],
        ["Manaus (Af)",          "6.43",  "23.14",  "36.32%", "35.23%", "35.60%", "6.40",   "46.46%", "41.45%"],
        ["Macro-Average (8 Cities)", "—", "—",      "21.91%", "19.15%", "18.87%", "40.53",  "61.19%", "27.07%"],
    ],
    "Q75 and Q90 denote city-specific 75th and 90th percentiles of 7-day moving-average daily cases frozen on 2010–2020. Naive and Delay-Aware columns report Global XGBoost Model B under right-truncated reporting delays.",
    bold_rows=[8], col_widths=[1.30, 0.56, 0.58, 0.65, 0.65, 0.65, 0.62, 0.68, 0.81], font_sz=7.2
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
    bold_rows=[3, 7], subheader_rows=[0, 4], col_widths=[2.05, 0.65, 0.72, 0.78, 0.70, 1.60], font_sz=7.5
)

# Table S4
add_three_line_table(
    "Table S4. ",
    "City-stratified 14-day block bootstrap (B = 1,000) and Holm–Bonferroni multiple-testing correction results on the 2022–2023 holdout set.",
    ["Prespecified Model Comparison (MAE)", "MAE Diff (M2 − M1)", "95% CI Lower", "95% CI Upper", "Raw p-Value", "Holm p-Value"],
    [
        ["M3 (Bayes Nowcast) vs. M1 (Naive Deploy)",       "−101.80", "−127.03", "−78.99", "0.001", "0.005"],
        ["M4 (Nowcast + Delay-Aware) vs. M3 (Nowcast)",    "−22.18",  "−28.04",  "−16.38", "0.001", "0.005"],
        ["M4 (Nowcast + Delay-Aware) vs. M2 (Delay-Aware)","+0.06",   "−2.77",   "+3.26",  "0.968", "0.968"],
        ["LOCO Zero-Shot vs. 7-Day Persistence",           "−3.24",   "−7.90",   "+1.18",  "0.144", "0.432"],
        ["W4 (Full DLNM) vs. W0 (No Weather)",             "−0.58",   "−1.69",   "+0.52",  "0.316", "0.632"],
    ],
    "Negative MAE difference indicates lower error for the upgraded model (M2). Non-overlapping 14-day blocks were resampled within each municipality (B = 1,000) to preserve temporal autocorrelation.",
    bold_rows=[0, 1], col_widths=[2.35, 0.95, 0.80, 0.80, 0.80, 0.80], font_sz=7.5
)

doc.add_page_break()

# =========================================================
# 4. Supplementary Figures (Figure S1 – Figure S2)
# =========================================================
doc.add_heading("Supplementary Figures", level=1)

v1_fig_dir = Path(r"C:\Users\Adrien\dengue_br_forecast\outputs\figures")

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

out_path = Path("outputs/reports/Supplementary_Materials_Dengue_Brazil_V2_EN.docx")
doc.save(out_path)
print(f"\nDone! V2 English Supplementary Materials saved to:\n  {out_path.resolve()}")
