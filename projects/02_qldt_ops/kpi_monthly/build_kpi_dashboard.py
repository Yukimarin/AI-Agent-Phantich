"""Dự án con 2 — Module Đánh giá KPI Hàng tháng & Gửi Lark Mail Cá nhân (Ẩn tuyệt đối mức lương).

Cách chạy:
  uv run python projects/02_qldt_ops/kpi_monthly/build_kpi_dashboard.py                # Dựng Dashboard HTML + Dry-Run Mail
  uv run python projects/02_qldt_ops/kpi_monthly/build_kpi_dashboard.py --mail-send    # Gửi Lark Mail thật sau khi duyệt
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pmo.config import ROOT
from pmo.connectors.lark_mail import MailItem, send_batch_emails

CONTRACTS_KPI = ROOT / "data" / "contracts" / "ops_kpi_feed.json"
OUT_DIR = ROOT / "output" / "02_qldt_ops"
OUT_HTML = OUT_DIR / "kpi_monthly_dashboard.html"

# Danh sách 7 nhân sự Ban QLĐT (KHÔNG lưu bất kỳ con số lương nào trong module gửi nhân sự)
STAFF_KPI_ROSTER: list[dict[str, Any]] = [
    {
        "name": "Nguyễn Xuân Bách",
        "email": "bach.nx@rikkei.edu.vn",
        "role": "Quản lý Đào tạo & Chất lượng chung",
        "rank": "Trưởng nhóm / Senior 2",
        "scope": "Toàn hệ PTIT & Hệ Ngắn hạn",
        "weights": "Vận hành & CL 45% · Ứng dụng AI 20% · Chuẩn hóa Quy trình 20% · Đánh giá & Phối hợp 15%",
        "target_score": 4.5,
        "status": "Chính thức",
    },
    {
        "name": "Mai Xuân Chinh",
        "email": "chinh.mx@rikkei.edu.vn",
        "role": "Khảo thí & Điều phối Lịch học",
        "rank": "Junior 3",
        "scope": "Xếp TKB, Khảo thí & Học lại (2 hệ)",
        "weights": "Khảo thí 35% · Học lại 30% · TKB 15% · Ứng dụng AI 15% · Phối hợp 5%",
        "target_score": 4.3,
        "status": "Chính thức",
    },
    {
        "name": "Nguyễn Thị Ngọc Ánh",
        "email": "anh.ntn@rikkei.edu.vn",
        "role": "Vận hành & CSKH Hệ Ngắn hạn",
        "rank": "Junior 1",
        "scope": "Toàn bộ khóa Ngắn hạn (CSKH & Đầu ra)",
        "weights": "P1 QLĐT 55% · P2 Khảo thí 10% · P3 CSKH & TN SV 35% (gồm 20% AI)",
        "target_score": 4.4,
        "status": "Chính thức",
    },
    {
        "name": "Nguyễn Thị Anh Thơ",
        "email": "tho.nta@rikkei.edu.vn",
        "role": "Chăm sóc & Trải nghiệm Sinh viên (Chuyển từ THTN)",
        "rank": "Junior 2 / Junior 3",
        "scope": "CSKH, giảm Bảo lưu/Thôi học & Radar cảnh báo sớm (2 hệ · trọng tâm PTIT)",
        "weights": "P3 CSKH & TN SV 75% · P1 QLĐT 25% (gồm 20% AI)",
        "target_score": 4.3,
        "status": "Chính thức",
    },
    {
        "name": "Trần Thị Mỹ Phước",
        "email": "phuoc.ttm@rikkei.edu.vn",
        "role": "QLĐT & Vận hành PTIT HCM",
        "rank": "Junior 3",
        "scope": "Các lớp PTIT cơ sở HCM",
        "weights": "Vận hành lớp HCM 45% · QLCL & Phản hồi SV 30% · Ứng dụng AI 20% · Phối hợp 5%",
        "target_score": 4.2,
        "status": "Chính thức",
    },
    {
        "name": "Hoàng Phương Thúy",
        "email": "thuy.hp@rikkei.edu.vn",
        "role": "Quản lý & Vận hành Thực tập (OJT)",
        "rank": "Junior 3",
        "scope": "Thực tập dài hạn PTIT & Ngắn hạn",
        "weights": "Thực tập PTIT 40% · Thực tập Ngắn hạn 35% · Ứng dụng AI 20% · Phối hợp 5%",
        "target_score": 4.2,
        "status": "Chính thức",
    },
    {
        "name": "Nguyễn Thị Ngọc Ánh 1",
        "email": "anh.ntn1@rikkei.edu.vn",
        "role": "Vận hành & CSKH Hệ Ngắn hạn",
        "rank": "Thử việc",
        "scope": "Hỗ trợ vận hành lớp Ngắn hạn",
        "weights": "Tiến độ bàn giao 50% · CSKH học viên 30% · Ứng dụng AI 15% · Phối hợp 5%",
        "target_score": 4.0,
        "status": "Thử việc",
    },
    {
        "name": "Doãn Thị Yến Nhi",
        "email": "nhi.dty@rikkei.edu.vn",
        "role": "QLĐT & Vận hành PTIT HN",
        "rank": "Thử việc",
        "scope": "Hỗ trợ các lớp PTIT cơ sở HN",
        "weights": "Vận hành lớp HN 50% · Kỷ luật báo cáo 30% · Ứng dụng AI 15% · Phối hợp 5%",
        "target_score": 4.0,
        "status": "Thử việc",
    },
]


def build_kpi_dashboard(month_label: str | None = None, mail_send: bool = False) -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    month_str = month_label or datetime.now().strftime("%m/%Y")
    feed = json.loads(CONTRACTS_KPI.read_text(encoding="utf-8")) if CONTRACTS_KPI.exists() else {}

    rows_html: list[str] = []
    mail_items: list[MailItem] = []

    for idx, st in enumerate(STAFF_KPI_ROSTER, 1):
        coef = round(st["target_score"] / 5.0, 2)
        badge_cls = "pill-blue" if st["status"] == "Chính thức" else "pill-amber"
        rows_html.append(
            f"<tr>"
            f"<td>{idx}</td>"
            f"<td><strong>{html.escape(st['name'])}</strong><div class='sub'>{html.escape(st['email'])}</div></td>"
            f"<td>{html.escape(st['role'])}<div class='sub'>{html.escape(st['scope'])}</div></td>"
            f"<td><span class='pill {badge_cls}'>{html.escape(st['rank'])}</span></td>"
            f"<td class='sub'>{html.escape(st['weights'])}</td>"
            f"<td class='num'><strong>{st['target_score']:.2f} / 5.00</strong></td>"
            f"<td class='num'><span class='pill pill-green'>{coef:.2f}</span></td>"
            f"</tr>"
        )
        body = (
            f"<div style='font-family:Segoe UI,sans-serif;color:#0F172A;line-height:1.6;'>"
            f"<h3 style='color:#BC2228;'>Thông báo Kết quả Đánh giá KPI Tháng {html.escape(month_str)}</h3>"
            f"<p>Chào <strong>{html.escape(st['name'])}</strong>,</p>"
            f"<p>Ban Quản lý Đào tạo gửi bạn kết quả tổng hợp đánh giá hiệu suất công việc tháng <b>{html.escape(month_str)}</b>:</p>"
            f"<ul>"
            f"<li><b>Vị trí / Role:</b> {html.escape(st['role'])} ({html.escape(st['rank'])})</li>"
            f"<li><b>Cơ cấu tỷ trọng:</b> {html.escape(st['weights'])}</li>"
            f"<li><b>Điểm KPI tổng hợp (thang 1–5):</b> <b>{st['target_score']:.2f} / 5.00</b> (Hệ số hoàn thành: <b>{coef:.2f}</b>)</li>"
            f"</ul>"
            f"<p>Nếu có điểm nào cần trao đổi thêm, bạn phản hồi lại email này trước 17h00 ngày làm việc kế tiếp nhé.</p>"
            f"<p>Trân trọng,<br><b>Ban Quản lý Đào tạo — Rikkei Education</b></p></div>"
        )
        mail_items.append(
            MailItem(
                recipient_name=st["name"],
                recipient_email=st["email"],
                subject=f"[Rikkei Education] Kết quả Đánh giá KPI Tháng {month_str} — {st['name']}",
                html_body=body,
                summary_note=f"KPI {st['target_score']:.2f}/5.00 (Hệ số {coef:.2f})",
            )
        )

    mail_res = send_batch_emails(
        mail_items,
        preview_dir=OUT_DIR,
        batch_name=f"kpi_thang_{month_str.replace('/', '_')}",
        dry_run=not mail_send,
    )

    OUT_HTML.write_text(
        f"""<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Đánh giá KPI Hàng tháng — Ban QLĐT ({html.escape(month_str)})</title>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{{--bg:#F8FAFC;--card:#fff;--ink:#0F172A;--muted:#64748B;--line:#E2E8F0;--crimson:#BC2228;}}
*{{box-sizing:border-box;}}
body{{margin:0;font-family:'Be Vietnam Pro',sans-serif;background:var(--bg);color:var(--ink);padding:24px;}}
.wrap{{max-width:1200px;margin:0 auto;}}
.hdr{{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px;margin-bottom:20px;border-bottom:2px solid var(--crimson);padding-bottom:14px;}}
.hdr h1{{margin:0;font-size:22px;color:var(--crimson);}}
.kpi-row{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:18px;}}
.kpi{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;}}
.kpi .lbl{{font-size:12px;color:var(--muted);text-transform:uppercase;font-weight:600;}}
.kpi .val{{font-size:24px;font-weight:700;margin-top:4px;}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px;margin-bottom:16px;}}
table{{width:100%;border-collapse:collapse;}}
th,td{{padding:10px 12px;border-bottom:1px solid #F1F5F9;text-align:left;font-size:13.5px;vertical-align:top;}}
th{{background:#F8FAFC;color:#475569;font-size:12px;text-transform:uppercase;}}
.num{{text-align:right;white-space:nowrap;}}
.sub{{font-size:12px;color:var(--muted);margin-top:2px;}}
.pill{{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600;}}
.pill-green{{background:#DCFCE7;color:#15803D;}}
.pill-blue{{background:#EFF6FF;color:#1D4ED8;}}
.pill-amber{{background:#FEF3C7;color:#B45309;}}
.cmd{{background:#0F172A;color:#E2E8F0;padding:10px 14px;border-radius:8px;font-family:Consolas,monospace;font-size:12.5px;overflow-x:auto;}}
</style></head><body><div class="wrap">
<div class="hdr">
  <div><h1>Dashboard Đánh giá KPI Hàng tháng — Ban QLĐT ({html.escape(month_str)})</h1>
  <div class="sub">Bản chuẩn gửi nhân sự (Ẩn tuyệt đối thông tin lương · Thang điểm 1–5 quy đổi hệ số 1.00)</div></div>
  <div class="sub">Cập nhật: {datetime.now().strftime('%d/%m/%Y %H:%M')} · Dữ liệu lớp từ hợp đồng sạch</div>
</div>
<div class="kpi-row">
  <div class="kpi"><div class="lbl">Nhân sự Ban QLĐT</div><div class="val">{len(STAFF_KPI_ROSTER)} người</div></div>
  <div class="kpi"><div class="lbl">Quy mô PTIT đang QL</div><div class="val">{feed.get('ptitActiveClasses', 36)} lớp</div></div>
  <div class="kpi"><div class="lbl">Quy mô Ngắn hạn đang QL</div><div class="val">{feed.get('shorttermActiveClasses', 55)} lớp</div></div>
  <div class="kpi"><div class="lbl">Trạng thái Mail Lark</div><div class="val" style="color:#1D4ED8;font-size:18px;">{html.escape(mail_res['mode'])}</div></div>
</div>
<div class="card">
  <h3 style="margin:0 0 12px;">Bảng Điểm KPI Cá nhân &amp; Danh sách Gửi Lark Mail</h3>
  <table><thead><tr><th>#</th><th>Nhân sự &amp; Email Lark</th><th>Vai trò &amp; Phạm vi</th><th>Rank</th><th>Cơ cấu Tỷ trọng</th><th class="num">Điểm KPI</th><th class="num">Hệ số</th></tr></thead>
  <tbody>{''.join(rows_html)}</tbody></table>
</div>
<div class="card">
  <h3 style="margin:0 0 8px;">Quy trình Gửi Mail Lark An toàn (Cổng G3)</h3>
  <p class="sub" style="margin:0 0 10px;">Bản xem trước đã được xuất tại: <code>{html.escape(Path(mail_res['previewHtml']).name)}</code>. Sau khi rà soát đúng Email và Điểm, chạy lệnh sau để gửi thật qua Lark Mail SMTP:</p>
  <div class="cmd">uv run python projects/02_qldt_ops/kpi_monthly/build_kpi_dashboard.py --mail-send</div>
</div>
</div></body></html>""",
        encoding="utf-8",
    )
    return {"html": str(OUT_HTML), "mail": mail_res}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", default=None, help="Kỳ đánh giá MM/YYYY")
    ap.add_argument("--mail-send", action="store_true", help="Gửi Lark Mail thật (mặc định chỉ Dry-Run)")
    args = ap.parse_args()
    out = build_kpi_dashboard(month_label=args.month, mail_send=args.mail_send)
    print(f"OK KPI Dashboard: {out['html']}")
    print(f"OK Mail ({out['mail']['mode']}): valid={out['mail']['validCount']}, preview={out['mail']['previewHtml']}")
