"""Dữ liệu gốc của một kỳ phải đến từ CÙNG một lần lấy.

Lỗi gốc (09/10/2026): `pmo run --refresh` bị timeout khi gọi lms_list_course_classes của
HN-K26-QTKD1 → G1 FAIL (đúng). Chạy lại không --refresh thì lister lấy được mã SSK102 hiện hành,
nhưng raw của mã đó đã có sẵn trong kho từ ngày 08/10 → dùng cache cũ, trộn với 27 lớp-môn
lấy ngày 09/10, và gate ✅ ĐẠT vì "Độ mới dữ liệu" chỉ xét manifest.dataAt.

Quy tắc: chênh lệch thời điểm ghi giữa file raw cũ nhất và mới nhất > MAX_RAW_SPREAD_HOURS ⇒ FAIL,
liệt kê lớp-môn lệch để lấy lại.
"""
import os
import time

from pmo.data_agent import raw_name
from pmo.gates import g1_data
from pmo.gates.base import FAIL, PASS
from pmo.warehouse import Snapshot

IDS = ["6ab5e3dd2fbc7e0fab150308", "6ab5e40b2fbc7e0fab150584"]


def _snap(tmp_path, ages_h):
    s = Snapshot("2026-W41", base=tmp_path)
    s.write_json("registry.json", [
        {"className": f"L{i}", "courseCode": "C1", "courseClassId": cid, "tracked": True}
        for i, cid in enumerate(IDS)])
    now = time.time()
    for cid, age in zip(IDS, ages_h):
        p = s.write_json(raw_name(cid), {"students": [{"code": "A"}]})
        os.utime(p, (now - age * 3600, now - age * 3600))
    return s


def _check(checks):
    return next(c for c in checks if c.name.startswith("Dữ liệu gốc cùng một lần lấy"))


def test_raw_lech_ngay_la_fail(tmp_path):
    c = _check(g1_data.run(_snap(tmp_path, [24.5, 0])))
    assert c.status == FAIL
    assert any("L0/C1" in i for i in c.items)


def test_raw_cung_lan_lay_la_pass(tmp_path):
    assert _check(g1_data.run(_snap(tmp_path, [0.1, 0]))).status == PASS
