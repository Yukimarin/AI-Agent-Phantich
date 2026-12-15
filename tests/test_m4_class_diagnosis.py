"""M4 chẩn đoán lớp: gom SV vi phạm đa môn, phân loại cấp lớp / cấp môn."""
from pmo.modules import m4_class_diagnosis as m4
from pmo.warehouse import Snapshot


def _row(course, badge, cc=(), bt=(), el=(), n=10):
    def met(lst, **extra):
        return {"percent": round(len(lst) * 100 / n, 2), "count": len(lst),
                "details": [{"code": c, "name": c, **extra} for c in lst]}
    return {"className": "L1", "campus": "HN", "major": "CNTT", "courseCode": course, "courseName": course,
            "teacherName": "GV", "totalStudents": n, "badge": badge,
            "cc": met(cc, attendedSessions=0, absentSessions=2), "bt": met(bt), "el": met(el)}


def test_cap_lop_va_sv_da_mon(tmp_path):
    s = Snapshot("2026-W41", base=tmp_path)
    s.write_json("student_metrics.json", [
        _row("IT108-K26", "Báo động", cc=["A", "B"], bt=["A"], el=["A"]),
        _row("SKL01", "Báo động", cc=["A", "C"]),
        _row("ENG105-K26", "Chuẩn mực", el=["RK1"]),
    ])
    out = m4.run(s)
    c = out["result"]["classes"][0]
    assert c["pattern"] == "Cấp lớp"
    assert [x["code"] for x in c["multiCourseStudents"]] == ["A"]
    assert c["tripleInOneCourse"][0]["code"] == "A"
    assert c["tempCodeViolators"] == ["RK1"]
    assert out["summary"]["classes"][0]["absentAll"] == 3  # A, B, C vắng toàn bộ buổi


def test_cap_mon(tmp_path):
    s = Snapshot("2026-W41", base=tmp_path)
    s.write_json("student_metrics.json", [
        _row("IT108-K26", "Báo động", cc=["A", "B", "C"]),
        _row("SKL01", "Chuẩn mực"),
    ])
    assert m4.run(s)["result"]["classes"][0]["pattern"] == "Cấp môn"


def test_lech_danh_sach_giua_cac_mon(tmp_path):
    """Bài học 08–09/10: LMS rút 26 SV khỏi ENG105 nhưng còn ở SSK/IT108/SKL01 → vắng ảo ở môn còn lại.
    ENG105 và JPN105 cùng nhóm ngoại ngữ: SV ở JPN105 không bị coi là thiếu ENG105."""
    s = Snapshot("2026-W41", base=tmp_path)
    rows = [_row("IT108-K26", "Báo động", cc=["X"]), _row("ENG105-K26", "Chuẩn mực"), _row("JPN105-K26", "Chuẩn mực")]
    for i, r in enumerate(rows):
        r["courseClassId"] = f"cid{i}"
    s.write_json("student_metrics.json", rows)
    ros = {"cid0": ["A", "J", "X"], "cid1": ["A"], "cid2": ["J"]}
    for cid, codes in ros.items():
        s.write_json(f"raw/lms/{cid}.json", {"students": [{"studentCode": c, "fullName": c} for c in codes]})
    gaps = m4.run(s)["result"]["classes"][0]["rosterGaps"]
    assert [g["code"] for g in gaps] == ["X"]
    assert gaps[0]["missingFrom"] == ["Ngoại ngữ"] and gaps[0]["violatesIn"] == ["IT108:cc"]
