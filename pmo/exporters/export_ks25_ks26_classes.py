"""XUẤT FILE EXCEL DANH SÁCH SINH VIÊN ĐANG HỌC TỪNG LỚP KHÓA KS25 & KS26.

- Nguồn sĩ số lớp chính xác: Trực tiếp từ hệ thống LMS kỳ hiện hành
  (KS25: 10 lớp IT-301 & DA301 · KS26: 10 lớp IT216-K26 & MKT101).
- Đối chiếu & bổ sung đầy đủ SĐT sinh viên, Email, SĐT phụ huynh, Giới tính, Ngày sinh, Tình trạng học vụ
  từ `data/crm/students_360.json` và `data/inputs/Quan_ly_hoc_vien_Rikkei_Education.xlsx`.
- Cấu trúc file: Sheet đầu `00_Tong_Hop` (có liên kết tới từng sheet) + 20 sheet lớp (mỗi sheet là 1 lớp).
"""
from __future__ import annotations

import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from pmo.config import OUTPUT_DIR, ROOT
from pmo.connectors import lms
from pmo.warehouse import current_period

OUT_XLSX = (
    OUTPUT_DIR
    / "02_Thong_Ke_Dot_Xuat_Theo_Task"
    / "Excel_Xlsx"
    / "02_Hoc_Vu_K25_Va_Doi_Soat_PTIT"
    / "Danh_Sach_Sinh_Vien_Theo_Lop_KS25_KS26_Dang_Hoc.xlsx"
)
MASTER_XLSX = ROOT / "data" / "inputs" / "Quan_ly_hoc_vien_Rikkei_Education.xlsx"


def _norm_name(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or "").strip().lower()))


def _clean_phone(val: Any) -> str:
    s = str(val or "").strip()
    if not s or s.lower() in ("none", "nan", "null", "-"):
        return ""
    # Loại bỏ phần .0 nếu Excel lưu dạng float
    if re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]
    digits = re.sub(r"[^\d+]", "", s)
    if re.fullmatch(r"\d{9}", digits) and not digits.startswith("0"):
        digits = "0" + digits
    return digits or s


def _clean_dob(val: Any) -> str:
    if isinstance(val, datetime):
        return val.strftime("%d/%m/%Y")
    s = str(val or "").strip()
    if not s or s.lower() in ("none", "nan"):
        return ""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
    return s


def _load_contact_enrichment() -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """Gom thông tin liên hệ chuẩn nhất từ students_360.json + File Master Excel."""
    by_code: dict[str, dict[str, str]] = {}
    by_name: dict[str, dict[str, str]] = {}

    # 1. Đọc students_360.json trước
    p360 = ROOT / "data" / "crm" / "students_360.json"
    if p360.exists():
        raw = json.loads(p360.read_text(encoding="utf-8"))
        rows = raw if isinstance(raw, list) else raw.get("students", [])
        for s in rows:
            info = {
                "phone": _clean_phone(s.get("phone")),
                "email": str(s.get("email") or "").strip(),
                "parentPhone": "",
                "dob": _clean_dob(s.get("dob")),
                "gender": str(s.get("gender") or "").strip(),
                "status": str(s.get("status") or "ĐANG HỌC").strip(),
            }
            if info["gender"] == "Chưa rõ":
                info["gender"] = ""
            code = str(s.get("studentCode") or s.get("uid") or "").strip().upper()
            nm = _norm_name(s.get("fullName", ""))
            if code:
                by_code[code] = info
            if nm and nm not in by_name:
                by_name[nm] = info

    # 2. Bổ sung từ File Master Excel (đặc biệt SĐT phụ huynh, SĐT, Email, Ngày sinh, Giới tính)
    if MASTER_XLSX.exists():
        wb = openpyxl.load_workbook(MASTER_XLSX, read_only=True, data_only=True)
        ws = wb["Student"]
        ws.reset_dimensions()
        rows = list(ws.iter_rows(values_only=True))
        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        idx = {h: i for i, h in enumerate(headers)}
        p_col = next((h for h in headers if "phụ huynh" in unicodedata.normalize("NFC", h).lower()), None)

        def _g(r, k: str) -> Any:
            i = idx.get(k, -1)
            return r[i] if 0 <= i < len(r) else None

        for r in rows[1:]:
            enrolled = str(_g(r, "Tình trạng nhập học") or "").strip()
            code = str(_g(r, "Mã học viên/ sinh viên") or "").strip().upper()
            nm = _norm_name(str(_g(r, "Họ và tên học viên") or ""))
            m_info = {
                "phone": _clean_phone(_g(r, "SĐT học viên")),
                "email": str(_g(r, "Email học viên") or "").strip(),
                "parentPhone": _clean_phone(_g(r, p_col)) if p_col else "",
                "dob": _clean_dob(_g(r, "Ngày sinh học viên")),
                "gender": str(_g(r, "Giới tính") or "").strip(),
                "masterStatus": str(_g(r, "Tình trạng học viên") or "").strip(),
            }

            def _merge(store: dict[str, dict[str, str]], key: str) -> None:
                if not key:
                    return
                if key not in store:
                    store[key] = {
                        "phone": m_info["phone"],
                        "email": m_info["email"],
                        "parentPhone": m_info["parentPhone"],
                        "dob": m_info["dob"],
                        "gender": m_info["gender"],
                        "status": m_info["masterStatus"] or "Đang theo học",
                    }
                    return
                cur = store[key]
                for field in ("phone", "email", "parentPhone", "dob", "gender"):
                    if m_info[field] and (not cur.get(field) or enrolled == "Đã nhập học"):
                        if not cur.get(field):
                            cur[field] = m_info[field]
                if m_info["masterStatus"] and enrolled == "Đã nhập học":
                    cur["status"] = m_info["masterStatus"]

            _merge(by_code, code)
            _merge(by_name, nm)

    return by_code, by_name


def _fetch_ks25_classes() -> list[dict[str, Any]]:
    """Lấy danh sách sinh viên thực tế của 10 lớp KS25 hiện hành (IT-301 & DA301) từ LMS."""
    p25 = ROOT / "data" / "processed" / "ks25_lms_current_courses.json"
    d25 = json.loads(p25.read_text(encoding="utf-8"))
    targets = [
        c for c in d25.get("classes", [])
        if c.get("courseCode") in ("IT-301", "DA301") and c.get("totalStudents", 0) > 0 and c.get("courseClassId")
    ]

    def _fetch_one(c: dict[str, Any]) -> dict[str, Any]:
        raw = lms.call_tool("lms_course_class_statistics", {"courseClassId": c["courseClassId"]}, timeout=30, retries=2)
        sts = raw.get("students") or []
        cls_name = c["className"]
        return {
            "cohort": "KS25",
            "campus": "HCM" if cls_name.upper().startswith("HCM") else "HN",
            "major": "QTKD" if "QTKD" in cls_name.upper() else "CNTT",
            "className": cls_name,
            "courseCode": c["courseCode"],
            "students": [
                {
                    "code": str(s.get("studentCode") or "").strip().upper(),
                    "fullName": str(s.get("fullName") or "").strip(),
                }
                for s in sts
            ],
        }

    results = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        for res in pool.map(_fetch_one, targets):
            results.append(res)
    results.sort(key=lambda x: (x["major"], x["campus"], x["className"]))
    return results


def _load_ks26_classes() -> list[dict[str, Any]]:
    """Đọc danh sách sinh viên thực tế của 10 lớp KS26 hiện hành (IT216-K26 & MKT101) từ warehouse."""
    period = current_period()
    wh = ROOT / "data" / "warehouse" / period
    sm = json.loads((wh / "student_metrics.json").read_text(encoding="utf-8"))
    raw_dir = wh / "raw" / "lms"

    # Chọn đúng môn hiện hành cho từng lớp KS26: CNTT -> IT216-K26, QTKD -> MKT101 (ưu tiên) hoặc SEL101
    preferred_by_cls: dict[str, dict[str, Any]] = {}
    priority = {"IT216-K26": 3, "MKT101": 3, "SEL101": 2}
    for r in sm:
        ccode = r.get("courseCode")
        if ccode not in priority or not r.get("courseClassId"):
            continue
        cls_name = r["className"]
        if cls_name not in preferred_by_cls or priority[ccode] > priority[preferred_by_cls[cls_name]["courseCode"]]:
            preferred_by_cls[cls_name] = r
    target_by_cid = {r["courseClassId"]: r for r in preferred_by_cls.values()}

    results = []
    for fp in raw_dir.glob("*.json"):
        if fp.name.startswith("registry_"):
            continue
        d = json.loads(fp.read_text(encoding="utf-8"))
        cid = (d.get("courseClass") or {}).get("courseClassId")
        if cid not in target_by_cid:
            continue
        meta = target_by_cid[cid]
        cls_name = meta["className"]
        sts = d.get("students") or []
        results.append({
            "cohort": "KS26",
            "campus": "HCM" if cls_name.upper().startswith("HCM") else "HN",
            "major": "QTKD" if "QTKD" in cls_name.upper() else "CNTT",
            "className": cls_name,
            "courseCode": meta["courseCode"],
            "students": [
                {
                    "code": str(s.get("studentCode") or "").strip().upper(),
                    "fullName": str(s.get("fullName") or "").strip(),
                }
                for s in sts
            ],
        })
    results.sort(key=lambda x: (x["major"], x["campus"], x["className"]))
    return results


def _safe_sheet_name(name: str) -> str:
    clean = re.sub(r"[\\/*?:\[\]]", "-", name).strip()
    return clean[:31]


def export_excel() -> Path:
    by_code, by_name = _load_contact_enrichment()
    ks25_classes = _fetch_ks25_classes()
    ks26_classes = _load_ks26_classes()
    all_classes = ks25_classes + ks26_classes

    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "00_Tong_Hop"

    # Styles chuẩn Rikkei Education (#BC2228)
    font_title = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    font_sub = Font(name="Calibri", size=10.5, italic=True, color="334155")
    font_hdr = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_body = Font(name="Calibri", size=10.5, color="0F172A")
    font_bold = Font(name="Calibri", size=10.5, bold=True, color="0F172A")
    font_link = Font(name="Calibri", size=10.5, bold=True, color="1D4ED8", underline="single")

    fill_brand = PatternFill("solid", fgColor="BC2228")
    fill_hdr = PatternFill("solid", fgColor="1E293B")
    fill_zebra = PatternFill("solid", fgColor="F8FAFC")
    fill_total = PatternFill("solid", fgColor="FEF2F2")

    thin = Side(border_style="thin", color="CBD5E1")
    border_all = Border(left=thin, right=thin, top=thin, bottom=thin)

    align_c = Alignment(horizontal="center", vertical="center", wrap_text=True)
    align_l = Alignment(horizontal="left", vertical="center", wrap_text=True)
    align_r = Alignment(horizontal="right", vertical="center")

    # --- SHEET 00: TỔNG HỢP ---
    ws_sum.merge_cells("A1:J1")
    ws_sum["A1"] = "DANH SÁCH SINH VIÊN ĐANG HỌC THEO TỪNG LỚP — KHÓA KS25 & KS26 (RIKKEI EDUCATION)"
    ws_sum["A1"].font = font_title
    ws_sum["A1"].fill = fill_brand
    ws_sum["A1"].alignment = align_c
    ws_sum.row_dimensions[1].height = 30

    ws_sum.merge_cells("A2:J2")
    ws_sum["A2"] = f"Cập nhật ngày {datetime.now().strftime('%d/%m/%Y')} · Tổng số {len(all_classes)} lớp hiện hành (KS25: {len(ks25_classes)} lớp · KS26: {len(ks26_classes)} lớp). Bấm vào tên lớp để mở sheet chi tiết."
    ws_sum["A2"].font = font_sub
    ws_sum["A2"].alignment = align_l
    ws_sum.row_dimensions[2].height = 20

    sum_headers = ["STT", "Khóa", "Cơ sở", "Ngành", "Tên lớp (Mở sheet)", "Môn hiện hành", "Sĩ số", "Có SĐT SV", "Có Email", "Có SĐT Phụ huynh"]
    ws_sum.append([])
    for ci, h in enumerate(sum_headers, 1):
        cell = ws_sum.cell(row=4, column=ci, value=h)
        cell.font = font_hdr
        cell.fill = fill_hdr
        cell.alignment = align_c
        cell.border = border_all
    ws_sum.row_dimensions[4].height = 24

    grand_n = grand_phone = grand_email = grand_pphone = 0
    cls_headers = [
        "STT", "Mã SV", "Họ và tên", "Khóa", "Cơ sở", "Ngành",
        "Lớp hiện tại", "Giới tính", "Ngày sinh", "SĐT Sinh viên",
        "Email Sinh viên", "SĐT Phụ huynh", "Tình trạng học vụ",
    ]
    cls_widths = [6, 15, 26, 8, 9, 9, 18, 11, 13, 16, 30, 16, 20]

    for idx_c, cls in enumerate(all_classes, 1):
        sname = _safe_sheet_name(cls["className"])
        ws = wb.create_sheet(title=sname)

        # Title banner cho từng sheet lớp
        ws.merge_cells("A1:M1")
        ws["A1"] = f"DANH SÁCH SINH VIÊN LỚP {cls['className']} ({cls['cohort']} · {cls['major']} · {cls['campus']} · Môn {cls['courseCode']})"
        ws["A1"].font = font_title
        ws["A1"].fill = fill_brand
        ws["A1"].alignment = align_c
        ws.row_dimensions[1].height = 28

        ws.merge_cells("A2:M2")
        ws["A2"] = f"Sĩ số hiện tại: {len(cls['students'])} sinh viên · Cập nhật ngày {datetime.now().strftime('%d/%m/%Y')}"
        ws["A2"].font = font_sub
        ws["A2"].alignment = align_l
        ws.row_dimensions[2].height = 19

        for ci, h in enumerate(cls_headers, 1):
            c = ws.cell(row=4, column=ci, value=h)
            c.font = font_hdr
            c.fill = fill_hdr
            c.alignment = align_c
            c.border = border_all
        ws.row_dimensions[4].height = 23

        # Sắp xếp SV theo tên (từ cuối trong Họ tên)
        sorted_sts = sorted(cls["students"], key=lambda x: (x["fullName"].split()[-1].lower() if x["fullName"] else "", x["fullName"].lower()))

        c_phone = c_email = c_pphone = 0
        for si, st in enumerate(sorted_sts, 1):
            info = by_code.get(st["code"]) or by_name.get(_norm_name(st["fullName"])) or {}
            phone = info.get("phone", "")
            email = info.get("email", "")
            pphone = info.get("parentPhone", "")
            if phone:
                c_phone += 1
            if email:
                c_email += 1
            if pphone:
                c_pphone += 1

            row_vals = [
                si,
                st["code"],
                st["fullName"],
                cls["cohort"],
                cls["campus"],
                cls["major"],
                cls["className"],
                info.get("gender", ""),
                info.get("dob", ""),
                phone,
                email,
                pphone,
                info.get("status", "Đang theo học"),
            ]
            r_num = 4 + si
            for ci, val in enumerate(row_vals, 1):
                cell = ws.cell(row=r_num, column=ci, value=val)
                cell.font = font_body
                cell.border = border_all
                if si % 2 == 0:
                    cell.fill = fill_zebra
                if ci in (1, 4, 5, 6, 8, 9):
                    cell.alignment = align_c
                else:
                    cell.alignment = align_l
                # Ép định dạng Text cho SĐT & Mã SV để giữ số 0 đầu
                if ci in (2, 10, 12):
                    cell.number_format = "@"
            ws.row_dimensions[r_num].height = 20

        ws.freeze_panes = "A5"
        ws.auto_filter.ref = f"A4:M{4 + len(sorted_sts)}"
        for ci, w in enumerate(cls_widths, 1):
            ws.column_dimensions[get_column_letter(ci)].width = w

        # Ghi dòng vào sheet Tổng hợp
        sr = 4 + idx_c
        sum_vals = [
            idx_c, cls["cohort"], cls["campus"], cls["major"], cls["className"],
            cls["courseCode"], len(sorted_sts), c_phone, c_email, c_pphone,
        ]
        for ci, val in enumerate(sum_vals, 1):
            cell = ws_sum.cell(row=sr, column=ci, value=val)
            cell.border = border_all
            if idx_c % 2 == 0:
                cell.fill = fill_zebra
            if ci == 5:
                cell.hyperlink = f"#'{sname}'!A1"
                cell.font = font_link
                cell.alignment = align_l
            elif ci in (1, 2, 3, 4, 6):
                cell.font = font_body
                cell.alignment = align_c
            else:
                cell.font = font_bold if ci == 7 else font_body
                cell.alignment = align_r
        ws_sum.row_dimensions[sr].height = 21

        grand_n += len(sorted_sts)
        grand_phone += c_phone
        grand_email += c_email
        grand_pphone += c_pphone

    # Dòng tổng cộng cuối sheet 00_Tong_Hop
    tr = 5 + len(all_classes)
    tot_vals = ["", "TỔNG", "", "", f"{len(all_classes)} lớp đang học", "", grand_n, grand_phone, grand_email, grand_pphone]
    for ci, val in enumerate(tot_vals, 1):
        cell = ws_sum.cell(row=tr, column=ci, value=val)
        cell.font = font_bold
        cell.fill = fill_total
        cell.border = border_all
        cell.alignment = align_r if ci >= 7 else (align_l if ci == 5 else align_c)
    ws_sum.row_dimensions[tr].height = 24
    ws_sum.freeze_panes = "A5"

    sum_widths = [6, 9, 9, 9, 22, 14, 10, 12, 12, 16]
    for ci, w in enumerate(sum_widths, 1):
        ws_sum.column_dimensions[get_column_letter(ci)].width = w

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX)
    print(f"✅ Đã xuất file Excel: {OUT_XLSX}")
    print(f"   Tổng số lớp: {len(all_classes)} (KS25: {len(ks25_classes)} · KS26: {len(ks26_classes)})")
    print(f"   Tổng sinh viên: {grand_n:,} | Có SĐT SV: {grand_phone}/{grand_n} ({grand_phone*100/grand_n:.1f}%) | Có Email: {grand_email}/{grand_n} ({grand_email*100/grand_n:.1f}%) | Có SĐT Phụ huynh: {grand_pphone}/{grand_n} ({grand_pphone*100/grand_n:.1f}%)")
    return OUT_XLSX


if __name__ == "__main__":
    export_excel()
