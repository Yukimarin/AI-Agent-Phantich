"""Hợp nhất dữ liệu học tập sinh viên 3 khóa (KS24, KS25, KS26) thành data/crm/students_360.json."""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from pmo.config import CONFIG_DIR, ROOT, WAREHOUSE_DIR
from pmo.crm import CRM_DATA_DIR, STUDENTS_360_PATH

BUNDLE_JS_PATH = ROOT / "student_lookup_app" / "data" / "students_bundle.js"
STATIC_LOOKUP_HTML_PATH = ROOT / "student_lookup_app" / "static" / "index.html"
LEGACY_CRM_HTML_PATH = ROOT / "pmo" / "crm" / "static" / "index.html"
STANDALONE_LOOKUP_HTML_PATH = ROOT / "student_lookup_app" / "Tra_Cuu_Sinh_Vien.html"



def normalize_semester(
    raw_semester: str,
    course_code: str,
    course_name: str,
    source: str,
    student_cohort: str,
) -> tuple[str, int]:
    """Chuẩn hóa học kỳ thành nhóm hiển thị rõ ràng và thứ tự sắp xếp."""
    src_up = (source or "").upper()
    raw = (raw_semester or "").strip()
    raw_up = raw.upper()
    code_up = (course_code or "").upper()
    name_low = (course_name or "").lower()

    if src_up.startswith("LMS") or raw_up == "KS26":
        if raw_up == "KS26":
            if student_cohort == "KS26":
                return "Học kỳ I — KS26 (Đang học)", 10
            return "Học ghép KS26 (Đang học)", 60

    # Tìm kỳ La Mã nhỏ nhất xuất hiện trong chuỗi (khớp IV, III, II, I chính xác)
    candidates: list[tuple[int, str]] = []
    if re.search(r"(?:K[ỲÌ]|MODULE)\s*(?:I(?!I|V)|0?1\b)", raw_up):
        candidates.append((10, "Học kỳ I"))
    if re.search(r"(?:K[ỲÌ]|MODULE)\s*(?:II(?!I)|0?2\b)", raw_up):
        candidates.append((20, "Học kỳ II"))
    if re.search(r"(?:K[ỲÌ]|MODULE)\s*(?:III|0?3\b)", raw_up):
        candidates.append((30, "Học kỳ III"))
    if re.search(r"(?:K[ỲÌ]|MODULE)\s*(?:IV|0?4\b)", raw_up):
        candidates.append((40, "Học kỳ IV"))
    if candidates:
        order, label = min(candidates, key=lambda x: x[0])
        return label, order

    if "BACKEND" in raw_up or "DEVOPS" in raw_up:
        return "Chuyên ngành (Backend / DevOps)", 45

    if "ITTTRK303" in code_up or "thực tập học kỳ ii" in name_low:
        return "Học kỳ II", 20
    if re.search(r"^(?:JPN|ENG)1\d*", code_up):
        return "Học kỳ I", 10
    if re.search(r"^(?:JPN|ENG)2\d*", code_up):
        return "Học kỳ II", 20
    if re.search(r"^(?:JPN|ENG)3\d*", code_up):
        return "Học kỳ III", 30
    if "reactjs" in name_low or "nextjs" in name_low:
        return "Học kỳ II", 20

    return "Môn bổ trợ / Khác", 80


def write_bundle_js(payload: dict[str, Any], bundle_js_path: Path = BUNDLE_JS_PATH) -> None:
    """Xuất bundle JS và đồng bộ bản HTML độc lập (self-contained) mở trực tiếp không cần server."""
    bundle_js_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = bundle_js_path.with_suffix(".js.tmp")
    js_assign = "window.__STUDENT_LOOKUP_BUNDLE__=" + json.dumps(
        payload, ensure_ascii=False, separators=(",", ":")
    ) + ";"
    tmp.write_text(js_assign, encoding="utf-8")
    tmp.replace(bundle_js_path)

    # Đồng bộ giao diện chuẩn Modal sang pmo/crm/static/index.html và xuất bản 1-file độc lập
    if STATIC_LOOKUP_HTML_PATH.exists() and bundle_js_path.resolve() == BUNDLE_JS_PATH.resolve():
        tpl = STATIC_LOOKUP_HTML_PATH.read_text(encoding="utf-8")
        if LEGACY_CRM_HTML_PATH.parent.exists():
            LEGACY_CRM_HTML_PATH.write_text(tpl, encoding="utf-8")
        safe_js = js_assign.replace("</script>", "<\\/script>")
        standalone_html = tpl.replace(
            '<script src="../data/students_bundle.js" onerror="window.__BUNDLE_REL1_FAIL__=true"></script>',
            f"<script>{safe_js}</script>",
        )
        STANDALONE_LOOKUP_HTML_PATH.write_text(standalone_html, encoding="utf-8")


def strip_accents(text: str) -> str:
    """Chuyển chuỗi tiếng Việt về dạng không dấu, viết thường để tìm kiếm tức thì."""
    if not text:
        return ""
    s = str(text).replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", s).strip().lower()


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _to_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, (datetime, date)):
        return val.isoformat()[:10]
    return str(val).strip()


def _latest_lms_period() -> tuple[str | None, Path | None]:
    if not WAREHOUSE_DIR.exists():
        return None, None
    periods = sorted(
        (p.name for p in WAREHOUSE_DIR.iterdir() if p.is_dir() and (p / "raw" / "lms").is_dir()),
        reverse=True,
    )
    if not periods:
        return None, None
    return periods[0], WAREHOUSE_DIR / periods[0] / "raw" / "lms"


def _infer_cohort_from_classes(class_rows: list[dict[str, Any]], student_code: str, courses: list[dict[str, Any]]) -> tuple[str, str]:
    """Xác định khóa chính (KS24 / KS25 / KS26) và nhãn chuyển khóa nếu có."""
    active_cls = [c["class_code"] for c in class_rows if c.get("is_active") == 1 and "ĐC" not in (c.get("class_code") or "").upper()]
    all_cls = [c["class_code"] for c in class_rows if c.get("class_code")]
    code_up = (student_code or "").upper()
    has_k23 = "K23" in code_up or any("K23" in x.upper() for x in all_cls)
    has_k24 = "PTIT-HN-" in code_up or "PTIT-HCM-" in code_up or any("K24" in x.upper() or "KS24" in x.upper() for x in all_cls)
    has_k25 = code_up.startswith("B25") or any("K25" in x.upper() or "KS25" in x.upper() for x in all_cls)
    has_k26 = code_up.startswith("B26") or code_up.startswith("RK26") or any("K26" in x.upper() or "KS26" in x.upper() for x in all_cls)

    joined_active = " ".join(active_cls).upper()
    joined_all = " ".join(all_cls).upper()

    # Check course class history when student_class lacks major class
    course_cls_joined = " ".join(str(c.get("className") or "") for c in courses).upper()

    if "KS26" in joined_active or "K26" in joined_active or (has_k26 and not has_k25 and not has_k24):
        cohort = "KS26"
    elif "KS25" in joined_active or "K25" in joined_active or (has_k25 and "KS24" not in joined_active):
        cohort = "KS25"
    elif "KS24" in joined_active or "K24" in joined_active:
        cohort = "KS24"
    elif "KS25" in course_cls_joined or "K25" in course_cls_joined or has_k25:
        cohort = "KS25"
    elif "KS24" in course_cls_joined or "K24" in course_cls_joined or has_k24:
        cohort = "KS24"
    elif has_k26:
        cohort = "KS26"
    elif "KS25" in joined_all or "K25" in joined_all:
        cohort = "KS25"
    elif "KS24" in joined_all or "K24" in joined_all:
        cohort = "KS24"
    else:
        cohort = "Khác"

    tag = ""
    if has_k23 and cohort == "KS24":
        tag = "K23 → KS24"
    elif (has_k24 or "KS24" in course_cls_joined) and cohort == "KS25":
        tag = "K24 → KS25"
    elif has_k25 and cohort == "KS26":
        tag = "K25 → KS26"
    return cohort, tag


def _load_mysql_students(warnings: list[str]) -> dict[str, dict[str, Any]]:
    """Đọc toàn bộ SV K24/K25 (+ K23 học ghép) từ MySQL 3307."""
    try:
        common_dir = str(ROOT / "agents" / "common")
        if common_dir not in sys.path:
            sys.path.insert(0, common_dir)
        from import_and_sync_db import ensure_mysql_started
        if not ensure_mysql_started():
            warnings.append("Không khởi động được MySQL 3307; chỉ nạp dữ liệu KS26 từ Warehouse.")
            return {}
        import mysql.connector
        conn = mysql.connector.connect(host="127.0.0.1", port=3307, user="root", database="qldt_el")
    except Exception as exc:
        warnings.append(f"Lỗi kết nối MySQL 3307 ({exc}); chỉ nạp dữ liệu KS26 từ Warehouse.")
        return {}

    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT id, student_code, full_name, phone, email, gender, date_of_birth,
               identity_card, status, location, created_at
        FROM students
    """)
    raw_students = cur.fetchall()

    cur.execute("""
        SELECT sc.student_id, sc.is_active, sc.status, sc.created_at,
               c.class_code, c.name AS class_name
        FROM student_class sc
        JOIN classes c ON sc.class_id = c.id
        ORDER BY sc.created_at ASC
    """)
    cls_by_sid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in cur.fetchall():
        cls_by_sid[r["student_id"]].append(r)

    cur.execute("""
        SELECT fr.id, fr.student_id, c.course_code, c.name AS course_name,
               cl.class_code AS class_name,
               fr.attendance, fr.homework, fr.elearning,
               fr.hackathon_1, fr.hackathon_2, fr.project, fr.retake_project,
               fr.rpoints, fr.pass, fr.status AS fr_status, fr.note,
               GROUP_CONCAT(DISTINCT s.name ORDER BY s.id SEPARATOR ' | ') AS semesters
        FROM final_results fr
        JOIN courses c ON fr.course_id = c.id
        LEFT JOIN classes cl ON fr.class_id = cl.id
        LEFT JOIN course_semester cs ON cs.courses_id = c.id
        LEFT JOIN semesters s ON cs.semesters_id = s.id
        GROUP BY fr.id
        ORDER BY fr.id ASC
    """)
    fr_by_sid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in cur.fetchall():
        fr_by_sid[r["student_id"]].append(r)

    conn.close()

    gender_map = {0: "Nam", 1: "Nữ"}
    profiles: dict[str, dict[str, Any]] = {}

    for st in raw_students:
        sid = st["id"]
        code = (st.get("student_code") or "").strip()
        class_rows = cls_by_sid.get(sid, [])
        raw_fr = fr_by_sid.get(sid, [])

        # Bỏ qua học viên hệ ngắn hạn/không có lớp hoặc kết quả PTIT K24-K26
        all_text = " ".join(
            [code]
            + [str(c.get("class_code") or "") for c in class_rows]
            + [str(r.get("class_name") or "") for r in raw_fr]
        ).upper()
        if not any(tag in all_text for tag in ("K24", "KS24", "K25", "KS25", "K26", "KS26", "PTIT-", "B25", "B26", "RK26")):
            continue

        courses: list[dict[str, Any]] = []
        for r in raw_fr:
            att = _to_float(r.get("attendance"))
            hw = _to_float(r.get("homework"))
            el_val = _to_float(r.get("elearning"))
            p_raw = _to_float(r.get("project"))
            p_retake = _to_float(r.get("retake_project"))
            best_proj = max([v for v in (p_raw, p_retake) if v is not None], default=None)
            pass_flag = r.get("pass")
            fr_status = str(r.get("fr_status") or "").strip()
            rp_val = _to_float(r.get("rpoints"))
            cls_nm = (r.get("class_name") or "").strip()
            c_cd = (r.get("course_code") or "").strip()
            # All courses in qldt_el MySQL dump concluded before Dec 2026 (current live courses are on LMS AI)
            if pass_flag == 1:
                result_label = "QUA MÔN"
                elig_val = True
                locked_val = True
            elif pass_flag == 0:
                result_label = "TRƯỢT / NỢ"
                elig_val = False
                locked_val = True
            else:
                if (att is not None and att >= 50.0) or (rp_val is not None and rp_val < 50.0):
                    result_label = "CHƯA ĐẠT (Kỳ cũ)"
                    pass_flag = 0
                    elig_val = False
                else:
                    result_label = "ĐÃ KẾT THÚC (Chờ duyệt KQ)"
                    elig_val = None
                locked_val = True

            att_clamped = round(max(0.0, 100.0 - att), 1) if att is not None else None
            el_info_str = (
                f"Trễ {int(abs(el_val))} bài"
                if (el_val is not None and el_val != 0)
                else ("Đủ (0 bài trễ)" if el_val is not None else "")
            )

            courses.append({
                "source": "MySQL",
                "semester": r.get("semesters") or "",
                "courseCode": c_cd,
                "courseName": (r.get("course_name") or "").strip(),
                "className": cls_nm,
                "teacherName": "",
                "absenceRate": round(att, 2) if att is not None else None,
                "attendanceRate": att_clamped,
                "homeworkRate": round(hw, 2) if hw is not None else None,
                "elearningRate": None,
                "elearningInfo": el_info_str,
                "hackathon1": _to_float(r.get("hackathon_1")),
                "hackathon2": _to_float(r.get("hackathon_2")),
                "project": best_proj,
                "retakeProject": p_retake,
                "rpoint": rp_val,
                "pass": pass_flag,
                "examEligible": elig_val,
                "isLocked": locked_val,
                "resultLabel": result_label,
                "note": (r.get("note") or "").strip(),
            })

        cohort, cohort_tag = _infer_cohort_from_classes(class_rows, code, courses)
        if cohort not in ("KS24", "KS25", "KS26"):
            continue

        cls_codes = [c["class_code"] for c in class_rows if c.get("class_code")]
        major_candidates = [c for c in cls_codes if not any(x in c.upper() for x in ("ENG", "JPN", "ĐC", "BẢO LƯU", "ĐÌNH CHỈ"))]
        main_class = major_candidates[-1] if major_candidates else (cls_codes[-1] if cls_codes else "")
        if not main_class and courses:
            # Fallback to last course class
            main_class = courses[-1]["className"]

        major = "QTKD" if ("QTKD" in all_text or "DTQT" in code.upper()) else "CNTT"
        campus = (st.get("location") or "").strip().upper()
        if not campus:
            campus = "HCM" if "HCM" in all_text else "HN"

        uid = code if code else f"SQL-{sid}"
        class_history = [
            {
                "classCode": c["class_code"],
                "status": c.get("status") or "",
                "isActive": bool(c.get("is_active")),
                "date": _to_str(c.get("created_at")),
            }
            for c in class_rows
        ]

        profiles[uid.upper()] = {
            "uid": uid,
            "studentId": str(sid),
            "studentCode": code,
            "fullName": (st.get("full_name") or "").strip(),
            "gender": gender_map.get(st.get("gender"), "Chưa rõ"),
            "dob": _to_str(st.get("date_of_birth")),
            "cccd": (st.get("identity_card") or "").strip(),
            "phone": (st.get("phone") or "").strip(),
            "email": (st.get("email") or "").strip(),
            "campus": campus,
            "major": major,
            "cohort": cohort,
            "cohorts": [cohort],
            "cohortTag": cohort_tag,
            "mainClass": main_class,
            "status": (st.get("status") or "").strip() or "ĐANG HỌC",
            "createdAt": _to_str(st.get("created_at")),
            "classHistory": class_history,
            "courses": courses,
        }

    return profiles


def _load_lms_course_meta(raw_dir: Path) -> dict[str, dict[str, Any]]:
    meta: dict[str, dict[str, Any]] = {}
    # 1. Config registry_seed.json
    seed_path = CONFIG_DIR / "registry_seed.json"
    if seed_path.exists():
        seed = json.loads(seed_path.read_text(encoding="utf-8"))
        for cls in seed.get("classes", []):
            cname = cls.get("className", "")
            cid = cls.get("classId", "")
            for ac in cls.get("assignedCourses", []):
                meta[ac["courseClassId"]] = {
                    "classId": cid,
                    "className": cname,
                    "courseCode": ac.get("courseCode", ""),
                    "courseName": ac.get("courseName", ""),
                    "teacherName": ac.get("teacherName", ""),
                }
    # 2. Live registry_*.json in warehouse (có cả môn mới nhất như IT206-K26, IT216-K26)
    for rfile in raw_dir.glob("registry_*.json"):
        items = json.loads(rfile.read_text(encoding="utf-8"))
        if isinstance(items, list):
            for ac in items:
                ccid = ac.get("courseClassId")
                if ccid:
                    prev = meta.get(ccid, {})
                    meta[ccid] = {
                        "classId": ac.get("classId") or prev.get("classId", ""),
                        "className": prev.get("className", ""),
                        "courseCode": ac.get("courseCode") or prev.get("courseCode", ""),
                        "courseName": ac.get("courseName") or prev.get("courseName", ""),
                        "teacherName": ac.get("teacherName") or prev.get("teacherName", ""),
                    }
    return meta


def _clean_course_title_key(name: str) -> str:
    s = re.sub(r"\[[^\]]*\]", " ", str(name or ""))
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"\s*[-–—]+\s*", " ", s)
    return strip_accents(s)


def _infer_semester_from_code_or_class(course_code: str, course_name: str, class_name: str) -> str:
    u = f"{course_code} {course_name} {class_name}".upper()
    if any(x in u for x in ("IT101", "IT102", "IT103A", "IT103B", "IT108", "ENG105", "JPN105", "SSK101", "SSK102", "SSK103", "MAN101", "ORIENTATION", "ITTTRK301-K24")):
        return "Kỳ I"
    if any(x in u for x in ("IT104", "IT105", "IT106", "IT201", "IT202", "IT205", "IT-206-K25", "IT206-K25", "IT-215", "SKL01", "SEL101", "IT216", "ITTTRK302")):
        return "Kỳ II"
    if any(x in u for x in ("IT203", "IT210", "IT211", "IT301", "IT-301", "DA301", "ITTTRK301-K25", "ITTTRK303")):
        return "Kỳ III"
    if any(x in u for x in ("IT212", "IT-212", "IT214")):
        return "Kỳ IV"
    return ""


def parse_lms_course_entry(
    st: dict[str, Any],
    *,
    ccid: str,
    class_id: str = "",
    class_name: str = "",
    course_code: str = "",
    course_name: str = "",
    teacher_name: str = "",
    planned: Any = None,
    semester: str = "KS26",
    has_hw_in_course: bool | None = None,
) -> dict[str, Any]:
    """Chuẩn hóa 1 bản ghi sinh viên từ payload lms_course_class_statistics."""
    abs_obj = st.get("absence") or {}
    hw_obj = st.get("homework") or {}
    el_obj = st.get("elearning") or {}
    learning = st.get("learning") or {}
    rp = learning.get("rpoint") or {}

    abs_rate = _to_float(learning.get("absenceRate"))
    if abs_rate is None:
        abs_rate = _to_float(abs_obj.get("rate"))
    hw_miss = _to_float(learning.get("homeworkMissingRate"))
    hw_done_rate = _to_float(hw_obj.get("rate"))
    if hw_miss is not None:
        hw_rate = round(max(0.0, min(100.0, 100.0 - hw_miss)), 2)
    elif hw_done_rate is not None and (hw_obj.get("total") or 0) > 0:
        hw_rate = round(hw_done_rate, 2)
    else:
        hw_rate = None
    if has_hw_in_course is False:
        hw_rate = None

    el_rate = _to_float(el_obj.get("rate"))
    el_late = learning.get("elearningLateCount")
    rp_score = _to_float(rp.get("totalScore"))
    is_locked = bool(rp.get("isLocked"))
    exam_elig = rp.get("examEligible")
    src = learning.get("source") or "LMS"
    rec_date = _to_str(rp.get("recordedDate"))
    code_up = (course_code or "").upper()
    cls_up = (class_name or "").upper()
    is_historical_cohort = ("K24" in code_up or "KS24" in cls_up) or (
        ("K25" in code_up or "KS25" in cls_up or "K25" in cls_up or code_up in ("SKL01-QLDT", "SKL01", "[IT2-215]"))
        and not any(act in code_up for act in ("IT-301", "IT301", "DA301", "ITTTRK301"))
    )
    is_finished_ks26 = code_up in (
        "ORIENTATION", "SKL01", "SSK101", "SSK102", "SSK103",
        "IT108-K26", "MAN101", "IT206-K26", "ENG105-K26", "JPN105-K26",
    )

    if exam_elig is True and (is_locked or is_finished_ks26):
        res_label = "ĐỦ ĐK THI (Chốt)"
    elif exam_elig is False and (is_locked or is_finished_ks26):
        res_label = "CẤM THI (Chốt)"
    elif is_locked or is_finished_ks26:
        res_label = "ĐÃ KẾT THÚC (Chờ điểm thi)"
    elif exam_elig is False:
        res_label = "NGUY CƠ CẤM THI"
    elif exam_elig is True:
        res_label = "ĐANG HỌC (Đủ ĐK tạm tính)"
    elif is_historical_cohort:
        res_label = "ĐÃ KẾT THÚC (Chờ duyệt KQ)"
    else:
        res_label = "ĐANG HỌC"

    att_rate = round(max(0.0, min(100.0, 100.0 - abs_rate)), 1) if abs_rate is not None else None
    if el_rate is not None:
        el_info = f"Trễ {el_late} buổi" if el_late else f"{el_rate:.0f}% đúng hạn"
    elif el_late:
        el_info = f"Trễ {el_late} buổi"
    else:
        el_info = ""

    return {
        "source": f"LMS ({src})",
        "semester": semester,
        "classId": class_id,
        "courseClassId": ccid,
        "courseCode": course_code or ccid[:8],
        "courseName": course_name,
        "className": class_name,
        "teacherName": teacher_name,
        "absenceRate": round(abs_rate, 2) if abs_rate is not None else None,
        "attendanceRate": att_rate,
        "absentSessions": abs_obj.get("absentSessions"),
        "excusedSessions": abs_obj.get("excusedSessions"),
        "attendedSessions": abs_obj.get("attendedSessions"),
        "plannedSessions": abs_obj.get("plannedSessions") or planned,
        "homeworkRate": hw_rate,
        "homeworkMissingRate": round(hw_miss, 2) if hw_miss is not None else None,
        "elearningRate": round(el_rate, 1) if el_rate is not None else None,
        "elearningInfo": el_info,
        "rpoint": rp_score,
        "examEligible": exam_elig,
        "isLocked": is_locked,
        "recordedDate": rec_date,
        "resultLabel": res_label,
        "note": f"Có mặt {abs_obj.get('attendedSessions', 0)}/{abs_obj.get('plannedSessions', planned or 0)} buổi",
    }


def _merge_lms_ks26(profiles: dict[str, dict[str, Any]], raw_dir: Path) -> None:
    """Hợp nhất toàn bộ dữ liệu KS26 từ LMS Warehouse (cả thống kê lớp học phần & bảng điểm transcript) vào profiles."""
    cc_meta_map = _load_lms_course_meta(raw_dir)

    # Map (classId, courseName_lower) -> course meta để phục hồi các môn SV đã bị xóa khỏi danh sách lớp học phần
    class_id_to_name: dict[str, str] = {}
    course_meta_by_cls_name: dict[tuple[str, str], dict[str, Any]] = {}
    for ccid, minfo in cc_meta_map.items():
        cid = minfo.get("classId") or ""
        cname = minfo.get("className") or ""
        c_title = (minfo.get("courseName") or "").strip().lower()
        if cid and cname:
            class_id_to_name[cid] = cname
        if cid and c_title:
            course_meta_by_cls_name[(cid, c_title)] = {**minfo, "courseClassId": ccid}

    for jfile in sorted(raw_dir.glob("*.json")):
        if jfile.name.startswith("registry_") or jfile.name.startswith("transcript_"):
            continue
        data = json.loads(jfile.read_text(encoding="utf-8"))
        cc = data.get("courseClass") or {}
        ccid = cc.get("courseClassId") or jfile.stem
        m_info = cc_meta_map.get(ccid, {})
        class_id = m_info.get("classId") or cc.get("classId") or ""
        class_name = cc.get("className") or m_info.get("className") or ""
        course_name = cc.get("courseName") or m_info.get("courseName") or ""
        course_code = m_info.get("courseCode") or ""
        teacher_name = m_info.get("teacherName") or ""
        planned = cc.get("plannedSessions")

        # Bỏ qua các lớp học phần tương lai chưa triển khai (0 buổi đã điểm danh và chưa có R-point)
        st_rows = data.get("students") or []
        has_any_activity = any(
            ((s.get("absence") or {}).get("attendedSessions") or 0) > 0
            or ((s.get("absence") or {}).get("absentSessions") or 0) > 0
            or ((s.get("absence") or {}).get("excusedSessions") or 0) > 0
            or ((s.get("learning") or {}).get("rpoint") is not None)
            for s in st_rows
        )
        if not has_any_activity and course_code in ("AI101", "DA101", "MKT101", "PRJ101", "IT216-K26"):
            continue

        for st in st_rows:
            code = (st.get("studentCode") or "").strip()
            lms_id = (st.get("studentId") or "").strip()
            full_name = (st.get("fullName") or "").strip()
            key = (code or lms_id).upper()
            if not key:
                continue

            has_hw_course = (_to_float((cc.get("homework") or {}).get("total")) or -1) != 0
            course_entry = parse_lms_course_entry(
                st,
                ccid=ccid,
                class_id=class_id,
                class_name=class_name,
                course_code=course_code,
                course_name=course_name,
                teacher_name=teacher_name,
                planned=planned,
                has_hw_in_course=has_hw_course,
            )

            if key in profiles:
                prof = profiles[key]
                prof["courses"].append(course_entry)
                if "KS26" not in prof["cohorts"]:
                    prof["cohorts"].append("KS26")
                if not prof["cohortTag"] and prof["cohort"] in ("KS24", "KS25"):
                    prof["cohortTag"] = f"{prof['cohort']} học ghép KS26"
            else:
                campus = "HCM" if class_name.upper().startswith("HCM") else "HN"
                major = "QTKD" if "QTKD" in class_name.upper() else "CNTT"
                profiles[key] = {
                    "uid": code or lms_id,
                    "studentId": lms_id,
                    "studentCode": code,
                    "fullName": full_name,
                    "gender": "Chưa rõ",
                    "dob": "",
                    "cccd": "",
                    "phone": "",
                    "email": "",
                    "campus": campus,
                    "major": major,
                    "cohort": "KS26",
                    "cohorts": ["KS26"],
                    "cohortTag": "",
                    "mainClass": class_name,
                    "status": "ĐANG HỌC",
                    "createdAt": "",
                    "classHistory": [{"classCode": class_name, "status": "ĐANG HỌC", "isActive": True, "date": ""}] if class_name else [],
                    "courses": [course_entry],
                }
            # Update mainClass for KS26 student to non-ENG/JPN class when available
            prof = profiles[key]
            if prof["cohort"] == "KS26" and class_name and not any(x in (course_code or "").upper() for x in ("ENG", "JPN")):
                prof["mainClass"] = class_name
                prof["major"] = "QTKD" if "QTKD" in class_name.upper() else "CNTT"

    # Hợp nhất thêm từ transcript_<classId>.json (Bổ sung điểm tổng kết & phục hồi các môn SV bị xóa khỏi lớp học phần như MAN101 của Đỗ Tiến Anh)
    for tfile in sorted(raw_dir.glob("transcript_*.json")):
        cid = tfile.stem.removeprefix("transcript_")
        cname = class_id_to_name.get(cid, "")
        tdata = json.loads(tfile.read_text(encoding="utf-8"))
        if not isinstance(tdata, list):
            continue
        for st_item in tdata:
            code = (st_item.get("studentCode") or "").strip()
            lms_id = (st_item.get("studentId") or "").strip()
            key = (code or lms_id).upper()
            if not key or key not in profiles:
                continue
            prof = profiles[key]
            existing_by_name = {
                (c.get("courseName") or "").strip().lower(): c
                for c in prof["courses"]
                if str(c.get("source") or "").upper().startswith("LMS")
            }
            for tc in st_item.get("courses") or []:
                c_title = (tc.get("courseName") or "").strip()
                c_title_low = c_title.lower()
                score_val = _to_float(tc.get("scoreWithBonus"))
                if score_val is None:
                    score_val = _to_float(tc.get("score"))
                approved = bool(tc.get("approved"))
                pass_bool = tc.get("pass")

                if c_title_low in existing_by_name:
                    ex = existing_by_name[c_title_low]
                    if score_val is not None:
                        ex["project"] = round(score_val, 2)
                    if approved and pass_bool is not None:
                        ex["pass"] = 1 if pass_bool else 0
                        ex["isLocked"] = True
                        if pass_bool:
                            ex["resultLabel"] = f"QUA MÔN ({score_val}đ)" if score_val is not None else "QUA MÔN"
                        else:
                            rp_note = f", Đủ ĐK thi RPoint={ex['rpoint']}" if ex.get("examEligible") is True else ""
                            ex["resultLabel"] = f"TRƯỢT / NỢ ({score_val}đ{rp_note})"
                    elif (approved or tc.get("status") == 2) and score_val is not None and score_val > 0:
                        ex["isLocked"] = True
                        ex["resultLabel"] = f"ĐÃ THI · CHỜ DUYỆT ({score_val}đ)"
                else:
                    # Môn học có trong bảng điểm lớp nhưng SV đã bị gỡ khỏi danh sách lớp học phần (courseClass)
                    minfo = course_meta_by_cls_name.get((cid, c_title_low), {})
                    c_code = minfo.get("courseCode") or "LMS"
                    t_name = minfo.get("teacherName") or ""
                    ccid_ref = minfo.get("courseClassId") or ""
                    status_tr = tc.get("status")
                    if approved and pass_bool is True:
                        r_lbl = f"QUA MÔN ({score_val}đ)" if score_val is not None else "QUA MÔN"
                        p_flag = 1
                        elig_flag = True
                        lk_flag = True
                    elif approved and pass_bool is False:
                        r_lbl = f"TRƯỢT / NỢ ({score_val}đ)" if score_val is not None else "TRƯỢT / NỢ"
                        p_flag = 0
                        elig_flag = False
                        lk_flag = True
                    elif (approved or status_tr == 2) and score_val is not None:
                        r_lbl = f"ĐÃ THI · CHỜ DUYỆT ({score_val}đ)" if status_tr != 2 else (f"CHƯA ĐẠT ({score_val}đ)" if score_val < 50 else f"ĐÃ KẾT THÚC ({score_val}đ)")
                        p_flag = 0 if (status_tr == 2 and score_val < 50) else None
                        elig_flag = False if p_flag == 0 else None
                        lk_flag = True
                    else:
                        r_lbl = "ĐÃ KẾT THÚC (Chờ duyệt KQ)" if status_tr == 2 else "ĐANG HỌC"
                        p_flag = None
                        elig_flag = None
                        lk_flag = (status_tr == 2)
                    prof["courses"].append({
                        "source": "LMS (TRANSCRIPT)",
                        "semester": "KS26",
                        "classId": cid,
                        "courseClassId": ccid_ref,
                        "courseCode": c_code,
                        "courseName": c_title,
                        "className": cname or prof.get("mainClass", ""),
                        "teacherName": t_name,
                        "absenceRate": None,
                        "attendanceRate": None,
                        "homeworkRate": None,
                        "elearningRate": None,
                        "elearningInfo": "Đã rút khỏi DS lớp học phần",
                        "project": round(score_val, 2) if score_val is not None else None,
                        "rpoint": None,
                        "pass": p_flag,
                        "examEligible": elig_flag,
                        "isLocked": lk_flag,
                        "recordedDate": "",
                        "resultLabel": r_lbl,
                        "note": f"Điểm tổng kết: {score_val}đ (Đã chốt bảng điểm nhưng rút khỏi DS lớp học phần)" if score_val is not None else "Đã rút khỏi DS lớp học phần",
                    })


def _merge_lms_k24_k25(profiles: dict[str, dict[str, Any]]) -> None:
    """Hợp nhất dữ liệu LMS K24 & K25 từ data/crm/lms_k24_k25_cache.json để bổ sung môn mới (IT301, ITTTRK301),
    chuẩn hóa tỷ lệ đi học/BTVN/E-Learning và chốt kết quả các môn đã thi xong trên LMS Transcript."""
    cache_path = CRM_DATA_DIR / "lms_k24_k25_cache.json"
    if not cache_path.exists():
        return
    cache = json.loads(cache_path.read_text(encoding="utf-8"))
    classes_meta = cache.get("classes") or []
    course_stats = cache.get("courseStats") or {}
    transcripts = cache.get("transcripts") or {}

    def _find_matching_mysql_course(prof_courses: list[dict[str, Any]], cls_name: str, c_code: str, c_name: str) -> dict[str, Any] | None:
        t_clean = _clean_course_title_key(c_name)
        c_up = re.sub(r"[\[\]\s]", "", (c_code or "").upper())
        for c in prof_courses:
            if c.get("source") != "MySQL":
                continue
            mc_cls = (c.get("className") or "").strip().upper()
            mc_clean = _clean_course_title_key(c.get("courseName") or "")
            mc_code = re.sub(r"[\[\]\s]", "", (c.get("courseCode") or "").upper())
            if mc_cls == cls_name.upper() and ((t_clean and t_clean == mc_clean) or (c_up and c_up == mc_code)):
                return c
        coh_tag = "K24" if ("K24" in c_code.upper() or "K24" in cls_name.upper() or "KS24" in cls_name.upper()) else "K25"
        for c in prof_courses:
            if c.get("source") != "MySQL":
                continue
            mc_clean = _clean_course_title_key(c.get("courseName") or "")
            mc_all = f"{c.get('courseCode','')} {c.get('className','')}".upper()
            mc_coh = "K24" if ("K24" in mc_all or "KS24" in mc_all) else "K25"
            if coh_tag == mc_coh and t_clean and t_clean == mc_clean:
                return c
        return None

    for cl_info in classes_meta:
        cid = cl_info.get("classId") or ""
        cls_name = cl_info.get("classCode") or ""
        for cc in cl_info.get("courseClasses") or []:
            ccid = cc.get("courseClassId") or ""
            stat = course_stats.get(ccid) or {}
            cc_obj = stat.get("courseClass") or {}
            sts = stat.get("students") or []
            if not sts:
                continue
            has_any_activity = any(
                ((s.get("absence") or {}).get("attendedSessions") or 0) > 0
                or ((s.get("absence") or {}).get("absentSessions") or 0) > 0
                or ((s.get("absence") or {}).get("excusedSessions") or 0) > 0
                or ((s.get("learning") or {}).get("rpoint") is not None)
                for s in sts
            )
            if not has_any_activity:
                continue

            c_code = cc.get("courseCode") or cc_obj.get("courseCode") or ""
            c_name = cc.get("courseName") or cc_obj.get("courseName") or ""
            t_name = cc.get("teacherName") or ""
            planned = cc_obj.get("plannedSessions")
            has_hw_course = (_to_float((cc_obj.get("homework") or {}).get("total")) or -1) != 0
            sem_guess = _infer_semester_from_code_or_class(c_code, c_name, cls_name)

            for st in sts:
                code = (st.get("studentCode") or "").strip().upper()
                if not code or code not in profiles:
                    continue
                prof = profiles[code]
                lms_entry = parse_lms_course_entry(
                    st,
                    ccid=ccid,
                    class_id=cid,
                    class_name=cls_name,
                    course_code=c_code,
                    course_name=c_name,
                    teacher_name=t_name,
                    planned=planned,
                    semester=sem_guess or "KS25",
                    has_hw_in_course=has_hw_course,
                )

                existing = _find_matching_mysql_course(prof["courses"], cls_name, c_code, c_name)
                if existing is not None:
                    existing["classId"] = cid
                    existing["courseClassId"] = ccid
                    if t_name:
                        existing["teacherName"] = t_name
                    if lms_entry.get("absenceRate") is not None and (
                        existing.get("absenceRate") is None or existing["absenceRate"] > 100.0 or existing.get("pass") is None
                    ):
                        existing["absenceRate"] = lms_entry["absenceRate"]
                        existing["attendanceRate"] = lms_entry["attendanceRate"]
                    if lms_entry.get("homeworkRate") is not None and (existing.get("homeworkRate") is None or existing.get("pass") is None):
                        existing["homeworkRate"] = lms_entry["homeworkRate"]
                    if lms_entry.get("elearningRate") is not None:
                        existing["elearningRate"] = lms_entry["elearningRate"]
                        if lms_entry.get("elearningInfo"):
                            existing["elearningInfo"] = lms_entry["elearningInfo"]
                    if existing.get("rpoint") is None and lms_entry.get("rpoint") is not None:
                        existing["rpoint"] = lms_entry["rpoint"]
                    existing["attendedSessions"] = lms_entry.get("attendedSessions")
                    existing["plannedSessions"] = lms_entry.get("plannedSessions")
                    if existing.get("pass") is None and lms_entry.get("isLocked"):
                        existing["isLocked"] = True
                        if "ĐANG HỌC" in (existing.get("resultLabel") or "").upper():
                            existing["resultLabel"] = lms_entry["resultLabel"]
                else:
                    # Skip ghost enrollments on already-finished historical courses when student transferred into the class later (0 sessions attended/absent & not in transcript)
                    st_abs = st.get("absence") or {}
                    st_hw = st.get("homework") or {}
                    has_student_participation = (
                        (st_abs.get("attendedSessions") or 0) > 0
                        or (st_abs.get("absentSessions") or 0) > 0
                        or (st_abs.get("excusedSessions") or 0) > 0
                        or (st_hw.get("done") or 0) > 0
                    )
                    is_active_k25 = any(act in (c_code or "").upper() for act in ("IT-301", "IT301", "DA301", "ITTTRK301"))
                    if not has_student_participation and not is_active_k25:
                        continue
                    if not any(c.get("courseClassId") == ccid for c in prof["courses"]):
                        prof["courses"].append(lms_entry)

    cl_by_cid = {c["classId"]: c["classCode"] for c in classes_meta}
    for cid, tr_data in transcripts.items():
        if not isinstance(tr_data, list):
            continue
        cls_name = cl_by_cid.get(cid, "")
        for st_item in tr_data:
            key = (st_item.get("studentCode") or "").strip().upper()
            if not key or key not in profiles:
                continue
            prof = profiles[key]
            for tc in st_item.get("courses") or []:
                c_title = (tc.get("courseName") or "").strip()
                t_clean = _clean_course_title_key(c_title)
                score_val = _to_float(tc.get("scoreWithBonus"))
                if score_val is None:
                    score_val = _to_float(tc.get("score"))
                approved = bool(tc.get("approved"))
                pass_bool = tc.get("pass")
                status_tr = tc.get("status")

                matched_c = None
                for c in prof["courses"]:
                    if (c.get("className") or "").upper() == cls_name.upper() and _clean_course_title_key(c.get("courseName") or "") == t_clean:
                        matched_c = c
                        break
                if matched_c is None:
                    for c in prof["courses"]:
                        if _clean_course_title_key(c.get("courseName") or "") == t_clean:
                            matched_c = c
                            break
                if matched_c is None:
                    continue

                if score_val is not None and (matched_c.get("project") is None or (approved and status_tr == 2)):
                    matched_c["project"] = round(score_val, 2)

                if approved and pass_bool is True:
                    matched_c["pass"] = 1
                    matched_c["examEligible"] = True
                    matched_c["isLocked"] = True
                    matched_c["resultLabel"] = f"QUA MÔN ({score_val}đ)" if score_val is not None else "QUA MÔN"
                elif approved and pass_bool is False:
                    matched_c["pass"] = 0
                    matched_c["examEligible"] = False
                    matched_c["isLocked"] = True
                    matched_c["resultLabel"] = f"TRƯỢT / NỢ ({score_val}đ)" if score_val is not None else "TRƯỢT / NỢ"
                elif (approved or status_tr == 2) and matched_c.get("pass") is None:
                    matched_c["isLocked"] = True
                    if score_val is not None and score_val < 50:
                        matched_c["pass"] = 0
                        matched_c["examEligible"] = False
                        matched_c["resultLabel"] = f"CHƯA ĐẠT ({score_val}đ)"
                    else:
                        matched_c["resultLabel"] = f"ĐÃ KẾT THÚC ({score_val}đ)" if score_val is not None else "ĐÃ KẾT THÚC (Chờ duyệt KQ)"


def _compute_student_summary(prof: dict[str, Any]) -> None:
    courses = prof["courses"]
    cohort = prof["cohort"]

    for c in courses:
        sg, so = normalize_semester(
            c.get("semester", ""),
            c.get("courseCode", ""),
            c.get("courseName", ""),
            c.get("source", ""),
            cohort,
        )
        c["semesterGroup"] = sg
        c["semesterOrder"] = so

    courses.sort(key=lambda c: (c.get("semesterOrder", 80), c.get("courseCode", ""), c.get("courseName", "")))
    prof["hasLiveLms"] = any(bool(c.get("courseClassId")) for c in courses)

    att_pct_vals = []
    abs_vals = []
    for c in courses:
        if c.get("attendanceRate") is not None:
            att_pct_vals.append(float(c["attendanceRate"]))
        elif c.get("absenceRate") is not None:
            att_pct_vals.append(max(0.0, 100.0 - float(c["absenceRate"])))
        if c.get("absenceRate") is not None:
            abs_vals.append(min(100.0, float(c["absenceRate"])))

    hw_vals = [c["homeworkRate"] for c in courses if c.get("homeworkRate") is not None]
    el_vals = [c["elearningRate"] for c in courses if c.get("elearningRate") is not None]
    rp_vals = [c["rpoint"] for c in courses if c.get("rpoint") is not None]
    proj_vals = [c["project"] for c in courses if c.get("project") is not None]

    avg_att_rate = round(sum(att_pct_vals) / len(att_pct_vals), 1) if att_pct_vals else 100.0
    avg_att = round(sum(abs_vals) / len(abs_vals), 1) if abs_vals else 0.0
    avg_hw = round(sum(hw_vals) / len(hw_vals), 1) if hw_vals else None
    avg_el = round(sum(el_vals) / len(el_vals), 1) if el_vals else None
    avg_rp = round(sum(rp_vals) / len(rp_vals), 1) if rp_vals else None
    avg_proj = round(sum(proj_vals) / len(proj_vals), 1) if proj_vals else None

    def _is_in_progress_course(c: dict[str, Any]) -> bool:
        lbl = (c.get("resultLabel") or "").upper()
        return any(k in lbl for k in ("ĐANG HỌC", "NGUY CƠ", "TẠM TÍNH"))

    if cohort == "KS26":
        total = len(courses)
        elig_cnt = sum(1 for c in courses if (c.get("pass") == 1 if c.get("pass") is not None else c.get("examEligible") is True))
        inelig_cnt = sum(1 for c in courses if (c.get("pass") == 0 if c.get("pass") is not None else c.get("examEligible") is False))
        in_prog = sum(1 for c in courses if c.get("pass") is None and c.get("examEligible") is None and _is_in_progress_course(c))
        pass_rate = round(elig_cnt / total * 100.0, 1) if total else 0.0
        if inelig_cnt >= 1 or avg_att >= 20.0:
            risk = "HIGH"
        elif avg_att >= 10.0:
            risk = "MEDIUM"
        else:
            risk = "OK"
        prof["summary"] = {
            "totalCourses": total,
            "gradedCourses": total,
            "passed": elig_cnt,
            "failed": inelig_cnt,
            "inProgress": in_prog,
            "passRate": pass_rate,
            "avgAbsenceRate": avg_att,
            "attendanceRate": avg_att_rate,
            "avgHomeworkRate": avg_hw,
            "avgElearningRate": avg_el,
            "avgProject": avg_proj,
            "avgRPoint": avg_rp,
            "riskLevel": risk,
        }
    else:
        graded = [c for c in courses if c.get("pass") is not None]
        passed = sum(1 for c in graded if c.get("pass") == 1)
        failed = sum(1 for c in graded if c.get("pass") == 0)
        in_prog = sum(1 for c in courses if c.get("pass") is None and _is_in_progress_course(c))
        pass_rate = round(passed / len(graded) * 100.0, 1) if graded else None
        st_up = prof["status"].upper()
        if failed >= 3 or any(x in st_up for x in ("ĐÌNH CHỈ", "BẢO LƯU", "THÔI HỌC")) or avg_att >= 25.0:
            risk = "HIGH"
        elif failed >= 1 or avg_att >= 15.0:
            risk = "MEDIUM"
        else:
            risk = "OK"
        prof["summary"] = {
            "totalCourses": len(courses),
            "gradedCourses": len(graded),
            "passed": passed,
            "failed": failed,
            "inProgress": in_prog,
            "passRate": pass_rate,
            "avgAbsenceRate": avg_att,
            "attendanceRate": avg_att_rate,
            "avgHomeworkRate": avg_hw,
            "avgElearningRate": avg_el,
            "avgProject": avg_proj,
            "avgRPoint": avg_rp,
            "riskLevel": risk,
        }

    search_parts = [
        prof["uid"],
        prof["studentCode"],
        prof["fullName"],
        prof["mainClass"],
        prof["phone"],
        prof["email"],
        " ".join(h["classCode"] for h in prof["classHistory"]),
    ]
    prof["searchKey"] = strip_accents(" ".join(p for p in search_parts if p))


def build_all(output_path: Path = STUDENTS_360_PATH, bundle_js_path: Path | None = BUNDLE_JS_PATH) -> dict[str, Any]:
    """Build toàn bộ dữ liệu Student 360° và lưu ra JSON + offline JS bundle nguyên tử."""
    warnings: list[str] = []
    profiles = _load_mysql_students(warnings)

    period, raw_dir = _latest_lms_period()
    if raw_dir is not None:
        _merge_lms_ks26(profiles, raw_dir)
    else:
        warnings.append("Chưa có kho LMS trong data/warehouse/.")
    _merge_lms_k24_k25(profiles)

    students_list = list(profiles.values())
    for prof in students_list:
        _compute_student_summary(prof)

    # Sort consistently: cohort desc (KS26 -> KS25 -> KS24), then mainClass, then fullName
    cohort_rank = {"KS26": 0, "KS25": 1, "KS24": 2}
    students_list.sort(key=lambda p: (cohort_rank.get(p["cohort"], 9), p["mainClass"], p["fullName"]))

    by_cohort: dict[str, int] = defaultdict(int)
    by_risk: dict[str, int] = defaultdict(int)
    by_campus: dict[str, int] = defaultdict(int)
    for p in students_list:
        for ch in p["cohorts"]:
            by_cohort[ch] += 1
        by_risk[p["summary"]["riskLevel"]] += 1
        by_campus[p["campus"]] += 1

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "warehousePeriod": period or "",
        "warnings": warnings,
        "stats": {
            "total": len(students_list),
            "byCohort": dict(by_cohort),
            "byRisk": dict(by_risk),
            "byCampus": dict(by_campus),
        },
        "students": students_list,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = output_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(output_path)
    if bundle_js_path is not None:
        write_bundle_js(payload, bundle_js_path)
    return payload
