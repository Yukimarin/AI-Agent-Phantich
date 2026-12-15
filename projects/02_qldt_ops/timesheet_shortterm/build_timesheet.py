"""Dự án con 2 — Module Chấm công Hệ Ngắn hạn (Từ File Thời khóa biểu Tổng gồm cả Mentor ngoài) & Gửi Mail.

Cách dùng:
1. Thả file Excel Thời khóa biểu tổng (`.xlsx`) vào `data/01_raw_inputs/tkb_tong/`.
2. Chạy lệnh:
   uv run python projects/02_qldt_ops/timesheet_shortterm/build_timesheet.py              # Tổng hợp + Xuất HTML/Excel + Dry-Run Mail
   uv run python projects/02_qldt_ops/timesheet_shortterm/build_timesheet.py --mail-send  # Gửi Mail xác nhận công thật
"""
from __future__ import annotations

import argparse
import html
import json
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pmo.config import ROOT
from pmo.connectors.lark_mail import MailItem, send_batch_emails

RAW_TKB_DIR = ROOT / "data" / "01_raw_inputs" / "tkb_tong"
CLEAN_CONTRACT = ROOT / "data" / "03_contracts" / "timesheet_clean.json"
OUT_DIR = ROOT / "projects" / "02_qldt_ops" / "outputs"
OUT_HTML = OUT_DIR / "timesheet_shortterm_dashboard.html"
TEMPLATE_XLSX = RAW_TKB_DIR / "Mau_TKB_Tong_He_Ngan_Han.xlsx"


def _norm_text(v: Any) -> str:
    return unicodedata.normalize("NFC", str(v or "").strip())


def _match_col(headers: list[str], candidates: tuple[str, ...]) -> int | None:
    low = [_norm_text(h).lower() for h in headers]
    for cand in candidates:
        for i, h in enumerate(low):
            if cand in h:
                return i
    return None


def parse_tkb_tong_rows(raw_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Làm sạch, khử trùng theo (Ngày | Ca | Mã lớp | Tên Mentor) và tổng hợp công (gồm cả Mentor ngoài)."""
    seen: set[tuple[str, str, str, str]] = set()
    by_mentor: dict[str, dict[str, Any]] = {}
    duplicates = 0

    for r in raw_rows:
        mentor = _norm_text(r.get("mentor"))
        if not mentor:
            continue
        dt_str = _norm_text(r.get("date"))
        slot = _norm_text(r.get("slot"))
        cls = _norm_text(r.get("class_name"))
        dedup_key = (dt_str, slot, cls.upper(), mentor.lower())
        if dedup_key in seen:
            duplicates += 1
            continue
        seen.add(dedup_key)

        role_raw = _norm_text(r.get("role") or "Mentor")
        is_external = any(k in role_raw.lower() for k in ("ngoài", "external", "parttime", "part-time", "ctv"))
        hours = float(r.get("hours") or 2.0)
        email = _norm_text(r.get("email"))

        rec = by_mentor.setdefault(
            mentor,
            {
                "mentor": mentor,
                "email": email,
                "role": role_raw,
                "type": "Mentor ngoài" if is_external else "GV / Mentor nội bộ",
                "sessions": 0,
                "hours": 0.0,
                "classes": set(),
            },
        )
        if not rec["email"] and email:
            rec["email"] = email
        rec["sessions"] += 1
        rec["hours"] = round(rec["hours"] + hours, 2)
        if cls:
            rec["classes"].add(cls)

    summary = []
    for rec in sorted(by_mentor.values(), key=lambda x: (-x["sessions"], x["mentor"])):
        summary.append(
            {
                "mentor": rec["mentor"],
                "email": rec["email"],
                "role": rec["role"],
                "type": rec["type"],
                "sessions": rec["sessions"],
                "hours": rec["hours"],
                "classes": sorted(rec["classes"]),
            }
        )
    return {
        "totalMentors": len(summary),
        "externalMentors": sum(1 for x in summary if x["type"] == "Mentor ngoài"),
        "totalSessions": sum(x["sessions"] for x in summary),
        "totalHours": round(sum(x["hours"] for x in summary), 2),
        "duplicatesRemoved": duplicates,
        "mentors": summary,
    }


def _read_excel_tkb(xlsx_path: Path) -> list[dict[str, Any]]:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb.active
    rows_iter = list(ws.iter_rows(values_only=True))
    if not rows_iter:
        return []
    headers = [_norm_text(h) for h in rows_iter[0]]
    idx_date = _match_col(headers, ("ngày", "date"))
    idx_slot = _match_col(headers, ("ca", "giờ", "khung", "slot"))
    idx_cls = _match_col(headers, ("lớp", "class"))
    idx_mentor = _match_col(headers, ("mentor", "giảng viên", "gv", "nhân sự"))
    idx_role = _match_col(headers, ("vai trò", "loại", "role"))
    idx_email = _match_col(headers, ("email", "mail"))
    idx_hours = _match_col(headers, ("số giờ", "thời lượng", "hours"))

    out: list[dict[str, Any]] = []
    for row in rows_iter[1:]:
        if not any(row):
            continue
        mentor = row[idx_mentor] if idx_mentor is not None and idx_mentor < len(row) else ""
        if not _norm_text(mentor):
            continue
        hours_val = row[idx_hours] if idx_hours is not None and idx_hours < len(row) else 2.0
        try:
            hours_f = float(hours_val) if hours_val not in (None, "") else 2.0
        except Exception:
            hours_f = 2.0
        out.append(
            {
                "date": row[idx_date] if idx_date is not None and idx_date < len(row) else "",
                "slot": row[idx_slot] if idx_slot is not None and idx_slot < len(row) else "",
                "class_name": row[idx_cls] if idx_cls is not None and idx_cls < len(row) else "",
                "mentor": mentor,
                "role": row[idx_role] if idx_role is not None and idx_role < len(row) else "Mentor",
                "email": row[idx_email] if idx_email is not None and idx_email < len(row) else "",
                "hours": hours_f,
            }
        )
    return out


def _ensure_template_if_empty() -> Path:
    RAW_TKB_DIR.mkdir(parents=True, exist_ok=True)
    if not TEMPLATE_XLSX.exists():
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "TKB_Tong_Ngan_Han"
        ws.append(["Ngày", "Ca học", "Mã lớp", "Họ tên Mentor / GV", "Vai trò (Nội bộ / Mentor ngoài)", "Email Lark / Cá nhân", "Số giờ"])
        ws.append(["2026-12-02", "19:00-21:00", "FE-K5", "Nguyễn Văn Mẫu (Nội bộ)", "Giảng viên chính", "mau.nv@rikkei.edu.vn", 2.0])
        ws.append(["2026-12-04", "19:00-21:00", "DATA-K3", "Trần Mentor Ngoài", "Mentor ngoài", "mentor.ngoai@gmail.com", 2.5])
        wb.save(TEMPLATE_XLSX)
    return TEMPLATE_XLSX


def build_timesheet_dashboard(month_label: str | None = None, mail_send: bool = False) -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_TKB_DIR.mkdir(parents=True, exist_ok=True)
    month_str = month_label or datetime.now().strftime("%m/%Y")

    xlsx_files = [
        p for p in sorted(RAW_TKB_DIR.glob("*.xlsx"))
        if not p.name.startswith("~$") and p.name != TEMPLATE_XLSX.name
    ]
    using_template = False
    if not xlsx_files:
        _ensure_template_if_empty()
        xlsx_files = [TEMPLATE_XLSX]
        using_template = True

    all_raw: list[dict[str, Any]] = []
    for f in xlsx_files:
        all_raw.extend(_read_excel_tkb(f))
    agg = parse_tkb_tong_rows(all_raw)
    agg["sourceFiles"] = [p.name for p in xlsx_files]
    agg["usingTemplate"] = using_template
    agg["month"] = month_str

    CLEAN_CONTRACT.parent.mkdir(parents=True, exist_ok=True)
    CLEAN_CONTRACT.write_text(json.dumps(agg, ensure_ascii=False, indent=2), encoding="utf-8")

    rows_html: list[str] = []
    mail_items: list[MailItem] = []
    for idx, m in enumerate(agg["mentors"], 1):
        cls_txt = ", ".join(m["classes"]) or "—"
        pill_cls = "pill-amber" if m["type"] == "Mentor ngoài" else "pill-blue"
        rows_html.append(
            f"<tr><td>{idx}</td>"
            f"<td><strong>{html.escape(m['mentor'])}</strong><div class='sub'>{html.escape(m['email'] or 'Chưa có email')}</div></td>"
            f"<td><span class='pill {pill_cls}'>{html.escape(m['type'])}</span></td>"
            f"<td>{html.escape(cls_txt)}</td>"
            f"<td class='num'><strong>{m['sessions']}</strong></td>"
            f"<td class='num'><strong>{m['hours']:.1f}h</strong></td></tr>"
        )
        if m["email"]:
            body = (
                f"<div style='font-family:Segoe UI,sans-serif;color:#0F172A;line-height:1.6;'>"
                f"<h3 style='color:#BC2228;'>Xác nhận Bảng Chấm công Hệ Ngắn hạn — Tháng {html.escape(month_str)}</h3>"
                f"<p>Chào thầy/cô <strong>{html.escape(m['mentor'])}</strong>,</p>"
                f"<p>Ban QLĐT gửi tổng hợp buổi giảng dạy tháng <b>{html.escape(month_str)}</b> đối chiếu từ Thời khóa biểu tổng:</p>"
                f"<ul><li><b>Phân loại:</b> {html.escape(m['type'])}</li>"
                f"<li><b>Các lớp tham gia:</b> {html.escape(cls_txt)}</li>"
                f"<li><b>Tổng số buổi:</b> <b>{m['sessions']} buổi</b> · <b>Tổng số giờ:</b> <b>{m['hours']:.1f} giờ</b></li></ul>"
                f"<p>Vui lòng phản hồi xác nhận hoặc báo chênh lệch (nếu có) trước 17h00 ngày mai để Ban QLĐT chốt công thanh toán.</p></div>"
            )
            mail_items.append(
                MailItem(
                    recipient_name=m["mentor"],
                    recipient_email=m["email"],
                    subject=f"[Rikkei Education] Xác nhận Chấm công Tháng {month_str} — {m['mentor']}",
                    html_body=body,
                    summary_note=f"{m['sessions']} buổi / {m['hours']:.1f}h ({m['type']})",
                )
            )

    mail_res = send_batch_emails(
        mail_items,
        preview_dir=OUT_DIR,
        batch_name=f"cham_cong_ngan_han_{month_str.replace('/', '_')}",
        dry_run=(not mail_send) or using_template,
    )

    banner = (
        "<div style='background:#FEF3C7;border:1px solid #FDE68A;padding:12px 16px;border-radius:10px;margin-bottom:16px;font-size:13.5px;color:#92400E;'>"
        "<strong>Đang hiển thị dữ liệu mẫu:</strong> Hãy thả file <b>Thời khóa biểu tổng (.xlsx)</b> vào thư mục "
        "<code>data/01_raw_inputs/tkb_tong/</code> rồi chạy lại để tổng hợp số liệu thực tế (gồm cả Mentor ngoài)."
        "</div>"
        if using_template
        else ""
    )

    OUT_HTML.write_text(
        f"""<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Chấm công Hệ Ngắn hạn — Tháng {html.escape(month_str)}</title>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{{--bg:#F8FAFC;--card:#fff;--ink:#0F172A;--muted:#64748B;--line:#E2E8F0;--crimson:#BC2228;}}
*{{box-sizing:border-box;}}
body{{margin:0;font-family:'Be Vietnam Pro',sans-serif;background:var(--bg);color:var(--ink);padding:24px;}}
.wrap{{max-width:1180px;margin:0 auto;}}
.hdr{{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px;margin-bottom:18px;border-bottom:2px solid var(--crimson);padding-bottom:12px;}}
.hdr h1{{margin:0;font-size:22px;color:var(--crimson);}}
.kpi-row{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:18px;}}
.kpi{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;}}
.kpi .lbl{{font-size:12px;color:var(--muted);text-transform:uppercase;font-weight:600;}}
.kpi .val{{font-size:24px;font-weight:700;margin-top:4px;}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px;margin-bottom:16px;}}
table{{width:100%;border-collapse:collapse;}}
th,td{{padding:10px 12px;border-bottom:1px solid #F1F5F9;text-align:left;font-size:13.5px;}}
th{{background:#F8FAFC;color:#475569;font-size:12px;text-transform:uppercase;}}
.num{{text-align:right;white-space:nowrap;}}
.sub{{font-size:12px;color:var(--muted);margin-top:2px;}}
.pill{{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600;}}
.pill-blue{{background:#EFF6FF;color:#1D4ED8;}}
.pill-amber{{background:#FEF3C7;color:#B45309;}}
</style></head><body><div class="wrap">
<div class="hdr">
  <div><h1>Dashboard Chấm công Hệ Ngắn hạn — Tháng {html.escape(month_str)}</h1>
  <div class="sub">Nguồn: File Thời khóa biểu tổng (bao gồm cả Mentor ngoài) · Tự động khử trùng: {agg['duplicatesRemoved']} dòng</div></div>
  <div class="sub">Nguồn đọc: {html.escape(', '.join(agg['sourceFiles']))}</div>
</div>
{banner}
<div class="kpi-row">
  <div class="kpi"><div class="lbl">Tổng Mentor / GV</div><div class="val">{agg['totalMentors']}</div></div>
  <div class="kpi"><div class="lbl">Mentor ngoài</div><div class="val" style="color:#B45309;">{agg['externalMentors']}</div></div>
  <div class="kpi"><div class="lbl">Tổng số buổi</div><div class="val">{agg['totalSessions']} buổi</div></div>
  <div class="kpi"><div class="lbl">Tổng số giờ công</div><div class="val" style="color:#15803D;">{agg['totalHours']:.1f}h</div></div>
</div>
<div class="card">
  <h3 style="margin:0 0 12px;">Bảng Tổng hợp Công theo Giảng viên &amp; Mentor</h3>
  <table><thead><tr><th>#</th><th>Họ tên &amp; Email</th><th>Phân loại</th><th>Các lớp tham gia</th><th class="num">Số buổi</th><th class="num">Tổng giờ</th></tr></thead>
  <tbody>{''.join(rows_html)}</tbody></table>
</div>
</div></body></html>""",
        encoding="utf-8",
    )
    return {"html": str(OUT_HTML), "agg": agg, "mail": mail_res}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", default=None, help="Kỳ chấm công MM/YYYY")
    ap.add_argument("--mail-send", action="store_true", help="Gửi Mail xác nhận công thật (mặc định Dry-Run)")
    args = ap.parse_args()
    out = build_timesheet_dashboard(month_label=args.month, mail_send=args.mail_send)
    print(f"OK Timesheet Dashboard: {out['html']} (mentors={out['agg']['totalMentors']}, sessions={out['agg']['totalSessions']})")
