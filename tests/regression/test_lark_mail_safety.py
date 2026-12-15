"""Harness Gate G3: Kiểm định an toàn bộ gửi Lark Mail SMTP (Dry-Run mặc định & chặn email sai)."""
from __future__ import annotations

from pathlib import Path

from pmo.connectors.lark_mail import MailItem, send_batch_emails, validate_batch


def test_validate_batch_catches_bad_email_and_duplicates(tmp_path: Path):
    items = [
        MailItem("Nguyễn Văn A", "a@rikkei.edu.vn", "KPI T12", "<p>OK</p>"),
        MailItem("Nguyễn Văn B", "khong-phai-email", "KPI T12", "<p>Bad</p>"),
        MailItem("Nguyễn Văn A (trùng)", "a@rikkei.edu.vn", "KPI T12", "<p>Dup</p>"),
    ]
    valid, errors = validate_batch(items)
    assert len(valid) == 1
    assert len(errors) == 2


def test_send_batch_emails_dry_run_never_connects_smtp_and_writes_preview(tmp_path: Path):
    items = [
        MailItem("Mai Xuân Chinh", "chinh.mx@rikkei.edu.vn", "Đánh giá KPI T12/2026", "<p>Điểm: 4.5/5</p>", summary_note="KPI 4.5/5"),
    ]
    res = send_batch_emails(items, preview_dir=tmp_path, batch_name="test_kpi", dry_run=True)
    assert res["mode"] == "DRY_RUN"
    assert res["sent"] == 0
    assert res["validCount"] == 1
    assert Path(res["previewHtml"]).exists()
    assert Path(res["previewJson"]).exists()
