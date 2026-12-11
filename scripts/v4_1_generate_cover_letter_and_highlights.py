from datetime import date
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

out_dir = Path("Submission_Package_Dengue_Brazil_V4.0/05_Code_and_Submission_Docs")
out_dir.mkdir(parents=True, exist_ok=True)

def init_doc():
    d = Document()
    sec = d.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11.0)
    sec.top_margin = Inches(1.0)
    sec.bottom_margin = Inches(1.0)
    sec.left_margin = Inches(1.0)
    sec.right_margin = Inches(1.0)
    normal = d.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(6)
    return d

# =========================================================
# 1. Generate Cover_Letter.docx (V4.1 Restrained Academic Tone)
# =========================================================
doc_cl = init_doc()

p_date = doc_cl.add_paragraph(date.today().strftime("%B %d, %Y"))
p_date.paragraph_format.space_after = Pt(12)

p_to = doc_cl.add_paragraph(
    "Editor-in-Chief\n"
    "[Insert Target Journal Name, e.g., Artificial Intelligence in Medicine / PLOS Neglected Tropical Diseases]\n"
)
p_to.paragraph_format.space_after = Pt(10)

doc_cl.add_paragraph("Dear Editor-in-Chief,")

def add_cl_para(text, bold_prefix=None):
    p = doc_cl.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_after = Pt(7)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
    p.add_run(text)

add_cl_para(
    'We are pleased to submit our original research manuscript entitled "Short-Term Dengue Forecasting Under Real-World Surveillance Constraints: Reporting-Delay Awareness, Cross-City Generalization, and Uncertainty Calibration" for consideration as a research article in [Insert Target Journal Name].'
)

add_cl_para(
    "While machine learning models routinely achieve high accuracy on finalized retrospective dengue datasets, operational municipal deployment is constrained by three coupled challenges: right truncation from multi-day reporting delays, spatial heterogeneity when transferring models to held-out municipalities, and severe prediction-interval undercoverage during overdispersed epidemic surges. Using 14 years of harmonized SINAN surveillance data (1,635,729 confirmed cases across eight Brazilian municipalities spanning six Köppen climate zones; 2010–2023), aligned with ERA5-Land/ERA5 meteorology and IBGE population offsets, we developed and evaluated an availability-aware operational forecasting framework within a global panel Poisson XGBoost architecture."
)

add_cl_para(
    "Our study makes four primary methodological and applied contributions:"
)

bullets = [
    ("1. Reporting-delay robustness: ",
     "Through pseudo-prospective reporting-delay replay, we show that naive deployment of settled-data models degrades 7-day Micro-WAPE to 67.72% (worse than raw real-time persistence at 53.37%). Delay-aware training (M2) reduces Micro-WAPE to 24.14%, while nowcast-adjusted persistence achieves 25.33% (p = 0.444 vs. M2), underscoring that delay correction is the primary driver of near-term point accuracy."),
    ("2. Spatial transfer under real-time constraints: ",
     "In 8-fold leave-one-city-out cross-validation (LOCO-CV) under right-truncated surveillance, appending 1 year of local training data (E6) significantly reduces pooled zero-shot transfer error from 26.87% to 25.49% (p_holm = 0.030), with no statistically significant difference detected relative to the 12-year in-domain benchmark (p_holm = 0.168), while revealing important city-level heterogeneity in adaptation benefits."),
    ("3. Maturity-aware overdispersion-scaled conformal calibration: ",
     "Under a 35-day operational label-availability embargo (28-day reporting-window assumption), negative-binomial-inspired adaptive residual scaling (U7) improves real-time epidemic-peak coverage from 74.10% to 92.19% (Winkler_95: 811.18 to 492.31), achieves 89.58% peak coverage under true zero-shot source-city cold-start calibration (E5-NB-Global; Winkler_95: 459.92), and reaches 93.63% under online local calibration (E5-NB-Local)."),
    ("4. Decision-oriented early-warning evaluation and meteorological ablation: ",
     "Evaluated against frozen city-specific Q90 thresholds (11 outbreak waves), upper-bound preparedness alerts (E3-NB: 11/11 waves detected in-cohort, 12.0-day median lead time) complement point-forecast surge alerts (M2: 79.27% precision, 3.22% false alarm rate). Additionally, multi-horizon ablations confirm no statistically significant out-of-sample gains from meteorological features at Week 1 or Week 2, despite higher Week 2 TreeSHAP attribution."),
]

for bp, bt in bullets:
    p = doc_cl.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.25)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(5)
    rb = p.add_run(bp)
    rb.bold = True
    p.add_run(bt)

add_cl_para(
    "This manuscript is original, has not been published previously, and is not under consideration for publication elsewhere. All authors have approved the manuscript and agree with its submission. The study used exclusively de-identified, publicly available surveillance and meteorological datasets, follows the TRIPOD+AI reporting guideline, and all deterministic analysis scripts will be made publicly available upon publication. The authors declare no competing financial or non-financial interests."
)

add_cl_para("Thank you for your time and consideration. We look forward to your editorial feedback.")

p_sign = doc_cl.add_paragraph(
    "Sincerely,\n\n"
    "[Corresponding Author Name]\n"
    "[Department / Institution]\n"
    "[City, Country]\n"
    "Email: [Insert Email Address]"
)
p_sign.paragraph_format.space_before = Pt(8)

cl_path = out_dir / "Cover_Letter.docx"
doc_cl.save(cl_path)

# =========================================================
# 2. Generate Highlights.docx (<= 85 characters per bullet)
# =========================================================
doc_hl = init_doc()

p_h = doc_hl.add_paragraph()
rh = p_h.add_run("Highlights")
rh.bold = True
rh.font.size = Pt(13)
p_h.paragraph_format.space_after = Pt(10)

highlights = [
    "Delay-aware training cuts real-time dengue forecast WAPE from 67.7% to 24.1%.",
    "One-year local retraining reduces real-time cross-city transfer error (p = 0.030).",
    "Overdispersion-scaled conformal intervals lift real-time peak coverage to 92.2%.",
    "Source-city cold-start calibration reaches 89.6% peak coverage in held-out cities.",
    "Two-tier alerts balance 12-day warning lead time against a 3.2% false alarm rate.",
]

print("=== Highlights Character Count Check (Elsevier Limit <= 85 chars) ===")
for idx, h in enumerate(highlights, 1):
    assert len(h) <= 85, f"Highlight {idx} exceeds 85 chars ({len(h)}): {h}"
    print(f"  [{len(h):2d}/85] {h}")
    p = doc_hl.add_paragraph(style="List Bullet")
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_after = Pt(6)
    p.add_run(h)

hl_path = out_dir / "Highlights.docx"
doc_hl.save(hl_path)

print(f"\nDone! Files saved to:\n  {cl_path.resolve()}\n  {hl_path.resolve()}")
