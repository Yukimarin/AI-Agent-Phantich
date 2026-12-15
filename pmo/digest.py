"""AI CONTEXT DIGEST — Tối ưu Token cho AI Lead Agent.

Tự động tổng hợp toàn bộ số liệu cần thiết từ 3 nguồn (LMS KS26 M1+M4, Excel KS24/KS25 mới nhất,
và Kiểm toán Worklane) vào 1 file duy nhất `output/<kỳ>/ai_digest.md` (≤ 4.5KB, ~900 tokens).
Nhờ đó AI chỉ cần đọc 1 file duy nhất để viết `nhan_dinh.json` và `tong_hop.md`, tiết kiệm >80% token.
"""
from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path
import openpyxl

from pmo.config import OUTPUT_DIR, ROOT
from pmo.warehouse import Snapshot


def _extract_excel_latest(excel_path: Path, target_sheets: tuple[str, ...] = ("KS25_Agile", "KS25_QTKD_BI", "KS25_QTKD_AI_Agent")) -> list[str]:
    if not excel_path.exists():
        return ["- Không tìm thấy file `data/inputs/PTIT_Chiso.xlsx`."]
    lines: list[str] = []
    try:
        wb = openpyxl.load_workbook(excel_path, data_only=True, read_only=True)
        for sname in target_sheets:
            if sname not in wb.sheetnames:
                continue
            ws = wb[sname]
            rows = list(ws.iter_rows(min_row=1, max_row=25, values_only=True))
            if len(rows) < 5:
                continue
            r3 = rows[2]
            date_cols: list[tuple[int, str]] = []
            for idx, val in enumerate(r3):
                if val is not None and ("/" in str(val) or isinstance(val, (datetime, date))):
                    lbl = val.strftime("%d/%m") if isinstance(val, (datetime, date)) else str(val).strip()
                    date_cols.append((idx, lbl))
            if not date_cols:
                continue
            last_two = date_cols[-2:] if len(date_cols) >= 2 else date_cols[-1:]
            lines.append(f"### Sheet `{sname}` (Cột mới nhất: {', '.join(lbl for _, lbl in last_two)})")
            # Xác định thang đo đơn vị cho toàn sheet (tránh lỗi 0.5% thành 50%)
            mx_val = 0.0
            for r in rows[4:]:
                for v in r[3:]:
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and v > mx_val:
                        mx_val = float(v)
            scale = 100.0 if 0 < mx_val <= 1.0 else 1.0

            for r in rows[4:]:
                cname = r[1] if len(r) > 1 else None
                if not cname or not any(k in str(cname) for k in ("HN-", "HCM-", "DN-")):
                    continue
                parts = []
                for col_idx, lbl in last_two:
                    def _pct(offset: int) -> str:
                        v = r[col_idx + offset] if col_idx + offset < len(r) else None
                        if isinstance(v, (int, float)):
                            val_f = float(v) * scale
                            return f"{val_f:.2f}%"
                        return "-"
                    parts.append(f"[{lbl}: CC {_pct(0)} · BT {_pct(1)} · EL {_pct(2)}]")
                lines.append(f"- `{str(cname).strip()}`: " + " → ".join(parts))
        wb.close()
    except Exception as e:
        lines.append(f"- Lỗi đọc tóm tắt Excel: {e}")
    return lines


def _extract_worklane_latest(audit_json_path: Path) -> list[str]:
    if not audit_json_path.exists():
        return ["- Chưa có file `data/processed/worklane_audit_detailed.json`."]
    lines: list[str] = []
    try:
        data = json.loads(audit_json_path.read_text(encoding="utf-8"))
        sm = data.get("summary", {})
        sd = data.get("staff_details", {})
        staff_list = list(sd.values()) if isinstance(sd, dict) else sd
        tot_exp = round(sum(float(s.get("expected_hours", 0)) for s in staff_list), 1)
        tot_dec = round(float(sm.get("total_declared_hours", 0)), 1)
        tot_std = round(float(sm.get("total_standard_hours", 0)), 1)
        cap_pct = round(tot_dec / tot_exp * 100.0, 1) if tot_exp else 0.0
        eff_pct = round(tot_std / tot_dec * 100.0, 1) if tot_dec else 0.0
        lines.append(
            f"- **Kỳ mặc định**: `{data.get('audit_month', '')}`\n"
            f"- **Tổng NS**: {sm.get('total_staff', 0)} NS | "
            f"**Tỷ lệ nộp BC**: {sm.get('overall_compliance_rate', 0)}% | "
            f"**Định mức**: {tot_exp}h | "
            f"**Khai báo**: {tot_dec}h ({cap_pct}%) | "
            f"**Chuẩn Master**: {tot_std}h ({eff_pct}%) | "
            f"**Dôi dư**: +{sm.get('total_excess_hours', 0)}h"
        )
        lines.append("| Khối / Phòng | NS | Nộp BC (%) | Khai báo / Định mức | % Công suất | Giờ Master (%) |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        groups: dict[str, list[dict]] = {}
        for s in staff_list:
            groups.setdefault(s.get("group", "Khác"), []).append(s)
        for gname, members in groups.items():
            g_exp = sum(float(m.get("expected_hours", 0)) for m in members)
            g_dec = sum(float(m.get("total_declared_hours", 0)) for m in members)
            g_std = sum(float(m.get("total_standard_hours", 0)) for m in members)
            g_days_exp = sum(int(m.get("expected_days", 0)) for m in members)
            g_days_rep = sum(int(m.get("reported_days", 0)) for m in members)
            g_sub = round(g_days_rep / g_days_exp * 100.0, 1) if g_days_exp else 0.0
            g_cap = round(g_dec / g_exp * 100.0, 1) if g_exp else 0.0
            g_eff = round(g_std / g_dec * 100.0, 1) if g_dec else 0.0
            lines.append(
                f"| {gname} | {len(members)} | {g_sub}% | "
                f"{g_dec:.1f}h / {g_exp:.1f}h | **{g_cap}%** | {g_std:.1f}h ({g_eff}%) |"
            )
    except Exception as e:
        lines.append(f"- Lỗi đọc Worklane JSON: {e}")
    return lines


def build_digest(period: str) -> Path:
    snap = Snapshot(period)
    out_dir = OUTPUT_DIR / period
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = snap.read_json("manifest.json") if snap.exists("manifest.json") else {}
    data_at = manifest.get("stages", {}).get("fetch", {}).get("dataAt", "") or manifest.get("fetchedAt", "")

    m1_path = out_dir / "m1_chi_so_lop" / "result.json"
    m4_sum_path = out_dir / "m4_chan_doan_lop" / "summary.json"

    md: list[str] = [
        f"# AI Context Digest — Kỳ `{period}`",
        "> File tóm tắt siêu gọn (<4.5KB) dành cho AI Lead. Chỉ cần đọc file này để viết `nhan_dinh.json` và `tong_hop.md`.",
        "",
        f"- **`dataAt` (bắt buộc gắn vào `nhan_dinh.json`)**: `{data_at}`",
        "",
        "## 1. Chỉ số KS26 (M1 & M4)",
    ]

    if m1_path.exists():
        m1 = json.loads(m1_path.read_text(encoding="utf-8"))
        classes = m1.get("classes", [])
        counts: dict[str, int] = {}
        for c in classes:
            counts[c["badge"]] = counts.get(c["badge"], 0) + 1
        md.append(
            f"- **Tổng số lớp-môn**: {len(classes)} ("
            + " · ".join(f"{v} {k}" for k, v in counts.items())
            + ")"
        )
        md.append("| Nhãn | Lớp | Môn | Sĩ số | CC (%) | BT (%) | EL (%) | GV |")
        md.append("|---|---|---|---:|---:|---:|---:|---|")
        for c in classes:
            md.append(
                f"| {c['badge']} | `{c['className']}` | `{c['courseCode']}` | {c['totalStudents']} | "
                f"{c.get('cc', {}).get('percent', 0)} | {c.get('bt', {}).get('percent', 0)} | {c.get('el', {}).get('percent', 0)} | {c.get('teacherName', '')} |"
            )
    if m4_sum_path.exists():
        m4s = json.loads(m4_sum_path.read_text(encoding="utf-8"))
        md.append("")
        md.append(
            f"- **Tổng hợp chẩn đoán M4 (`totals`)**: `{json.dumps(m4s.get('totals', {}), ensure_ascii=False)}`"
        )

    md += [
        "",
        "## 2. Biến động Excel KS25 Mới nhất (`PTIT_Chiso.xlsx`)",
        *_extract_excel_latest(ROOT / "data" / "inputs" / "PTIT_Chiso.xlsx"),
        "",
        "## 3. Kiểm toán Nhân sự Worklane (`worklane_audit_detailed.json`)",
        *_extract_worklane_latest(ROOT / "data" / "processed" / "worklane_audit_detailed.json"),
        "",
        "## 4. Định tuyến Cache & Lệnh 0-Scan (Tiết kiệm Token)",
        "- Tra cứu nhanh SV / Lớp / GV (+ xuất Excel): `uv run python -m pmo lookup \"<tên/mã>\" [--excel]`",
        "- Hồ sơ 360° toàn khóa (`1,340` SV): `data/crm/students_360.json` (`pmo crm --build-only`)",
        "- Chỉ số KS25 trực tiếp: `data/processed/ks25_lms_current_courses.json` | Lỗi GV/TG T11: `data/processed/november_2026_gvtg_violations.json`",
        "",
    ]

    digest_path = out_dir / "ai_digest.md"
    digest_path.write_text("\n".join(md), encoding="utf-8")
    return digest_path
