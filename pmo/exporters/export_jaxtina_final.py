"""XUẤT FILE EXCEL CHÍNH THỨC GỬI ĐỐI TÁC JAXTINA — CHUẨN THEO HỆ THỐNG LMS (12 LỚP · 325 SV).

Bao gồm:
1. Sheet `01_Bang_Giang_Duong_LMS`: Bảng tổng hợp 12 lớp & Lưới giảng đường theo đúng TKB trên LMS
   (kèm hyperlink mở từng sheet lớp).
2. 12 Sheet chi tiết từng lớp (đúng tên Mã lớp LMS `*-Jaxtina`), mỗi sinh viên có đủ:
   - Mã SV (LMS), Mã SV (PTIT), Họ và tên, Lớp chuyên ngành
   - SĐT Sinh viên, Email Sinh viên, SĐT Phụ huynh (không có để trống)
   - Điểm Tiếng Anh đầu vào / Mã lớp cũ & Điểm học phần cũ theo file Jaxtina gửi trước đó
   - Hình thức học (`Trực tiếp` / `Online`) & Ghi chú vận hành:
     a) Note rõ sinh viên chuyển lớp (từ lớp nào sang)
     b) Note rõ sinh viên HCM KS25 đang học lại cùng KS26 ở Quận 9 sẽ học Online
     c) Note rõ 4 sinh viên TP.HCM học Online ghép Zoom lớp HN-K25-ENG-LV1.7-Jaxtina
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from pmo.config import OUTPUT_DIR, ROOT

OUT_XLSX = (
    OUTPUT_DIR
    / "02_Thong_Ke_Dot_Xuat_Theo_Task"
    / "Excel_Xlsx"
    / "01_Tieng_Anh_Jaxtina"
    / "Danh_Sach_Va_Lich_Hoc_12_Lop_Jaxtina_Chuan_LMS_T12_2026.xlsx"
)
AUDIT_JSON = ROOT / "data" / "processed" / "jaxtina_lms_audit.json"
MASTER_XLSX = ROOT / "data" / "inputs" / "Quan_ly_hoc_vien_Rikkei_Education.xlsx"
JAX_SCORE_XLSX = OUTPUT_DIR / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx" / "04_Tieng_Anh_Va_TKB" / "Phan_Loai_SV_Jaxtina_18_11.xlsx"
OLD_JAX_EXCEL = OUTPUT_DIR / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx" / "01_Tieng_Anh_Jaxtina" / "Phuong_An_Xep_Lop_Jaxtina_HCM_Truoc_16h30_T12_2026.xlsx"


def _norm(s: Any) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or "").strip().lower()))


def _clean_phone(val: Any) -> str:
    s = str(val or "").strip()
    if not s or s.lower() in ("none", "nan", "null", "-"):
        return ""
    if re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]
    digits = re.sub(r"[^\d+]", "", s)
    if re.fullmatch(r"\d{9}", digits) and not digits.startswith("0"):
        digits = "0" + digits
    return digits or s


def _load_jaxtina_placement_scores() -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """Đọc điểm Tiếng Anh đầu vào / mã lớp cũ / điểm học phần cũ / lý do xếp lớp từ file Jaxtina trước đó."""
    by_code: dict[str, dict[str, str]] = {}
    by_name: dict[str, dict[str, str]] = {}
    if not JAX_SCORE_XLSX.exists():
        return by_code, by_name

    wb = openpyxl.load_workbook(JAX_SCORE_XLSX, read_only=True, data_only=True)
    for sn in wb.sheetnames:
        if sn == "Tong_Hop":
            continue
        ws = wb[sn]
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) < 2:
            continue
        hdrs = [str(x or "").strip() for x in rows[0]]
        idx = {h: i for i, h in enumerate(hdrs)}

        def _g(r, *keys) -> str:
            for k in keys:
                for h, i in idx.items():
                    if k in h.lower():
                        v = r[i] if i < len(r) else None
                        s = str(v).strip() if v is not None else ""
                        if s and s not in ("-", "None", "nan"):
                            return s
            return ""

        for r in rows[1:]:
            name = _g(r, "họ và tên")
            if not name:
                continue
            code = _g(r, "mã sv").upper()
            old_lv_toeic = _g(r, "mã lớp cũ", "toeic", "sát hạch")
            gk = _g(r, "điểm gk")
            ck = _g(r, "điểm ck")
            hp = _g(r, "điểm học phần")
            reason = _g(r, "lý do xếp lớp")

            # Format sạch điểm đầu vào & kết quả cũ
            score_parts = []
            if old_lv_toeic:
                # Nếu là số >= 100 (điểm TOEIC/test đầu vào) thì ghi rõ điểm, còn dạng 1.2/2.3 là lớp cũ
                if re.fullmatch(r"\d{3,4}(\.\d+)?", old_lv_toeic):
                    score_parts.append(f"Điểm test: {old_lv_toeic}")
                else:
                    score_parts.append(f"Lớp cũ/KQ: {old_lv_toeic}")
            if hp:
                score_parts.append(f"ĐHP cũ: {hp}")
            elif ck:
                score_parts.append(f"CK cũ: {ck}")

            info = {
                "placement": " · ".join(score_parts) if score_parts else (old_lv_toeic or ""),
                "detailScore": f"GK: {gk or '-'} | CK: {ck or '-'} | ĐHP: {hp or '-'}" if (gk or ck or hp) else "",
                "reason": reason,
            }
            if code and code not in by_code:
                by_code[code] = info
            nm = _norm(name)
            if nm and nm not in by_name:
                by_name[nm] = info
    wb.close()
    return by_code, by_name


def _load_contacts_and_major_class() -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """Gom SĐT, Email, SĐT phụ huynh, Lớp chuyên ngành, Mã SV PTIT từ Excel cũ + students_360 + Master Excel."""
    by_code: dict[str, dict[str, str]] = {}
    by_name: dict[str, dict[str, str]] = {}

    def _upsert(code: str, name: str, data: dict[str, str], overwrite_empty_only: bool = True) -> None:
        for store, key in ((by_code, code.upper()), (by_name, _norm(name))):
            if not key:
                continue
            if key not in store:
                store[key] = dict(data)
            else:
                cur = store[key]
                for k, v in data.items():
                    if v and (not cur.get(k) or not overwrite_empty_only):
                        cur[k] = v

    # 1. File Excel Jaxtina cũ (có sẵn SĐT, Email, Lớp chuyên ngành, Mã PTIT, và phân biệt 4 SV HCM Zoom)
    if OLD_JAX_EXCEL.exists():
        wb = openpyxl.load_workbook(OLD_JAX_EXCEL, data_only=True)
        for sn in wb.sheetnames:
            if not (sn.startswith("HN - LEVEL") or sn.startswith("HCM - LEVEL")):
                continue
            ws = wb[sn]
            is_hcm_zoom = sn == "HCM - LEVEL 1 - Lớp 1"
            for r in ws.iter_rows(min_row=11, values_only=True):
                if not r or not isinstance(r[0], (int, float)):
                    continue
                code = str(r[2] or "").strip().upper()
                name = str(r[3] or "").strip()
                if not name:
                    continue
                _upsert(
                    code, name,
                    {
                        "ptitCode": code,
                        "phone": _clean_phone(r[4]),
                        "email": str(r[5] or "").strip(),
                        "majorClass": str(r[6] or "").strip(),
                        "parentPhone": "",
                        "hcmZoom": "1" if is_hcm_zoom else "",
                    },
                )
        wb.close()

    # 2. students_360.json
    p360 = ROOT / "data" / "crm" / "students_360.json"
    if p360.exists():
        raw = json.loads(p360.read_text(encoding="utf-8"))
        for s in (raw if isinstance(raw, list) else raw.get("students", [])):
            code = str(s.get("studentCode") or s.get("uid") or "").strip().upper()
            name = str(s.get("fullName") or "").strip()
            _upsert(
                code, name,
                {
                    "ptitCode": code if not code.startswith(("RK26", "RE26")) else "",
                    "phone": _clean_phone(s.get("phone")),
                    "email": str(s.get("email") or "").strip(),
                    "majorClass": str(s.get("mainClass") or "").strip(),
                    "parentPhone": "",
                    "hcmZoom": "",
                },
            )

    # 3. File Master Excel (đặc biệt để lấy SĐT phụ huynh!)
    if MASTER_XLSX.exists():
        wb = openpyxl.load_workbook(MASTER_XLSX, read_only=True, data_only=True)
        ws = wb["Student"]
        ws.reset_dimensions()
        rows = list(ws.iter_rows(values_only=True))
        hdrs = [str(h).strip() if h is not None else "" for h in rows[0]]
        idx = {h: i for i, h in enumerate(hdrs)}
        p_col = next((h for h in hdrs if "phụ huynh" in unicodedata.normalize("NFC", h).lower()), None)

        def _g(r, k: str) -> Any:
            i = idx.get(k, -1)
            return r[i] if 0 <= i < len(r) else None

        for r in rows[1:]:
            code = str(_g(r, "Mã học viên/ sinh viên") or "").strip().upper()
            name = str(_g(r, "Họ và tên học viên") or "").strip()
            if not name:
                continue
            _upsert(
                code, name,
                {
                    "ptitCode": code if not code.startswith(("RK26", "RE26")) else "",
                    "phone": _clean_phone(_g(r, "SĐT học viên")),
                    "email": str(_g(r, "Email học viên") or "").strip(),
                    "parentPhone": _clean_phone(_g(r, p_col)) if p_col else "",
                    "majorClass": str(_g(r, "Mã lớp hiện tại") or "").strip(),
                    "hcmZoom": "",
                },
            )
        wb.close()

    return by_code, by_name


def _find_hcm_k25_retaking_k26_q9(lms_classes: dict[str, Any]) -> dict[str, str]:
    """Trả về dict[norm_name -> lớp KS26 tại Quận 9] cho các SV HCM KS25 đang học lại cùng KS26."""
    hcm_names = set()
    for lname, li in lms_classes.items():
        if lname.startswith("HCM-") or lname == "HN-K25-ENG-LV1.7-Jaxtina":
            for s in li["students"]:
                hcm_names.add(_norm(s["name"]))

    raw_dir = ROOT / "data" / "warehouse" / "2026-W50" / "raw" / "lms"
    sm = json.loads((ROOT / "data" / "warehouse" / "2026-W50" / "student_metrics.json").read_text(encoding="utf-8"))
    hcm_k26_cids = {
        r["courseClassId"]: r["className"]
        for r in sm
        if r["className"].startswith("HCM-") and ("KS26" in r["className"] or "K26" in r["className"])
    }
    retake_map: dict[str, str] = {}
    for fp in raw_dir.glob("*.json"):
        if fp.name.startswith("registry_"):
            continue
        d = json.loads(fp.read_text(encoding="utf-8"))
        cid = (d.get("courseClass") or {}).get("courseClassId")
        if cid not in hcm_k26_cids:
            continue
        k26_cls = hcm_k26_cids[cid]
        for s in d.get("students") or []:
            nm = _norm(s.get("fullName", ""))
            if nm in hcm_names:
                retake_map[nm] = k26_cls
    return retake_map


def _find_transferred_students(audit: dict[str, Any]) -> dict[str, str]:
    """Trả về dict[norm_name -> 'Chuyển lớp từ <lớp cũ> sang <lớp mới>'] dựa trên đối soát Excel cũ vs LMS."""
    def excel_to_lms(excel_code: str) -> str:
        m = re.match(r"RIKKEI-(HN|HCM)-(ENG-LV\d+\.\d+)", excel_code.strip())
        return f"{m.group(1)}-K25-{m.group(2)}-Jaxtina" if m else ""

    ex_cls_by_name: dict[str, str] = {}
    for _, info in audit["excel"].items():
        target = excel_to_lms(info["excelCode"])
        for s in info["students"]:
            ex_cls_by_name[_norm(s["name"])] = target

    moved: dict[str, str] = {}
    for lname, li in audit["lms"].items():
        for s in li["students"]:
            nm = _norm(s["name"])
            old_cls = ex_cls_by_name.get(nm)
            if old_cls and old_cls != lname:
                # Loại trừ trùng tên 2 người khác nhau ở HCM (Nguyễn Thành Phúc Nguyên có 2 SV)
                if nm == _norm("Nguyễn Thành Phúc Nguyên"):
                    continue
                moved[nm] = f"Chuyển lớp từ {old_cls} sang {lname}"
    return moved


def export_jaxtina_final() -> Path:
    audit = json.loads(AUDIT_JSON.read_text(encoding="utf-8"))
    lms_classes = audit["lms"]

    score_by_code, score_by_name = _load_jaxtina_placement_scores()
    contact_by_code, contact_by_name = _load_contacts_and_major_class()
    retake_q9 = _find_hcm_k25_retaking_k26_q9(lms_classes)
    moved_map = _find_transferred_students(audit)

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "01_Bang_Giang_Duong_LMS"

    font_title = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    font_sub = Font(name="Calibri", size=10.5, italic=True, color="334155")
    font_sec = Font(name="Calibri", size=11.5, bold=True, color="BC2228")
    font_hdr = Font(name="Calibri", size=10.5, bold=True, color="FFFFFF")
    font_body = Font(name="Calibri", size=10.5, color="0F172A")
    font_bold = Font(name="Calibri", size=10.5, bold=True, color="0F172A")
    font_link = Font(name="Calibri", size=10.5, bold=True, color="1D4ED8", underline="single")
    font_online = Font(name="Calibri", size=10.5, bold=True, color="B45309")
    font_moved = Font(name="Calibri", size=10.5, bold=True, color="BC2228")

    fill_brand = PatternFill("solid", fgColor="BC2228")
    fill_hdr = PatternFill("solid", fgColor="1E293B")
    fill_subhdr = PatternFill("solid", fgColor="334155")
    fill_zebra = PatternFill("solid", fgColor="F8FAFC")
    fill_online = PatternFill("solid", fgColor="FEF3C7")
    fill_moved = PatternFill("solid", fgColor="FEE2E2")
    fill_total = PatternFill("solid", fgColor="FEF2F2")
    fill_jax = PatternFill("solid", fgColor="EA580C")      # Cam đậm = Lớp Tiếng Anh Jaxtina (giống file mẫu)
    fill_cm = PatternFill("solid", fgColor="E2E8F0")       # Xám nhạt = Lớp Chuyên ngành / Tiếng Nhật hiện hữu
    fill_empty = PatternFill("solid", fgColor="FFFFFF")    # Trắng = Trống
    fill_lock = PatternFill("solid", fgColor="F1F5F9")     # Khóa sau 16:30 HCM
    font_jax = Font(name="Calibri", size=9.5, bold=True, color="FFFFFF")
    font_cm = Font(name="Calibri", size=9.5, color="334155")
    font_empty = Font(name="Calibri", size=9.5, italic=True, color="94A3B8")

    thin = Side(border_style="thin", color="CBD5E1")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    al_c = Alignment(horizontal="center", vertical="center", wrap_text=True)
    al_l = Alignment(horizontal="left", vertical="center", wrap_text=True)
    al_r = Alignment(horizontal="right", vertical="center")

    # === SHEET 1: 01_Bang_Giang_Duong_LMS (PHẦN 1: MA TRẬN GIẢNG ĐƯỜNG 23 CỘT GIỐNG FILE MẪU) ===
    ws1.merge_cells("A1:W1")
    ws1["A1"] = "BẢNG PHÂN BỔ GIẢNG ĐƯỜNG TỔNG THỂ — CHUYÊN NGÀNH + TIẾNG NHẬT + 12 LỚP TIẾNG ANH JAXTINA (CHUẨN TKB LMS)"
    ws1["A1"].font = font_title; ws1["A1"].fill = fill_brand; ws1["A1"].alignment = al_c
    ws1.row_dimensions[1].height = 30

    ws1.merge_cells("A2:W2")
    ws1["A2"] = f"Màu Cam đậm = 12 Lớp Tiếng Anh Jaxtina (chuẩn TKB LMS khai giảng 14–16/12/2026)  |  Màu Xám nhạt = Lớp Chuyên ngành / Tiếng Nhật hiện hữu  |  TP.HCM kết thúc trước 16:30  |  Cập nhật: {datetime.now().strftime('%d/%m/%Y')}"
    ws1["A2"].font = font_sub; ws1["A2"].alignment = al_l
    ws1.row_dimensions[2].height = 20

    # Header 2 tầng (Row 4-5): A..C merged dọc; D..W = 5 ngày x 4 ca
    for ci, lbl in [(1, "Chi nhánh"), (2, "Giảng đường"), (3, "Sức chứa")]:
        col_l = get_column_letter(ci)
        ws1.merge_cells(f"{col_l}4:{col_l}5")
        c = ws1.cell(row=4, column=ci, value=lbl)
        c.font = font_hdr; c.fill = fill_hdr; c.alignment = al_c; c.border = bdr
        ws1.cell(row=5, column=ci).fill = fill_hdr; ws1.cell(row=5, column=ci).border = bdr

    days_lbl = ["THỨ 2", "THỨ 3", "THỨ 4", "THỨ 5", "THỨ 6"]
    slot_lbls = [
        "Ca Sáng 1\n(07:00-10:00)",
        "Ca Trưa\n(10:05-12:35)",
        "Ca Chiều 1\n(12:20-16:00)",
        "Ca Chiều 2 / Tối\n(14:30-18:25)",
    ]
    for di, dlbl in enumerate(days_lbl):
        c_start = 4 + di * 4
        c_end = c_start + 3
        ws1.merge_cells(f"{get_column_letter(c_start)}4:{get_column_letter(c_end)}4")
        hc = ws1.cell(row=4, column=c_start, value=dlbl)
        hc.font = font_hdr; hc.fill = fill_brand if di % 2 == 0 else fill_hdr; hc.alignment = al_c
        for ci in range(c_start, c_end + 1):
            ws1.cell(row=4, column=ci).border = bdr
            ws1.cell(row=4, column=ci).fill = fill_brand if di % 2 == 0 else fill_hdr
            sc = ws1.cell(row=5, column=ci, value=slot_lbls[ci - c_start])
            sc.font = Font(name="Calibri", size=9, bold=True, color="FFFFFF")
            sc.fill = fill_subhdr; sc.alignment = al_c; sc.border = bdr
    ws1.row_dimensions[4].height = 22
    ws1.row_dimensions[5].height = 28

    # Ma trận nền các phòng học (Chuyên ngành & Tiếng Nhật hiện hữu theo Lịch chuẩn + ô trống)
    # Mỗi dòng: (Chi nhánh, Giảng đường, Sức chứa, 20 ô T2..T6 x 4 ca)
    E = "— Trống —"
    LOCK = "⛔ Khóa sau 16:30"
    room_rows: list[list[Any]] = [
        ["HN - HPC", "Hợp tác", 46,
         "CM K25-QTKD1", E, "CM K25-QTKD2", E,
         "CM K25-QTKD1", E, "CM K25-QTKD2", E,
         "CM K25-QTKD1", E, "CM K25-QTKD2", E,
         "CM K25-QTKD1", E, "CM K25-QTKD2", E,
         "CM K25-QTKD1", E, "CM K25-QTKD2", E],
        ["HN - HPC", "Thích ứng", 44,
         "CM K25-CNTT1", "CM K25-CNTT2", "CM K25-CNTT5", "HN-JPN-N4.4",
         "CM K25-CNTT1", "CM K25-CNTT2", "CM K25-CNTT5", "HN-JPN-N4.4",
         "CM K25-CNTT1", "CM K25-CNTT5", "CM K25-CNTT2", E,
         "CM K25-CNTT1", "CM K25-CNTT5", "CM K25-CNTT2", "HN-JPN-N4.4",
         "CM K25-CNTT2", "CM K25-CNTT1", "CM K25-CNTT5", E],
        ["HN - HPC", "Thực tiễn", 42,
         "CM K25-CNTT3", "CM K25-CNTT4", E, "HN-JPN-N4.5",
         "CM K25-CNTT3", "CM K25-CNTT4", E, "HN-JPN-N4.5",
         "CM K25-CNTT3", E, "CM K25-CNTT4", E,
         E, "CM K25-CNTT3", "CM K25-CNTT4", "HN-JPN-N4.5",
         E, "CM K25-CNTT3", "CM K25-CNTT4", E],
        ["HN - HPC", "Sáng tạo", 36,
         E, E, E, E,
         E, E, E, E,
         E, E, E, E,
         E, E, E, E,
         E, E, E, E],
        ["HN - The Pride", "GĐ 1", 46,
         "CM K24-CNTT1\n(07:00-11:10)", E, "CM K24-CNTT3\n(12:10-16:20)", E,
         "CM K24-CNTT1\n(07:00-11:10)", E, "CM K24-CNTT3\n(12:10-16:20)", E,
         "CM K24-CNTT1\n(07:00-11:10)", E, "CM K24-CNTT3\n(12:10-16:20)", E,
         "CM K24-CNTT1\n(07:00-11:10)", E, "CM K24-CNTT3\n(12:10-16:20)", E,
         "CM K24-CNTT1\n(07:00-11:10)", E, "CM K24-CNTT3\n(12:10-16:20)", E],
        ["HN - The Pride", "GĐ 2", 48,
         "CM K24-CNTT2\n(07:00-11:10)", E, "CM K24-CNTT4\n(12:10-16:20)", E,
         "CM K24-CNTT2\n(07:00-11:10)", E, "CM K24-CNTT4\n(12:10-16:20)", E,
         "CM K24-CNTT2\n(07:00-11:10)", E, "CM K24-CNTT4\n(12:10-16:20)", E,
         "CM K24-CNTT2\n(07:00-11:10)", E, "CM K24-CNTT4\n(12:10-16:20)", E,
         "CM K24-CNTT2\n(07:00-11:10)", E, "CM K24-CNTT4\n(12:10-16:20)", E],
        ["HN - The Pride", "GĐ 3", 49,
         E, E, "JPN-Talent 1\n(13:00-15:00)", E,
         E, E, E, E,
         E, E, "JPN-Talent 1\n(13:00-15:00)", E,
         E, E, E, E,
         E, E, "JPN-Talent 1\n(13:00-15:00)", E],
        ["HCM - Quận 1", "C104", 60,
         "CM K25-CNTT6", "CM K25-CNTT5\n(10:10-12:10)", "HCM-JPN-N4.1\n(13:00-15:00)", LOCK,
         "CM K25-CNTT6", "CM K25-CNTT5\n(10:10-12:10)", "HCM-JPN-N4.1\n(13:00-15:00)", LOCK,
         "CM K25-CNTT6", "CM K25-CNTT5\n(10:10-12:10)", E, E,
         "CM K25-CNTT6", "CM K25-CNTT5\n(10:10-12:10)", "HCM-JPN-N4.1\n(13:00-15:00)", LOCK,
         "CM K25-CNTT6", "CM K25-CNTT5\n(10:10-12:10)", E, E],
        ["HCM - Quận 1", "C105", 60,
         "CM K25-CNTT7", E, "CM K24-CNTT1\n(12:10-16:10)", LOCK,
         "CM K25-CNTT7", E, "CM K24-CNTT1\n(12:10-16:10)", LOCK,
         "CM K25-CNTT7", E, "CM K24-CNTT1\n(12:10-16:10)", LOCK,
         "CM K25-CNTT7", E, "CM K24-CNTT1\n(12:10-16:10)", LOCK,
         "CM K25-CNTT7", E, "CM K24-CNTT1\n(12:10-16:10)", LOCK],
    ]

    # Map phòng LMS -> chỉ số dòng trong room_rows
    def _match_room_row(room_name: str, campus: str) -> int | None:
        rm_u = f"{room_name} {campus}".upper()
        for ri, row in enumerate(room_rows):
            if row[1].upper() in rm_u or (row[1] == "GĐ 3" and "03" in rm_u):
                return ri
        return None

    def _slot_idx(start_time: str) -> int:
        # 0: Sáng (<10:00), 1: Trưa (10:00-12:15), 2: Chiều 1 (12:16-14:25), 3: Chiều 2 / Tối (>=14:26)
        hh, mm = [int(x) for x in start_time.split(":")[:2]]
        mins = hh * 60 + mm
        if mins < 10 * 60:
            return 0
        if mins <= 12 * 60 + 15:
            return 1
        if mins <= 14 * 60 + 25:
            return 2
        return 3

    dow_to_idx = {"T2": 0, "T3": 1, "T4": 2, "T5": 3, "T6": 4}

    # Sắp xếp HN trước (8 lớp), HCM sau (4 lớp)
    ordered_classes = sorted(lms_classes.keys(), key=lambda x: (0 if x.startswith("HN-") else 1, x))

    # Đổ 12 lớp Jaxtina từ TKB LMS thực tế vào đúng ô trong room_rows
    for lname in ordered_classes:
        li = lms_classes[lname]
        teacher = ", ".join(str(c.get("teacher") or "") for c in li["courses"])
        n_sv = len(li["students"])
        for s in li["timetable"]:
            if not isinstance(s, dict) or not s.get("date"):
                continue
            dow = str(s.get("dayOfWeek") or "")
            if dow not in dow_to_idx:
                continue
            ri = _match_room_row(str(s.get("room") or ""), str(s.get("campus") or ""))
            if ri is None:
                continue
            si_slot = _slot_idx(str(s.get("startTime") or "08:00"))
            col_pos = 3 + dow_to_idx[dow] * 4 + si_slot
            t_range = f"{s.get('startTime','')}-{s.get('endTime','')}"
            room_rows[ri][col_pos] = f"[JAXTINA] {lname}\n({n_sv} SV · {t_range} · {teacher})"

    # Ghi 9 dòng phòng học vào Sheet 1 (rows 6..14)
    for r_i, rdata in enumerate(room_rows):
        rn = 6 + r_i
        for ci, val in enumerate(rdata, 1):
            cell = ws1.cell(row=rn, column=ci, value=val)
            cell.border = bdr
            if ci <= 3:
                cell.font = font_bold if ci <= 2 else font_body
                cell.alignment = al_c if ci == 3 else al_l
                cell.fill = fill_zebra if r_i % 2 == 1 else fill_empty
            else:
                sval = str(val)
                if sval.startswith("[JAXTINA]"):
                    cell.font = font_jax; cell.fill = fill_jax; cell.alignment = al_c
                elif sval == E:
                    cell.font = font_empty; cell.fill = fill_empty; cell.alignment = al_c
                elif sval.startswith("⛔"):
                    cell.font = Font(name="Calibri", size=9, italic=True, color="94A3B8"); cell.fill = fill_lock; cell.alignment = al_c
                else:
                    cell.font = font_cm; cell.fill = fill_cm; cell.alignment = al_c
        ws1.row_dimensions[rn].height = 42

    # === PHẦN 2 TRÊN SHEET 1: BẢNG TỔNG HỢP 12 LỚP (CÓ HYPERLINK MỞ TỪNG SHEET LỚP) ===
    sum_title_row = 6 + len(room_rows) + 1
    ws1.merge_cells(f"A{sum_title_row}:K{sum_title_row}")
    ws1[f"A{sum_title_row}"] = "DANH MỤC 12 LỚP TIẾNG ANH JAXTINA CHUẨN LMS (BẤM VÀO MÃ LỚP ĐỂ MỞ SHEET DANH SÁCH SINH VIÊN)"
    ws1[f"A{sum_title_row}"].font = font_sec; ws1[f"A{sum_title_row}"].alignment = al_l
    ws1.row_dimensions[sum_title_row].height = 24

    sum_hdr_row = sum_title_row + 1
    h1 = [
        "STT", "Khu vực", "Mã lớp chính thức (LMS)", "Tên môn học", "Giáo viên",
        "Ngày khai giảng", "Lịch học (Thứ & Giờ)", "Phòng học & Cơ sở",
        "Sĩ số", "SV học Online", "Ghi chú vận hành lớp",
    ]
    for ci, h in enumerate(h1, 1):
        c = ws1.cell(row=sum_hdr_row, column=ci, value=h)
        c.font = font_hdr; c.fill = fill_hdr; c.alignment = al_c; c.border = bdr
    ws1.row_dimensions[sum_hdr_row].height = 26

    tot_students = tot_online = tot_pphone = tot_scores = tot_moved = 0

    cls_headers = [
        "STT", "Mã SV (LMS)", "Mã SV (PTIT)", "Họ và tên", "Lớp chuyên ngành",
        "SĐT Sinh viên", "Email Sinh viên", "SĐT Phụ huynh",
        "Điểm TA đầu vào / Lớp cũ (Jaxtina)", "Lý do xếp lớp (Jaxtina)",
        "Hình thức học", "Ghi chú vận hành (Chuyển lớp / Học Online)",
    ]
    cls_widths = [5, 14, 15, 24, 16, 15, 29, 15, 24, 24, 14, 44]

    for idx_c, lname in enumerate(ordered_classes, 1):
        li = lms_classes[lname]
        campus_area = "Hà Nội" if lname.startswith("HN-") else "TP.HCM"
        course_name = ", ".join(str(c.get("name") or c.get("code") or "") for c in li["courses"])
        teacher = ", ".join(str(c.get("teacher") or "") for c in li["courses"])

        # Trích xuất TKB từ LMS
        dates = []
        slots = []
        rooms_set = []
        for s in li["timetable"]:
            if not isinstance(s, dict) or not s.get("date"):
                continue
            dates.append(str(s["date"])[:10])
            dow = str(s.get("dayOfWeek") or "")
            t_range = f"{s.get('startTime','')} - {s.get('endTime','')}"
            rm = str(s.get("room") or "")
            cmp = str(s.get("campus") or "")
            slot_lbl = f"{dow} ({t_range})"
            if slot_lbl not in slots:
                slots.append(slot_lbl)
            rm_lbl = f"{rm} — {cmp}" if cmp else rm
            if rm_lbl and rm_lbl not in rooms_set:
                rooms_set.append(rm_lbl)

        kg_str = datetime.strptime(min(dates), "%Y-%m-%d").strftime("%d/%m/%Y") if dates else "—"
        sched_str = " & ".join(slots) if slots else "Chưa có lịch"
        room_str = " / ".join(rooms_set) if rooms_set else "—"

        # Tạo sheet riêng cho từng lớp (tên sheet = đúng Mã lớp LMS, <= 25 ký tự)
        sname = lname[:31]
        ws = wb.create_sheet(title=sname)

        ws.merge_cells("A1:L1")
        ws["A1"] = f"DANH SÁCH SINH VIÊN & LỊCH HỌC LỚP {lname} ({course_name})"
        ws["A1"].font = font_title; ws["A1"].fill = fill_brand; ws["A1"].alignment = al_c
        ws.row_dimensions[1].height = 28

        ws.merge_cells("A2:J2")
        ws["A2"] = f"Giáo viên: {teacher}  |  Khai giảng: {kg_str}  |  Lịch học LMS: {sched_str}  |  Phòng: {room_str}  |  Sĩ số: {len(li['students'])} SV"
        ws["A2"].font = font_bold; ws["A2"].alignment = al_l
        ws.merge_cells("K2:L2")
        ws["K2"] = "← Quay về Bảng Giảng đường"
        ws["K2"].hyperlink = "#'01_Bang_Giang_Duong_LMS'!A1"
        ws["K2"].font = font_link; ws["K2"].alignment = al_r
        ws.row_dimensions[2].height = 22

        for ci, h in enumerate(cls_headers, 1):
            c = ws.cell(row=4, column=ci, value=h)
            c.font = font_hdr; c.fill = fill_hdr; c.alignment = al_c; c.border = bdr
        ws.row_dimensions[4].height = 26

        sorted_sts = sorted(li["students"], key=lambda x: (x["name"].split()[-1].lower() if x["name"] else "", x["name"].lower()))
        cls_online = 0
        cls_moved = 0

        for si, st in enumerate(sorted_sts, 1):
            code = st["code"]
            name = st["name"]
            nm = _norm(name)

            c1 = contact_by_code.get(code) or {}
            c2 = contact_by_name.get(nm) or {}
            ptit_code = c1.get("ptitCode") or c2.get("ptitCode") or ("" if code.startswith(("RK26", "RE26")) else code)
            phone = c1.get("phone") or c2.get("phone") or ""
            email = c1.get("email") or c2.get("email") or ""
            pphone = c1.get("parentPhone") or c2.get("parentPhone") or ""
            major_cls = c1.get("majorClass") or c2.get("majorClass") or ""
            hcm_zoom = c1.get("hcmZoom") or c2.get("hcmZoom") or ""

            sinfo = score_by_code.get(ptit_code) or score_by_code.get(code) or score_by_name.get(nm) or {}
            placement = sinfo.get("placement", "")
            reason = sinfo.get("reason", "")
            if pphone:
                tot_pphone += 1
            if placement:
                tot_scores += 1

            notes = []
            is_online = False
            is_moved = False

            # (a) Chuyển lớp
            if nm in moved_map:
                notes.append(moved_map[nm])
                is_moved = True
                cls_moved += 1
                tot_moved += 1

            # (b) HCM KS25 đang học lại cùng KS26 ở Quận 9 -> học Online
            if nm in retake_q9 and lname.startswith("HCM-"):
                notes.append(f"Học Online (SV KS25 đang học lại cùng {retake_q9[nm]} tại Cơ sở Quận 9)")
                is_online = True
                cls_online += 1
                tot_online += 1
            # (c) 4 SV HCM ghép Zoom lớp HN-K25-ENG-LV1.7-Jaxtina
            elif lname == "HN-K25-ENG-LV1.7-Jaxtina" and (hcm_zoom == "1" or major_cls.upper().startswith("HCM")):
                notes.append("Học Online qua Zoom (SV cơ sở TP.HCM ghép cùng lớp Hà Nội)")
                is_online = True
                cls_online += 1
                tot_online += 1

            mode_lbl = "Online" if is_online else "Trực tiếp"
            note_txt = " · ".join(notes)

            rvals = [si, code, ptit_code, name, major_cls, phone, email, pphone, placement, reason, mode_lbl, note_txt]
            rn = 4 + si
            for ci, v in enumerate(rvals, 1):
                cell = ws.cell(row=rn, column=ci, value=v)
                cell.border = bdr
                cell.alignment = al_c if ci in (1, 2, 3, 5, 11) else al_l
                if ci in (2, 3, 6, 8):
                    cell.number_format = "@"
                if is_moved and ci in (11, 12):
                    cell.font = font_moved; cell.fill = fill_moved
                elif is_online and ci in (11, 12):
                    cell.font = font_online; cell.fill = fill_online
                else:
                    cell.font = font_body
                    if si % 2 == 0:
                        cell.fill = fill_zebra
            ws.row_dimensions[rn].height = 21

        ws.freeze_panes = "A5"
        ws.auto_filter.ref = f"A4:L{4 + len(sorted_sts)}"
        for ci, w in enumerate(cls_widths, 1):
            ws.column_dimensions[get_column_letter(ci)].width = w

        # Ghi dòng lớp vào Sheet 1
        cls_notes = []
        if cls_online:
            if lname == "HN-K25-ENG-LV1.7-Jaxtina":
                cls_notes.append(f"{cls_online} SV TP.HCM học Online qua Zoom")
            else:
                cls_notes.append(f"{cls_online} SV KS25 học lại cùng KS26 (Q9) → Học Online")
        if cls_moved:
            cls_notes.append(f"{cls_moved} SV chuyển lớp từ LV3.4")
        if not cls_notes:
            cls_notes.append("100% học trực tiếp tại giảng đường")

        sr = sum_hdr_row + idx_c
        svals = [idx_c, campus_area, lname, course_name, teacher, kg_str, sched_str, room_str, len(sorted_sts), cls_online, " · ".join(cls_notes)]
        for ci, v in enumerate(svals, 1):
            cell = ws1.cell(row=sr, column=ci, value=v)
            cell.border = bdr
            if idx_c % 2 == 0:
                cell.fill = fill_zebra
            if ci == 3:
                cell.hyperlink = f"#'{sname}'!A1"
                cell.font = font_link; cell.alignment = al_l
            elif ci in (1, 2, 5, 6):
                cell.font = font_body; cell.alignment = al_c
            elif ci in (9, 10):
                cell.font = font_bold if ci == 9 else (font_online if v else font_body)
                cell.alignment = al_r
                if ci == 10 and v:
                    cell.fill = fill_online
            else:
                cell.font = font_body; cell.alignment = al_l
        ws1.row_dimensions[sr].height = 24
        tot_students += len(sorted_sts)

    # Dòng Tổng cộng ở bảng danh mục 12 lớp
    tr = sum_hdr_row + len(ordered_classes) + 1
    for ci, v in enumerate(["", "TỔNG", "12 lớp chính thức (LMS)", "", "5 Giáo viên", "14–16/12/2026", "24 buổi / tuần", "5 giảng đường (HN & HCM)", tot_students, tot_online, f"{tot_online} SV học Online · {tot_moved} SV chuyển lớp"], 1):
        c = ws1.cell(row=tr, column=ci, value=v)
        c.font = font_bold; c.fill = fill_total; c.border = bdr
        c.alignment = al_r if ci in (9, 10) else (al_c if ci in (1, 2, 5, 6) else al_l)
    ws1.row_dimensions[tr].height = 25

    ws1.freeze_panes = "D6"
    # Độ rộng chuẩn 23 cột A..W (A..C: phòng, D..W: 20 ô ca học)
    ws1.column_dimensions["A"].width = 16
    ws1.column_dimensions["B"].width = 14
    ws1.column_dimensions["C"].width = 25
    for ci in range(4, 24):
        ws1.column_dimensions[get_column_letter(ci)].width = 20

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    final_path = OUT_XLSX
    try:
        wb.save(final_path)
    except PermissionError:
        final_path = OUT_XLSX.with_name(OUT_XLSX.stem + "_v2.xlsx")
        wb.save(final_path)
    print(f"✅ Đã xuất file chính thức gửi Jaxtina -> {final_path}")
    print(f"   Tổng: 12 lớp · {tot_students} SV | SĐT phụ huynh: {tot_pphone}/{tot_students} ({tot_pphone*100/tot_students:.1f}%) | Điểm đầu vào/lớp cũ: {tot_scores}/{tot_students} ({tot_scores*100/tot_students:.1f}%)")
    print(f"   Ghi chú đặc biệt: {tot_online} SV học Online (8 SV HCM KS25 học lại KS26 Q9 + 4 SV HCM ghép Zoom HN LV1.7) · {tot_moved} SV chuyển lớp")
    return final_path


if __name__ == "__main__":
    export_jaxtina_final()
