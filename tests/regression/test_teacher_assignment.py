import json
from pathlib import Path
import pytest

def test_it108_teacher_assignments():
    """Khóa lỗi bài học 10/11: Không được nhầm lẫn giảng viên bộ môn IT108 với CVHT hoặc GV môn khác."""
    reg_path = Path("config/registry_seed.json")
    assert reg_path.exists(), "Không tìm thấy file config/registry_seed.json"
    
    with open(reg_path, "r", encoding="utf-8") as f:
        reg = json.load(f)
        
    expected_teachers = {
        "HN-KS26-CNTT1": "Trịnh Quốc Hai",
        "HN-KS26-CNTT2": "Trịnh Quốc Hai",
        "HN-KS26-CNTT3": "Lương Quốc Tuấn",
        "HN-KS26-CNTT4": "Lương Quốc Tuấn",
        "HCM-KS26-CNTT1": "Lê Hà Thanh Sang",
        "HCM-KS26-CNTT2": "Lê Hà Thanh Sang"
    }
    
    found_teachers = {}
    for cls in reg.get("classes", []):
        cname = cls.get("className")
        if cname in expected_teachers:
            for course in cls.get("assignedCourses", []):
                if course.get("courseCode") == "IT108-K26":
                    found_teachers[cname] = course.get("teacherName")
                    
    for cname, expected_gv in expected_teachers.items():
        assert cname in found_teachers, f"Thiếu môn IT108-K26 trong cấu hình lớp {cname}"
        assert found_teachers[cname] == expected_gv, (
            f"Lỗi phân công GV IT108 tại lớp {cname}: "
            f"Kỳ vọng '{expected_gv}' nhưng tìm thấy '{found_teachers[cname]}'"
        )

