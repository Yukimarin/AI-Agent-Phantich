# -*- coding: utf-8 -*-
"""Hồi quy 16/11/2026: đơn vị % trong PTIT_Chiso.xlsx phải quyết định theo CẢ SHEET.

Lỗi lịch sử:
 1. Sheet KS25_QTKD_AI_Agent nhập tỷ lệ 0–1 (0.1522) ⇒ báo cáo hiện 0.15% thay vì 15.22%.
 2. Bản vá đầu tiên quy đổi TỪNG Ô (0 < v <= 1 ⇒ ×100) làm hỏng 15 ô ở các sheet % (0.5% ⇒ 50%).
"""
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "agents" / "common"))
from excel_units import sheet_scale, to_percent  # noqa: E402


def _ws(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    for r, vals in enumerate(rows, start=5):
        for c, v in enumerate(vals, start=4):
            ws.cell(r, c, v)
    return ws


def test_ratio_sheet_scaled_to_percent():
    ws = _ws([[0.1522, 0.0217, 0.087], [0.2, 0, 0.25]])
    assert sheet_scale(ws) == 100.0
    assert to_percent(ws, 0.1522) == 15.22


def test_percent_sheet_small_value_not_inflated():
    ws = _ws([[0.5, 2.63, 33.33], [0, 1.0, 12.5]])
    assert sheet_scale(ws) == 1.0
    assert to_percent(ws, 0.5) == 0.5
    assert to_percent(ws, 1.0) == 1.0


def test_empty_or_zero_sheet():
    ws = _ws([[0, 0, 0]])
    assert sheet_scale(ws) == 1.0
