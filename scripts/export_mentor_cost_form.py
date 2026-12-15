# -*- coding: utf-8 -*-
"""Generate Short-Term System & Retake Classes Timesheet (6-col Form) & Teaching Cost (9-col Form) Excel Workbooks.

Supports BOTH official templates sent by the user:
1. 6-Column Timesheet Form ('Bảng Công' — matching Tháng 9/2026 screenshot):
   - Title A1:E2: CHI PHÍ GIẢNG DẠY HỆ NGẮN HẠN\n(<Kỳ>) (with F1:F2 bordered header box)
   - Left table (Cols A..F): STT | Giảng viên/Trợ giảng | Số buổi | Diễn giải | Chi Nhánh | Ghi chú
   - Right summary pivot table (Cols H..I, starting at Row 4):
     H4: Giảng viên/Trợ giảng | I4: Tổng:Số buổi (Royal Blue #1D4ED8 header, white bold text)
     Bottom 'Tổng' row with light blue (#DBEAFE) fill.
2. 9-Column Cost Form ('Chi Phí' — matching Tháng 10/2026 screenshot):
   - Title A1:I2: CHI PHÍ GIẢNG DẠY HỆ NGẮN HẠN\n(<Kỳ>)
   - Left table (Cols A..I): STT | Giảng viên/Trợ giảng | Số buổi | Đơn giá (Theo giờ) | Đơn giá (Theo buổi) | Tổng tiền (=C*E) | Diễn giải | Chi Nhánh | Ghi chú
   - Internal lecturers: white rows (#FFFFFF); External mentors: cream/beige rows (#FFF2CC); Bottom Total yellow (#FFFF00)
   - Right summary pivot table (Cols L..N, starting at Row 4): Giảng viên/Trợ giảng | Tổng:Số buổi | Tổng:Tổng tiền
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT_FAMILY = "Tahoma"

# Complete Internal Lecturer / Staff Set (including Retake class lecturers)
INTERNAL_MENTORS = {
    "nguyễn bá minh đạo",
    "nguyễn thanh bình phước",
    "nguyễn công hưởng",
    "hồ xuân hùng",
    "trần văn cao",
    "bùi thanh hải",
    "phạm tuấn bình",
    "nguyễn văn luận",
    "nguyễn đức minh",
    "nguyễn xuân bách",
    "ngọ văn quý",
    "lương quốc tuấn",
    "trần minh cường",
    "lê hà thanh sang",
    "hoàng thị hậu",
    "hoàng thị kim oanh",
    "đặng quỳnh trang",
    "nguyễn ngọc vân khanh",
    "lê nhựt mi",
    "trịnh quốc hai",
    "nguyễn quảng an",
    "lâm tùng dương",
    "trần quốc tuấn",
    "lê thành ngọc",
    "giáp thị minh hằng",
    "lò thị ngọc anh",
    "nguyễn hồng nhung",
    "huỳnh thị kim khánh",
    "võ thị ngọc giàu",
    "đỗ hà khanh",
    "nguyễn thu uyên",
}

# External mentor rates: (hourly_rate, session_rate, display_name)
EXTERNAL_MENTOR_RATES: dict[str, tuple[int, int, str]] = {
    "lê đình đức": (500_000, 1_000_000, "Lê Đình Đức"),
    "hoàng mạnh toàn": (500_000, 1_000_000, "Hoàng Mạnh Toàn"),
    "nguyễn viết cường": (350_000, 700_000, "Nguyễn Viết Cường"),
    "nguyễn thế phong": (350_000, 700_000, "Nguyễn Thế Phong"),
    "hồ tất long": (350_000, 700_000, "Hồ Tất Long"),
    "dan pham": (500_000, 1_000_000, "Phạm Dân"),
    "phạm dân": (500_000, 1_000_000, "Phạm Dân"),
    "đỗ quỳnh anh": (335_000, 1_005_000, "Đỗ Quỳnh Anh"),
    "đặng đức vương": (350_000, 700_000, "Đặng Đức Vương"),
    "vũ lê minh": (335_000, 1_005_000, "Vũ Lê Minh"),
}

HCM_CLASSES_COST_FORM = {
    "TSU-PTON-JV260202",
    "TSU-PTON-JV260327",
    "JS-PTHB260326",
    "JS-PTHB260608",
    "BRSE-PTON-NI260527",
}


def is_retake_class(class_code: str) -> bool:
    u = class_code.upper()
    return "-RL-" in u or u.endswith("-RL")


def get_mentor_rate_info(raw_name: str, class_code: str) -> dict[str, Any]:
    nlow = raw_name.strip().lower()
    is_internal = nlow in INTERNAL_MENTORS
    if is_internal:
        hourly = 250_000
        # Retake classes (IT102-RL, IT103B-RL, SSK101-RL) are 2 hours/session -> 500,000đ/buổi; Short-term RA 3 hours/session -> 750,000đ/buổi
        per_session = 500_000 if is_retake_class(class_code) else 750_000
        disp_name = raw_name.strip()
    elif nlow in EXTERNAL_MENTOR_RATES:
        hourly, per_session, disp_name = EXTERNAL_MENTOR_RATES[nlow]
    else:
        if class_code.startswith("BA-"):
            hourly, per_session = 350_000, 700_000
        elif class_code.startswith("TES-"):
            hourly, per_session = 335_000, 1_005_000
        else:
            hourly, per_session = 500_000, 1_000_000
        disp_name = raw_name.strip()

    branch = "HCM" if class_code in HCM_CLASSES_COST_FORM else "Hà Nội"
    return {
        "mentorName": disp_name,
        "rawMentorName": raw_name.strip(),
        "isExternal": not is_internal,
        "hourlyRate": hourly,
        "sessionRate": per_session,
        "branch": branch,
    }


def build_cost_rows_for_period(period_data: dict[str, Any], external_only: bool = False) -> list[dict[str, Any]]:
    """Convert period mentors/classBreakdown into ordered rows (Internal Short-Term -> Internal RL -> External)."""
    internal_rows: list[dict[str, Any]] = []
    retake_rows: list[dict[str, Any]] = []
    external_rows: list[dict[str, Any]] = []

    raw_items: list[tuple[str, str, int, float, str]] = []
    for m in period_data.get("mentors", []):
        m_name = m["mentor"]
        for cb in m.get("classBreakdown", []):
            raw_items.append((m_name, cb["classCode"], int(cb["sessions"]), float(cb["hours"]), cb.get("note", "")))

    def _class_sort_key(item: tuple[str, str, int, float, str]) -> tuple[int, str, str]:
        m_name, cl_code, _, _, _ = item
        prefixes = [
            "TSU-",
            "JB-IOC-",
            "JS-",
            "BRSE-PTON-NI",
            "AI-SDLC-",
            "IT102-RL-",
            "IT103B-RL-",
            "SSK101-RL-",
            "FE-",
            "BRSE-PTON26",
            "BA-",
            "TES-",
        ]
        prefix_order = 99
        for idx, pref in enumerate(prefixes):
            if cl_code.startswith(pref):
                prefix_order = idx
                break
        return (prefix_order, cl_code, m_name)

    raw_items.sort(key=_class_sort_key)

    for m_name, cl_code, sess_cnt, hrs, note in raw_items:
        info = get_mentor_rate_info(m_name, cl_code)
        rec = {
            "mentor": info["mentorName"],
            "sessions": sess_cnt,
            "hours": hrs,
            "hourlyRate": info["hourlyRate"],
            "sessionRate": info["sessionRate"],
            "totalCost": sess_cnt * info["sessionRate"],
            "description": f"Giảng viên lớp {cl_code}",
            "classCode": cl_code,
            "branch": info["branch"],
            "note": note,
            "isExternal": info["isExternal"],
            "isRetake": is_retake_class(cl_code),
        }
        if info["isExternal"]:
            external_rows.append(rec)
        elif rec["isRetake"]:
            retake_rows.append(rec)
        else:
            internal_rows.append(rec)

    if external_only:
        return external_rows
    return internal_rows + retake_rows + external_rows


def _render_timesheet_6col_sheet(
    ws,
    month_label: str,
    rows: list[dict[str, Any]],
    highlight_external: bool = False,
) -> None:
    """Render the exact 6-column Timesheet Form matching user's uploaded screenshot (media_1796205438429_f3f62235.jpg)."""
    f_title = Font(name=FONT_FAMILY, size=11, bold=True, color="000000")
    f_th = Font(name=FONT_FAMILY, size=10, bold=True, color="000000")
    f_body = Font(name=FONT_FAMILY, size=10, bold=False, color="000000")
    f_bold = Font(name=FONT_FAMILY, size=10, bold=True, color="000000")
    f_piv_th_white = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
    f_piv_body = Font(name=FONT_FAMILY, size=10, bold=False, color="1E293B")

    fill_white = PatternFill("solid", fgColor="FFFFFF")
    fill_ext_beige = PatternFill("solid", fgColor="FFF2CC")
    fill_rl_soft = PatternFill("solid", fgColor="F0F9FF")
    fill_piv_hdr_gray = PatternFill("solid", fgColor="F1F5F9")
    fill_piv_blue = PatternFill("solid", fgColor="1D4ED8")
    fill_piv_total = PatternFill("solid", fgColor="DBEAFE")
    fill_piv_zebra = PatternFill("solid", fgColor="F8FAFC")

    thin_black = Side(border_style="thin", color="000000")
    thin_gray = Side(border_style="thin", color="D1D5DB")
    med_blue = Side(border_style="thin", color="1E3A8A")

    bdr_black = Border(left=thin_black, right=thin_black, top=thin_black, bottom=thin_black)
    bdr_piv = Border(left=thin_gray, right=thin_gray, top=thin_gray, bottom=thin_gray)
    bdr_piv_total = Border(left=thin_gray, right=thin_gray, top=med_blue, bottom=med_blue)

    al_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    al_left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    al_right = Alignment(horizontal="right", vertical="center", wrap_text=True)

    # 1. Title Block: Merge A1:E2 + bordered F1:F2 box matching screenshot
    ws.merge_cells("A1:E2")
    ws.merge_cells("F1:F2")
    c_title = ws.cell(1, 1, f"CHI PHÍ GIẢNG DẠY HỆ NGẮN HẠN\n({month_label})")
    c_title.font = f_title
    c_title.alignment = al_center
    for r in (1, 2):
        ws.row_dimensions[r].height = 20
        for c in range(1, 6):
            ws.cell(r, c).border = Border(
                top=thin_black if r == 1 else None,
                bottom=thin_black if r == 2 else None,
                left=thin_black if c == 1 else None,
                right=thin_black if c == 5 else None,
            )
        ws.cell(r, 6).border = Border(
            top=thin_black if r == 1 else None,
            bottom=thin_black if r == 2 else None,
            left=thin_black,
            right=thin_black,
        )

    # 2. Row 3 Headers (Cols A..F)
    left_headers = ["STT", "Giảng viên/Trợ giảng", "Số\nbuổi", "Diễn giải", "Chi Nhánh", "Ghi chú"]
    ws.row_dimensions[3].height = 30
    for c_idx, h_text in enumerate(left_headers, 1):
        cell = ws.cell(3, c_idx, h_text)
        cell.font = f_th
        cell.fill = fill_white
        cell.alignment = al_left if c_idx == 2 else al_center
        cell.border = bdr_black

    # 3. Left Data Rows (Row 4 ..)
    start_row = 4
    for idx, r_data in enumerate(rows, 1):
        cur_r = start_row + idx - 1
        ws.row_dimensions[cur_r].height = 24
        if highlight_external and r_data.get("isExternal"):
            row_fill = fill_ext_beige
        elif highlight_external and r_data.get("isRetake"):
            row_fill = fill_rl_soft
        else:
            row_fill = fill_white

        vals = [
            idx,
            r_data["mentor"],
            r_data["sessions"],
            r_data["description"],
            r_data["branch"],
            r_data.get("note", ""),
        ]
        for c_idx, val in enumerate(vals, 1):
            cell = ws.cell(cur_r, c_idx, val)
            cell.font = f_body
            cell.fill = row_fill
            cell.border = bdr_black
            if c_idx in (2, 4, 6):
                cell.alignment = al_left
            else:
                cell.alignment = al_center

    last_data_row = start_row + len(rows) - 1 if rows else start_row
    tot_row = last_data_row + 1
    ws.row_dimensions[tot_row].height = 24
    c_lbl = ws.cell(tot_row, 2, "Tổng")
    c_lbl.font = f_bold
    c_lbl.alignment = al_right
    c_lbl.border = bdr_black
    ws.cell(tot_row, 1).border = bdr_black

    c_sum = ws.cell(tot_row, 3, f"=SUM(C{start_row}:C{last_data_row})")
    c_sum.font = f_bold
    c_sum.fill = PatternFill("solid", fgColor="FFFF00")
    c_sum.border = bdr_black
    c_sum.alignment = al_center
    for c_empty in (4, 5, 6):
        ws.cell(tot_row, c_empty).border = bdr_black

    # 4. Right-Hand Pivot Summary Table (Cols H..I, starting at Row 4 — Col G is blank spacer)
    c_piv_h1 = ws.cell(4, 8, "Giảng viên/Trợ\ngiảng")
    c_piv_h1.font = f_bold
    c_piv_h1.fill = fill_piv_hdr_gray
    c_piv_h1.alignment = al_left
    c_piv_h1.border = bdr_piv

    c_piv_h2 = ws.cell(4, 9, "Tổng:Số buổi")
    c_piv_h2.font = f_piv_th_white
    c_piv_h2.fill = fill_piv_blue
    c_piv_h2.alignment = al_left
    c_piv_h2.border = bdr_piv
    ws.row_dimensions[4].height = max(ws.row_dimensions[4].height or 24, 28)

    mentor_agg: dict[str, int] = {}
    for r_data in rows:
        m = r_data["mentor"]
        mentor_agg[m] = mentor_agg.get(m, 0) + int(r_data["sessions"])

    sorted_mentors = sorted(mentor_agg.items(), key=lambda kv: (-kv[1], kv[0]))

    piv_start = 5
    for p_idx, (m_name, _) in enumerate(sorted_mentors):
        pr = piv_start + p_idx
        if ws.row_dimensions[pr].height is None:
            ws.row_dimensions[pr].height = 24
        p_fill = fill_piv_zebra if p_idx % 2 == 1 else fill_white

        c_m = ws.cell(pr, 8, m_name)
        c_m.font = f_piv_body
        c_m.fill = p_fill
        c_m.alignment = al_left
        c_m.border = bdr_piv

        c_s = ws.cell(pr, 9, f"=SUMIF($B${start_row}:$B${last_data_row}, H{pr}, $C${start_row}:$C${last_data_row})")
        c_s.font = f_piv_body
        c_s.fill = p_fill
        c_s.alignment = al_right
        c_s.border = bdr_piv
        c_s.number_format = "#,##0"

    piv_last = piv_start + len(sorted_mentors) - 1 if sorted_mentors else piv_start
    piv_tot_row = piv_last + 1
    if ws.row_dimensions[piv_tot_row].height is None:
        ws.row_dimensions[piv_tot_row].height = 24

    c_pt1 = ws.cell(piv_tot_row, 8, "Tổng")
    c_pt1.font = f_bold
    c_pt1.fill = fill_piv_total
    c_pt1.alignment = al_left
    c_pt1.border = bdr_piv_total

    c_pt2 = ws.cell(piv_tot_row, 9, f"=SUM(I{piv_start}:I{piv_last})")
    c_pt2.font = f_bold
    c_pt2.fill = fill_piv_total
    c_pt2.alignment = al_right
    c_pt2.border = bdr_piv_total
    c_pt2.number_format = "#,##0"

    col_widths = {
        1: 6,    # STT
        2: 26,   # Giảng viên/Trợ giảng
        3: 9,    # Số buổi
        4: 34,   # Diễn giải
        5: 13,   # Chi Nhánh
        6: 36,   # Ghi chú
        7: 5,    # Spacer G
        8: 26,   # Pivot Giảng viên/Trợ giảng
        9: 15,   # Pivot Tổng:Số buổi
    }
    for col_i, w in col_widths.items():
        ws.column_dimensions[get_column_letter(col_i)].width = w

    if ws.views.sheetView:
        ws.views.sheetView[0].showGridLines = True


def _render_cost_form_sheet(
    ws,
    month_label: str,
    rows: list[dict[str, Any]],
    subtitle_extra: str = "",
) -> None:
    """Render the exact 9-column Cost Form matching Tháng 10/2026 screenshot."""
    f_title = Font(name=FONT_FAMILY, size=11, bold=True, color="000000")
    f_th = Font(name=FONT_FAMILY, size=10, bold=True, color="000000")
    f_body = Font(name=FONT_FAMILY, size=10, bold=False, color="000000")
    f_bold = Font(name=FONT_FAMILY, size=10, bold=True, color="000000")
    f_piv_th_white = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
    f_piv_body = Font(name=FONT_FAMILY, size=10, bold=False, color="1E293B")

    fill_white = PatternFill("solid", fgColor="FFFFFF")
    fill_ext_beige = PatternFill("solid", fgColor="FFF2CC")
    fill_rl_soft = PatternFill("solid", fgColor="F0F9FF")
    fill_total_yellow = PatternFill("solid", fgColor="FFFF00")
    fill_piv_blue = PatternFill("solid", fgColor="1D4ED8")
    fill_piv_total = PatternFill("solid", fgColor="DBEAFE")
    fill_piv_zebra = PatternFill("solid", fgColor="F8FAFC")

    thin_black = Side(border_style="thin", color="000000")
    thin_gray = Side(border_style="thin", color="D1D5DB")
    med_blue = Side(border_style="medium", color="1D4ED8")

    bdr_black = Border(left=thin_black, right=thin_black, top=thin_black, bottom=thin_black)
    bdr_piv = Border(left=thin_gray, right=thin_gray, top=thin_gray, bottom=thin_gray)
    bdr_piv_total = Border(left=thin_gray, right=thin_gray, top=med_blue, bottom=med_blue)

    al_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    al_left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    al_right = Alignment(horizontal="right", vertical="center", wrap_text=True)

    ws.merge_cells("A1:I2")
    title_text = f"CHI PHÍ GIẢNG DẠY HỆ NGẮN HẠN{subtitle_extra}\n({month_label})"
    c_title = ws.cell(1, 1, title_text)
    c_title.font = f_title
    c_title.alignment = al_center
    for r in (1, 2):
        ws.row_dimensions[r].height = 20
        for c in range(1, 10):
            ws.cell(r, c).border = Border(
                top=thin_black if r == 1 else None,
                bottom=thin_black if r == 2 else None,
                left=thin_black if c == 1 else None,
                right=thin_black if c == 9 else None,
            )

    left_headers = [
        "STT",
        "Giảng viên/Trợ giảng",
        "Số\nbuổi",
        "Đơn giá\n(Theo giờ)",
        "Đơn giá\n(Theo buổi)",
        "Tổng tiền",
        "Diễn giải",
        "Chi Nhánh",
        "Ghi chú",
    ]
    ws.row_dimensions[3].height = 32
    for c_idx, h_text in enumerate(left_headers, 1):
        cell = ws.cell(3, c_idx, h_text)
        cell.font = f_th
        cell.fill = fill_white
        cell.alignment = al_center
        cell.border = bdr_black

    start_row = 4
    for idx, r_data in enumerate(rows, 1):
        cur_r = start_row + idx - 1
        ws.row_dimensions[cur_r].height = 24
        if r_data["isExternal"]:
            row_fill = fill_ext_beige
        elif r_data.get("isRetake"):
            row_fill = fill_rl_soft
        else:
            row_fill = fill_white

        vals = [
            idx,
            r_data["mentor"],
            r_data["sessions"],
            r_data["hourlyRate"],
            r_data["sessionRate"],
            f"=C{cur_r}*E{cur_r}",
            r_data["description"],
            r_data["branch"],
            r_data.get("note", ""),
        ]
        for c_idx, val in enumerate(vals, 1):
            cell = ws.cell(cur_r, c_idx, val)
            cell.font = f_body
            cell.fill = row_fill
            cell.border = bdr_black
            if c_idx in (4, 5, 6):
                cell.number_format = "#,##0"
                cell.alignment = al_center
            elif c_idx == 9:
                cell.alignment = al_left
            else:
                cell.alignment = al_center

    last_data_row = start_row + len(rows) - 1 if rows else start_row
    tot_row = last_data_row + 1
    ws.row_dimensions[tot_row].height = 24

    c_lbl = ws.cell(tot_row, 5, "Tổng")
    c_lbl.font = f_bold
    c_lbl.alignment = al_right

    c_sum = ws.cell(tot_row, 6, f"=SUM(F{start_row}:F{last_data_row})")
    c_sum.font = f_bold
    c_sum.fill = fill_total_yellow
    c_sum.border = bdr_black
    c_sum.number_format = "#,##0"
    c_sum.alignment = al_center

    # Right-Hand Pivot Summary Table (Cols L, M, N starting at Row 4)
    c_piv_h1 = ws.cell(4, 12, "Giảng viên/Trợ\ngiảng")
    c_piv_h1.font = f_bold
    c_piv_h1.fill = fill_white
    c_piv_h1.alignment = al_left
    c_piv_h1.border = bdr_piv

    c_piv_h2 = ws.cell(4, 13, "Tổng:Số buổi")
    c_piv_h2.font = f_piv_th_white
    c_piv_h2.fill = fill_piv_blue
    c_piv_h2.alignment = al_left
    c_piv_h2.border = bdr_piv

    c_piv_h3 = ws.cell(4, 14, "Tổng:Tổng\ntiền")
    c_piv_h3.font = f_piv_th_white
    c_piv_h3.fill = fill_piv_blue
    c_piv_h3.alignment = al_left
    c_piv_h3.border = bdr_piv
    ws.row_dimensions[4].height = max(ws.row_dimensions[4].height or 24, 28)

    mentor_agg: dict[str, list[int]] = {}
    for r_data in rows:
        m = r_data["mentor"]
        if m not in mentor_agg:
            mentor_agg[m] = [0, 0]
        mentor_agg[m][0] += int(r_data["sessions"])
        mentor_agg[m][1] += int(r_data["totalCost"])

    sorted_mentors = sorted(mentor_agg.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))

    piv_start = 5
    for p_idx, (m_name, _) in enumerate(sorted_mentors):
        pr = piv_start + p_idx
        if ws.row_dimensions[pr].height is None:
            ws.row_dimensions[pr].height = 24
        p_fill = fill_piv_zebra if p_idx % 2 == 1 else fill_white

        c_m = ws.cell(pr, 12, m_name)
        c_m.font = f_piv_body
        c_m.fill = p_fill
        c_m.alignment = al_left
        c_m.border = bdr_piv

        c_s = ws.cell(pr, 13, f"=SUMIF($B${start_row}:$B${last_data_row}, L{pr}, $C${start_row}:$C${last_data_row})")
        c_s.font = f_piv_body
        c_s.fill = p_fill
        c_s.alignment = al_right
        c_s.border = bdr_piv
        c_s.number_format = "#,##0"

        c_t = ws.cell(pr, 14, f"=SUMIF($B${start_row}:$B${last_data_row}, L{pr}, $F${start_row}:$F${last_data_row})")
        c_t.font = f_piv_body
        c_t.fill = p_fill
        c_t.alignment = al_right
        c_t.border = bdr_piv
        c_t.number_format = '#,##0" ₫"'

    piv_last = piv_start + len(sorted_mentors) - 1 if sorted_mentors else piv_start
    piv_tot_row = piv_last + 1
    if ws.row_dimensions[piv_tot_row].height is None:
        ws.row_dimensions[piv_tot_row].height = 24

    c_pt1 = ws.cell(piv_tot_row, 12, "Total")
    c_pt1.font = f_bold
    c_pt1.fill = fill_piv_total
    c_pt1.alignment = al_left
    c_pt1.border = bdr_piv_total

    c_pt2 = ws.cell(piv_tot_row, 13, f"=SUM(M{piv_start}:M{piv_last})")
    c_pt2.font = f_bold
    c_pt2.fill = fill_piv_total
    c_pt2.alignment = al_right
    c_pt2.border = bdr_piv_total
    c_pt2.number_format = "#,##0"

    c_pt3 = ws.cell(piv_tot_row, 14, f"=SUM(N{piv_start}:N{piv_last})")
    c_pt3.font = f_bold
    c_pt3.fill = fill_piv_total
    c_pt3.alignment = al_right
    c_pt3.border = bdr_piv_total
    c_pt3.number_format = '#,##0" ₫"'

    col_widths = {
        1: 6,
        2: 26,
        3: 9,
        4: 14,
        5: 14,
        6: 15,
        7: 34,
        8: 12,
        9: 34,
        10: 4,
        11: 4,
        12: 25,
        13: 13,
        14: 18,
    }
    for col_i, w in col_widths.items():
        ws.column_dimensions[get_column_letter(col_i)].width = w

    ws.auto_filter.ref = f"A3:I{last_data_row}"
    if ws.views.sheetView:
        ws.views.sheetView[0].showGridLines = True


def _render_daily_detail_sheet(ws, period_data: dict[str, Any], retake_audit: list[dict[str, Any]]) -> None:
    """Render full session-by-session audit log + Retake (RL) breakdown table."""
    f_title = Font(name=FONT_FAMILY, size=11, bold=True, color="FFFFFF")
    f_sec = Font(name=FONT_FAMILY, size=10, bold=True, color="1E3A8A")
    f_th = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
    f_body = Font(name=FONT_FAMILY, size=9, bold=False, color="0F172A")
    f_bold = Font(name=FONT_FAMILY, size=9, bold=True, color="0F172A")

    fill_navy = PatternFill("solid", fgColor="0F172A")
    fill_blue = PatternFill("solid", fgColor="1D4ED8")
    fill_sec = PatternFill("solid", fgColor="DBEAFE")
    fill_zebra = PatternFill("solid", fgColor="F8FAFC")
    fill_white = PatternFill("solid", fgColor="FFFFFF")

    thin = Side(border_style="thin", color="CBD5E1")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    al_c = Alignment(horizontal="center", vertical="center", wrap_text=True)
    al_l = Alignment(horizontal="left", vertical="center", wrap_text=True)

    ws.merge_cells("A1:I1")
    c_t = ws.cell(1, 1, "BẢNG ĐỐI SOÁT CHI TIẾT 4 LỚP HỌC LẠI (RL) & NHẬT KÝ TỪNG BUỔI DẠY TÍNH CÔNG")
    c_t.font = f_title
    c_t.fill = fill_navy
    c_t.alignment = al_c
    ws.row_dimensions[1].height = 28

    # Section A: Retake Classes Breakdown (Online Larksuite vs Portal)
    ws.merge_cells("A3:I3")
    c_s1 = ws.cell(3, 1, "I. ĐỐI SOÁT 4 LỚP HỌC LẠI (TÁCH RÕ BUỔI THỰC DẠY ONLINE/OFFLINE VS BUỔI TỰ HỌC HỆ THỐNG PORTAL)")
    c_s1.font = f_sec
    c_s1.fill = fill_sec
    c_s1.alignment = al_l
    ws.row_dimensions[3].height = 24

    rl_headers = [
        "STT",
        "Mã Lớp Học Lại",
        "Giảng viên",
        "Kỳ diễn ra",
        "Số buổi Thực dạy\n(Online Larksuite / Offline)",
        "Số buổi SV Tự học\n(Hệ thống Portal)",
        "Tổng dòng có tên GV\n(Thực dạy + Portal)",
        "Ca học",
        "Ghi chú đối soát LMS & TKB",
    ]
    ws.row_dimensions[4].height = 28
    for ci, ht in enumerate(rl_headers, 1):
        c = ws.cell(4, ci, ht)
        c.font = f_th
        c.fill = fill_blue
        c.alignment = al_c
        c.border = bdr

    r_cur = 5
    for idx, item in enumerate(retake_audit, 1):
        ws.row_dimensions[r_cur].height = 22
        vals = [
            idx,
            item["classCode"],
            item["mentor"],
            item["periodText"],
            item["liveSessions"],
            item["portalSessions"],
            item["liveSessions"] + item["portalSessions"],
            item["shift"],
            item["note"],
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(r_cur, ci, v)
            c.font = f_body
            c.fill = fill_zebra if idx % 2 == 0 else fill_white
            c.alignment = al_l if ci in (3, 9) else al_c
            c.border = bdr
        r_cur += 1

    # Total row for RL table
    ws.row_dimensions[r_cur].height = 23
    ws.cell(r_cur, 4, "Tổng cộng 4 lớp RL").font = f_bold
    ws.cell(r_cur, 4).alignment = al_c
    ws.cell(r_cur, 5, f"=SUM(E5:E{r_cur-1})").font = f_bold
    ws.cell(r_cur, 5).alignment = al_c
    ws.cell(r_cur, 6, f"=SUM(F5:F{r_cur-1})").font = f_bold
    ws.cell(r_cur, 6).alignment = al_c
    ws.cell(r_cur, 7, f"=SUM(G5:G{r_cur-1})").font = f_bold
    ws.cell(r_cur, 7).alignment = al_c
    for ci in range(1, 10):
        ws.cell(r_cur, ci).fill = fill_sec
        ws.cell(r_cur, ci).border = bdr

    # Section B: Full Session Logs
    sec2_row = r_cur + 2
    ws.merge_cells(f"A{sec2_row}:I{sec2_row}")
    c_s2 = ws.cell(sec2_row, 1, f"II. NHẬT KÝ CHI TIẾT TOÀN BỘ {len(period_data.get('sessions', []))} BUỔI GIẢNG DẠY TÍNH CÔNG")
    c_s2.font = f_sec
    c_s2.fill = fill_sec
    c_s2.alignment = al_l
    ws.row_dimensions[sec2_row].height = 24

    hdr2_row = sec2_row + 1
    log_headers = ["STT", "Ngày dạy", "Thứ", "Mã Lớp", "Giảng viên / Mentor", "Ca học", "Số giờ", "Giảng đường / Hình thức", "Tiến độ & Nội dung"]
    ws.row_dimensions[hdr2_row].height = 26
    for ci, ht in enumerate(log_headers, 1):
        c = ws.cell(hdr2_row, ci, ht)
        c.font = f_th
        c.fill = fill_blue
        c.alignment = al_c
        c.border = bdr

    for idx, s in enumerate(period_data.get("sessions", []), 1):
        rr = hdr2_row + idx
        ws.row_dimensions[rr].height = 20
        topic_txt = " — ".join(x for x in [s.get("progress", ""), s.get("topic", ""), s.get("note", "")] if x)
        vals = [
            idx,
            s["date"],
            s["weekday"],
            s["classCode"],
            s["mentor"],
            s["shift"],
            s["hours"],
            s["room"],
            topic_txt,
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(rr, ci, v)
            c.font = f_body
            c.fill = fill_zebra if idx % 2 == 0 else fill_white
            c.alignment = al_l if ci in (5, 8, 9) else al_c
            c.border = bdr

    widths = {1: 6, 2: 18, 3: 24, 4: 20, 5: 25, 6: 16, 7: 16, 8: 24, 9: 48}
    for ci, w in widths.items():
        ws.column_dimensions[get_column_letter(ci)].width = w


def export_mentor_cost_workbook(report4_data: dict[str, Any], root_dir: Path) -> Path:
    periods = report4_data["periods"]
    nov_combined = periods["nov_2026"]
    nov_short_only = periods.get("nov_2026_shortterm_only", nov_combined)
    nov_with_portal = periods.get("nov_2026_with_portal", nov_combined)
    oct_data = periods["oct_2026"]
    retake_audit = report4_data.get("retakeAudit", [])

    # --------------------------------------------------------------------------
    # WORKBOOK 1 (NEW PRIMARY FILE): Bang_Cong_Giang_Day_He_Ngan_Han_Va_Hoc_Lai_T11_2026.xlsx
    # First sheet matches 100% the 6-column form in today's uploaded screenshot!
    # --------------------------------------------------------------------------
    wb_cong = openpyxl.Workbook()

    # Sheet 1: 6-Col Form — Hệ ngắn hạn T11 (loại EMB, BK-AIE) + 4 Lớp Học lại (Thực dạy Online/Offline = 163 buổi)
    ws1 = wb_cong.active
    ws1.title = "01_Bang_Cong_T11_Va_Hoc_Lai"
    rows_nov_combined = build_cost_rows_for_period(nov_combined, external_only=False)
    _render_timesheet_6col_sheet(ws1, "Tháng 11/2026 & Học lại bổ sung", rows_nov_combined, highlight_external=False)

    # Sheet 2: 9-Col Cost Form — Hệ ngắn hạn T11 (loại EMB, BK-AIE) + 4 Lớp Học lại (Có Đơn giá & Tổng tiền)
    ws2 = wb_cong.create_sheet("02_Chi_Phi_9Cot_T11_Va_RL")
    _render_cost_form_sheet(ws2, "Tháng 11/2026 & Học lại bổ sung", rows_nov_combined)

    # Sheet 3: 6-Col Form — Riêng Hệ ngắn hạn T11/2026 (Đã loại EMB, BK-AIE = 135 buổi)
    ws3 = wb_cong.create_sheet("03_Rieng_Ngan_Han_T11")
    rows_nov_short = build_cost_rows_for_period(nov_short_only, external_only=False)
    _render_timesheet_6col_sheet(ws3, "Tháng 11/2026 — Riêng Hệ Ngắn Hạn", rows_nov_short, highlight_external=False)

    # Sheet 4: 9-Col Cost Form — Riêng Mentor Ngoài T11/2026 (Đã loại EMB, BK-AIE = 44 buổi)
    ws4 = wb_cong.create_sheet("04_Rieng_Mentor_Ngoai_T11")
    rows_nov_ext = build_cost_rows_for_period(nov_short_only, external_only=True)
    _render_cost_form_sheet(ws4, "Tháng 11/2026", rows_nov_ext, subtitle_extra=" — NHÓM MENTOR NGOÀI")

    # Sheet 5: 6-Col Form — Phương án tính cả buổi Hệ thống Portal của 3 lớp RL-2601 (175 buổi)
    ws5 = wb_cong.create_sheet("05_PA2_Tinh_Ca_Buoi_Portal")
    rows_nov_portal = build_cost_rows_for_period(nov_with_portal, external_only=False)
    _render_timesheet_6col_sheet(ws5, "Tháng 11/2026 & Học lại (Gồm cả Portal)", rows_nov_portal, highlight_external=False)

    # Sheet 6: Đối soát chi tiết 4 lớp Học lại & Nhật ký từng buổi dạy
    ws6 = wb_cong.create_sheet("06_Chi_Tiet_RL_Va_Nhat_Ky")
    _render_daily_detail_sheet(ws6, nov_combined, retake_audit)

    out_dir = root_dir / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx"
    out_dir.mkdir(parents=True, exist_ok=True)
    new_cong_path = out_dir / "Bang_Cong_Giang_Day_He_Ngan_Han_Va_Hoc_Lai_T11_2026.xlsx"
    wb_cong.save(new_cong_path)

    # --------------------------------------------------------------------------
    # WORKBOOK 2: Update Chi_Phi_Giang_Day_He_Ngan_Han_T10_T11_2026_Form_Chuan.xlsx
    # --------------------------------------------------------------------------
    wb_cost = openpyxl.Workbook()
    ws_c1 = wb_cost.active
    ws_c1.title = "Chi_Phi_T11_Gop_Hoc_Lai"
    _render_cost_form_sheet(ws_c1, "Tháng 11/2026 & Học lại bổ sung", rows_nov_combined)

    ws_c2 = wb_cost.create_sheet("Bang_Cong_6Cot_T11_Gop_RL")
    _render_timesheet_6col_sheet(ws_c2, "Tháng 11/2026 & Học lại bổ sung", rows_nov_combined, highlight_external=True)

    ws_c3 = wb_cost.create_sheet("Chi_Phi_T11_Mentor_Ngoai")
    _render_cost_form_sheet(ws_c3, "Tháng 11/2026", rows_nov_ext, subtitle_extra=" — NHÓM MENTOR NGOÀI")

    ws_c4 = wb_cost.create_sheet("Chi_Phi_T10_2026_Toan_Bo")
    oct_rows_all = build_cost_rows_for_period(oct_data, external_only=False)
    _render_cost_form_sheet(ws_c4, "Tháng 10/2026", oct_rows_all)

    cost_path = out_dir / "Chi_Phi_Giang_Day_He_Ngan_Han_T10_T11_2026_Form_Chuan.xlsx"
    wb_cost.save(cost_path)

    legacy_path = out_dir / "Thong_Ke_Cong_Day_Mentor_He_Ngan_Han_T11_2026.xlsx"
    shutil.copy2(new_cong_path, legacy_path)

    dl_dir = Path("C:/Users/DELL/Downloads")
    if dl_dir.exists():
        for src, fname in [
            (new_cong_path, new_cong_path.name),
            (cost_path, cost_path.name),
            (new_cong_path, legacy_path.name),
        ]:
            try:
                shutil.copy2(src, dl_dir / fname)
            except Exception:
                pass

    return new_cong_path
