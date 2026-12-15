"""PMO DAILY BRIEFING — Báo cáo giao ban nhanh ngày.

Chỉ quét các môn đang học theo `config/current_courses.json`:
- Khóa KS26: LMS live/snapshot (SEL101, IT206, SSK101)
- Khóa KS25: Excel ngày mới nhất (AI Agent, Agile, PTTKHT)
- Khóa KS24: Excel ngày mới nhất (DevOps)

Thời gian chạy: <= 10 giây.
Xuất bản:
- Terminal: Bảng tóm tắt cực gọn các điểm nóng vi phạm và biến động.
- File: `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/Markdown_Tong_Hop/00_Bao_Cao_Giao_Ban_Ngay.md`.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import openpyxl

from pmo.config import CONFIG_DIR, OUTPUT_DIR, ROOT
from pmo.warehouse import Snapshot, current_period, utcnow_iso


def _load_registry() -> dict[str, dict]:
    reg_path = CONFIG_DIR / "registry_seed.json"
    if not reg_path.exists():
        return {}
    try:
        data = json.loads(reg_path.read_text(encoding="utf-8"))
        mapping = {}
        for row in data.get("classes", []):
            cname = row.get("className")
            ccode = row.get("courseCode")
            if cname and ccode:
                mapping[(cname, ccode)] = row
        return mapping
    except Exception:
        return {}


def _get_ks25_latest() -> list[dict]:
    excel_path = ROOT / "data" / "inputs" / "PTIT_Chiso.xlsx"
    if not excel_path.exists():
        return []
    records = []
    target_sheets = [
        ("KS25_QTKD_AI_Agent", "Ứng dụng AI Agent Trong KD", "Lê Thành Ngọc / Như Quỳnh"),
        ("KS25_Agile", "Quản trị Agile Scrum", "Đỗ Bá Sơn"),
        ("KS25_Phantichthietkehethong", "Phân tích Thiết kế HT", "Đỗ Bá Sơn"),
        ("KS24_DevOps", "DevOps & Triển khai", "Trần Bá Thọ"),
    ]
    try:
        wb = openpyxl.load_workbook(excel_path, data_only=True, read_only=True)
        for sname, cdesc, teacher in target_sheets:
            if sname not in wb.sheetnames:
                continue
            ws = wb[sname]
            rows = list(ws.iter_rows(min_row=1, max_row=20, values_only=True))
            if len(rows) < 5:
                continue
            r3 = rows[2]
            date_cols = []
            for idx, val in enumerate(r3):
                if val is not None and ("/" in str(val) or hasattr(val, "strftime")):
                    lbl = val.strftime("%d/%m") if hasattr(val, "strftime") else str(val).strip()
                    date_cols.append((idx, lbl))
            if not date_cols:
                continue

            last_col, last_date = date_cols[-1]
            prev_col, prev_date = date_cols[-2] if len(date_cols) >= 2 else (None, None)

            # Thang đo toàn sheet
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
                def _get_metric(col_idx, offset):
                    if col_idx is None or col_idx + offset >= len(r):
                        return None
                    v = r[col_idx + offset]
                    return float(v) * scale if isinstance(v, (int, float)) else None

                cur_cc = _get_metric(last_col, 0)
                cur_bt = _get_metric(last_col, 1)
                cur_el = _get_metric(last_col, 2)
                prev_cc = _get_metric(prev_col, 0) if prev_col is not None else None

                records.append({
                    "cohort": "KS25" if "KS25" in sname else "KS24",
                    "className": str(cname).strip(),
                    "courseName": cdesc,
                    "date": last_date,
                    "cc": cur_cc,
                    "bt": cur_bt,
                    "el": cur_el,
                    "prev_cc": prev_cc,
                    "teacher": teacher,
                })
        wb.close()
    except Exception as e:
        print(f"Lỗi đọc Excel cho Daily Briefing: {e}")
    return records


def _get_ks26_current(snap: Snapshot) -> list[dict]:
    metrics_file = snap.read_json("student_metrics.json") if snap.exists("student_metrics.json") else []
    current_codes = {"SEL101", "IT206-K26", "IT206", "SSK101"}
    records = []
    for m in metrics_file:
        ccode = m.get("courseCode", "")
        if ccode in current_codes or any(c in ccode for c in ("SEL101", "IT206", "SSK101")):
            cname = m.get("className", "")
            teacher = m.get("teacherName") or "-"
            
            def _extract_pct(obj):
                if isinstance(obj, dict):
                    return float(obj.get("percent", 0.0))
                return float(obj or 0.0)

            cc_pct = _extract_pct(m.get("cc"))
            bt_pct = _extract_pct(m.get("bt"))
            el_pct = _extract_pct(m.get("el"))
            badge = m.get("badge") or m.get("classification") or "Chưa phân loại"

            records.append({
                "cohort": "KS26",
                "className": cname,
                "courseCode": ccode,
                "courseName": m.get("courseName", ccode),
                "totalStudents": m.get("totalStudents", 0),
                "cc": cc_pct,
                "bt": bt_pct,
                "el": el_pct,
                "classification": badge,
                "teacher": teacher,
            })
    return records


def generate_daily_report(period: str | None = None) -> tuple[str, str]:
    """Sinh báo cáo giao ban ngày cực nhanh và trả về (terminal_text, markdown_path)."""
    p = period or current_period()
    snap = Snapshot(p)
    ks25_data = _get_ks25_latest()
    ks26_data = _get_ks26_current(snap)

    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    
    # 1. Format Markdown
    md_lines = [
        f"# Báo Cáo Giao Ban Nhanh Học Vụ Ngày ({now_str})",
        "",
        f"- **Mốc dữ liệu (dataAt)**: `{snap.dir.name}` (Cập nhật ngày {now_str})",
        "- **Phạm vi theo dõi**: 100% các lớp thuộc các môn đang học tại KS26 (SEL101, IT206, SSK101) và KS25 (AI Agent, Agile, PTTKHT) & KS24 (DevOps).",
        "",
        "## 1. Điểm Nóng Cần Xử Lý Trong Ngày (Báo Động Đỏ / Vàng)",
        "",
        "| Khóa | Lớp | Môn Học | Giảng Viên | Vi Phạm CC | Vi Phạm BT | Trễ EL | Cảnh Báo & Hành Động Đề Xuất |",
        "|---|---|---|---|---|---|---|---|",
    ]

    hotspots = []
    # KS25 hotspots
    for r in ks25_data:
        cc = r["cc"] or 0.0
        el = r["el"] or 0.0
        bt = r["bt"] or 0.0
        if cc >= 15.0 or el >= 20.0:
            warn = "🚨 Vi phạm CC cao" if cc >= 15.0 else ""
            if el >= 20.0:
                warn += (" · " if warn else "") + "⚠️ Trễ EL báo động"
            action = f"GV {r['teacher']} và CVHT liên hệ ngay nhóm SV vi phạm chấn chỉnh nề nếp."
            hotspots.append(f"- **{r['className']} ({r['courseName']})**: CC {cc:.1f}% ({'tăng' if r['prev_cc'] and cc > r['prev_cc'] else 'ổn định'}), EL {el:.1f}%. Action: {action}")
            md_lines.append(f"| {r['cohort']} | **{r['className']}** | {r['courseName']} | {r['teacher']} | **{cc:.1f}%** | {bt:.1f}% | **{el:.1f}%** | {warn}. {action} |")

    # KS26 hotspots
    for r in ks26_data:
        cc = r["cc"]
        el = r["el"]
        bt = r["bt"]
        if cc >= 15.0 or el >= 20.0 or bt >= 20.0:
            warn = "🚨 Vi phạm CC > 15%" if cc >= 15.0 else ""
            if el >= 20.0:
                warn += (" · " if warn else "") + "⚠️ Trễ EL > 20%"
            if bt >= 20.0:
                warn += (" · " if warn else "") + "📋 Thiếu BTVN > 20%"
            action = f"CVHT rà soát danh sách vắng; GV {r['teacher']} chấn chỉnh nộp bài tại buổi học kế tiếp."
            hotspots.append(f"- **{r['className']} ({r['courseName']})**: CC {cc:.1f}%, BT {bt:.1f}%, EL {el:.1f}%. Action: {action}")
            md_lines.append(f"| {r['cohort']} | **{r['className']}** | {r['courseName']} | {r['teacher']} | **{cc:.1f}%** | {bt:.1f}% | **{el:.1f}%** | {warn}. {action} |")

    if not hotspots:
        md_lines.append("| - | Không có lớp chạm ngưỡng báo động | - | - | - | - | - | Nề nếp tất cả các lớp đang học được duy trì tốt |")

    md_lines += [
        "",
        "## 2. Toàn Cảnh Các Môn Đang Học Khóa KS26 (Tân Sinh Viên)",
        "",
        "| Lớp | Môn Đang Học | Sĩ Số | Vi Phạm CC | Vi Phạm BT | Trễ EL | Xếp Loại Nề Nếp | Giảng Viên |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(ks26_data, key=lambda x: (x["courseCode"], x["className"])):
        md_lines.append(f"| {r['className']} | {r['courseName']} | {r['totalStudents']} | {r['cc']:.2f}% | {r['bt']:.2f}% | {r['el']:.2f}% | {r['classification']} | {r['teacher']} |")

    md_lines += [
        "",
        "## 3. Toàn Cảnh Các Môn Đang Học Khóa KS25 & KS24",
        "",
        "| Khóa | Lớp | Môn Đang Học | Ngày Gần Nhất | Vi Phạm CC | Vi Phạm BT | Trễ EL | Giảng Viên |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in ks25_data:
        cc_str = f"{r['cc']:.2f}%" if r["cc"] is not None else "-"
        bt_str = f"{r['bt']:.2f}%" if r["bt"] is not None else "-"
        el_str = f"{r['el']:.2f}%" if r["el"] is not None else "-"
        md_lines.append(f"| {r['cohort']} | {r['className']} | {r['courseName']} | {r['date']} | {cc_str} | {bt_str} | {el_str} | {r['teacher']} |")

    out_file = OUTPUT_DIR / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "Markdown_Tong_Hop" / "00_Bao_Cao_Giao_Ban_Ngay.md"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n".join(md_lines), encoding="utf-8")

    # 2. Terminal summary
    term = [
        "=" * 80,
        f"⚡ BÁO CÁO GIAO BAN NHANH HỌC VỤ NGÀY ({now_str})",
        "=" * 80,
        f"▶ Nguồn: KS26 LMS (SEL101, IT206, SSK101) & KS25/KS24 Excel (AI Agent, Agile, DevOps)",
        f"▶ Đã xuất file: {out_file.relative_to(ROOT)}",
        "-" * 80,
        f"🔥 CÁC ĐIỂM NÓNG CẦN XỬ LÝ NGAY ({len(hotspots)} điểm nóng):",
    ]
    if hotspots:
        term.extend(hotspots)
    else:
        term.append("  ✓ Không có lớp nào vi phạm vượt ngưỡng cảnh báo.")
    term.append("=" * 80)

    terminal_text = "\n".join(term)
    return terminal_text, str(out_file)
