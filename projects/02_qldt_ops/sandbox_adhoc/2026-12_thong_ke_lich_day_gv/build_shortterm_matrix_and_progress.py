r"""Xây dựng Ma trận Lịch giảng dạy & Tiến độ Các lớp Hệ Ngắn hạn — Tháng 12/2026.

Nguồn: C:\Users\DELL\Downloads\1. Thời khóa biểu tổng _1.4. TKB hệ ngắn hạn_RA (2).xlsx
Đầu ra: `projects/02_qldt_ops/outputs/Ma_Tran_Lich_Day_Va_Tien_Do_He_Ngan_Han_T12_2026.xlsx`
"""
from __future__ import annotations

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

SRC_XLSX = Path(r"C:\Users\DELL\Downloads\1. Thời khóa biểu tổng _1.4. TKB hệ ngắn hạn_RA (2).xlsx")
OUT_XLSX = ROOT / "projects" / "02_qldt_ops" / "outputs" / "Ma_Tran_Lich_Day_Va_Tien_Do_He_Ngan_Han_T12_2026.xlsx"

TODAY_ISO = "2026-12-16"
WEEK_FROM = "2026-12-14"
WEEK_TO = "2026-12-20"
DAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
PTIT_DUAL = {"Bùi Thanh Hải", "Hồ Xuân Hùng", "Nguyễn Đức Minh"}


def _norm(v: Any) -> str:
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", str(v or "").strip()))


def _split_names(raw: Any) -> list[str]:
    s = _norm(raw)
    if not s or s.lower() in ("none", "nan", "-", "chưa có", "trống"):
        return []
    return [p.strip() for p in re.split(r"[,;/\n]+", s) if p.strip()]


def _parse_hours(slot: str, start_v: Any = None, end_v: Any = None) -> float:
    m = re.findall(r"(\d{1,2})[:h](\d{2})", _norm(slot))
    if len(m) >= 2:
        diff = (int(m[1][0]) * 60 + int(m[1][1]) - (int(m[0][0]) * 60 + int(m[0][1]))) / 60.0
        if 0.5 <= diff <= 12.0:
            return round(diff, 2)
    return 3.0


def build_shortterm_matrix_and_progress() -> Path:
    wb_src = openpyxl.load_workbook(SRC_XLSX, data_only=True)
    ws_src = wb_src.active
    raw_rows = list(ws_src.iter_rows(values_only=True))
    hdr = [_norm(h) for h in raw_rows[0]]
    idx = {h: i for i, h in enumerate(hdr)}

    dec_sessions: list[dict[str, Any]] = []
    # Teacher matrix: teacher -> day -> set of unique class/slot labels
    teacher_grid: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    teacher_stats: dict[str, dict[str, Any]] = {}
    # Class progress: class_code -> list of sessions
    class_sessions: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for r in raw_rows[1:]:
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
        cls = _norm(r[idx["Mã lớp"]])
        if not cls:
            continue

        dow = _norm(r[idx["Thứ"]])
        slot = _norm(r[idx["Ca học"]])
        room = _norm(r[idx["Giảng đường"]])
        mod = _norm(r[idx["Môn học/ Module"]])
        prog = _norm(r[idx["Tiến độ đào tạo"]])
        note = _norm(r[idx["Ghi chú"]])
        grp = _norm(r[idx["Nhóm lớp"]])
        hrs = _parse_hours(slot, r[idx["Giờ bắt đầu"]], r[idx["Giờ kết thúc"]])
        in_week = WEEK_FROM <= dt_iso <= WEEK_TO
        is_done = dt_iso <= TODAY_ISO

        gvs = _split_names(r[idx["Giảng viên"]]) or _split_names(r[idx["Giảng viên của lớp"]])
        mentors = _split_names(r[idx["Mentor hỗ trợ"]])

        sess_obj = {
            "date": dt_iso,
            "dow": dow,
            "slot": slot,
            "className": cls,
            "group": grp,
            "module": mod,
            "progress": prog,
            "note": note,
            "room": room,
            "hours": hrs,
            "gvs": gvs,
            "mentors": mentors,
            "inWeek": in_week,
            "isDone": is_done,
        }
        dec_sessions.append(sess_obj)
        class_sessions[cls].append(sess_obj)

        assigned_list = [(g, "GV chính") for g in (gvs or ["(Chưa gán GV)"])]
        for m in mentors:
            if m not in gvs:
                assigned_list.append((m, "Mentor"))

        for person, role in assigned_list:
            st = teacher_stats.setdefault(
                person,
                {"name": person, "roles": set(), "classes": set(), "sessions_m": 0, "hours_m": 0.0, "sessions_w": 0, "days": set()},
            )
            st["roles"].add(role)
            st["classes"].add(cls)
            st["sessions_m"] += 1
            st["hours_m"] = round(st["hours_m"] + hrs, 2)
            if in_week:
                st["sessions_w"] += 1
            if dow:
                st["days"].add(dow)
                tag = "[MT] " if role == "Mentor" else ""
                mod_s = f" · {mod}" if mod else ""
                teacher_grid[person][dow].add(f"{tag}{cls}{mod_s} ({slot})")

    # Build Excel
    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    hdr_fill = PatternFill("solid", fgColor="BC2228")
    gv_fill = PatternFill("solid", fgColor="DBEAFE")
    mt_fill = PatternFill("solid", fgColor="FEF3C7")
    warn_fill = PatternFill("solid", fgColor="FEE2E2")
    ok_fill = PatternFill("solid", fgColor="DCFCE7")
    sub_fill = PatternFill("solid", fgColor="F8FAFC")

    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
    body_font = Font(name="Calibri", size=9.5, color="0F172A")
    gv_font = Font(name="Calibri", size=9, bold=True, color="1E3A8A")
    mt_font = Font(name="Calibri", size=9, bold=True, color="92400E")
    red_font = Font(name="Calibri", size=9.5, bold=True, color="B91C1C")
    green_font = Font(name="Calibri", size=9.5, bold=True, color="15803D")

    # === SHEET 1: MA TRẬN LỊCH DẠY GV NGẮN HẠN (CHUẨN CHECK GIẢNG ĐƯỜNG) ===
    ws1 = wb.active
    ws1.title = "01_Ma_Tran_GV_Ngan_Han"
    ws1.views.sheetView[0].showGridLines = False
    ws1.merge_cells("A1:M1")
    ws1["A1"] = "MA TRẬN LỊCH GIẢNG DẠY HỆ NGẮN HẠN THEO THỨ — THÁNG 12/2026 (CHUẨN CHECK GIẢNG ĐƯỜNG)"
    ws1["A1"].font = Font(name="Calibri", size=13, bold=True, color="BC2228")
    ws1.row_dimensions[1].height = 28

    ws1.merge_cells("A2:M2")
    ws1["A2"] = "Màu sắc: Xanh dương = GV chính | Vàng cam = Mentor hỗ trợ ([MT]) | Đỏ nhạt = Dạy song song PTIT hoặc Thiếu GV cần gán"
    ws1["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")
    ws1.row_dimensions[2].height = 20

    h1 = ["Giảng viên / Mentor", "Vai trò", *DAYS, "Buổi T12", "Giờ T12", "Tuần 14-20/12", "Ghi chú tải"]
    w1 = [24, 15, 24, 24, 24, 24, 24, 22, 20, 10, 10, 13, 20]
    ws1.append(h1)
    ws1.row_dimensions[3].height = 28
    for c_idx, w in enumerate(w1, 1):
        cell = ws1.cell(row=3, column=c_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        ws1.column_dimensions[get_column_letter(c_idx)].width = w

    ordered_teachers = sorted(teacher_stats.values(), key=lambda x: (-x["sessions_m"], x["name"]))
    for r_i, st in enumerate(ordered_teachers, 4):
        gv = st["name"]
        role_txt = " + ".join(sorted(st["roles"]))
        note_load = "Dạy song song PTIT" if gv in PTIT_DUAL else ("Cần gán GV gấp" if "Chưa gán" in gv else ("Tải cao (>=15b)" if st["sessions_m"] >= 15 else "Ổn định"))
        row_vals = [gv, role_txt]
        max_lines = 1
        for d in DAYS:
            slots_d = sorted(teacher_grid[gv].get(d, set()))
            max_lines = max(max_lines, len(slots_d))
            row_vals.append("\n".join(slots_d))
        row_vals.extend([st["sessions_m"], st["hours_m"], st["sessions_w"], note_load])
        ws1.append(row_vals)
        ws1.row_dimensions[r_i].height = max(28, max_lines * 16 + 10)

        for c_idx in range(1, 14):
            cell = ws1.cell(row=r_i, column=c_idx)
            cell.border = border
            cell.alignment = Alignment(horizontal="center" if c_idx in (2, 10, 11, 12) else "left", vertical="center", wrap_text=True)
            if c_idx == 1:
                cell.font = red_font if ("Chưa gán" in gv or gv in PTIT_DUAL) else bold_font
                cell.fill = warn_fill if ("Chưa gán" in gv or gv in PTIT_DUAL) else sub_fill
            elif 3 <= c_idx <= 9:
                txt = str(cell.value or "")
                if txt:
                    if "Chưa gán" in gv:
                        cell.fill = warn_fill
                        cell.font = red_font
                    elif txt.startswith("[MT]"):
                        cell.fill = mt_fill
                        cell.font = mt_font
                    else:
                        cell.fill = gv_fill
                        cell.font = gv_font
                else:
                    cell.font = body_font
            else:
                cell.font = bold_font if c_idx in (10, 13) else body_font
                if c_idx == 13 and ("song song" in note_load or "gán GV" in note_load):
                    cell.fill = warn_fill
                    cell.font = red_font

    # === SHEET 2: TIẾN ĐỘ CÁC LỚP HỆ NGẮN HẠN TRONG THÁNG 12/2026 ===
    ws2 = wb.create_sheet("02_Tien_Do_Lop_T12")
    ws2.views.sheetView[0].showGridLines = False
    ws2.merge_cells("A1:M1")
    ws2["A1"] = f"TIẾN ĐỘ ĐÀO TẠO CÁC LỚP HỆ NGẮN HẠN — THÁNG 12/2026 (TÍNH ĐẾN NGÀY {TODAY_ISO})"
    ws2["A1"].font = Font(name="Calibri", size=13, bold=True, color="BC2228")
    ws2.row_dimensions[1].height = 28

    h2 = [
        "STT", "Mã lớp", "Nhóm lớp", "GV chính", "Mentor hỗ trợ",
        "Module trong T12", "Tiến độ T12 (Đầu → Cuối)", "Đã học (≤16/12)",
        "Còn lại T12", "Tổng buổi T12", "% Hoàn thành T12", "Lịch cố định (Thứ - Ca)", "Trạng thái lớp",
    ]
    w2 = [6, 22, 16, 24, 20, 18, 22, 13, 12, 13, 14, 28, 22]
    ws2.append(h2)
    ws2.row_dimensions[2].height = 28
    for c_idx, w in enumerate(w2, 1):
        cell = ws2.cell(row=2, column=c_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        ws2.column_dimensions[get_column_letter(c_idx)].width = w

    class_summary_rows = []
    for cls, sess_list in sorted(class_sessions.items()):
        sess_sorted = sorted(sess_list, key=lambda x: (x["date"], x["slot"]))
        gvs_all = sorted({g for s in sess_sorted for g in s["gvs"]})
        mts_all = sorted({m for s in sess_sorted for m in s["mentors"]})
        mods = sorted({s["module"] for s in sess_sorted if s["module"]})
        grps = sorted({s["group"] for s in sess_sorted if s["group"]})
        progs = [s["progress"] for s in sess_sorted if s["progress"]]
        prog_span = f"{progs[0]} → {progs[-1]}" if len(progs) >= 2 else (progs[0] if progs else "—")
        done_cnt = sum(1 for s in sess_sorted if s["isDone"])
        tot_cnt = len(sess_sorted)
        rem_cnt = tot_cnt - done_cnt
        pct_done = round(done_cnt / max(tot_cnt, 1) * 100, 1)
        sched_set = sorted({f"{s['dow']} ({s['slot']})" for s in sess_sorted if s["dow"]})

        # Xác định trạng thái lớp
        first_dt = sess_sorted[0]["date"]
        last_prog = (progs[-1] if progs else "").lower()
        has_missing_gv = not gvs_all
        if has_missing_gv:
            status = "Thiếu GV chính (cần gán)"
        elif any(k in last_prog for k in ("thi", "bảo vệ", "final", "ojt", "cuối")):
            status = "Sắp thi / Bảo vệ cuối kỳ"
        elif first_dt >= "2026-12-10" and any("01" in p for p in progs[:2]):
            status = "Khai giảng mới T12"
        elif rem_cnt == 0:
            status = "Hoàn thành lịch T12"
        else:
            status = "Đang học đúng tiến độ"

        class_summary_rows.append(
            {
                "cls": cls, "grp": ", ".join(grps) or "—", "gv": ", ".join(gvs_all) or "(Chưa gán GV)",
                "mt": ", ".join(mts_all) or "—", "mods": ", ".join(mods) or "—", "prog_span": prog_span,
                "done": done_cnt, "rem": rem_cnt, "tot": tot_cnt, "pct": pct_done,
                "sched": " · ".join(sched_set[:4]), "status": status,
            }
        )

    class_summary_rows.sort(key=lambda x: (0 if "Thiếu GV" in x["status"] else (1 if "Sắp thi" in x["status"] else 2), -x["tot"], x["cls"]))
    for i, cr in enumerate(class_summary_rows, 1):
        r_i = i + 2
        ws2.append([
            i, cr["cls"], cr["grp"], cr["gv"], cr["mt"], cr["mods"], cr["prog_span"],
            cr["done"], cr["rem"], cr["tot"], f"{cr['pct']:.1f}%", cr["sched"], cr["status"],
        ])
        ws2.row_dimensions[r_i].height = 24
        for c_idx in range(1, 14):
            cell = ws2.cell(row=r_i, column=c_idx)
            cell.border = border
            cell.alignment = Alignment(horizontal="center" if c_idx in (1, 8, 9, 10, 11) else "left", vertical="center", wrap_text=True)
            cell.font = bold_font if c_idx in (2, 11) else body_font
            if "Thiếu GV" in cr["status"]:
                cell.fill = warn_fill
                if c_idx in (4, 13):
                    cell.font = red_font
            elif "Sắp thi" in cr["status"] and c_idx == 13:
                cell.fill = mt_fill
                cell.font = mt_font
            elif "Hoàn thành" in cr["status"] and c_idx == 13:
                cell.fill = ok_fill
                cell.font = green_font
            elif i % 2 == 0:
                cell.fill = sub_fill

    # === SHEET 3: CHI TIẾT TỪNG BUỔI THÁNG 12 ===
    ws3 = wb.create_sheet("03_Chi_Tiet_Buoi_T12")
    ws3.views.sheetView[0].showGridLines = False
    h3 = ["Ngày", "Thứ", "Ca học", "Mã lớp", "Module", "Tiến độ", "GV chính", "Mentor hỗ trợ", "Giảng đường", "Trạng thái (≤16/12)"]
    w3 = [12, 9, 16, 22, 14, 14, 24, 20, 22, 16]
    ws3.append(h3)
    ws3.row_dimensions[1].height = 26
    for c_idx, w in enumerate(w3, 1):
        cell = ws3.cell(row=1, column=c_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
        ws3.column_dimensions[get_column_letter(c_idx)].width = w

    for i, s in enumerate(sorted(dec_sessions, key=lambda x: (x["date"], x["slot"], x["className"])), 2):
        ws3.append([
            s["date"], s["dow"], s["slot"], s["className"], s["module"], s["progress"],
            ", ".join(s["gvs"]) or "(Chưa gán GV)", ", ".join(s["mentors"]) or "—", s["room"],
            "Đã diễn ra" if s["isDone"] else "Sắp diễn ra",
        ])
        for c_idx in range(1, 11):
            cell = ws3.cell(row=i, column=c_idx)
            cell.border = border
            cell.font = body_font
            cell.alignment = Alignment(horizontal="center" if c_idx in (1, 2, 3, 10) else "left", vertical="center")

    wb.save(OUT_XLSX)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(f"OK EXCEL: {OUT_XLSX}")
    print(f"TỔNG QUAN T12: {len(class_summary_rows)} lớp đang có lịch | {len(dec_sessions)} buổi tổng (Đã học <=16/12: {sum(1 for s in dec_sessions if s['isDone'])} | Còn lại: {sum(1 for s in dec_sessions if not s['isDone'])})")
    print("\n--- TIẾN ĐỘ CÁC LỚP NGẮN HẠN THÁNG 12 ---")
    for cr in class_summary_rows:
        print(f"{cr['cls']}\t{cr['gv']}\t{cr['mods']}\t{cr['prog_span']}\t{cr['done']}/{cr['tot']} ({cr['pct']}%)\t{cr['status']}")
    print("\n--- MA TRẬN TẦN SUẤT GV NGẮN HẠN (TOP 15) ---")
    for st in ordered_teachers[:15]:
        gv = st["name"]
        d_cnt = [str(len(teacher_grid[gv].get(d, set()))) if teacher_grid[gv].get(d) else "—" for d in DAYS]
        print(f"{gv}\t{'+'.join(sorted(st['roles']))}\t" + "\t".join(d_cnt) + f"\t{st['sessions_m']}b ({st['hours_m']}h)")
    return OUT_XLSX


if __name__ == "__main__":
    build_shortterm_matrix_and_progress()
