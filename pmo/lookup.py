"""ZERO-SCAN FAST LOOKUP — Tiết kiệm >85% token cho các prompt tra cứu đột xuất.

Chỉ bằng 1 lệnh Tầng 0 (0 token LLM đọc JSON lớn):
  uv run python -m pmo lookup "<từ_khóa>" [--excel]

Tự động dò đồng thời:
1. Hồ sơ Sinh viên 360° (`data/crm/students_360.json`: Mã SV, Họ tên, SĐT, Email, Lớp, CC/BT/EL, Kết quả môn) + `--excel` xuất thẳng mẫu chuẩn 11 cột.
2. Phân công Giảng viên & Chỉ số Lớp-Môn (`config/registry_seed.json`, `m1_chi_so_lop/result.json`, `ks25_lms_current_courses.json`).
3. Nhân sự & Vi phạm GV/TG (`config/worklane_roster.json`, `worklane_audit_detailed.json`, `november_2026_gvtg_violations.json`).
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from pmo.config import CONFIG_DIR, OUTPUT_DIR, ROOT
from pmo.warehouse import current_period


def _norm(s: Any) -> str:
    if not s:
        return ""
    txt = str(s).replace("đ", "d").replace("Đ", "D")
    txt = unicodedata.normalize("NFD", txt)
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn")
    return " ".join(txt.lower().split())


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", _norm(s).title().replace(" ", "_")).strip("_")


def run_lookup(query: str, export_excel: bool = False, limit: int = 5) -> str:
    qn = _norm(query)
    if not qn:
        return "⚠️ Từ khóa trống."

    out_lines: list[str] = [f"🔍 KẾT QUẢ TRA CỨU TỨC THÌ (`{query}`):"]

    # 1. Tra cứu Sinh viên 360°
    crm_path = ROOT / "data" / "crm" / "students_360.json"
    if crm_path.exists():
        students = json.loads(crm_path.read_text(encoding="utf-8")).get("students", [])
        matched_st = []
        for s in students:
            hay = " | ".join([
                str(s.get("studentCode") or ""),
                str(s.get("uid") or ""),
                str(s.get("fullName") or ""),
                str(s.get("email") or ""),
                str(s.get("phone") or ""),
            ])
            if qn in _norm(hay):
                matched_st.append(s)
        if matched_st:
            from pmo.crm.excel_exporter import (
                _att_rate_display,
                _el_rate_display,
                _format_course_outcome,
                _format_score_summary,
                build_single_student_workbook_bytes,
            )

            out_lines.append(f"\n### 1. Hồ sơ Sinh viên ({len(matched_st)} kết quả, hiển thị tối đa {limit})")
            for s in matched_st[:limit]:
                sm = s.get("summary") or {}
                code = s.get("studentCode") or s.get("uid")
                st_lbl = s.get("statusLabel") or s.get("status") or "Đang học"
                out_lines.append(
                    f"- **{s.get('fullName')}** (`{code}`) | Lớp: `{s.get('mainClass')}` ({s.get('cohort')}-{s.get('major')}) | "
                    f"SĐT: `{s.get('phone') or '—'}` | Email: `{s.get('email') or '—'}` | Trạng thái: `{st_lbl}`"
                )
                out_lines.append(
                    f"  · Tổng hợp: Đi học `{sm.get('attendanceRate')}%` · BTVN `{sm.get('avgHomeworkRate')}%` · "
                    f"EL `{sm.get('avgElearningRate')}%` · Qua `{sm.get('passed')}/{sm.get('totalCourses')}` môn (Nợ `{sm.get('failed')}`, Đang học `{sm.get('inProgress')}`)"
                )
                for c in s.get("courses") or []:
                    sem_g = c.get("semesterGroup") or c.get("semester") or "—"
                    hw_s = f"{c['homeworkRate']}%" if c.get("homeworkRate") is not None else "—"
                    res_txt, _, _, _ = _format_course_outcome(c)
                    out_lines.append(
                        f"    - [{sem_g}] `{c.get('courseCode')}`: Đi học={_att_rate_display(c)} | "
                        f"BTVN={hw_s} | EL={_el_rate_display(c)} | Điểm=({_format_score_summary(c)}) -> **{res_txt}**"
                    )
                if export_excel:
                    xlsx_bytes = build_single_student_workbook_bytes(s)
                    dest = (
                        OUTPUT_DIR
                        / "02_Thong_Ke_Dot_Xuat_Theo_Task"
                        / "Excel_Xlsx"
                        / "02_Hoc_Vu_K25_Va_Doi_Soat_PTIT"
                        / f"Ho_So_Hoc_Vu_{code}_{_slug(s.get('fullName') or 'SV')}.xlsx"
                    )
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(xlsx_bytes)
                    out_lines.append(f"  ✅ Đã xuất Excel chuẩn 11 cột: `{dest.relative_to(ROOT)}`")

    # 2. Tra cứu Lớp - Môn - Giảng viên bộ môn (Registry + M1 KS26 + KS25)
    reg_path = CONFIG_DIR / "registry_seed.json"
    if reg_path.exists():
        reg = json.loads(reg_path.read_text(encoding="utf-8")).get("entries", [])
        m1_map: dict[tuple[str, str], dict[str, Any]] = {}
        p_curr = OUTPUT_DIR / current_period() / "m1_chi_so_lop" / "result.json"
        if p_curr.exists():
            for c in json.loads(p_curr.read_text(encoding="utf-8")).get("classes", []):
                m1_map[(c.get("className", ""), c.get("courseCode", ""))] = c

        matched_cls = [
            e for e in reg
            if qn in _norm(f"{e.get('className')} {e.get('courseCode')} {e.get('courseName')} {e.get('teacherName')}")
        ]
        if matched_cls:
            out_lines.append(f"\n### 2. Lớp - Môn & Giảng viên Bộ môn (`registry_seed.json`: {len(matched_cls)} dòng)")
            for e in matched_cls[:12]:
                k = (e.get("className", ""), e.get("courseCode", ""))
                m1 = m1_map.get(k)
                stat_str = ""
                if m1:
                    stat_str = (
                        f" | [{m1.get('badge')}] CC={m1.get('cc',{}).get('percent')}% · "
                        f"BT={m1.get('bt',{}).get('percent')}% · EL={m1.get('el',{}).get('percent')}%"
                    )
                out_lines.append(
                    f"- `{e.get('className')}` · `{e.get('courseCode')}` ({e.get('courseName')}) | "
                    f"subject_lecturer: **{e.get('teacherName') or '—'}**{stat_str}"
                )

    # 3. Tra cứu Nhân sự Worklane & Vi phạm GV/TG
    wl_path = ROOT / "data" / "processed" / "worklane_audit_detailed.json"
    if wl_path.exists():
        wl = json.loads(wl_path.read_text(encoding="utf-8")).get("staff_details", {})
        staff_items = wl.values() if isinstance(wl, dict) else wl
        matched_stf = [s for s in staff_items if qn in _norm(f"{s.get('name')} {s.get('email')} {s.get('group')}")]
        if matched_stf:
            out_lines.append(f"\n### 3. Nhân sự Worklane ({len(matched_stf)} nhân sự)")
            for stf in matched_stf[:limit]:
                out_lines.append(
                    f"- **{stf.get('name')}** ({stf.get('group')}) | Nộp BC: `{stf.get('reported_days')}/{stf.get('expected_days')}` ngày "
                    f"(`{stf.get('compliance_rate')}%`) | Khai báo: `{stf.get('total_declared_hours')}h` | Chuẩn Master: `{stf.get('total_standard_hours')}h`"
                )

    if len(out_lines) == 1:
        out_lines.append("Không tìm thấy bản ghi khớp trực tiếp trong cache cục bộ.")
    return "\n".join(out_lines)
