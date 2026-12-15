"""Harness Gate G0/G3: Kiểm định ranh giới 2 dự án con, kho tri thức dùng chung và khóa bảo mật .gitignore."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_subprojects_and_3tier_data_layout_exist():
    required_dirs = [
        ROOT / "knowledge",
        ROOT / "data" / "01_raw_inputs",
        ROOT / "data" / "02_clean_shared",
        ROOT / "data" / "03_contracts",
        ROOT / "projects" / "01_rikkei_bi" / "dist",
        ROOT / "projects" / "02_qldt_ops" / "kpi_monthly",
        ROOT / "projects" / "02_qldt_ops" / "timesheet_shortterm",
        ROOT / "projects" / "02_qldt_ops" / "sandbox_adhoc",
        ROOT / "projects" / "02_qldt_ops" / "outputs",
    ]
    for d in required_dirs:
        assert d.is_dir(), f"Thiếu thư mục kiến trúc bắt buộc: {d}"


def test_scoped_agents_and_compact_knowledge_docs():
    scoped_agents = [
        ROOT / "projects" / "01_rikkei_bi" / "AGENTS.md",
        ROOT / "projects" / "02_qldt_ops" / "AGENTS.md",
    ]
    for f in scoped_agents:
        assert f.exists(), f"Thiếu file quy tắc scoped: {f}"
        assert f.stat().st_size <= 4096, f"{f.name} phải gọn <= 4KB để tiết kiệm token"

    knowledge_docs = [
        ROOT / "knowledge" / "domain_ptit.md",
        ROOT / "knowledge" / "domain_shortterm.md",
        ROOT / "knowledge" / "domain_hr_kpi.md",
    ]
    for f in knowledge_docs:
        assert f.exists(), f"Thiếu tài liệu tri thức dùng chung: {f}"
        assert 200 <= f.stat().st_size <= 4096, f"{f.name} phải gọn 200B–4KB (0-scan)"


def test_gitignore_blocks_ops_outputs_and_raw_inputs():
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "projects/02_qldt_ops/outputs/" in gi, ".gitignore bắt buộc chặn projects/02_qldt_ops/outputs/"
    assert "data/01_raw_inputs/" in gi, ".gitignore bắt buộc chặn data/01_raw_inputs/"
