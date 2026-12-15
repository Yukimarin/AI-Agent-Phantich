"""MODULE M4 — Chẩn đoán chuyên sâu theo LỚP (gộp mọi môn của lớp).

Chỉ đọc kho (student_metrics.json). Không gọi API, không tính lại CC/BT/EL: chỉ gom danh sách
SV vi phạm mà Metric Engine đã xác định để tìm mẫu hình:
  - Vấn đề cấp lớp (nhiều môn cùng xấu) hay cấp môn (chỉ 1 môn xấu) → quyết định ai xử lý.
  - SV vi phạm đa môn (nhóm lõi), SV vi phạm cả 3 chỉ số trong 1 môn.
  - SV vắng toàn bộ buổi đã học (nghi chưa nhập học / sai danh sách), SV mã tạm (RK/RE).
  - Lệch danh sách giữa các môn của cùng lớp (raw/lms): SV đã bị rút khỏi môn này nhưng còn
    ở môn khác ⇒ sinh vắng/nợ bài ảo (bài học 08–09/10: 26 SV rút ENG105 vẫn còn ở SSK/IT108/SKL01).
Đầu ra: result.json (đầy đủ cho renderer) + summary.json (≤5KB cho AI viết nhận định).
"""
from __future__ import annotations

from collections import defaultdict

from pmo.warehouse import Snapshot

NAME = "m4_chan_doan_lop"
METRICS = ("cc", "bt", "el")
FLAGGED = ("Báo động", "Đôn đốc")
TEMP_PREFIXES = ("RK", "RE")
WARN_CC = 10  # đồng bộ WARN["cc"] của M1
LANG_COURSES = ("ENG105", "JPN105")  # ngoại ngữ tự chọn: có mặt ở 1 môn là đủ


def _roster_key(code: str) -> str:
    s = _short(code)
    return "Ngoại ngữ" if s in LANG_COURSES else s


def roster_gaps(rows: list[dict], rosters: dict[str, dict[str, str]], students: dict[str, dict]) -> list[dict]:
    """rosters: courseClassId -> {studentCode: fullName}. Trả về SV có mặt ở một số môn nhưng thiếu ở môn khác."""
    groups: dict[str, set] = defaultdict(set)
    names: dict[str, str] = {}
    for r in rows:
        ros = rosters.get(r.get("courseClassId", ""))
        if ros is None:
            return []  # thiếu raw ⇒ không kết luận
        groups[_roster_key(r["courseCode"])] |= set(ros)
        names.update(ros)
    if len(groups) < 2:
        return []
    everyone = set().union(*groups.values())
    gaps = []
    for code in sorted(everyone):
        missing = sorted(g for g, s in groups.items() if code not in s)
        if missing:
            v = students.get(code, {}).get("violations", [])
            gaps.append({"code": code, "name": names.get(code, ""), "missingFrom": missing,
                         "presentIn": sorted(g for g, s in groups.items() if code in s),
                         "violatesIn": sorted({f"{x['course']}:{x['metric']}" for x in v})})
    return gaps


def _short(code: str) -> str:
    return code.split("-")[0]


def _pattern(courses: list[dict]) -> str:
    flagged = [c for c in courses if c["badge"] in FLAGGED]
    cc_bad = [c for c in courses if c["cc"]["percent"] >= WARN_CC]
    if len(flagged) >= 2 or len(cc_bad) >= 2:
        return "Cấp lớp"
    if len(flagged) == 1:
        return "Cấp môn"
    if any(c["badge"] == "Nhắc EL" for c in courses):
        return "Thói quen chuẩn bị bài"
    return "Ổn định"


def diagnose_class(name: str, rows: list[dict], rosters: dict | None = None) -> dict:
    students: dict[str, dict] = {}
    absent_all, triple = [], []
    courses = []
    for r in rows:
        courses.append({
            "courseCode": r["courseCode"], "courseName": r["courseName"], "teacherName": r["teacherName"],
            "badge": r["badge"], "totalStudents": r["totalStudents"],
            **{m: {"percent": r[m]["percent"], "count": r[m]["count"]} for m in METRICS},
        })
        per_course: dict[str, set] = defaultdict(set)
        for m in METRICS:
            for d in r[m].get("details", []):
                s = students.setdefault(d["code"], {"code": d["code"], "name": d.get("name", ""), "violations": []})
                s["violations"].append({"course": _short(r["courseCode"]), "metric": m})
                per_course[d["code"]].add(m)
                if m == "cc" and d.get("attendedSessions") == 0 and d.get("absentSessions", 0) > 0:
                    absent_all.append({"code": d["code"], "name": d.get("name", ""), "course": _short(r["courseCode"]),
                                       "absentSessions": d["absentSessions"]})
        for code, ms in per_course.items():
            if len(ms) == 3:
                triple.append({"code": code, "name": students[code]["name"], "course": _short(r["courseCode"])})

    for s in students.values():
        s["courses"] = sorted({v["course"] for v in s["violations"]})
        s["nViolations"] = len(s["violations"])
    multi = sorted((s for s in students.values() if len(s["courses"]) >= 2),
                   key=lambda s: (-len(s["courses"]), -s["nViolations"], s["code"]))
    by_metric = {m: sum(c[m]["count"] for c in courses) for m in METRICS}
    gaps = roster_gaps(rows, rosters or {}, students)
    gap_codes = {g["code"] for g in gaps}
    for c, r in zip(courses, rows):
        c["gapViolators"] = {m: sum(1 for d in r[m].get("details", []) if d["code"] in gap_codes) for m in METRICS}
    return {
        "className": name,
        "campus": rows[0]["campus"], "major": rows[0]["major"],
        "totalStudents": max(r["totalStudents"] for r in rows),
        "pattern": _pattern(courses),
        "courses": courses,
        "flaggedCourses": [_short(c["courseCode"]) for c in courses if c["badge"] in FLAGGED],
        "violationsByMetric": by_metric,
        "dominantIssue": max(by_metric, key=by_metric.get) if any(by_metric.values()) else None,
        "distinctViolators": len(students),
        "multiCourseStudents": multi,
        "tripleInOneCourse": triple,
        "absentAllSessions": absent_all,
        "tempCodeViolators": sorted(c for c in students if c.startswith(TEMP_PREFIXES)),
        "rosterGaps": gaps,
    }


def _load_rosters(snapshot: Snapshot, rows: list[dict]) -> dict[str, dict[str, str]]:
    out = {}
    for r in rows:
        raw = snapshot.read_json(f"raw/lms/{r.get('courseClassId')}.json")
        if raw is not None:
            out[r["courseClassId"]] = {s.get("studentCode"): s.get("fullName", "") for s in raw.get("students") or []}
    return out


def run(snapshot: Snapshot) -> dict:
    rows = [r for r in snapshot.read_json("student_metrics.json", []) if r["totalStudents"] > 0]
    by_class: dict[str, list] = defaultdict(list)
    for r in rows:
        by_class[r["className"]].append(r)
    order = {"Cấp lớp": 0, "Cấp môn": 1, "Thói quen chuẩn bị bài": 2, "Ổn định": 3}
    rosters = _load_rosters(snapshot, rows)
    classes = sorted((diagnose_class(k, v, rosters) for k, v in by_class.items()),
                     key=lambda c: (order[c["pattern"]], -len(c["flaggedCourses"]), -len(c["multiCourseStudents"])))

    result = {"period": snapshot.period, "classes": classes}
    summary = {
        "period": snapshot.period,
        "module": NAME,
        "totals": {
            "classes": len(classes),
            "patterns": {p: sum(1 for c in classes if c["pattern"] == p) for p in order},
            "multiCourseStudents": sum(len(c["multiCourseStudents"]) for c in classes),
            "absentAllSessions": len({a["code"] for c in classes for a in c["absentAllSessions"]}),
            "rosterGaps": sum(len(c["rosterGaps"]) for c in classes),
            "rosterGapsViolating": sum(1 for c in classes for g in c["rosterGaps"] if g["violatesIn"]),
        },
        "classes": [{
            "className": c["className"], "pattern": c["pattern"], "flagged": c["flaggedCourses"],
            "dominant": c["dominantIssue"], "violators": c["distinctViolators"], "sv": c["totalStudents"],
            "multi": len(c["multiCourseStudents"]), "triple": len(c["tripleInOneCourse"]),
            "absentAll": len({a["code"] for a in c["absentAllSessions"]}), "temp": len(c["tempCodeViolators"]),
            "rosterGaps": len(c["rosterGaps"]),
            "rosterGapsViolating": sum(1 for g in c["rosterGaps"] if g["violatesIn"]),
            "topMulti": [s["code"] for s in c["multiCourseStudents"][:3]],
        } for c in classes],
    }
    return {"result": result, "summary": summary}
