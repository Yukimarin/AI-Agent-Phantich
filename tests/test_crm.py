"""Kiểm thử cho Cổng Tra cứu Học tập Sinh viên (student_lookup_app) & Student 360°."""
from __future__ import annotations

import json
import re
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from pmo.config import ROOT
from pmo.crm import STUDENTS_360_PATH, excel_exporter
from pmo.crm.student_builder import (
    BUNDLE_JS_PATH,
    STANDALONE_LOOKUP_HTML_PATH,
    normalize_semester,
    strip_accents,
)
from student_lookup_app.server import create_server


def test_strip_accents_vietnamese():
    assert strip_accents("Nguyễn Tuấn Dũng") == "nguyen tuan dung"
    assert strip_accents("Đào Trường Sơn") == "dao truong son"


def test_normalize_semester_variants():
    assert normalize_semester("Kỳ III | Kỳ II | Kỳ I", "IT102", "C", "MySQL", "KS24") == ("Học kỳ I", 10)
    assert normalize_semester("Kì I - QTKDS", "MK101", "Marketing", "MySQL", "KS25") == ("Học kỳ I", 10)
    assert normalize_semester("Kỳ IV | Bonus", "IT214", "Microservices", "MySQL", "KS24") == ("Học kỳ IV", 40)
    assert normalize_semester("KS26", "IT206-K26", "Prompting", "LMS (LIVE)", "KS26") == ("Học kỳ I — KS26 (Đang học)", 10)
    assert normalize_semester("KS26", "IT206-K26", "Prompting", "LMS (LIVE)", "KS25") == ("Học ghép KS26 (Đang học)", 60)
    assert normalize_semester("Backend", "BE-101", "CSDL", "MySQL", "KS24") == ("Chuyên ngành (Backend / DevOps)", 45)
    assert normalize_semester("", "JPN205-K25", "[JPN205-K25] - Tiếng Nhật 2", "MySQL", "KS25") == ("Học kỳ II", 20)
    assert normalize_semester("Module 01 - Frontend fundamental | Module I", "TSU-FE-ES", "FE", "MySQL", "KS24") == ("Học kỳ I", 10)


def test_students_360_and_bundle_built():
    assert STUDENTS_360_PATH.exists(), "Chưa build data/crm/students_360.json"
    assert BUNDLE_JS_PATH.exists(), "Chưa build student_lookup_app/data/students_bundle.js"
    assert STANDALONE_LOOKUP_HTML_PATH.exists(), "Chưa build student_lookup_app/Tra_Cuu_Sinh_Vien.html"
    standalone_text = STANDALONE_LOOKUP_HTML_PATH.read_text(encoding="utf-8")
    assert "window.__STUDENT_LOOKUP_BUNDLE__=" in standalone_text
    assert 'id="studentModal"' in standalone_text
    assert "class=\"modal-overlay\"" in standalone_text
    assert "uv run python" not in standalone_text
    assert "Mo_Tra_Cuu_Sinh_Vien.bat" not in standalone_text
    data = json.loads(STUDENTS_360_PATH.read_text(encoding="utf-8"))
    stats = data["stats"]
    assert stats["total"] > 1000
    assert stats["byCohort"].get("KS24", 0) > 100
    assert stats["byCohort"].get("KS25", 0) > 100
    assert stats["byCohort"].get("KS26", 0) > 300

    by_uid = {s["uid"]: s for s in data["students"]}
    assert "B25DTCN274" in by_uid
    assert len(by_uid["B25DTCN274"]["courses"]) >= 13
    assert all("semesterGroup" in c and "semesterOrder" in c for c in by_uid["B25DTCN274"]["courses"])

    assert "PTIT-HN-098" in by_uid
    assert by_uid["PTIT-HN-098"]["cohortTag"] in ("K24 → KS25", "")

    assert "B26DTCN068" in by_uid
    b26 = by_uid["B26DTCN068"]
    assert b26["hasLiveLms"] is True
    assert any(c.get("courseClassId") for c in b26["courses"])


def test_report_hub_all_links_resolve():
    hub_path = ROOT / "output" / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "HTML_Dashboards" / "Report_Hub.html"
    assert hub_path.exists(), "Chưa có Report_Hub.html"
    content = hub_path.read_text(encoding="utf-8")
    hrefs = re.findall(r"href:\s*'([^']+)'|href=\"([^\"]+)\"", content)
    resolved_count = 0
    for h1, h2 in hrefs:
        link = (h1 or h2).strip()
        if not link or link.startswith("http") or link.startswith("$"):
            continue
        target = (hub_path.parent / link).resolve()
        assert target.exists(), f"Liên kết trong Report_Hub.html không tồn tại: {link} -> {target}"
        resolved_count += 1
    assert resolved_count >= 54


def test_separated_lookup_server_and_realtime_lms(tmp_path: Path):
    data_tmp = tmp_path / "students_360_test.json"
    shutil.copyfile(STUDENTS_360_PATH, data_tmp)
    notes_tmp = tmp_path / "advisor_notes_test.json"
    bundle_tmp = tmp_path / "bundle_test.js"

    def mock_lms_fetcher(ccid: str):
        return {
            "courseClass": {
                "courseClassId": ccid,
                "className": "HN-KS26-CNTT2",
                "courseName": "Mock Live Course",
                "plannedSessions": 12,
            },
            "students": [
                {
                    "studentCode": "B26DTCN068",
                    "studentId": "mock-id",
                    "fullName": "Mock Student",
                    "absence": {"rate": 1.5, "absentSessions": 0, "excusedSessions": 1, "attendedSessions": 11, "plannedSessions": 12},
                    "homework": {"rate": 100.0},
                    "elearning": {"rate": 100.0},
                    "learning": {
                        "source": "LIVE",
                        "absenceRate": 1.5,
                        "homeworkMissingRate": 0.0,
                        "elearningLateCount": 0,
                        "rpoint": {"totalScore": 99.5, "isLocked": False, "examEligible": True, "recordedDate": "2026-11-25T23:50:00.000Z"},
                    },
                }
            ],
        }

    srv, _state = create_server(
        host="127.0.0.1",
        port=0,
        data_path=data_tmp,
        notes_path=notes_tmp,
        bundle_path=bundle_tmp,
        lms_fetcher=mock_lms_fetcher,
    )
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"

        # 1. GET / -> Light UI, Modal semester view, không có offcanvas hay hướng dẫn code
        with urllib.request.urlopen(f"{base}/") as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "Tra cứu Học tập Sinh viên" in html
            assert "semesterGroup" in html
            assert 'id="studentModal"' in html
            assert "modal-overlay" in html
            assert "offcanvas" not in html.lower()
            assert "uv run python" not in html
            assert "Báo cáo Thường xuyên" not in html

        # 2. GET /api/bootstrap -> KHÔNG chứa reports
        with urllib.request.urlopen(f"{base}/api/bootstrap") as resp:
            assert resp.status == 200
            boot = json.loads(resp.read().decode("utf-8"))
            assert len(boot["students"]) > 1000
            assert "reports" not in boot

        # 3. Các endpoint báo cáo nội bộ đã tách -> 404
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{base}/files/regular/00_Trang_Chu_Tong_Quan.html")
        assert exc_info.value.code == 404

        # 4. GET /api/student/B25DTCN274
        with urllib.request.urlopen(f"{base}/api/student/B25DTCN274") as resp:
            assert resp.status == 200
            st = json.loads(resp.read().decode("utf-8"))
            assert st["studentCode"] == "B25DTCN274"
            assert len(st["courses"]) >= 13
            assert all("semesterGroup" in c for c in st["courses"])

        # 5. POST /api/student/B26DTCN068/refresh-lms (Realtime LMS AI mock)
        req_refresh = urllib.request.Request(f"{base}/api/student/B26DTCN068/refresh-lms", data=b"", method="POST")
        with urllib.request.urlopen(req_refresh) as resp:
            assert resp.status == 200
            ref = json.loads(resp.read().decode("utf-8"))
            assert ref["ok"] is True
            assert ref["updatedCourses"] >= 1
            refreshed_courses = [c for c in ref["student"]["courses"] if c.get("courseClassId")]
            assert all(c["rpoint"] == 99.5 and c["absenceRate"] == 1.5 for c in refreshed_courses)
            assert ref["student"].get("lastRealtimeRefresh")
            assert bundle_tmp.exists()

        # 6. POST & DELETE notes CRUD
        req_post = urllib.request.Request(
            f"{base}/api/student/B25DTCN274/notes",
            data=json.dumps({"author": "TestAdvisor", "tag": "Tư vấn học tập", "content": "Đã trao đổi với SV"}).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_post) as resp:
            assert resp.status == 201
            created = json.loads(resp.read().decode("utf-8"))
            assert len(created["notes"]) == 1
            note_id = created["notes"][0]["id"]

        req_del = urllib.request.Request(f"{base}/api/student/B25DTCN274/notes/{note_id}", method="DELETE")
        with urllib.request.urlopen(req_del) as resp:
            assert resp.status == 200
            after_del = json.loads(resp.read().decode("utf-8"))
            assert after_del["notes"] == []
        # 7. GET /api/student/B25DTCN274/export.xlsx -> đúng form mẫu QLĐT
        with urllib.request.urlopen(f"{base}/api/student/B25DTCN274/export.xlsx") as resp:
            assert resp.status == 200
            raw_xlsx = resp.read()
            assert len(raw_xlsx) > 4000
            import io
            import openpyxl
            wb_st = openpyxl.load_workbook(io.BytesIO(raw_xlsx))
            ws_st = wb_st.active
            assert "HỒ SƠ HỌC VỤ & ĐÁNH GIÁ CHI TIẾT KẾT QUẢ HỌC TẬP:" in (ws_st["A1"].value or "")
            assert ws_st["A3"].value == "Mã sinh viên (LMS / QLĐT):"
            assert "I. BẢNG CHI TIẾT TÌNH TRẠNG" in (ws_st["A8"].value or "")
            assert ws_st["A9"].value == "STT"
            assert ws_st["F9"].value == "Tỷ lệ đi học (%)"
            assert ws_st["G9"].value == "Tỷ lệ BTVN (%)"
            assert ws_st["H9"].value == "Tỷ lệ E-Learning (%)"
            assert ws_st["J9"].value == "KẾT QUẢ"

        # 8. POST /api/export-list.xlsx -> Sheet 00 Tổng hợp + các Sheet Danh sách nợ môn theo khóa
        req_exp_list = urllib.request.Request(
            f"{base}/api/export-list.xlsx",
            data=json.dumps({"uids": ["B25DTCN274", "PTIT-HN-098", "B26DTCN068"]}).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_exp_list) as resp:
            assert resp.status == 200
            raw_list_xlsx = resp.read()
            wb_list = openpyxl.load_workbook(io.BytesIO(raw_list_xlsx))
            assert "00_TONG_HOP_TOAN_KHOA" in wb_list.sheetnames
            ws0 = wb_list["00_TONG_HOP_TOAN_KHOA"]
            assert "BÁO CÁO THỐNG KÊ TÌNH HÌNH HỌC TẬP" in (ws0["A1"].value or "")
            assert ws0["B4"].value == "Hệ / Khóa Đào tạo"
    finally:
        srv.shutdown()
        srv.server_close()
