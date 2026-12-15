"""Golden set là ảnh chụp LMS FE tại MỘT NGÀY — không được đem so với dữ liệu ngày khác.

Lỗi gốc (06/10/2026): golden W41 do người dùng chụp FE ngày 05/10 (khớp 72/72 với bản lấy
08:18 sáng 06/10). Tối 06/10 lấy lại dữ liệu (đã có thêm buổi học/bài tập trong ngày) → G2 báo
19 "sai lệch" và chặn báo cáo, dù công thức không đổi từ 04/10. CC/EL chỉ tăng, BT đổi theo
số bài đến hạn → đó là biến động dữ liệu, không phải lỗi công thức.

Quy tắc: golden có `asOf` (ngày VN). Dữ liệu lấy cùng ngày → so sánh chặt (FAIL nếu lệch).
Khác ngày → WARN kèm danh sách chênh lệch tham khảo, không chặn. Golden thiếu `asOf` → so chặt
như cũ (an toàn mặc định).
"""
import json

from pmo.gates import g2_metrics
from pmo.gates.base import FAIL, PASS, WARN

ROW = {"className": "L1", "courseCode": "C1", "totalStudents": 10,
       "cc": {"count": 3}, "bt": {"count": 1}, "el": {"count": 2}}


def _write(tmp_path, monkeypatch, **extra):
    d = tmp_path / "golden"
    d.mkdir()
    g = {"period": "2026-W41", **extra,
         "items": [{"className": "L1", "courseCode": "C1", "cc_count": 2, "bt_count": 1, "el_count": 2}]}
    (d / "2026-W41.json").write_text(json.dumps(g), encoding="utf-8")
    monkeypatch.setattr(g2_metrics, "GOLDEN_DIR", d)


def test_golden_khac_ngay_chi_canh_bao(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, asOf="2026-10-05")
    c = g2_metrics._golden([ROW], "2026-W41", fetched_at="2026-10-06T14:44:29+00:00")
    assert c.status == WARN
    assert any("L1/C1 CC" in d for d in c.items)


def test_golden_cung_ngay_vn_lech_la_fail(tmp_path, monkeypatch):
    # 2026-10-05T18:00Z = 01:00 ngày 06/10 giờ VN → khác ngày; 2026-10-05T10:00Z = 17:00 ngày 05/10 → cùng ngày
    _write(tmp_path, monkeypatch, asOf="2026-10-05")
    c = g2_metrics._golden([ROW], "2026-W41", fetched_at="2026-10-05T10:00:00+00:00")
    assert c.status == FAIL
    c2 = g2_metrics._golden([ROW], "2026-W41", fetched_at="2026-10-05T18:00:00+00:00")
    assert c2.status == WARN


def test_golden_khong_co_asof_van_so_chat(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch)
    c = g2_metrics._golden([ROW], "2026-W41", fetched_at="2026-10-06T14:44:29+00:00")
    assert c.status == FAIL


def test_golden_cung_ngay_khop_la_pass(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, asOf="2026-10-05")
    row = {**ROW, "cc": {"count": 2}}
    c = g2_metrics._golden([row], "2026-W41", fetched_at="2026-10-05T10:00:00+00:00")
    assert c.status == PASS
