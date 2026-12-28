"""Báo cáo tình trạng & Điểm danh hằng ngày các lớp Tiếng Anh Jaxtina (READ-ONLY LMS).

Chức năng:
1. Quét dữ liệu trực tiếp từ LMS (chỉ đọc) cho toàn bộ 12 lớp Jaxtina:
   - Thông tin lớp, môn học, giảng viên, phòng học, cơ sở, lịch học tuần.
   - Danh sách sinh viên đầy đủ + trạng thái điểm danh theo từng ngày (P / L / E / A / -).
   - Lưu cache lịch sử theo ngày tại `data/processed/jaxtina_attendance_full.json`.
2. Xuất 12 file Excel điểm danh từng lớp theo đúng mẫu Attendance Register chuẩn Jaxtina
   (`Report_Diem_Danh_<Ma_Lop>.xlsx`) tại `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/Jaxtina_Diem_Danh/`.
3. Dựng báo cáo HTML tổng quan hằng ngày + danh mục vấn đề cần xử lý ngay tại
   `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/03_Bao_Cao_Diem_Danh_Jaxtina_Hang_Ngay.html`.
"""
from __future__ import annotations

import html
import json
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from pmo.config import ROOT
from pmo.connectors import lms

CRM_PATH = ROOT / "data" / "crm" / "students_360.json"
OUT_JSON = ROOT / "data" / "processed" / "jaxtina_attendance_full.json"
EXCEL_DIR = ROOT / "output" / "03_chuyen_de_va_tai_lieu" / "Jaxtina_Diem_Danh"
HTML_OUT = (
    ROOT
    / "output"
    / "03_chuyen_de_va_tai_lieu"
    / "DOITAC_Ngay_Diem_Danh_Jaxtina.html"
)

COURSE_START_DATE = date(2026, 12, 14)

DOW_VN_TO_PY = {"T2": 0, "T3": 1, "T4": 2, "T5": 3, "T6": 4, "T7": 5, "CN": 6}
PY_TO_DOW_VN = {v: k for k, v in DOW_VN_TO_PY.items()}


def _strip_vn_accents(text: str) -> str:
    """Chuyển chuỗi tiếng Việt về dạng không dấu chữ thường (đ -> d) để sắp xếp chuẩn Alphabet A-Z."""
    s = str(text or "").strip().lower().replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def _vn_alpha_sort_key(sv: dict[str, Any]) -> tuple[str, str, str, str, str]:
    """Khóa sắp xếp chuẩn Alphabet A-Z theo Tên (bỏ hậu tố số như 'Duy 2') -> Họ tên đầy đủ -> Mã SV."""
    fn = " ".join(str(sv.get("fullName") or "").strip().split())
    parts = [p for p in fn.split(" ") if p]
    name_parts = [p for p in parts if not p.isdigit()]
    given_raw = name_parts[-1] if name_parts else (parts[-1] if parts else "")
    return (
        _strip_vn_accents(given_raw),
        given_raw.lower(),
        _strip_vn_accents(fn),
        fn.lower(),
        str(sv.get("studentCode") or "").strip().upper(),
    )


def _load_crm_index() -> tuple[dict[str, dict], dict[str, dict]]:
    by_code: dict[str, dict] = {}
    by_name: dict[str, dict] = {}
    if not CRM_PATH.exists():
        return by_code, by_name
    raw = json.loads(CRM_PATH.read_text(encoding="utf-8"))
    items = raw.get("students", raw) if isinstance(raw, dict) else raw
    for s in items:
        if not isinstance(s, dict):
            continue
        code = str(s.get("studentCode") or s.get("code") or "").strip().upper()
        name = str(s.get("fullName") or s.get("name") or "").strip().lower()
        if code:
            by_code[code] = s
        if name and name not in by_name:
            by_name[name] = s
    return by_code, by_name


def _fmt_time_12h(hhmm: str) -> str:
    if not hhmm or ":" not in hhmm:
        return hhmm or ""
    h_s, m_s = hhmm.split(":", 1)
    h = int(h_s)
    ampm = "am" if h < 12 else "pm"
    h12 = h if 1 <= h <= 12 else (12 if h == 0 else h - 12)
    return f"{h12:02d}:{m_s}{ampm}"


def _generate_planned_sessions(
    weekly_slots: list[dict[str, Any]], planned_count: int, start_d: date
) -> list[dict[str, Any]]:
    """Mở rộng lịch tuần thực tế từ LMS thành đủ planned_count buổi học."""
    if not weekly_slots:
        return []
    # Sắp xếp theo thứ trong tuần + giờ bắt đầu
    slots = sorted(
        weekly_slots,
        key=lambda x: (DOW_VN_TO_PY.get(x["dayOfWeek"], 9), x["startTime"]),
    )
    sessions: list[dict[str, Any]] = []
    cur = start_d
    # Quét tối đa 220 ngày để đủ 24 hoặc 32 buổi
    for _ in range(220):
        if len(sessions) >= planned_count:
            break
        dow_vn = PY_TO_DOW_VN[cur.weekday()]
        for sl in slots:
            if sl["dayOfWeek"] == dow_vn and len(sessions) < planned_count:
                week_idx = ((cur - start_d).days // 7) + 1
                sessions.append(
                    {
                        "index": len(sessions) + 1,
                        "date": cur.isoformat(),
                        "dayOfWeek": dow_vn,
                        "weekLabel": f"W{week_idx} ({dow_vn})",
                        "dateTimeLabel": f"{cur.strftime('%d/%m')} {_fmt_time_12h(sl['startTime'])}",
                        "startTime": sl["startTime"],
                        "endTime": sl["endTime"],
                        "room": sl.get("room") or "",
                        "campus": sl.get("campus") or "",
                    }
                )
        cur += timedelta(days=1)
    return sessions


def fetch_jaxtina_attendance(target_date: str | None = None) -> dict[str, Any]:
    """Quét dữ liệu READ-ONLY từ LMS cho 12 lớp Jaxtina và lưu cache theo ngày."""
    today_d = date.fromisoformat(target_date) if target_date else date.today()
    today_iso = today_d.isoformat()

    # Giữ lịch sử các ngày đã quét trước đó nếu có
    existing: dict[str, Any] = {}
    if OUT_JSON.exists():
        try:
            existing = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    by_code, by_name = _load_crm_index()

    found = lms.call_tool("lms_find_classes", {"search": "Jaxtina", "limit": 50})
    cls_items = sorted(
        [c for c in found.get("items", []) if "jaxtina" in str(c.get("name", "")).lower()],
        key=lambda x: str(x.get("name", "")),
    )

    # Danh sách các ngày cần đồng bộ điểm danh từ ngày khai giảng tới target_date
    scan_dates: list[str] = []
    d_cursor = COURSE_START_DATE
    while d_cursor <= today_d:
        scan_dates.append(d_cursor.isoformat())
        d_cursor += timedelta(days=1)

    classes_out: list[dict[str, Any]] = []
    for cls in cls_items:
        class_id = cls["id"]
        class_name = cls["name"]
        campus_region = "TP.HCM" if class_name.startswith("HCM-") else "Hà Nội"

        cc_res = lms.call_tool("lms_list_course_classes", {"classId": class_id})
        cc_list = cc_res.get("items", []) if isinstance(cc_res, dict) else cc_res
        if not cc_list:
            continue
        cc = cc_list[0]
        course_class_id = cc["courseClassId"]
        course_code = cc.get("courseCode") or ""
        course_name = cc.get("courseName") or ""
        teacher_name = cc.get("teacherName") or ""

        # 1. Lấy lịch tuần chuẩn (7 ngày từ khai giảng)
        tt = lms.call_tool(
            "lms_timetable_sessions",
            {
                "classId": class_id,
                "from": COURSE_START_DATE.isoformat(),
                "to": (COURSE_START_DATE + timedelta(days=6)).isoformat(),
                "limit": 30,
            },
        )
        tt_items = tt.get("items", [])
        weekly_slots: list[dict[str, Any]] = []
        seen_slot_keys: set[tuple[str, str]] = set()
        for it in tt_items:
            key = (it.get("dayOfWeek", ""), it.get("startTime", ""))
            if key in seen_slot_keys:
                continue
            seen_slot_keys.add(key)
            if not teacher_name and isinstance(it.get("assignedTeacher"), dict):
                teacher_name = it["assignedTeacher"].get("fullName") or ""
            weekly_slots.append(
                {
                    "dayOfWeek": it.get("dayOfWeek", ""),
                    "startTime": it.get("startTime", ""),
                    "endTime": it.get("endTime", ""),
                    "room": it.get("room") or "",
                    "campus": it.get("campus") or "",
                }
            )
        weekly_slots.sort(key=lambda x: (DOW_VN_TO_PY.get(x["dayOfWeek"], 9), x["startTime"]))

        # 2. Lấy danh sách SV & sĩ số chuẩn từ lms_course_class_statistics
        st = lms.call_tool("lms_course_class_statistics", {"courseClassId": course_class_id})
        raw_students = st.get("students") or []
        planned_sessions = 32 if "105" in course_code else 24
        if raw_students:
            ps = (raw_students[0].get("absence") or {}).get("plannedSessions")
            if isinstance(ps, int) and ps > 0:
                planned_sessions = ps

        sessions = _generate_planned_sessions(weekly_slots, planned_sessions, COURSE_START_DATE)
        session_dates_set = {s["date"] for s in sessions}

        # 3. Lấy điểm danh chi tiết theo từng ngày có lịch học từ khai giảng đến target_date
        daily_att: dict[str, dict[str, str]] = {}  # date -> {studentId: 'P'|'L'|'E'|'A'}
        daily_marked_counts: dict[str, int] = {}
        for d_iso in scan_dates:
            if d_iso not in session_dates_set:
                continue
            att_res = lms.call_tool(
                "lms_attendance_by_student",
                {"classId": class_id, "from": d_iso, "to": d_iso, "limit": 50},
            )
            att_items = att_res.get("items", []) if isinstance(att_res, dict) else []
            day_map: dict[str, str] = {}
            for a in att_items:
                sid = a.get("studentId")
                if not sid or not a.get("records"):
                    continue
                if a.get("absentUnexcused", 0) > 0:
                    code = "A"
                elif a.get("absentExcused", 0) > 0:
                    code = "E"
                elif a.get("late", 0) > 0:
                    code = "L"
                else:
                    code = "P"
                day_map[sid] = code
            daily_att[d_iso] = day_map
            daily_marked_counts[d_iso] = len(day_map)

        # 4. Hợp nhất thông tin sinh viên + CRM
        students_out: list[dict[str, Any]] = []
        for s in sorted(raw_students, key=lambda x: str(x.get("fullName", "")).split()[-1].lower()):
            sid = s.get("studentId", "")
            scode = str(s.get("studentCode") or "").strip()
            sname = str(s.get("fullName") or "").strip()
            crm = by_code.get(scode.upper()) or by_name.get(sname.lower()) or {}

            att_by_date: dict[str, str] = {}
            p_cnt = l_cnt = e_cnt = a_cnt = 0
            for d_iso, dmap in daily_att.items():
                if sid in dmap:
                    st_code = dmap[sid]
                    att_by_date[d_iso] = st_code
                    if st_code == "P":
                        p_cnt += 1
                    elif st_code == "L":
                        l_cnt += 1
                    elif st_code == "E":
                        e_cnt += 1
                    elif st_code == "A":
                        a_cnt += 1

            recorded = p_cnt + l_cnt + e_cnt + a_cnt
            overall_pct = round(((p_cnt + l_cnt) / recorded) * 100.0, 1) if recorded > 0 else None

            students_out.append(
                {
                    "studentId": sid,
                    "studentCode": scode or str(crm.get("studentCode") or ""),
                    "fullName": sname,
                    "gender": str(crm.get("gender") or ""),
                    "birthdate": str(crm.get("dob") or crm.get("birthdate") or ""),
                    "phone": str(crm.get("phone") or ""),
                    "parentPhone": str(crm.get("parentPhone") or ""),
                    "email": str(crm.get("email") or ""),
                    "homeClass": str(crm.get("className") or ""),
                    "joinDate": COURSE_START_DATE.strftime("%d/%m/%Y"),
                    "attendance": att_by_date,
                    "presentCount": p_cnt,
                    "lateCount": l_cnt,
                    "excusedCount": e_cnt,
                    "absentCount": a_cnt,
                    "overallAtdPct": overall_pct,
                }
            )

        # Khóa cố định thứ tự sinh viên theo Alphabet A-Z (Tên -> Họ & Tên đệm -> Mã SV, bất biến qua mọi lần xuất)
        students_out.sort(key=_vn_alpha_sort_key)

        # Tóm tắt theo ngày cho từng ngày trong scan_dates
        day_summaries: dict[str, dict[str, Any]] = {}
        for d_iso in scan_dates:
            has_sched = d_iso in session_dates_set
            slot_info = next((x for x in sessions if x["date"] == d_iso), None)
            dmap = daily_att.get(d_iso, {})
            present = sum(1 for v in dmap.values() if v == "P")
            late = sum(1 for v in dmap.values() if v == "L")
            excused = sum(1 for v in dmap.values() if v == "E")
            absent_unexc = sum(1 for v in dmap.values() if v == "A")
            marked = len(dmap)
            total_sv = len(students_out)
            unmarked = max(0, total_sv - marked) if has_sched else 0
            absent_total = excused + absent_unexc
            atd_rate = round(((present + late) / total_sv) * 100.0, 1) if (has_sched and marked > 0 and total_sv > 0) else None
            abs_rate = round((absent_total / total_sv) * 100.0, 1) if (has_sched and marked > 0 and total_sv > 0) else None
            day_summaries[d_iso] = {
                "hasSchedule": has_sched,
                "slot": f"{slot_info['startTime']}-{slot_info['endTime']}" if slot_info else "",
                "room": slot_info["room"] if slot_info else "",
                "campus": slot_info["campus"] if slot_info else "",
                "marked": marked,
                "unmarked": unmarked,
                "present": present,
                "late": late,
                "excused": excused,
                "absentUnexcused": absent_unexc,
                "absentTotal": absent_total,
                "attendanceRate": atd_rate,
                "absenceRate": abs_rate,
            }

        rooms = sorted({s["room"] for s in weekly_slots if s["room"]})
        campuses = sorted({s["campus"] for s in weekly_slots if s["campus"]})
        timing_str = " · ".join(
            f"{s['dayOfWeek']} ({s['startTime']}-{s['endTime']})" for s in weekly_slots
        )
        level = "LV1"
        for lv in ("LV1", "LV2", "LV3", "LV4"):
            if lv in class_name:
                level = lv
                break

        classes_out.append(
            {
                "classId": class_id,
                "className": class_name,
                "region": campus_region,
                "level": level,
                "courseClassId": course_class_id,
                "courseCode": course_code,
                "courseName": course_name,
                "teacherName": teacher_name,
                "rooms": ", ".join(rooms),
                "campus": ", ".join(campuses),
                "timing": timing_str,
                "courseStart": sessions[0]["date"] if sessions else COURSE_START_DATE.isoformat(),
                "courseEnd": sessions[-1]["date"] if sessions else "",
                "plannedSessions": planned_sessions,
                "totalStudents": len(students_out),
                "weeklySlots": weekly_slots,
                "sessions": sessions,
                "daySummaries": day_summaries,
                "students": students_out,
                "excelFile": f"Report_Diem_Danh_{class_name.replace('-', '_')}.xlsx",
            }
        )

    result = {
        "fetchedAt": datetime.now(timezone(timedelta(hours=7))).isoformat(),
        "reportDate": today_iso,
        "dates": scan_dates,
        "totalClasses": len(classes_out),
        "totalStudents": sum(c["totalStudents"] for c in classes_out),
        "classes": classes_out,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def export_class_excels(data: dict[str, Any]) -> list[Path]:
    """Xuất 12 file Excel điểm danh từng lớp theo đúng mẫu Attendance Register Jaxtina."""
    EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    thin = Side(border_style="thin", color="BFBFBF")
    border_all = Border(left=thin, right=thin, top=thin, bottom=thin)

    fill_meta_lbl = PatternFill("solid", fgColor="FFF2CC")
    fill_hdr_info = PatternFill("solid", fgColor="F3F4F6")
    fill_hdr_sess = PatternFill("solid", fgColor="9FC5E8")
    fill_p = PatternFill("solid", fgColor="42E780")
    fill_l = PatternFill("solid", fgColor="9FC5E8")
    fill_e = PatternFill("solid", fgColor="FFD966")
    fill_a = PatternFill("solid", fgColor="FF3B30")
    fill_dash = PatternFill("solid", fgColor="F8FAFC")
    fill_pct_ok = PatternFill("solid", fgColor="D1FAE5")
    fill_pct_warn = PatternFill("solid", fgColor="FEF3C7")
    fill_pct_red = PatternFill("solid", fgColor="FEE2E2")

    font_title = Font(name="Arial", size=18, bold=True, color="000000")
    font_b = Font(name="Arial", size=10, bold=True, color="000000")
    font_n = Font(name="Arial", size=10, bold=False, color="000000")
    font_white_b = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    font_small = Font(name="Arial", size=9, bold=False, color="1F2937")
    font_muted = Font(name="Arial", size=10, bold=False, color="9CA3AF")

    align_c = Alignment(horizontal="center", vertical="center", wrap_text=True)
    align_l = Alignment(horizontal="left", vertical="center", wrap_text=True)

    for cls in data["classes"]:
        wb = openpyxl.Workbook()
        ws = wb.active
        sheet_title = f"{cls['courseCode']}_{cls['level']}"[:31].replace("-", "_")
        ws.title = sheet_title

        sessions = cls["sessions"]
        n_sess = len(sessions)
        first_sess_col = 10  # Col J
        last_sess_col = first_sess_col + max(n_sess, 1) - 1
        overall_col = last_sess_col + 2  # 1 cột đệm giống mẫu (col 32 -> col 34)

        # Row 2: Title
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=overall_col)
        ws["A2"] = "Attendance Register"
        ws["A2"].font = font_title
        ws["A2"].alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[2].height = 28

        # Metadata Rows 3..8
        meta_rows = [
            (3, "Class Code:", f"RIKKEI-{cls['courseCode']}-{cls['className']}", "Attendance:", ""),
            (4, "Class Name:", f"{cls['className']} ({cls['courseName']})", "P: Present · L: Late · E: Excused · A: Absent", ""),
            (5, "Teacher:", cls["teacherName"], "Lateness Policy:", ""),
            (6, "Course Date:", f"{cls['courseStart']}  →  {cls['courseEnd']}", "Under 10 mins - teacher's discretion", ""),
            (7, "Timing:", f"Schedule: {cls['timing']} ({cls['plannedSessions']} buổi)", "Over 10 mins - absent for the hour", ""),
            (8, "Room:", f"{cls['rooms']} - {cls['campus']} ({cls['region']})", f"Updated: {data['reportDate']} (LMS Live)", ""),
        ]
        for r_idx, lbl, val, pol_lbl, _ in meta_rows:
            ws.row_dimensions[r_idx].height = 20
            ws.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=2)
            ws.merge_cells(start_row=r_idx, start_column=3, end_row=r_idx, end_column=10)
            ws.merge_cells(start_row=r_idx, start_column=12, end_row=r_idx, end_column=20)
            c_lbl = ws.cell(r_idx, 1, lbl)
            c_lbl.font = font_b
            c_lbl.fill = fill_meta_lbl
            c_lbl.alignment = align_l
            c_val = ws.cell(r_idx, 3, val)
            c_val.font = font_n
            c_val.alignment = align_l
            c_pol = ws.cell(r_idx, 12, pol_lbl)
            c_pol.font = font_b if pol_lbl.endswith(":") else font_small
            c_pol.alignment = align_l

        # Row 9: Session index 1..N
        ws.row_dimensions[9].height = 18
        for i, sess in enumerate(sessions):
            col = first_sess_col + i
            c = ws.cell(9, col, sess["index"])
            c.font = font_b
            c.alignment = align_c

        # Rows 10-11: Table Header
        ws.row_dimensions[10].height = 22
        ws.row_dimensions[11].height = 22
        info_headers = [
            (1, "No.", 5),
            (2, "ID number", 14),
            (3, "Student's Name", 24),
            (4, "Nick-name", 11),
            (5, "Gen.", 7),
            (6, "Birthdate", 12),
            (7, "Phone Mobile", 14),
            (8, "Email", 26),
            (9, "Join Date", 12),
        ]
        for col, title, width in info_headers:
            ws.merge_cells(start_row=10, start_column=col, end_row=11, end_column=col)
            c = ws.cell(10, col, title)
            c.font = font_b
            c.fill = fill_hdr_info
            c.alignment = align_c
            ws.cell(10, col).border = border_all
            ws.cell(11, col).border = border_all
            ws.column_dimensions[get_column_letter(col)].width = width

        for i, sess in enumerate(sessions):
            col = first_sess_col + i
            c10 = ws.cell(10, col, sess["weekLabel"])
            c10.font = font_b
            c10.fill = fill_hdr_sess
            c10.alignment = align_c
            c10.border = border_all

            c11 = ws.cell(11, col, sess["dateTimeLabel"])
            c11.font = font_small
            c11.fill = fill_hdr_sess
            c11.alignment = align_c
            c11.border = border_all
            ws.column_dimensions[get_column_letter(col)].width = 13

        ws.column_dimensions[get_column_letter(last_sess_col + 1)].width = 3
        ws.merge_cells(start_row=10, start_column=overall_col, end_row=11, end_column=overall_col)
        c_ov = ws.cell(10, overall_col, "Overall Atd %")
        c_ov.font = font_b
        c_ov.fill = fill_hdr_info
        c_ov.alignment = align_c
        c_ov.border = border_all
        ws.cell(11, overall_col).border = border_all
        ws.column_dimensions[get_column_letter(overall_col)].width = 14

        # Rows 12+: Students (khóa cố định thứ tự theo Alphabet A-Z: Tên -> Họ tên -> Mã SV)
        start_row = 12
        sorted_students = sorted(cls["students"], key=_vn_alpha_sort_key)
        for idx, sv in enumerate(sorted_students, start=1):
            r = start_row + idx - 1
            ws.row_dimensions[r].height = 20
            row_vals = [
                idx,
                sv["studentCode"],
                sv["fullName"],
                "",
                sv["gender"],
                "",
                "",
                "",
                sv["joinDate"],
            ]
            for col, val in enumerate(row_vals, start=1):
                c = ws.cell(r, col, val)
                c.font = font_n
                c.alignment = align_c if col in (1, 2, 5, 6, 9) else align_l
                c.border = border_all

            att_map = sv.get("attendance") or {}
            for i, sess in enumerate(sessions):
                col = first_sess_col + i
                code = att_map.get(sess["date"], "-")
                c = ws.cell(r, col, code)
                c.alignment = align_c
                c.border = border_all
                if code == "P":
                    c.fill = fill_p
                    c.font = font_b
                elif code == "L":
                    c.fill = fill_l
                    c.font = font_b
                elif code == "E":
                    c.fill = fill_e
                    c.font = font_b
                elif code == "A":
                    c.fill = fill_a
                    c.font = font_white_b
                else:
                    c.fill = fill_dash
                    c.font = font_muted

            # Overall Atd % formula động theo P/L trên tổng các buổi đã điểm danh (P+L+E+A)
            s_col_ltr = get_column_letter(first_sess_col)
            e_col_ltr = get_column_letter(last_sess_col)
            rng = f"{s_col_ltr}{r}:{e_col_ltr}{r}"
            formula = (
                f'=IF((COUNTIF({rng},"P")+COUNTIF({rng},"L")+COUNTIF({rng},"E")+COUNTIF({rng},"A"))=0,"-",'
                f'(COUNTIF({rng},"P")+COUNTIF({rng},"L"))/(COUNTIF({rng},"P")+COUNTIF({rng},"L")+COUNTIF({rng},"E")+COUNTIF({rng},"A")))'
            )
            c_pct = ws.cell(r, overall_col, formula)
            c_pct.number_format = "0.0%"
            c_pct.alignment = align_c
            c_pct.border = border_all
            c_pct.font = font_b
            pct_val = sv.get("overallAtdPct")
            if pct_val is None:
                c_pct.fill = fill_dash
            elif pct_val >= 80.0:
                c_pct.fill = fill_pct_ok
            elif pct_val >= 60.0:
                c_pct.fill = fill_pct_warn
            else:
                c_pct.fill = fill_pct_red

        # Signature footer (giống mẫu)
        sig_row = start_row + len(cls["students"]) + 4
        ws.cell(sig_row, 2, "Prepared").font = font_b
        ws.cell(sig_row, 5, "Checked").font = font_b
        ws.cell(sig_row, 8, "Approval").font = font_b

        ws.freeze_panes = "D12"
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True

        out_path = EXCEL_DIR / cls["excelFile"]
        wb.save(out_path)
        written.append(out_path)

    return written


def build_jaxtina_daily_html(data: dict[str, Any]) -> Path:
    """Dựng báo cáo HTML hằng ngày cho 12 lớp Jaxtina (Overview + Vấn đề cần xử lý + Link Excel từng lớp)."""
    rep_date = data["reportDate"]
    rep_dt = date.fromisoformat(rep_date)
    rep_date_vn = f"{PY_TO_DOW_VN[rep_dt.weekday()]}, {rep_dt.strftime('%d/%m/%Y')}"
    fetched_at = data.get("fetchedAt", "")[:16].replace("T", " ")

    classes = data["classes"]
    total_classes = len(classes)
    total_students = sum(c["totalStudents"] for c in classes)

    # Phân tích số liệu ngày báo cáo
    sched_today = [c for c in classes if (c["daySummaries"].get(rep_date) or {}).get("hasSchedule")]
    marked_today = [c for c in sched_today if (c["daySummaries"].get(rep_date) or {}).get("marked", 0) > 0]
    unmarked_classes = [c for c in sched_today if (c["daySummaries"].get(rep_date) or {}).get("marked", 0) == 0]

    sched_students_marked = sum(c["totalStudents"] for c in marked_today)
    present_today = sum(
        (c["daySummaries"][rep_date]["present"] + c["daySummaries"][rep_date]["late"])
        for c in marked_today
    )
    excused_today = sum(c["daySummaries"][rep_date]["excused"] for c in marked_today)
    absent_unexc_today = sum(c["daySummaries"][rep_date]["absentUnexcused"] for c in marked_today)
    absent_total_today = excused_today + absent_unexc_today
    atd_rate_today = round((present_today / sched_students_marked) * 100.0, 1) if sched_students_marked else 0.0

    # Phân theo cơ sở
    hn_classes = [c for c in classes if c["region"] == "Hà Nội"]
    hcm_classes = [c for c in classes if c["region"] == "TP.HCM"]

    # Xây dựng danh mục Vấn đề cần xử lý ngay
    issues: list[dict[str, str]] = []
    # 1. Lớp có lịch nhưng chưa điểm danh
    for c in unmarked_classes:
        ds = c["daySummaries"][rep_date]
        issues.append(
            {
                "severity": "critical",
                "tag": "CHƯA ĐIỂM DANH LMS",
                "title": f"{c['className']} ({c['totalStudents']} SV) chưa có dữ liệu điểm danh ca {ds['slot']}",
                "detail": f"Giảng viên {c['teacherName']} · Phòng {ds['room']} ({ds['campus']}). Cần xác minh ngay với điều phối Jaxtina về việc lớp có diễn ra đúng giờ hay giảng viên chưa chốt điểm danh lên hệ thống.",
                "owner": "Điều phối Jaxtina & QLĐT HN",
            }
        )

    # 2. Lớp vắng cao bất thường (>20%)
    high_abs_classes = sorted(
        [c for c in marked_today if (c["daySummaries"][rep_date].get("absenceRate") or 0) >= 20.0],
        key=lambda x: -(x["daySummaries"][rep_date].get("absenceRate") or 0),
    )
    for c in high_abs_classes:
        ds = c["daySummaries"][rep_date]
        abs_pct = ds["absenceRate"]
        sev = "critical" if abs_pct >= 35.0 else "warning"
        issues.append(
            {
                "severity": sev,
                "tag": f"VẮNG CAO {abs_pct:.1f}%",
                "title": f"{c['className']} ({c['courseCode']}): vắng {ds['absentTotal']}/{c['totalStudents']} SV ({ds['absentUnexcused']} KP, {ds['excused']} CP)",
                "detail": f"Ca {ds['slot']} · Phòng {ds['room']} · GV {c['teacherName']}. Tỷ lệ đi học chỉ đạt {ds['attendanceRate']:.1f}% ngay buổi đầu tuần; cần CVHT rà soát ngay nhóm SV vắng không phép (nhầm phòng, trùng lịch hay chưa nắm TKB mới).",
                "owner": f"CVHT & QLĐT {c['region']}",
            }
        )

    # 3. Lớp điểm danh thiếu sĩ số (marked < total)
    for c in marked_today:
        ds = c["daySummaries"][rep_date]
        if ds["unmarked"] > 0:
            issues.append(
                {
                    "severity": "warning",
                    "tag": f"THIẾU {ds['unmarked']} BẢN GHI",
                    "title": f"{c['className']}: mới điểm danh {ds['marked']}/{c['totalStudents']} SV trên LMS",
                    "detail": f"Còn {ds['unmarked']} sinh viên chưa có trạng thái điểm danh ngày {rep_dt.strftime('%d/%m')}. Cần giảng viên {c['teacherName']} bổ sung đầy đủ để khớp sĩ số.",
                    "owner": "Giảng viên & Điều phối Jaxtina",
                }
            )

    # Danh sách SV vắng hôm nay
    absent_students_rows: list[dict[str, str]] = []
    for c in marked_today:
        for sv in c["students"]:
            st_code = (sv.get("attendance") or {}).get(rep_date, "-")
            if st_code in ("A", "E"):
                absent_students_rows.append(
                    {
                        "className": c["className"],
                        "region": c["region"],
                        "teacher": c["teacherName"],
                        "studentCode": sv["studentCode"],
                        "fullName": sv["fullName"],
                        "phone": sv["phone"] or "—",
                        "parentPhone": sv["parentPhone"] or "—",
                        "status": "Vắng không phép (A)" if st_code == "A" else "Vắng có phép (E)",
                        "code": st_code,
                    }
                )
    absent_students_rows.sort(key=lambda x: (0 if x["code"] == "A" else 1, x["className"], x["fullName"]))

    # Render HTML rows cho bảng 12 lớp
    class_rows_html: list[str] = []
    for c in classes:
        ds = c["daySummaries"].get(rep_date) or {}
        has_sched = bool(ds.get("hasSchedule"))
        marked = int(ds.get("marked") or 0)
        tot = c["totalStudents"]
        pres = int(ds.get("present") or 0) + int(ds.get("late") or 0)
        exc = int(ds.get("excused") or 0)
        unexc = int(ds.get("absentUnexcused") or 0)
        atd_pct = ds.get("attendanceRate")
        abs_pct = ds.get("absenceRate")
        ov_vals = [sv["overallAtdPct"] for sv in c.get("students", []) if sv.get("overallAtdPct") is not None]
        ov_atd_pct = round(sum(ov_vals) / len(ov_vals), 1) if ov_vals else atd_pct
        ov_cls = "txt-green" if (ov_atd_pct is not None and ov_atd_pct >= 80.0) else ("txt-amber" if (ov_atd_pct is not None and ov_atd_pct >= 65.0) else "txt-red")
        ov_line = f'<div class="cls-sub">Lũy kế: <b class="{ov_cls}">{ov_atd_pct:.1f}%</b></div>' if ov_atd_pct is not None else ''

        if not has_sched:
            status_badge = '<span class="badge badge-muted">Không lịch hôm nay</span>'
            metric_cell = '<span class="muted">Nghỉ theo TKB</span>'
            rate_cell = f'<b class="{ov_cls}">{ov_atd_pct:.1f}%</b><div class="cls-sub">Lũy kế khóa</div>' if ov_atd_pct is not None else '<span class="muted">—</span>'
            flag_attr = "off"
        elif marked == 0:
            status_badge = '<span class="badge badge-red">Chưa điểm danh</span>'
            metric_cell = f'<span class="txt-red">0/{tot} đã chốt</span>'
            rate_cell = f'<b class="{ov_cls}">{ov_atd_pct:.1f}%</b><div class="cls-sub">Lũy kế khóa</div>' if ov_atd_pct is not None else '<span class="txt-red">—</span>'
            flag_attr = "alert"
        else:
            if (abs_pct or 0) >= 35.0:
                status_badge = '<span class="badge badge-red">Báo động vắng</span>'
                rate_cls = "txt-red"
                flag_attr = "alert"
            elif (abs_pct or 0) >= 20.0:
                status_badge = '<span class="badge badge-amber">Cần đôn đốc</span>'
                rate_cls = "txt-amber"
                flag_attr = "alert"
            else:
                status_badge = '<span class="badge badge-green">Ổn định</span>'
                rate_cls = "txt-green"
                flag_attr = "ok"
            metric_cell = f"<b>{pres}</b> CM · <span class='txt-red'>{unexc} KP</span> · <span class='txt-amber'>{exc} CP</span>"
            rate_cell = f'<b class="{rate_cls}">{atd_pct:.1f}%</b>{ov_line}'

        excel_rel = f"Jaxtina_Diem_Danh/{c['excelFile']}"
        slot_txt = ds.get("slot") if has_sched else f"Nghỉ {PY_TO_DOW_VN[rep_dt.weekday()]}"
        class_rows_html.append(
            f"""<tr data-region="{html.escape(c['region'])}" data-sched="{'yes' if has_sched else 'no'}" data-flag="{flag_attr}">
              <td>
                <div class="cls-name">{html.escape(c['className'])}</div>
                <div class="cls-sub">{html.escape(c['courseCode'])} · {html.escape(c['timing'])}</div>
              </td>
              <td><span class="pill-lv">{html.escape(c['level'])}</span></td>
              <td>
                <div>{html.escape(c['region'])}</div>
                <div class="cls-sub">{html.escape(c['rooms'])} ({html.escape(c['campus'])})</div>
              </td>
              <td>{html.escape(c['teacherName'])}</td>
              <td class="num">{tot}</td>
              <td>{html.escape(slot_txt)}</td>
              <td>{metric_cell}</td>
              <td class="num">{rate_cell}</td>
              <td>{status_badge}</td>
              <td class="num"><button type="button" class="btn-xls" onclick="downloadClassExcel('{html.escape(c['className'])}', '{html.escape(excel_rel)}', this)">Tải Excel</button></td>
            </tr>"""
        )

    issues_html = ""
    if issues:
        for iss in issues:
            cls_sev = "issue-red" if iss["severity"] == "critical" else "issue-amber"
            tag_cls = "badge-red" if iss["severity"] == "critical" else "badge-amber"
            issues_html += f"""
            <div class="issue-card {cls_sev}">
              <div class="issue-top">
                <span class="badge {tag_cls}">{html.escape(iss['tag'])}</span>
                <span class="issue-owner">Đầu mối xử lý: <b>{html.escape(iss['owner'])}</b></span>
              </div>
              <div class="issue-title">{html.escape(iss['title'])}</div>
              <div class="issue-desc">{html.escape(iss['detail'])}</div>
            </div>"""
    else:
        issues_html = '<div class="issue-card issue-ok"><div class="issue-title">Không phát sinh cảnh báo nghiêm trọng trong ngày.</div></div>'

    absent_rows_html = ""
    for i, r in enumerate(absent_students_rows, start=1):
        b_cls = "badge-red" if r["code"] == "A" else "badge-amber"
        absent_rows_html += f"""<tr data-abs-class="{html.escape(r['className'])}" data-abs-code="{r['code']}">
          <td class="num">{i}</td>
          <td><b>{html.escape(r['className'])}</b></td>
          <td>{html.escape(r['studentCode'])}</td>
          <td><b>{html.escape(r['fullName'])}</b></td>
          <td>{html.escape(r['region'])}</td>
          <td>{html.escape(r['teacher'] or '—')}</td>
          <td><span class="badge {b_cls}">{html.escape(r['status'])}</span></td>
        </tr>"""

    abs_class_opts = "".join(
        f'<option value="{html.escape(c["className"])}">{html.escape(c["className"])}</option>'
        for c in marked_today
    )

    # Chỉ lưu Gender + Join Date (ẩn toàn bộ SĐT, Email, Ngày sinh khỏi bản web công khai để bảo mật PII)
    student_meta_map: dict[str, list[str]] = {}
    for c in classes:
        for sv in c.get("students") or []:
            sc = str(sv.get("studentCode") or "").strip()
            if not sc:
                continue
            student_meta_map[sc] = [
                str(sv.get("gender") or ""),
                "",
                "",
                "",
                str(sv.get("joinDate") or ""),
            ]

    # Render JSON nhẹ cho dữ liệu ngày (hỗ trợ mở rộng nhiều ngày sau này)
    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Báo Cáo Tình Trạng & Điểm Danh Các Lớp Jaxtina — {html.escape(rep_dt.strftime('%d/%m/%Y'))}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/exceljs@4.4.0/dist/exceljs.min.js"></script>
<style>
  :root {{
    --crimson: #C8102E;
    --crimson-soft: #FDF2F4;
    --ink: #111827;
    --muted: #6B7280;
    --line: #E5E7EB;
    --bg: #F8F9FA;
    --card: #FFFFFF;
    --green: #059669;
    --green-bg: #ECFDF5;
    --amber: #D97706;
    --amber-bg: #FFFBEB;
    --red: #DC2626;
    --red-bg: #FEF2F2;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: 'Be Vietnam Pro', system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.5;
    overflow-x: hidden;
  }}
  .wrap {{ max-width: 1320px; margin: 0 auto; padding: 24px 20px 56px; }}
  .topbar {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 16px;
    background: var(--card); border: 1px solid var(--line); border-top: 4px solid var(--crimson);
    border-radius: 14px; padding: 20px 24px; margin-bottom: 20px;
  }}
  .brand-kicker {{ font-size: 12px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--crimson); }}
  h1 {{ margin: 4px 0 4px; font-size: 24px; font-weight: 800; color: var(--ink); }}
  .subtitle {{ font-size: 13px; color: var(--muted); }}
  .top-actions {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
  .date-pill {{
    background: var(--crimson-soft); color: var(--crimson); font-weight: 700; font-size: 13px;
    padding: 8px 14px; border-radius: 999px; border: 1px solid #F7C6CF;
  }}
  .back-link {{
    text-decoration: none; font-size: 13px; font-weight: 600; color: var(--ink);
    background: #F3F4F6; padding: 8px 14px; border-radius: 999px; border: 1px solid var(--line);
  }}
  .back-link:hover {{ background: #E5E7EB; }}

  .kpi-grid {{
    display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; margin-bottom: 22px;
  }}
  @media (max-width: 1024px) {{ .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
  .kpi {{
    background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px 18px;
  }}
  .kpi-lbl {{ font-size: 12px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: .03em; }}
  .kpi-val {{ font-size: 28px; font-weight: 800; margin: 6px 0 4px; color: var(--ink); }}
  .kpi-sub {{ font-size: 12px; color: var(--muted); }}
  .kpi.alert {{ border-left: 4px solid var(--red); }}
  .kpi.warn {{ border-left: 4px solid var(--amber); }}
  .kpi.ok {{ border-left: 4px solid var(--green); }}

  .section {{
    background: var(--card); border: 1px solid var(--line); border-radius: 14px;
    padding: 20px 22px; margin-bottom: 20px;
  }}
  .sec-head {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    margin-bottom: 14px; padding-bottom: 10px; border-bottom: 1px solid var(--line);
  }}
  .sec-title {{ font-size: 16px; font-weight: 800; margin: 0; }}
  .sec-sub {{ font-size: 12.5px; color: var(--muted); }}

  .issue-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
  @media (max-width: 900px) {{ .issue-grid {{ grid-template-columns: 1fr; }} }}
  .issue-card {{
    border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; background: #fff;
  }}
  .issue-red {{ border-left: 4px solid var(--red); background: #FFFDFD; }}
  .issue-amber {{ border-left: 4px solid var(--amber); background: #FFFDF7; }}
  .issue-ok {{ border-left: 4px solid var(--green); background: var(--green-bg); }}
  .issue-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; flex-wrap: wrap; }}
  .issue-owner {{ font-size: 12px; color: var(--muted); }}
  .issue-title {{ font-size: 14px; font-weight: 700; color: var(--ink); margin-bottom: 4px; }}
  .issue-desc {{ font-size: 12.5px; color: #374151; }}

  .filter-bar {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .f-btn {{
    border: 1px solid var(--line); background: #fff; color: var(--ink); font-family: inherit;
    font-size: 12.5px; font-weight: 600; padding: 6px 12px; border-radius: 999px; cursor: pointer;
  }}
  .f-btn.active {{ background: var(--crimson); color: #fff; border-color: var(--crimson); }}
  .f-select {{
    border: 1px solid var(--line); border-radius: 8px; padding: 6px 10px; font-family: inherit; font-size: 12.5px;
  }}

  table {{ width: 100%; border-collapse: collapse; table-layout: fixed; font-size: 12.5px; }}
  th {{
    text-align: left; font-size: 11.5px; font-weight: 700; color: var(--muted); text-transform: uppercase;
    padding: 10px 8px; border-bottom: 2px solid var(--line); background: #F9FAFB;
  }}
  td {{ padding: 10px 8px; border-bottom: 1px solid var(--line); vertical-align: middle; word-wrap: break-word; }}
  tr:hover td {{ background: #F9FAFB; }}
  .num {{ text-align: right; }}
  .cls-name {{ font-weight: 700; color: var(--ink); }}
  .cls-sub {{ font-size: 11.5px; color: var(--muted); margin-top: 2px; }}
  .pill-lv {{
    display: inline-block; font-size: 11px; font-weight: 700; padding: 2px 8px;
    border-radius: 6px; background: #EEF2FF; color: #3730A3;
  }}
  .badge {{
    display: inline-block; font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;
  }}
  .badge-red {{ background: var(--red-bg); color: var(--red); }}
  .badge-amber {{ background: var(--amber-bg); color: var(--amber); }}
  .badge-green {{ background: var(--green-bg); color: var(--green); }}
  .badge-muted {{ background: #F3F4F6; color: var(--muted); }}
  .txt-red {{ color: var(--red); font-weight: 700; }}
  .txt-amber {{ color: var(--amber); font-weight: 700; }}
  .txt-green {{ color: var(--green); font-weight: 700; }}
  .muted {{ color: var(--muted); }}

  .btn-xls {{
    display: inline-block; text-decoration: none; font-size: 12px; font-weight: 700;
    color: #065F46; background: #ECFDF5; border: 1px solid #A7F3D0;
    padding: 5px 10px; border-radius: 8px; white-space: nowrap; cursor: pointer; font-family: inherit;
  }}
  .btn-xls:hover {{ background: #D1FAE5; }}

  .region-bar {{
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-bottom: 20px;
  }}
  @media (max-width: 800px) {{ .region-bar {{ grid-template-columns: 1fr; }} }}
  .reg-box {{
    background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 14px 18px;
    display: flex; justify-content: space-between; align-items: center;
  }}
  .footer-note {{ text-align: center; font-size: 12px; color: var(--muted); margin-top: 24px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <div>
      <div class="brand-kicker">Rikkei Education · Chương trình Tiếng Anh Jaxtina</div>
      <h1>Báo Cáo Tình Trạng & Điểm Danh Các Lớp Jaxtina Hằng Ngày</h1>
      <div class="subtitle" id="hdrSubtitle">Nguồn dữ liệu trực tiếp từ hệ thống LMS · Cập nhật lúc {html.escape(fetched_at)} · Mỗi lớp đính kèm sổ điểm danh Excel chuẩn Attendance Register</div>
    </div>
    <div class="top-actions" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
      <span class="date-pill" id="hdrDatePill">Ngày báo cáo: {html.escape(rep_date_vn)}</span>
      <input type="date" id="inpReportDate" value="{html.escape(rep_date)}" title="Chọn ngày muốn xem điểm danh" style="padding:6px 10px;border-radius:8px;border:1px solid #CBD5E1;background:#fff;color:#0F172A;font-family:inherit;font-size:12.5px;font-weight:600;cursor:pointer;" onchange="syncLiveNow(true)" />
      <button type="button" id="btnSyncLive" onclick="syncLiveNow(true)" style="padding:8px 15px;border-radius:8px;border:0;background:#BC2228;color:#fff;font-weight:700;font-size:13px;cursor:pointer;box-shadow:0 1px 2px rgba(188,34,40,.25);">🔄 Cập nhật dữ liệu mới nhất</button>
    </div>
  </div>
  <div id="updateBanner" style="display:none;margin:-10px 0 18px;padding:11px 16px;border-radius:10px;font-size:13px;line-height:1.5;border:1px solid #BBF7D0;background:#ECFDF5;color:#065F46;justify-content:space-between;align-items:center;gap:12px;">
    <div id="updateBannerText"></div>
    <button type="button" onclick="document.getElementById('updateBanner').style.display='none'" style="border:0;background:transparent;font-size:18px;cursor:pointer;color:inherit;line-height:1;">×</button>
  </div>

  <!-- PHẦN 1: OVERVIEW -->
  <div class="kpi-grid" id="kpiGrid">
    <div class="kpi">
      <div class="kpi-lbl">Tổng quy mô Jaxtina</div>
      <div class="kpi-val">{total_classes} lớp</div>
      <div class="kpi-sub">{total_students} sinh viên · HN {len(hn_classes)} lớp / HCM {len(hcm_classes)} lớp</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Lớp có lịch hôm nay</div>
      <div class="kpi-val">{len(sched_today)} / {total_classes}</div>
      <div class="kpi-sub">Đã chốt điểm danh: <b>{len(marked_today)}/{len(sched_today)}</b> lớp</div>
    </div>
    <div class="kpi {'alert' if atd_rate_today < 70 else ('warn' if atd_rate_today < 85 else 'ok')}">
      <div class="kpi-lbl">Tỷ lệ đi học thực tế</div>
      <div class="kpi-val">{atd_rate_today:.1f}%</div>
      <div class="kpi-sub">{present_today}/{sched_students_marked} SV có mặt (tính trên {len(marked_today)} lớp đã chốt)</div>
    </div>
    <div class="kpi alert">
      <div class="kpi-lbl">Sinh viên vắng hôm nay</div>
      <div class="kpi-val">{absent_total_today} SV</div>
      <div class="kpi-sub"><span class="txt-red">{absent_unexc_today} không phép</span> · <span class="txt-amber">{excused_today} có phép</span></div>
    </div>
    <div class="kpi {'alert' if issues else 'ok'}">
      <div class="kpi-lbl">Vấn đề cần xử lý ngay</div>
      <div class="kpi-val">{len(issues)} mục</div>
      <div class="kpi-sub">{len(unmarked_classes)} lớp chưa điểm danh · {len(high_abs_classes)} lớp vắng ≥ 20%</div>
    </div>
  </div>

  <div class="region-bar" id="regionBar">
    <div class="reg-box">
      <div>
        <div class="kpi-lbl">Khu vực Hà Nội</div>
        <div style="font-size:15px;font-weight:700;margin-top:4px">{len(hn_classes)} lớp · {sum(c['totalStudents'] for c in hn_classes)} sinh viên</div>
      </div>
      <div class="cls-sub" style="text-align:right">Có lịch hôm nay: <b>{sum(1 for c in hn_classes if c['daySummaries'][rep_date]['hasSchedule'])} lớp</b><br/>Chưa điểm danh: <b class="txt-red">{sum(1 for c in unmarked_classes if c['region']=='Hà Nội')} lớp</b></div>
    </div>
    <div class="reg-box">
      <div>
        <div class="kpi-lbl">Khu vực TP. Hồ Chí Minh</div>
        <div style="font-size:15px;font-weight:700;margin-top:4px">{len(hcm_classes)} lớp · {sum(c['totalStudents'] for c in hcm_classes)} sinh viên</div>
      </div>
      <div class="cls-sub" style="text-align:right">Có lịch hôm nay: <b>{sum(1 for c in hcm_classes if c['daySummaries'][rep_date]['hasSchedule'])} lớp</b><br/>Đã chốt đủ: <b class="txt-green">{sum(1 for c in marked_today if c['region']=='TP.HCM')}/{sum(1 for c in hcm_classes if c['daySummaries'][rep_date]['hasSchedule'])} lớp</b></div>
    </div>
  </div>

  <!-- PHẦN 2: CÁC VẤN ĐỀ CẦN XỬ LÝ NGAY -->
  <div class="section">
    <div class="sec-head">
      <div>
        <h2 class="sec-title" id="secIssuesTitle">01 · Các vấn đề cần xử lý ngay trong ngày ({len(issues)} đầu mục)</h2>
        <div class="sec-sub">Tự động cảnh báo các lớp chưa điểm danh LMS, tỷ lệ vắng từ 20% trở lên hoặc điểm danh chưa đủ sĩ số</div>
      </div>
    </div>
    <div class="issue-grid" id="issueGrid">
      {issues_html}
    </div>
  </div>

  <!-- PHẦN 3: BẢNG TÌNH TRẠNG 12 LỚP + LINK FILE ĐIỂM DANH TỪNG LỚP -->
  <div class="section">
    <div class="sec-head">
      <div>
        <h2 class="sec-title">02 · Tình trạng điểm danh 12 lớp Jaxtina & Sổ điểm danh từng lớp</h2>
        <div class="sec-sub">Nhấn nút <b>Tải Excel</b> ở từng dòng để mở file điểm danh chuẩn mẫu Attendance Register của đúng lớp đó</div>
      </div>
      <div class="filter-bar" id="classFilterBar">
        <button class="f-btn active" onclick="filterClasses('all', this)">Tất cả (12)</button>
        <button class="f-btn" onclick="filterClasses('sched', this)">Có lịch hôm nay ({len(sched_today)})</button>
        <button class="f-btn" onclick="filterClasses('alert', this)">Cần xử lý ({len(unmarked_classes)+len(high_abs_classes)})</button>
        <button class="f-btn" onclick="filterClasses('HN', this)">Hà Nội ({len(hn_classes)})</button>
        <button class="f-btn" onclick="filterClasses('HCM', this)">TP.HCM ({len(hcm_classes)})</button>
      </div>
    </div>
    <table id="tblClasses">
      <thead>
        <tr>
          <th style="width:22%">Lớp & Lịch học</th>
          <th style="width:6%">Level</th>
          <th style="width:13%">Cơ sở & Phòng</th>
          <th style="width:11%">Giảng viên</th>
          <th style="width:5%" class="num">Sĩ số</th>
          <th style="width:9%">Ca hôm nay</th>
          <th style="width:12%">Điểm danh ngày</th>
          <th style="width:7%" class="num">Đi học</th>
          <th style="width:8%">Trạng thái</th>
          <th style="width:7%" class="num">File mẫu</th>
        </tr>
      </thead>
      <tbody id="tblClassesBody">
        {''.join(class_rows_html)}
      </tbody>
    </table>
  </div>

  <!-- PHẦN 4: DANH SÁCH SV VẮNG HÔM NAY ĐỂ CVHT LIÊN HỆ -->
  <div class="section">
    <div class="sec-head">
      <div>
        <h2 class="sec-title" id="secAbsentTitle">03 · Danh sách sinh viên vắng ngày {html.escape(rep_dt.strftime('%d/%m/%Y'))} ({len(absent_students_rows)} SV)</h2>
        <div class="sec-sub">Tổng hợp trực tiếp từ LMS theo từng lớp và cơ sở (đã ẩn thông tin liên hệ cá nhân trên bản công khai)</div>
      </div>
      <div class="filter-bar">
        <select class="f-select" id="selAbsClass" onchange="filterAbsent()">
          <option value="ALL">Tất cả lớp có lịch hôm nay</option>
          {abs_class_opts}
        </select>
        <select class="f-select" id="selAbsCode" onchange="filterAbsent()">
          <option value="ALL">Tất cả (KP + CP)</option>
          <option value="A">Chỉ vắng không phép (A)</option>
          <option value="E">Chỉ vắng có phép (E)</option>
        </select>
      </div>
    </div>
    <table id="tblAbsent">
      <thead>
        <tr>
          <th style="width:5%" class="num">STT</th>
          <th style="width:20%">Lớp Jaxtina</th>
          <th style="width:12%">Mã SV</th>
          <th style="width:21%">Họ và tên</th>
          <th style="width:11%">Khu vực</th>
          <th style="width:15%">Giảng viên</th>
          <th style="width:16%">Trạng thái</th>
        </tr>
      </thead>
      <tbody id="tblAbsentBody">
        {absent_rows_html if absent_rows_html else '<tr><td colspan="7" class="muted" style="text-align:center">Không có sinh viên vắng trong ngày báo cáo.</td></tr>'}
      </tbody>
    </table>
  </div>

  <div class="footer-note">
    Phòng Quản lý Đào tạo & Chất lượng · Rikkei Education · Thư mục lưu 12 file Excel: output/03_chuyen_de_va_tai_lieu/Jaxtina_Diem_Danh/
  </div>
</div>

<script>
function filterClasses(mode, btn) {{
  document.querySelectorAll('.f-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  document.querySelectorAll('#tblClasses tbody tr').forEach(tr => {{
    const reg = tr.getAttribute('data-region');
    const sched = tr.getAttribute('data-sched');
    const flag = tr.getAttribute('data-flag');
    let show = true;
    if (mode === 'sched') show = (sched === 'yes');
    else if (mode === 'alert') show = (flag === 'alert');
    else if (mode === 'HN') show = (reg === 'Hà Nội');
    else if (mode === 'HCM') show = (reg === 'TP.HCM');
    tr.style.display = show ? '' : 'none';
  }});
}}

function filterAbsent() {{
  const cls = document.getElementById('selAbsClass').value;
  const code = document.getElementById('selAbsCode').value;
  document.querySelectorAll('#tblAbsent tbody tr').forEach(tr => {{
    const rCls = tr.getAttribute('data-abs-class');
    const rCode = tr.getAttribute('data-abs-code');
    if (!rCls) return;
    const okCls = (cls === 'ALL' || rCls === cls);
    const okCode = (code === 'ALL' || rCode === code);
    tr.style.display = (okCls && okCode) ? '' : 'none';
  }});
}}

// === ĐỒNG BỘ 1-CLICK TRỰC TIẾP TỪ LMS QUA VERCEL API (KHÔNG CẦN ĐĂNG NHẬP / TOKEN) ===
const LIVE_API_URL = 'https://jaxtina-live-api.vercel.app/api/live';
const HISTORY_API_URL = 'https://jaxtina-live-api.vercel.app/api/class-history';
const STUDENT_META_MAP = {json.dumps(student_meta_map, ensure_ascii=False)};
let LAST_LIVE_DATA = null;
let CURRENT_META = {json.dumps({
    "reportDate": rep_date,
    "reportDateVn": rep_date_vn,
    "fetchedAt": fetched_at,
    "totalClasses": total_classes,
    "totalStudents": total_students,
    "scheduledToday": len(sched_today),
    "markedToday": len(marked_today),
    "attendanceRate": round(atd_rate_today, 1),
    "presentToday": present_today,
    "absentTotal": absent_total_today,
    "absentUnexcused": absent_unexc_today,
    "excused": excused_today,
    "issuesCount": len(issues),
    "markedClassNames": [c["className"] for c in marked_today],
}, ensure_ascii=False)};

function escHtml(s) {{
  return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}}

function showUpdateBanner(kind, htmlMsg) {{
  const box = document.getElementById('updateBanner');
  const txt = document.getElementById('updateBannerText');
  if (!box || !txt) return;
  const styles = {{
    ok:    {{ bg: '#ECFDF5', border: '#86EFAC', color: '#065F46' }},
    info:  {{ bg: '#EFF6FF', border: '#93C5FD', color: '#1E40AF' }},
    warn:  {{ bg: '#FFFBEB', border: '#FCD34D', color: '#92400E' }},
    error: {{ bg: '#FEF2F2', border: '#FCA5A5', color: '#991B1B' }}
  }}[kind] || {{ bg: '#ECFDF5', border: '#86EFAC', color: '#065F46' }};
  box.style.background = styles.bg;
  box.style.borderColor = styles.border;
  box.style.color = styles.color;
  txt.innerHTML = htmlMsg;
  box.style.display = 'flex';
}}

function formatNowHHMMSS() {{
  return new Date().toLocaleTimeString('vi-VN', {{ hour12: false }});
}}

function getTodayVnIso() {{
  const vn = new Date(Date.now() + 7 * 3600 * 1000);
  const y = vn.getUTCFullYear();
  const m = String(vn.getUTCMonth() + 1).padStart(2, '0');
  const d = String(vn.getUTCDate()).padStart(2, '0');
  return y + '-' + m + '-' + d;
}}

function buildDiffMessage(oldM, newM) {{
  const parts = [];
  if (newM.reportDate !== oldM.reportDate) {{
    parts.push('Ngày báo cáo: <b>' + escHtml(newM.reportDateVn || newM.reportDate) + '</b>');
  }} else {{
    parts.push('Ngày: <b>' + escHtml(newM.reportDateVn || newM.reportDate) + '</b>');
  }}
  const oldSet = new Set(oldM.markedClassNames || []);
  const newlyMarked = (newM.markedClassNames || []).filter(x => !oldSet.has(x));
  if (newlyMarked.length > 0 && newM.reportDate === oldM.reportDate) {{
    parts.push('Chốt điểm danh mới: <b>+' + newlyMarked.length + ' lớp</b> (' + escHtml(newlyMarked.join(', ')) + ')');
  }} else {{
    parts.push('Đã chốt điểm danh: <b>' + (newM.markedToday || 0) + '/' + (newM.scheduledToday || 0) + ' lớp</b>');
  }}
  parts.push('Đi học: <b>' + (newM.attendanceRate ?? 0) + '%</b> (' + (newM.presentToday ?? 0) + ' có mặt · ' + (newM.absentTotal ?? 0) + ' vắng)');
  parts.push('Lúc <b>' + formatNowHHMMSS() + '</b>');
  return '✅ <b>Đã cập nhật trực tiếp từ LMS thành công!</b> ' + parts.join(' · ');
}}

function renderLiveReport(data) {{
  const s = data.summary || {{}};
  const issues = data.issues || [];
  const classes = data.classes || [];
  const absRows = data.absentStudents || [];

  // 1. Header
  const sub = document.getElementById('hdrSubtitle');
  if (sub) sub.textContent = 'Nguồn dữ liệu trực tiếp từ hệ thống LMS · Cập nhật lúc ' + data.fetchedAt + ' · Mỗi lớp đính kèm sổ điểm danh Excel chuẩn Attendance Register';
  const dp = document.getElementById('hdrDatePill');
  if (dp) dp.textContent = 'Ngày báo cáo: ' + data.reportDateVn;
  const inp = document.getElementById('inpReportDate');
  if (inp && data.reportDate) inp.value = data.reportDate;

  // 2. KPI Grid
  const kpiClsRate = (s.attendanceRate || 0) < 70 ? 'alert' : ((s.attendanceRate || 0) < 85 ? 'warn' : 'ok');
  const kpiGrid = document.getElementById('kpiGrid');
  if (kpiGrid) {{
    kpiGrid.innerHTML = `
      <div class="kpi">
        <div class="kpi-lbl">Tổng quy mô Jaxtina</div>
        <div class="kpi-val">${{s.totalClasses || 0}} lớp</div>
        <div class="kpi-sub">${{s.totalStudents || 0}} sinh viên · HN ${{s.hnClassCount || 0}} lớp / HCM ${{s.hcmClassCount || 0}} lớp</div>
      </div>
      <div class="kpi">
        <div class="kpi-lbl">Lớp có lịch hôm nay</div>
        <div class="kpi-val">${{s.scheduledToday || 0}} / ${{s.totalClasses || 0}}</div>
        <div class="kpi-sub">Đã chốt điểm danh: <b>${{s.markedToday || 0}}/${{s.scheduledToday || 0}}</b> lớp</div>
      </div>
      <div class="kpi ${{kpiClsRate}}">
        <div class="kpi-lbl">Tỷ lệ đi học thực tế</div>
        <div class="kpi-val">${{Number(s.attendanceRate || 0).toFixed(1)}}%</div>
        <div class="kpi-sub">${{s.presentToday || 0}}/${{s.schedStudentsMarked || 0}} SV có mặt (tính trên ${{s.markedToday || 0}} lớp đã chốt)</div>
      </div>
      <div class="kpi alert">
        <div class="kpi-lbl">Sinh viên vắng hôm nay</div>
        <div class="kpi-val">${{s.absentTotal || 0}} SV</div>
        <div class="kpi-sub"><span class="txt-red">${{s.absentUnexcused || 0}} không phép</span> · <span class="txt-amber">${{s.excused || 0}} có phép</span></div>
      </div>
      <div class="kpi ${{issues.length ? 'alert' : 'ok'}}">
        <div class="kpi-lbl">Vấn đề cần xử lý ngay</div>
        <div class="kpi-val">${{issues.length}} mục</div>
        <div class="kpi-sub">${{s.unmarkedCount || 0}} lớp chưa điểm danh · ${{s.highAbsCount || 0}} lớp vắng ≥ 20%</div>
      </div>`;
  }}

  // 3. Region Bar
  const regBar = document.getElementById('regionBar');
  if (regBar) {{
    regBar.innerHTML = `
      <div class="reg-box">
        <div>
          <div class="kpi-lbl">Khu vực Hà Nội</div>
          <div style="font-size:15px;font-weight:700;margin-top:4px">${{s.hnClassCount || 0}} lớp · ${{s.hnStudentCount || 0}} sinh viên</div>
        </div>
        <div class="cls-sub" style="text-align:right">Có lịch hôm nay: <b>${{s.hnSchedCount || 0}} lớp</b><br/>Chưa điểm danh: <b class="txt-red">${{s.hnUnmarkedCount || 0}} lớp</b></div>
      </div>
      <div class="reg-box">
        <div>
          <div class="kpi-lbl">Khu vực TP. Hồ Chí Minh</div>
          <div style="font-size:15px;font-weight:700;margin-top:4px">${{s.hcmClassCount || 0}} lớp · ${{s.hcmStudentCount || 0}} sinh viên</div>
        </div>
        <div class="cls-sub" style="text-align:right">Có lịch hôm nay: <b>${{s.hcmSchedCount || 0}} lớp</b><br/>Đã chốt đủ: <b class="txt-green">${{s.hcmMarkedCount || 0}}/${{s.hcmSchedCount || 0}} lớp</b></div>
      </div>`;
  }}

  // 4. Issues
  const issTitle = document.getElementById('secIssuesTitle');
  if (issTitle) issTitle.textContent = '01 · Các vấn đề cần xử lý ngay trong ngày (' + issues.length + ' đầu mục)';
  const issGrid = document.getElementById('issueGrid');
  if (issGrid) {{
    if (issues.length) {{
      issGrid.innerHTML = issues.map(iss => {{
        const clsSev = iss.severity === 'critical' ? 'issue-red' : 'issue-amber';
        const tagCls = iss.severity === 'critical' ? 'badge-red' : 'badge-amber';
        return `<div class="issue-card ${{clsSev}}">
          <div class="issue-top">
            <span class="badge ${{tagCls}}">${{escHtml(iss.tag)}}</span>
            <span class="issue-owner">Đầu mối xử lý: <b>${{escHtml(iss.owner)}}</b></span>
          </div>
          <div class="issue-title">${{escHtml(iss.title)}}</div>
          <div class="issue-desc">${{escHtml(iss.detail)}}</div>
        </div>`;
      }}).join('');
    }} else {{
      issGrid.innerHTML = '<div class="issue-card issue-ok"><div class="issue-title">Không phát sinh cảnh báo nghiêm trọng trong ngày.</div></div>';
    }}
  }}

  // 5. Filter bar & 12-class table
  const fBar = document.getElementById('classFilterBar');
  if (fBar) {{
    fBar.innerHTML = `
      <button class="f-btn active" onclick="filterClasses('all', this)">Tất cả (${{s.totalClasses || 0}})</button>
      <button class="f-btn" onclick="filterClasses('sched', this)">Có lịch hôm nay (${{s.scheduledToday || 0}})</button>
      <button class="f-btn" onclick="filterClasses('alert', this)">Cần xử lý (${{(s.unmarkedCount || 0) + (s.highAbsCount || 0)}})</button>
      <button class="f-btn" onclick="filterClasses('HN', this)">Hà Nội (${{s.hnClassCount || 0}})</button>
      <button class="f-btn" onclick="filterClasses('HCM', this)">TP.HCM (${{s.hcmClassCount || 0}})</button>`;
  }}

  const tbody = document.getElementById('tblClassesBody');
  if (tbody) {{
    const offLbl = 'Nghỉ ' + (data.reportDow || '');
    tbody.innerHTML = classes.map(c => {{
      const ds = c.daySummary || {{}};
      const hasSched = Boolean(ds.hasSchedule);
      const marked = Number(ds.marked || 0);
      const tot = Number(c.totalStudents || 0);
      const pres = Number(ds.present || 0) + Number(ds.late || 0);
      const exc = Number(ds.excused || 0);
      const unexc = Number(ds.absentUnexcused || 0);
      const ovPct = c.overallAttendanceRate !== null && c.overallAttendanceRate !== undefined ? Number(c.overallAttendanceRate) : null;
      const ovCls = ovPct !== null ? (ovPct >= 80 ? 'txt-green' : (ovPct >= 65 ? 'txt-amber' : 'txt-red')) : 'muted';
      const ovSub = ovPct !== null ? `<div class="cls-sub">Lũy kế: <b class="${{ovCls}}">${{ovPct.toFixed(1)}}%</b></div>` : '';
      let statusBadge, metricCell, rateCell, flagAttr;
      if (!hasSched) {{
        statusBadge = '<span class="badge badge-muted">Không lịch hôm nay</span>';
        metricCell = '<span class="muted">Nghỉ theo TKB</span>';
        rateCell = ovPct !== null ? `<b class="${{ovCls}}">${{ovPct.toFixed(1)}}%</b><div class="cls-sub">Lũy kế khóa</div>` : '<span class="muted">—</span>';
        flagAttr = 'off';
      }} else if (marked === 0) {{
        statusBadge = '<span class="badge badge-red">Chưa điểm danh</span>';
        metricCell = `<span class="txt-red">0/${{tot}} đã chốt</span>`;
        rateCell = ovPct !== null ? `<b class="${{ovCls}}">${{ovPct.toFixed(1)}}%</b><div class="cls-sub">Lũy kế khóa</div>` : '<span class="txt-red">—</span>';
        flagAttr = 'alert';
      }} else {{
        const absPct = Number(ds.absenceRate || 0);
        let rateCls = 'txt-green';
        if (absPct >= 35) {{ statusBadge = '<span class="badge badge-red">Báo động vắng</span>'; rateCls = 'txt-red'; flagAttr = 'alert'; }}
        else if (absPct >= 20) {{ statusBadge = '<span class="badge badge-amber">Cần đôn đốc</span>'; rateCls = 'txt-amber'; flagAttr = 'alert'; }}
        else {{ statusBadge = '<span class="badge badge-green">Ổn định</span>'; flagAttr = 'ok'; }}
        metricCell = `<b>${{pres}}</b> CM · <span class='txt-red'>${{unexc}} KP</span> · <span class='txt-amber'>${{exc}} CP</span>`;
        rateCell = `<b class="${{rateCls}}">${{Number(ds.attendanceRate || 0).toFixed(1)}}%</b>${{ovSub}}`;
      }}
      const slotTxt = hasSched ? (ds.slot || '') : offLbl;
      const excelRel = 'Jaxtina_Diem_Danh/' + (c.excelFile || '');
      return `<tr data-region="${{escHtml(c.region)}}" data-sched="${{hasSched ? 'yes' : 'no'}}" data-flag="${{flagAttr}}">
        <td><div class="cls-name">${{escHtml(c.className)}}</div><div class="cls-sub">${{escHtml(c.courseCode)}} · ${{escHtml(c.timing)}}</div></td>
        <td><span class="pill-lv">${{escHtml(c.level)}}</span></td>
        <td><div>${{escHtml(c.region)}}</div><div class="cls-sub">${{escHtml(c.rooms)}} (${{escHtml(c.campus)}})</div></td>
        <td>${{escHtml(c.teacherName)}}</td>
        <td class="num">${{tot}}</td>
        <td>${{escHtml(slotTxt)}}</td>
        <td>${{metricCell}}</td>
        <td class="num">${{rateCell}}</td>
        <td>${{statusBadge}}</td>
        <td class="num"><button type="button" class="btn-xls" onclick="downloadClassExcel('${{escHtml(c.className)}}', '${{escHtml(excelRel)}}', this)">Tải Excel</button></td>
      </tr>`;
    }}).join('');
  }}

  // 6. Absent students table & filter dropdown
  const absTitle = document.getElementById('secAbsentTitle');
  if (absTitle) absTitle.textContent = '03 · Danh sách sinh viên vắng ngày ' + (data.reportDateDmy || data.reportDate) + ' (' + absRows.length + ' SV)';
  const selCls = document.getElementById('selAbsClass');
  if (selCls) {{
    const opts = (s.markedClassNames || []).map(cn => `<option value="${{escHtml(cn)}}">${{escHtml(cn)}}</option>`).join('');
    selCls.innerHTML = '<option value="ALL">Tất cả lớp có lịch hôm nay</option>' + opts;
  }}
  const absBody = document.getElementById('tblAbsentBody');
  if (absBody) {{
    if (absRows.length) {{
      absBody.innerHTML = absRows.map((r, idx) => {{
        const bCls = r.code === 'A' ? 'badge-red' : 'badge-amber';
        return `<tr data-abs-class="${{escHtml(r.className)}}" data-abs-code="${{escHtml(r.code)}}">
          <td class="num">${{idx + 1}}</td>
          <td><b>${{escHtml(r.className)}}</b></td>
          <td>${{escHtml(r.studentCode)}}</td>
          <td><b>${{escHtml(r.fullName)}}</b></td>
          <td>${{escHtml(r.region || '—')}}</td>
          <td>${{escHtml(r.teacher || '—')}}</td>
          <td><span class="badge ${{bCls}}">${{escHtml(r.status)}}</span></td>
        </tr>`;
      }}).join('');
    }} else {{
      absBody.innerHTML = '<tr><td colspan="7" class="muted" style="text-align:center">Không có sinh viên vắng trong ngày báo cáo.</td></tr>';
    }}
  }}
}}

async function syncLiveNow(isManual) {{
  const btn = document.getElementById('btnSyncLive');
  const inp = document.getElementById('inpReportDate');
  const origLabel = '🔄 Cập nhật dữ liệu mới nhất';
  const targetDate = (inp && inp.value) ? inp.value : getTodayVnIso();
  if (btn) {{
    btn.disabled = true;
    btn.textContent = '⏳ Đang quét LMS (~5 giây)...';
  }}
  if (isManual) {{
    showUpdateBanner('info', '⏳ <b>Đang lấy dữ liệu điểm danh trực tiếp từ hệ thống LMS AI</b> cho ngày <b>' + escHtml(targetDate) + '</b>...');
  }}
  try {{
    const url = LIVE_API_URL + '?date=' + encodeURIComponent(targetDate) + (isManual ? '&force=1' : '') + '&t=' + Date.now();
    const r = await fetch(url, {{ cache: 'no-store' }});
    const data = await r.json();
    if (!r.ok || !data.ok) {{
      throw new Error(data.error || ('HTTP ' + r.status));
    }}
    const newMeta = {{
      reportDate: data.reportDate,
      reportDateVn: data.reportDateVn,
      fetchedAt: data.fetchedAt,
      scheduledToday: data.summary.scheduledToday,
      markedToday: data.summary.markedToday,
      attendanceRate: data.summary.attendanceRate,
      presentToday: data.summary.presentToday,
      absentTotal: data.summary.absentTotal,
      markedClassNames: data.summary.markedClassNames || [],
    }};
    LAST_LIVE_DATA = data;
    const msg = buildDiffMessage(CURRENT_META, newMeta);
    renderLiveReport(data);
    CURRENT_META = newMeta;
    showUpdateBanner('ok', msg);
  }} catch (err) {{
    showUpdateBanner('error', '❌ <b>Không thể kết nối máy chủ cập nhật:</b> ' + escHtml(err.message) + '. Vui lòng thử bấm lại sau ít giây.');
  }} finally {{
    if (btn) {{
      btn.disabled = false;
      btn.textContent = origLabel;
    }}
  }}
}}

function colToLetter(colNum) {{
  let s = '';
  let n = colNum;
  while (n > 0) {{
    const rem = (n - 1) % 26;
    s = String.fromCharCode(65 + rem) + s;
    n = Math.floor((n - 1) / 26);
  }}
  return s;
}}

async function downloadClassExcel(className, fallbackHref, btnEl) {{
  const origTxt = btnEl ? btnEl.textContent : 'Tải Excel';
  if (typeof window.ExcelJS !== 'undefined') {{
    try {{
      if (btnEl) {{ btnEl.disabled = true; btnEl.textContent = '⏳ Đang xuất...'; }}
      const inp = document.getElementById('inpReportDate');
      const toDate = (inp && inp.value) ? inp.value : getTodayVnIso();
      const url = HISTORY_API_URL + '?className=' + encodeURIComponent(className) + '&to=' + encodeURIComponent(toDate) + '&t=' + Date.now();
      const r = await fetch(url, {{ cache: 'no-store' }});
      const hist = await r.json();
      if (!r.ok || !hist.ok || !Array.isArray(hist.students)) {{
        throw new Error(hist.error || ('HTTP ' + r.status));
      }}

      const sessions = hist.sessions || [];
      const nSess = sessions.length;
      const firstSessCol = 10; // Col J
      const lastSessCol = firstSessCol + Math.max(nSess, 1) - 1;
      const overallCol = lastSessCol + 2;

      const wb = new ExcelJS.Workbook();
      const sheetName = `${{hist.courseCode || 'ENG'}}_${{hist.level || ''}}`.slice(0, 31).replace(/-/g, '_');
      const ws = wb.addWorksheet(sheetName, {{
        views: [{{ state: 'frozen', xSplit: 3, ySplit: 11 }}],
        pageSetup: {{ orientation: 'landscape', fitToPage: true, fitToWidth: 1, fitToHeight: 0 }}
      }});

      const thinBorder = {{
        top: {{ style: 'thin', color: {{ argb: 'FFBFBFBF' }} }},
        left: {{ style: 'thin', color: {{ argb: 'FFBFBFBF' }} }},
        bottom: {{ style: 'thin', color: {{ argb: 'FFBFBFBF' }} }},
        right: {{ style: 'thin', color: {{ argb: 'FFBFBFBF' }} }},
      }};
      const fillSolid = (hex) => ({{ type: 'pattern', pattern: 'solid', fgColor: {{ argb: 'FF' + hex }} }});
      const alignC = {{ horizontal: 'center', vertical: 'center', wrapText: true }};
      const alignL = {{ horizontal: 'left', vertical: 'center', wrapText: true }};

      // Row 2: Title
      ws.mergeCells(2, 1, 2, overallCol);
      const tCell = ws.getCell(2, 1);
      tCell.value = 'Attendance Register';
      tCell.font = {{ name: 'Arial', size: 18, bold: true, color: {{ argb: 'FF000000' }} }};
      tCell.alignment = alignL;
      ws.getRow(2).height = 28;

      // Rows 3..8: Metadata (đúng chuẩn mẫu Jaxtina)
      const metaRows = [
        [3, 'Class Code:', `RIKKEI-${{hist.courseCode}}-${{hist.className}}`, 'Attendance:'],
        [4, 'Class Name:', `${{hist.className}} (${{hist.courseName || ''}})`, 'P: Present · L: Late · E: Excused · A: Absent'],
        [5, 'Teacher:', hist.teacherName || '', 'Lateness Policy:'],
        [6, 'Course Date:', `${{hist.courseStart || ''}}  →  ${{hist.courseEnd || ''}}`, "Under 10 mins - teacher's discretion"],
        [7, 'Timing:', `Schedule: ${{hist.timing || ''}} (${{hist.plannedSessions || nSess}} buổi)`, 'Over 10 mins - absent for the hour'],
        [8, 'Room:', `${{hist.rooms || ''}} - ${{hist.campus || ''}} (${{hist.region || ''}})`, `Updated: ${{hist.toDate}} (LMS Live)`],
      ];
      for (const [rIdx, lbl, val, pol] of metaRows) {{
        ws.getRow(rIdx).height = 20;
        ws.mergeCells(rIdx, 1, rIdx, 2);
        ws.mergeCells(rIdx, 3, rIdx, 10);
        ws.mergeCells(rIdx, 12, rIdx, 20);
        const cLbl = ws.getCell(rIdx, 1);
        cLbl.value = lbl;
        cLbl.font = {{ name: 'Arial', size: 10, bold: true, color: {{ argb: 'FF000000' }} }};
        cLbl.fill = fillSolid('FFF2CC');
        cLbl.alignment = alignL;

        const cVal = ws.getCell(rIdx, 3);
        cVal.value = val;
        cVal.font = {{ name: 'Arial', size: 10, color: {{ argb: 'FF000000' }} }};
        cVal.alignment = alignL;

        const cPol = ws.getCell(rIdx, 12);
        cPol.value = pol;
        cPol.font = pol.endsWith(':')
          ? {{ name: 'Arial', size: 10, bold: true, color: {{ argb: 'FF000000' }} }}
          : {{ name: 'Arial', size: 9, color: {{ argb: 'FF1F2937' }} }};
        cPol.alignment = alignL;
      }}

      // Row 9: Session indices 1..N
      ws.getRow(9).height = 18;
      sessions.forEach((sess, i) => {{
        const c = ws.getCell(9, firstSessCol + i);
        c.value = sess.index;
        c.font = {{ name: 'Arial', size: 10, bold: true }};
        c.alignment = alignC;
      }});

      // Rows 10-11: Table headers
      ws.getRow(10).height = 22;
      ws.getRow(11).height = 22;
      const infoHeaders = [
        [1, 'No.', 5], [2, 'ID number', 14], [3, "Student's Name", 24], [4, 'Nick-name', 11],
        [5, 'Gen.', 7], [6, 'Birthdate', 12], [7, 'Phone Mobile', 14], [8, 'Email', 26], [9, 'Join Date', 12],
      ];
      for (const [col, title, width] of infoHeaders) {{
        ws.mergeCells(10, col, 11, col);
        const c = ws.getCell(10, col);
        c.value = title;
        c.font = {{ name: 'Arial', size: 10, bold: true }};
        c.fill = fillSolid('F3F4F6');
        c.alignment = alignC;
        c.border = thinBorder;
        ws.getCell(11, col).border = thinBorder;
        ws.getColumn(col).width = width;
      }}

      sessions.forEach((sess, i) => {{
        const col = firstSessCol + i;
        const c10 = ws.getCell(10, col);
        c10.value = sess.weekLabel || '';
        c10.font = {{ name: 'Arial', size: 10, bold: true }};
        c10.fill = fillSolid('9FC5E8');
        c10.alignment = alignC;
        c10.border = thinBorder;

        const c11 = ws.getCell(11, col);
        c11.value = sess.dateTimeLabel || '';
        c11.font = {{ name: 'Arial', size: 9, color: {{ argb: 'FF1F2937' }} }};
        c11.fill = fillSolid('9FC5E8');
        c11.alignment = alignC;
        c11.border = thinBorder;
        ws.getColumn(col).width = 13;
      }});

      ws.getColumn(lastSessCol + 1).width = 3;
      ws.mergeCells(10, overallCol, 11, overallCol);
      const cOv = ws.getCell(10, overallCol);
      cOv.value = 'Overall Atd %';
      cOv.font = {{ name: 'Arial', size: 10, bold: true }};
      cOv.fill = fillSolid('F3F4F6');
      cOv.alignment = alignC;
      cOv.border = thinBorder;
      ws.getCell(11, overallCol).border = thinBorder;
      ws.getColumn(overallCol).width = 14;

      // Rows 12+: Students (khóa cứng thứ tự theo Alphabet Tiếng Việt A-Z: Tên -> Họ tên -> Mã SV)
      const sColLtr = colToLetter(firstSessCol);
      const eColLtr = colToLetter(lastSessCol);
      const normVn = (s) => String(s || '').trim().toLowerCase().replace(/đ/g, 'd').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '');
      const getGiven = (full) => {{
        const parts = String(full || '').trim().replace(/\\s+/g, ' ').split(' ').filter(Boolean);
        const words = parts.filter((p) => !/^\\d+$/.test(p));
        return words.length ? words[words.length - 1] : (parts[parts.length - 1] || '');
      }};
      const orderedStudents = [...hist.students].sort((a, b) => {{
        const fa = String(a.fullName || '').trim().replace(/\\s+/g, ' ');
        const fb = String(b.fullName || '').trim().replace(/\\s+/g, ' ');
        const ga = getGiven(fa);
        const gb = getGiven(fb);
        const cmpGivenBase = normVn(ga).localeCompare(normVn(gb), 'en');
        if (cmpGivenBase !== 0) return cmpGivenBase;
        const cmpGivenExact = ga.localeCompare(gb, 'vi', {{ sensitivity: 'variant' }});
        if (cmpGivenExact !== 0) return cmpGivenExact;
        const cmpFullBase = normVn(fa).localeCompare(normVn(fb), 'en');
        if (cmpFullBase !== 0) return cmpFullBase;
        const cmpFullExact = fa.localeCompare(fb, 'vi', {{ sensitivity: 'variant' }});
        if (cmpFullExact !== 0) return cmpFullExact;
        return String(a.studentCode || '').trim().toUpperCase().localeCompare(String(b.studentCode || '').trim().toUpperCase(), 'en', {{ numeric: true, sensitivity: 'base' }});
      }});
      orderedStudents.forEach((sv, idx) => {{
        const r = 12 + idx;
        ws.getRow(r).height = 20;
        const meta = STUDENT_META_MAP[sv.studentCode] || ['', '', '', '', ''];
        const rowVals = [idx + 1, sv.studentCode || '', sv.fullName || '', '', meta[0], meta[1], meta[2], meta[3], meta[4]];
        rowVals.forEach((val, i) => {{
          const col = i + 1;
          const c = ws.getCell(r, col);
          c.value = val;
          c.font = {{ name: 'Arial', size: 10 }};
          c.alignment = [1, 2, 5, 6, 9].includes(col) ? alignC : alignL;
          c.border = thinBorder;
        }});

        const attMap = sv.attendance || {{}};
        sessions.forEach((sess, i) => {{
          const col = firstSessCol + i;
          const code = attMap[sess.date] || '-';
          const c = ws.getCell(r, col);
          c.value = code;
          c.alignment = alignC;
          c.border = thinBorder;
          if (code === 'P') {{ c.fill = fillSolid('42E780'); c.font = {{ name: 'Arial', size: 10, bold: true }}; }}
          else if (code === 'L') {{ c.fill = fillSolid('9FC5E8'); c.font = {{ name: 'Arial', size: 10, bold: true }}; }}
          else if (code === 'E') {{ c.fill = fillSolid('FFD966'); c.font = {{ name: 'Arial', size: 10, bold: true }}; }}
          else if (code === 'A') {{ c.fill = fillSolid('FF3B30'); c.font = {{ name: 'Arial', size: 10, bold: true, color: {{ argb: 'FFFFFFFF' }} }}; }}
          else {{ c.fill = fillSolid('F8FAFC'); c.font = {{ name: 'Arial', size: 10, color: {{ argb: 'FF9CA3AF' }} }}; }}
        }});

        const rng = `${{sColLtr}}${{r}}:${{eColLtr}}${{r}}`;
        const formula = `IF((COUNTIF(${{rng}},"P")+COUNTIF(${{rng}},"L")+COUNTIF(${{rng}},"E")+COUNTIF(${{rng}},"A"))=0,"-",(COUNTIF(${{rng}},"P")+COUNTIF(${{rng}},"L"))/(COUNTIF(${{rng}},"P")+COUNTIF(${{rng}},"L")+COUNTIF(${{rng}},"E")+COUNTIF(${{rng}},"A")))`;
        const cPct = ws.getCell(r, overallCol);
        cPct.value = {{ formula, result: sv.ratePct !== null && sv.ratePct !== undefined ? (sv.ratePct / 100) : '-' }};
        cPct.numFmt = '0.0%';
        cPct.alignment = alignC;
        cPct.border = thinBorder;
        cPct.font = {{ name: 'Arial', size: 10, bold: true }};
        if (sv.ratePct === null || sv.ratePct === undefined) cPct.fill = fillSolid('F8FAFC');
        else if (sv.ratePct >= 80) cPct.fill = fillSolid('D1FAE5');
        else if (sv.ratePct >= 60) cPct.fill = fillSolid('FEF3C7');
        else cPct.fill = fillSolid('FEE2E2');
      }});

      // Signature footer
      const sigRow = 12 + hist.students.length + 4;
      ws.getCell(sigRow, 2).value = 'Prepared';
      ws.getCell(sigRow, 2).font = {{ name: 'Arial', size: 10, bold: true }};
      ws.getCell(sigRow, 5).value = 'Checked';
      ws.getCell(sigRow, 5).font = {{ name: 'Arial', size: 10, bold: true }};
      ws.getCell(sigRow, 8).value = 'Approval';
      ws.getCell(sigRow, 8).font = {{ name: 'Arial', size: 10, bold: true }};

      const buf = await wb.xlsx.writeBuffer();
      const blob = new Blob([buf], {{ type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }});
      const dlUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = dlUrl;
      const safeName = className.replace(/[^A-Za-z0-9.]+/g, '_');
      a.download = `Report_Diem_Danh_${{safeName}}.xlsx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(dlUrl), 3000);
      showUpdateBanner('ok', `✅ <b>Đã xuất file Attendance Register chuẩn mẫu Jaxtina (dữ liệu live LMS đến ${{hist.toDate}})</b> cho lớp <b>${{escHtml(className)}}</b>.`);
      return;
    }} catch (err) {{
      showUpdateBanner('warn', '⚠️ Không xuất được bản live (' + escHtml(err.message) + '), đang tải file mẫu dự phòng...');
    }} finally {{
      if (btnEl) {{ btnEl.disabled = false; btnEl.textContent = origTxt; }}
    }}
  }}
  if (fallbackHref) {{
    const a = document.createElement('a');
    a.href = fallbackHref;
    a.download = '';
    document.body.appendChild(a);
    a.click();
    a.remove();
  }}
}}

// Tự động quét ngay khi đối tác mở trang vào ngày mới (khác ngày lưu tĩnh)
(function autoSyncIfNewDay() {{
  const todayVn = getTodayVnIso();
  if (todayVn !== CURRENT_META.reportDate) {{
    const inp = document.getElementById('inpReportDate');
    if (inp) inp.value = todayVn;
    syncLiveNow(false);
  }}
}})();
</script>
</body>
</html>
"""
    HTML_OUT.parent.mkdir(parents=True, exist_ok=True)
    HTML_OUT.write_text(html_doc, encoding="utf-8")
    meta_out = HTML_OUT.parent / "jaxtina_meta.json"
    meta_out.write_text(
        json.dumps(
            {
                "reportDate": rep_date,
                "reportDateVn": rep_date_vn,
                "fetchedAt": fetched_at,
                "totalClasses": total_classes,
                "totalStudents": total_students,
                "scheduledToday": len(sched_today),
                "markedToday": len(marked_today),
                "attendanceRate": round(atd_rate_today, 1),
                "presentToday": present_today,
                "absentTotal": absent_total_today,
                "absentUnexcused": absent_unexc_today,
                "excused": excused_today,
                "issuesCount": len(issues),
                "markedClassNames": [c["className"] for c in marked_today],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return HTML_OUT


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    target_date = None
    for arg in sys.argv[1:]:
        if arg.startswith("--date="):
            target_date = arg.split("=", 1)[1].strip()
    offline = "--offline" in sys.argv
    if offline and OUT_JSON.exists():
        data = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    else:
        data = fetch_jaxtina_attendance(target_date=target_date)
    excels = export_class_excels(data)
    html_path = build_jaxtina_daily_html(data)
    print(f"OK JSON: {OUT_JSON}")
    print(f"OK EXCELS: {len(excels)} files in {EXCEL_DIR}")
    print(f"OK HTML: {html_path} ({html_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
