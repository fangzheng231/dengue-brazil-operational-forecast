from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

doc = Document()

# =========================================================
# 1. 页面设置：A4、2.54cm 页边距、页脚居中页码
# =========================================================
section = doc.sections[0]
section.page_width = Inches(8.27)
section.page_height = Inches(11.69)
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

def set_font(style_or_run, cn_font="宋体", en_font="Times New Roman", size_pt=10.5, bold=False):
    font = style_or_run.font
    font.name = en_font
    font.size = Pt(size_pt)
    font.bold = bold
    font.color.rgb = RGBColor(0, 0, 0)
    rPr = style_or_run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), cn_font)
    rFonts.set(qn("w:ascii"), en_font)
    rFonts.set(qn("w:hAnsi"), en_font)

normal = doc.styles["Normal"]
set_font(normal, cn_font="宋体", en_font="Times New Roman", size_pt=10.5)
normal.paragraph_format.line_spacing = 1.4
normal.paragraph_format.space_after = Pt(5)

for lvl, sz in [(1, 13.0), (2, 11.0)]:
    st = doc.styles[f"Heading {lvl}"]
    set_font(st, cn_font="黑体", en_font="Times New Roman", size_pt=sz, bold=True)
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

def set_cell_margins(cell, top=36, bottom=36, left=32, right=32):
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
    set_font(r1, cn_font="黑体", size_pt=9.5, bold=True)
    r2 = p_cap.add_run(title_text)
    set_font(r2, cn_font="黑体", size_pt=9.5, bold=False)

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
        set_font(run, cn_font="黑体", size_pt=font_sz, bold=True)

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
            set_font(run, cn_font="黑体", size_pt=font_sz, bold=True)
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
            set_font(run, cn_font="宋体", size_pt=font_sz, bold=is_bold)

    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_before = Pt(3)
    p_note.paragraph_format.space_after = Pt(12)
    p_note.paragraph_format.line_spacing = 1.15
    rn1 = p_note.add_run("注：")
    set_font(rn1, cn_font="黑体", size_pt=8.0, bold=True)
    rn2 = p_note.add_run(note_text)
    set_font(rn2, cn_font="宋体", size_pt=8.0)

# =========================================================
# 2. 封面标题
# =========================================================
p_t1 = doc.add_paragraph()
p_t1.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_t1.paragraph_format.space_after = Pt(4)
rt1 = p_t1.add_run("补充材料（Supplementary Materials）")
set_font(rt1, cn_font="黑体", size_pt=15, bold=True)

p_t2 = doc.add_paragraph()
p_t2.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_t2.paragraph_format.space_after = Pt(14)
rt2 = p_t2.add_run("面向真实监测场景的报告延迟感知、多尺度气象融合与跨城市登革热预测框架：巴西14年多城市纵向研究")
set_font(rt2, cn_font="宋体", size_pt=11, bold=False)

# =========================================================
# 3. 补充表格（表 S1 – 表 S4）
# =========================================================
doc.add_heading("一、补充表格（Supplementary Tables）", level=1)

# 表 S1：五折滚动交叉验证划分
add_three_line_table(
    "附表S1 ",
    "2017—2021年五折扩展滚动时间原点交叉验证与2022—2023年独立测试集划分方案",
    ["验证折 / 划分", "训练集时间范围", "验证 / 测试期", "主要用途"],
    [
        ["第1折（Fold 1）", "2010—2016年", "2017年", "超参数寻优与共形残差校准池"],
        ["第2折（Fold 2）", "2010—2017年", "2018年", "超参数寻优与共形残差校准池"],
        ["第3折（Fold 3）", "2010—2018年", "2019年", "超参数寻优与共形残差校准池"],
        ["第4折（Fold 4）", "2010—2019年", "2020年（COVID-19低谷）", "超参数寻优与共形残差校准池"],
        ["第5折（Fold 5）", "2010—2020年", "2021年（COVID-19低谷）", "超参数寻优与共形残差校准池"],
        ["最终独立测试集", "2010—2021年", "2022—2023年（严格锁定）", "独立前瞻性泛化评估（5,784城市日）"],
    ],
    "各折训练窗口严格按时间顺序向前扩展，验证期与测试期的未来观测均未参与特征缩放、分期阈值估计或模型拟合。",
    bold_rows=[5], col_widths=[1.4, 1.2, 1.6, 2.1], font_sz=8.0
)

# 表 S2：各城冻结阈值与分城市表现
add_three_line_table(
    "附表S2 ",
    "各城市2010—2020年冻结流行分期阈值及2022—2023年测试集分城市预测表现（每城723天）",
    ["城市（气候）", "Q75(ma7)", "Q90(ma7)", "基线WAPE", "XGB-A WAPE", "XGB-B WAPE", "XGB-B MAE", "朴素部署WAPE", "延迟感知WAPE"],
    [
        ["圣保罗 (Cfa)",       "15.86", "85.43",  "22.05%", "15.82%", "13.23%", "33.10",  "60.39%", "20.25%"],
        ["巴西利亚 (Aw)",      "30.54", "96.46",  "15.26%", "13.09%", "13.35%", "101.12", "71.62%", "23.50%"],
        ["戈亚尼亚 (Aw)",      "48.96", "94.30",  "12.99%", "13.28%", "13.58%", "84.61",  "75.04%", "28.18%"],
        ["里约热内卢 (Aw)",    "22.29", "90.17",  "16.46%", "13.85%", "13.69%", "33.94",  "54.69%", "18.16%"],
        ["福塔莱萨 (As)",      "38.14", "101.30", "19.75%", "15.82%", "15.96%", "33.97",  "62.55%", "20.88%"],
        ["贝洛奥里藏特 (Cwa)", "17.00", "286.31", "23.46%", "17.49%", "16.72%", "23.61",  "63.19%", "27.51%"],
        ["累西腓 (Am)",        "15.43", "53.87",  "28.99%", "28.60%", "28.84%", "7.48",   "55.56%", "36.62%"],
        ["马瑙斯 (Af)",        "6.43",  "23.14",  "36.32%", "35.23%", "35.60%", "6.40",   "46.46%", "41.45%"],
        ["8城宏平均 (Macro)",  "—",     "—",      "21.91%", "19.15%", "18.87%", "40.53",  "61.19%", "27.07%"],
    ],
    "Q75与Q90为2010—2020年各城7日移动平均日病例数的第75与90百分位数；朴素部署与延迟感知列为右截断报迟条件下的全局XGBoost Model B表现。",
    bold_rows=[8], col_widths=[1.22, 0.56, 0.58, 0.62, 0.64, 0.64, 0.60, 0.72, 0.72], font_sz=7.2
)

# 表 S3：敏感性分析
add_three_line_table(
    "附表S3 ",
    "实验室确诊病例口径（CRITERIO = 1）与高峰期阈值下调（Q85 vs. Q90）敏感性分析结果（2022—2023年测试集）",
    ["敏感性分析与模型", "总体MAE", "总体WAPE", "爬坡期WAPE", "高峰期WAPE", "DM检验（B vs A，P值）"],
    [
        ["敏感性2a：仅限实验室确诊病例（CRITERIO = 1）"],
        ["实验室确诊持续性基线（7日累计）", "30.78", "18.98%", "19.00%", "16.93%", "—"],
        ["实验室确诊XGBoost — Model A",     "28.18", "17.38%", "14.58%", "17.00%", "—"],
        ["实验室确诊XGBoost — Model B",     "27.40", "16.90%", "14.36%", "16.24%", "总0.239 / 爬坡0.461 / 高峰0.110"],
        ["敏感性2b：替代高峰阈值（Q85：爬坡期n=284，高峰期n=1,096）"],
        ["Q85 持续性基线（7日累计）",       "—",     "—",      "20.22%", "15.02%", "—"],
        ["Q85 全局XGBoost — Model A",       "—",     "—",      "14.50%", "13.05%", "—"],
        ["Q85 全局XGBoost — Model B",       "—",     "—",      "14.22%", "12.69%", "爬坡0.437 / 高峰0.635"],
    ],
    "敏感性2a将内生特征与7天预测目标均限定为实验室确诊病例；敏感性2b将2010—2020年冻结的城市高峰阈值由Q90下调至Q85。",
    bold_rows=[3, 7], subheader_rows=[0, 4], col_widths=[2.00, 0.62, 0.70, 0.75, 0.70, 1.53], font_sz=7.5
)

# 表 S4：Block Bootstrap 与 Holm 多重检验校正完整结果
add_three_line_table(
    "附表S4 ",
    "城市分层14天块自助法（Block Bootstrap，B = 1,000）与Holm–Bonferroni多重检验校正完整结果（2022—2023年测试集）",
    ["预设模型对比（MAE）", "MAE差值（后者−前者）", "95% CI 下限", "95% CI 上限", "原始 P 值", "Holm 校正 P 值"],
    [
        ["M3（贝叶斯Nowcast） vs. M1（朴素部署）",       "−101.80", "−127.03", "−78.99", "0.001", "0.005"],
        ["M4（Nowcast+延迟感知） vs. M3（贝叶斯Nowcast）","−22.18",  "−28.04",  "−16.38", "0.001", "0.005"],
        ["M4（Nowcast+延迟感知） vs. M2（原延迟感知）",   "+0.06",   "−2.77",   "+3.26",  "0.968", "0.968"],
        ["LOCO零样本迁移 vs. 7天持续性基线",              "−3.24",   "−7.90",   "+1.18",  "0.144", "0.432"],
        ["W4（DLNM全气象） vs. W0（无气象基线）",         "−0.58",   "−1.69",   "+0.52",  "0.316", "0.632"],
    ],
    "MAE差值为负表示后者（升级模型）误差更低；自助法按城市分层切分14天不重叠时间块，重采样1,000次以充分保留序列自相关性。",
    bold_rows=[0, 1], col_widths=[2.25, 0.95, 0.80, 0.80, 0.72, 0.78], font_sz=7.5
)

doc.add_page_break()

# =========================================================
# 4. 补充附图（图 S1 – 图 S2）
# =========================================================
doc.add_heading("二、补充附图（Supplementary Figures）", level=1)

v1_fig_dir = Path(r"C:\Users\Adrien\dengue_br_forecast\outputs\figures")

supp_figs = [
    (
        "附图S1 ",
        "2022—2023年独立测试集上t+1至t+7逐日提前期误差衰减曲线与代表城市7天预测轨迹。（A）总体WAPE随逐日提前期（t+1至t+7）的变化，比较7天持续性基线、全局XGBoost Model A与Model B；（B）爬坡期（n = 411）与高峰期（n = 691）逐日提前期WAPE对比；（C、D）测试集病例量最高的两座城市7天累计观测病例、全局XGBoost Model B点预测及原V1静态95%共形预测区间轨迹。",
        v1_fig_dir / "Figure3_horizon_and_trajectory.png",
        6.2
    ),
    (
        "附图S2 ",
        "敏感性分析与V1右截断基线验证（2022—2023年测试集）。（A、B）V1双轨右截断报迟总体/分阶段WAPE对比及2022年代表性暴发波段轨迹；（C）敏感性2a：仅限实验室确诊病例（CRITERIO = 1）口径下的模型WAPE对比；（D）敏感性2b：将城市高峰期阈值由Q90下调至Q85后的爬坡期与高峰期WAPE对比。",
        v1_fig_dir / "Figure5_right_truncation_and_sensitivity.png",
        6.2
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
        r_miss = p_img.add_run(f"[未找到图片文件：{f_path}，请手动插入]")
        set_font(r_miss, cn_font="黑体", size_pt=9.5, bold=True)

    p_leg = doc.add_paragraph()
    p_leg.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_leg.paragraph_format.line_spacing = 1.3
    p_leg.paragraph_format.space_after = Pt(14)
    r1 = p_leg.add_run(f_prefix)
    set_font(r1, cn_font="黑体", size_pt=9.5, bold=True)
    r2 = p_leg.add_run(f_legend)
    set_font(r2, cn_font="宋体", size_pt=9.5)

out_path = Path("outputs/reports/Supplementary_Materials_Dengue_Brazil_V2_ZH.docx")
doc.save(out_path)
print(f"\n完成！V2 中文补充材料已生成：\n  {out_path.resolve()}")
