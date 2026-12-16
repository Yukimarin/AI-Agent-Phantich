"""Xây dựng Bảng Ma trận Lịch dạy Giảng viên PTIT (Chuẩn form Check Giảng đường: GV × Ca × Thứ 2–Thứ 7).

Đọc dữ liệu đã quét live tuần 14–20/12/2026 từ `Thong_Ke_Lich_Day_GV_NganHan_Va_PTIT_T12_2026.xlsx`
(gồm cả ca tối Hệ Ngắn hạn của các thầy dạy song song 2 hệ để thấy đúng tải thực tế!).
Đầu ra: `projects/02_qldt_ops/outputs/Bang_Ma_Tran_Lich_Day_GV_PTIT_Tuan_14_20_T12_2026.xlsx`
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pmo.config import ROOT

SRC_XLSX = ROOT / "projects" / "02_qldt_ops" / "outputs" / "Thong_Ke_Lich_Day_GV_NganHan_Va_PTIT_T12_2026.xlsx"
OUT_XLSX = ROOT / "projects" / "02_qldt_ops" / "outputs" / "Bang_Ma_Tran_Lich_Day_GV_PTIT_Tuan_14_20_T12_2026.xlsx"

DAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"]
SLOTS = [
    ("Sáng 1", "07:00 – 10:00"),
    ("Sáng 2", "10:10 – 12:10"),
    ("Chiều 1", "13:00 – 15:00"),
    ("Chiều 2", "15:10 – 17:30"),
    ("Tối (NH)", "18:30 – 22:00"),
]


def _classify_slot(slot_str: str, system: str) -> str:
    if system == "Hệ Ngắn hạn":
        return "Tối (NH)"
    m = re.search(r"(\d{1,2}):(\d{2})", str(slot_str or ""))
    if not m:
        return "Sáng 1"
    mins = int(m.group(1)) * 60 + int(m.group(2))
    if mins < 9 * 60 + 45:
        return "Sáng 1"
    if mins < 12 * 60 + 30:
        return "Sáng 2"
    if mins < 14 * 60 + 45:
        return "Chiều 1"
    if mins < 18 * 60:
        return "Chiều 2"
    return "Tối (NH)"


def build_matrix() -> Path:
    wb_src = openpyxl.load_workbook(SRC_XLSX, data_only=True)
    ws_w = wb_src["04_Chi_Tiet_Tuan_14_20_T12"]
    rows = list(ws_w.iter_rows(values_only=True))
    # Columns: Ngày(0), Thứ(1), Ca học(2), Hệ(3), Lớp(4), Môn(5), GV(6), Vai trò(7), Phòng(8), Số giờ(9)

    ptit_teachers_active: set[str] = set()
    for r in rows[1:]:
        if r[3] == "Hệ PTIT" and r[6]:
            ptit_teachers_active.add(str(r[6]).strip())

    # Gom lịch cho đúng các thầy PTIT đang dạy (gồm cả buổi tối Hệ Ngắn hạn nếu có)
    grid: dict[str, dict[tuple[str, str], list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    stats: dict[str, dict[str, Any]] = {}

    for t in ptit_teachers_active:
        stats[t] = {
            "name": t,
            "ptit_sessions": 0,
            "ptit_hours": 0.0,
            "nh_sessions": 0,
            "nh_hours": 0.0,
            "ptit_classes": set(),
            "nh_classes": set(),
            "days": set(),
            "campus": set(),
        }

    for r in rows[1:]:
        gv = str(r[6] or "").strip()
        if gv not in ptit_teachers_active:
            continue
        dow = str(r[1] or "").strip()
        slot_raw = str(r[2] or "").strip()
        sys_lbl = str(r[3] or "").strip()
        cls = str(r[4] or "").strip()
        course = str(r[5] or "").strip()
        room = str(r[8] or "").strip()
        hrs = float(r[9] or 0.0)
        band = _classify_slot(slot_raw, sys_lbl)

        grid[gv][(band, dow)].append(
            {"system": sys_lbl, "class": cls, "course": course, "slot": slot_raw, "room": room, "hours": hrs}
        )
        st = stats[gv]
        st["days"].add(dow)
        if cls.startswith("HCM"):
            st["campus"].add("HCM")
        elif cls.startswith("HN"):
            st["campus"].add("HN")
        if sys_lbl == "Hệ PTIT":
            st["ptit_sessions"] += 1
            st["ptit_hours"] = round(st["ptit_hours"] + hrs, 2)
            st["ptit_classes"].add(cls)
        else:
            st["nh_sessions"] += 1
            st["nh_hours"] = round(st["nh_hours"] + hrs, 2)
            st["nh_classes"].add(cls)

    ordered_teachers = sorted(
        stats.values(),
        key=lambda x: (-(x["ptit_sessions"] + x["nh_sessions"]), -x["ptit_hours"], x["name"]),
    )

    wb = openpyxl.Workbook()
    thin = Side(style="thin", color="CBD5E1")
    med_top = Side(style="medium", color="64748B")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    border_top = Border(left=thin, right=thin, top=med_top, bottom=thin)

    hdr_fill = PatternFill("solid", fgColor="BC2228")
    ptit_fill = PatternFill("solid", fgColor="DBEAFE")
    nh_fill = PatternFill("solid", fgColor="FEF3C7")
    dual_fill = PatternFill("solid", fgColor="FEE2E2")
    slot_fill = PatternFill("solid", fgColor="F8FAFC")
    name_fill = PatternFill("solid", fgColor="F1F5F9")

    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=10.5, bold=True, color="0F172A")
    body_font = Font(name="Calibri", size=9.5, color="0F172A")
    ptit_font = Font(name="Calibri", size=9.5, bold=True, color="1E3A8A")
    nh_font = Font(name="Calibri", size=9.5, bold=True, color="92400E")
    muted_font = Font(name="Calibri", size=9, color="94A3B8")

    # === SHEET 1: MA TRẬN LỊCH DẠY CHUẨN CHECK GIẢNG ĐƯỜNG ===
    ws1 = wb.active
    ws1.title = "01_Ma_Tran_GV_PTIT"
    ws1.views.sheetView[0].showGridLines = False

    ws1.merge_cells("A1:K1")
    ws1["A1"] = "MA TRẬN LỊCH DẠY GIẢNG VIÊN PTIT ĐANG HOẠT ĐỘNG — TUẦN 14/12 – 20/12/2026 (CHUẨN CHECK GIẢNG ĐƯỜNG)"
    ws1["A1"].font = Font(name="Calibri", size=13, bold=True, color="BC2228")
    ws1["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[1].height = 28

    ws1.merge_cells("A2:K2")
    ws1["A2"] = "Ghi chú màu: Xanh dương = Ca dạy PTIT (Sáng/Chiều) | Vàng cam = Dạy thêm Hệ Ngắn hạn (Tối) | Trống = Slot rảnh"
    ws1["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")
    ws1.row_dimensions[2].height = 20

    headers1 = ["Giảng viên PTIT", "Ca học", "Khung giờ", *DAYS, "Tổng tuần", "Mức tải"]
    widths1 = [24, 11, 14, 22, 22, 22, 22, 22, 22, 15, 16]
    ws1.append(headers1)
    ws1.row_dimensions[3].height = 28
    for c_idx, w in enumerate(widths1, 1):
        cell = ws1.cell(row=3, column=c_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        ws1.column_dimensions[get_column_letter(c_idx)].width = w

    cur_row = 4
    for st in ordered_teachers:
        gv = st["name"]
        tot_s = st["ptit_sessions"] + st["nh_sessions"]
        tot_h = round(st["ptit_hours"] + st["nh_hours"], 1)
        load_lbl = "Rất cao (2 hệ)" if (st["nh_sessions"] > 0 and tot_s >= 12) else ("Rất cao" if tot_s >= 14 else ("Cao" if tot_s >= 10 else "Vừa phải"))
        # Chỉ hiển thị dòng Tối (NH) nếu GV có dạy Ngắn hạn, để bảng cực gọn!
        active_slots = SLOTS if st["nh_sessions"] > 0 else SLOTS[:4]
        start_r = cur_row

        for s_idx, (band, time_lbl) in enumerate(active_slots):
            row_vals = [gv if s_idx == 0 else "", band, time_lbl]
            for d in DAYS:
                items = grid[gv].get((band, d), [])
                if items:
                    lines = []
                    for it in items:
                        prefix = "[NH] " if it["system"] == "Hệ Ngắn hạn" else ""
                        rm = f" · {it['room']}" if it["room"] else ""
                        lines.append(f"{prefix}{it['class']}\n({it['slot']}{rm})")
                    row_vals.append("\n".join(lines))
                else:
                    row_vals.append("")
            row_vals.append(f"{tot_s} buổi\n({tot_h:.1f}h)" if s_idx == 0 else "")
            row_vals.append(load_lbl if s_idx == 0 else "")
            ws1.append(row_vals)
            ws1.row_dimensions[cur_row].height = 30

            bdr = border_top if s_idx == 0 else border
            for c_idx in range(1, 12):
                cell = ws1.cell(row=cur_row, column=c_idx)
                cell.border = bdr
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                if c_idx == 1:
                    cell.fill = name_fill
                    cell.font = bold_font
                    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
                elif c_idx in (2, 3):
                    cell.fill = slot_fill
                    cell.font = body_font
                elif 4 <= c_idx <= 9:
                    val_txt = str(cell.value or "")
                    if val_txt.startswith("[NH]"):
                        cell.fill = nh_fill
                        cell.font = nh_font
                    elif val_txt:
                        cell.fill = ptit_fill
                        cell.font = ptit_font
                    else:
                        cell.font = muted_font
                else:
                    cell.fill = dual_fill if "Rất cao" in load_lbl else slot_fill
                    cell.font = bold_font
            cur_row += 1

        end_r = cur_row - 1
        if end_r > start_r:
            ws1.merge_cells(start_row=start_r, start_column=1, end_row=end_r, end_column=1)
            ws1.merge_cells(start_row=start_r, start_column=10, end_row=end_r, end_column=10)
            ws1.merge_cells(start_row=start_r, start_column=11, end_row=end_r, end_column=11)

    # === SHEET 2: TỔNG HỢP TẦN SUẤT & SLOT TRỐNG ===
    ws2 = wb.create_sheet("02_Tan_Suat_Day_PTIT")
    ws2.views.sheetView[0].showGridLines = False
    headers2 = [
        "STT", "Giảng viên PTIT", "Cơ sở", "Lớp PTIT đang dạy",
        "Buổi PTIT / tuần", "Giờ PTIT / tuần", "Buổi Ngắn hạn / tuần",
        "Tổng buổi / tuần", "Tổng giờ / tuần", "Số ngày lên lớp", "Các buổi trống (Sáng/Chiều T2–T6)",
    ]
    widths2 = [6, 24, 9, 34, 15, 14, 17, 15, 14, 14, 38]
    ws2.append(headers2)
    ws2.row_dimensions[1].height = 28
    for c_idx, w in enumerate(widths2, 1):
        cell = ws2.cell(row=1, column=c_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        ws2.column_dimensions[get_column_letter(c_idx)].width = w

    for i, st in enumerate(ordered_teachers, 1):
        gv = st["name"]
        free_blocks = []
        for d in DAYS[:5]:
            has_am = bool(grid[gv].get(("Sáng 1", d)) or grid[gv].get(("Sáng 2", d)))
            has_pm = bool(grid[gv].get(("Chiều 1", d)) or grid[gv].get(("Chiều 2", d)))
            if not has_am and not has_pm:
                free_blocks.append(f"{d} (Cả ngày)")
            elif not has_am:
                free_blocks.append(f"Sáng {d}")
            elif not has_pm:
                free_blocks.append(f"Chiều {d}")
        tot_s = st["ptit_sessions"] + st["nh_sessions"]
        tot_h = round(st["ptit_hours"] + st["nh_hours"], 1)
        ws2.append([
            i, gv, "/".join(sorted(st["campus"])) or "—", ", ".join(sorted(st["ptit_classes"])),
            st["ptit_sessions"], st["ptit_hours"], st["nh_sessions"],
            tot_s, tot_h, f"{len(st['days'])}/6 ngày", ", ".join(free_blocks) or "Kín Sáng–Chiều T2–T6",
        ])
        for c_idx in range(1, 12):
            cell = ws2.cell(row=i + 1, column=c_idx)
            cell.border = border
            cell.font = bold_font if c_idx in (2, 8) else body_font
            cell.alignment = Alignment(horizontal="center" if c_idx in (1, 3, 5, 6, 7, 8, 9, 10) else "left", vertical="center", wrap_text=True)
            if tot_s >= 14:
                cell.fill = dual_fill
            elif i % 2 == 0:
                cell.fill = slot_fill

    wb.save(OUT_XLSX)

    # In bảng tóm tắt ra stdout
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(f"OK MATRIX: {OUT_XLSX} ({len(ordered_teachers)} GV PTIT đang dạy tuần 14-20/12)")
    for st in ordered_teachers:
        gv = st["name"]
        day_str = []
        for d in DAYS:
            cnt_p = sum(len(grid[gv].get((b, d), [])) for b in ("Sáng 1", "Sáng 2", "Chiều 1", "Chiều 2"))
            cnt_n = len(grid[gv].get(("Tối (NH)", d), []))
            if cnt_p or cnt_n:
                tag = f"{cnt_p}P" + (f"+{cnt_n}N" if cnt_n else "")
            else:
                tag = "—"
            day_str.append(tag)
        tot_s = st["ptit_sessions"] + st["nh_sessions"]
        tot_h = round(st["ptit_hours"] + st["nh_hours"], 1)
        print(f"{gv}\t{'/'.join(sorted(st['campus']))}\t" + "\t".join(day_str) + f"\t{tot_s}b ({tot_h}h)")
    return OUT_XLSX


if __name__ == "__main__":
    build_matrix()
