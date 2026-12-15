# -*- coding: utf-8 -*-
"""Rà soát tình trạng 391 sinh viên trong Phan_Loai_SV_Jaxtina_18_11.xlsx
đối chiếu với:
1. Hệ thống LMS AI (qua lms_find_students + data/crm/students_360.json)
2. File Quản lý học viên Rikkei Education_Student_Quản lý học viên.xlsx (và Tiếng Anh_Jaxtina_Quản lý sinh viên.xlsx)

Bôi vàng (highlight yellow) các dòng cần lưu ý / lệch trạng thái / không đang theo học (bảo lưu, nghỉ học, bỏ học, đình chỉ...)
và xuất ra cả C:/Users/DELL/Downloads/Phan_Loai_SV_Jaxtina_18_11.xlsx lẫn output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/04_Tieng_Anh_Va_TKB/Phan_Loai_SV_Jaxtina_18_11.xlsx.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pmo.config import ROOT
from pmo.connectors.lms import call_tool

DL_DIR = Path(r"C:\Users\DELL\Downloads")
JAXTINA_PATH = DL_DIR / "Phan_Loai_SV_Jaxtina_18_11.xlsx"
RIKKEI_STUDENT_PATH = DL_DIR / "Quản lý học viên Rikkei Education_Student_Quản lý học viên.xlsx"
JAXTINA_MGR_PATH = DL_DIR / "Tiếng Anh_Jaxtina_Quản lý sinh viên.xlsx"
OUT_PROJECT_PATH = ROOT / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx" / "04_Tieng_Anh_Va_TKB" / "Phan_Loai_SV_Jaxtina_18_11.xlsx"


def norm_name(s: str | None) -> str:
    if not s:
        return ""
    txt = str(s).strip()
    txt = txt.replace("đ", "d").replace("Đ", "D")
    txt = unicodedata.normalize("NFD", txt)
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn")
    txt = re.sub(r"[^a-zA-Z0-9\s]", " ", txt)
    return re.sub(r"\s+", " ", txt).strip().lower()


def base_person_name(s: str | None) -> str:
    """Bỏ hậu tố số như 'Nguyễn Tuấn Hưng 3' -> 'nguyen tuan hung'."""
    n = norm_name(s)
    return re.sub(r"\s+\d+$", "", n).strip()


def norm_campus(c: str | None) -> str:
    txt = norm_name(c)
    if "hcm" in txt or "ho chi minh" in txt or "sai gon" in txt:
        return "HCM"
    if "ha noi" in txt or "hn" in txt or "ngoc truc" in txt:
        return "HN"
    return ""


def map_old_lv_code(val: Any, campus: str) -> str:
    """Chuyển '2.3' + 'Hà Nội' -> 'HN-ENG-LV2.3'."""
    if val is None:
        return ""
    s = str(val).strip().replace(",", ".")
    if re.match(r"^[1234]\.\d$", s):
        prefix = "HCM" if campus == "HCM" else "HN"
        return f"{prefix}-ENG-LV{s}"
    return ""


def load_rikkei_student_file() -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    print("1. Đang đọc file Quản lý học viên Rikkei Education...")
    wb = openpyxl.load_workbook(RIKKEI_STUDENT_PATH, data_only=True)
    ws = wb["Student"]
    max_col = ws.max_column
    max_row = ws.max_row
    headers = [str(ws.cell(1, c).value or "").strip() for c in range(1, max_col + 1)]
    h_idx = {h: i for i, h in enumerate(headers) if h}

    def g(row_vals: tuple, col_name: str) -> Any:
        idx = h_idx.get(col_name)
        return row_vals[idx] if idx is not None and idx < len(row_vals) else None

    by_exact: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_base: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in ws.iter_rows(min_row=2, max_row=max_row, max_col=max_col, values_only=True):
        full_name = str(g(row, "Họ và tên học viên") or "").strip()
        ten_key = str(g(row, "Tên") or "").strip()
        if not full_name and not ten_key:
            continue
        cur_cls = str(g(row, "Mã lớp hiện tại") or g(row, "Lớp học hiện tại") or "").strip()
        old_cls = str(g(row, "Lớp cũ đã từng học") or "").strip()
        eng_cls = str(g(row, "Mã lớp ngoại ngữ hiện tại") or "").strip()
        khoa = str(g(row, "Khóa (Theo mã lớp học)") or g(row, "Khóa (Theo MSSV)") or "").strip()
        st_hv = str(g(row, "Tình trạng học viên") or "").strip()
        st_th = str(g(row, "Tình trạng theo học") or "").strip()
        st_nh = str(g(row, "Tình trạng nhập học") or "").strip()
        st_lop = str(g(row, "Tình trạng của lớp") or "").strip()
        campus_raw = str(g(row, "Cơ sở đào tạo") or "").strip()
        code = str(g(row, "Mã học viên/ sinh viên") or "").strip()
        note = str(g(row, "Ghi chú ( chuyển lớp...)") or "").strip()

        # Ưu tiên bản ghi PTIT / K24 / K25 / K26 / ENG
        joined_cls = f"{cur_cls} {old_cls} {eng_cls} {khoa} {code}".upper()
        is_ptit = any(k in joined_cls for k in ("KS24", "K24", "KS25", "K25", "KS26", "K26", "PTIT", "ENG-LV", "DTCN", "DTQT", "K3", "K2", "K4"))

        rec = {
            "tenKey": ten_key,
            "fullName": full_name,
            "studentCode": code,
            "currentClass": cur_cls,
            "oldClass": old_cls,
            "engClass": eng_cls,
            "cohort": khoa,
            "statusHV": st_hv,
            "statusTheoHoc": st_th,
            "statusNhapHoc": st_nh,
            "statusLop": st_lop,
            "campus": norm_campus(campus_raw or cur_cls or eng_cls),
            "campusRaw": campus_raw,
            "note": note,
            "isPtit": is_ptit,
        }
        by_exact[norm_name(full_name)].append(rec)
        by_base[base_person_name(full_name)].append(rec)
        # Nếu cột Tên có dạng "Nguyễn Tuấn Hưng 3-xxxx-..."
        first_part = ten_key.split("-")[0].strip()
        if first_part and norm_name(first_part) != norm_name(full_name):
            by_exact[norm_name(first_part)].append(rec)
    wb.close()

    # Đọc bổ sung Tiếng Anh_Jaxtina_Quản lý sinh viên.xlsx nếu có
    if JAXTINA_MGR_PATH.exists():
        wb_j = openpyxl.load_workbook(JAXTINA_MGR_PATH, data_only=True)
        ws_j = wb_j.active
        j_max_col = ws_j.max_column
        j_headers = [str(ws_j.cell(1, c).value or "").strip() for c in range(1, j_max_col + 1)]
        jh = {h: i for i, h in enumerate(j_headers) if h}
        for row in ws_j.iter_rows(min_row=2, max_row=ws_j.max_row, max_col=j_max_col, values_only=True):
            fn = str(row[jh["Họ và tên học viên"]] or "").strip() if "Họ và tên học viên" in jh else ""
            if not fn:
                continue
            eng_c = str(row[jh["Mã lớp ngoại ngữ hiện tại"]] or "").strip() if "Mã lớp ngoại ngữ hiện tại" in jh else ""
            st_j = str(row[jh["Tình trạng học viên"]] or "").strip() if "Tình trạng học viên" in jh else ""
            camp_j = str(row[jh["Cơ sở đào tạo"]] or "").strip() if "Cơ sở đào tạo" in jh else ""
            note_j = str(row[jh["Ghi chú tình trạng"]] or "").strip() if "Ghi chú tình trạng" in jh else ""
            rec_j = {
                "tenKey": str(row[jh.get("Tên", 0)] or "").strip(),
                "fullName": fn,
                "studentCode": "",
                "currentClass": eng_c,
                "oldClass": "",
                "engClass": eng_c,
                "cohort": str(row[jh.get("Khóa (Theo MSSV)", 0)] or "").strip(),
                "statusHV": st_j,
                "statusTheoHoc": "",
                "statusNhapHoc": "",
                "statusLop": "",
                "campus": norm_campus(camp_j or eng_c),
                "campusRaw": camp_j,
                "note": note_j,
                "isPtit": True,
                "fromJaxtinaSubFile": True,
            }
            by_exact[norm_name(fn)].append(rec_j)
            by_base[base_person_name(fn)].append(rec_j)
        wb_j.close()

    return by_exact, by_base


def query_lms_for_names(unique_names: list[str]) -> dict[str, list[dict[str, Any]]]:
    print(f"2. Đang đối chiếu dữ liệu LMS AI & CSDL Đào tạo cho {len(unique_names)} sinh viên...")
    results: dict[str, list[dict[str, Any]]] = {}

    crm_path = ROOT / "data" / "crm" / "students_360.json"
    crm_by_base: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if crm_path.exists():
        crm_data = json.loads(crm_path.read_text(encoding="utf-8"))
        for st in crm_data.get("students", []):
            crm_by_base[base_person_name(st.get("fullName"))].append(st)

    for raw_name in unique_names:
        b_target = base_person_name(raw_name)
        matched: list[dict[str, Any]] = []
        for cst in crm_by_base.get(b_target, []):
            matched.append({
                "id": cst.get("studentId"),
                "fullName": cst.get("fullName"),
                "studentCode": cst.get("studentCode"),
                "status": cst.get("status"),
                "className": cst.get("mainClass"),
                "classHistory": [h.get("classCode", "") for h in (cst.get("classHistory") or [])],
                "campus": cst.get("campus"),
            })
        if not matched:
            clean_q = re.sub(r"\s+\d+$", "", raw_name.strip())
            try:
                res = call_tool("lms_find_students", {"name": clean_q})
                items = res.get("items", []) if isinstance(res, dict) else []
                matched = [it for it in items if base_person_name(it.get("fullName")) == b_target]
            except Exception:
                matched = []
        results[raw_name] = matched
    return results


def pick_best_lms_match(candidates: list[dict[str, Any]], raw_name: str, campus: str, old_lv_cls: str) -> dict[str, Any] | None:
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    exact_n = norm_name(raw_name)
    scored: list[tuple[int, dict[str, Any]]] = []
    for c in candidates:
        sc = 0
        cn = norm_name(c.get("fullName"))
        c_cls = str(c.get("className") or "").upper()
        c_hist = " ".join(c.get("classHistory") or []).upper()
        if cn == exact_n:
            sc += 50
        if old_lv_cls and (old_lv_cls.upper() in c_cls or old_lv_cls.upper() in c_hist):
            sc += 60
        if campus and (c_cls.startswith(campus) or c.get("campus") == campus):
            sc += 25
        if any(k in c_cls for k in ("KS25", "K25", "ENG-LV", "KS24", "K24")):
            sc += 15
        scored.append((sc, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def pick_best_rikkei_match(
    by_exact: dict[str, list[dict[str, Any]]],
    by_base: dict[str, list[dict[str, Any]]],
    raw_name: str,
    campus: str,
    old_lv_cls: str,
    lms_code: str,
) -> dict[str, Any] | None:
    cands = list(by_exact.get(norm_name(raw_name), []))
    for b_rec in by_base.get(base_person_name(raw_name), []):
        if b_rec not in cands:
            cands.append(b_rec)
    if not cands:
        return None
    scored: list[tuple[int, dict[str, Any]]] = []
    for r in cands:
        sc = 0
        if lms_code and r.get("studentCode") and r["studentCode"].upper() == lms_code.upper():
            sc += 100
        if norm_name(r.get("fullName")) == norm_name(raw_name) or norm_name(r.get("tenKey", "").split("-")[0]) == norm_name(raw_name):
            sc += 40
        if old_lv_cls and old_lv_cls.upper() in f"{r.get('engClass','')} {r.get('currentClass','')} {r.get('oldClass','')}".upper():
            sc += 50
        if r.get("isPtit"):
            sc += 30
        if campus and r.get("campus") == campus:
            sc += 20
        if r.get("fromJaxtinaSubFile"):
            sc += 15
        scored.append((sc, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def normalize_status_group(st_text: str) -> str:
    u = norm_name(st_text)
    if not u or u == "-":
        return "CHUA_RO"
    if any(k in u for k in ("dinh chi", "thoi hoc", "bo hoc", "huy", "nghi luon")):
        return "NGHI_BO_DINH_CHI"
    if any(k in u for k in ("bao luu", "nghi hoc co thoi han", "tam dung", "nghi dai han", "chuyen hoc lai khoa sau")):
        return "BAO_LUU_NGHI_CO_THOI_HAN"
    if any(k in u for k in ("chuyen nganh", "chuyen lop")):
        return "CHUYEN_NGANH_LOP"
    if any(k in u for k in ("dang hoc", "dang theo hoc", "quay lai hoc", "thi sat hach", "da nhap hoc")):
        return "DANG_HOC"
    return "KHAC"


def main() -> None:
    by_exact, by_base = load_rikkei_student_file()
    wb = openpyxl.load_workbook(JAXTINA_PATH)
    data_sheets = [s for s in wb.sheetnames if s not in ("Tong_Hop", "5_DS_Boi_Vang_Can_Xu_Ly")]

    unique_names_set: set[str] = set()
    for sname in data_sheets:
        ws = wb[sname]
        for r in range(2, ws.max_row + 1):
            nm = ws.cell(r, 4).value
            if nm:
                unique_names_set.add(str(nm).strip())

    lms_map = query_lms_for_names(sorted(unique_names_set))

    # Styles
    yellow_fill = PatternFill("solid", fgColor="FFF2CC")
    yellow_strong_fill = PatternFill("solid", fgColor="FFE699")
    green_fill = PatternFill("solid", fgColor="E2EFDA")
    header_audit_fill = PatternFill("solid", fgColor="1F4E79")
    white_bold = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    font_normal = Font(name="Segoe UI", size=10, color="000000")
    font_warn = Font(name="Segoe UI", size=10, bold=True, color="9C0006")
    font_ok = Font(name="Segoe UI", size=10, bold=True, color="276A3C")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    stats = Counter()
    flagged_cases: list[dict[str, Any]] = []

    for sname in data_sheets:
        ws = wb[sname]
        # Thêm 5 cột đối soát từ cột 12 (L) đến cột 16 (P)
        audit_headers = [
            (12, "Mã SV (LMS / QLĐT)", 16),
            (13, "Tình Trạng Trên LMS AI", 24),
            (14, "Lớp Hiện Tại Trên LMS AI", 24),
            (15, "Tình Trạng File Quản Lý Học Viên", 28),
            (16, "Kết Luận Rà Soát & Lý Do Bôi Vàng", 48),
        ]
        for col_idx, h_title, col_w in audit_headers:
            cell = ws.cell(1, col_idx, h_title)
            cell.font = white_bold
            cell.fill = header_audit_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = thin_border
            ws.column_dimensions[get_column_letter(col_idx)].width = col_w

        for r in range(2, ws.max_row + 1):
            raw_name = str(ws.cell(r, 4).value or "").strip()
            if not raw_name:
                continue
            stats["total"] += 1
            campus_str = str(ws.cell(r, 2).value or "").strip()
            campus = norm_campus(campus_str)
            new_lv = str(ws.cell(r, 3).value or "").strip()
            jax_status = str(ws.cell(r, 5).value or "").strip()
            jax_reason = str(ws.cell(r, 6).value or "").strip()
            old_lv_raw = ws.cell(r, 7).value
            old_lv_cls = map_old_lv_code(old_lv_raw, campus)

            lms_match = pick_best_lms_match(lms_map.get(raw_name, []), raw_name, campus, old_lv_cls)
            lms_code = (lms_match.get("studentCode") or "") if lms_match else ""
            lms_status = (lms_match.get("status") or "Không tìm thấy trên LMS") if lms_match else "Không tìm thấy trên LMS"
            lms_class = (lms_match.get("className") or "—") if lms_match else "—"

            rk_match = pick_best_rikkei_match(by_exact, by_base, raw_name, campus, old_lv_cls, lms_code)
            if rk_match:
                rk_st_parts = [p for p in (rk_match.get("statusHV"), rk_match.get("statusTheoHoc")) if p]
                rk_status = " | ".join(dict.fromkeys(rk_st_parts)) or "Đang theo học"
                rk_cls = rk_match.get("engClass") or rk_match.get("currentClass") or ""
                if rk_cls:
                    rk_status = f"{rk_status} ({rk_cls})"
                if not lms_code and rk_match.get("studentCode"):
                    lms_code = rk_match["studentCode"]
            else:
                rk_status = "Không tìm thấy trong file QLHV"

            # Phân tích đối soát & xác định trường hợp cần bôi vàng
            g_jax = normalize_status_group(jax_status)
            g_lms = normalize_status_group(lms_status if lms_match else "")
            g_rk = normalize_status_group(rk_match.get("statusHV", "") + " " + rk_match.get("statusTheoHoc", "") if rk_match else "")

            reasons_highlight: list[str] = []
            if g_jax != "DANG_HOC":
                reasons_highlight.append(f"File Jaxtina ghi: {jax_status}")
            if lms_match and g_lms != "DANG_HOC":
                reasons_highlight.append(f"LMS AI ghi: {lms_status} (Lớp: {lms_class})")
            elif not lms_match:
                reasons_highlight.append("Chưa khớp hồ sơ trên LMS AI")
            if rk_match and g_rk not in ("DANG_HOC", "CHUA_RO"):
                reasons_highlight.append(f"File QLHV ghi: {rk_match.get('statusHV') or rk_match.get('statusTheoHoc')}")
            elif not rk_match:
                reasons_highlight.append("Chưa khớp hồ sơ trong File QLHV")

            if lms_match and rk_match and g_lms != g_rk and g_rk != "CHUA_RO":
                reasons_highlight.append(f"Lệch trạng thái giữa LMS ({lms_status}) và File QLHV ({rk_match.get('statusHV')})")
            elif (lms_match and g_jax != g_lms) or (rk_match and g_rk != "CHUA_RO" and g_jax != g_rk):
                reasons_highlight.append("Lệch trạng thái so với File xếp lớp Jaxtina")

            if sname == "4_Can_Xac_Nhan_CC":
                reasons_highlight.append("Cần xác nhận chứng chỉ / miễn học Tiếng Anh")

            should_highlight = len(reasons_highlight) > 0
            if should_highlight:
                stats["highlighted"] += 1
                if g_lms != "DANG_HOC" and lms_match:
                    stats["lms_not_studying"] += 1
                if g_rk not in ("DANG_HOC", "CHUA_RO") and rk_match:
                    stats["rk_not_studying"] += 1
                if g_jax != "DANG_HOC":
                    stats["jax_not_studying"] += 1
                conclusion = "⚠️ CẦN RÀ SOÁT: " + " ; ".join(dict.fromkeys(reasons_highlight))
                flagged_cases.append({
                    "sheet": sname,
                    "row": r,
                    "campus": campus_str,
                    "newLevel": new_lv,
                    "fullName": raw_name,
                    "studentCode": lms_code,
                    "jaxStatus": jax_status,
                    "lmsStatus": lms_status,
                    "lmsClass": lms_class,
                    "rkStatus": rk_status,
                    "conclusion": conclusion,
                })
            else:
                stats["clean_active"] += 1
                conclusion = "✓ Đang theo học đồng nhất (LMS AI & File QLHV)"

            # Ghi vào 5 cột mới
            vals = [lms_code or "—", lms_status, lms_class, rk_status, conclusion]
            for idx_offset, val in enumerate(vals):
                c_cell = ws.cell(r, 12 + idx_offset, val)
                c_cell.border = thin_border
                c_cell.font = font_warn if should_highlight and idx_offset == 4 else (font_ok if not should_highlight and idx_offset == 4 else font_normal)
                c_cell.alignment = Alignment(horizontal="center" if idx_offset in (0, 1, 2) else "left", vertical="center", wrap_text=True)

            # Bôi vàng toàn bộ dòng (cột 1..16) nếu thuộc diện cần lưu ý / lệch trạng thái / bảo lưu / nghỉ học
            if should_highlight:
                for c_i in range(1, 17):
                    cell = ws.cell(r, c_i)
                    cell.fill = yellow_strong_fill if c_i in (4, 5, 13, 15, 16) else yellow_fill
                    if c_i in (4, 5, 13, 15, 16):
                        cell.font = font_warn
            else:
                ws.cell(r, 16).fill = green_fill

    # Tạo thêm sheet 5_DS_Boi_Vang_Can_Xu_Ly tổng hợp riêng toàn bộ các trường hợp bôi vàng để tiện lọc
    if "5_DS_Boi_Vang_Can_Xu_Ly" in wb.sheetnames:
        del wb["5_DS_Boi_Vang_Can_Xu_Ly"]
    ws_flag = wb.create_sheet("5_DS_Boi_Vang_Can_Xu_Ly")
    ws_flag.views.sheetView[0].showGridLines = True
    f_headers = [
        ("STT", 6),
        ("Sheet Gốc", 22),
        ("Cơ Sở", 12),
        ("Lớp / Level Mới", 18),
        ("Mã SV", 15),
        ("Họ và Tên", 25),
        ("Tình Trạng File Jaxtina", 22),
        ("Tình Trạng LMS AI", 22),
        ("Lớp Hiện Tại LMS AI", 22),
        ("Tình Trạng File QLHV Rikkei", 28),
        ("Kết Luận Rà Soát & Lý Do Bôi Vàng", 52),
    ]
    ws_flag.row_dimensions[1].height = 26
    for c_i, (h_text, w) in enumerate(f_headers, start=1):
        c = ws_flag.cell(1, c_i, h_text)
        c.font = white_bold
        c.fill = header_audit_fill
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = thin_border
        ws_flag.column_dimensions[get_column_letter(c_i)].width = w

    for idx, fc in enumerate(flagged_cases, start=1):
        rn = idx + 1
        ws_flag.row_dimensions[rn].height = 24
        row_v = [
            idx,
            fc["sheet"],
            fc["campus"],
            fc["newLevel"],
            fc["studentCode"] or "—",
            fc["fullName"],
            fc["jaxStatus"],
            fc["lmsStatus"],
            fc["lmsClass"],
            fc["rkStatus"],
            fc["conclusion"],
        ]
        for c_i, v in enumerate(row_v, start=1):
            c = ws_flag.cell(rn, c_i, v)
            c.fill = yellow_strong_fill if c_i in (6, 7, 8, 10, 11) else yellow_fill
            c.font = font_warn if c_i in (6, 11) else font_normal
            c.border = thin_border
            c.alignment = Alignment(horizontal="center" if c_i in (1, 3, 5, 7, 8) else "left", vertical="center", wrap_text=True)

    # Lưu ra cả file trong Downloads và file chuẩn trong dự án
    OUT_PROJECT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_PROJECT_PATH)
    try:
        wb.save(JAXTINA_PATH)
        print(f"✓ Đã cập nhật trực tiếp file gốc: {JAXTINA_PATH}")
    except PermissionError:
        alt_dl = DL_DIR / "Phan_Loai_SV_Jaxtina_18_11_Da_Ra_Soat_Boi_Vang.xlsx"
        wb.save(alt_dl)
        print(f"⚠️ File gốc đang mở trong Excel, đã lưu bản cập nhật tại: {alt_dl}")
    print(f"✓ Đã lưu bản chuẩn dự án tại: {OUT_PROJECT_PATH}")
    print("=== THỐNG KÊ KẾT QUẢ RÀ SOÁT JAXTINA ===")
    print(json.dumps(dict(stats), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
