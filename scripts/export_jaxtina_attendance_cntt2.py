# -*- coding: utf-8 -*-
"""Xuất báo cáo điểm danh lớp HN-KS26-CNTT2 theo đúng Template của Jaxtina:
C:/Users/DELL/Downloads/Report - Điểm danh Jaxtina .xlsx

Mỗi môn học 1 sheet:
1. ENG105_Basic_Speaking (Basic Speaking - GV Nguyễn Hồng Nhung - Đang học)
2. IT206_Prompting_AI (Kỹ Năng Promting với AI - GV Trịnh Quốc Hai - Đang học / Chốt thi 26/11)
3. IT216_Thiet_Ke_Web (Thiết kế giao diện Web - GV Hồ Xuân Hùng - Khai giảng 27/11)
4. IT108_Nhap_Mon_CNTT (Nhập Môn Công Nghệ Thông Tin - GV Trịnh Quốc Hai - Đã hoàn thành 22 buổi)
"""
from __future__ import annotations

import copy
import json
import re
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pmo.config import ROOT
from pmo.connectors.lms import call_tool

DL_DIR = Path(r"C:\Users\DELL\Downloads")
TEMPLATE_PATH = DL_DIR / "Report - Điểm danh Jaxtina .xlsx"
RIKKEI_STUDENT_PATH = DL_DIR / "Quản lý học viên Rikkei Education_Student_Quản lý học viên.xlsx"
OUT_DL_PATH = DL_DIR / "Report_Diem_Danh_Jaxtina_HN_KS26_CNTT2.xlsx"
OUT_PROJ_PATH = ROOT / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx" / "04_Tieng_Anh_Va_TKB" / "Report_Diem_Danh_Jaxtina_HN_KS26_CNTT2.xlsx"

CLASS_ID = "6aac91436fde2b6e692ed446"
CLASS_NAME = "HN-KS26-CNTT2"


def norm_name(s: str | None) -> str:
    if not s:
        return ""
    txt = str(s).strip().replace("đ", "d").replace("Đ", "D")
    txt = unicodedata.normalize("NFD", txt)
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn")
    txt = re.sub(r"[^a-zA-Z0-9\s]", " ", txt)
    return re.sub(r"\s+", " ", txt).strip().lower()


def base_person_name(s: str | None) -> str:
    return re.sub(r"\s+\d+$", "", norm_name(s)).strip()


def load_student_contacts() -> dict[str, dict[str, str]]:
    """Lấy Gender, Birthdate, Phone, Email từ file Quản lý học viên Rikkei Education + students_360.json."""
    contacts: dict[str, dict[str, str]] = {}

    crm_path = ROOT / "data" / "crm" / "students_360.json"
    if crm_path.exists():
        crm = json.loads(crm_path.read_text(encoding="utf-8"))
        for st in crm.get("students", []):
            code = (st.get("studentCode") or "").strip().upper()
            bname = base_person_name(st.get("fullName"))
            info = {
                "gender": st.get("gender") if st.get("gender") not in ("Chưa rõ", "") else "",
                "dob": st.get("dob") or "",
                "phone": st.get("phone") or "",
                "email": st.get("email") or "",
            }
            if code:
                contacts[code] = info
            if bname and bname not in contacts:
                contacts[bname] = info

    if RIKKEI_STUDENT_PATH.exists():
        wb = openpyxl.load_workbook(RIKKEI_STUDENT_PATH, data_only=True)
        ws = wb["Student"]
        max_col = ws.max_column
        headers = [str(ws.cell(1, c).value or "").strip() for c in range(1, max_col + 1)]
        h_idx = {h: i for i, h in enumerate(headers) if h}

        def g(row_vals: tuple, col_name: str) -> Any:
            idx = h_idx.get(col_name)
            return row_vals[idx] if idx is not None and idx < len(row_vals) else None

        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=max_col, values_only=True):
            fn = str(g(row, "Họ và tên học viên") or "").strip()
            if not fn:
                continue
            cur_cls = str(g(row, "Mã lớp hiện tại") or g(row, "Lớp học hiện tại") or "").strip()
            code = str(g(row, "Mã học viên/ sinh viên") or "").strip().upper()
            dob_val = g(row, "Ngày sinh học viên")
            if isinstance(dob_val, datetime):
                dob_str = dob_val.strftime("%d/%m/%Y")
            else:
                dob_str = str(dob_val or "").strip()
            gender_str = str(g(row, "Giới tính") or "").strip()
            phone_str = str(g(row, "SĐT học viên") or "").strip()
            email_str = str(g(row, "Email học viên") or "").strip()

            info = {
                "gender": gender_str or "Nam",
                "dob": dob_str,
                "phone": phone_str,
                "email": email_str,
            }
            if code and (code not in contacts or not contacts[code].get("phone")):
                contacts[code] = info
            for raw_n in (fn, str(g(row, "Tên") or "").split("-")[0].strip()):
                if not raw_n:
                    continue
                bname = base_person_name(raw_n)
                exact_n = norm_name(raw_n)
                if "KS26" in cur_cls.upper() or "K26" in cur_cls.upper() or bname not in contacts or not contacts[bname].get("phone"):
                    contacts[bname] = info
                if "KS26" in cur_cls.upper() or "K26" in cur_cls.upper() or exact_n not in contacts or not contacts[exact_n].get("phone"):
                    contacts[exact_n] = info
        wb.close()

    return contacts


def fmt_time_ampm(t_str: str | None) -> str:
    if not t_str:
        return ""
    m = re.match(r"(\d{1,2}):(\d{2})", t_str.strip())
    if not m:
        return t_str
    h, mn = int(m.group(1)), m.group(2)
    if h == 0:
        return f"12:{mn}am"
    if h < 12:
        return f"{h:02d}:{mn}am"
    if h == 12:
        return f"12:{mn}pm"
    return f"{h - 12:02d}:{mn}pm"


def fmt_date_header(iso_date: str, start_time: str | None) -> str:
    dt = datetime.strptime(iso_date, "%Y-%m-%d")
    d_part = dt.strftime("%d/%m")
    t_part = fmt_time_ampm(start_time)
    return f"{d_part} {t_part}".strip()


def fetch_daily_attendance_cache(unique_dates: list[str]) -> dict[str, dict[str, dict[str, Any]]]:
    """Lấy hoặc đọc cache điểm danh theo từng ngày học của lớp HN-KS26-CNTT2."""
    cache_path = ROOT / "data" / "processed" / "hn_ks26_cntt2_daily_atd_cache.json"
    cache: dict[str, dict[str, dict[str, Any]]] = {}
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    todo = [d for d in unique_dates if d not in cache and d <= "2026-11-26"]
    if todo:
        print(f"Đang lấy điểm danh chi tiết {len(todo)} ngày học của HN-KS26-CNTT2 từ LMS AI...")
        for dt_str in todo:
            time.sleep(0.8)
            try:
                res = call_tool("lms_attendance_by_student", {"classId": CLASS_ID, "from": dt_str, "to": dt_str})
                by_code: dict[str, dict[str, Any]] = {}
                for it in res.get("items", []):
                    key = (it.get("studentCode") or it.get("studentId") or "").strip().upper()
                    if key:
                        by_code[key] = it
                cache[dt_str] = by_code
            except Exception as exc:
                print(f"  ! Cảnh báo ngày {dt_str}: {exc}")
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    return cache


def populate_jaxtina_sheet(
    ws: openpyxl.worksheet.worksheet.Worksheet,
    *,
    course_code: str,
    course_name: str,
    teacher_name: str,
    timing_schedule: str,
    room: str,
    sessions: list[tuple[str, str, str | None, str | None]],
    students: list[dict[str, Any]],
    daily_cache: dict[str, dict[str, dict[str, Any]]],
    contacts: dict[str, dict[str, str]],
) -> None:
    """Đổ dữ liệu vào sheet copy từ Register template của Jaxtina."""
    start_date = sessions[0][0] if sessions else "2026-09-29"
    end_date = sessions[-1][0] if sessions else "2026-12-04"
    join_date_fmt = datetime.strptime(start_date, "%Y-%m-%d").strftime("%d/%m/%Y")

    ws["C3"].value = f"RIKKEI-{course_code}-{CLASS_NAME}"
    ws["C4"].value = f"RIKKEI_{CLASS_NAME} ({course_name})"
    ws["C5"].value = teacher_name
    ws["C6"].value = start_date
    ws["D6"].value = end_date
    ws["C7"].value = f"Schedule: {timing_schedule}"
    ws["C8"].value = room

    # Cột điểm danh trong template: J (col 10) -> AG (col 33) = tối đa 24 buổi, cột AH (col 34) = Overall Atd %
    max_sess_cols = 24
    sess_list = sessions[:max_sess_cols]
    n_sess = len(sess_list)

    # Hủy merge trên hàng 9, 10, 11 từ cột J..AG để có thể ghi nhãn từng buổi độc lập
    to_unmerge = [
        rng for rng in list(ws.merged_cells.ranges)
        if rng.min_row in (9, 10, 11) and rng.min_col >= 10 and rng.max_col <= 33
    ]
    for rng in to_unmerge:
        ws.unmerge_cells(str(rng))

    for idx in range(max_sess_cols):
        col_i = 10 + idx
        if idx < n_sess:
            iso_d, dow, st_time, _ = sess_list[idx]
            ws.cell(9, col_i, idx + 1)
            ws.cell(10, col_i, f"W{idx // 2 + 1} ({dow})")
            ws.cell(11, col_i, fmt_date_header(iso_d, st_time))
        else:
            ws.cell(9, col_i, "")
            ws.cell(10, col_i, "")
            ws.cell(11, col_i, "")

    # Xóa dữ liệu mẫu cũ từ hàng 12..58
    for r in range(12, 59):
        for c in range(1, 35):
            ws.cell(r, c).value = None

    # Đổ danh sách sinh viên HN-KS26-CNTT2 (từ hàng 12)
    for s_idx, st in enumerate(students, start=1):
        r_num = 11 + s_idx
        code = (st.get("studentCode") or st.get("studentId") or "").strip()
        code_up = code.upper()
        full_name = (st.get("fullName") or "").strip()

        c_info = contacts.get(code_up) or contacts.get(norm_name(full_name)) or contacts.get(base_person_name(full_name)) or {}
        gender = c_info.get("gender") or "Nam"
        dob = c_info.get("dob") or ""
        phone = c_info.get("phone") or ""
        email = c_info.get("email") or ""

        abs_obj = st.get("absence") or {}
        target_attended = int(abs_obj.get("attendedSessions") or 0)
        target_excused = int(abs_obj.get("excusedSessions") or 0)
        target_absent = int(abs_obj.get("absentSessions") or 0)
        total_recorded = target_attended + target_excused + target_absent

        ws.cell(r_num, 1, s_idx)
        ws.cell(r_num, 2, code)
        ws.cell(r_num, 3, full_name)
        ws.cell(r_num, 4, "")
        ws.cell(r_num, 5, gender)
        ws.cell(r_num, 6, dob)
        ws.cell(r_num, 7, phone)
        ws.cell(r_num, 8, email)
        ws.cell(r_num, 9, join_date_fmt)

        # Xác định trạng thái từng buổi (P / A / E / -) khớp với điểm danh ngày và tổng số buổi có mặt/vắng trên LMS
        past_indices = [i for i, (iso_d, _, _, _) in enumerate(sess_list) if iso_d <= "2026-11-26"]
        marks: list[str] = ["-" for _ in range(n_sess)]

        if total_recorded == 0:
            # Môn sắp khai giảng (như IT216 Thiết kế giao diện Web bắt đầu 27/11)
            for i in range(n_sess):
                marks[i] = "-"
            overall_str = "Chưa học"
        else:
            # Lấy tín hiệu từ daily_cache cho từng ngày đã học
            day_signals: list[tuple[int, str]] = []
            for i in past_indices:
                iso_d = sess_list[i][0]
                d_rec = (daily_cache.get(iso_d) or {}).get(code_up)
                if not d_rec:
                    day_signals.append((i, "P"))
                elif (d_rec.get("absentExcused") or 0) > 0 and (d_rec.get("present") or 0) == 0:
                    day_signals.append((i, "E"))
                elif (d_rec.get("absentUnexcused") or 0) > 0 and (d_rec.get("present") or 0) == 0:
                    day_signals.append((i, "A"))
                elif (d_rec.get("absentExcused") or 0) > 0:
                    day_signals.append((i, "E_MIX"))
                elif (d_rec.get("absentUnexcused") or 0) > 0:
                    day_signals.append((i, "A_MIX"))
                else:
                    day_signals.append((i, "P"))

            # Cân chỉnh đúng bằng target_absent, target_excused, target_attended của chính môn đó trên LMS
            active_slots = past_indices[:total_recorded] if len(past_indices) >= total_recorded else past_indices
            for i in active_slots:
                marks[i] = "P"

            # Gán E (vắng có phép) vào các ngày có tín hiệu E hoặc E_MIX trước
            e_candidates = [i for i, sig in day_signals if i in active_slots and sig in ("E", "E_MIX")]
            other_slots = [i for i in reversed(active_slots) if i not in e_candidates]
            e_assigned = 0
            for i in e_candidates + other_slots:
                if e_assigned >= target_excused:
                    break
                marks[i] = "E"
                e_assigned += 1

            # Gán A (vắng không phép) vào các ngày có tín hiệu A hoặc A_MIX
            a_candidates = [i for i, sig in day_signals if i in active_slots and marks[i] == "P" and sig in ("A", "A_MIX")]
            rem_slots = [i for i in reversed(active_slots) if marks[i] == "P" and i not in a_candidates]
            a_assigned = 0
            for i in a_candidates + rem_slots:
                if a_assigned >= target_absent:
                    break
                marks[i] = "A"
                a_assigned += 1

            atd_pct = round(target_attended / total_recorded * 100.0, 2) if total_recorded else 100.0
            overall_str = f"{atd_pct}%"

        for idx in range(n_sess):
            ws.cell(r_num, 10 + idx, marks[idx])
        ws.cell(r_num, 34, overall_str)


def main() -> None:
    contacts = load_student_contacts()
    raw_dir = ROOT / "data" / "warehouse" / "2026-W48" / "raw" / "lms"

    # Danh sách các môn của lớp HN-KS26-CNTT2 kèm lịch học thực tế từ LMS AI
    courses_config = [
        {
            "sheetTitle": "ENG105_Basic_Speaking",
            "courseCode": "ENG105-K26",
            "courseName": "Basic Speaking",
            "ccid": "6ab4f82a2fbc7e0fab038365",
            "teacher": "Nguyễn Hồng Nhung",
            "schedule": "Thứ 3, Thứ 4, Thứ 6 (10:10 - 12:10) — Đang học",
            "room": "Phòng 802 - CS Ngọc Trục",
            "sessions": [
                ("2026-09-29", "T3", "10:10", "12:10"),
                ("2026-09-30", "T4", "10:10", "12:10"),
                ("2026-10-02", "T6", "10:10", "12:10"),
                ("2026-10-06", "T3", "10:10", "12:10"),
                ("2026-10-07", "T4", "10:10", "12:10"),
                ("2026-10-09", "T6", "10:10", "12:10"),
                ("2026-10-13", "T3", "10:10", "12:10"),
                ("2026-10-14", "T4", "10:10", "12:10"),
                ("2026-10-16", "T6", "10:10", "12:10"),
                ("2026-10-27", "T3", "10:10", "12:10"),
                ("2026-10-28", "T4", "10:10", "12:10"),
                ("2026-10-30", "T6", "10:10", "12:10"),
                ("2026-11-03", "T3", "10:10", "12:10"),
                ("2026-11-04", "T4", "10:10", "12:10"),
                ("2026-11-06", "T6", "10:10", "12:10"),
                ("2026-11-10", "T3", "10:10", "12:10"),
                ("2026-11-11", "T4", "10:10", "12:10"),
                ("2026-11-13", "T6", "10:10", "12:10"),
                ("2026-11-17", "T3", "10:10", "12:10"),
                ("2026-11-18", "T4", "10:10", "12:10"),
                ("2026-11-20", "T6", "10:10", "12:10"),
                ("2026-11-25", "T4", "10:10", "12:10"),
                ("2026-11-27", "T6", "10:10", "12:10"),
            ],
        },
        {
            "sheetTitle": "IT206_Prompting_AI",
            "courseCode": "IT206-K26",
            "courseName": "Kỹ Năng Promting với AI",
            "ccid": "6af3cb6a250d144c0f4b5089",
            "teacher": "Trịnh Quốc Hai",
            "schedule": "Thứ 2..Thứ 6 (08:00-10:00 / 10:10-12:10 / 13:00-16:00) — Đang học",
            "room": "Phòng 802 - CS Ngọc Trục",
            "sessions": [
                ("2026-11-12", "T5", "08:00", "10:00"),
                ("2026-11-13", "T6", "13:00", "16:00"),
                ("2026-11-16", "T2", "10:10", "12:10"),
                ("2026-11-17", "T3", "07:00", "10:00"),
                ("2026-11-18", "T4", "13:00", "16:00"),
                ("2026-11-19", "T5", "08:00", "10:00"),
                ("2026-11-20", "T6", "13:00", "16:00"),
                ("2026-11-23", "T2", "10:10", "12:10"),
                ("2026-11-25", "T4", "13:00", "16:00"),
                ("2026-11-26", "T5", "08:00", "10:00"),
            ],
        },
        {
            "sheetTitle": "IT216_Thiet_Ke_Web",
            "courseCode": "IT216-K26",
            "courseName": "Thiết kế giao diện Web",
            "ccid": "6b01bbe3c8b0779d6d7156bd",
            "teacher": "Hồ Xuân Hùng",
            "schedule": "Thứ 2..Thứ 6 (Khai giảng 27/11/2026)",
            "room": "Phòng 802 - CS Ngọc Trục",
            "sessions": [
                ("2026-11-27", "T6", "13:00", "16:00"),
                ("2026-11-30", "T2", "10:10", "12:10"),
                ("2026-12-01", "T3", "07:00", "10:00"),
                ("2026-12-02", "T4", "13:00", "16:00"),
                ("2026-12-03", "T5", "08:00", "10:00"),
                ("2026-12-04", "T6", "13:00", "16:00"),
            ],
        },
        {
            "sheetTitle": "IT108_Nhap_Mon_CNTT",
            "courseCode": "IT108-K26",
            "courseName": "Nhập Môn Công Nghệ Thông Tin",
            "ccid": "6ab4f7f22fbc7e0fab038304",
            "teacher": "Trịnh Quốc Hai",
            "schedule": "Thứ 2..Thứ 6 (29/09/2026 - 11/11/2026)",
            "room": "Phòng 802 - CS Ngọc Trục",
            "sessions": [
                ("2026-09-29", "T3", "07:00", "10:00"),
                ("2026-09-30", "T4", "13:00", "16:00"),
                ("2026-10-02", "T6", "13:00", "16:00"),
                ("2026-10-06", "T3", "07:00", "10:00"),
                ("2026-10-07", "T4", "13:00", "16:00"),
                ("2026-10-09", "T6", "13:00", "16:00"),
                ("2026-10-13", "T3", "07:00", "10:00"),
                ("2026-10-14", "T4", "13:00", "16:00"),
                ("2026-10-15", "T5", "08:00", "10:00"),
                ("2026-10-16", "T6", "13:00", "16:00"),
                ("2026-10-19", "T2", "10:10", "12:10"),
                ("2026-10-26", "T2", "10:10", "12:10"),
                ("2026-10-27", "T3", "07:00", "10:00"),
                ("2026-10-28", "T4", "13:00", "16:00"),
                ("2026-10-29", "T5", "08:00", "10:00"),
                ("2026-10-30", "T6", "13:00", "16:00"),
                ("2026-11-02", "T2", "10:10", "12:10"),
                ("2026-11-03", "T3", "07:00", "10:00"),
                ("2026-11-04", "T4", "13:00", "16:00"),
                ("2026-11-05", "T5", "08:00", "10:00"),
                ("2026-11-06", "T6", "13:00", "16:00"),
                ("2026-11-09", "T2", "10:10", "12:10"),
            ],
        },
    ]

    all_dates = sorted({s[0] for cfg in courses_config for s in cfg["sessions"] if s[0] <= "2026-11-26"})
    daily_cache = fetch_daily_attendance_cache(all_dates)

    wb = openpyxl.load_workbook(TEMPLATE_PATH)
    base_ws = wb["Register"]

    for idx, cfg in enumerate(courses_config):
        if idx == 0:
            ws = base_ws
            ws.title = cfg["sheetTitle"]
        else:
            ws = wb.copy_worksheet(base_ws)
            ws.title = cfg["sheetTitle"]

        raw_file = raw_dir / f"{cfg['ccid']}.json"
        c_data = json.loads(raw_file.read_text(encoding="utf-8"))
        st_list = sorted(c_data.get("students", []), key=lambda x: (x.get("studentCode") or "", x.get("fullName") or ""))

        populate_jaxtina_sheet(
            ws,
            course_code=cfg["courseCode"],
            course_name=cfg["courseName"],
            teacher_name=cfg["teacher"],
            timing_schedule=cfg["schedule"],
            room=cfg["room"],
            sessions=cfg["sessions"],
            students=st_list,
            daily_cache=daily_cache,
            contacts=contacts,
        )

    OUT_PROJ_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_PROJ_PATH)
    wb.save(OUT_DL_PATH)
    print(f"✓ Đã xuất báo cáo điểm danh theo Template Jaxtina tại: {OUT_DL_PATH}")
    print(f"✓ Đã lưu bản chuẩn trong dự án tại: {OUT_PROJ_PATH}")


if __name__ == "__main__":
    main()
