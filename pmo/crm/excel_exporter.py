"""Xuất hồ sơ học vụ cá nhân và danh sách sinh viên ra Excel chuẩn định dạng QLĐT.

Theo đúng form mẫu của:
output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/02_Hoc_Vu_K25_Va_Doi_Soat_PTIT/Thong_Ke_No_Mon_K24_K25_Va_Ho_So_Sinh_Vien_Quay_Lai.xlsx
"""
from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT_FAMILY = "Segoe UI"

# Colors matching template
NAVY_DARK = "1E3A8A"
NAVY_HEADER = "1F4E79"
BLUE_HEADER = "1E40AF"
BLUE_SUB = "DBEAFE"
GRAY_LABEL = "F2F2F2"
ZEBRA_BG = "F8FAFC"
WHITE = "FFFFFF"

GREEN_BG = "C6EFCE"
GREEN_TEXT = "276A3C"
GREEN_SOFT_BG = "DCFCE7"
GREEN_SOFT_TEXT = "15803D"

YELLOW_BG = "FFF2CC"
YELLOW_TEXT = "B25900"
AMBER_SOFT_BG = "FEF3C7"
AMBER_SOFT_TEXT = "B45309"

RED_BG = "FFC7CE"
RED_TEXT = "9C0006"
RED_SOFT_BG = "FEE2E2"
RED_SOFT_TEXT = "B91C1C"

BORDER_THIN = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _safe_sheet_title(raw: str, fallback: str = "HO_SO_SV") -> str:
    clean = re.sub(r"[\[\]\:\*\?\/\\]", "_", raw or fallback).strip()
    return (clean or fallback)[:31]


def _classify_debt_label(s: dict[str, Any]) -> tuple[str, str, str]:
    """Trả về (nhãn phân loại nợ, màu chữ hex, màu nền hex)."""
    sum_data = s.get("summary") or {}
    failed = int(sum_data.get("failed") or 0)
    passed = int(sum_data.get("passed") or 0)
    graded = int(sum_data.get("gradedCourses") or sum_data.get("totalCourses") or 0)
    pass_rate = sum_data.get("passRate")
    cohort = s.get("cohort") or ""

    if cohort == "KS26":
        if failed == 0:
            return f"Đủ ĐK thi 100% ({passed}/{graded} môn)", GREEN_TEXT, GREEN_BG
        if failed == 1:
            return f"Cảnh báo cấm thi 1 môn ({passed}/{graded} môn đạt)", YELLOW_TEXT, YELLOW_BG
        return f"Báo động đỏ: Cấm thi {failed}/{graded} môn", RED_TEXT, RED_BG

    if failed == 0:
        return f"Không nợ môn (Hoàn thành {passed}/{graded} môn — 100%)", GREEN_TEXT, GREEN_BG
    if failed <= 2:
        pr = f"{pass_rate}%" if pass_rate is not None else "—"
        return f"Nợ nhẹ {failed}/{graded} môn — Đạt {pr} môn học", YELLOW_TEXT, YELLOW_BG
    if failed <= 5:
        pr = f"{pass_rate}%" if pass_rate is not None else "—"
        return f"Nợ trung bình-nặng ({failed}/{graded} môn Fail — Đạt {pr})", RED_TEXT, RED_BG
    return f"Nợ nặng (>5 môn: {failed} môn Fail / {passed} môn Qua)", RED_TEXT, RED_BG


def _att_rate_display(c: dict[str, Any]) -> str:
    if c.get("attendanceRate") is not None:
        return f"{c['attendanceRate']}%"
    if c.get("absenceRate") is not None:
        return f"{round(max(0.0, 100.0 - float(c['absenceRate'])), 1)}%"
    return "—"


def _el_rate_display(c: dict[str, Any]) -> str:
    if c.get("elearningRate") is not None:
        return f"{c['elearningRate']}%"
    if c.get("elearningInfo"):
        return str(c["elearningInfo"])
    return "—"


def _format_score_summary(c: dict[str, Any]) -> str:
    parts: list[str] = []
    if c.get("hackathon1") is not None:
        parts.append(f"H1: {c['hackathon1']}")
    if c.get("hackathon2") is not None:
        parts.append(f"H2: {c['hackathon2']}")
    if c.get("project") is not None:
        parts.append(f"TK/Project: {c['project']}")
    if c.get("rpoint") is not None:
        parts.append(f"RPoint: {c['rpoint']}")
    if not parts:
        lbl = (c.get("resultLabel") or "").upper()
        if any(k in lbl for k in ("QUA MÔN", "TRƯỢT", "NỢ", "KẾT THÚC", "CHƯA ĐẠT", "NGƯNG HỌC", "CẤM THI")):
            return "Đã chốt (Không có điểm TP)"
        return "Đang học / Chờ chốt điểm"
    return " | ".join(parts)


def _format_course_outcome(c: dict[str, Any]) -> tuple[str, str, str, str]:
    """Trả về (nhãn KẾT QUẢ, màu chữ, màu nền, nhận định chi tiết)."""
    lbl = (c.get("resultLabel") or "").upper()
    abs_rate = c.get("absenceRate")
    att_txt = _att_rate_display(c)
    hw_rate = c.get("homeworkRate")
    el_txt = _el_rate_display(c)
    proj = c.get("project")
    rpoint = c.get("rpoint")
    note = (c.get("note") or "").strip()

    abs_txt = f"{abs_rate}%" if abs_rate is not None else "0.0%"
    hw_txt = f"{hw_rate}%" if hw_rate is not None else "—"

    if c.get("pass") == 1 or "QUA MÔN" in lbl or "ĐỦ ĐK THI" in lbl:
        res_text = c.get("resultLabel") or ("QUA MÔN (Pass)" if c.get("source") == "MySQL" else lbl)
        detail_parts = [f"Đi học {att_txt} (vắng {abs_txt}), BTVN {hw_txt}, EL {el_txt}."]
        if proj is not None:
            detail_parts.append(f"Điểm TK/Project đạt {proj}đ.")
        if rpoint is not None:
            detail_parts.append(f"RPoint đạt {rpoint}đ.")
        if note:
            detail_parts.append(f"Ghi chú: {note}.")
        return res_text, GREEN_TEXT, GREEN_BG, " ".join(detail_parts)

    if c.get("pass") == 0 or any(k in lbl for k in ("TRƯỢT", "NỢ", "CẤM THI", "CHƯA ĐẠT", "KHÔNG ĐẠT", "NGƯNG HỌC")):
        res_text = c.get("resultLabel") or ("TRƯỢT MÔN (Fail)" if c.get("source") == "MySQL" else lbl)
        reasons: list[str] = []
        if abs_rate is not None and abs_rate > 20:
            reasons.append(f"đi học thấp {att_txt} (vắng {abs_txt} > 20%)")
        if proj is not None and proj < 50:
            reasons.append(f"điểm TK/Project chưa đạt ({proj}đ)")
        elif proj is None and c.get("source") == "MySQL":
            reasons.append("thiếu điểm bảo vệ Project cuối môn")
        if rpoint is not None and rpoint < 60:
            reasons.append(f"RPoint dưới ngưỡng ({rpoint}/100)")
        reason_str = ", ".join(reasons) if reasons else f"đi học {att_txt}, BTVN {hw_txt}, EL {el_txt}"
        eval_txt = f"Chưa đạt ({reason_str}). Cần đăng ký học lại / làm bù học phần này."
        if note:
            eval_txt += f" ({note})"
        return res_text, RED_TEXT, RED_BG, eval_txt

    if "ĐÃ KẾT THÚC" in lbl or "ĐÃ ĐÓNG" in lbl or "CHỜ DUYỆT" in lbl or c.get("isLocked"):
        res_text = c.get("resultLabel") or "ĐÃ KẾT THÚC (Chờ duyệt KQ)"
        return (
            res_text,
            YELLOW_TEXT,
            YELLOW_BG,
            f"Môn học đã kết thúc. Đi học {att_txt} (vắng {abs_txt}), BTVN {hw_txt}, EL {el_txt}.{(' ' + note) if note else ''}",
        )

    if "NGUY CƠ" in lbl or (abs_rate is not None and abs_rate >= 15):
        return (
            "CẢNH BÁO NGUY CƠ (Warning)",
            YELLOW_TEXT,
            YELLOW_BG,
            f"Đang học nhưng đi học {att_txt} (vắng {abs_txt}), BTVN {hw_txt}, EL {el_txt}. Cần CVHT nhắc nhở ngay.",
        )

    return (
        "ĐANG HỌC (In Progress)",
        YELLOW_TEXT,
        YELLOW_BG,
        f"Môn học đang triển khai. Đi học {att_txt} (vắng {abs_txt}), BTVN {hw_txt}, EL {el_txt}.",
    )


def populate_student_profile_sheet(ws: openpyxl.worksheet.worksheet.Worksheet, student: dict[str, Any]) -> None:
    """Đổ dữ liệu hồ sơ 1 sinh viên vào worksheet theo đúng mẫu Sheet 01/06/09/11."""
    ws.views.sheetView[0].showGridLines = True
    code = student.get("studentCode") or student.get("uid") or ""
    full_name = student.get("fullName") or ""
    cohort = student.get("cohort") or ""
    major = student.get("major") or ""
    main_class = student.get("mainClass") or "Chưa phân lớp"
    campus = "Hà Nội" if student.get("campus") == "HN" else ("TP. Hồ Chí Minh" if student.get("campus") == "HCM" else (student.get("campus") or "—"))
    courses = student.get("courses") or []
    sum_data = student.get("summary") or {}

    passed = int(sum_data.get("passed") or 0)
    failed = int(sum_data.get("failed") or 0)
    in_prog = int(sum_data.get("inProgress") or 0)
    total_c = int(sum_data.get("totalCourses") or len(courses))
    pass_rate = sum_data.get("passRate")
    att_rate = sum_data.get("attendanceRate")
    abs_avg = sum_data.get("avgAbsenceRate")
    hw_avg = sum_data.get("avgHomeworkRate")
    el_avg = sum_data.get("avgElearningRate")
    risk = sum_data.get("riskLevel") or "OK"

    # Column widths A..K (11 columns with explicit Đi học, BTVN, E-Learning, Kết quả)
    col_widths = {
        "A": 6.0,
        "B": 21.0,
        "C": 15.0,
        "D": 34.0,
        "E": 25.0,
        "F": 14.0,
        "G": 13.0,
        "H": 16.0,
        "I": 28.0,
        "J": 24.0,
        "K": 52.0,
    }
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width

    # Row 1: Main Title
    ws.merge_cells("A1:K1")
    ws.row_dimensions[1].height = 28
    title_cell = ws["A1"]
    title_cell.value = f"HỒ SƠ HỌC VỤ & ĐÁNH GIÁ CHI TIẾT KẾT QUẢ HỌC TẬP: {full_name.upper()} ({cohort}-{major})"
    title_cell.font = Font(name=FONT_FAMILY, size=13, bold=True, color=WHITE)
    title_cell.fill = PatternFill("solid", fgColor=NAVY_HEADER)
    title_cell.alignment = Alignment(horizontal="left", vertical="center")

    # Rows 3..6: 6-column metadata grid (F..J merged per row)
    cls_hist = " → ".join(h.get("classCode", "") for h in (student.get("classHistory") or []) if h.get("classCode")) or main_class
    debt_lbl, debt_fg, debt_bg = _classify_debt_label(student)

    if risk == "HIGH":
        risk_eval = f"NGUY CƠ CAO: Có {failed} môn nợ/cấm thi, tỷ lệ vắng TB {abs_avg or 0}%. Cần CVHT & Tư vấn viên can thiệp."
        risk_fg, risk_bg = RED_TEXT, RED_BG
        status_fg, status_bg = RED_TEXT, RED_BG
    elif risk == "MEDIUM":
        risk_eval = f"CẦN LƯU Ý: Nợ {failed} môn, chuyên cần TB đạt {att_rate or 0}%. Cần theo dõi tiến độ trả nợ môn."
        risk_fg, risk_bg = YELLOW_TEXT, YELLOW_BG
        status_fg, status_bg = YELLOW_TEXT, YELLOW_BG
    else:
        risk_eval = f"ỔN ĐỊNH: Tỷ lệ hoàn thành đạt {pass_rate if pass_rate is not None else 100}%, chuyên cần TB {att_rate or 100}%."
        risk_fg, risk_bg = GREEN_TEXT, GREEN_BG
        status_fg, status_bg = GREEN_TEXT, GREEN_BG

    failed_codes = [c.get("courseCode") or c.get("courseName") or "" for c in courses if c.get("pass") == 0 or c.get("examEligible") is False]
    passed_codes = [c.get("courseCode") or "" for c in courses if c.get("pass") == 1 or c.get("examEligible") is True]

    action_plan = (
        f"Đăng ký học lại / trả nợ {len(failed_codes)} học phần ({', '.join(failed_codes[:5])})"
        if failed_codes
        else "Duy trì tiến độ học tập chính khóa và chuẩn bị xét điều kiện thực tập / tốt nghiệp đúng hạn."
    )

    meta_rows = [
        (
            3,
            ("Mã sinh viên (LMS / QLĐT):", code, None, None),
            ("Họ và tên:", full_name, None, None),
            ("Khóa / Lộ trình lớp:", f"{cohort}-{major} / {main_class} (Lịch sử: {cls_hist})", None, None),
        ),
        (
            4,
            ("Ngày sinh / CCCD:", f"{student.get('dob') or '—'} | {student.get('cccd') or '—'}", None, None),
            ("Email học viên:", student.get("email") or "—", None, None),
            ("Số điện thoại / Cơ sở:", f"{student.get('phone') or '—'} | Cơ sở {campus}", None, None),
        ),
        (
            5,
            ("Trạng thái trên hệ thống:", f"{student.get('status') or 'ĐANG HỌC'}{(' · ' + student['cohortTag']) if student.get('cohortTag') else ''}", status_fg, status_bg),
            ("Phân loại học vụ:", debt_lbl, debt_fg, debt_bg),
            ("Đánh giá nguy cơ:", risk_eval, risk_fg, risk_bg),
        ),
        (
            6,
            ("Tổng lượt môn ghi nhận:", f"{total_c} môn ({passed} Đạt | {failed} Nợ/Cấm thi | {in_prog} Đang học)", None, None),
            ("Đi học · BTVN · E-Learning TB:", f"Đi học: {att_rate if att_rate is not None else '—'}% | BTVN: {hw_avg if hw_avg is not None else '—'}% | EL: {el_avg if el_avg is not None else '—'}%", None, None),
            ("Kế hoạch hành động:", action_plan, None, None),
        ),
    ]

    for row_idx, col1, col2, col3 in meta_rows:
        ws.row_dimensions[row_idx].height = 24
        ws.merge_cells(start_row=row_idx, start_column=6, end_row=row_idx, end_column=11)
        entries = [(1, 2, col1), (3, 4, col2), (5, 6, col3)]
        for lbl_col, val_col, (lbl_txt, val_txt, v_fg, v_bg) in entries:
            c_lbl = ws.cell(row_idx, lbl_col, lbl_txt)
            c_lbl.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="333333")
            c_lbl.fill = PatternFill("solid", fgColor=GRAY_LABEL)
            c_lbl.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            c_lbl.border = BORDER_THIN

            c_val = ws.cell(row_idx, val_col, val_txt)
            c_val.font = Font(name=FONT_FAMILY, size=9.5, bold=bool(v_fg), color=v_fg or "000000")
            c_val.fill = PatternFill("solid", fgColor=v_bg or WHITE)
            c_val.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            c_val.border = BORDER_THIN
        for extra_col in range(7, 12):
            ws.cell(row_idx, extra_col).border = BORDER_THIN
            if col3[3]:
                ws.cell(row_idx, extra_col).fill = PatternFill("solid", fgColor=col3[3])

    # Row 8: Section I Header
    ws.merge_cells("A8:K8")
    ws.row_dimensions[8].height = 24
    sec1 = ws["A8"]
    sec1.value = f"I. BẢNG CHI TIẾT TÌNH TRẠNG {len(courses)} MÔN HỌC ĐÃ ĐƯỢC GHI NHẬN TRÊN HỆ THỐNG LMS & QLĐT"
    sec1.font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY_HEADER)
    sec1.alignment = Alignment(horizontal="left", vertical="center")

    # Row 9: Table Headers (11 columns A..K)
    headers = [
        "STT",
        "Học kỳ",
        "Mã môn học",
        "Tên môn học",
        "Lớp học / Giảng viên",
        "Tỷ lệ đi học (%)",
        "Tỷ lệ BTVN (%)",
        "Tỷ lệ E-Learning (%)",
        "Điểm (H1 / H2 / Project / RP / TK)",
        "KẾT QUẢ",
        "Đánh giá chi tiết & Hướng xử lý học vụ",
    ]
    ws.row_dimensions[9].height = 28
    for idx, h_text in enumerate(headers, start=1):
        cell = ws.cell(9, idx, h_text)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=NAVY_HEADER)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER_THIN

    # Course rows starting at row 10
    curr_row = 10
    for idx, c in enumerate(courses, start=1):
        ws.row_dimensions[curr_row].height = 34
        sem_lbl = c.get("semesterGroup") or c.get("semester") or "—"
        cls_teacher = c.get("className") or "—"
        if c.get("teacherName"):
            cls_teacher = f"{cls_teacher} ({c['teacherName']})"
        att_str = _att_rate_display(c)
        hw_str = f"{c['homeworkRate']}%" if c.get("homeworkRate") is not None else "—"
        el_str = _el_rate_display(c)
        score_str = _format_score_summary(c)
        res_txt, res_fg, res_bg, eval_txt = _format_course_outcome(c)

        row_vals = [
            idx,
            sem_lbl,
            c.get("courseCode") or "—",
            c.get("courseName") or "—",
            cls_teacher,
            att_str,
            hw_str,
            el_str,
            score_str,
            res_txt,
            eval_txt,
        ]
        row_bg = ZEBRA_BG if idx % 2 == 0 else WHITE
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(curr_row, c_idx, val)
            cell.border = BORDER_THIN
            if c_idx == 10:
                cell.font = Font(name=FONT_FAMILY, size=9, bold=True, color=res_fg)
                cell.fill = PatternFill("solid", fgColor=res_bg)
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                is_low_att = c_idx == 6 and (c.get("absenceRate") or 0) >= 20
                cell.font = Font(
                    name=FONT_FAMILY,
                    size=9,
                    bold=(c_idx in (1, 3) or is_low_att),
                    color=RED_TEXT if is_low_att else "000000",
                )
                cell.fill = PatternFill("solid", fgColor=row_bg)
                align_h = "center" if c_idx in (1, 2, 3, 6, 7, 8) else "left"
                cell.alignment = Alignment(horizontal=align_h, vertical="center", wrap_text=True)
        curr_row += 1

    # Section II: Behavioral & Academic Analysis
    curr_row += 1
    ws.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=11)
    ws.row_dimensions[curr_row].height = 24
    sec2 = ws.cell(curr_row, 1, f"II. PHÂN TÍCH DIỄN BIẾN HÀNH VI HỌC TẬP & NỀ NẾP CỦA SINH VIÊN {full_name.upper()}")
    sec2.font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY_HEADER)
    sec2.alignment = Alignment(horizontal="left", vertical="center")

    high_abs_courses = [c.get("courseCode") or "" for c in courses if (c.get("absenceRate") or 0) >= 20]
    bullets_sec2 = [
        f"• Về nề nếp chuyên cần (Attendance): Tỷ lệ chuyên cần trung bình đạt {att_rate if att_rate is not None else '—'}% (tỷ lệ vắng trung bình {abs_avg or 0}%). "
        + (
            f"Có {len(high_abs_courses)} môn vắng từ 20% trở lên ({', '.join(high_abs_courses[:6])})."
            if high_abs_courses
            else "Tất cả các môn học đều đảm bảo tỷ lệ chuyên cần trong ngưỡng an toàn (< 20% vắng)."
        ),
        f"• Về ý thức hoàn thành bài tập & E-Learning: Tỷ lệ làm BTVN trung bình đạt {hw_avg if hw_avg is not None else '—'}%, tỷ lệ E-Learning trung bình đạt {el_avg if el_avg is not None else '—'}%. "
        + (
            f"Điểm Project trung bình: {sum_data.get('avgProject')}đ."
            if sum_data.get("avgProject") is not None
            else (f"Điểm R-Point trung bình: {sum_data.get('avgRPoint')}đ." if sum_data.get("avgRPoint") is not None else "")
        ),
        f"• Tỷ lệ tích lũy môn học: Đã đạt / đủ ĐK thi {passed}/{total_c} môn ({pass_rate if pass_rate is not None else 0}%). "
        + (
            f"Các môn đã hoàn thành: {', '.join(passed_codes[:10])}."
            if passed_codes
            else "Chưa có môn hoàn thành."
        ),
        f"• Tình trạng nợ môn / cấm thi: {failed} môn"
        + (f" ({', '.join(failed_codes)})." if failed_codes else " (Không có môn nợ)."),
        f"• Kết luận phân loại học vụ: {debt_lbl}. {risk_eval}",
    ]

    for b_txt in bullets_sec2:
        curr_row += 1
        ws.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=11)
        ws.row_dimensions[curr_row].height = 21
        b_cell = ws.cell(curr_row, 1, b_txt)
        b_cell.font = Font(name=FONT_FAMILY, size=9.5, color="000000")
        b_cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    # Section III: Action Plan & Advisor Notes
    curr_row += 2
    ws.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=11)
    ws.row_dimensions[curr_row].height = 24
    sec3 = ws.cell(
        curr_row,
        1,
        f"III. TỔNG KẾT HỌC LỰC & KẾ HOẠCH HÀNH ĐỘNG CỦA CỐ VẤN HỌC TẬP (CVHT) & TƯ VẤN VIÊN ({main_class})",
    )
    sec3.font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY_HEADER)
    sec3.alignment = Alignment(horizontal="left", vertical="center")

    notes = student.get("notes") or []
    steps_sec3 = [
        f"1. Đánh giá tổng quan: Sinh viên {full_name} ({code}) thuộc khóa {cohort} - {major} ({campus}), hiện xếp tại lớp {main_class}.",
        "2. Kế hoạch phối hợp giữa Cố vấn học tập (CVHT) và Tư vấn viên:",
        (
            f"   - Bước 1 (Xử lý nợ môn): Hướng dẫn sinh viên đăng ký học lại / làm bù đồ án cho {len(failed_codes)} môn chưa đạt ({', '.join(failed_codes)})."
            if failed_codes
            else "   - Bước 1 (Duy trì phong độ): Động viên sinh viên giữ vững kỷ luật chuyên cần và điểm số ở các học phần tiếp theo."
        ),
        "   - Bước 2 (Giám sát chuyên cần & E-Learning): Theo dõi sát tỷ lệ điểm danh hàng tuần trên LMS AI, nhắc nhở ngay nếu phát sinh buổi vắng không phép.",
        f"   - Bước 3 (Thông tin liên hệ trực tiếp): SĐT sinh viên: {student.get('phone') or '—'} | Email: {student.get('email') or '—'}.",
    ]
    if notes:
        steps_sec3.append(f"3. Nhật ký Tư vấn viên đã ghi nhận ({len(notes)} ghi chú):")
        for n in notes[:6]:
            steps_sec3.append(
                f"   • [{n.get('createdAt', '')}] {n.get('author', 'TVV')} ({n.get('tag', '')}): {n.get('content', '')}"
            )

    for s_txt in steps_sec3:
        curr_row += 1
        ws.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=11)
        ws.row_dimensions[curr_row].height = 21
        s_cell = ws.cell(curr_row, 1, s_txt)
        s_cell.font = Font(name=FONT_FAMILY, size=9.5, bold=s_txt.startswith(("1.", "2.", "3.")), color="000000")
        s_cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)


def build_single_student_workbook_bytes(student: dict[str, Any]) -> bytes:
    """Tạo file Excel .xlsx cho 1 sinh viên theo đúng form hồ sơ mẫu."""
    wb = openpyxl.Workbook()
    ws = wb.active
    code = student.get("studentCode") or student.get("uid") or "SV"
    cohort = student.get("cohort") or ""
    ws.title = _safe_sheet_title(f"HO_SO_{code}_{cohort}")
    populate_student_profile_sheet(ws, student)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_student_list_workbook_bytes(students: list[dict[str, Any]], title_suffix: str = "TOAN_VIEN") -> bytes:
    """Tạo file Excel .xlsx gồm Sheet 00 Tổng hợp hệ/khóa và các Sheet danh sách chi tiết theo đúng form mẫu."""
    wb = openpyxl.Workbook()
    ws0 = wb.active
    ws0.title = "00_TONG_HOP_TOAN_KHOA"
    ws0.views.sheetView[0].showGridLines = True

    # Column widths for Sheet 00
    col_w0 = {
        "A": 6.0, "B": 22.0, "C": 22.0, "D": 15.0, "E": 12.0, "F": 18.0,
        "G": 16.0, "H": 18.0, "I": 16.0, "J": 13.0, "K": 20.0, "L": 22.0,
        "M": 21.0, "N": 21.0,
    }
    for k, w in col_w0.items():
        ws0.column_dimensions[k].width = w

    ws0.merge_cells("A1:N1")
    ws0.row_dimensions[1].height = 28
    c1 = ws0["A1"]
    c1.value = "BÁO CÁO THỐNG KÊ TÌNH HÌNH HỌC TẬP, TỶ LỆ HOÀN THÀNH VÀ SỐ MÔN NỢ (KS24 · KS25 · KS26)"
    c1.font = Font(name=FONT_FAMILY, size=13, bold=True, color=WHITE)
    c1.fill = PatternFill("solid", fgColor=NAVY_DARK)
    c1.alignment = Alignment(horizontal="center", vertical="center")

    ws0.merge_cells("A2:N2")
    ws0.row_dimensions[2].height = 22
    c2 = ws0["A2"]
    c2.value = f"Nguồn dữ liệu: CSDL Quản lý Đào tạo (MySQL 3307) & Kho LMS AI  |  Thời điểm trích xuất: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    c2.font = Font(name=FONT_FAMILY, size=10, bold=True, color="1E293B")
    c2.fill = PatternFill("solid", fgColor=BLUE_SUB)
    c2.alignment = Alignment(horizontal="center", vertical="center")

    headers0 = [
        "STT", "Hệ / Khóa Đào tạo", "Chuyên ngành", "Cơ sở", "Tổng số SV",
        "Tổng lượt môn học", "Số môn ĐÃ QUA", "% Đã qua (Tích lũy)",
        "Số môn NỢ (Fail)", "% Nợ môn", "Tỷ lệ hoàn thành TB/SV",
        "SV không nợ môn (100%)", "SV nợ nhẹ (1-2 môn)", "SV nợ nặng (≥3 môn)",
    ]
    ws0.row_dimensions[4].height = 28
    for idx, h in enumerate(headers0, start=1):
        cell = ws0.cell(4, idx, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=BLUE_HEADER)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER_THIN

    # Group students by (cohort, major)
    groups_order = [
        ("KS24", "CNTT", "Khóa KS24 - CNTT", "Công nghệ Thông tin"),
        ("KS25", "CNTT", "Khóa KS25 - CNTT", "Công nghệ Thông tin"),
        ("KS25", "QTKD", "Khóa KS25 - QTKD", "Quản trị Kinh doanh"),
        ("KS26", "CNTT", "Khóa KS26 - CNTT", "Công nghệ Thông tin"),
        ("KS26", "QTKD", "Khóa KS26 - QTKD", "Quản trị Kinh doanh"),
    ]

    row_cursor = 5
    tot_sv = tot_courses = tot_pass = tot_fail = tot_zero = tot_light = tot_heavy = 0
    group_buckets: list[tuple[str, str, list[dict[str, Any]]]] = []

    for stt, (coh, maj, label, maj_name) in enumerate(groups_order, start=1):
        sub = [s for s in students if s.get("cohort") == coh and s.get("major") == maj]
        if not sub:
            continue
        group_buckets.append((f"{coh}_{maj}", f"{label} ({ maj_name })", sub))
        campuses = sorted({s.get("campus") or "HN" for s in sub})
        campus_lbl = "Hà Nội & HCM" if len(campuses) > 1 else ("Hà Nội" if campuses[0] == "HN" else "TP.HCM")

        n_sv = len(sub)
        n_courses = sum(int((s.get("summary") or {}).get("totalCourses") or 0) for s in sub)
        n_pass = sum(int((s.get("summary") or {}).get("passed") or 0) for s in sub)
        n_fail = sum(int((s.get("summary") or {}).get("failed") or 0) for s in sub)
        pr_rates = [float((s.get("summary") or {}).get("passRate")) for s in sub if (s.get("summary") or {}).get("passRate") is not None]
        avg_pr = round(sum(pr_rates) / len(pr_rates), 1) if pr_rates else 0.0

        c_zero = sum(1 for s in sub if int((s.get("summary") or {}).get("failed") or 0) == 0)
        c_light = sum(1 for s in sub if 1 <= int((s.get("summary") or {}).get("failed") or 0) <= 2)
        c_heavy = sum(1 for s in sub if int((s.get("summary") or {}).get("failed") or 0) >= 3)

        tot_sv += n_sv
        tot_courses += n_courses
        tot_pass += n_pass
        tot_fail += n_fail
        tot_zero += c_zero
        tot_light += c_light
        tot_heavy += c_heavy

        pass_pct = f"{round(n_pass / n_courses * 100, 1)}%" if n_courses else "0.0%"
        fail_pct = f"{round(n_fail / n_courses * 100, 1)}%" if n_courses else "0.0%"

        row_vals = [
            str(stt),
            label,
            maj_name,
            campus_lbl,
            n_sv,
            n_courses,
            n_pass,
            pass_pct,
            n_fail,
            fail_pct,
            f"{avg_pr}%",
            f"{c_zero} ({round(c_zero / n_sv * 100, 1)}%)",
            f"{c_light} ({round(c_light / n_sv * 100, 1)}%)",
            f"{c_heavy} ({round(c_heavy / n_sv * 100, 1)}%)",
        ]
        ws0.row_dimensions[row_cursor].height = 24
        bg = ZEBRA_BG if row_cursor % 2 == 0 else WHITE
        for c_i, val in enumerate(row_vals, start=1):
            cell = ws0.cell(row_cursor, c_i, val)
            cell.border = BORDER_THIN
            if c_i == 8:
                cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color=GREEN_SOFT_TEXT)
                cell.fill = PatternFill("solid", fgColor=GREEN_SOFT_BG)
            elif c_i == 10:
                cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color=RED_SOFT_TEXT)
                cell.fill = PatternFill("solid", fgColor=RED_SOFT_BG)
            elif c_i == 14:
                cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color=AMBER_SOFT_TEXT)
                cell.fill = PatternFill("solid", fgColor=AMBER_SOFT_BG)
            else:
                cell.font = Font(name=FONT_FAMILY, size=9.5, bold=(c_i in (1, 2, 5)), color="0F172A")
                cell.fill = PatternFill("solid", fgColor=bg)
            cell.alignment = Alignment(horizontal="center" if c_i != 2 and c_i != 3 else "left", vertical="center")
        row_cursor += 1

    # Total row
    if tot_sv > 0:
        ws0.row_dimensions[row_cursor].height = 26
        tot_pass_pct = f"{round(tot_pass / tot_courses * 100, 1)}%" if tot_courses else "0.0%"
        tot_fail_pct = f"{round(tot_fail / tot_courses * 100, 1)}%" if tot_courses else "0.0%"
        tot_vals = [
            "★",
            "TỔNG CỘNG TOÀN BỘ",
            "Toàn viện",
            "HN & HCM",
            tot_sv,
            tot_courses,
            tot_pass,
            tot_pass_pct,
            tot_fail,
            tot_fail_pct,
            tot_pass_pct,
            f"{tot_zero} ({round(tot_zero / tot_sv * 100, 1)}%)",
            f"{tot_light} ({round(tot_light / tot_sv * 100, 1)}%)",
            f"{tot_heavy} ({round(tot_heavy / tot_sv * 100, 1)}%)",
        ]
        for c_i, val in enumerate(tot_vals, start=1):
            cell = ws0.cell(row_cursor, c_i, val)
            cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY_DARK)
            cell.fill = PatternFill("solid", fgColor=BLUE_SUB)
            cell.alignment = Alignment(horizontal="center" if c_i not in (2, 3) else "left", vertical="center")
            cell.border = BORDER_THIN

    # Detailed List Sheets (matching Sheet 03/04/05 format)
    for sheet_idx, (grp_code, grp_title, sub_students) in enumerate(group_buckets, start=1):
        ws_d = wb.create_sheet(title=_safe_sheet_title(f"{sheet_idx:02d}_DS_{grp_code}"))
        ws_d.views.sheetView[0].showGridLines = True
        col_wd = {
            "A": 6.5, "B": 16.0, "C": 26.0, "D": 18.0, "E": 15.0,
            "F": 28.0, "G": 10.0, "H": 16.0, "I": 15.0, "J": 15.0,
            "K": 18.0, "L": 16.0, "M": 28.0,
        }
        for k, w in col_wd.items():
            ws_d.column_dimensions[k].width = w

        ws_d.merge_cells("A1:M1")
        ws_d.row_dimensions[1].height = 28
        t_cell = ws_d["A1"]
        t_cell.value = f"DANH SÁCH CHI TIẾT TÌNH HÌNH HỌC TẬP & NỢ MÔN SINH VIÊN: {grp_title.upper()}"
        t_cell.font = Font(name=FONT_FAMILY, size=12, bold=True, color=WHITE)
        t_cell.fill = PatternFill("solid", fgColor=NAVY_DARK)
        t_cell.alignment = Alignment(horizontal="left", vertical="center")

        d_headers = [
            "STT", "Mã Sinh viên", "Họ và tên Sinh viên", "Lớp chính",
            "Số điện thoại", "Email cá nhân", "Cơ sở", "Tổng môn ghi nhận",
            "Số môn ĐÃ QUA", "Số môn NỢ (Fail)", "Tỷ lệ hoàn thành (%)",
            "Chuyên cần TB (%)", "Phân loại Nợ môn & Học vụ",
        ]
        ws_d.row_dimensions[3].height = 26
        for idx, h in enumerate(d_headers, start=1):
            c = ws_d.cell(3, idx, h)
            c.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color=WHITE)
            c.fill = PatternFill("solid", fgColor=BLUE_HEADER)
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = BORDER_THIN

        # Sort by failed desc, then fullName
        sorted_sub = sorted(
            sub_students,
            key=lambda x: (-int((x.get("summary") or {}).get("failed") or 0), x.get("fullName") or ""),
        )
        for s_idx, st in enumerate(sorted_sub, start=1):
            r_num = s_idx + 3
            ws_d.row_dimensions[r_num].height = 22
            sm = st.get("summary") or {}
            t_c = int(sm.get("totalCourses") or 0)
            p_c = int(sm.get("passed") or 0)
            f_c = int(sm.get("failed") or 0)
            p_rate = f"{sm.get('passRate')}%" if sm.get("passRate") is not None else "—"
            att_r = f"{sm.get('attendanceRate')}%" if sm.get("attendanceRate") is not None else "—"

            if f_c == 0:
                cat_txt, cat_fg, cat_bg = "Không nợ môn (100%)", GREEN_SOFT_TEXT, GREEN_SOFT_BG
            elif f_c <= 2:
                cat_txt, cat_fg, cat_bg = f"Nợ nhẹ ({f_c} môn)", AMBER_SOFT_TEXT, AMBER_SOFT_BG
            elif f_c <= 5:
                cat_txt, cat_fg, cat_bg = f"Nợ trung bình ({f_c} môn)", RED_SOFT_TEXT, RED_SOFT_BG
            else:
                cat_txt, cat_fg, cat_bg = f"Nợ nặng (>5 môn: {f_c} môn)", RED_SOFT_TEXT, RED_SOFT_BG

            vals = [
                s_idx,
                st.get("studentCode") or st.get("uid") or "",
                st.get("fullName") or "",
                st.get("mainClass") or "",
                st.get("phone") or "",
                st.get("email") or "",
                st.get("campus") or "",
                t_c,
                p_c,
                f_c,
                p_rate,
                att_r,
                cat_txt,
            ]
            row_bg = ZEBRA_BG if s_idx % 2 == 0 else WHITE
            for c_i, v in enumerate(vals, start=1):
                cell = ws_d.cell(r_num, c_i, v)
                cell.border = BORDER_THIN
                if c_i == 9:
                    cell.font = Font(name=FONT_FAMILY, size=9, bold=True, color=GREEN_SOFT_TEXT)
                    cell.fill = PatternFill("solid", fgColor=GREEN_SOFT_BG)
                elif c_i == 10 and f_c > 0:
                    cell.font = Font(name=FONT_FAMILY, size=9, bold=True, color=RED_SOFT_TEXT)
                    cell.fill = PatternFill("solid", fgColor=RED_SOFT_BG)
                elif c_i == 13:
                    cell.font = Font(name=FONT_FAMILY, size=9, bold=True, color=cat_fg)
                    cell.fill = PatternFill("solid", fgColor=cat_bg)
                else:
                    cell.font = Font(name=FONT_FAMILY, size=9, bold=(c_i in (2, 3)), color="0F172A")
                    cell.fill = PatternFill("solid", fgColor=row_bg)
                cell.alignment = Alignment(
                    horizontal="center" if c_i in (1, 2, 4, 5, 7, 8, 9, 10, 11, 12) else "left",
                    vertical="center",
                )

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
