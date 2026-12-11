from pathlib import Path

p = Path("scripts/v4_1_assemble_final_manuscript_en.py")
txt = p.read_text(encoding="utf-8")

# 1. 更新正文引用：3.5 节加入 Figure 7，3.6 节原 Figure 7 顺延为 Figure 8
txt = txt.replace(
    "in 2022–2023 (Table 6),",
    "in 2022–2023 (Table 6; Figure 7),"
)
txt = txt.replace(
    "rising from 4.04% to 7.07% (Figure 7),",
    "rising from 4.04% to 7.07% (Figure 8),"
)

# 2. 在文末图集中插入 Figure 7 (暴发预警图)，原 TreeSHAP 顺延为 Figure 8
old_fig7_marker = '    (\n        "Figure 7. ",\n        "Exact TreeSHAP'
new_fig7_and_8 = '''    (
        "Figure 7. ",
        "Two-tier municipal outbreak early-warning performance across 11 independent outbreak waves (2022–2023 holdout set; frozen 2010–2020 city-specific Q90 thresholds). (A) Wave-by-wave warning lead time (days prior to wave onset; positive values indicate earlier detection, red crosses denote missed waves) comparing Tier 1 preparedness alerts (E3-NB 95% upper bound: 11/11 waves detected in-cohort, 12.0-day median lead time), Tier 2 surge activation (M2 point forecast: 10/11 waves detected, 5.0-day median lead time), and Naive Deployment (M1: 9/11 waves missed). (B) Aggregate trade-offs across sensitivity, precision, false alarm rate (FAR), and wave detection rate.",
        fig_dir / "V4_1_Figure_EarlyWarning_Waves.png",
        6.2
    ),
    (
        "Figure 8. ",
        "Exact TreeSHAP'''

assert old_fig7_marker in txt, "未找到原 Figure 7 标记，请检查脚本是否已修改过。"
txt = txt.replace(old_fig7_marker, new_fig7_and_8, 1)

p.write_text(txt, encoding="utf-8")
print("Patched scripts/v4_1_assemble_final_manuscript_en.py successfully!")
