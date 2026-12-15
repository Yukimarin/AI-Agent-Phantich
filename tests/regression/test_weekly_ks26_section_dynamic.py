# -*- coding: utf-8 -*-
"""Hồi quy 2026-10-05: mục 3.2 KS26 (từng môn theo lớp) trong weekly_director_report từng là HTML ghi cứng,
nên khi pipeline có số mới thì báo cáo không cập nhật. Mục này phải sinh hoàn toàn từ result.json."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import weekly_latest_blocks as wlb  # noqa: E402


def _row(cls, code, cc, bt, el):
    return {"className": cls, "courseCode": code, "courseName": code, "teacherName": "GV", "campus": "HN",
            "cohort": "K26", "major": "CNTT", "totalStudents": 29, "badge": "Báo động", "badgeEmoji": "🚨",
            "cc": {"percent": cc, "count": 1}, "bt": {"percent": bt, "count": 1}, "el": {"percent": el, "count": 1}}


def test_section_32_renders_from_result_json(tmp_path, monkeypatch):
    p = tmp_path / "output" / "2099-W01"
    (p / "m1_chi_so_lop").mkdir(parents=True)
    (p / "run_report.md").write_text("Gate ✅ ĐẠT", encoding="utf-8")
    rows = [_row("HN-KS26-CNTT4", "IT108-K26", 34.48, 27.59, 44.83), _row("HN-KS26-CNTT4", "SKL01", 1.11, 2.22, 3.33)]
    (p / "m1_chi_so_lop" / "result.json").write_text(json.dumps({"classes": rows}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    out = wlb.build_ks26_multicourse_html()

    for v in ("34.48%", "27.59%", "44.83%", "1.11%", "2.22%", "3.33%", "2099-W01"):
        assert v in out
    for el_id in ("ks26-cards-container", "ks26-subject-tables-container", "ks26-flat-table-container", "ks26-subject-filters"):
        assert f'id="{el_id}"' in out
    assert 'data-subject="IT108"' in out and 'data-subject="SKL01"' in out


def test_generator_has_no_hardcoded_ks26_section():
    src = (Path(__file__).resolve().parents[2] / "scripts" / "generate_weekly_director_dashboard.py").read_text(encoding="utf-8")
    assert "{ks26_multicourse_html}" in src
    assert 'id="ks26-flat-table-container"' not in src  # khối markup ghi cứng cũ đã bị loại bỏ (JS vẫn tham chiếu id)
