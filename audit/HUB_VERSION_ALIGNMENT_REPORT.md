# Latest Manuscript vs. Frozen Repository Version Alignment Map
- Hub generated: `2026-12-17 10:29:39`
- Locked Manuscript: `01_Manuscript_and_Appendix/Dengue_LDH_submission_optimized_manuscript_verified.docx`
- Locked Appendix:   `01_Manuscript_and_Appendix/Dengue_LDH_submission_optimized_appendix_verified.docx`
- Frozen Code Release: `v1.1-submission-audited` (`7ce7729caf5ba57b678dae40e2779c3961f113e7`)

> **说明**：`03_Code_Frozen_7ce7729/docs/TABLE_FIGURE_MAPPING.csv` 记录的是重构前的 7 主图命名；**投稿一律以本表与 `02_Figures_Exact_Match/` 为准**。

| 最新稿件图号 | Hub 精确文件（与定稿 Word 字节一致） | 冻结仓库历史图号 / 对应数据与脚本 |
| :--- | :--- | :--- |
| **Figure 1** | `02_Figures_Exact_Match/Figure_1.png` | 原 Fig 2（已手动更新为 `2010–2025 / 2,965,270 / 14 weather / Visible-U7` 架构图） |
| **Figure 2** | `02_Figures_Exact_Match/Figure_2.png` | 原 Fig 3 (`predictions_2022_2023_notification.csv`, 统一 14-d 同步 CI) |
| **Figure 3** | `02_Figures_Exact_Match/Figure_3.png` | 原 Fig 6 (`plot_early_warning_waves.py`, 2022–23 11 波次 Q90 + Std 35-d U7) |
| **Figure 4** | `02_Figures_Exact_Match/Figure_4.png` | 原 Fig 7 (`predictions_2024_2025_notification.csv`, Visible-U7 & Native DT_DIGITA) |
| **Figure S1** | `02_Figures_Exact_Match/Figure_S1.png` | 日步长衰减 `t+1..t+7` 与 2022–23 代表城市轨迹 |
| **Figure S2** | `02_Figures_Exact_Match/Figure_S2.png` | 右截断恢复、实验室确诊（CRITERIO=1）与 Q85 敏感性 (`step11_generate_figures.py`) |
| **Figure S3** | `02_Figures_Exact_Match/Figure_S3.png` | 8 城市空间分布与气候区 (`step11c_generate_map_figure.py`) |
| **Figure S4** | `02_Figures_Exact_Match/Figure_S4.png` | TreeSHAP 归因漂移（Week 1 vs Week 2） |
| **Figure S5** | `02_Figures_Exact_Match/Figure_S5.png` | 2024 三城市轨迹（已修正子图标题 `2024 Peak:` → `2024 Total:`；次要 Standard-U7 诊断） |
| **Figure S6** | `02_Figures_Exact_Match/Figure_S6.png` | 原 Fig 1/2 (`clean_confirmed_events_2010_2025.parquet`, 2010–23 发病率与延迟 ECDF) |
| **Figure S7** | `02_Figures_Exact_Match/Figure_S7.png` | 原 Fig 4 (`e5_e6_realtime_loco_city.csv`, 8 折 LOCO 空间迁移) |
| **Figure S8** | `02_Figures_Exact_Match/Figure_S8.png` | 原 Fig 5 (`predictions_visible_u7_2022_2023.csv`, 2022–23 Visible-U3 vs Visible-U7) |

## Hub 自检结果 (6/6 PASS)
- **[PASS]** `Latest_Manuscript_Version_Lock`: 全部最新修订生效, m:oMath=5/5
- **[PASS]** `Latest_Appendix_Version_Lock`: 全部最新修订生效, m:oMath=9/9
- **[PASS]** `Figures_12_Exact_Byte_Match`: 主图4/4 + 附图8/8 与定稿 Word 逐字节一致; Figure_S5=已修标题版(True)
- **[PASS]** `Data_Integrity_Version_Lock`: SINAN=16/16 SHA-256匹配, Weather=16份, Processed=3/3行数精确匹配
- **[PASS]** `Predictions_Match_Table1`: 2022-23 M2=24.14% (n=5784) | 2024-25 M2=27.24%, NB-GLM=24.23%, B1=24.87% (n=5792)
- **[PASS]** `Frozen_Code_Commit_7ce7729`: 经 git archive 7ce7729 干净导出 code=61, audit=14/14
