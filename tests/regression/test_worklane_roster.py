# -*- coding: utf-8 -*-
"""Hồi quy 2026-10-05 (yêu cầu người dùng): kiểm toán Worklane
- loại Đinh Thành Nam, Nguyễn Huyền Trang, Ngô Quang Huấn khỏi hệ thống;
- Leader không tính vào danh sách nhân sự và tổng giờ phòng ban;
- khối Ngoại ngữ: Tiếng Anh (Đỗ Hà Khanh, Võ Thị Ngọc Giàu, Huỳnh Thị Kim Khánh, Nguyễn Hồng Nhung), Tiếng Nhật (Nguyễn Thu Uyên)."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_audit():
    sys.modules.setdefault("openpyxl", types.ModuleType("openpyxl"))  # chỉ cần roster, không đọc Excel
    spec = importlib.util.spec_from_file_location("audit_wl", ROOT / "agents" / "audit" / "audit_worklane_performance.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_excluded_staff_not_in_database():
    db = _load_audit().load_staff_database()
    names = {v["name"] for v in db.values()}
    assert not names & {
        "Đinh Thành Nam", "Nguyễn Huyền Trang", "Ngô Quang Huấn",
        "Lê Thị Đỏ", "Nguyễn Thị Tươi", "Nguyễn Thị Hồng Minh"
    }


def test_mai_xuan_chinh_transferred_to_qldt():
    db = _load_audit().load_staff_database()
    chinh = db.get("mai xuân chinh")
    assert chinh is not None
    assert chinh["group"] == "Khối QLCLĐT Hà Nội"
    assert "Hồ Xuân Hùng" not in chinh.get("leader", "")


def test_oct_01_27_excludes_company_trip_dates():
    mod = _load_audit()
    assert "oct_01_27" in mod.WEEKLY_PERIODS
    _, workdays, _, _, _ = mod.WEEKLY_PERIODS["oct_01_27"]
    trip_dates = {"2026-10-20", "2026-10-21", "2026-10-22", "2026-10-23"}
    assert not (set(workdays) & trip_dates)
    assert workdays[0] == "2026-10-01" and workdays[-1] == "2026-10-27"
    assert len(workdays) == 15


def test_foreign_language_subjects():
    db = _load_audit().load_staff_database()
    subj = {v["name"]: v.get("subject") for v in db.values() if v["group"] == "Khối Ngoại ngữ và KNM"}
    for n in ("Đỗ Hà Khanh", "Võ Thị Ngọc Giàu", "Huỳnh Thị Kim Khánh", "Nguyễn Hồng Nhung"):
        assert subj.get(n) == "Tiếng Anh", n
    assert subj.get("Nguyễn Thu Uyên") == "Tiếng Nhật"


def test_leaders_split_out_of_totals():
    src = (ROOT / "agents" / "audit" / "audit_worklane_performance.py").read_text(encoding="utf-8")
    assert 'results = {k: v for k, v in results.items() if v["role"] != "Leader"}' in src
    assert src.index('if v["role"] != "Leader"') < src.index("total_declared_all =")
    gen = (ROOT / "agents" / "audit" / "generate_audit_dashboard.py").read_text(encoding="utf-8")
    assert "currentData.leader_details" in gen


def test_roster_config_and_g4_gate():
    import json
    from pmo.gates import g4_ui
    from pmo.warehouse import Snapshot

    cfg_path = ROOT / "config" / "worklane_roster.json"
    assert cfg_path.exists()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert "lê thị đỏ" in cfg["excludedStaff"]
    assert cfg["staffRoster"]["mai xuân chinh"]["group"] == "Khối QLCLĐT Hà Nội"

    snap = Snapshot("2026-W44")
    checks = g4_ui.run(snap)
    assert all(c.status != "fail" for c in checks)


def test_publisher_vietnamese_report_structure():
    from pmo import publisher
    assert (publisher.REGULAR_HTML_DIR / "00_Cong_Tong_Hop_Toan_Vien.html").exists()
    assert (publisher.REGULAR_HTML_DIR / "01_Bao_Cao_Giao_Ban_Dao_Tao_Tuan.html").exists()
    assert (publisher.REGULAR_HTML_DIR / "02_Kiem_Toan_Hieu_Suat_Nhan_Su_Worklane.html").exists()
    # Không để lẫn file khác định dạng trong HTML_Dashboards và Excel_Xlsx
    html_exts = {p.suffix.lower() for p in publisher.REGULAR_HTML_DIR.iterdir() if p.is_file()}
    assert html_exts <= {".html"}
    xlsx_exts = {p.suffix.lower() for p in publisher.ADHOC_XLSX_DIR.iterdir() if p.is_file()}
    assert xlsx_exts <= {".xlsx"}
