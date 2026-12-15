"""Harness Gate G0: Kiểm định tầng Hợp đồng Dữ liệu (data/03_contracts/) dùng chung giữa 2 dự án con."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = ROOT / "data" / "03_contracts"


def test_bi_monthly_history_contract_schema():
    fp = CONTRACTS_DIR / "bi_monthly_history.json"
    assert fp.exists(), f"Thiếu hợp đồng lịch sử tháng/năm: {fp}"
    d = json.loads(fp.read_text(encoding="utf-8"))
    assert "monthly" in d and len(d["monthly"]) >= 12, "bi_monthly_history.json phải có ít nhất 12 tháng"
    assert "yearly" in d and len(d["yearly"]) >= 3, "bi_monthly_history.json phải có chuỗi tổng hợp theo năm (2024–2026)"
    for row in d["monthly"]:
        for key in ("period", "ptitActive", "shorttermActive", "retentionPct", "avgEligPct"):
            assert key in row, f"Thiếu trường {key} trong monthly row: {row}"


def test_ops_kpi_feed_contract_clean_and_no_salary_leak():
    fp = CONTRACTS_DIR / "ops_kpi_feed.json"
    assert fp.exists(), f"Thiếu hợp đồng cho Dự án con 2: {fp}"
    raw = fp.read_text(encoding="utf-8")
    d = json.loads(raw)
    assert d.get("ptitActiveClasses", 0) > 0
    assert d.get("shorttermActiveClasses", 0) > 0
    assert "5.300.000" not in raw and "16.000.000" not in raw, "ops_kpi_feed.json không được chứa dữ liệu lương"


def test_bi_feed_contract_exists_and_compact():
    fp = CONTRACTS_DIR / "bi_feed.json"
    assert fp.exists(), f"Thiếu hợp đồng cho Dự án con 1: {fp}"
    assert fp.stat().st_size <= 64_000, "bi_feed.json phải gọn <= 64KB để 0-scan"
    d = json.loads(fp.read_text(encoding="utf-8"))
    assert d.get("enrolledTotal", 0) >= 4000
    assert len(d.get("ptitActive20", [])) == 20
