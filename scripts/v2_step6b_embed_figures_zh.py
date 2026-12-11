from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

in_docx  = Path("outputs/reports/Full_Manuscript_Dengue_Brazil_V2_ZH.docx")
out_docx = Path("outputs/reports/Full_Manuscript_Dengue_Brazil_V2_ZH_with_Figures.docx")

doc = Document(in_docx)

def set_font(run, cn_font="宋体", en_font="Times New Roman", size_pt=9.5, bold=False):
    run.font.name = en_font
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), cn_font)
    rFonts.set(qn("w:ascii"), en_font)
    rFonts.set(qn("w:hAnsi"), en_font)

# 1. 移除末尾原有的纯文字“图注”占位段
cut_idx = None
for i, p in enumerate(doc.paragraphs):
    if p.text.strip() == "图注":
        cut_idx = i
        break
if cut_idx is not None:
    for p in doc.paragraphs[cut_idx:]:
        p._element.getparent().remove(p._element)

# 2. 重新添加“图与图注”并自动嵌入 300 DPI 配图
doc.add_heading("图与图注", level=1)

v1_fig_dir = Path(r"C:\Users\Adrien\dengue_br_forecast\outputs\figures")
v2_fig_dir = Path("outputs/figures")

figures_meta = [
    (
        "图1 ",
        "巴西8个研究城市的空间分布、柯本气候分区与2010—2023年累计登革热确诊病例负荷（N = 1,635,729）。圆点面积与14年累计确诊病例数成正比，颜色区分热带雨林/季风气候（马瑙斯Af、累西腓Am）、热带草原/干夏气候（福塔莱萨As、里约热内卢Aw、戈亚尼亚Aw、巴西利亚Aw）及亚热带湿润气候（贝洛奥里藏特Cwa、圣保罗Cfa），标注内容依次为城市名称、气候类型、累计病例数与14年平均气温。",
        v1_fig_dir / "Figure_Map_8cities_Brazil.png",
        5.2
    ),
    (
        "图2 ",
        "2022—2023年测试集M0–M4实时报告延迟五轨对照与暴发波段预测轨迹。（A）M0（理想结算）、M1（朴素部署）、M2（原延迟感知XGBoost）、M3（独立贝叶斯Nowcasting + 结算XGBoost）与M4（贝叶斯Nowcasting + 延迟感知XGBoost）在总体、爬坡期及高峰期的WAPE（%）对比，标注城市分层14天Block Bootstrap及Holm多重检验校正结果（M3 vs. M1及M4 vs. M3均达P_holm = 0.005）；（B）测试集病例量最高城市2022年主暴发波段上，真实结算7日累计病例与M1、M3、M4实时预测轨迹对比。",
        v2_fig_dir / "V2_Figure_Nowcasting_M0_M4.png",
        6.2
    ),
    (
        "图3 ",
        "8折留一城市交叉验证（LOCO-CV）跨城市泛化性能评估（2022—2023年测试集）。（A）各留出城市及8城等权宏平均（Macro-Average）在7天持续性基线、LOCO零样本迁移（未见城市）、LOCO少样本校准（纳入1年本地数据）与8城联合上限（In-Domain Global）下的7天累计WAPE（%）对比；（B）各城市零样本迁移与1年少样本校准相对8城联合上限的迁移损耗（ΔWAPE，%）变化，突出1年少样本校准对圣保罗（Cfa）等独特气候城市的误差修复作用。",
        v2_fig_dir / "V2_Figure_LOCO_CrossCity.png",
        6.2
    ),
    (
        "图4 ",
        "U0–U4五种95%预测区间校准方法在2022—2023年独立测试集上的综合对比。（A）总体、爬坡期与高峰期经验覆盖率（%）及95% Winkler综合评分对比，水平虚线为名义95%覆盖目标，显示严格执行7天隔离的90天滚动窗口泊松共形（U3）将高峰覆盖率从U0的70.19%提升至88.42%且取得最低Winkler评分（336.84）；（B）2022年高峰暴发波段上U3（90天滚动共形，蓝色阴影）与U0（原V1分裂共形，橙色阴影）的95%预测区间包络对比。",
        v2_fig_dir / "V2_Figure_Uncertainty_U0_U4.png",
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

doc.save(out_docx)
print(f"\n完成！带高清配图与完整图注的 V2 中文手稿已生成：\n  {out_docx.resolve()}")
