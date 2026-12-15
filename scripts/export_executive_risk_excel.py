# -*- coding: utf-8 -*-
"""Executive-grade Excel Form Builder for Pass Rate Prediction & At-Risk Students by Class (KS25 & KS26).

Creates a polished, print-ready and management-ready multi-sheet Excel workbook:
- 00_TONG_HOP_TOAN_KHOA: Executive summary by cohort & class with subtotal/grand-total rows
- 01_MA_TRAN_NGUYEN_NHAN: Cross-tabulation matrix (Class x 7 Risk Cause Categories)
- 02_DS_NGUY_CO_KHOA_KS26: All KS26 at-risk & flagged students grouped by Class Banner
- 03_DS_NGUY_CO_KHOA_KS25: All KS25 at-risk & flagged students grouped by Class Banner
- Individual Class Action Sheets (18 active classes): Grouped by Risk Cause Category + Sign-off block
"""
from __future__ import annotations

import math
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT_NAME = "Segoe UI"

# Palette
FILL_NAVY_DARK = PatternFill("solid", fgColor="0F172A")
FILL_SUB_BANNER = PatternFill("solid", fgColor="E2E8F0")
FILL_TBL_HEADER = PatternFill("solid", fgColor="1E3A8A")
FILL_GRP_BANNER = PatternFill("solid", fgColor="DBEAFE")
FILL_CAT_BANNER = PatternFill("solid", fgColor="F1F5F9")
FILL_TOTAL_ROW = PatternFill("solid", fgColor="FEF9C3")
FILL_ZEBRA = PatternFill("solid", fgColor="F8FAFC")
FILL_WHITE = PatternFill("solid", fgColor="FFFFFF")

# KPI Card Fills
FILL_KPI_BLUE = PatternFill("solid", fgColor="EFF6FF")
FILL_KPI_GREEN = PatternFill("solid", fgColor="ECFDF5")
FILL_KPI_RED = PatternFill("solid", fgColor="FEF2F2")
FILL_KPI_AMBER = PatternFill("solid", fgColor="FFFBEB")
FILL_KPI_PURPLE = PatternFill("solid", fgColor="FAF5FF")

# Badge Fills & Fonts
BADGE_STYLES: dict[str, tuple[PatternFill, Font]] = {
    "RED": (
        PatternFill("solid", fgColor="FEE2E2"),
        Font(name=FONT_NAME, size=9.5, bold=True, color="991B1B"),
    ),
    "YELLOW": (
        PatternFill("solid", fgColor="FEF3C7"),
        Font(name=FONT_NAME, size=9.5, bold=True, color="92400E"),
    ),
    "DROP": (
        PatternFill("solid", fgColor="FFEDD5"),
        Font(name=FONT_NAME, size=9.5, bold=True, color="9A3412"),
    ),
    "LEAVE": (
        PatternFill("solid", fgColor="F3E8FF"),
        Font(name=FONT_NAME, size=9.5, bold=True, color="6B21A8"),
    ),
    "SAFE": (
        PatternFill("solid", fgColor="DCFCE7"),
        Font(name=FONT_NAME, size=9.5, bold=True, color="166534"),
    ),
}

# Fonts
F_TITLE = Font(name=FONT_NAME, size=13, bold=True, color="FFFFFF")
F_SUB = Font(name=FONT_NAME, size=9.5, bold=True, color="1E293B")
F_TH = Font(name=FONT_NAME, size=10, bold=True, color="FFFFFF")
F_GRP = Font(name=FONT_NAME, size=10.5, bold=True, color="1E3A8A")
F_CAT = Font(name=FONT_NAME, size=10, bold=True, color="0F172A")
F_TOTAL = Font(name=FONT_NAME, size=10, bold=True, color="0F172A")
F_BODY = Font(name=FONT_NAME, size=10, bold=False, color="0F172A")
F_BOLD = Font(name=FONT_NAME, size=10, bold=True, color="0F172A")
F_NAVY_BOLD = Font(name=FONT_NAME, size=10, bold=True, color="1E3A8A")
F_RED_BOLD = Font(name=FONT_NAME, size=10, bold=True, color="B91C1C")
F_AMBER_BOLD = Font(name=FONT_NAME, size=10, bold=True, color="B45309")
F_GREEN_BOLD = Font(name=FONT_NAME, size=10, bold=True, color="047857")
F_PURPLE_BOLD = Font(name=FONT_NAME, size=10, bold=True, color="6D28D9")
F_KPI_LBL = Font(name=FONT_NAME, size=8.5, bold=True, color="475569")
F_KPI_VAL = Font(name=FONT_NAME, size=13, bold=True, color="0F172A")

# Borders
THIN_GRAY = Side(border_style="thin", color="CBD5E1")
MED_NAVY = Side(border_style="medium", color="1E3A8A")
DOUBLE_BOTTOM = Side(border_style="double", color="0F172A")

BDR_CELL = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=THIN_GRAY)
BDR_TH = Border(left=THIN_GRAY, right=THIN_GRAY, top=MED_NAVY, bottom=MED_NAVY)
BDR_TOTAL = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=DOUBLE_BOTTOM)
BDR_BOX = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=THIN_GRAY)

# Alignments
AL_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
AL_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
AL_RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True)

CAT_KEYS = [
    ("1. Vi phạm Kép (Chuyên cần + Bài tập/EL)", "1. Vi phạm Kép (CC + BT/EL)"),
    ("2. Vi phạm Chuyên cần (Nguy cơ cấm thi >= 20%)", "2. Vi phạm Chuyên cần (>=20%)"),
    ("3. Nợ Bài tập / Lab & Chậm E-Learning", "3. Nợ Bài tập / Lab & Trễ EL"),
    ("4. Chưa đạt R-Point / Chưa đủ ĐK thi môn đang học", "4. Chưa đạt R-Point / ĐK Thi"),
    ("5. Tồn đọng nợ môn kỳ trước / Nguy cơ xuống khóa", "5. Nợ môn kỳ trước / Xuống khóa"),
    ("6. Nghỉ học kéo dài / Vắng 100% chờ rút lớp", "6. Nghỉ kéo dài / Chờ rút DS"),
    ("7. Hồ sơ Bảo lưu học vụ", "7. Hồ sơ Bảo lưu học vụ"),
]


def _clean_level_text(s: dict[str, Any]) -> tuple[str, str]:
    """Return (clean_label, style_key) without broken emojis."""
    grp = s.get("group", "")
    lvl = s.get("riskLevelLabel", "")
    if grp == "Bảo lưu":
        return "BẢO LƯU HỌC VỤ", "LEAVE"
    if grp == "Bỏ học / Đình chỉ":
        return "BỎ HỌC / CHỜ RÚT DS", "DROP"
    if grp == "Nguy cơ không qua môn":
        if "Đỏ" in lvl or float(s.get("pPass") or 0) < 50.0:
            return "NGUY CƠ ĐỎ (P < 50%)", "RED"
        return "NGUY CƠ VÀNG (P 50-65%)", "YELLOW"
    return "AN TOÀN (P >= 65%)", "SAFE"


def _estimate_row_height(texts_and_widths: list[tuple[str, int]], base_h: int = 26, line_h: int = 15) -> int:
    max_lines = 1
    for txt, col_w in texts_and_widths:
        s = str(txt or "").strip()
        if not s:
            continue
        effective_w = max(12, col_w - 3)
        lines = 0
        for part in s.split("\n"):
            lines += max(1, math.ceil(len(part) / effective_w))
        if lines > max_lines:
            max_lines = lines
    return max(base_h, min(78, max_lines * line_h + 10))


def _apply_banner(ws, title: str, subtitle: str, ncols: int) -> None:
    last_col = get_column_letter(ncols)
    ws.merge_cells(f"A1:{last_col}1")
    ws.merge_cells(f"A2:{last_col}2")

    c1 = ws.cell(1, 1, title)
    c1.font = F_TITLE
    c1.fill = FILL_NAVY_DARK
    c1.alignment = AL_CENTER
    ws.row_dimensions[1].height = 34

    c2 = ws.cell(2, 1, subtitle)
    c2.font = F_SUB
    c2.fill = FILL_SUB_BANNER
    c2.alignment = AL_CENTER
    ws.row_dimensions[2].height = 22
    ws.row_dimensions[3].height = 8


def _render_kpi_strip(ws, cards: list[tuple[str, str, PatternFill, Font]], ncols: int, start_row: int = 4) -> int:
    """Render a horizontal strip of KPI boxes across columns A..ncols on rows start_row..start_row+1."""
    n_cards = len(cards)
    span = max(2, ncols // n_cards)
    ws.row_dimensions[start_row].height = 16
    ws.row_dimensions[start_row + 1].height = 24

    col_ptr = 1
    for idx, (lbl, val, fill, val_font) in enumerate(cards):
        end_col = ncols if idx == n_cards - 1 else min(ncols, col_ptr + span - 1)
        c_start = get_column_letter(col_ptr)
        c_end = get_column_letter(end_col)
        if end_col > col_ptr:
            ws.merge_cells(f"{c_start}{start_row}:{c_end}{start_row}")
            ws.merge_cells(f"{c_start}{start_row + 1}:{c_end}{start_row + 1}")

        for r in (start_row, start_row + 1):
            for c in range(col_ptr, end_col + 1):
                cell = ws.cell(r, c)
                cell.fill = fill
                cell.border = BDR_BOX

        top_cell = ws.cell(start_row, col_ptr, lbl)
        top_cell.font = F_KPI_LBL
        top_cell.alignment = AL_CENTER

        bot_cell = ws.cell(start_row + 1, col_ptr, val)
        bot_cell.font = val_font
        bot_cell.alignment = AL_CENTER

        col_ptr = end_col + 1
        if col_ptr > ncols:
            break

    ws.row_dimensions[start_row + 2].height = 8
    return start_row + 3


def _set_col_widths(ws, widths: list[int]) -> None:
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    if ws.views.sheetView:
        ws.views.sheetView[0].showGridLines = True


def _build_sheet_00_summary(wb: openpyxl.Workbook, data: dict[str, Any]) -> None:
    ws = wb.active
    ws.title = "00_TONG_HOP_TOAN_KHOA"

    headers = [
        "STT", "Khóa", "Cơ Sở", "Ngành", "Mã Lớp",
        "Tổng Hồ Sơ", "Đang Học Thực Tế", "Đang Học An Toàn",
        "SV Dự Báo Qua Môn", "Tỷ Lệ Dự Báo Đỗ (%)",
        "Nguy Cơ Trượt (Cần Can Thiệp)", "Bảo Lưu", "Bỏ Học / Chờ Rút DS",
        "Tóm Tắt Phân Loại Nguyên Nhân Nguy Cơ Trong Lớp"
    ]
    widths = [6, 8, 10, 8, 18, 12, 15, 15, 16, 17, 18, 11, 16, 56]
    ncols = len(headers)

    _apply_banner(
        ws,
        "BÁO CÁO TỔNG HỢP DỰ BÁO TỶ LỆ QUA MÔN & PHÂN LOẠI SINH VIÊN NGUY CƠ THEO LỚP (KỲ 2026-W49)",
        f"Đơn vị: Khối Đào tạo PTIT x Rikkei  |  Thời điểm chốt: {data['generatedAt']}  |  Phạm vi: Khóa KS26 & KS25",
        ncols,
    )

    sums = data["classSummaries"]
    tot_all = sum(c["total"] for c in sums)
    act_all = sum(c["activeTotal"] for c in sums)
    pred_all = sum(c["predPassCount"] for c in sums)
    risk_all = sum(c["riskCount"] for c in sums)
    leave_all = sum(c["leaveCount"] for c in sums)
    drop_all = sum(c["dropCount"] for c in sums)
    pass_pct_all = round(pred_all / act_all * 100.0, 1) if act_all else 0.0

    start_tbl_row = _render_kpi_strip(
        ws,
        [
            ("TỔNG QUY MÔ HỒ SƠ", f"{tot_all} SV ({act_all} Đang học)", FILL_KPI_BLUE, F_NAVY_BOLD),
            ("DỰ BÁO QUA MÔN (ĐANG HỌC)", f"{pass_pct_all}% ({pred_all}/{act_all} SV)", FILL_KPI_GREEN, F_GREEN_BOLD),
            ("NGUY CƠ KHÔNG QUA MÔN", f"{risk_all} SV cần can thiệp", FILL_KPI_RED, F_RED_BOLD),
            ("HỒ SƠ BẢO LƯU HỌC VỤ", f"{leave_all} SV bảo lưu", FILL_KPI_PURPLE, F_PURPLE_BOLD),
            ("BỎ HỌC / ĐÌNH CHỈ / CHỜ RÚT", f"{drop_all} SV dừng học", FILL_KPI_AMBER, F_AMBER_BOLD),
        ],
        ncols,
        start_row=4,
    )

    # Header row
    ws.row_dimensions[start_tbl_row].height = 30
    for c_idx, h in enumerate(headers, 1):
        cell = ws.cell(start_tbl_row, c_idx, h)
        cell.fill = FILL_TBL_HEADER
        cell.font = F_TH
        cell.alignment = AL_CENTER
        cell.border = BDR_TH

    r_ptr = start_tbl_row + 1
    for cohort_key, cohort_title in [
        ("KS26", "KHỐI KHÓA KS26 (TÂN SINH VIÊN) — ĐANG HỌC: THIẾT KẾ WEB (IT216), PROMPTING AI (IT206), BÁN HÀNG (SEL101)"),
        ("KS25", "KHỐI KHÓA KS25 — ĐANG HỌC: CẤU TRÚC DỮ LIỆU & GIẢI THUẬT (IT301A), PHÂN TÍCH DỮ LIỆU AI AGENT (DA301)"),
    ]:
        c_list = [c for c in sums if c["cohort"] == cohort_key]
        if not c_list:
            continue

        # Cohort section banner
        last_col = get_column_letter(ncols)
        ws.merge_cells(f"A{r_ptr}:{last_col}{r_ptr}")
        for col_i in range(1, ncols + 1):
            bcell = ws.cell(r_ptr, col_i)
            bcell.fill = FILL_GRP_BANNER
            bcell.border = BDR_CELL
        b0 = ws.cell(r_ptr, 1, f"■ {cohort_title} ({len(c_list)} Lớp)")
        b0.font = F_GRP
        b0.alignment = AL_LEFT
        ws.row_dimensions[r_ptr].height = 25
        r_ptr += 1

        for idx, c in enumerate(c_list, 1):
            row_fill = FILL_ZEBRA if idx % 2 == 0 else FILL_WHITE
            vals = [
                idx, c["cohort"], c["campus"], c["major"], c["className"],
                c["total"], c["activeTotal"], c["safeCount"],
                c["predPassCount"], c["predPassRate"],
                c["riskCount"], c["leaveCount"], c["dropCount"],
                c.get("riskBreakdown", "")
            ]
            ws.row_dimensions[r_ptr].height = _estimate_row_height([(vals[-1], widths[-1])], base_h=24)
            for col_i, val in enumerate(vals, 1):
                cell = ws.cell(r_ptr, col_i, val)
                cell.border = BDR_CELL
                cell.fill = row_fill
                cell.font = F_BOLD if col_i in (5, 7, 9) else F_BODY
                cell.alignment = AL_LEFT if col_i == ncols else AL_CENTER

                if col_i == 5:
                    cell.font = F_NAVY_BOLD
                elif col_i == 10:
                    cell.number_format = '0.0"%"'
                    if c["activeTotal"] == 0:
                        cell.value = "—"
                    elif c["predPassRate"] >= 80:
                        cell.fill, cell.font = BADGE_STYLES["SAFE"]
                    elif c["predPassRate"] >= 65:
                        cell.fill, cell.font = BADGE_STYLES["YELLOW"]
                    else:
                        cell.fill, cell.font = BADGE_STYLES["RED"]
                elif col_i == 11 and c["riskCount"] > 0:
                    cell.font = F_RED_BOLD
                elif col_i == 12 and c["leaveCount"] > 0:
                    cell.font = F_PURPLE_BOLD
                elif col_i == 13 and c["dropCount"] > 0:
                    cell.font = F_AMBER_BOLD
            r_ptr += 1

        # Subtotal row for cohort
        st_tot = sum(x["total"] for x in c_list)
        st_act = sum(x["activeTotal"] for x in c_list)
        st_safe = sum(x["safeCount"] for x in c_list)
        st_pred = sum(x["predPassCount"] for x in c_list)
        st_rate = round(st_pred / st_act * 100.0, 1) if st_act else 0.0
        st_risk = sum(x["riskCount"] for x in c_list)
        st_leave = sum(x["leaveCount"] for x in c_list)
        st_drop = sum(x["dropCount"] for x in c_list)

        sub_vals = [
            "", cohort_key, "", "", f"CỘNG KHÓA {cohort_key}",
            st_tot, st_act, st_safe, st_pred, st_rate,
            st_risk, st_leave, st_drop,
            f"Tổng khóa {cohort_key}: {st_risk} SV nguy cơ trượt | {st_leave} SV bảo lưu | {st_drop} SV bỏ học/chờ rút"
        ]
        ws.row_dimensions[r_ptr].height = 26
        for col_i, val in enumerate(sub_vals, 1):
            cell = ws.cell(r_ptr, col_i, val)
            cell.fill = FILL_TOTAL_ROW
            cell.font = F_TOTAL
            cell.border = BDR_TOTAL
            cell.alignment = AL_LEFT if col_i == ncols else AL_CENTER
            if col_i == 10:
                cell.number_format = '0.0"%"'
        r_ptr += 1

    ws.freeze_panes = f"A{start_tbl_row + 1}"
    ws.auto_filter.ref = f"A{start_tbl_row}:{get_column_letter(ncols)}{r_ptr - 1}"
    _set_col_widths(ws, widths)


def _build_sheet_01_cause_matrix(wb: openpyxl.Workbook, data: dict[str, Any]) -> None:
    ws = wb.create_sheet("01_MA_TRAN_NGUYEN_NHAN")
    headers = [
        "STT", "Khóa", "Cơ Sở", "Mã Lớp", "Tổng SV", "Đang Học",
        "1. Vi Phạm Kép (CC + BT/EL)",
        "2. Vi Phạm Chuyên Cần (>=20%)",
        "3. Nợ Bài Tập & Trễ EL",
        "4. Chưa Đạt R-Point / ĐK Thi",
        "5. Nợ Môn Kỳ Trước / Xuống Khóa",
        "6. Nghỉ Kéo Dài / Chờ Rút DS",
        "7. Hồ Sơ Bảo Lưu",
        "TỔNG SV CẦN LƯU Ý",
        "Đang Học An Toàn"
    ]
    widths = [6, 8, 10, 18, 10, 11, 18, 18, 16, 17, 18, 17, 14, 16, 15]
    ncols = len(headers)

    _apply_banner(
        ws,
        "MA TRẬN PHÂN LOẠI NGUYÊN NHÂN SINH VIÊN NGUY CƠ THEO TỪNG LỚP (7 NHÓM NGUYÊN NHÂN CHÍNH)",
        "Giúp Ban Giám đốc, Quản lý Đào tạo & CVHT nhận diện ngay trọng tâm vấn đề của từng lớp (Chuyên cần, Bài tập, R-Point hay Nợ môn cũ)",
        ncols,
    )

    r_hdr = 4
    ws.row_dimensions[r_hdr].height = 32
    for c_idx, h in enumerate(headers, 1):
        cell = ws.cell(r_hdr, c_idx, h)
        cell.fill = FILL_TBL_HEADER
        cell.font = F_TH
        cell.alignment = AL_CENTER
        cell.border = BDR_TH

    by_cls_cat: dict[str, Counter[str]] = {}
    for s in data["students"]:
        by_cls_cat.setdefault(s["className"], Counter())[s.get("riskSubCategory", "")] += 1

    r_ptr = r_hdr + 1
    totals_vec = [0] * 11  # From col 5 to col 15
    for idx, c in enumerate(data["classSummaries"], 1):
        cn = c["className"]
        cnts = by_cls_cat.get(cn, Counter())
        c1 = cnts.get("1. Vi phạm Kép (Chuyên cần + Bài tập/EL)", 0)
        c2 = cnts.get("2. Vi phạm Chuyên cần (Nguy cơ cấm thi >= 20%)", 0)
        c3 = cnts.get("3. Nợ Bài tập / Lab & Chậm E-Learning", 0)
        c4 = cnts.get("4. Chưa đạt R-Point / Chưa đủ ĐK thi môn đang học", 0)
        c5 = cnts.get("5. Tồn đọng nợ môn kỳ trước / Nguy cơ xuống khóa", 0)
        c6 = cnts.get("6. Nghỉ học kéo dài / Vắng 100% chờ rút lớp", 0)
        c7 = cnts.get("7. Hồ sơ Bảo lưu học vụ", 0)
        tot_flagged = c1 + c2 + c3 + c4 + c5 + c6 + c7
        safe_n = c["safeCount"]

        num_cols = [c["total"], c["activeTotal"], c1, c2, c3, c4, c5, c6, c7, tot_flagged, safe_n]
        for i_v, v in enumerate(num_cols):
            totals_vec[i_v] += v

        vals = [idx, c["cohort"], c["campus"], cn] + num_cols
        ws.row_dimensions[r_ptr].height = 24
        row_fill = FILL_ZEBRA if idx % 2 == 0 else FILL_WHITE
        for col_i, val in enumerate(vals, 1):
            cell = ws.cell(r_ptr, col_i, val)
            cell.border = BDR_CELL
            cell.fill = row_fill
            cell.alignment = AL_CENTER
            cell.font = F_NAVY_BOLD if col_i == 4 else F_BODY
            if 7 <= col_i <= 11 and isinstance(val, int) and val > 0:
                cell.fill, cell.font = BADGE_STYLES["RED" if val >= 5 else "YELLOW"]
            elif col_i == 12 and isinstance(val, int) and val > 0:
                cell.fill, cell.font = BADGE_STYLES["DROP"]
            elif col_i == 13 and isinstance(val, int) and val > 0:
                cell.fill, cell.font = BADGE_STYLES["LEAVE"]
            elif col_i == 14 and isinstance(val, int) and val > 0:
                cell.font = F_RED_BOLD
            elif col_i == 15:
                cell.font = F_GREEN_BOLD
        r_ptr += 1

    # Grand total row
    tot_row = ["", "", "", "TỔNG CỘNG TOÀN VIỆN"] + totals_vec
    ws.row_dimensions[r_ptr].height = 28
    for col_i, val in enumerate(tot_row, 1):
        cell = ws.cell(r_ptr, col_i, val)
        cell.fill = FILL_TOTAL_ROW
        cell.font = F_TOTAL
        cell.border = BDR_TOTAL
        cell.alignment = AL_CENTER

    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:{get_column_letter(ncols)}{r_ptr - 1}"
    _set_col_widths(ws, widths)


STU_HEADERS = [
    "STT", "Mã Lớp", "Mã Sinh Viên", "Họ và Tên Sinh Viên",
    "Mức Độ Cảnh Báo", "Phân Loại Nguyên Nhân Chính",
    "Dự Báo Đỗ (%)", "Vắng CC (%)", "Nợ BTVN (%)", "Trễ EL (%)",
    "Lý Do Chi Tiết (Môn Học & Chỉ Số Cụ Thể)",
    "Phương Án Xử Lý & Đầu Mối Phụ Trách (GV/TG/CVHT)"
]
STU_WIDTHS = [6, 17, 15, 25, 22, 32, 14, 12, 12, 12, 50, 44]


def _write_student_row(ws, r_ptr: int, idx: int, s: dict[str, Any]) -> None:
    lvl_txt, style_key = _clean_level_text(s)
    sub_cat = s.get("riskSubCategory", "")
    reason_full = s.get("criteriaReason", "")
    debt = s.get("debtSummary", "")
    if debt and debt not in reason_full and "0 môn" not in debt and "Đủ ĐK" not in debt:
        reason_display = f"[{debt}] {reason_full}"
    else:
        reason_display = reason_full
    action_txt = s.get("actionPlan", "")

    vals = [
        idx,
        s["className"],
        s["studentCode"],
        s["fullName"],
        lvl_txt,
        sub_cat,
        float(s.get("pPass") or 0.0),
        float(s.get("attViol") or 0.0),
        float(s.get("hwViol") or 0.0),
        float(s.get("elViol") or 0.0),
        reason_display,
        action_txt,
    ]

    row_fill = FILL_ZEBRA if idx % 2 == 0 else FILL_WHITE
    ws.row_dimensions[r_ptr].height = _estimate_row_height(
        [(reason_display, STU_WIDTHS[10]), (action_txt, STU_WIDTHS[11]), (sub_cat, STU_WIDTHS[5])],
        base_h=28,
    )

    for col_i, val in enumerate(vals, 1):
        cell = ws.cell(r_ptr, col_i, val)
        cell.border = BDR_CELL
        cell.fill = row_fill
        cell.font = F_BODY

        if col_i in (1, 2, 3, 5, 7, 8, 9, 10):
            cell.alignment = AL_CENTER
        else:
            cell.alignment = AL_LEFT

        if col_i == 2:
            cell.font = F_NAVY_BOLD
        elif col_i in (3, 4):
            cell.font = F_BOLD
        elif col_i == 5:
            cell.fill, cell.font = BADGE_STYLES[style_key]
        elif col_i == 6:
            cell.font = F_BOLD
        elif col_i == 7:
            cell.number_format = '0.0"%"'
            cell.fill, cell.font = BADGE_STYLES[style_key]
        elif col_i in (8, 9, 10):
            cell.number_format = '0.0"%"'
            if isinstance(val, (int, float)) and val >= 20.0:
                cell.font = F_RED_BOLD
            elif isinstance(val, (int, float)) and val >= 10.0:
                cell.font = F_AMBER_BOLD


def _build_cohort_master_sheet(wb: openpyxl.Workbook, sheet_name: str, cohort: str, data: dict[str, Any]) -> None:
    ws = wb.create_sheet(sheet_name)
    ncols = len(STU_HEADERS)

    cls_list = [c for c in data["classSummaries"] if c["cohort"] == cohort and (c["riskCount"] + c["leaveCount"] + c["dropCount"]) > 0]
    flagged_Cohort = [s for s in data["students"] if s["cohort"] == cohort and s["group"] != "Đang học an toàn"]
    risk_cnt = sum(1 for s in flagged_Cohort if s["group"] == "Nguy cơ không qua môn")
    leave_cnt = sum(1 for s in flagged_Cohort if s["group"] == "Bảo lưu")
    drop_cnt = sum(1 for s in flagged_Cohort if s["group"] == "Bỏ học / Đình chỉ")

    _apply_banner(
        ws,
        f"DANH SÁCH PHÂN LOẠI SINH VIÊN NGUY CƠ, BẢO LƯU & BỎ HỌC THEO TỪNG LỚP — KHÓA {cohort} (KỲ 2026-W49)",
        f"Tổng số hồ sơ cần quản lý khóa {cohort}: {len(flagged_Cohort)} SV ({risk_cnt} Nguy cơ không qua môn  |  {leave_cnt} Bảo lưu  |  {drop_cnt} Bỏ học / Chờ rút DS)",
        ncols,
    )

    r_hdr = 4
    ws.row_dimensions[r_hdr].height = 30
    for c_idx, h in enumerate(STU_HEADERS, 1):
        cell = ws.cell(r_hdr, c_idx, h)
        cell.fill = FILL_TBL_HEADER
        cell.font = F_TH
        cell.alignment = AL_CENTER
        cell.border = BDR_TH

    r_ptr = r_hdr + 1
    running_idx = 0
    last_col = get_column_letter(ncols)

    for c in cls_list:
        cname = c["className"]
        cls_students = [s for s in flagged_Cohort if s["className"] == cname]
        if not cls_students:
            continue
        cls_students.sort(key=lambda x: (x.get("riskSubCategory", ""), x["pPass"]))

        # Class Group Header Bar
        ws.merge_cells(f"A{r_ptr}:{last_col}{r_ptr}")
        for col_i in range(1, ncols + 1):
            bc = ws.cell(r_ptr, col_i)
            bc.fill = FILL_GRP_BANNER
            bc.border = BDR_CELL
        b_txt = (
            f"■ LỚP {cname} ({c['campus']} • Ngành {c['major']}) — "
            f"Sĩ số: {c['total']} SV (Đang học: {c['activeTotal']} SV)  |  "
            f"Dự báo qua môn: {c['predPassRate']}% ({c['predPassCount']}/{c['activeTotal']} SV)  |  "
            f"Nguy cơ trượt: {c['riskCount']} SV • Bảo lưu: {c['leaveCount']} SV • Bỏ học/Chờ rút: {c['dropCount']} SV"
        )
        b_cell = ws.cell(r_ptr, 1, b_txt)
        b_cell.font = F_GRP
        b_cell.alignment = AL_LEFT
        ws.row_dimensions[r_ptr].height = 26
        r_ptr += 1

        for s in cls_students:
            running_idx += 1
            _write_student_row(ws, r_ptr, running_idx, s)
            r_ptr += 1

    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:{last_col}{max(4, r_ptr - 1)}"
    _set_col_widths(ws, STU_WIDTHS)


def _build_individual_class_sheet(wb: openpyxl.Workbook, c_meta: dict[str, Any], cls_students: list[dict[str, Any]]) -> None:
    cname = c_meta["className"]
    safe_name = cname.replace("/", "_").replace(":", "_")[:31]
    ws = wb.create_sheet(safe_name)
    ncols = len(STU_HEADERS)
    last_col = get_column_letter(ncols)

    _apply_banner(
        ws,
        f"PHIẾU RÀ SOÁT & CAN THIỆP SINH VIÊN NGUY CƠ — LỚP {cname} (KHÓA {c_meta['cohort']} • {c_meta['campus'].upper()})",
        f"Chuyên ngành: {c_meta['major']}  |  Phân loại chi tiết theo nguyên nhân kèm lý do từng môn học & phân công đầu mối xử lý",
        ncols,
    )

    red_cnt = sum(1 for s in cls_students if s["group"] == "Nguy cơ không qua môn" and float(s.get("pPass") or 0) < 50.0)
    yel_cnt = sum(1 for s in cls_students if s["group"] == "Nguy cơ không qua môn" and float(s.get("pPass") or 0) >= 50.0)

    start_tbl_row = _render_kpi_strip(
        ws,
        [
            ("SĨ SỐ LỚP / ĐANG HỌC", f"{c_meta['total']} SV ({c_meta['activeTotal']} Đang học)", FILL_KPI_BLUE, F_NAVY_BOLD),
            ("DỰ BÁO QUA MÔN", f"{c_meta['predPassRate']}% ({c_meta['predPassCount']}/{c_meta['activeTotal']} SV)", FILL_KPI_GREEN, F_GREEN_BOLD),
            ("NGUY CƠ ĐỎ (P < 50%)", f"{red_cnt} SV cần gặp gấp", FILL_KPI_RED, F_RED_BOLD),
            ("NGUY CƠ VÀNG (P 50-65%)", f"{yel_cnt} SV cần đôn đốc", FILL_KPI_AMBER, F_AMBER_BOLD),
            ("BẢO LƯU & BỎ HỌC/ĐC", f"{c_meta['leaveCount']} Bảo lưu | {c_meta['dropCount']} Bỏ học", FILL_KPI_PURPLE, F_PURPLE_BOLD),
        ],
        ncols,
        start_row=4,
    )

    ws.row_dimensions[start_tbl_row].height = 30
    for c_idx, h in enumerate(STU_HEADERS, 1):
        cell = ws.cell(start_tbl_row, c_idx, h)
        cell.fill = FILL_TBL_HEADER
        cell.font = F_TH
        cell.alignment = AL_CENTER
        cell.border = BDR_TH

    r_ptr = start_tbl_row + 1
    flagged = [s for s in cls_students if s["group"] != "Đang học an toàn"]
    flagged.sort(key=lambda x: (x.get("riskSubCategory", ""), x["pPass"]))

    # Group by riskSubCategory inside each class sheet for crystal-clear clarity
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for s in flagged:
        by_cat.setdefault(s.get("riskSubCategory", "Khác"), []).append(s)

    idx_counter = 0
    for cat_name in sorted(by_cat.keys()):
        grp_list = by_cat[cat_name]
        ws.merge_cells(f"A{r_ptr}:{last_col}{r_ptr}")
        for col_i in range(1, ncols + 1):
            bc = ws.cell(r_ptr, col_i)
            bc.fill = FILL_CAT_BANNER
            bc.border = BDR_CELL
        c_title = ws.cell(r_ptr, 1, f"▶ NHÓM NGUYÊN NHÂN {cat_name.upper()} — {len(grp_list)} SINH VIÊN")
        c_title.font = F_CAT
        c_title.alignment = AL_LEFT
        ws.row_dimensions[r_ptr].height = 24
        r_ptr += 1

        for s in grp_list:
            idx_counter += 1
            _write_student_row(ws, r_ptr, idx_counter, s)
            r_ptr += 1

    # Sign-off block at the bottom of the class form
    r_ptr += 1
    ws.row_dimensions[r_ptr].height = 22
    ws.merge_cells(f"A{r_ptr}:D{r_ptr}")
    ws.merge_cells(f"E{r_ptr}:H{r_ptr}")
    ws.merge_cells(f"I{r_ptr}:L{r_ptr}")
    for col_start, sign_lbl in [(1, "GIẢNG VIÊN BỘ MÔN XÁC NHẬN"), (5, "CỐ VẤN HỌC TẬP (CVHT) PHỤ TRÁCH"), (9, "BAN QUẢN LÝ ĐÀO TẠO / PMO")]:
        sc = ws.cell(r_ptr, col_start, sign_lbl)
        sc.font = F_BOLD
        sc.alignment = AL_CENTER

    ws.freeze_panes = f"A{start_tbl_row + 1}"
    ws.auto_filter.ref = f"A{start_tbl_row}:{last_col}{max(start_tbl_row, r_ptr - 2)}"
    _set_col_widths(ws, STU_WIDTHS)


def export_executive_risk_workbook(data: dict[str, Any], root_dir: Path) -> Path:
    out_dir_xlsx = root_dir / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx" / "02_Hoc_Vu_K25_Va_Doi_Soat_PTIT"
    out_dir_xlsx.mkdir(parents=True, exist_ok=True)
    xlsx_path = out_dir_xlsx / "Danh_Sach_Sinh_Vien_Nguy_Co_Theo_Lop_KS25_KS26_W49.xlsx"

    wb = openpyxl.Workbook()

    # 1. Sheet 00: Tổng hợp toàn khóa
    _build_sheet_00_summary(wb, data)

    # 2. Sheet 01: Ma trận nguyên nhân
    _build_sheet_01_cause_matrix(wb, data)

    # 3. Sheet 02: Danh sách Nguy cơ Khóa KS26 (Gộp theo Banner Lớp)
    _build_cohort_master_sheet(wb, "02_DS_NGUY_CO_KHOA_KS26", "KS26", data)

    # 4. Sheet 03: Danh sách Nguy cơ Khóa KS25 (Gộp theo Banner Lớp)
    _build_cohort_master_sheet(wb, "03_DS_NGUY_CO_KHOA_KS25", "KS25", data)

    # 5. Các Sheet Phiếu Rà Soát Từng Lớp Đang Học Thực Tế (activeTotal > 0)
    # Sort KS26 first, then KS25
    active_classes = sorted(
        [c for c in data["classSummaries"] if c["activeTotal"] > 0 and (c["riskCount"] + c["leaveCount"] + c["dropCount"]) > 0],
        key=lambda c: (0 if c["cohort"] == "KS26" else 1, c["className"]),
    )
    for c_meta in active_classes:
        cls_students = [s for s in data["students"] if s["className"] == c_meta["className"]]
        _build_individual_class_sheet(wb, c_meta, cls_students)

    wb.save(xlsx_path)

    # Also copy to Downloads so user can open directly
    dl_dir = Path("C:/Users/DELL/Downloads")
    if dl_dir.exists():
        try:
            shutil.copy2(xlsx_path, dl_dir / xlsx_path.name)
        except Exception:
            pass

    return xlsx_path
