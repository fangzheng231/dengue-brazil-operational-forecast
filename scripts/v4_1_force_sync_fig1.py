import shutil
from datetime import datetime
from pathlib import Path
import pymupdf

# 1. 自动在项目目录和下载目录寻找 Figure_1_Framework_Optimized.pdf
search_roots = [Path("."), Path.home() / "Downloads", Path.home() / "Desktop"]
found = None
for r in search_roots:
    if r.exists():
        matches = list(r.rglob("Figure_1_Framework_Optimized.pdf"))
        if matches:
            found = matches[0]
            break

if not found:
    raise FileNotFoundError("未在项目目录、桌面或下载文件夹中找到 Figure_1_Framework_Optimized.pdf，请确认该文件所在路径！")

print(f"找到优化版 PDF: {found.resolve()}")

# 2. 强制覆盖投稿包和 outputs 中的 PDF
pkg_pdf = Path("Submission_Package_Dengue_Brazil_V4.0/03_Figures_Vector_PDF/Figure_1_Framework.pdf")
out_pdf = Path("outputs/figures/V4_Figure1_Framework.pdf")
if found.resolve() != pkg_pdf.resolve():
    shutil.copy2(found, pkg_pdf)
shutil.copy2(pkg_pdf, out_pdf)

# 3. 转为 300 DPI PNG 并强制覆盖两处
pix = pymupdf.open(pkg_pdf)[0].get_pixmap(dpi=300)
pkg_png = Path("Submission_Package_Dengue_Brazil_V4.0/02_Figures_PNG_300DPI/Figure_1_Framework.png")
out_png = Path("outputs/figures/V4_Figure1_Framework.png")
pix.save(pkg_png)
shutil.copy2(pkg_png, out_png)

for p in [pkg_pdf, pkg_png, out_png]:
    mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    print(f"[UPDATED] {p} | {p.stat().st_size/1024:.1f} KB | {mtime}")
