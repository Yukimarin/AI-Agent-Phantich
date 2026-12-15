# -*- coding: utf-8 -*-
"""Mục 3.3 KS26 (chẩn đoán lớp): số lấy từ M4 result.json, lời nhận định từ nhan_dinh.json.

Nhận định do AI viết cho MỘT lần lấy dữ liệu. Nếu số liệu đã được lấy lại (dataAt khác) mà vẫn
hiện nhận định cũ thì người đọc sẽ thấy lời bình không khớp số ⇒ phải hiện cảnh báo.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import weekly_latest_blocks as wlb  # noqa: E402

CLS = {"className": "HN-K26-QTKD3", "campus": "HN", "major": "QTKD", "totalStudents": 44, "pattern": "Cấp lớp",
       "courses": [{"courseCode": "SSK102", "courseName": "SSK102", "teacherName": "GV A", "badge": "Báo động",
                    "totalStudents": 44, "cc": {"percent": 38.64, "count": 17}, "bt": {"percent": 22.73, "count": 10},
                    "el": {"percent": 20.45, "count": 9}, "gapViolators": {"cc": 6, "bt": 4, "el": 3}}],
       "flaggedCourses": ["SSK102"], "distinctViolators": 22, "multiCourseStudents": [], "tripleInOneCourse": [],
       "absentAllSessions": [], "tempCodeViolators": [],
       "rosterGaps": [{"code": "RK2600064", "name": "X", "missingFrom": ["Ngoại ngữ"], "presentIn": ["SSK102"],
                       "violatesIn": ["SSK102:cc"]}]}


def _setup(tmp_path, monkeypatch, nd_data_at):
    p = tmp_path / "output" / "2099-W01"
    (p / "m1_chi_so_lop").mkdir(parents=True)
    (p / "m4_chan_doan_lop").mkdir(parents=True)
    (p / "run_report.md").write_text("Gate ✅ ĐẠT", encoding="utf-8")
    (p / "m1_chi_so_lop" / "result.json").write_text("{}", encoding="utf-8")
    (p / "m4_chan_doan_lop" / "result.json").write_text(json.dumps({"classes": [CLS]}), encoding="utf-8")
    (p / "m4_chan_doan_lop" / "nhan_dinh.json").write_text(json.dumps({
        "dataAt": nd_data_at, "author": "AI", "overview": ["Tổng quan X"],
        "classes": {"HN-K26-QTKD3": {"headline": "H", "problems": ["Vấn đề P"], "causes": ["Nguyên nhân C"],
                                     "actions": [{"task": "Rút SV", "owner": "Giáo vụ", "due": "10/10"}]}}}),
        encoding="utf-8")
    w = tmp_path / "data" / "warehouse" / "2099-W01"
    w.mkdir(parents=True)
    (w / "manifest.json").write_text(json.dumps({"stages": {"fetch": {"dataAt": "T1"}}}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)


def test_section_33_renders_numbers_and_text(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, "T1")
    out = wlb.build_ks26_diagnosis_html()
    for v in ("38.64%", "6 lệch DS", "RK2600064", "Vấn đề P", "Nguyên nhân C", "Rút SV", "Tổng quan X", 'id="ks26-diagnosis"'):
        assert v in out
    assert "cần cập nhật lại nhận định" not in out


def test_section_33_warns_when_insight_stale(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, "T0")
    assert "cần cập nhật lại nhận định" in wlb.build_ks26_diagnosis_html()
