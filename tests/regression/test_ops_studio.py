"""Harness Gate G0/G3: Kiểm định Dự án con 2 (KPI tháng ẩn lương + Chấm công ngắn hạn đọc cả Mentor ngoài)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_mod(rel_path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_kpi_dashboard_has_zero_salary_leak():
    mod = _load_mod("projects/02_qldt_ops/kpi_monthly/build_kpi_dashboard.py", "kpi_dash")
    res = mod.build_kpi_dashboard(month_label="12/2026", mail_send=False)
    html_text = Path(res["html"]).read_text(encoding="utf-8")
    for forbidden_salary in ("5.300.000", "16.000.000", "12.000.000", "11.000.000", "9.000.000"):
        assert forbidden_salary not in html_text, f"Lộ con số lương {forbidden_salary} trên KPI Dashboard gửi nhân sự!"
    assert res["mail"]["mode"] == "DRY_RUN"
    assert res["mail"]["validCount"] == 8


def test_shortterm_timesheet_parses_external_mentors_and_deduplicates():
    mod = _load_mod("projects/02_qldt_ops/timesheet_shortterm/build_timesheet.py", "ts_dash")
    sample = [
        {"date": "2026-12-02", "slot": "19:00-21:00", "class_name": "FE-K5", "mentor": "Nguyễn Văn A", "role": "Giảng viên chính", "email": "a@rikkei.edu.vn", "hours": 2.0},
        {"date": "2026-12-02", "slot": "19:00-21:00", "class_name": "FE-K5", "mentor": "Nguyễn Văn A", "role": "Giảng viên chính", "email": "a@rikkei.edu.vn", "hours": 2.0},  # trùng
        {"date": "2026-12-04", "slot": "19:00-21:00", "class_name": "DATA-K3", "mentor": "Trần Mentor Ngoài", "role": "Mentor ngoài", "email": "ngoai@gmail.com", "hours": 2.5},
    ]
    agg = mod.parse_tkb_tong_rows(sample)
    assert agg["totalMentors"] == 2
    assert agg["externalMentors"] == 1
    assert agg["totalSessions"] == 2
    assert agg["totalHours"] == 4.5
    assert agg["duplicatesRemoved"] == 1
