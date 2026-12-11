from pathlib import Path

src = Path("scripts/v4_1_assemble_final_manuscript_en.py")
dst = Path("scripts/v4_2_assemble_final_manuscript_en.py")
txt = src.read_text(encoding="utf-8")

def must_replace(text, old, new, tag):
    assert old in text, f"[ERROR] 未找到替换目标: {tag}"
    return text.replace(old, new, 1)

# 1. 输出文件名升级至 V4.2，并清理旧版 V4.1
txt = must_replace(
    txt,
    'pkg_ms_v41 = pkg_dir / "Manuscript_Dengue_Forecasting_Brazil_V4.1.docx"\npkg_ms_old = pkg_dir / "Manuscript_Dengue_Forecasting_Brazil_V4.0.docx"',
    'pkg_ms_v41 = pkg_dir / "Manuscript_Dengue_Forecasting_Brazil_V4.2.docx"\npkg_ms_old = pkg_dir / "Manuscript_Dengue_Forecasting_Brazil_V4.1.docx"',
    "pkg_ms paths"
)
txt = must_replace(
    txt,
    'out_path = rep_dir / "Full_Manuscript_Dengue_Brazil_V4.1_EN.docx"',
    'out_path = rep_dir / "Full_Manuscript_Dengue_Brazil_V4.2_EN.docx"',
    "out_path"
)

# 2. 2.6 节补充顺序计算与非严格有限样本保证声明
txt = must_replace(
    txt,
    'and E6-NB (1-year few-shot retraining with online local calibration)."',
    'and E6-NB (1-year few-shot retraining with online local calibration). We also evaluated Nowcast-Adjusted 7-Day Persistence paired with Poisson (B1-U3) and NB-inspired (B1-U7) conformal calibration. Because nonconformity scores are updated sequentially upon label maturity under serial dependence and delayed feedback, we do not claim formal finite-sample split-conformal coverage guarantees."',
    "Section 2.6"
)

# 3. 3.4 节按三层逻辑重写并写入 B1-U7 与 4 组配对 95% CI
old_34 = (
    '    "Negative-binomial-inspired adaptive residual scaling (U7) substantially reduced peak-phase undercoverage and improved interval scores across every operational scenario without width explosion. On settled M0, U7 raised Peak coverage to 95.51% (+20.26 pp vs. U3, 95% CI +14.27 to +26.57) and lowered Winkler_95 to 320.54 (-103.99, -172.57 to -49.59; median width 94.59). On end-to-end real-time M2 (E3-NB), Peak coverage increased from 74.10% to 92.19% (+18.09 pp, +11.78 to +26.32) and Winkler_95 fell by -318.87 (-551.23 to -155.57) to 492.31 (E4-NB: 91.61% Peak, Winkler_95 = 475.10). On held-out municipalities under real-time delays, true zero-shot source-city calibration (E5-NB-Global) achieved 91.96% overall coverage, 89.58% Peak coverage, compact median width (105.69), and the lowest cross-city Winkler_95 (459.92). Zero-shot model transfer with online local calibration (E5-NB-Local) further lifted Peak coverage to 93.63% (overall 90.04%) at the expense of wider intervals (median width 127.08, Winkler_95 = 554.47), while 1-year few-shot local calibration (E6-NB) achieved the highest Ramp-up coverage (91.24%, Peak 89.58%, Winkler_95 = 502.86)."'
)
new_34 = (
    '    "Negative-binomial-inspired adaptive residual scaling (U7) improved peak-phase coverage and interval scores across three operational tiers. First, for in-domain real-time forecasting, E3-NB raised Peak coverage from 74.10% (E3) to 92.19% (+18.09 pp, 95% CI +11.78 to +26.32) and reduced Winkler_95 by -318.87 (-551.23 to -155.57) to 492.31 (settled M0+U7: 95.51% Peak, Winkler_95 = 320.54). Critically, although Nowcast-Adjusted Persistence with U7 (B1-U7) reached 97.97% Peak coverage, it required substantially wider intervals (mean width 525.66 vs. 342.86 for E3-NB); E3-NB significantly outperformed B1-U7 in Winkler_95 (-130.92, 95% CI -213.17 to -55.42, p_raw = 0.001) and median width (-22.94, -36.64 to -11.61, p_raw = 0.001). Second, for spatial cold-start calibration on held-out municipalities, source-city calibration (E5-NB-Global) significantly outperformed E5-Pois across overall coverage (+6.66 pp, +4.45 to +8.82), Peak coverage (+24.17 pp, +15.91 to +32.55; 89.58% vs. 65.41%), and Winkler_95 (-331.08, -510.42 to -195.37; 459.92 vs. 791.00; all p_raw = 0.001). Third, for online local adaptation, transitioning to E5-NB-Local yielded a non-significant Peak coverage increase (+4.05 pp, -1.48 to +9.83, p_raw = 0.174; 93.63%) while significantly widening median intervals (+21.39, +4.36 to +35.47, p_raw = 0.012) and increasing Winkler_95 (+94.56, +37.19 to +157.95, p_raw = 0.001). Appending 1 year of local training data (E6-NB) significantly improved Ramp-up coverage over E5-NB-Local (+6.33 pp, +0.25 to +13.53, p_raw = 0.048; 91.24%) and reduced Winkler_95 (-51.61, -83.93 to -16.83, p_raw = 0.006; 502.86)."'
)
txt = must_replace(txt, old_34, new_34, "Section 3.4")

# 4. 3.5 节补充 B1 Point 与 B1-U7 预警对照
txt = must_replace(
    txt,
    'These complementary operating points demonstrate potential utility for a two-tier early-warning protocol."',
    'By contrast, Nowcast-Adjusted Persistence (B1) point forecasts provided zero median lead time (0.0 d; mean 0.3 d; 84.48% sensitivity), and B1-U7 upper bounds inflated the false alarm rate to 12.09% (52.91% precision). These complementary operating points demonstrate potential utility for a two-tier early-warning protocol."',
    "Section 3.5"
)

# 5. 3.6 节补充气象消融结算数据边界说明
txt = must_replace(
    txt,
    'with no significant difference versus W4 (23.29%; +0.60 pp, -0.38 to +1.64, p_holm = 0.524)."',
    'with no significant difference versus W4 (23.29%; +0.60 pp, -0.38 to +1.64, p_holm = 0.524). Because these meteorological ablations were conducted on finalized surveillance records, their findings should not be directly extrapolated to severely right-truncated real-time streams."',
    "Section 3.6"
)

# 6. 4.1 节修正讨论表述（用 E3-NB vs B1-U7 实测证据替代原断言）
old_41 = (
    'Beyond point accuracy, however, the global delay-aware M2 architecture provides a unified foundation for cross-city generalization (E5/E6), overdispersion-scaled probabilistic intervals (E3-NB/E5-NB), and two-tier outbreak early warning that simple persistence rules cannot natively support.'
)
new_41 = (
    'Although conformal calibration can also be applied to persistence baselines, paired evaluation revealed clear operational advantages for delay-aware M2: E3-NB achieved significantly sharper intervals and lower Winkler_95 than B1-U7 (-130.92, p = 0.001), M2 point forecasts delivered a 5.0-day median warning lead time versus 0.0 days for B1 persistence, and E3-NB upper bounds substantially reduced false alarms compared with B1-U7 (FAR 7.59% vs. 12.09%).'
)
txt = must_replace(txt, old_41, new_41, "Section 4.1")

# 7. 4.3 节微调三层校准路径表述
old_43 = (
    'Importantly, true zero-shot source-city calibration (E5-NB-Global) achieved 91.96% overall coverage, 89.58% Peak coverage, and the best cross-city Winkler_95 (459.92), demonstrating that newly onboarded municipalities can obtain reliable initial uncertainty bounds before accumulating local matured residuals, and subsequently transition to online local calibration (E5-NB-Local or E6-NB) while balancing coverage against interval sharpness.'
)
new_43 = (
    'Structuring calibration across three operational stages—in-domain (E3-NB), spatial cold-start (E5-NB-Global), and local adaptation (E5-NB-Local / E6-NB)—clarifies deployment pathways. Notably, E5-NB-Global significantly outperformed E5-Pois (Winkler_95 -331.08, p = 0.001) and achieved significantly better interval sharpness than E5-NB-Local (Winkler_95 -94.56, p = 0.001), indicating that source-city pooling is not merely a cold-start fallback but a strong sharpening strategy before local retraining (E6-NB) becomes available.'
)
txt = must_replace(txt, old_43, new_43, "Section 4.3")

# 8. Table 5 补入 B1-U3 / B1-U7 并更新 Notes
old_t5_anchor = '        ["In-Domain Real-Time Right-Truncated Tracks (M2 & M4, 35-day Embargo)"],'
new_t5_rows = (
    '        ["In-Domain Real-Time Right-Truncated Tracks (B1, M2 & M4, 35-day Embargo)"],\n'
    '        ["B1-U3: Nowcast-Adj Persist + Pois (35d)", "87.64%", "70.32%", "82.05%", "298.53", "134.50", "666.36", "Real-time persistence Poisson control"],\n'
    '        ["B1-U7: Nowcast-Adj Persist + NB (35d)",   "91.58%", "90.51%", "97.97%", "525.66", "131.12", "623.23", "Wider than E3-NB (Wink +130.92, p=0.001)"],'
)
txt = must_replace(txt, old_t5_anchor, new_t5_rows, "Table 5 B1 rows")
txt = must_replace(
    txt,
    'bold_rows=[5, 8, 13, 14, 15], subheader_rows=[0, 6, 11],',
    'bold_rows=[5, 10, 15, 16, 17], subheader_rows=[0, 6, 13],',
    "Table 5 row indices"
)
txt = must_replace(
    txt,
    '"E5-NB-Global uses only the 7 source cities\' matured M2 residuals (zero target-city labels); E5-NB-Local and E6-NB update sequentially using matured local residuals under the 35-day embargo."',
    '"Paired 14-day block bootstrap (B = 1,000) Winkler_95 contrasts: E3-NB − B1-U7 = −130.92 (−213.17 to −55.42, p = 0.001); E5-NB-Global − E5-Pois = −331.08 (−510.42 to −195.37, p = 0.001); E5-NB-Local − E5-NB-Global = +94.56 (+37.19 to +157.95, p = 0.001); E6-NB − E5-NB-Local = −51.61 (−83.93 to −16.83, p = 0.006)."',
    "Table 5 notes"
)

# 9. Table 6 补入 B1 Point 与 B1-U7 Upper Bound
old_t6_anchor = '        ["M3 Point (Plug-in Bayes Nowcast)",           "77.73%", "73.31%", "3.87%", "0.850", "0 / 11", "5.0 d",  "4.0 d"],'
new_t6_rows = (
    '        ["B1 Point (Nowcast-Adj Persistence)",         "84.48%", "77.98%", "3.26%", "0.924", "0 / 11", "0.0 d",  "0.3 d"],\n'
    '        ["B1-U7 Upper Bound (35d NB-MoM)",             "99.28%", "52.91%", "12.09%","0.936", "0 / 11", "13.0 d", "10.9 d"],\n'
    '        ["M3 Point (Plug-in Bayes Nowcast)",           "77.73%", "73.31%", "3.87%", "0.850", "0 / 11", "5.0 d",  "4.0 d"],'
)
txt = must_replace(txt, old_t6_anchor, new_t6_rows, "Table 6 B1 rows")
txt = must_replace(
    txt,
    'bold_rows=[3, 5], col_widths=[2.02,',
    'bold_rows=[5, 7], col_widths=[2.02,',
    "Table 6 bold_rows"
)

# 10. 更新 Figure 4, 5, 6 图注以匹配新版 V4.2 图表
txt = must_replace(
    txt,
    '"Five-track pseudo-prospective reporting-delay benchmark (M0–M4) and real-time outbreak trajectories on the 2022–2023 holdout set. (A) Overall, Ramp-up, and Peak WAPE (%) across M0–M4 with city-stratified 14-day block bootstrap Holm-adjusted significance on MAE (M3 vs. M1 and M4 vs. M3: p_holm = 0.005; M4 vs. M2: p_holm = 0.968). (B) Observed settled 7-day cumulative cases versus M1 (Naive), M3 (Bayesian Nowcast), and M4 (Nowcast + Delay-Aware) trajectories during the 2022 outbreak wave."',
    '"Pseudo-prospective reporting-delay tracks (M0–M4) and real-time persistence baselines on the 2022–2023 holdout set. (A) Overall Micro-WAPE (with 95% block bootstrap CIs) and Epidemic Peak WAPE (%) across M0–M4, Raw Real-Time Persistence (53.37%), and Nowcast-Adjusted Persistence (B1: 25.33%). (B) Observed settled 7-day cumulative cases versus M2 (Delay-Aware XGBoost), B1 (Nowcast-Adjusted Persistence), and M1 (Naive Deployment) during the 2022 outbreak wave."',
    "Figure 4 legend"
)
txt = must_replace(
    txt,
    '"8-fold leave-one-city-out cross-validation (LOCO-CV) cross-city generalization performance (2022–2023 holdout set). (A) City-level and Macro-Average 7-day WAPE (%) comparing 7-day Persistence, LOCO Zero-Shot model transfer, LOCO Few-Shot (1-year retraining), and the In-Domain Global benchmark. (B) Transfer gap relative to the In-Domain benchmark (Δ WAPE, %), highlighting inter-city heterogeneity and 1-year few-shot recovery in São Paulo (Cfa)."',
    '"8-fold leave-one-city-out cross-validation (LOCO-CV) spatial transfer and 1-year local adaptation under finalized and real-time surveillance (2022–2023 holdout set). (A) City-level and pooled zero-shot transfer gaps (Δ WAPE, pp, with 95% CIs) under finalized (LOCO − M0) versus real-time right-truncated surveillance (E5 − M2). (B) Real-time 1-year few-shot adaptation effect (E6 − E5, pp, with 95% CIs; pooled −1.38 pp, p_holm = 0.030), showing substantial gains in Manaus (−12.86 pp) and São Paulo (−10.22 pp) alongside heterogeneity in Recife (+7.84 pp)."',
    "Figure 5 legend"
)
txt = must_replace(
    txt,
    '"End-to-end 95% prediction interval calibration under the 35-day operational label-availability embargo (2022–2023 holdout set). (A) Overall, Ramp-up, and Peak empirical coverage (%) alongside 95% Winkler scores comparing static split conformal (E0), quantile/CQR methods (U1, U2), Poisson rolling conformal (U3), and negative-binomial-inspired adaptive residual scaling (U7) across settled (M0+U7: 95.5% Peak) and real-time delay-aware (E3-NB: 92.2% Peak) tracks. (B) End-to-end real-time 95% interval envelopes comparing E3-NB (M2 + U7 35d, blue shading) against E3 (M2 + U3 35d, orange shading) during the 2022 outbreak wave."',
    '"End-to-end 95% prediction interval calibration trade-offs under the 35-day operational label-availability embargo (2022–2023 holdout set). (A) Epidemic Peak-phase empirical coverage (%) versus 95% Winkler interval score across in-domain (M0, B1, M2, M4) and held-out municipality (E5, E6) tracks, illustrating the coverage–sharpness advantage of NB-scaled conformal (U7) and source-city cold-start calibration (E5-NB-Global) over Poisson conformal (U3) and persistence (B1-U7). (B) Real-time 95% interval envelopes comparing E3-NB, E3 (Poisson), and the wider B1-U7 upper bound during the 2022 outbreak wave."',
    "Figure 6 legend"
)

dst.write_text(txt, encoding="utf-8")
print(f"Generated {dst} successfully!")
