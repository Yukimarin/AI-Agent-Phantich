"""Bài học khóa bằng test cho báo cáo legacy (Agent 1 / giao ban tuần).

Lỗi/yêu cầu gốc 05/10/2026: KS25 HCM bắt đầu môn mới Agile Scrum → KHÔNG được so sánh tăng/giảm
với môn trước, chỉ hiển thị số liệu. Đồng thời KS26 chỉ lấy số liệu PMO của kỳ có gate ✅ ĐẠT
("❌ KHÔNG ĐẠT" cũng chứa chữ "ĐẠT" — không được khớp nhầm).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import weekly_latest_blocks as wlb  # noqa: E402


def _agent1(tmp_path: Path, entries: dict) -> Path:
    p = tmp_path / "agent1_output.json"
    p.write_text(json.dumps({"classes_by_course": entries}, ensure_ascii=False), encoding="utf-8")
    return p


def test_mon_moi_agile_khong_hien_thi_tang_giam(tmp_path, monkeypatch):
    entries = {
        "HCM-K25-CNTT7_KS25_Agile": {"norm_name": "HCM-K25-CNTT7", "sheet": "KS25_Agile", "instructor": "GV A",
                                     "scores": [0.0, 0.0, 2.33], "diff": 5.0,
                                     "anomaly_status": "NEW_COURSE_NO_COMPARE"},
    }
    monkeypatch.setattr(wlb, "AGENT1_JSON", str(_agent1(tmp_path, entries)))
    out = wlb.build_latest_academic_html()
    assert "Môn mới — chỉ hiển thị số liệu" in out
    assert "2.33%" in out
    assert "▲" not in out and "▼" not in out


def test_mon_dang_hoc_van_hien_thi_bien_dong(tmp_path, monkeypatch):
    entries = {
        "HN-K25-CNTT1_KS25_Phantichthietkehethong": {"norm_name": "HN-K25-CNTT1", "sheet": "KS25_Phantichthietkehethong",
                                                     "instructor": "GV B", "scores": [10.0, 5.0, 3.0], "diff": 1.2,
                                                     "anomaly_status": "STABLE"},
    }
    monkeypatch.setattr(wlb, "AGENT1_JSON", str(_agent1(tmp_path, entries)))
    assert "▲ +1.20%" in wlb.build_latest_academic_html()


def test_ks26_bo_qua_ky_khong_dat_gate(tmp_path, monkeypatch):
    for period, status in (("2026-W41", "❌ KHÔNG ĐẠT"), ("2026-W40", "✅ ĐẠT — mọi gate bắt buộc đã qua")):
        d = tmp_path / "output" / period / "m1_chi_so_lop"
        d.mkdir(parents=True)
        (d / "result.json").write_text("{}", encoding="utf-8")
        (tmp_path / "output" / period / "run_report.md").write_text(f"- Trạng thái: **{status}**", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert wlb._latest_pmo_period().name == "2026-W40"
