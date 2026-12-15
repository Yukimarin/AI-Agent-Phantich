import socket
import pytest
from pmo.modules.k24_extractor import get_k24_raw_data, analyze_k24_funnel

def test_k24_extractor_and_funnel():
    s = socket.socket()
    s.settimeout(0.3)
    try:
        s.connect(('127.0.0.1', 3307))
        s.close()
    except Exception:
        pytest.skip("MySQL 3307 offline - bỏ qua test database live")

    raw = get_k24_raw_data()
    assert 'students' in raw
    assert 'student_classes' in raw
    assert 'student_courses' in raw
    assert len(raw['students']) > 0

    funnel = analyze_k24_funnel(raw)
    assert funnel['total_intake'] > 0
    assert funnel['campus_stats']['HN'] > 0
    assert funnel['campus_stats']['HCM'] > 0
    
    # Tổng các trạng thái phân luồng phải bằng tổng sinh viên
    sum_progression = sum(funnel['progression_stats'].values())
    assert sum_progression == funnel['total_intake']
    
    # Kiểm tra cấu trúc bản ghi sinh viên
    rec = funnel['records'][0]
    assert 'student_code' in rec
    assert 'flow_status' in rec
    assert 'total_courses_enrolled' in rec

