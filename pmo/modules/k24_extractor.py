import mysql.connector
from collections import defaultdict
from typing import Dict, List, Any

def get_k24_raw_data(host: str = '127.0.0.1', port: int = 3307, user: str = 'root', password: str = '', database: str = 'qldt_el') -> Dict[str, Any]:
    """
    Trích xuất toàn bộ sinh viên và dữ liệu học tập liên quan đến khóa K24 (KS24).
    """
    conn = mysql.connector.connect(host=host, port=port, user=user, password=password, database=database)
    cur = conn.cursor(dictionary=True)
    
    # 1. Lấy toàn bộ sinh viên có mã K24 hoặc nằm trong các lớp KS24
    cur.execute("""
        SELECT DISTINCT 
            s.id as student_id,
            s.student_code,
            s.full_name,
            s.email,
            s.phone,
            s.status as raw_status,
            s.gender,
            s.date_of_birth
        FROM students s
        LEFT JOIN student_class sc ON s.id = sc.student_id
        LEFT JOIN classes c ON sc.class_id = c.id
        WHERE s.student_code LIKE '%B24%' 
           OR s.student_code LIKE '%K24%' 
           OR s.student_code LIKE '%N24%'
           OR c.name LIKE '%KS24%'
           OR c.name LIKE '%[HCM-K24]%'
           OR c.name LIKE '%K24%'
    """)
    students = {row['student_id']: row for row in cur.fetchall()}
    
    # 2. Lấy lịch sử lớp học của các sinh viên này
    cur.execute("""
        SELECT 
            sc.student_id,
            c.id as class_id,
            c.name as class_name,
            c.class_code
        FROM student_class sc
        JOIN classes c ON sc.class_id = c.id
        WHERE sc.student_id IN ({})
    """.format(','.join(str(sid) for sid in students.keys()) if students else '0'))
    
    student_classes = defaultdict(list)
    for row in cur.fetchall():
        student_classes[row['student_id']].append(row)
        
    # 3. Lấy toàn bộ kết quả môn học (final_results) của sinh viên K24
    cur.execute("""
        SELECT 
            fr.student_id,
            fr.course_id,
            co.course_code,
            co.name as course_name,
            fr.homework,
            fr.elearning,
            fr.attendance,
            fr.project,
            fr.interview_point,
            fr.hackathon_1,
            fr.mutiple_choice_1,
            fr.essay_1,
            fr.rpoints,
            fr.pass,
            fr.status as result_status
        FROM final_results fr
        JOIN courses co ON fr.course_id = co.id
        WHERE fr.student_id IN ({})
    """.format(','.join(str(sid) for sid in students.keys()) if students else '0'))
    
    student_courses = defaultdict(list)
    for row in cur.fetchall():
        student_courses[row['student_id']].append(row)
        
    conn.close()
    
    return {
        'students': students,
        'student_classes': student_classes,
        'student_courses': student_courses
    }

def analyze_k24_funnel(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Phân tích phễu sinh viên K24 qua các kỳ và hiện trạng thực học.
    """
    students = data['students']
    student_classes = data['student_classes']
    student_courses = data['student_courses']
    
    # Danh sách chuẩn hóa
    records = []
    
    campus_stats = {'HN': 0, 'HCM': 0}
    status_stats = defaultdict(int)
    progression_stats = {
        'dung_tien_do_k24': 0,
        'xuong_k25': 0,
        'bao_luu': 0,
        'dinh_chi_thoi_hoc': 0
    }
    
    for sid, s in students.items():
        classes = student_classes.get(sid, [])
        cnames = [c['class_name'] for c in classes]
        cnames_str = ' | '.join(cnames)
        
        # Xác định cơ sở
        code = (s['student_code'] or '').upper()
        if code.startswith('N24') or any('HCM' in cn for cn in cnames):
            campus = 'HCM'
        else:
            campus = 'HN'
        campus_stats[campus] += 1
        
        # Xác định trạng thái phân luồng thực tế
        raw_st = (s['raw_status'] or '').upper()
        
        # Kiểm tra rơi rụng / chuyển khóa
        is_dinh_chi = any(w in raw_st for w in ['ĐÌNH CHỈ', 'BUỘC THÔI HỌC', 'THÔI HỌC', 'BỎ HỌC']) or any('ĐÌNH CHỈ' in cn.upper() for cn in cnames)
        is_bao_luu = any(w in raw_st for w in ['BẢO LƯU']) or any('BẢO LƯU' in cn.upper() for cn in cnames)
        is_xuong_k25 = any('K25' in cn.upper() or 'KS25' in cn.upper() for cn in cnames)
        
        if is_dinh_chi:
            flow_status = 'Đình chỉ / Thôi học'
            progression_stats['dinh_chi_thoi_hoc'] += 1
        elif is_bao_luu:
            flow_status = 'Bảo lưu'
            progression_stats['bao_luu'] += 1
        elif is_xuong_k25:
            flow_status = 'Xuống học cùng K25'
            progression_stats['xuong_k25'] += 1
        else:
            flow_status = 'Đang học đúng tiến độ K24'
            progression_stats['dung_tien_do_k24'] += 1
            
        status_stats[flow_status] += 1
        
        # Thống kê môn nợ
        courses = student_courses.get(sid, [])
        failed_courses = [c for c in courses if c['pass'] == 0]
        passed_courses = [c for c in courses if c['pass'] == 1]
        
        records.append({
            'student_id': sid,
            'student_code': s['student_code'],
            'full_name': s['full_name'],
            'email': s['email'],
            'phone': s['phone'],
            'campus': campus,
            'classes': cnames_str,
            'raw_status': s['raw_status'],
            'flow_status': flow_status,
            'total_courses_enrolled': len(courses),
            'passed_count': len(passed_courses),
            'failed_count': len(failed_courses),
            'failed_courses_list': [c['course_code'] for c in failed_courses],
            'courses': courses
        })
        
    return {
        'total_intake': len(records),
        'campus_stats': campus_stats,
        'status_stats': dict(status_stats),
        'progression_stats': progression_stats,
        'records': records
    }

if __name__ == '__main__':
    raw = get_k24_raw_data()
    funnel = analyze_k24_funnel(raw)
    print(f"Tổng SV K24 ghi nhận: {funnel['total_intake']}")
    print(f"Theo cơ sở: {funnel['campus_stats']}")
    print(f"Phân luồng học vụ hiện tại: {funnel['progression_stats']}")
