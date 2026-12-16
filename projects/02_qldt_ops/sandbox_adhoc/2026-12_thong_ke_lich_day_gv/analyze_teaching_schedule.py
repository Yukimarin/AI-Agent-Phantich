"""Thống kê Lịch dạy Giảng viên & Mentor: Hệ Ngắn hạn (File TKB Tổng) + Hệ PTIT (Live LMS READ-ONLY).

Đầu ra: `projects/02_qldt_ops/outputs/Thong_Ke_Lich_Day_GV_NganHan_Va_PTIT_T12_2026.xlsx`
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pmo.config import ROOT
from pmo.connectors import lms

SHORTTERM_XLSX = Path(r"C:\Users\DELL\Downloads\1. Thời khóa biểu tổng _1.4. TKB hệ ngắn hạn_RA (2).xlsx")
ACTIVE_PTIT_JSON = ROOT / "data" / "processed" / "active_20_course_classes.json"
OUT_XLSX = ROOT / "projects" / "02_qldt_ops" / "outputs" / "Thong_Ke_Lich_Day_GV_NganHan_Va_PTIT_T12_2026.xlsx"

MONTH_FROM = "2026-12-01"
MONTH_TO = "2026-12-31"
WEEK_FROM = "2026-12-14"
WEEK_TO = "2026-12-20"


def _norm(v: Any) -> str:
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", str(v or "").strip()))


def _parse_hours_from_slot(slot: str, start_v: Any = None, end_v: Any = None) -> float:
    m = re.findall(r"(\d{1,2})[:h](\d{2})", _norm(slot))
    if len(m) >= 2:
        h1, m1 = int(m[0][0]), int(m[0][1])
        h2, m2 = int(m[1][0]), int(m[1][1])
        diff = (h2 * 60 + m2 - (h1 * 60 + m1)) / 60.0
        if 0.5 <= diff <= 12.0:
            return round(diff, 2)
    if isinstance(start_v, str) and isinstance(end_v, str):
        m1 = re.search(r"(\d{1,2}):(\d{2})", start_v)
        m2 = re.search(r"(\d{1,2}):(\d{2})", end_v)
        if m1 and m2:
            diff = (int(m2.group(1)) * 60 + int(m2.group(2)) - (int(m1.group(1)) * 60 + int(m1.group(2)))) / 60.0
            if 0.5 <= diff <= 12.0:
                return round(diff, 2)
    return 3.0


def _split_names(raw: Any) -> list[str]:
    s = _norm(raw)
    if not s or s.lower() in ("none", "nan", "-", "chưa có", "trống"):
        return []
    parts = re.split(r"[,;/\n]+", s)
    return [p.strip() for p in parts if p.strip()]


def parse_shortterm_dec2026() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    wb = openpyxl.load_workbook(SHORTTERM_XLSX, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    hdr = [_norm(h) for h in rows[0]]
    idx = {h: i for i, h in enumerate(hdr)}

    sessions: list[dict[str, Any]] = []
    by_teacher: dict[str, dict[str, Any]] = {}

    def _rec(name: str) -> dict[str, Any]:
        return by_teacher.setdefault(
            name,
            {
                "name": name,
                "roles": set(),
                "classes": set(),
                "sessions_m": 0,
                "hours_m": 0.0,
                "sessions_w": 0,
                "weekly_slots": set(),
            },
        )

    for r in rows[1:]:
        month_lbl = _norm(r[idx["Tháng học"]])
        dt_val = r[idx["Từ ngày"]]
        dt_iso = ""
        if isinstance(dt_val, datetime):
            dt_iso = dt_val.strftime("%Y-%m-%d")
        elif isinstance(dt_val, date):
            dt_iso = dt_val.isoformat()
        elif dt_val:
            dt_iso = _norm(dt_val)[:10]

        if month_lbl != "Tháng 12/2026" and not dt_iso.startswith("2026-12"):
            continue
        cls_code = _norm(r[idx["Mã lớp"]])
        if not cls_code:
            continue

        dow = _norm(r[idx["Thứ"]])
        slot = _norm(r[idx["Ca học"]])
        room = _norm(r[idx["Giảng đường"]])
        mod = _norm(r[idx["Môn học/ Module"]])
        grp = _norm(r[idx["Nhóm lớp"]])
        hours = _parse_hours_from_slot(slot, r[idx["Giờ bắt đầu"]], r[idx["Giờ kết thúc"]])
        in_week = WEEK_FROM <= dt_iso <= WEEK_TO

        gvs = _split_names(r[idx["Giảng viên"]]) or _split_names(r[idx["Giảng viên của lớp"]])
        mentors = _split_names(r[idx["Mentor hỗ trợ"]])

        if not gvs and not mentors:
            gvs = ["(Chưa gán GV)"]

        for gv in gvs:
            rec = _rec(gv)
            rec["roles"].add("GV chính")
            rec["classes"].add(cls_code)
            rec["sessions_m"] += 1
            rec["hours_m"] = round(rec["hours_m"] + hours, 2)
            if in_week:
                rec["sessions_w"] += 1
            if dow or slot:
                rec["weekly_slots"].add(f"{cls_code}: {dow} ({slot})")
            sessions.append(
                {
                    "system": "Hệ Ngắn hạn",
                    "date": dt_iso,
                    "dow": dow,
                    "slot": slot,
                    "className": cls_code,
                    "course": mod or grp,
                    "teacher": gv,
                    "role": "GV chính",
                    "room": room,
                    "hours": hours,
                    "inWeek": in_week,
                }
            )
        for m in mentors:
            if m in gvs:
                continue
            rec = _rec(m)
            rec["roles"].add("Mentor hỗ trợ")
            rec["classes"].add(cls_code)
            rec["sessions_m"] += 1
            rec["hours_m"] = round(rec["hours_m"] + hours, 2)
            if in_week:
                rec["sessions_w"] += 1
            if dow or slot:
                rec["weekly_slots"].add(f"{cls_code}: {dow} ({slot}) [Mentor]")
            sessions.append(
                {
                    "system": "Hệ Ngắn hạn",
                    "date": dt_iso,
                    "dow": dow,
                    "slot": slot,
                    "className": cls_code,
                    "course": mod or grp,
                    "teacher": m,
                    "role": "Mentor hỗ trợ",
                    "room": room,
                    "hours": hours,
                    "inWeek": in_week,
                }
            )

    return sessions, by_teacher


def fetch_ptit_dec2026() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    active_20 = json.loads(ACTIVE_PTIT_JSON.read_text(encoding="utf-8"))
    sessions: list[dict[str, Any]] = []
    by_teacher: dict[str, dict[str, Any]] = {}
    seen_sess: set[tuple[str, str, str, str]] = set()

    dow_map = {
        "T2": "Thứ 2", "T3": "Thứ 3", "T4": "Thứ 4", "T5": "Thứ 5", "T6": "Thứ 6", "T7": "Thứ 7", "CN": "Chủ nhật",
        "MONDAY": "Thứ 2", "TUESDAY": "Thứ 3", "WEDNESDAY": "Thứ 4", "THURSDAY": "Thứ 5",
        "FRIDAY": "Thứ 6", "SATURDAY": "Thứ 7", "SUNDAY": "Chủ nhật",
    }
    dec_windows = [
        ("2026-12-01", "2026-12-07"),
        ("2026-12-08", "2026-12-14"),
        ("2026-12-15", "2026-12-21"),
        ("2026-12-22", "2026-12-28"),
        ("2026-12-29", "2026-12-31"),
    ]

    for item in active_20:
        cls_name = item["className"]
        cls_id = item["classId"]
        fallback_lec = _norm(item.get("lecturer"))
        for w_from, w_to in dec_windows:
            tt = lms.call_tool(
                "lms_timetable_sessions",
                {"classId": cls_id, "from": w_from, "to": w_to, "limit": 50},
            )
            for it in tt.get("items") or []:
                dt_iso = _norm(it.get("date") or it.get("sessionDate") or "")[:10]
                st = _norm(it.get("startTime") or "")[:5]
                et = _norm(it.get("endTime") or "")[:5]
                slot = f"{st} - {et}" if st and et else st
                c_obj = it.get("course") or {}
                cname = _norm(c_obj.get("name") if isinstance(c_obj, dict) else "")
                ccode = _norm(it.get("courseCode") or (c_obj.get("code") if isinstance(c_obj, dict) else "") or cname or item["courseCode"])
                # Bỏ qua các buổi Tiếng Anh Jaxtina / Ngoại ngữ nếu lẫn vào classId PTIT
                if any(tok in ccode.upper() for tok in ("ENG", "JPN", "JAX", "TIẾNG ANH", "TIẾNG NHẬT")):
                    continue
                dedup = (cls_name, dt_iso, st, ccode)
                if dedup in seen_sess:
                    continue
                seen_sess.add(dedup)

                t_obj = it.get("assignedTeacher") or {}
                teacher = (
                    _norm(t_obj.get("fullName") if isinstance(t_obj, dict) else t_obj)
                    or _norm(it.get("timetableTeacherName"))
                    or fallback_lec
                    or "(Chưa gán GV)"
                )
                dow_raw = _norm(it.get("dayOfWeek") or "").upper()
                dow = dow_map.get(dow_raw, dow_raw)
                room = _norm(it.get("room") or "")
                hours = _parse_hours_from_slot(slot)
                in_week = WEEK_FROM <= dt_iso <= WEEK_TO

                rec = by_teacher.setdefault(
                    teacher,
                    {
                        "name": teacher,
                        "classes": set(),
                        "courses": set(),
                        "sessions_m": 0,
                        "hours_m": 0.0,
                        "sessions_w": 0,
                        "weekly_slots": set(),
                    },
                )
                rec["classes"].add(cls_name)
                rec["courses"].add(item["courseCode"])
                rec["sessions_m"] += 1
                rec["hours_m"] = round(rec["hours_m"] + hours, 2)
                if in_week:
                    rec["sessions_w"] += 1
                rec["weekly_slots"].add(f"{cls_name} ({item['courseCode']}): {dow} {slot}")

                sessions.append(
                    {
                        "system": "Hệ PTIT",
                        "date": dt_iso,
                        "dow": dow,
                        "slot": slot,
                        "className": cls_name,
                        "course": item["courseCode"],
                        "teacher": teacher,
                        "role": "GV bộ môn PTIT",
                        "room": room,
                        "hours": hours,
                        "inWeek": in_week,
                    }
                )

    return sessions, by_teacher


def export_excel(
    st_sessions: list[dict[str, Any]],
    st_teachers: dict[str, dict[str, Any]],
    pt_sessions: list[dict[str, Any]],
    pt_teachers: dict[str, dict[str, Any]],
) -> Path:
    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    hdr_fill = PatternFill("solid", fgColor="BC2228")
    sub_fill = PatternFill("solid", fgColor="F8FAFC")
    warn_fill = PatternFill("solid", fgColor="FEF3C7")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10.5, color="0F172A")
    bold_font = Font(name="Calibri", size=10.5, bold=True, color="0F172A")
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    def _style_sheet(ws, headers: list[str], widths: list[int]):
        ws.views.sheetView[0].showGridLines = False
        ws.append(headers)
        for c_idx, w in enumerate(widths, 1):
            cell = ws.cell(row=1, column=c_idx)
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = border
            ws.column_dimensions[get_column_letter(c_idx)].width = w
        ws.row_dimensions[1].height = 28

    # Sheet 1: Tổng hợp 2 hệ theo GV
    ws1 = wb.active
    ws1.title = "01_Tong_Hop_Theo_GV"
    _style_sheet(
        ws1,
        [
            "STT", "Họ tên Giảng viên / Mentor", "Hệ đang dạy",
            "Lớp Ngắn hạn", "Buổi NH (T12)", "Giờ NH (T12)",
            "Lớp PTIT", "Buổi PTIT (T12)", "Giờ PTIT (T12)",
            "Tổng buổi T12", "Buổi tuần này (14-20/12)", "Ghi chú / Dạy song song",
        ],
        [6, 26, 20, 14, 14, 13, 14, 14, 13, 14, 16, 28],
    )

    all_names = sorted(set(st_teachers.keys()) | set(pt_teachers.keys()))
    merged_rows = []
    for name in all_names:
        s_rec = st_teachers.get(name)
        p_rec = pt_teachers.get(name)
        sys_lbl = "Cả 2 hệ (PTIT + NH)" if (s_rec and p_rec) else ("Hệ PTIT" if p_rec else "Hệ Ngắn hạn")
        st_cls = len(s_rec["classes"]) if s_rec else 0
        st_m = s_rec["sessions_m"] if s_rec else 0
        st_h = s_rec["hours_m"] if s_rec else 0.0
        pt_cls = len(p_rec["classes"]) if p_rec else 0
        pt_m = p_rec["sessions_m"] if p_rec else 0
        pt_h = p_rec["hours_m"] if p_rec else 0.0
        tot_m = st_m + pt_m
        tot_w = (s_rec["sessions_w"] if s_rec else 0) + (p_rec["sessions_w"] if p_rec else 0)
        note = "Dạy song song 2 hệ — lưu ý tránh trùng lịch" if (s_rec and p_rec) else ("Tải cao (>=24 buổi/tháng)" if tot_m >= 24 else "")
        merged_rows.append((name, sys_lbl, st_cls, st_m, st_h, pt_cls, pt_m, pt_h, tot_m, tot_w, note))

    merged_rows.sort(key=lambda x: (-x[8], x[0]))
    for i, r in enumerate(merged_rows, 1):
        ws1.append([i, *r])
        row_idx = i + 1
        is_dual = "2 hệ" in r[1]
        for c in range(1, 13):
            cell = ws1.cell(row=row_idx, column=c)
            cell.font = bold_font if c in (2, 10) else body_font
            cell.border = border
            cell.alignment = Alignment(horizontal="center" if c in (1, 4, 5, 6, 7, 8, 9, 10, 11) else "left", vertical="center", wrap_text=True)
            if is_dual:
                cell.fill = warn_fill
            elif i % 2 == 0:
                cell.fill = sub_fill

    # Sheet 2: Chi tiết Hệ Ngắn hạn T12
    ws2 = wb.create_sheet("02_He_Ngan_Han_T12")
    _style_sheet(
        ws2,
        ["STT", "Họ tên GV / Mentor", "Vai trò", "Số lớp", "Danh sách lớp", "Buổi T12", "Giờ T12", "Buổi tuần 14-20/12", "Lịch tuần (Lớp: Thứ - Ca)"],
        [6, 26, 18, 9, 32, 11, 11, 14, 48],
    )
    for i, rec in enumerate(sorted(st_teachers.values(), key=lambda x: (-x["sessions_m"], x["name"])), 1):
        ws2.append([
            i, rec["name"], " + ".join(sorted(rec["roles"])), len(rec["classes"]),
            ", ".join(sorted(rec["classes"])), rec["sessions_m"], rec["hours_m"],
            rec["sessions_w"], " | ".join(sorted(rec["weekly_slots"])[:8]),
        ])
        for c in range(1, 10):
            cell = ws2.cell(row=i + 1, column=c)
            cell.font = bold_font if c == 2 else body_font
            cell.border = border
            cell.alignment = Alignment(horizontal="center" if c in (1, 4, 6, 7, 8) else "left", vertical="center", wrap_text=True)

    # Sheet 3: Chi tiết Hệ PTIT T12
    ws3 = wb.create_sheet("03_He_PTIT_T12")
    _style_sheet(
        ws3,
        ["STT", "Giảng viên bộ môn PTIT", "Số lớp", "Môn dạy", "Danh sách lớp", "Buổi T12", "Giờ T12", "Buổi tuần 14-20/12", "Lịch tuần cố định"],
        [6, 26, 9, 18, 36, 11, 11, 14, 52],
    )
    for i, rec in enumerate(sorted(pt_teachers.values(), key=lambda x: (-x["sessions_m"], x["name"])), 1):
        ws3.append([
            i, rec["name"], len(rec["classes"]), ", ".join(sorted(rec["courses"])),
            ", ".join(sorted(rec["classes"])), rec["sessions_m"], rec["hours_m"],
            rec["sessions_w"], " | ".join(sorted(rec["weekly_slots"])[:10]),
        ])
        for c in range(1, 10):
            cell = ws3.cell(row=i + 1, column=c)
            cell.font = bold_font if c == 2 else body_font
            cell.border = border
            cell.alignment = Alignment(horizontal="center" if c in (1, 3, 6, 7, 8) else "left", vertical="center", wrap_text=True)

    # Sheet 4: Chi tiết từng buổi tuần hiện tại 14-20/12/2026
    ws4 = wb.create_sheet("04_Chi_Tiet_Tuan_14_20_T12")
    _style_sheet(
        ws4,
        ["Ngày", "Thứ", "Ca học", "Hệ", "Lớp", "Môn / Module", "Giảng viên / Mentor", "Vai trò", "Phòng / Giảng đường", "Số giờ"],
        [13, 10, 16, 14, 22, 16, 25, 16, 24, 9],
    )
    week_rows = sorted(
        [s for s in (st_sessions + pt_sessions) if s["inWeek"]],
        key=lambda x: (x["date"], x["slot"], x["teacher"]),
    )
    for i, s in enumerate(week_rows, 1):
        ws4.append([s["date"], s["dow"], s["slot"], s["system"], s["className"], s["course"], s["teacher"], s["role"], s["room"], s["hours"]])
        for c in range(1, 11):
            cell = ws4.cell(row=i + 1, column=c)
            cell.font = body_font
            cell.border = border
            cell.alignment = Alignment(horizontal="center" if c in (1, 2, 3, 4, 10) else "left", vertical="center")

    wb.save(OUT_XLSX)
    return OUT_XLSX


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    st_s, st_t = parse_shortterm_dec2026()
    pt_s, pt_t = fetch_ptit_dec2026()
    out = export_excel(st_s, st_t, pt_s, pt_t)
    dual = sorted(set(st_t.keys()) & set(pt_t.keys()))
    print(f"OK EXCEL: {out}")
    print(f"SHORTTERM T12: {len(st_t)} GV/Mentor | {len(st_s)} lượt buổi | Tuần 14-20/12: {sum(1 for x in st_s if x['inWeek'])} buổi")
    print(f"PTIT T12     : {len(pt_t)} GV bộ môn | {len(pt_s)} buổi | Tuần 14-20/12: {sum(1 for x in pt_s if x['inWeek'])} buổi")
    print(f"DUAL (2 HỆ)  : {dual}")
    print("\n--- TOP SHORTTERM T12 ---")
    for r in sorted(st_t.values(), key=lambda x: (-x["sessions_m"], x["name"])):
        print(f"ST | {r['name']} | {'+'.join(sorted(r['roles']))} | {len(r['classes'])} lớp | {r['sessions_m']} buổi ({r['hours_m']}h) | Tuần này: {r['sessions_w']} | {', '.join(sorted(r['classes']))}")
    print("\n--- ALL PTIT T12 ---")
    for r in sorted(pt_t.values(), key=lambda x: (-x["sessions_m"], x["name"])):
        print(f"PT | {r['name']} | {len(r['classes'])} lớp | {','.join(sorted(r['courses']))} | {r['sessions_m']} buổi ({r['hours_m']}h) | Tuần này: {r['sessions_w']} | {', '.join(sorted(r['classes']))}")
