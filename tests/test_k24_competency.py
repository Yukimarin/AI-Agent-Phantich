import pytest
from pmo.modules.k24_competency import evaluate_student_competency

def test_fullstack_student():
    # Giả lập SV điểm cao FE và BE
    record = {
        'student_code': 'B24DCCN001',
        'flow_status': 'Đang học đúng tiến độ K24',
        'failed_count': 0,
        'courses': [
            {'course_code': 'IT103A', 'course_name': 'HTML CSS', 'pass': 1, 'essay_1': 80},
            {'course_code': 'IT103B', 'course_name': 'Javascript', 'pass': 1, 'essay_1': 85},
            {'course_code': 'IT201', 'course_name': 'Cơ sở dữ liệu', 'pass': 1, 'essay_1': 75},
            {'course_code': 'IT-215', 'course_name': 'FastAPI', 'pass': 1, 'essay_1': 80},
            {'course_code': 'PROJECT', 'course_name': 'Đồ án', 'pass': 1, 'project': 85},
            {'course_code': 'ENG105', 'course_name': 'Tiếng Anh 1', 'pass': 1, 'essay_1': 75}
        ]
    }
    comp = evaluate_student_competency(record)
    assert 'Fullstack' in comp['career_track']
    assert comp['readiness_tier'] == 'Sẵn sàng thực tập ngay'

def test_weak_code_high_language_student():
    # Giả lập SV yếu code nhưng có tiếng Nhật/Anh khá
    record = {
        'student_code': 'B24DCCN002',
        'flow_status': 'Đang học đúng tiến độ K24',
        'failed_count': 3,
        'courses': [
            {'course_code': 'IT103B', 'course_name': 'Javascript', 'pass': 0, 'essay_1': 40},
            {'course_code': 'IT201', 'course_name': 'Cơ sở dữ liệu', 'pass': 0, 'essay_1': 45},
            {'course_code': 'JPN105', 'course_name': 'Tiếng Nhật', 'pass': 1, 'essay_1': 85}
        ]
    }
    comp = evaluate_student_competency(record)
    assert 'Comtor' in comp['career_track'] or 'BA' in comp['career_track']

def test_weak_code_tester_student():
    # Giả lập SV yếu code nhưng có học Agile/Scrum
    record = {
        'student_code': 'B24DCCN003',
        'flow_status': 'Đang học đúng tiến độ K24',
        'failed_count': 2,
        'courses': [
            {'course_code': 'IT103B', 'course_name': 'Javascript', 'pass': 0, 'essay_1': 45},
            {'course_code': 'IT201', 'course_name': 'Cơ sở dữ liệu', 'pass': 0, 'essay_1': 50},
            {'course_code': 'IT-206', 'course_name': 'Agile/Scrum', 'pass': 1, 'essay_1': 75}
        ]
    }
    comp = evaluate_student_competency(record)
    assert 'Tester' in comp['career_track']

