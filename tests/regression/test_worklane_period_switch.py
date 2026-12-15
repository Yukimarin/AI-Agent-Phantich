# -*- coding: utf-8 -*-
"""Hồi quy 2026-10-05: đổi kỳ trên worklane_staff_audit.html (vd. tuần 28/09–02/10) mà ma trận công suất
và các thẻ tổng không đổi, vì JS ánh xạ cứng mọi kỳ về 'august' và ma trận thiếu kỳ week_28_02."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_capacity_matrix_uses_selected_period_key():
    src = (ROOT / "agents" / "audit" / "generate_audit_dashboard.py").read_text(encoding="utf-8")
    assert "capacityMatrixData[periodKey]" in src
    assert "? 'september' : 'august'" not in src


def test_matrix_builder_covers_every_dropdown_period():
    gen = (ROOT / "agents" / "audit" / "generate_audit_dashboard.py").read_text(encoding="utf-8")
    import re
    select = gen.split('id="periodSelect"')[1].split("</select>")[0]
    dropdown = set(re.findall(r'<option value="([^"]+)"', select))
    comp = (ROOT / "agents" / "audit" / "compute_worklane_comparisons.py").read_text(encoding="utf-8")
    periods = set(re.findall(r'"(\w+)"', comp.split("AUDIT_PERIODS =")[1].split("]")[0]))
    assert dropdown <= periods, f"Kỳ trong dropdown chưa có ma trận: {dropdown - periods}"
