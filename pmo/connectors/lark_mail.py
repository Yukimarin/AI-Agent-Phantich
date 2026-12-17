"""Lark Mail SMTP Connector — Có Cổng Chặn An Toàn G3 (`dry_run=True` mặc định).

Cấu hình trong `.env` (chỉ cần khi chạy `--send` gửi thật):
  LARK_MAIL_USER=your.name@rikkei.edu.vn
  LARK_MAIL_APP_PASSWORD=<App Password từ Lark Mail>
  LARK_MAIL_SMTP_HOST=smtp.larksuite.com
  LARK_MAIL_SMTP_PORT=465
"""
from __future__ import annotations

import html
import json
import os
import re
import smtplib
from dataclasses import asdict, dataclass
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Iterable

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass
class MailItem:
    recipient_name: str
    recipient_email: str
    subject: str
    html_body: str
    attachment_path: str | None = None
    summary_note: str = ""


def validate_batch(items: Iterable[MailItem]) -> tuple[list[MailItem], list[str]]:
    """Cổng G3: Kiểm tra email hợp lệ, chống gửi nhầm/thiếu đính kèm trước khi chạy."""
    valid: list[MailItem] = []
    errors: list[str] = []
    seen_pairs: set[tuple[str, str]] = set()
    for idx, it in enumerate(items, 1):
        em = (it.recipient_email or "").strip().lower()
        if not EMAIL_RE.match(em):
            errors.append(f"Dòng #{idx} ({it.recipient_name}): Email không hợp lệ '{it.recipient_email}'")
            continue
        if it.attachment_path and not Path(it.attachment_path).exists():
            errors.append(f"Dòng #{idx} ({it.recipient_name}): Thiếu file đính kèm '{it.attachment_path}'")
            continue
        pair = (em, it.subject.strip())
        if pair in seen_pairs:
            errors.append(f"Dòng #{idx} ({it.recipient_name}): Trùng người nhận & tiêu đề '{em}'")
            continue
        seen_pairs.add(pair)
        valid.append(it)
    return valid, errors


def send_batch_emails(
    items: list[MailItem],
    preview_dir: Path,
    batch_name: str = "lark_mail_batch",
    dry_run: bool = True,
) -> dict:
    """Xuất 1 bản xem trước mới nhất trong `_mail_previews/` (tự ghi đè, không sinh file rác); chỉ gửi thật khi `dry_run=False`."""
    out_prev = preview_dir / "_mail_previews"
    out_prev.mkdir(parents=True, exist_ok=True)
    valid, errors = validate_batch(items)
    preview_json = out_prev / f"{batch_name}_preview_latest.json"
    preview_html = out_prev / f"{batch_name}_preview_latest.html"

    # Luôn xuất bản xem trước để kiểm toán & đối chiếu
    preview_json.write_text(
        json.dumps(
            {
                "batch": batch_name,
                "mode": "DRY_RUN" if dry_run else "LIVE_SEND",
                "generatedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "validCount": len(valid),
                "errorCount": len(errors),
                "errors": errors,
                "items": [asdict(x) for x in valid],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    rows_html = []
    for idx, x in enumerate(valid, 1):
        att = Path(x.attachment_path).name if x.attachment_path else "—"
        rows_html.append(
            f"<tr><td>{idx}</td><td><strong>{html.escape(x.recipient_name)}</strong></td>"
            f"<td><code>{html.escape(x.recipient_email)}</code></td>"
            f"<td>{html.escape(x.subject)}</td><td>{html.escape(x.summary_note)}</td>"
            f"<td>{html.escape(att)}</td></tr>"
        )
    err_block = (
        f"<div style='background:#FEF2F2;border:1px solid #FECACA;padding:12px;border-radius:8px;color:#991B1B;margin-bottom:14px;'>"
        f"<strong>Cảnh báo lỗi ({len(errors)}):</strong><ul>"
        + "".join(f"<li>{html.escape(e)}</li>" for e in errors)
        + "</ul></div>"
        if errors
        else ""
    )
    preview_html.write_text(
        f"""<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8"><title>Xem trước Gửi Mail Lark — {html.escape(batch_name)}</title>
<style>body{{font-family:'Segoe UI',sans-serif;background:#F8FAFC;color:#0F172A;margin:24px;}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #E2E8F0;border-radius:10px;overflow:hidden;}}
th,td{{padding:10px 12px;border-bottom:1px solid #F1F5F9;text-align:left;font-size:13.5px;}}
th{{background:#F8FAFC;color:#475569;font-size:12px;text-transform:uppercase;}}
.badge{{display:inline-block;padding:3px 10px;border-radius:999px;font-weight:700;font-size:12px;background:#EFF6FF;color:#1D4ED8;}}
</style></head><body>
<h2>Bảng Kiểm tra Trước Khi Gửi Mail Lark <span class="badge">{'XEM TRƯỚC (DRY-RUN)' if dry_run else 'ĐÃ GỬI THẬT'}</span></h2>
<p>Thời điểm: {datetime.now().strftime('%d/%m/%Y %H:%M')} · Hợp lệ: <b>{len(valid)}</b> · Lỗi: <b>{len(errors)}</b></p>
{err_block}
<table><thead><tr><th>#</th><th>Người nhận</th><th>Email Lark</th><th>Tiêu đề</th><th>Tóm tắt nội dung</th><th>Đính kèm</th></tr></thead>
<tbody>{''.join(rows_html)}</tbody></table></body></html>""",
        encoding="utf-8",
    )

    if dry_run or errors:
        return {
            "mode": "DRY_RUN" if dry_run else "BLOCKED_BY_ERRORS",
            "sent": 0,
            "validCount": len(valid),
            "errors": errors,
            "previewHtml": str(preview_html),
            "previewJson": str(preview_json),
        }

    # LIVE SEND via Lark SMTP SSL
    user = os.environ.get("LARK_MAIL_USER", "").strip()
    pwd = os.environ.get("LARK_MAIL_APP_PASSWORD", "").strip()
    host = os.environ.get("LARK_MAIL_SMTP_HOST", "smtp.larksuite.com").strip()
    port = int(os.environ.get("LARK_MAIL_SMTP_PORT", "465"))
    if not user or not pwd:
        raise RuntimeError("Thiếu LARK_MAIL_USER hoặc LARK_MAIL_APP_PASSWORD trong .env để gửi mail thật.")

    sent = 0
    with smtplib.SMTP_SSL(host, port, timeout=30) as server:
        server.login(user, pwd)
        for it in valid:
            msg = EmailMessage()
            msg["Subject"] = it.subject
            msg["From"] = user
            msg["To"] = it.recipient_email
            msg.set_content("Vui lòng xem nội dung email bằng trình duyệt hỗ trợ HTML.")
            msg.add_alternative(it.html_body, subtype="html")
            if it.attachment_path:
                p = Path(it.attachment_path)
                msg.add_attachment(
                    p.read_bytes(),
                    maintype="application",
                    subtype="octet-stream",
                    filename=p.name,
                )
            server.send_message(msg)
            sent += 1

    return {
        "mode": "LIVE_SEND",
        "sent": sent,
        "validCount": len(valid),
        "errors": [],
        "previewHtml": str(preview_html),
        "previewJson": str(preview_json),
    }
