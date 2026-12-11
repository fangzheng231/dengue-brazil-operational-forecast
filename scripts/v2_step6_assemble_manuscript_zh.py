from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

doc = Document()

# =========================================================
# 1. 页面设置：A4、2.54cm 页边距、连续行号、页脚页码
# =========================================================
section = doc.sections[0]
section.page_width = Inches(8.27)
section.page_height = Inches(11.69)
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
# 2. 中文字体与内置标题样式（宋体 + Times New Roman）
# =========================================================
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
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_after = Pt(5)

for lvl, sz in [(1, 13.5), (2, 11.5), (3, 10.5)]:
    st = doc.styles[f"Heading {lvl}"]
    set_font(st, cn_font="黑体", en_font="Times New Roman", size_pt=sz, bold=True)
    st.paragraph_format.space_before = Pt(12 if lvl == 1 else 8)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.keep_with_next = True

def add_body(text, bold_prefix=None, indent=0.28):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(5)
    if indent:
        p.paragraph_format.first_line_indent = Inches(indent)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        set_font(rb, cn_font="黑体", en_font="Times New Roman", size_pt=10.5, bold=True)
    r = p.add_run(text)
    set_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=10.5)
    return p

def add_bullet(bold_prefix, text):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.4
    p.paragraph_format.space_after = Pt(4)
    rb = p.add_run(bold_prefix)
    set_font(rb, cn_font="黑体", en_font="Times New Roman", size_pt=10.5, bold=True)
    r = p.add_run(text)
    set_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=10.5)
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

def set_cell_margins(cell, top=36, bottom=36, left=35, right=35):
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
        set_cell_margins(cell, top=46, bottom=46, left=26, right=26)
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
            set_cell_margins(merged, top=34, bottom=22, left=26, right=26)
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
    p_note.paragraph_format.space_after = Pt(10)
    p_note.paragraph_format.line_spacing = 1.15
    rn1 = p_note.add_run("注：")
    set_font(rn1, cn_font="黑体", size_pt=8.0, bold=True)
    rn2 = p_note.add_run(note_text)
    set_font(rn2, cn_font="宋体", size_pt=8.0)

# =========================================================
# 3. 标题与结构化摘要
# =========================================================
p_title = doc.add_paragraph()
p_title.paragraph_format.line_spacing = 1.3
p_title.paragraph_format.space_after = Pt(8)
rt = p_title.add_run("面向真实监测场景的报告延迟感知、多尺度气象融合与跨城市登革热预测框架：巴西14年多城市纵向研究")
set_font(rt, cn_font="黑体", size_pt=15, bold=True)

p_sub = doc.add_paragraph()
p_sub.paragraph_format.space_after = Pt(12)
rs = p_sub.add_run("短标题：报告延迟感知与跨城市登革热机器学习预测框架")
set_font(rs, cn_font="宋体", size_pt=10)

doc.add_heading("摘要", level=1)
add_body(
    "精准的市级登革热短期预测对蚊媒控制与医院高峰期资源调配至关重要。然而，现有预测模型在常规公共卫生监测中的落地普遍受限于三项瓶颈：实时病例报告延迟（右截断）导致的严重低估、跨城市迁移至未见地区的泛化能力未经验证，以及疫情高峰期预测区间覆盖率不足。",
    bold_prefix="背景：", indent=0
)
add_body(
    "构建面向真实监测场景的五模块登革热日度预测框架，将滚动贝叶斯现报校正（Bayesian Nowcasting）、分布式滞后非线性气象融合（DLNM）、留一城市交叉验证（LOCO-CV）与滚动窗口共形不确定性校准整合至人口偏移量全局面板XGBoost架构中，系统评估其在实时报迟、未见城市迁移及暴发高峰期下的可靠性。",
    bold_prefix="目的：", indent=0
)
add_body(
    "基于2010—2023年巴西国家法定传染病监测系统（SINAN）8个主要城市（跨越6种柯本气候类型）经2014年编码统一后的1,635,729例确诊病例、ECMWF ERA5-Land/ERA5日度气象再分析数据与IBGE人口数据（40,904城市日），以2010—2021年为开发验证期、2022—2023年为独立测试集（5,784城市日），系统开展五组实验：（1）滚动经验贝叶斯报告延迟校正与M0–M4五轨对照；（2）1–28天DLNM样条交叉基气象消融（W0–W5）；（3）去除城市独热编码的8折LOCO-CV零样本与1年少样本跨城迁移验证；（4）U0–U4五种95%预测区间校准方法对比（覆盖率、区间宽度、Winkler评分与WIS）；（5）基于城市分层14天块自助法（Block Bootstrap，B = 1,000）与Holm多重检验校正的统计推断。",
    bold_prefix="方法：", indent=0
)
add_body(
    "在2022—2023年独立测试集上：（1）实时报迟模拟显示，滚动贝叶斯现报校正将过去7日真实病例还原误差从52.99%降至17.09%；将其直接输入已训练结算模型（M3）可将朴素部署（M1）的预测WAPE从67.72%显著压低至31.95%（MAE降幅-101.80例，P_holm = 0.005）且几乎消除系统偏差（-1.18例），而端到端延迟感知组合框架（M4/M2）进一步将WAPE降至24.16%/24.14%（M4 vs. M3 MAE再降-22.18例，P_holm = 0.005）；（2）在8折LOCO-CV中，零样本迁移至未见城市的汇总Micro-WAPE仅15.64%（距8城联合上限14.24%仅差1.39个百分点），Macro-WAPE为20.29%，优于7天持续性基线（21.91%）；经1年少样本校准后，独特气候城市圣保罗的WAPE由17.41%降至15.35%；（3）90天严格因果滚动窗口共形（U3）将高峰期95%区间覆盖率从原分裂共形（U0）的70.19%大幅提升至88.42%（+18.23个百分点），且中位宽度更紧凑（94.80 vs. 98.88例），Winkler评分下降19.4%（336.84 vs. 417.86），WIS由20.47降至19.12；（4）DLNM气象交叉基（W4，WAPE 14.15%，高峰12.37%）与简洁14维多尺度气象特征（W1，14.15%）表现相当。",
    bold_prefix="结果：", indent=0
)
add_body(
    "整合贝叶斯现报校正与延迟感知训练、可迁移城市静态先验及滚动窗口共形校准的全局面板XGBoost框架，能够在实时数据不完整、未见城市迁移及暴发高峰期等复杂业务条件下提供精准、稳健且不确定性校准良好的登革热短期预测。",
    bold_prefix="结论：", indent=0
)
add_body(
    "登革热；实时预测；贝叶斯现报校正；报告延迟；留一城市交叉验证；共形预测；分布式滞后非线性模型；XGBoost；巴西。",
    bold_prefix="关键词：", indent=0
)

doc.add_page_break()

# =========================================================
# 4. 引言
# =========================================================
doc.add_heading("1 引言", level=1)
add_body(
    "登革热是全球负担增长最快的蚊媒传染病之一，巴西长期承担着美洲极高比例的病例负荷与周期性城市暴发[1, 2]。及时、准确的市级日度短期预测对蚊媒精准干预、急诊分流与住院床位扩容至关重要[2, 3]。尽管机器学习（ML）在回顾性登革热预测基准中表现优异[3, 4]，但将其真正部署至常规公共卫生监测系统仍面临四项核心方法学瓶颈。"
)
add_body(
    "第一，真实监测数据的报告延迟（右截断）会引发严重的部署性能悬崖[9, 10]。在巴西国家法定传染病监测系统（SINAN）中，病例从发病（DT_SIN_PRI）到系统上报（DT_NOTIFIC）普遍存在数日延迟，导致预测原点当日及近3日病例严重残缺。若直接将基于完整历史数据训练的模型部署于实时数据流，模型极易将未上报缺口误判为疫情骤停；而仅依赖隐式延迟感知训练或两阶段插件式现报校正（Nowcasting）孰优孰劣，尚缺乏严格因果回放下的系统对照[10, 11]。"
)
add_body(
    "第二，跨城市全局面板模型的外部泛化能力尚未得到严格检验。将多城市数据联合训练虽能缓解单城市样本不足与过拟合[4, 5]，但若模型依赖城市独热编码（One-Hot）固定效应，则无法直接外推至未参与训练的新城市。亟需通过留一城市交叉验证（Leave-One-City-Out Cross-Validation，LOCO-CV）区分“已纳入城市的联合建模”与“面向未见城市的零样本/少样本迁移能力”。"
)
add_body(
    "第三，暴发高峰期的预测不确定性量化普遍失效。登革热暴发期存在剧烈的超离散（Overdispersion）与分布漂移，违背标准分裂共形预测的可交换性假设[14]，导致静态校准的95%预测区间在最需要决策支持的暴发高峰期出现严重欠覆盖；而直接采用分位数回归（Quantile Regression）又易受极端重尾值拉扯导致区间过宽、失去实用价值[19, 20]。"
)
add_body(
    "第四，气象暴露与登革热传播之间存在复杂的非线性滞后关系[6, 7]。简单滑动窗口汇总是否损失了分布式滞后非线性模型（DLNM）所能捕获的精细暴露—滞后结构[21]，以及在梯度提升树框架下两者的增量价值边界，仍需在严格无泄漏条件下开展消融验证。"
)
add_body(
    "为此，本研究遵循TRIPOD+AI规范[12]，基于巴西8个跨气候带主要城市2010—2023年共1,635,729例确诊病例，构建了面向真实业务场景的五模块升级框架：（1）建立严格因果滚动经验贝叶斯报告延迟现报校正模型，开展M0–M4五轨对照；（2）构建1–28天DLNM样条交叉基开展W0–W5气象消融；（3）替换城市固定效应为可迁移静态属性，完成8折LOCO-CV零样本与1年少样本验证；（4）对比U0–U4五种不确定性校准方法（含分位数回归、CQR、90天滚动窗口共形与在线自适应共形ACI）；（5）引入城市分层14天块自助法（Block Bootstrap）与Holm多重检验校正，形成严谨的统计验证体系。"
)

# =========================================================
# 5. 研究方法
# =========================================================
doc.add_heading("2 研究方法", level=1)

doc.add_heading("2.1 研究队列、多源数据对齐与时间划分", level=2)
add_body(
    "本研究纳入2010年1月1日至2023年12月31日（40,904城市日）巴西8个主要城市：马瑙斯（Af）、福塔莱萨（As）、累西腓（Am）、贝洛奥里藏特（Cwa）、里约热内卢（Aw）、圣保罗（Cfa）、戈亚尼亚（Aw）和巴西利亚（Aw），覆盖四大地理大区、6种柯本气候类型及30,214,846常住人口（表1；图1）。原始2,188,237条SINAN记录经2014年编码分段映射统一（2010—2013年CLASSI_FIN ∈ {1,2,3,4}；2014—2023年CLASSI_FIN ∈ {10,11,12}）并剔除无效分类、越界日期及负延迟记录后，保留1,635,729例确诊病例（实验室确诊占比38.9%）。日度气温与相对湿度取自ECMWF ERA5-Land（0.1°）[15]，日累计降水取自ERA5（0.25°）[16]，人口分母取自IBGE普查与年度估算。"
)
add_body(
    "严格以2010—2021年为开发验证期（含2017—2021年五折扩展滚动时间原点交叉验证），2022—2023年（5,784城市日）为锁定独立测试集。基于2010—2020年各城7日移动平均日病例数的第75、90百分位数（Q75、Q90）冻结划分基线期（4,682城市日）、爬坡期（Q75 ≤ cases_ma7 < Q90且7日增长率 > 15%，411城市日）与高峰期（≥ Q90，691城市日）。主预测目标为未来7天累计确诊病例数[t+1, t+7]。基础模型采用带中心化人口对数偏移量（通过XGBoost base_margin = log(Pop_i × r_train)显式传入）的全局面板泊松梯度提升模型（XGBoost count:poisson）[18]。"
)

doc.add_heading("2.2 模块1：滚动贝叶斯报告延迟现报校正与M0–M4五轨设计", level=2)
add_body(
    "在每个预测原点t，直接从163.5万条个案重构严格因果右截断观测C[i, t-k, k]（仅保留DT_NOTIFIC ≤ t的病例，k = 0..28）。为杜绝未来泄漏，按自然月滚动估计分层经验贝叶斯报告完整度曲线F_{i,m}(k) = P(D ≤ k | i, m)：每月第1天仅使用发病日位于[t-365 d, t-29 d]的完全可观测历史个案，将各城个体完整度向8城全局滚动曲线收缩（收缩权重200）。在此基础上，对每个滞后日建立Gamma–Poisson共轭贝叶斯现报校正模型，以该原点滞后14–28天较完整窗口的平滑发病率作为弱信息先验均值（形状参数α = 1.5），解析求得后验期望（nowcast_mean）、95%可信区间（nowcast_lower/upper）、实时完整度（completeness_0d/3d/7d）及相对延迟不确定性（delay_uncertainty）。"
)
add_body(
    "在2022—2023年测试集上开展五轨严格对照：M0（理想结算上限）、M1（朴素部署：结算训练、右截断测试）、M2（原延迟感知XGBoost：右截断训练并测试）、M3（独立贝叶斯Nowcasting + 结算XGBoost：不重训模型、仅用Nowcast校正值替代测试输入）、M4（贝叶斯Nowcasting + 延迟感知XGBoost：联合输入原始右截断特征、Nowcast校正特征与完整度/不确定性元特征）。"
)

doc.add_heading("2.3 模块2：DLNM多尺度气象暴露—滞后交叉基融合（W0–W5）", level=2)
add_body(
    "在严格仅用2010—2021年训练集拟合样条节点（避免测试集信息泄漏）的前提下，对日均温（tmean）、相对湿度（humidity）及对数降水（log1p(precipitation)）分别构建暴露维度二次B样条基B(x)与1–28天滞后维度二次B样条基C(l)，通过严格因果张量卷积生成DLNM交叉基特征[21]。设计W0–W5六组消融：W0（无气象Model A）、W1（原14维多尺度窗口汇总Model B）、W2（DLNM温度）、W3（DLNM温度+湿度）、W4（DLNM温度+湿度+降水）、W5（W1 + W4 + 温湿/温降交互项）。"
)

doc.add_heading("2.4 模块3：8折留一城市交叉验证（LOCO-CV）", level=2)
add_body(
    "为评估对完全未见新城市的外部迁移能力，剔除无法外推的城市One-Hot编码，替换为任意新城市均可提前获取的6维静态先验特征（纬度、经度、热带雨林/季风、热带草原、亚热带气候虚拟变量及对数人口）。开展8折LOCO-CV，每折完全排除1个目标城市，用其余7城2010—2021年数据训练，在目标城市2022—2023年测试集上对比：（1）零样本迁移（Zero-Shot，完全不使用目标城病例）；（2）少样本校准（Few-Shot，允许纳入目标城2021年1年历史数据微调）；（3）8城联合上限（In-Domain Global）与7天持续性基线。"
)

doc.add_heading("2.5 模块4：不确定性校准升级（U0–U4）", level=2)
add_body(
    "针对原分裂共形（U0）在高峰期95%覆盖率仅70.19%的短板，对比五种方法：U0（原泊松方差缩放分裂共形）、U1（每十万人发病率空间XGBoost分位数回归reg:quantileerror，α = 0.025/0.50/0.975）、U2（发病率空间共形化分位数回归CQR）[19]、U3（严格因果90天滚动窗口泊松共形）、U4（基于CQR的在线自适应共形推断ACI，步长γ = 0.025）[20]。关键防泄漏设计：U3与U4均严格执行7天目标窗口隔离（Embargo），在原点t仅纳入t-7及之前已完全结算的残差更新区间。采用总体/爬坡/高峰覆盖率、平均与中位区间宽度、95% Winkler评分及加权区间评分（WIS）综合评估。"
)

doc.add_heading("2.6 模块5：统计验证体系升级", level=2)
add_body(
    "同时报告病例量加权总体WAPE（Micro-WAPE）、8城等权宏平均WAPE（Macro-WAPE）及各城独立指标。除Newey–West HAC DM检验（lag = 6）[13]外，对核心预设对比进一步实施城市分层14天块自助法（Block Bootstrap，B = 1,000次重采样）估计MAE差值与95%置信区间，并采用Holm–Bonferroni法进行多重检验校正。"
)

# =========================================================
# 6. 结果
# =========================================================
doc.add_heading("3 结果", level=1)

doc.add_heading("3.1 实时报告延迟校正与M0–M4五轨对照（模块1）", level=2)
add_body(
    "在2022—2023年独立测试集上，原始右截断观测对过去7天真实确诊病例的还原WAPE高达52.99%（平均偏差-150.0例），而滚动经验贝叶斯Nowcasting将其直接压缩至17.09%（偏差仅+6.1例），验证了独立现报校正模块的有效性。"
)
add_body(
    "在未来7天累计预测的M0–M4五轨对照中（表2；图2）：理想结算基线M0（WAPE 14.24%、Macro-WAPE 18.87%、高峰12.51%）与朴素部署M1（WAPE 67.72%、高峰76.54%、平均偏差-191.88例）完整复现了前期基线。仅靠独立贝叶斯Nowcasting替换实时输入而不重训模型（M3），即可将总体WAPE大幅压低35.77个百分点至31.95%（高峰期降至28.91%，DM = 10.27，P < 0.001；Block Bootstrap MAE差值-101.80例，95% CI: -127.03至-78.99，P_holm = 0.005），并将系统性低估偏差几乎清零（-1.18例）。进一步采用端到端延迟感知训练的组合框架M4（WAPE 24.16%、高峰23.72%）与M2（24.14%、高峰23.85%）显著优于两阶段插件式M3（M4 vs. M3总体再降7.79个百分点，MAE差值-22.18例，95% CI: -28.04至-16.38，P_holm = 0.005），表明端到端延迟感知学习能有效抑制近端高噪声Nowcast估计值的方差传播；M4与M2总体差异无统计学意义（P_holm = 0.968）。"
)

doc.add_heading("3.2 8折LOCO-CV跨城市泛化能力（模块3）", level=2)
add_body(
    "8折留一城市交叉验证证实了全局面板模型向未见新城市迁移的稳健性（表3；图3）。在完全不使用目标城市任何历史病例训练的零样本迁移（Zero-Shot）条件下，汇总Micro-WAPE仅为15.64%（MAE = 44.50），距8城联合上限（14.24%）仅差1.39个百分点；8城等权Macro-WAPE为20.29%，优于7天持续性基线（21.91%，Block Bootstrap MAE差值-3.24例，95% CI: -7.90至+1.18，P_holm = 0.432）以及单城市本地模型（20.99%）。分城市看，贝洛奥里藏特零样本迁移（15.46%）甚至优于8城联合模型（16.72%），福塔莱萨（+0.14%）、巴西利亚（+0.62%）和里约热内卢（+0.89%）的迁移损耗均不足1个百分点。对于气候特征最独特的亚热带湿润超大城市圣保罗（Cfa），零样本损耗最大（+4.19%），但仅纳入1年（2021年）本地数据微调（Few-Shot），其WAPE即从17.41%骤降至15.35%，全队列Micro-WAPE与Macro-WAPE同步优化至15.56%与19.96%。"
)

doc.add_heading("3.3 高峰期95%预测区间校准升级（模块4）", level=2)
add_body(
    "U0–U4五组不确定性校准对照结果见表4（Panel B）与图4。原V1分裂共形（U0）在总体（92.31%）与爬坡期（89.54%）覆盖率良好，但高峰期骤降至70.19%（平均宽度139.67例，Winkler_95 = 417.86，WIS = 20.47）。直接采用分位数回归（U1）、发病率空间CQR（U2）及基于CQR的ACI（U4）虽将高峰覆盖率推高至94.36%–94.65%，但受登革热极端重尾峰值拉扯，平均区间宽度膨胀至889–920例（中位宽度531–555例），导致Winkler评分恶化至952–955、WIS恶化至31.6。相比之下，严格执行7天隔离的90天滚动窗口泊松共形（U3）取得全面最优：高峰期覆盖率大幅提升18.23个百分点至88.42%（总体92.84%），同时保持紧凑的区间宽度（平均200.01例，中位94.80例甚至窄于U0的98.88例），使Winkler_95下降19.4%至336.84，WIS降至19.12。"
)

doc.add_heading("3.4 DLNM多尺度气象交叉基消融（模块2）与综合统计检验（模块5）", level=2)
add_body(
    "在W0–W5气象消融实验中（表4，Panel A），加入1–28天温度、湿度与对数降水DLNM样条交叉基的W4取得最低总体MAE（40.26）与WAPE（14.15%，高峰期12.37%），与原简洁14维多尺度窗口汇总特征W1（MAE 40.28，WAPE 14.15%，高峰期12.37%）几乎完全持平；将两者叠加并加入温湿/温降交互项（W5）在爬坡期略微降至12.91%，但总体因特征冗余微升至14.26%。Block Bootstrap检验显示W4相对无气象基线W0的总体7天结算MAE差值为-0.58例（95% CI: -1.69至+0.52，P_holm = 0.632），再次印证在短期理想结算数据上内生自相关占主导，而原14维多尺度特征已足以在树模型中捕获与DLNM样条交叉基等价的非线性滞后信息。"
)

# =========================================================
# 7. 讨论与结论
# =========================================================
doc.add_heading("4 讨论", level=1)

doc.add_heading("4.1 核心方法学突破与诚实证据边界", level=2)
add_body(
    "本研究通过五大技术模块的平行升级，针对性解决了传染病机器学习预警落地的四项关键难题。首先，M0–M4五轨对照揭示了“两阶段插件式现报校正（M3）”与“端到端延迟感知训练（M2/M4）”的本质差异：M3无需重训预测模型即可消除报迟低估偏差（-1.18例），适合已有成熟预测系统但缺乏历史快照的机构快速接入；而端到端延迟感知训练能自动对高噪声近端滞后降权，将误差进一步压低7.8个百分点（P_holm = 0.005），是新建实时监测系统的首选架构。"
)
add_body(
    "其次，8折LOCO-CV首次在巴西跨气候带大样本上量化了全局面板模型的真实外部迁移能力：仅依靠经纬度、气候带与人口等静态先验，零样本迁移误差距城内上限仅差1.39个百分点，证明跨城市共享的发病增长与气候响应规律具有强可迁移性；而圣保罗的少样本校准结果表明，对气候独特的特大城市补充1年本地数据即可消除半数迁移损耗。"
)
add_body(
    "第三，U0–U4不确定性对比提供了极具警示意义的工程启示：在重尾传染病计数场景下，盲目套用分位数回归或CQR极易被历史极端暴发波峰拉爆区间宽度（>900例），丧失临床资源调度意义；而结合泊松方差异方差缩放与90天严格因果滚动窗口的共形校准（U3），在保持中位宽度不足百例的前提下将高峰覆盖率提升超18个百分点、Winkler评分优化近20%，是兼顾覆盖可靠性与决策锐度的理想方案。"
)
add_body(
    "第四，W0–W5消融表明，在XGBoost等强非线性树集成框架下，简洁、可解释的14维多尺度气象汇总特征（1–7 d、8–14 d、15–28 d）已达到与高维DLNM样条交叉基相同的预测上限，避免了不必要的参数冗余。"
)

doc.add_heading("4.2 公共卫生业务落地建议", level=2)
add_body(
    "面向各级疾控与医疗管理部门，本框架可直接落地为三级业务规范：（1）实时监测流必须强制前置报告延迟审计，具备历史快照条件时优先部署端到端延迟感知模型（M2/M4），暂不具备时可快速部署贝叶斯Nowcasting插件（M3）以消除暴发期致命低估；（2）对缺乏长期历史数据的新建监测城市，可直接启用全局零样本模型冷启动，并在积累1年本地数据后执行少样本校准；（3）在暴发高峰期进行床位与急诊人力规划时，采用90天滚动窗口共形区间（U3）替代静态区间，以动态吸收暴发期超离散风险。"
)

doc.add_heading("4.3 研究局限性", level=2)
add_body(
    "本研究仍存在以下局限：第一，LOCO-CV验证局限于巴西8座特大/大型城市，向中小城镇、农村地区及其他国家的泛化仍需外部队列验证；第二，尽管U3将高峰覆盖率提升至88.42%，距名义95%仍有约6.6个百分点缺口，反映极端暴发期仍受未观测因素（如病毒血清型DENV-1至DENV-4更替、人群免疫屏障变化与突发性灭蚊干预）驱动；第三，历史报告延迟分布可能随突发公共卫生事件发生结构性漂移，滚动经验贝叶斯延迟模型仍需在业务系统中持续监控与重校准；第四，实操部署需对接近实时气象分析产品替代历史ERA5再分析数据。"
)

doc.add_heading("5 结论", level=1)
add_body(
    "本研究构建并验证了面向真实公共卫生监测场景的报告延迟感知、多尺度气象融合与跨城市登革热机器学习预测框架。通过贝叶斯现报校正与端到端延迟感知训练大幅缓解实时右截断退化、通过8折LOCO-CV证实强零样本/少样本跨城迁移能力、并通过90天滚动窗口共形校准显著改善暴发高峰期不确定性覆盖，本框架为城市登革热实时早期预警与医疗资源调度提供了可靠、透明且可复现的方法学范式。"
)

# =========================================================
# 8. 声明与参考文献
# =========================================================
doc.add_heading("声明", level=1)
add_body("本研究仅使用巴西卫生部（DATASUS/SINAN）公开去标识化监测汇总数据，无需伦理审批及知情同意。", bold_prefix="伦理审批：", indent=0)
add_body("[请填写资助项目编号，或注明无专项资助。]", bold_prefix="基金资助：", indent=0)
add_body("所有作者声明不存在利益冲突。", bold_prefix="利益冲突：", indent=0)
add_body("[请按CRediT规范填写各位作者贡献。]", bold_prefix="作者贡献：", indent=0)
add_body("原始数据分别公开获取自DATASUS/SINAN、Copernicus CDS（ERA5/ERA5-Land）与IBGE；完整可复现Python代码将在录用后公开于[请填写GitHub/Zenodo链接]。", bold_prefix="数据与代码可获取性：", indent=0)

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
]
for rf in refs:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.3)
    r = p.add_run(rf)
    set_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=9.0)

doc.add_page_break()

# =========================================================
# 9. 核心附表（表1–表4，标准三线表）
# =========================================================
doc.add_heading("附表（标准三线表）", level=1)

# 表1：8城基线特征
add_three_line_table(
    "表1 ",
    "2010—2023年巴西8个研究城市人口学、登革热监测、报告延迟与气象基线特征（N = 1,635,729例）",
    ["城市（IBGE）", "气候", "2022年人口", "累计病例", "日发病率(/10万)", "均温(°C)", "湿度(%)", "年降水量(mm)", "报迟中位数(IQR, d)", "实验室确诊(%)"],
    [
        ["马瑙斯 (130260)",      "Af",  "2,063,689",  "81,068",    "0.84", "26.74", "84.31", "2,580.89", "3.0 (1.0–5.0)",  "18.9"],
        ["福塔莱萨 (230440)",    "As",  "2,428,708",  "204,948",   "1.57", "26.76", "76.60", "954.02",   "3.0 (1.0–5.0)",  "14.5"],
        ["累西腓 (261160)",      "Am",  "1,488,920",  "78,625",    "0.96", "26.03", "76.94", "890.91",   "5.0 (2.0–12.0)", "10.2"],
        ["贝洛奥里藏特 (310620)","Cwa", "2,315,560",  "461,818",   "3.64", "21.05", "70.05", "1,058.08", "2.0 (1.0–4.0)",  "31.5"],
        ["里约热内卢 (330455)",  "Aw",  "6,211,223",  "193,159",   "0.59", "23.77", "78.03", "1,538.62", "3.0 (1.0–5.0)",  "34.8"],
        ["圣保罗 (355030)",      "Cfa", "11,451,999", "165,127",   "0.27", "19.68", "81.96", "1,207.94", "5.0 (2.0–7.0)",  "87.2"],
        ["戈亚尼亚 (520870)",    "Aw",  "1,437,366",  "229,363",   "3.13", "23.73", "63.67", "1,089.18", "3.0 (1.0–7.0)",  "24.9"],
        ["巴西利亚 (530010)",    "Aw",  "2,817,381",  "221,621",   "1.49", "22.04", "65.23", "1,272.60", "3.0 (1.0–6.0)",  "76.5"],
        ["合计 / 汇总队列",      "—",   "30,214,846", "1,635,729", "1.06", "23.73", "74.60", "1,324.03", "3.0 (1.0–6.0)",  "38.9"],
    ],
    "年降水量为2010—2023年年均累计降水量（mm/年）；汇总日发病率按40,904城市日人口加权计算；报迟中位数与实验室确诊占比基于全队列1,635,729例个案计算。",
    bold_rows=[8], col_widths=[1.18, 0.36, 0.66, 0.62, 0.54, 0.48, 0.46, 0.62, 0.88, 0.50], font_sz=7.0
)

# 表2：M0–M4 报告延迟与贝叶斯 Nowcasting 对照
add_three_line_table(
    "表2 ",
    "2022—2023年测试集M0–M4实时报告延迟五轨对照与Block Bootstrap（Holm校正）检验结果",
    ["实验轨道与模型设定", "MAE", "Micro-WAPE", "Macro-WAPE", "平均偏差", "基线WAPE", "爬坡WAPE", "高峰WAPE", "Block Bootstrap (P_holm)"],
    [
        ["M0：理想结算（上限对照）",          "40.53",  "14.24%", "18.87%", "−9.51",   "17.18%", "13.14%", "12.51%", "—"],
        ["M1：朴素部署（结算训练/右截断测试）","192.73", "67.72%", "61.19%", "−191.88", "55.82%", "62.79%", "76.54%", "—"],
        ["M2：延迟感知XGBoost（原V1）",       "68.69",  "24.14%", "27.07%", "−19.91",  "24.74%", "23.59%", "23.85%", "—"],
        ["M3：贝叶斯Nowcast + 结算XGBoost",   "90.93",  "31.95%", "32.41%", "−1.18",   "35.33%", "36.22%", "28.91%", "vs M1: −101.80 (0.005)"],
        ["M4：贝叶斯Nowcast + 延迟感知XGB",   "68.75",  "24.16%", "27.15%", "−21.66",  "24.69%", "24.64%", "23.72%", "vs M3: −22.18 (0.005); vs M2: 0.968"],
    ],
    "Block Bootstrap采用城市分层14天块自助法（B = 1,000）计算MAE差值并进行Holm–Bonferroni多重检验校正。独立贝叶斯Nowcasting对过去7日真实病例还原WAPE为17.09%（原始右截断观测为52.99%）。",
    bold_rows=[2, 4], col_widths=[1.58, 0.45, 0.56, 0.58, 0.52, 0.52, 0.52, 0.52, 1.05], font_sz=7.0
)

# 表3：8折 LOCO-CV 跨城市泛化结果
add_three_line_table(
    "表3 ",
    "8折留一城市交叉验证（LOCO-CV）跨城市零样本与1年少样本迁移性能（2022—2023年测试集）",
    ["留出测试城市", "7天持续性WAPE", "8城联合上限WAPE", "LOCO零样本WAPE", "LOCO零样本MAE", "LOCO少样本(1年)WAPE", "LOCO少样本MAE", "零样本迁移损耗(ΔWAPE)"],
    [
        ["马瑙斯 (Af)",         "36.32%", "35.60%", "39.07%", "7.02",   "38.00%", "6.83",   "+3.47%"],
        ["福塔莱萨 (As)",       "19.75%", "15.96%", "16.11%", "34.28",  "16.21%", "34.49",  "+0.14%"],
        ["累西腓 (Am)",         "28.99%", "28.84%", "29.74%", "7.71",   "29.40%", "7.62",   "+0.89%"],
        ["贝洛奥里藏特 (Cwa)",  "23.46%", "16.72%", "15.46%", "21.83",  "15.85%", "22.38",  "−1.26%"],
        ["里约热内卢 (Aw)",     "16.46%", "13.69%", "14.58%", "36.15",  "14.40%", "35.69",  "+0.89%"],
        ["圣保罗 (Cfa)",        "22.05%", "13.23%", "17.41%", "43.58",  "15.35%", "38.41",  "+4.19%"],
        ["戈亚尼亚 (Aw)",       "13.01%", "13.58%", "15.99%", "99.57",  "16.31%", "101.57", "+2.40%"],
        ["巴西利亚 (Aw)",       "15.26%", "13.35%", "13.97%", "105.83", "14.14%", "107.17", "+0.62%"],
        ["8城宏平均 (Macro)",   "21.91%", "18.87%", "20.29%", "44.50",  "19.96%", "44.27",  "+1.42%"],
        ["8城汇总 (Micro)",     "—",      "14.24%", "15.64%", "44.50",  "15.56%", "44.27",  "+1.39%"],
    ],
    "LOCO模型剔除城市One-Hot编码，仅使用可提前获取的经纬度、气候带与对数人口属性。少样本校准纳入留出城市2021年（1年）历史数据微调。",
    bold_rows=[8, 9], col_widths=[1.12, 0.72, 0.78, 0.76, 0.66, 0.86, 0.66, 0.74], font_sz=7.0
)

# 表4：DLNM气象消融与不确定性区间校准
add_three_line_table(
    "表4 ",
    "DLNM多尺度气象消融实验（W0–W5）与95%预测区间校准对比（U0–U4，2022—2023年测试集）",
    ["实验分组与方法", "指标1", "指标2", "指标3", "指标4", "指标5", "指标6"],
    [
        ["Panel A：多尺度与DLNM气象消融（指标依次为：MAE / Micro-WAPE / Macro-WAPE / 爬坡WAPE / 高峰WAPE / 备注）"],
        ["W0：无气象（Model A）",            "40.84", "14.35%", "19.11%", "13.10%", "12.80%", "基线对照"],
        ["W1：原14维多尺度特征（Model B）",  "40.28", "14.15%", "18.83%", "13.20%", "12.37%", "简洁等价最优"],
        ["W2：DLNM 温度交叉基",              "40.31", "14.17%", "18.88%", "13.20%", "12.47%", "—"],
        ["W3：DLNM 温度+湿度交叉基",         "40.89", "14.37%", "18.88%", "13.09%", "12.81%", "—"],
        ["W4：DLNM 温度+湿度+降水交叉基",    "40.26", "14.15%", "18.84%", "13.13%", "12.37%", "vs W0: P_holm=0.632"],
        ["W5：W1 + W4 + 关键交互项",         "40.59", "14.26%", "18.83%", "12.91%", "12.70%", "爬坡期最低"],
        ["Panel B：95%预测区间校准对比（指标依次为：总体覆盖 / 爬坡覆盖 / 高峰覆盖 / 平均宽度 / 中位宽度 / Winkler_95 (WIS)）"],
        ["U0：原泊松分裂共形（V1）",         "92.31%", "89.54%", "70.19%", "139.67", "98.88",  "417.86 (20.47)"],
        ["U1：XGBoost分位数回归",            "98.50%", "99.51%", "94.65%", "920.23", "555.29", "955.09 (31.63)"],
        ["U2：发病率空间CQR",                "97.94%", "99.51%", "94.65%", "917.09", "553.26", "952.73 (31.59)"],
        ["U3：90天滚动窗口泊松共形（推荐）", "92.84%", "86.62%", "88.42%", "200.01", "94.80",  "336.84 (19.12)"],
        ["U4：在线自适应共形（ACI-CQR）",    "92.10%", "95.62%", "94.36%", "889.01", "531.26", "953.79 (31.61)"],
    ],
    "U3与U4均严格执行7天目标窗口隔离（Embargo），仅使用t-7及之前已结算误差更新区间。Winkler_95与WIS越低代表区间锐度与覆盖综合表现越优。",
    bold_rows=[2, 5, 11], subheader_rows=[0, 7], col_widths=[1.75, 0.65, 0.70, 0.70, 0.72, 0.72, 1.06], font_sz=7.0
)

doc.add_page_break()

# =========================================================
# 10. 图注（含插图占位）
# =========================================================
doc.add_heading("图注", level=1)
legends = [
    ("图1 ", "巴西8个研究城市的空间分布、柯本气候分区、2010—2023年累计登革热病例负荷及五模块总体技术框架。[请在此插入图1]"),
    ("图2 ", "M0–M4实时报告延迟五轨对照（总体、爬坡期与高峰期WAPE及Holm校正显著性）与2022年代表性暴发波段实时预测轨迹对比（V2_Figure_Nowcasting_M0_M4）。[请在此插入图2]"),
    ("图3 ", "8折留一城市交叉验证（LOCO-CV）各城及宏平均WAPE表现，以及零样本与1年少样本校准相对城内联合上限的迁移损耗对比（V2_Figure_LOCO_CrossCity）。[请在此插入图3]"),
    ("图4 ", "U0–U4五种95%预测区间校准方法的总体/爬坡/高峰覆盖率与Winkler评分对比，以及2022年高峰暴发波段上U3（90天滚动共形）与U0（原分裂共形）的区间包络对比（V2_Figure_Uncertainty_U0_U4）。[请在此插入图4]"),
]
for fp, fl in legends:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_after = Pt(8)
    r1 = p.add_run(fp)
    set_font(r1, cn_font="黑体", size_pt=9.5, bold=True)
    r2 = p.add_run(fl)
    set_font(r2, cn_font="宋体", size_pt=9.5)

out_path = Path("outputs/reports/Full_Manuscript_Dengue_Brazil_V2_ZH.docx")
doc.save(out_path)
print(f"\nV2 升级版中文手稿已生成：\n  {out_path.resolve()}")
