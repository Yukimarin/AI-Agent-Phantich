# -*- coding: utf-8 -*-
"""Nhận diện đơn vị số liệu theo TOÀN SHEET của PTIT_Chiso.xlsx.

Bối cảnh: đa số sheet nhập % dạng 0–100 (15.22), riêng vài sheet (vd KS25_QTKD_AI_Agent)
nhập tỷ lệ 0–1 (0.1522). Không được quy đổi từng ô (0.5% thật sẽ thành 50%),
mà phải quyết định 1 lần cho cả sheet: max(sheet) <= 1 ⇒ sheet dạng tỷ lệ ⇒ ×100.
"""

_CACHE = {}


def sheet_scale(ws, min_row=5, min_col=4):
    key = (id(ws.parent), ws.title)
    if key in _CACHE:
        return _CACHE[key]
    mx = 0.0
    for row in ws.iter_rows(min_row=min_row, min_col=min_col, values_only=True):
        for v in row:
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v > mx:
                mx = v
    scale = 100.0 if 0 < mx <= 1.0 else 1.0
    _CACHE[key] = scale
    return scale


def to_percent(ws, value):
    """Chuyển 1 ô về thang 0–100 theo đơn vị của cả sheet."""
    return round(float(value) * sheet_scale(ws), 2)
