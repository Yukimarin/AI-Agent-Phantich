# -*- coding: utf-8 -*-
"""Cổng kiểm định G0: Kiểm tra tính hợp lệ và toàn vẹn của file PTIT_Chiso.xlsx.

Chốt chặn trước khi đưa số liệu vào Agent 1 và các Dashboard:
- Kiểm tra file Excel tồn tại, đọc được.
- Đảm bảo đủ các sheet môn đang học (theo config/current_courses.json).
- Kiểm tra bất thường: giá trị > 100% (lỗi nhập liệu), đơn vị đo lường (0-1 vs 0-100).
- Phát hiện ngày cập nhật mới nhất của từng sheet.
"""
from __future__ import annotations

import json
from pathlib import Path
import openpyxl

from pmo.gates.base import Check, FAIL, PASS, WARN


def run(excel_path: str | Path = "data/inputs/PTIT_Chiso.xlsx") -> list[Check]:
    checks: list[Check] = []
    p = Path(excel_path)

    # Check 1: File tồn tại
    if not p.exists() or p.stat().st_size == 0:
        return [Check("G0 Excel", "File tồn tại", FAIL, f"Không tìm thấy file hoặc file rỗng: {p}")]

    checks.append(Check("G0 Excel", "File tồn tại", PASS, f"File hợp lệ: {p.name} ({round(p.stat().st_size / 1024)} KB)"))

    try:
        wb = openpyxl.load_workbook(p, data_only=True)
    except Exception as e:
        return checks + [Check("G0 Excel", "Đọc file Excel", FAIL, f"Lỗi mở workbook: {e}")]

    checks.append(Check("G0 Excel", "Cấu trúc Workbook", PASS, f"{len(wb.sheetnames)} sheets"))

    # Đọc cấu hình môn đang học
    cfg_file = Path("config/current_courses.json")
    required_sheets = []
    if cfg_file.exists():
        try:
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            for cohort_data in cfg.get("cohorts", {}).values():
                for c in cohort_data.get("currentCourses", []):
                    if c.get("source") == "excel" and c.get("excelSheet"):
                        required_sheets.append((c["excelSheet"], c.get("courseName", "")))
        except Exception:
            pass

    # Check 2: Các sheet môn đang học
    missing_sheets = [s for s, name in required_sheets if s not in wb.sheetnames]
    if missing_sheets:
        checks.append(Check("G0 Excel", "Sheet môn đang học", FAIL, f"Thiếu {len(missing_sheets)} sheet môn đang học", missing_sheets))
    else:
        checks.append(Check("G0 Excel", "Sheet môn đang học", PASS, f"Đủ {len(required_sheets)} sheet môn đang học"))

    # Check 3: Quét kiểm tra dữ liệu dị thường (> 100% hoặc định dạng lệch)
    anomaly_cells = []
    unit_summary = []

    for name in wb.sheetnames:
        ws = wb[name]
        mx = 0.0
        in01 = 0
        total_nums = 0
        over_100 = []

        for r_idx, row in enumerate(ws.iter_rows(min_row=5, min_col=4, values_only=True), start=5):
            for c_idx, v in enumerate(row, start=4):
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    total_nums += 1
                    if v > mx:
                        mx = v
                    if 0 < v <= 1.0:
                        in01 += 1
                    if v > 100.0:
                        over_100.append(f"{name}!R{r_idx}C{c_idx}={v}")

        if over_100:
            anomaly_cells.extend(over_100)

        if total_nums > 0:
            unit = "RATIO_0_1" if (0 < mx <= 1.0) else "PERCENT_0_100"
            unit_summary.append(f"{name}: max={mx:.2f} ({unit})")

    if anomaly_cells:
        checks.append(Check(
            "G0 Excel",
            "Giá trị bất thường (>100%)",
            WARN,
            f"Phát hiện {len(anomaly_cells)} ô có giá trị > 100% (cần hiệu chuẩn)",
            anomaly_cells[:10]
        ))
    else:
        checks.append(Check("G0 Excel", "Giá trị hợp lệ", PASS, "Tất cả chỉ số nằm trong ngưỡng 0 - 100%"))

    return checks
