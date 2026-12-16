"""Harness Gate G0/G3: Kiểm định cấu trúc gọn 1 output/ + 1 data/ + 0 thư mục output trùng trong projects/."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_unified_single_output_and_data_layout():
    required_dirs = [
        ROOT / "knowledge",
        ROOT / "data" / "inputs",
        ROOT / "data" / "contracts",
        ROOT / "output" / "01_rikkei_bi",
        ROOT / "output" / "02_qldt_ops",
        ROOT / "output" / "03_chuyen_de_va_tai_lieu",
        ROOT / "projects" / "01_rikkei_bi",
        ROOT / "projects" / "02_qldt_ops" / "kpi_monthly",
        ROOT / "projects" / "02_qldt_ops" / "timesheet_shortterm",
        ROOT / "projects" / "02_qldt_ops" / "sandbox_adhoc",
    ]
    for d in required_dirs:
        assert d.is_dir(), f"Thiếu thư mục chuẩn: {d}"

    # CẤM tuyệt đối tạo thư mục output/dist trùng lặp bên trong projects/ hoặc data/
    forbidden_dups = [
        ROOT / "projects" / "01_rikkei_bi" / "dist",
        ROOT / "projects" / "02_qldt_ops" / "outputs",
        ROOT / "data" / "01_raw_inputs",
        ROOT / "data" / "02_clean_shared",
        ROOT / "data" / "03_contracts",
    ]
    for d in forbidden_dups:
        assert not d.exists(), f"Phát hiện thư mục trùng lặp gây rác: {d}"


def test_scoped_agents_and_compact_knowledge_docs():
    for f in (ROOT / "projects" / "01_rikkei_bi" / "AGENTS.md", ROOT / "projects" / "02_qldt_ops" / "AGENTS.md"):
        assert f.exists() and f.stat().st_size <= 4096
    for f in (ROOT / "knowledge" / "domain_ptit.md", ROOT / "knowledge" / "domain_shortterm.md", ROOT / "knowledge" / "domain_hr_kpi.md"):
        assert f.exists() and 200 <= f.stat().st_size <= 4096


def test_gitignore_blocks_ops_outputs_and_tkb_inputs():
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "output/02_qldt_ops/" in gi, ".gitignore bắt buộc chặn output/02_qldt_ops/"
    assert "data/inputs/tkb_tong/" in gi, ".gitignore bắt buộc chặn data/inputs/tkb_tong/"
