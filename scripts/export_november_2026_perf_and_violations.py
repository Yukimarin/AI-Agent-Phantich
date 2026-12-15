# -*- coding: utf-8 -*-
"""Xuất Workbook Excel chuẩn hóa: Báo cáo Hiệu suất & Vi phạm GV/TG Tháng 11/2026 (01/11 - 30/11/2026)."""
from __future__ import annotations

import json
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(r"c:\Users\DELL\Desktop\AI-Agent\AI_PhantichchisoDT")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def norm_vn(s: str | None) -> str:
    if not s:
        return ""
    s = " ".join(str(s).strip().lower().split()).replace("đ", "d")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    if s in ("luu xuan hoang nguyen", "xuan nguyen"):
        return "luu hoang xuan nguyen"
    return s


def main() -> None:
    wl_full = json.loads((ROOT / "data/processed/worklane_audit_nov_full.json").read_text(encoding="utf-8"))
    wl_0123 = json.loads((ROOT / "data/processed/worklane_audit_nov_01_23.json").read_text(encoding="utf-8"))
    cap_mat = json.loads((ROOT / "data/processed/capacity_matrix_data.json").read_text(encoding="utf-8"))
    nov_viols = json.loads((ROOT / "data/processed/november_2026_gvtg_violations.json").read_text(encoding="utf-8"))

    # Group violations by normalized staff name
    v_by_staff: dict[str, Counter] = defaultdict(Counter)
    v_meta: dict[str, dict] = {}
    for v in nov_viols:
        nk = norm_vn(v.get("Instructor"))
        err = v.get("Error", "")
        cat = v.get("Category", "")
        v_by_staff[nk][err] += 1
        v_by_staff[nk][cat] += 1
        v_by_staff[nk]["TOTAL"] += 1
        if err == "WL-DAILY-LOG-MISSING" and str(v.get("Date", "")) <= "2026-11-23":
            v_by_staff[nk]["WL_MISS_01_23"] += 1
        v_meta[nk] = v

    wb = openpyxl.Workbook()
    thin = Side(style="thin", color="CBD5E1")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill("solid", fgColor="1E3A8A")
    sub_fill = PatternFill("solid", fgColor="EFF6FF")
    tot_fill = PatternFill("solid", fgColor="FEF3C7")
    hdr_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    title_font = Font(name="Arial", size=13, bold=True, color="0F172A")
    bold_font = Font(name="Arial", size=10, bold=True, color="0F172A")
    reg_font = Font(name="Arial", size=10, color="0F172A")

    def style_table(ws, header_row: int, max_col: int):
        for c in range(1, max_col + 1):
            cell = ws.cell(header_row, c)
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = bdr
        ws.row_dimensions[header_row].height = 30
        for r in range(header_row + 1, ws.max_row + 1):
            for c in range(1, max_col + 1):
                cell = ws.cell(r, c)
                cell.border = bdr
                if cell.font == openpyxl.styles.Font():
                    cell.font = reg_font
        for c in range(1, max_col + 1):
            col_l = get_column_letter(c)
            max_len = max((len(str(ws.cell(r, c).value or "")) for r in range(header_row, min(ws.max_row + 1, 150))), default=12)
            ws.column_dimensions[col_l].width = min(max(max_len + 4, 12), 48)

    # --------------------------------------------------------------------------
    # SHEET 1: 01_Tong_Hop_Theo_Khoi_T11
    # --------------------------------------------------------------------------
    ws1 = wb.active
    ws1.title = "01_Tong_Hop_Theo_Khoi_T11"
    ws1["A1"] = "BÁO CÁO TỔNG HỢP HIỆU SUẤT WORKLANE & VI PHẠM GV/TG THEO KHỐI — THÁNG 11/2026 (01/11 – 30/11/2026)"
    ws1["A1"].font = title_font
    ws1["A2"] = "Định mức chuẩn Tháng 11: 21 ngày làm việc (168h/NS) | Đối sánh song song giai đoạn 01/11 – 23/11 (16 ngày = 128h/NS, trước khi sụt giảm nộp báo cáo từ 24/11)"
    ws1["A2"].font = Font(name="Arial", size=10, italic=True, color="475569")

    h1 = [
        "Khối / Phòng ban", "Leader phụ trách", "Số NS (trừ Leader)",
        "Định mức T11 (21 ngày - h)", "Giờ Khai báo T11 (h)", "% Đạt Công suất (21 ngày)",
        "% Đạt Công suất (01-23/11, 16 ngày)", "Giờ Chuẩn KPI Master (h)", "Hiệu suất Thực chất (%)",
        "Giờ Dôi dư (+h)", "Lỗi LMS/QLĐT T11", "Lỗi Quên BC Ngày T11", "Lỗi Vượt Barem / Trễ Task T11", "Tổng Vi phạm T11"
    ]
    ws1.append([])
    ws1.append(h1)

    mat_full = cap_mat["nov_full"]
    mat_0123 = {r["group"]: r for r in cap_mat["nov_01_23"]["rows"]}

    # Count violations by department group
    dept_v = defaultdict(Counter)
    for v in nov_viols:
        dg = v.get("DeptGroup") or v.get("Group") or "Khác"
        dept_v[dg][v["Category"]] += 1
        dept_v[dg][v["Error"]] += 1
        dept_v[dg]["TOTAL"] += 1

    for r in mat_full["rows"]:
        g = r["group"]
        r23 = mat_0123.get(g, {})
        dv = dept_v[g]
        ws1.append([
            g, r["leader"], r["staff_count"],
            r["cap_40h"], r["declared_hours"], r["pct_40h"],
            r23.get("pct_40h", 0.0), r["standard_master"], r["real_efficiency"],
            r["excess_hours"], dv["QLDT"], dv["WL-DAILY-LOG-MISSING"],
            dv["WL-OVER-BAREM"] + dv["WL-TASK-OVERDUE"], dv["TOTAL"]
        ])

    tot_s = mat_full["total_summary"]
    tot_23 = cap_mat["nov_01_23"]["total_summary"]
    tot_qldt = sum(1 for v in nov_viols if v["Category"] == "QLDT")
    tot_miss = sum(1 for v in nov_viols if v["Error"] == "WL-DAILY-LOG-MISSING")
    tot_ov = sum(1 for v in nov_viols if v["Error"] in ("WL-OVER-BAREM", "WL-TASK-OVERDUE"))
    ws1.append([
        "TOÀN TRUNG TÂM ĐÀO TẠO", tot_s["leader"], tot_s["staff_count"],
        tot_s["cap_40h"], tot_s["declared_hours"], tot_s["pct_40h"],
        tot_23["pct_40h"], tot_s["standard_master"], tot_s["real_efficiency"],
        tot_s["excess_hours"], tot_qldt, tot_miss, tot_ov, len(nov_viols)
    ])
    for c in range(1, len(h1) + 1):
        ws1.cell(ws1.max_row, c).fill = tot_fill
        ws1.cell(ws1.max_row, c).font = bold_font
    style_table(ws1, 4, len(h1))

    # --------------------------------------------------------------------------
    # SHEET 2: 02_Hieu_Suat_Va_Loi_Nhan_Su_T11
    # --------------------------------------------------------------------------
    ws2 = wb.create_sheet("02_Hieu_Suat_Va_Loi_NS_T11")
    ws2["A1"] = "BẢNG ĐÁNH GIÁ CHI TIẾT HIỆU SUẤT WORKLANE & LỖI VI PHẠM TỪNG NHÂN SỰ — THÁNG 11/2026"
    ws2["A1"].font = title_font
    ws2.append([])
    h2 = [
        "STT", "Họ và Tên", "Vai trò", "Rank", "Khối / Phòng ban", "Cơ sở",
        "Ngày nộp BC (trên 21 ngày)", "Tỷ lệ nộp BC T11 (%)", "Tỷ lệ nộp BC 01-23/11 (%)",
        "Giờ khai báo T11 (h)", "Định mức T11 (h)", "% Công suất (21 ngày)", "% Công suất (01-23/11)",
        "Giờ chuẩn Master (h)", "Hiệu suất Master (%)", "Giờ dôi dư (+h)",
        "Thiếu/Trễ Record & Tài liệu", "Chấm BTVN Trễ/Tồn", "Chấm Gộp <30s / Sửa TT COMPLETED",
        "Đơn phép Trễ/Bỏ sót", "Tổng Lỗi LMS/QLĐT",
        "Quên BC Ngày T11", "Trễ Task / Vượt Barem WL", "Tổng Lỗi Worklane", "TỔNG VI PHẠM T11"
    ]
    ws2.append(h2)

    # Combine 33 active staff + 5 Leaders
    all_staff_entries = []
    s23_map = wl_0123.get("staff_details", {})
    l23_map = wl_0123.get("leader_details", {})
    for k, s in wl_full.get("staff_details", {}).items():
        all_staff_entries.append((s, s23_map.get(k, {}), False))
    for k, s in wl_full.get("leader_details", {}).items():
        all_staff_entries.append((s, l23_map.get(k, {}), True))

    all_staff_entries.sort(key=lambda x: (x[0].get("group", ""), 0 if x[2] else 1, -x[0].get("pct_target", 0)))

    for idx, (s, s23, is_leader) in enumerate(all_staff_entries, 1):
        nk = norm_vn(s["name"])
        vc = v_by_staff[nk]
        dec_h = s.get("total_declared_hours", 0.0)
        std_h = s.get("total_standard_hours", 0.0)
        real_eff = round(std_h / dec_h * 100, 1) if dec_h > 0 else 0.0
        doc_err = vc["QLDT-DOC-MISSING"] + vc["QLDT-RECORD-MISSING"] + vc["QLDT-DOC-LATE"]
        ex_late_miss = vc["QLDT-EX-MISSING"] + vc["QLDT-EX-LATE"]
        ex_bulk_ov = vc["QLDT-EX-BULK"] + vc["QLDT-EX-OVERRIDE"]
        lv_err = vc["QLDT-LEAVE-PENDING"] + vc["QLDT-LEAVE-LATE"]
        wl_miss = vc["WL-DAILY-LOG-MISSING"]
        wl_other = vc["WL-TASK-OVERDUE"] + vc["WL-OVER-BAREM"]

        ws2.append([
            idx, s["name"], s["role"], s["rank"], s["group"], s["campus"],
            f"{s['reported_days']}/{s['expected_days']}" if not is_leader else f"{s['reported_days']}/21 (Leader)",
            s["compliance_rate"], s23.get("compliance_rate", 0.0),
            dec_h, s["target_hours"] if not is_leader else 168.0,
            s["pct_target"], s23.get("pct_target", 0.0),
            std_h, real_eff, s["excess_hours"],
            doc_err, ex_late_miss, ex_bulk_ov, lv_err, vc["QLDT"],
            wl_miss, wl_other, vc["WORKLANE"], vc["TOTAL"]
        ])
        if is_leader:
            for c in range(1, len(h2) + 1):
                ws2.cell(ws2.max_row, c).fill = sub_fill
    style_table(ws2, 3, len(h2))

    # --------------------------------------------------------------------------
    # SHEET 3: 03_Chi_Tiet_Loi_LMS_QLDT_T11
    # --------------------------------------------------------------------------
    ws3 = wb.create_sheet("03_Chi_Tiet_Loi_LMS_QLDT_T11")
    ws3["A1"] = "DANH SÁCH CHI TIẾT LỖI VI PHẠM TRÊN HỆ THỐNG LMS / QLĐT — THÁNG 11/2026 (01/11 – 30/11/2026)"
    ws3["A1"].font = title_font
    ws3.append([])
    h3 = ["STT", "Ngày", "Khối", "Nhân sự phụ trách", "Vai trò", "Rank", "Lớp", "Môn học", "Buổi học", "Mã lỗi", "Chi tiết vi phạm"]
    ws3.append(h3)
    qldt_rows = sorted([v for v in nov_viols if v["Category"] == "QLDT"], key=lambda x: (x["Date"], x["Class"], x["Instructor"]))
    for idx, v in enumerate(qldt_rows, 1):
        ws3.append([
            idx, v["Date"], v.get("DeptGroup") or v["Group"], v["Instructor"], v["Role"], v["Rank"],
            v["Class"], v["Course"], v["SessionName"], v["Error"], v["Details"]
        ])
    style_table(ws3, 3, len(h3))

    # --------------------------------------------------------------------------
    # SHEET 4: 04_Chi_Tiet_Loi_Worklane_T11
    # --------------------------------------------------------------------------
    ws4 = wb.create_sheet("04_Chi_Tiet_Loi_Worklane_T11")
    ws4["A1"] = "DANH SÁCH CHI TIẾT LỖI VI PHẠM TRÊN WORKLANE PM — THÁNG 11/2026 (01/11 – 30/11/2026)"
    ws4["A1"].font = title_font
    ws4.append([])
    h4 = ["STT", "Ngày", "Khối", "Nhân sự", "Vai trò", "Rank", "Dự án / Nguồn", "Đầu việc / Hạng mục", "Mã lỗi", "Chi tiết vi phạm"]
    ws4.append(h4)
    wl_rows = sorted([v for v in nov_viols if v["Category"] == "WORKLANE"], key=lambda x: (x["Error"], x["Instructor"], x["Date"]))
    for idx, v in enumerate(wl_rows, 1):
        ws4.append([
            idx, v["Date"], v.get("DeptGroup") or v["Group"], v["Instructor"], v["Role"], v["Rank"],
            v["Class"], v["SessionName"], v["Error"], v["Details"]
        ])
    style_table(ws4, 3, len(h4))

    out_xlsx = ROOT / "output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/03_Nhan_Su_Va_Danh_Gia_KPI/Bao_Cao_Hieu_Suat_Va_Vi_Pham_GV_TG_Thang_11_2026.xlsx"
    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_xlsx)
    print(f"✓ Đã xuất Excel tổng hợp Tháng 11/2026: {out_xlsx}")

    # Print department matrix summary for quick inspection
    print("\n=== TỔNG HỢP HIỆU SUẤT & VI PHẠM THEO KHỐI THÁNG 11/2026 ===")
    for r in mat_full["rows"]:
        g = r["group"]
        r23 = mat_0123.get(g, {})
        dv = dept_v[g]
        print(
            f"  {g:26s} | NS={r['staff_count']:2d} | Khai={r['declared_hours']:6.1f}h/{r['cap_40h']:6.1f}h "
            f"(21d: {r['pct_40h']:5.1f}% | 01-23/11: {r23.get('pct_40h',0):5.1f}%) | "
            f"Master={r['standard_master']:6.1f}h (Eff={r['real_efficiency']:5.1f}%) | "
            f"Lỗi LMS={dv['QLDT']:3d} | QuênBC={dv['WL-DAILY-LOG-MISSING']:3d} | Barem/Task={dv['WL-OVER-BAREM']+dv['WL-TASK-OVERDUE']:3d} | TổngLỗi={dv['TOTAL']:3d}"
        )


if __name__ == "__main__":
    main()
