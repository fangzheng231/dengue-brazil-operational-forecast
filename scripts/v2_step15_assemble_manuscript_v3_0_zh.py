from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

in_dir   = Path("data/interim")
rep_dir  = Path("outputs/reports")
fig_dir  = Path("outputs/figures")
rep_dir.mkdir(parents=True, exist_ok=True)
v1_fig_dir = Path(r"C:\Users\Adrien\dengue_br_forecast\outputs\figures")

mat_df = pd.read_csv(rep_dir / "v3_maturity_sensitivity.csv") if (rep_dir / "v3_maturity_sensitivity.csv").exists() else None
pair_df = pd.read_csv(rep_dir / "v3_paired_bootstrap_holm.csv") if (rep_dir / "v3_paired_bootstrap_holm.csv").exists() else None

def get_mat(lbl, fallback):
    if mat_df is not None and (mat_df["Maturity_Embargo"] == lbl).any():
        return mat_df.loc[mat_df["Maturity_Embargo"] == lbl].iloc[0]
    return fallback

m_7d  = get_mat("7d",  {"All_Cov(%)": 92.58, "Peak_Cov(%)": 86.98, "Mean_Width": 194.07, "Median_Width": 89.71, "Winkler_95": 347.15})
m_35d = get_mat("35d", {"All_Cov(%)": 91.80, "Peak_Cov(%)": 80.32, "Mean_Width": 179.99, "Median_Width": 94.69, "Winkler_95": 388.74})
m_42d = get_mat("42d", {"All_Cov(%)": 91.77, "Peak_Cov(%)": 79.88, "Mean_Width": 179.35, "Median_Width": 94.69, "Winkler_95": 391.47})
m_60d = get_mat("60d", {"All_Cov(%)": 91.75, "Peak_Cov(%)": 79.74, "Mean_Width": 178.93, "Median_Width": 94.69, "Winkler_95": 393.19})

def get_pair_cn(substr, fallback):
    if pair_df is not None and pair_df["Pair"].str.contains(substr, regex=False).any():
        r = pair_df.loc[pair_df["Pair"].str.contains(substr, regex=False)].iloc[0]
        ph = f"，P_holm = {r['p_holm']:.3f}" if pd.notna(r["p_holm"]) else ""
        return f"{r['Diff']:+.2f} 个百分点（95% CI {r['CI_Low']:+.2f} 至 {r['CI_High']:+.2f}{ph}）"
    return fallback

pk35_diff_cn = get_pair_cn("U3(35d) - U0", "+10.13 个百分点（95% CI +4.34 至 +16.12，P_holm = 0.003）")
zs_in_diff_cn = get_pair_cn("LOCO Zero-Shot - In-Domain", "+1.39 个百分点（95% CI +0.82 至 +2.01，P_holm = 0.003）")
fs_zs_diff_cn = get_pair_cn("LOCO Few-Shot(1yr) - Zero-Shot", "−0.08 个百分点（95% CI −0.45 至 +0.29，P_holm = 0.662）")
sp_fs_diff_cn = get_pair_cn("Sao Paulo Few-Shot(1yr)", "−2.06 个百分点（95% CI −4.18 至 −0.12）")

tail_gt28_cn = "超过 28 天的少数延迟尾部病例"
for candidate in [
    in_dir / "master_panel_8cities_2010_2023.parquet",
    Path(r"C:\Users\Adrien\dengue_br_forecast\data\interim\master_panel_8cities_2010_2023.parquet"),
]:
    if candidate.exists():
        tmp_p = pd.read_parquet(candidate)
        if "cases_gt28d" in tmp_p.columns and "cases" in tmp_p.columns:
            pct = float(tmp_p["cases_gt28d"].sum() / (tmp_p["cases"].sum() + tmp_p["cases_gt28d"].sum()) * 100.0)
            tail_gt28_cn = f"延迟超过 28 天的尾部病例占比 {pct:.2f}%"
            break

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

def set_font(obj, cn_font="宋体", en_font="Times New Roman", size_pt=10.5, bold=False, italic=False):
    font = obj.font
    font.name = en_font
    font.size = Pt(size_pt)
    font.bold = bold
    font.italic = italic
    font.color.rgb = RGBColor(0, 0, 0)
    rPr = obj._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), cn_font)
    rFonts.set(qn("w:ascii"), en_font)
    rFonts.set(qn("w:hAnsi"), en_font)

normal = doc.styles["Normal"]
set_font(normal, cn_font="宋体", en_font="Times New Roman", size_pt=10.5)
normal.paragraph_format.line_spacing = 1.45
normal.paragraph_format.space_after = Pt(6)

for lvl, sz in [(1, 13.5), (2, 11.5), (3, 10.5)]:
    st = doc.styles[f"Heading {lvl}"]
    set_font(st, cn_font="黑体", en_font="Times New Roman", size_pt=sz, bold=True)
    st.paragraph_format.space_before = Pt(12 if lvl == 1 else 8)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.keep_with_next = True

def add_body(text, bold_prefix=None, indent=0.28):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.45
    p.paragraph_format.space_after = Pt(6)
    if indent:
        p.paragraph_format.first_line_indent = Inches(indent)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        set_font(rb, cn_font="黑体", en_font="Times New Roman", size_pt=10.5, bold=True)
    r = p.add_run(text)
    set_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=10.5)
    return p

def add_equation(eq_text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(eq_text)
    set_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=10.0, italic=True)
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

def set_cell_margins(cell, top=34, bottom=34, left=26, right=26):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)

def add_three_line_table(title_prefix, title_text, headers, rows, note_text,
                         bold_rows=None, subheader_rows=None, col_widths=None, font_sz=7.2):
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
        set_cell_margins(cell, top=42, bottom=42, left=22, right=22)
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
            set_cell_margins(merged, top=30, bottom=20, left=22, right=22)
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
                top={"sz": 6} if (is_bold and is_last) else None,
                bottom={"sz": 12} if is_last else None,
            )
            set_cell_margins(cell, top=26, bottom=26, left=22, right=22)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(val))
            set_font(run, cn_font="宋体", size_pt=font_sz, bold=is_bold)

    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_before = Pt(3)
    p_note.paragraph_format.space_after = Pt(10)
    p_note.paragraph_format.line_spacing = 1.15
    rn1 = p_note.add_run("注：")
    set_font(rn1, cn_font="黑体", size_pt=8.0, bold=True)
    rn2 = p_note.add_run(note_text)
    set_font(rn2, cn_font="宋体", size_pt=8.0)

# =========================================================
# 2. 题名与结构化摘要（V3.0 修订版）
# =========================================================
p_title = doc.add_paragraph()
p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_title.paragraph_format.line_spacing = 1.3
p_title.paragraph_format.space_after = Pt(8)
rt = p_title.add_run(
    "面向真实监测场景的报告延迟感知、多尺度气象融合与跨城市登革热预测框架：\n巴西14年多城市纵向研究（V3.0）"
)
set_font(rt, cn_font="黑体", size_pt=14.5, bold=True)

doc.add_heading("摘要", level=1)
add_body(
    "准确的市级逐日登革热预测对媒介控制和医疗资源调配至关重要，但监测报告延迟（右截断）导致的严重低估、跨未见城市泛化能力未经充分验证以及流行高峰期预测区间覆盖不足，制约着模型在真实业务中的落地。",
    bold_prefix="背景：", indent=0
)
add_body(
    "在人口对数偏移全局面板泊松 XGBoost 框架下，构建并验证融合滚动经验贝叶斯现报（Nowcasting）、多尺度与分布滞后非线性模型（DLNM）气象消融、留一城市交叉验证（LOCO-CV）以及标签成熟期感知滚动共形校准的五模块预测框架。",
    bold_prefix="目的：", indent=0
)
add_body(
    "整合巴西 8 个主要城市（覆盖 6 种柯本气候类型）2010—2023 年 1,635,729 例确诊登革热病例（40,904 城市日），对齐 ERA5-Land/ERA5 气象再分析与 IBGE 人口数据。以 2010—2021 年为开发/验证期，2022—2023 年为严格锁定的独立测试集（5,784 城市日），开展五项评估：（1）滚动经验贝叶斯现报与五轨延迟基准（M0–M4）；（2）1–28 天 DLNM 交叉基气象消融（W0–W5）；（3）8 折 LOCO-CV 零样本与 1 年少样本迁移；（4）五种 95% 预测区间方法（U0–U4），以 35 天真实标签成熟期隔离（7 天预测窗 + 28 天报迟成熟期）为主口径，并补充 7、42、60 天成熟期及 30–120 天窗口敏感性分析；（5）配对城市分层 14 天块自助法（B = 1,000）95% 置信区间（CI）与 Holm–Bonferroni 多重检验校正。",
    bold_prefix="方法：", indent=0
)
add_body(
    f"在 2022—2023 年独立测试集上：（1）滚动贝叶斯现报将过去 7 天病例重构 WAPE 从 52.99% 降至 17.09%。将现报结果直接接入已训练结算模型（M3）可将朴素部署（M1）的 WAPE 从 67.72%（95% CI 65.01%–70.10%）降至 31.95%（29.85%–34.18%；MAE 差值 −101.80 例，P_holm = 0.005）并基本消除系统性低估（偏差 −1.18 例）；端到端延迟感知训练（M2：24.14%，22.14%–26.02%；M4：24.16%，22.34%–25.85%）进一步显著优于 M3（P_holm = 0.005），而 M4 与 M2 表现基本一致（P_holm = 0.968）。（2）8 折 LOCO-CV 零样本迁移的汇总 Micro-WAPE 为 15.64%（14.68%–16.59%），对比 In-Domain 基准（14.24%，13.50%–15.03%）的配对差值为 {zs_in_diff_cn}；城市间迁移存在明显异质性，8 城中有 5 城迁移损耗无统计显著性，而马瑙斯（+3.47%）、戈亚尼亚（+2.40%）与气候独特的圣保罗（+4.19%）存在显著迁移损耗，1 年少样本重训使圣保罗 WAPE 下降 {sp_fs_diff_cn}。零样本 Macro-WAPE（20.29%，19.36%–21.46%）在数值上低于 7 天持续性基线（21.91%），但未达统计显著（P_holm = 0.432）。（3）在 35 天标签成熟期隔离下，90 天滚动泊松共形校准（U3）将高峰期覆盖率从静态分裂共形（U0）的 70.19%（64.95%–75.92%）提升至 {m_35d['Peak_Cov(%)']:.2f}%（74.89%–85.65%；配对差值 {pk35_diff_cn}），但仍低于名义 95% 水平，且 95% Winkler 评分差值（−29.13，95% CI −65.79 至 +3.89）不如 7 天结算标签隔离（高峰覆盖率 {m_7d['Peak_Cov(%)']:.2f}%，Winkler 差值 −70.71，−115.08 至 −30.18）确定。（4）高维 DLNM 交叉基（W4，WAPE 14.15%）未超越简洁的 14 维多尺度气象特征（W1，14.15%；W4 对比 W0 P_holm = 0.632）。",
    bold_prefix="结果：", indent=0
)
add_body(
    "延迟感知训练在应对实时监测报迟方面带来最强的精度提升，插件式贝叶斯现报则为存量模型提供了便捷改造路径；带可迁移静态先验的全局模型具备一定跨城泛化能力但存在城市异质性；严格因果的滚动共形校准能够改善高峰期区间覆盖表现，但在 35 天标签成熟期约束下区间评分改善幅度有所减弱且仍未达名义 95%。",
    bold_prefix="结论：", indent=0
)
add_body(
    "登革热；实时预测；贝叶斯现报；报告延迟；留一城市交叉验证；共形预测；分布滞后非线性模型；XGBoost；巴西。",
    bold_prefix="关键词：", indent=0
)

doc.add_page_break()

# =========================================================
# 3. 引言
# =========================================================
doc.add_heading("一、引言", level=1)
add_body(
    "登革热是全球增长最快的虫媒传染病之一，巴西长期承受高地方性流行与周期性城市暴发负担 [1, 2]。及时、准确的市级逐日预测对于精准灭蚊、发热门诊分流与住院床位调度至关重要 [2, 3]。尽管机器学习模型在回顾性监测基准上常表现优异 [3, 4]，但在常规市级预警业务中仍面临四方面方法学挑战。"
)
add_body(
    "第一，监测报告延迟（右截断）会导致实时预测严重低估 [9, 10]。在巴西法定传染病监测系统（SINAN）[22] 中，发病日期（DT_SIN_PRI）与上报日期（DT_NOTIFIC）之间存在数日至数周滞后，使近期逐日病例数在实时回放中极不完整。若将基于结算数据训练的模型直接接入右截断数据流，暴发上升期会出现剧烈低估；而两阶段插件式贝叶斯现报与端到端延迟感知训练之间的无泄漏对比仍需系统评估 [10, 11]。"
)
add_body(
    "第二，全局面板模型向未参与训练的新城市迁移的能力尚需严格检验。多城市联合训练有助于降低单城过拟合 [4, 5]，但依赖城市独热编码会使模型无法直接应用于新城市。需通过留一城市交叉验证（LOCO-CV）量化城市间迁移异质性，并评估少量本地历史数据能否修复气候差异显著城市的迁移损耗。"
)
add_body(
    "第三，流行高峰期的不确定性校准极易失效。登革热暴发期的高过度离散与状态跃迁会破坏标准分裂共形预测的可交换性假设 [14]，导致高峰期覆盖率偏低；而直接分位数回归与共形化分位数回归（CQR）在重尾计数分布下又可能生成过宽区间，削弱业务实用性 [19, 20]。更重要的是，对于未来 7 天累计病例且最长存在 28 天报迟的预测目标，历史残差至少需要 7 + 28 = 35 天才能在真实监测条件下成熟，滚动校准必须严格遵循这一成熟期边界。"
)
add_body(
    "第四，气温、湿度与降水对埃及伊蚊发育及病毒外潜伏期具有非线性滞后效应 [6, 7]。在梯度提升树框架中，高维分布滞后非线性模型（DLNM）样条交叉基 [21] 是否优于简洁的多尺度滞后窗口特征，需要通过消融实验客观验证。"
)
add_body(
    "遵循 TRIPOD+AI 报告规范 [12]，本研究基于巴西 8 个主要城市 2010—2023 年共 1,635,729 例确诊病例构建并验证了五模块预测框架：（1）滚动经验贝叶斯现报与五轨延迟基准（M0–M4）；（2）多尺度与 1–28 天 DLNM 气象特征表征及消融（W0–W5）；（3）8 折 LOCO-CV 零样本与 1 年少样本迁移；（4）五种 95% 区间校准方法（U0–U4），以 35 天标签成熟期隔离为主口径并补充 7、42、60 天成熟期及 30–120 天窗口敏感性分析；（5）配对城市分层 14 天块自助法与 Holm–Bonferroni 多重检验校正。"
)

# =========================================================
# 4. 方法（V3.0 补充完整公式、RH 推导、成熟期规则与尾部说明）
# =========================================================
doc.add_heading("二、方法", level=1)

doc.add_heading("2.1 研究队列、数据 harmonization 与时间切分", level=2)
add_body(
    "纳入巴西 8 个主要城市 2010 年 1 月 1 日至 2023 年 12 月 31 日逐日登革热监测数据（共 40,904 城市日）：马瑙斯（Af）、福塔莱萨（As）、累西腓（Am）、贝洛奥里藏特（Cwa）、里约热内卢（Aw）、圣保罗（Cfa）、戈亚尼亚（Aw）与巴西利亚（Aw），覆盖 4 个大区、6 种柯本气候类型及 30,214,846 常住人口（表 1；图 1）。从巴西卫生部 DATASUS/SINAN [22] 获取的 2,188,237 条原始记录中，按 2014 年诊断分类调整口径统一确诊病例（2010—2013 年：CLASSI_FIN 为 1、2、3、4；2014—2023 年：CLASSI_FIN 为 10、11、12），剔除废弃/未定论、日期越界及报告延迟为负的记录后，共获得 1,635,729 例确诊病例（其中 38.9% 为实验室确诊，CRITERIO = 1）。"
)
add_body(
    "逐日 2 米平均气温、最高气温、最低气温与 2 米露点温度来自 ECMWF ERA5-Land 再分析（空间分辨率 0.1°）[15]，相对湿度（RH，%）由 2 米气温（T）与露点温度（T_d）按 Magnus–Tetens 饱和水汽压公式计算：RH = 100 × exp(17.625 × T_d / (243.04 + T_d)) / exp(17.625 × T / (243.04 + T))；逐日总降水量来自 ERA5（0.25°）[16]；年度市级人口来自 IBGE。"
)
add_body(
    "数据划分为开发/验证期（2010—2021 年，含 2017—2021 年五折扩展滚动时间原点交叉验证；附表 S1）与严格锁定的独立测试集（2022—2023 年，共 5,784 城市日）。基于 2010—2020 年各城 7 日后向移动平均日病例数（cases_ma7）冻结流行分期阈值：高峰期（≥ Q90，测试集 691 城市日）、爬坡期（Q75 ≤ cases_ma7 < Q90 且 7 日增长率 > 15%，411 城市日）与基线期（4,682 城市日）。主预测目标为未来 7 天累计确诊病例（[t+1, t+7]）。核心预测器为带中心化人口对数偏移的全局面板泊松 XGBoost（count:poisson）[18]，偏移项通过 base_margin = log(Pop_i × r_train) 显式传入，其中 r_train = sum(y_train) / sum(Pop_i)。"
)

doc.add_heading("2.2 模块一：滚动经验贝叶斯现报与五轨延迟基准（M0–M4）", level=2)
add_body(
    "在每个预测起点 t，仅纳入上报日期 DT_NOTIFIC ≤ t 的 SINAN 个案记录，因果重构城市 i、发病日期 s = t − a、报告滞后 a ∈ {0, 1, ..., 28} 的右截断病例数 R_{i,s}^{(a)}。设 N_{i,s} 为发病日 s 在有限操作截断窗口 D_max = 28 天内最终上报的潜在确诊病例总数，给定城市 i、月份 m 的累积报告完整度曲线 F_{i,m}(a) = P(D ≤ a | D ≤ 28, i, m)，已观测病例服从二项似然："
)
add_equation("R_{i,s}^{(a)} | N_{i,s} ~ Binomial(N_{i,s}, F_{i,m}(a))")
add_body(
    "为杜绝未来信息泄漏，F_{i,m}(a) 在每月首日更新，且仅使用发病日落在 [t − 365 d, t − 29 d] 的历史病例（其 0–28 天上报周期在起点 t 已完整走完），并通过经验贝叶斯向 8 城汇总完整度曲线 F_pool,m(a) 收缩（先验权重 w_0 = 200）："
)
add_equation("F_{i,m}(a) = (n_{i,m} × F_hat_{i,m}(a) + w_0 × F_pool,m(a)) / (n_{i,m} + w_0)")
add_body(
    f"其中 n_{{i,m}} 为城市 i 在 [t − 365 d, t − 29 d] 内的历史病例数。由于本模型将完整度分母限定在 D_max = 28 天内，未对超过 28 天的延迟尾部（{tail_gt28_cn}）做生存分析右删失外推，因此后续在 42 天与 60 天成熟期敏感性分析中进一步检验了长尾影响。对潜在发病率参数 lambda_{{i,s}} 赋予共轭伽马先验 lambda_{{i,s}} ~ Gamma(alpha_0, beta_{{i,t}})，形状参数 alpha_0 = 1.5，速率参数 beta_{{i,t}} = alpha_0 / mu_{{i,t}}（mu_{{i,t}} 为城市 i 过去 14–28 天日均观测病例数）。由泊松—伽马—二项共轭性可得后验期望现报值："
)
add_equation("E[N_{i,s} | R_{i,s}^{(a)}] = R_{i,s}^{(a)} + (1 − F_{i,m}(a)) × (alpha_0 + R_{i,s}^{(a)}) / (beta_{i,t} + F_{i,m}(a))")
add_body(
    "95% 可信区间由未上报病例 U_{i,s} = N_{i,s} − R_{i,s}^{(a)} 对应的负二项预测分布求得，并提取 nowcast_mean、95% 可信上下界、实时完整度（0 d、3 d、7 d）及相对延迟不确定性。"
)
add_body(
    "在 2022—2023 年测试集上对比五条路径：M0（理想结算基准）、M1（朴素部署：结算数据训练、右截断数据测试）、M2（延迟感知 XGBoost：右截断数据训练与测试）、M3（贝叶斯现报 + 结算 XGBoost：不重训模型，直接输入现报特征）与 M4（贝叶斯现报 + 延迟感知 XGBoost：联合纳入原始右截断特征、现报特征、完整度与不确定性）。"
)

doc.add_heading("2.3 模块二：多尺度气象特征表征与消融（W0–W5）", level=2)
add_body(
    "为检验高维滞后样条表征在树模型中是否优于简洁窗口特征，仅在 2010—2021 年训练集上拟合二次 B 样条节点，构建 1–28 天因果 DLNM 交叉基矩阵（平均气温、相对湿度与 log1p 降水量）[21]，并对比六组配置：W0（无气象，Model A）、W1（1–7、8–14、15–28 天共 14 维多尺度窗口特征，Model B）、W2（DLNM 气温）、W3（DLNM 气温 + 湿度）、W4（DLNM 气温 + 湿度 + 降水）与 W5（W1 + W4 + 温湿/温雨交互项）。"
)

doc.add_heading("2.4 模块三：8 折留一城市交叉验证（LOCO-CV）", level=2)
add_body(
    "为评估向未见城市的迁移能力，剔除城市独热编码，改用任意城市均可获取的 6 项静态先验（纬度、经度、热带/稀树草原/亚热带气候指示变量及人口对数）。在 8 折 LOCO-CV 中，每折将 1 座城市完全排除出 2010—2021 训练集，并在 2022—2023 测试集上评估：（1）零样本迁移（Zero-Shot，不使用目标城病例）；（2）少样本重训（Few-Shot，将目标城 1 年 [2021] 训练数据并入 7 城训练集联合重训）；以及（3）8 城全量联合训练的 In-Domain 基准与 7 天持续性基线。"
)

doc.add_heading("2.5 模块四：不确定性校准与标签成熟期隔离（U0–U4）", level=2)
add_body(
    "针对高峰期覆盖率不足问题，对比五种 95% 预测区间方法：U0（泊松缩放分裂共形）、U1（发病率尺度 XGBoost 分位数回归，alpha = 0.025/0.50/0.975）、U2（发病率尺度共形化分位数回归 CQR）[19]、U3（90 天滚动窗口泊松缩放共形）与 U4（CQR 在线自适应共形推断 ACI，步长 gamma = 0.025）[20]。"
)
add_body(
    "由于 [t+1, t+7] 预测目标还面临最长 28 天上报延迟，历史预测残差至少需要 7 + 28 = 35 天才能在真实业务中成熟。因此，本研究将严格因果的 35 天标签成熟期隔离作为 U3 的主要业务口径，同时补充 7 天（理想结算标签）、42 天、60 天成熟期隔离以及 30、60、90、120 天滚动窗口长度敏感性分析，评价指标包括总体/爬坡期/高峰期覆盖率、平均与中位数区间宽度、95% Winkler 评分及加权区间评分（WIS）。"
)

doc.add_heading("2.6 模块五：综合统计验证", level=2)
add_body(
    "预设主要终点包括：M4 vs. M3、M3 vs. M1 与 M4 vs. M2 的 7 天累计 MAE 与 Micro-WAPE（模块一）；LOCO 零样本 vs. In-Domain 基准及少样本 vs. 零样本的逐城与汇总 WAPE 配对差值（模块三）；以及 U3（35 天成熟期）vs. U0 的高峰期覆盖率配对差值与 95% Winkler 评分差值（模块四）。除 Newey–West HAC Diebold–Mariano 检验（滞后阶数 6）[13] 外，均在同一城市分层 14 天不重叠块自助法重采样（B = 1,000）中计算配对/边际 95% CI 并实施 Holm–Bonferroni 多重检验校正。"
)

# =========================================================
# 5. 结果（V3.0 修订版）
# =========================================================
doc.add_heading("三、结果", level=1)

doc.add_heading("3.1 报告延迟现报与五轨基准（模块一）", level=2)
add_body(
    "2010—2023 年全队列报告延迟中位数为 3.0 天（IQR 1.0–6.0 天），第 0、3、7 天平均实时完整度分别为 12.1%、57.6% 与 84.6%（图 2）。在 2022—2023 年测试集上，滚动经验贝叶斯现报将过去 7 天病例重构 WAPE 从 52.99%（偏差 −150.0 例）降至 17.09%（偏差 +6.1 例）。"
)
add_body(
    "在 7 天预测基准中（表 2；图 3），M0（理想结算：14.24% Micro-WAPE，95% CI 13.49%–15.03%）与 M1（朴素部署：67.72%，95% CI 65.01%–70.10%；偏差 −191.88 例）复现了部署误差悬崖。不重训模型直接接入现报特征的 M3 将总体 WAPE 降至 31.95%（95% CI 29.85%–34.18%；MAE 差值 −101.80 例，95% CI −127.03 至 −78.99，P_holm = 0.005）并基本消除系统性低估（偏差 −1.18 例）。端到端延迟感知训练（M2：24.14%，95% CI 22.14%–26.02%；M4：24.16%，95% CI 22.34%–25.85%）进一步显著优于 M3（M4 vs. M3 MAE 差值 −22.18 例，95% CI −28.04 至 −16.38，P_holm = 0.005）；而 M4 与 M2 表现几乎一致（P_holm = 0.968），说明在已具备延迟感知能力的 XGBoost 基础上叠加独立现报特征并不带来额外点预测收益，M3 更适合作为既有结算模型的改造方案。"
)

doc.add_heading("3.2 跨城市泛化与城市间异质性（模块三）", level=2)
add_body(
    f"在 8 折 LOCO-CV 中（表 3；图 4），零样本迁移至未见城市的汇总 Micro-WAPE 为 15.64%（95% CI 14.68%–16.59%），对比 In-Domain 基准（14.24%，95% CI 13.50%–15.03%）的配对差值为 {zs_in_diff_cn}。逐城配对块自助法结果显示明显的城市异质性：福塔莱萨（+0.14%，95% CI −0.33% 至 +0.63%）、累西腓（+0.89%，−0.04% 至 +1.99%）、贝洛奥里藏特（−1.26%，−3.44% 至 +0.79%）、里约热内卢（+0.89%，−0.18% 至 +2.05%）与巴西利亚（+0.62%，−0.43% 至 +1.46%）共 5 座城市的零样本迁移差值 95% CI 均包含零；而马瑙斯（+3.47%）、戈亚尼亚（+2.40%）与气候独特的圣保罗（+4.19%）存在统计显著的迁移损耗。零样本 Macro-WAPE（20.29%，95% CI 19.36%–21.46%）在数值上低于 7 天持续性基线（21.91%），但未达统计显著（MAE 差值 −3.24 例，95% CI −7.90 至 +1.18，P_holm = 0.432）。并入 1 年（2021）本地数据重训（Few-Shot）的汇总变化为 {fs_zs_diff_cn}，但在圣保罗将 WAPE 从 17.41% 降至 15.35%（配对差值 {sp_fs_diff_cn}）。"
)

doc.add_heading("3.3 标签成熟期约束下的高峰期不确定性校准（模块四）", level=2)
add_body(
    "区间校准结果见表 4（Panel B）与图 5。静态泊松分裂共形（U0）总体覆盖率为 92.31%，但高峰期覆盖率仅为 70.19%（95% CI 64.95%–75.92%；平均宽度 139.67，中位数 98.88，Winkler_95 = 417.86，WIS = 20.47）。分位数回归（U1）、CQR（U2）与 ACI-CQR（U4）将高峰期覆盖率升至 94.36%–94.65%，但在重尾计数下均出现严重区间膨胀（平均宽度 889–920 例，中位数 531–555 例），Winkler_95 恶化至 952–955，WIS 升至 31.6。"
)
add_body(
    f"在主要口径 35 天标签成熟期隔离（7 天预测窗 + 28 天报迟成熟期）下，90 天滚动泊松共形校准（U3）将高峰期覆盖率提升至 {m_35d['Peak_Cov(%)']:.2f}%（95% CI 74.89%–85.65%；相对 U0 配对增益 {pk35_diff_cn}），总体覆盖率为 {m_35d['All_Cov(%)']:.2f}%，平均宽度 {m_35d['Mean_Width']:.2f}、中位数宽度 {m_35d['Median_Width']:.2f}（中位数窄于 U0）。但高峰期覆盖率仍低于名义 95% 目标，且 95% Winkler 评分差值（−29.13，95% CI −65.79 至 +3.89；Winkler_95 = {m_35d['Winkler_95']:.2f}）包含零，弱于理想 7 天结算标签隔离下的表现（高峰覆盖率 {m_7d['Peak_Cov(%)']:.2f}%，95% CI 82.18%–91.13%；Winkler_95 差值 −70.71，95% CI −115.08 至 −30.18）。将成熟期延长至 42 天（高峰 {m_42d['Peak_Cov(%)']:.2f}%，Winkler_95 {m_42d['Winkler_95']:.2f}）与 60 天（高峰 {m_60d['Peak_Cov(%)']:.2f}%，Winkler_95 {m_60d['Winkler_95']:.2f}）或调整 30–120 天滚动窗口（附表 S6）均呈现一致趋势。"
)

doc.add_heading("3.4 多尺度气象特征表征与消融（模块二）", level=2)
add_body(
    "气象消融结果显示（表 4，Panel A），完整 1–28 天 DLNM 交叉基特征（W4：14.15% Micro-WAPE，MAE 40.26，高峰 12.37%）并未超越简洁的 14 维多尺度特征 W1（MAE 40.28，WAPE 14.15%，高峰 12.37%）；叠加交互项的 W5 总体 WAPE 为 14.26%。W4 对比无气象模型 W0 的 7 天结算 MAE 差值为 −0.58 例（95% CI −1.69 至 +0.52，P_holm = 0.632），说明在 7 天结算预测中历史病例自相关仍占主导。尽管 TreeSHAP 归因显示气象特征占比从第 1 周的 4.04% 升至第 2 周的 7.07%（图 6），但这仅反映树模型预测贡献分布的变化，不等同于因果效应或 7 天预测精度的统计显著提升。"
)

# =========================================================
# 6. 讨论与结论（V3.0 修订版）
# =========================================================
doc.add_heading("四、讨论", level=1)

doc.add_heading("4.1 方法学发现与业务落地边界", level=2)
add_body(
    "本研究围绕真实部署痛点建立了可复现的验证框架。首先，M0–M4 对照明确了两条实用路径：插件式经验贝叶斯现报（M3）可在不重训既有模型的情况下消除报迟低估偏差（−1.18 例），适合存量系统快速改造；端到端延迟感知训练（M2/M4）则能抑制近端现报噪声传播，进一步将 WAPE 降低约 7.8 个百分点（P_holm = 0.005）。由于 M4 与 M2 性能等价（P_holm = 0.968），新建延迟感知树模型时无需额外叠加独立现报模块。"
)
add_body(
    "其次，8 折 LOCO-CV 表明仅靠静态地理与气候先验即可实现一定跨城迁移，但城市间异质性显著：8 城中有 5 城相对 In-Domain 基准的迁移差值无统计显著性，而气候特征独特的圣保罗（Cfa）及马瑙斯（Af）、戈亚尼亚（Aw）存在显著迁移损耗，1 年本地数据重训可使圣保罗误差明显回落。鉴于零样本 Macro-WAPE 相对 7 天持续性基线未达统计显著（P_holm = 0.432）且仅纳入 8 座大城市，更大范围多层级城市验证仍有必要。第三，引入 35 天标签成熟期隔离后可见，滚动泊松共形校准（U3）能显著提升高峰期覆盖率，但在 35 天成熟期约束下 Winkler 评分改善幅度减弱且仍未达名义 95% 覆盖。第四，在 XGBoost 中，14 维多尺度气象特征已足以捕获与高维 DLNM 样条相当的预测信息。"
)

doc.add_heading("4.2 研究局限", level=2)
add_body(
    "第一，现报模型将完整度估计截断在 D_max = 28 天内，未对超过 28 天的右删失尾部进行生存分析外推，极端长尾延迟在公共卫生冲击期仍可能带来轻微估计偏差。第二，即便在 35 天成熟期隔离下 U3 高峰期覆盖率升至 80.32%，仍低于名义 95%，这与登革热血清型更替（DENV-1 至 DENV-4）、人群免疫水平、人口流动及防蚊干预等未观测因素有关。第三，LOCO-CV 仅覆盖 8 个巴西大城市，向中小城镇或其他国家推广需进一步验证。第四，实际业务运行需接入近实时气象分析产品而非历史 ERA5 再分析。"
)

doc.add_heading("五、结论", level=1)
add_body(
    "在人口偏移全局面板泊松 XGBoost 框架中，延迟感知训练能显著缓解实时报迟导致的预测恶化，插件式贝叶斯现报则为既有系统提供了便捷改造方案；带可迁移静态先验的全局模型具有一定跨城迁移能力但存在城市异质性；严格因果的滚动共形校准能够改善高峰期覆盖表现，但在 35 天标签成熟期约束下区间评分改善尚不够充分且覆盖率仍低于名义 95%。"
)

# =========================================================
# 7. 声明与参考文献
# =========================================================
doc.add_heading("声明", level=1)
add_body("本研究仅使用巴西卫生部（DATASUS/SINAN）公开脱敏监测数据，无需伦理审批。", bold_prefix="伦理声明：", indent=0)
add_body("【请补充基金项目编号，或注明：本研究未获得特定专项基金资助。】", bold_prefix="基金资助：", indent=0)
add_body("全体作者声明不存在潜在利益冲突。", bold_prefix="利益冲突：", indent=0)
add_body("【请按 CRediT 规范补充各作者具体贡献。】", bold_prefix="作者贡献：", indent=0)
add_body("原始监测、气象与人口数据均来自 DATASUS/SINAN [22]、Copernicus CDS（ERA5/ERA5-Land）[15, 16] 与 IBGE 公开平台；完整可复现 Python 代码将于接收后公开归档至【填入 GitHub/Zenodo 链接】。", bold_prefix="数据与代码可及性：", indent=0)

doc.add_heading("参考文献", level=1)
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
    p.paragraph_format.left_indent = Inches(0.28)
    p.paragraph_format.first_line_indent = Inches(-0.28)
    r = p.add_run(rf)
    set_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=9.0)

doc.add_page_break()

# =========================================================
# 8. 三线表（表 1 – 表 4，V3.0 同步版）
# =========================================================
doc.add_heading("统计表格", level=1)

add_three_line_table(
    "表 1 ",
    "2010—2023 年巴西 8 个研究城市基线人口、登革热监测、报告延迟与气象特征（N = 1,635,729 例确诊病例）。",
    ["城市（IBGE）", "气候", "2022 人口", "累计病例", "发病率(/10万)", "气温(°C)", "湿度(%)", "降水(mm/年)", "延迟中位数(IQR, 天)", "实验室(%)"],
    [
        ["马瑙斯 (130260)",       "Af",  "2,063,689",  "81,068",    "0.84", "26.74", "84.31", "2,580.89", "3.0 (1.0–5.0)",  "18.9"],
        ["福塔莱萨 (230440)",     "As",  "2,428,708",  "204,948",   "1.57", "26.76", "76.60", "954.02",   "3.0 (1.0–5.0)",  "14.5"],
        ["累西腓 (261160)",       "Am",  "1,488,920",  "78,625",    "0.96", "26.03", "76.94", "890.91",   "5.0 (2.0–12.0)", "10.2"],
        ["贝洛奥里藏特 (310620)", "Cwa", "2,315,560",  "461,818",   "3.64", "21.05", "70.05", "1,058.08", "2.0 (1.0–4.0)",  "31.5"],
        ["里约热内卢 (330455)",   "Aw",  "6,211,223",  "193,159",   "0.59", "23.77", "78.03", "1,538.62", "3.0 (1.0–5.0)",  "34.8"],
        ["圣保罗 (355030)",       "Cfa", "11,451,999", "165,127",   "0.27", "19.68", "81.96", "1,207.94", "5.0 (2.0–7.0)",  "87.2"],
        ["戈亚尼亚 (520870)",     "Aw",  "1,437,366",  "229,363",   "3.13", "23.73", "63.67", "1,089.18", "3.0 (1.0–7.0)",  "24.9"],
        ["巴西利亚 (530010)",     "Aw",  "2,817,381",  "221,621",   "1.49", "22.04", "65.23", "1,272.60", "3.0 (1.0–6.0)",  "76.5"],
        ["汇总 / 全队列",         "—",   "30,214,846", "1,635,729", "1.06", "23.73", "74.60", "1,324.03", "3.0 (1.0–6.0)",  "38.9"],
    ],
    "全队列日发病率（1.06/10万）按 40,904 城市日人口加权计算；气象汇总为 8 城等权均值；延迟与实验室确诊占比基于全部 1,635,729 例确诊记录。",
    bold_rows=[8], col_widths=[1.22, 0.36, 0.64, 0.60, 0.56, 0.46, 0.46, 0.64, 0.96, 0.50], font_sz=6.9
)

add_three_line_table(
    "表 2 ",
    "2022—2023 年测试集报告延迟五轨基准（M0–M4）预测表现及 14 天块自助法 95% 置信区间与 Holm 校正结果。",
    ["模型 / 路径", "MAE", "Micro-WAPE (95% CI)", "Macro-WAPE", "偏差", "爬坡期WAPE", "高峰期WAPE", "块自助法 MAE 差值 (P_holm)"],
    [
        ["M0：理想结算（基准）",         "40.53",  "14.24% (13.49–15.03)", "18.87%", "−9.51",   "13.14%", "12.51%", "—"],
        ["M1：朴素部署",                 "192.73", "67.72% (65.01–70.10)", "61.19%", "−191.88", "62.79%", "76.54%", "—"],
        ["M2：延迟感知 XGBoost（V1）",   "68.69",  "24.14% (22.14–26.02)", "27.07%", "−19.91",  "23.59%", "23.85%", "—"],
        ["M3：贝叶斯现报 + 结算 XGB",    "90.93",  "31.95% (29.85–34.18)", "32.41%", "−1.18",   "36.22%", "28.91%", "vs M1: −101.80 (0.005)"],
        ["M4：贝叶斯现报 + 延迟感知",    "68.75",  "24.16% (22.34–25.85)", "27.15%", "−21.66",  "24.64%", "23.72%", "vs M3: −22.18 (0.005)；vs M2: 0.968"],
    ],
    "滚动经验贝叶斯现报使过去 7 天病例重构 WAPE 从 52.99% 降至 17.09%。95% CI 与 Holm 校正 P 值基于城市分层 14 天块自助法（B = 1,000）。",
    bold_rows=[2, 4], col_widths=[1.46, 0.42, 1.12, 0.56, 0.48, 0.52, 0.52, 1.34], font_sz=6.9
)

add_three_line_table(
    "表 3 ",
    "2022—2023 年测试集 8 折 LOCO-CV 零样本与 1 年少样本重训迁移表现及配对 95% 块自助法置信区间。",
    ["留出城市", "持续性WAPE", "In-Domain基准 (95% CI)", "LOCO零样本 (95% CI)", "少样本(1年)", "配对 零样本 − In-Domain (95% CI)"],
    [
        ["马瑙斯 (Af)",         "36.32%", "35.60% (30.88–40.61)", "39.07% (34.21–44.10)", "38.00%", "+3.47% (+1.65 至 +5.57)"],
        ["福塔莱萨 (As)",       "19.75%", "15.96% (13.70–18.62)", "16.11% (14.04–18.58)", "16.21%", "+0.14% (−0.33 至 +0.63)"],
        ["累西腓 (Am)",         "28.99%", "28.84% (26.19–31.75)", "29.74% (26.77–33.31)", "29.40%", "+0.89% (−0.04 至 +1.99)"],
        ["贝洛奥里藏特 (Cwa)",  "23.46%", "16.72% (13.44–20.55)", "15.46% (12.83–19.60)", "15.85%", "−1.26% (−3.44 至 +0.79)"],
        ["里约热内卢 (Aw)",     "16.46%", "13.69% (11.68–16.38)", "14.58% (12.63–17.18)", "14.40%", "+0.89% (−0.18 至 +2.05)"],
        ["圣保罗 (Cfa)",        "22.05%", "13.23% (11.04–16.12)", "17.41% (14.70–20.31)", "15.35%", "+4.19% (+1.72 至 +6.84)"],
        ["戈亚尼亚 (Aw)",       "13.01%", "13.58% (12.35–14.85)", "15.99% (13.92–18.36)", "16.31%", "+2.40% (+0.89 至 +4.04)"],
        ["巴西利亚 (Aw)",       "15.26%", "13.35% (11.99–14.92)", "13.97% (12.36–15.73)", "14.14%", "+0.62% (−0.43 至 +1.46)"],
        ["宏平均 (Macro)",      "21.91%", "18.87%",               "20.29% (19.36–21.46)", "19.96%", "+1.42%（vs 持续性 P_holm=0.432）"],
        ["微平均 (Micro)",      "—",      "14.24% (13.50–15.03)", "15.64% (14.68–16.59)", "15.56%", zs_in_diff_cn],
    ],
    "LOCO 模型剔除城市独热编码，仅使用 6 项可迁移静态先验；少样本重训并入目标城 1 年（2021）训练数据。配对差值在同一 14 天块自助法重采样（B = 1,000）中计算。",
    bold_rows=[8, 9], col_widths=[1.16, 0.62, 1.14, 1.14, 0.68, 1.56], font_sz=6.8
)

add_three_line_table(
    "表 4 ",
    "2022—2023 年测试集多尺度气象特征消融（W0–W5）及 35 天标签成熟期主口径下 95% 预测区间校准对比（U0–U4）。",
    ["配置 / 方法", "指标 1", "指标 2", "指标 3", "指标 4", "指标 5", "指标 6"],
    [
        ["Panel A：气象特征消融（MAE / Micro-WAPE / Macro-WAPE / 爬坡WAPE / 高峰WAPE / 说明）"],
        ["W0：无气象（Model A）",            "40.84", "14.35%", "19.11%", "13.10%", "12.80%", "基准"],
        ["W1：简洁14维特征（Model B）",      "40.28", "14.15%", "18.83%", "13.20%", "12.37%", "简洁最优"],
        ["W2：DLNM 气温",                    "40.31", "14.17%", "18.88%", "13.20%", "12.47%", "—"],
        ["W3：DLNM 气温 + 湿度",             "40.89", "14.37%", "18.88%", "13.09%", "12.81%", "—"],
        ["W4：DLNM 气温 + 湿度 + 降水",      "40.26", "14.15%", "18.84%", "13.13%", "12.37%", "vs W0: P_holm=0.632"],
        ["W5：W1 + W4 + 交互项",             "40.59", "14.26%", "18.83%", "12.91%", "12.70%", "爬坡期最低"],
        ["Panel B：95% 区间校准（总覆盖 / 高峰覆盖 (95% CI) / 平均宽度 / 中位宽度 / Winkler_95 / 相对 U0 差值 (95% CI)）"],
        ["U0：泊松分裂共形（V1）",           "92.31%", "70.19% (64.95–75.92)", "139.67", "98.88",  "417.86", "参考（WIS 20.47）"],
        ["U1：XGBoost 分位数回归",           "98.50%", "94.65%",               "920.23", "555.29", "955.09", "+537.23（WIS 31.63）"],
        ["U2：发病率尺度 CQR",               "97.94%", "94.65%",               "917.09", "553.26", "952.73", "+534.87（WIS 31.59）"],
        ["U3：90天滚动（35天主口径）",       f"{m_35d['All_Cov(%)']:.2f}%", f"{m_35d['Peak_Cov(%)']:.2f}% (74.89–85.65)", f"{m_35d['Mean_Width']:.2f}", f"{m_35d['Median_Width']:.2f}", f"{m_35d['Winkler_95']:.2f}", "−29.13 (−65.79 至 +3.89)"],
        ["U3：90天滚动（7天结算敏感性）",     "92.58%", "86.98% (82.18–91.13)", "194.07", "89.71",  "347.15", "−70.71 (−115.08 至 −30.18)"],
        ["U3：90天滚动（42天 / 60天敏感性）", f"{m_42d['All_Cov(%)']:.2f}% / {m_60d['All_Cov(%)']:.2f}%", f"{m_42d['Peak_Cov(%)']:.2f}% / {m_60d['Peak_Cov(%)']:.2f}%", f"{m_42d['Mean_Width']:.1f} / {m_60d['Mean_Width']:.1f}", f"{m_42d['Median_Width']:.1f} / {m_60d['Median_Width']:.1f}", f"{m_42d['Winkler_95']:.1f} / {m_60d['Winkler_95']:.1f}", "长尾成熟度敏感性"],
        ["U4：在线 ACI（CQR）",              "92.10%", "94.36%",               "889.01", "531.26", "953.79", "+535.93（WIS 31.61）"],
    ],
    "U3 主口径采用 35 天标签成熟期隔离（7 天预测窗 + 28 天报迟成熟期）；30–120 天滚动窗口敏感性分析见补充材料附表 S6。",
    bold_rows=[2, 5, 11], subheader_rows=[0, 7], col_widths=[1.66, 0.56, 1.02, 0.56, 0.56, 0.60, 1.34], font_sz=6.7
)

doc.add_page_break()

# =========================================================
# 9. 图与图注（图 1 – 图 6，自动嵌入 300 DPI 高清大图）
# =========================================================
doc.add_heading("图与图注", level=1)

figures_meta = [
    (
        "图 1 ",
        "巴西 8 个研究城市的空间分布、柯本气候分区与 2010—2023 年累计登革热确诊病例负荷（N = 1,635,729）。圆点面积与 14 年累计确诊病例数成正比，颜色区分热带雨林/季风气候（马瑙斯 Af、累西腓 Am）、热带草原/干夏气候（福塔莱萨 As、里约热内卢 Aw、戈亚尼亚 Aw、巴西利亚 Aw）及亚热带湿润气候（贝洛奥里藏特 Cwa、圣保罗 Cfa）。",
        v1_fig_dir / "Figure_Map_8cities_Brazil.png",
        5.2
    ),
    (
        "图 2 ",
        "2010—2023 年巴西 8 个研究城市的登革热长期发病动态、冻结流行分期与报告延迟分布。（A）各城市 7 日后向移动平均日发病率（每十万人）时间序列，琥珀色与红色阴影分别标识爬坡期与高峰期，虚线标注 2022 年 1 月 1 日测试集起点；（B）0–30 天发病至上报延迟分布（中位数 3.0 天，IQR 1.0–6.0 天）；（C）各城市 0–21 天实时病例上报完整度 ECDF（第 0、3、7 日均值分别为 12.1%、57.6%、84.6%）。",
        v1_fig_dir / "Figure2_epidemiology_and_delay.png",
        6.2
    ),
    (
        "图 3 ",
        "2022—2023 年测试集 M0–M4 实时报告延迟五轨对照与暴发轨迹。（A）总体、爬坡期与高峰期 WAPE（%）对比及城市分层 14 天块自助法 Holm 校正结果（M3 vs. M1 与 M4 vs. M3 均 P_holm = 0.005；M4 vs. M2 P_holm = 0.968）；（B）测试集病例量最高城市 2022 年暴发波段上真实结算 7 日累计病例与 M1、M3、M4 预测轨迹对比。",
        fig_dir / "V2_Figure_Nowcasting_M0_M4.png",
        6.2
    ),
    (
        "图 4 ",
        "2022—2023 年测试集 8 折 LOCO-CV 跨城市泛化表现。（A）各留出城市及宏平均在 7 天持续性基线、LOCO 零样本迁移、LOCO 1 年少样本重训与 In-Domain 基准下的 7 日累计 WAPE（%）；（B）相对 In-Domain 基准的迁移损耗（ΔWAPE，%），展示城市间异质性及圣保罗（Cfa）1 年少样本重训的修复效果。",
        fig_dir / "V2_Figure_LOCO_CrossCity.png",
        6.2
    ),
    (
        "图 5 ",
        f"2022—2023 年测试集 35 天标签成熟期主口径及敏感性设置下 U0–U4 95% 预测区间校准对比。（A）总体、爬坡期与高峰期经验覆盖率（%）及 95% Winkler 评分，显示 35 天成熟期隔离下 U3 将高峰期覆盖率从 70.19%（U0）提升至 {m_35d['Peak_Cov(%)']:.2f}% 但仍低于名义 95%；（B）2022 年暴发波段上 U3（35 天成熟期，蓝色阴影）与 U0（橙色阴影）95% 区间包络对比。",
        fig_dir / "V2_Figure_Uncertainty_U0_U4.png",
        6.2
    ),
    (
        "图 6 ",
        "全局 XGBoost Model B 在不同流行阶段与预测提前期中的 TreeSHAP 预测归因转移。（A）第 1 周各阶段及第 2 周（t+8 至 t+14）非内生特征平均 |SHAP| 占比堆叠图，气象特征占比自第 1 周的 4.04% 升至第 2 周的 7.07%；（B）各多尺度气象变量贡献占比转移；（C、D）对数计数空间下的非线性 TreeSHAP 依赖曲线。",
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
        r_miss = p_img.add_run(f"[未找到图片文件：{f_path}]")
        set_font(r_miss, cn_font="黑体", size_pt=9.5, bold=True)

    p_leg = doc.add_paragraph()
    p_leg.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_leg.paragraph_format.line_spacing = 1.25
    p_leg.paragraph_format.space_after = Pt(14)
    r1 = p_leg.add_run(f_prefix)
    set_font(r1, cn_font="黑体", size_pt=9.5, bold=True)
    r2 = p_leg.add_run(f_legend)
    set_font(r2, cn_font="宋体", size_pt=9.5)

out_path = rep_dir / "Full_Manuscript_Dengue_Brazil_V3.0_ZH_6Figs.docx"
doc.save(out_path)
print(f"\n完成！V3.0 中文投稿终稿已生成：\n  {out_path.resolve()}")
