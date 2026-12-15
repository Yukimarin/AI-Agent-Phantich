"""RETENTION & CONTEXT COMPACTION — Quản trị Ngữ cảnh Liên phiên & Chống Phình Dung lượng.

Giải quyết bài toán:
1. Ngữ cảnh liên phiên được lưu cố định tại:
   - `docs/STATUS.md` (Giới hạn cứng ≤ 40 dòng, chỉ giữ trạng thái hiện tại + 2 phiên gần nhất).
   - `docs/DECISIONS.md` (Mỗi quyết định kiến trúc/nghiệp vụ đúng 1 dòng).
   - `output/<kỳ hiện tại>/ai_digest.md` (≤ 4.5KB, luôn ghi đè).
2. Chống phình dung lượng theo thời gian (Rolling 2-Period Window):
   - Chỉ giữ nguyên dạng (uncompressed) **2 kỳ gần nhất** trong `data/warehouse/` và `output/` (để đối chiếu tuần hiện tại vs tuần liền trước).
   - Các kỳ cũ hơn (> 2 tuần) được tự động nén thành 1 file `.zip` gọn nhẹ trong `legacy/archive_periods/` (giảm ~90% dung lượng) và xóa thư mục gốc khỏi `output/` và `data/warehouse/`.
"""
from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path

from pmo.config import OUTPUT_DIR, ROOT, WAREHOUSE_DIR
from pmo.publisher import ADHOC_XLSX_DIR

PERIOD_RE = re.compile(r"^\d{4}-W\d{2}$")
ARCHIVE_PERIODS_DIR = ROOT / "legacy" / "archive_periods"


def _zip_directory(src_dir: Path, zip_file: zipfile.ZipFile, arc_prefix: str) -> None:
    for p in src_dir.rglob("*"):
        if p.is_file():
            rel = p.relative_to(src_dir)
            zip_file.write(p, Path(arc_prefix) / rel)


def enforce_retention(keep_recent: int = 2) -> dict[str, object]:
    """Giữ lại `keep_recent` kỳ gần nhất; nén các kỳ cũ hơn vào `legacy/archive_periods/`."""
    ARCHIVE_PERIODS_DIR.mkdir(parents=True, exist_ok=True)
    ADHOC_XLSX_DIR.mkdir(parents=True, exist_ok=True)

    wh_periods = {d.name for d in WAREHOUSE_DIR.iterdir() if d.is_dir() and PERIOD_RE.match(d.name)} if WAREHOUSE_DIR.exists() else set()
    out_periods = {d.name for d in OUTPUT_DIR.iterdir() if d.is_dir() and PERIOD_RE.match(d.name)} if OUTPUT_DIR.exists() else set()
    all_periods = sorted(wh_periods | out_periods)

    if len(all_periods) <= keep_recent:
        return {"kept": all_periods, "archived": []}

    kept = all_periods[-keep_recent:]
    to_archive = all_periods[:-keep_recent]
    archived: list[str] = []

    for period in to_archive:
        # Bảo toàn các file Excel đột xuất trong kỳ cũ trước khi nén
        out_p = OUTPUT_DIR / period
        if out_p.exists():
            for xlsx in out_p.rglob("*.xlsx"):
                dst = ADHOC_XLSX_DIR / xlsx.name
                if not dst.exists():
                    shutil.copy2(xlsx, dst)

        zip_path = ARCHIVE_PERIODS_DIR / f"{period}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            wh_p = WAREHOUSE_DIR / period
            if wh_p.exists():
                _zip_directory(wh_p, zf, f"warehouse/{period}")
            if out_p.exists():
                _zip_directory(out_p, zf, f"output/{period}")

        if (WAREHOUSE_DIR / period).exists():
            shutil.rmtree(WAREHOUSE_DIR / period)
        if out_p.exists():
            shutil.rmtree(out_p)
        archived.append(period)

    return {"kept": kept, "archived": archived}

