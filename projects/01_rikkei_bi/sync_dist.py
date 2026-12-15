"""Đồng bộ 4 file HTML sạch của Dự án con 1 (BI) sang `projects/01_rikkei_bi/dist/`.

Đảm bảo nguồn deploy cho BGĐ / GitHub Pages tuyệt đối chỉ chứa 4 file BI sạch, không bao giờ chứa KPI/Lương/Chấm công.
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / "output" / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "HTML_Dashboards"
DIST_DIR = ROOT / "projects" / "01_rikkei_bi" / "dist"

CLEAN_BI_FILES = [
    "00_Cong_Bao_Cao_QLDT.html",
    "01_He_Dai_Han_PTIT.html",
    "02_He_Ngan_Han.html",
    "05_Bang_Chi_So_Sau_Diem_Danh_AI_Report.html",
]


def sync_bi_dist() -> list[Path]:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    for name in CLEAN_BI_FILES:
        src = SRC_DIR / name
        if src.exists():
            dst = DIST_DIR / name
            shutil.copy2(src, dst)
            copied.append(dst)
    # Bản index.html trỏ thẳng vào 00_Cong_Bao_Cao_QLDT.html cho tiện mở trên trình duyệt / GitHub Pages
    idx_src = SRC_DIR / "00_Cong_Bao_Cao_QLDT.html"
    if idx_src.exists():
        shutil.copy2(idx_src, DIST_DIR / "index.html")
    return copied


if __name__ == "__main__":
    outs = sync_bi_dist()
    print(f"OK synced {len(outs)} BI files -> {DIST_DIR}")
