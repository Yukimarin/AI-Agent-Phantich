from typing import Dict, List, Any

def evaluate_student_competency(student_record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Đánh giá năng lực chuyên môn (FE, BE, Fullstack, Ngoại ngữ)
    và phân loại định hướng nghề nghiệp dựa trên dữ liệu học tập thực tế.
    """
    courses = student_record.get('courses', [])
    
    fe_scores = []
    be_scores = []
    project_scores = []
    english_scores = []
    japanese_scores = []
    qa_agile_scores = []
    system_scores = []
    
    for c in courses:
        ccode = (c.get('course_code') or '').upper()
        cname = (c.get('course_name') or '').lower()
        
        # Lấy điểm môn: ưu tiên project, essay_1, essay_2 hoặc pass=1 tương đương đạt
        # Điểm thành phần từ final_results
        score_candidates = [
            c.get('project'),
            c.get('essay_1'),
            c.get('mutiple_choice_1'),
            c.get('interview_point'),
            c.get('hackathon_1')
        ]
        valid_scores = [float(s) for s in score_candidates if s is not None and str(s).replace('.','',1).isdigit()]
        if valid_scores:
            course_score = sum(valid_scores) / len(valid_scores)
        else:
            course_score = 75.0 if c.get('pass') == 1 else 40.0

        # 1. Phân loại Frontend (FE)
        if any(k in ccode for k in ['IT103A', 'IT103B', 'IT103', 'IT202']) or any(k in cname for k in ['javascript', 'web', 'frontend', 'html']):
            fe_scores.append(course_score)
            
        # 2. Phân loại Backend (BE)
        if any(k in ccode for k in ['IT201', 'IT205', 'IT-215', 'IT215', 'IT102']) or any(k in cname for k in ['cơ sở dữ liệu', 'database', 'python', 'fastapi', 'cơ bản c', 'backend']):
            be_scores.append(course_score)
            
        # 3. Phân loại Đồ án / Project
        if c.get('project') is not None or 'đồ án' in cname or 'project' in cname or 'hackathon' in cname:
            if c.get('project') is not None and str(c.get('project')).replace('.','',1).isdigit():
                project_scores.append(float(c['project']))
            else:
                project_scores.append(course_score)
                
        # 4. Ngoại ngữ
        if 'ENG' in ccode or 'tiếng anh' in cname or 'toeic' in cname:
            english_scores.append(course_score)
        if 'JPN' in ccode or 'tiếng nhật' in cname:
            japanese_scores.append(course_score)
            
        # 5. Phụ trợ: Agile / Scrum / Quy trình (dành cho Tester)
        if any(k in ccode for k in ['IT-206', 'IT206', 'IT-106']) or 'agile' in cname or 'scrum' in cname or 'quy trình' in cname:
            qa_agile_scores.append(course_score)
            
        # 6. Phụ trợ: Hệ thống / Mạng / DevOps (dành cho IT Support)
        if any(k in ccode for k in ['IT-209', 'IT209', 'IT101']) or 'devops' in cname or 'mạng' in cname or 'nhập môn' in cname:
            system_scores.append(course_score)
            
    # Tính điểm trung bình từng mảng
    avg_fe = sum(fe_scores) / len(fe_scores) if fe_scores else None
    avg_be = sum(be_scores) / len(be_scores) if be_scores else None
    avg_project = sum(project_scores) / len(project_scores) if project_scores else None
    avg_eng = sum(english_scores) / len(english_scores) if english_scores else None
    avg_jpn = sum(japanese_scores) / len(japanese_scores) if japanese_scores else None
    
    # Chuẩn đánh giá (Thresholds)
    # FE pass nếu avg >= 65 hoặc qua hết các môn FE
    is_fe_ready = (avg_fe is not None and avg_fe >= 65.0)
    is_be_ready = (avg_be is not None and avg_be >= 65.0)
    is_project_ready = (avg_project is not None and avg_project >= 60.0) or (is_fe_ready and is_be_ready)
    
    # Đánh giá Ngoại ngữ
    lang_level = "Cơ bản"
    if avg_jpn is not None and avg_jpn >= 70.0:
        lang_level = "Tiếng Nhật N4/N3"
    elif avg_eng is not None and avg_eng >= 75.0:
        lang_level = "Tiếng Anh TOEIC 600+"
    elif avg_eng is not None and avg_eng >= 60.0:
        lang_level = "Tiếng Anh TOEIC 450-550"
        
    failed_count = student_record.get('failed_count', 0)
    flow_status = student_record.get('flow_status', '')
    
    # Logic xếp loại năng lực & định hướng nghề nghiệp
    if flow_status in ['Đình chỉ / Thôi học', 'Bảo lưu']:
        career_track = f"Tạm dừng ({flow_status})"
        readiness_tier = "Chưa thể thực tập"
        action_note = "Hồ sơ học vụ đang gián đoạn, cần hoàn tất thủ tục quay lại học."
    else:
        # Nhóm sinh viên thực học
        if is_fe_ready and is_be_ready and is_project_ready and failed_count <= 2:
            career_track = "Lập trình viên Fullstack (Fullstack Developer)"
            readiness_tier = "Sẵn sàng thực tập ngay"
            action_note = "Đạt chuẩn công nghệ Fullstack, kết nối doanh nghiệp phỏng vấn vị trí Web/Fullstack."
        elif is_be_ready and failed_count <= 2:
            career_track = "Lập trình viên Backend (Backend Developer)"
            readiness_tier = "Sẵn sàng thực tập ngay"
            action_note = "Nền tảng CSDL & Python/FastAPI tốt, kết nối doanh nghiệp vị trí Backend."
        elif is_fe_ready and failed_count <= 2:
            career_track = "Lập trình viên Frontend (Frontend Developer)"
            readiness_tier = "Sẵn sàng thực tập ngay"
            action_note = "Nền tảng Javascript & Giao diện Web tốt, kết nối doanh nghiệp vị trí Frontend."
        else:
            # === NHÓM YẾU CẢ FE & BE (Định hướng dựa trên dữ liệu học tập) ===
            # Kiểm tra Tiếng Nhật / Tiếng Anh nổi trội -> IT Comtor / BA
            if (avg_jpn is not None and avg_jpn >= 65.0) or (avg_eng is not None and avg_eng >= 70.0):
                career_track = "Cầu nối IT / Trợ lý Nghiệp vụ (IT Comtor / Junior BA)"
                readiness_tier = "Thực tập định hướng Non-Dev"
                action_note = "Code yếu nhưng ngoại ngữ khá; đào tạo cấp tốc kỹ năng đọc spec/tài liệu và giao tiếp dự án."
            # Kiểm tra Quy trình Agile / Điểm chuyên cần -> Tester / QA
            elif (qa_agile_scores and sum(qa_agile_scores)/len(qa_agile_scores) >= 60.0) or failed_count <= 4:
                career_track = "Kiểm thử phần mềm (Software Tester / QA)"
                readiness_tier = "Cần Bootcamp bổ sung 2-3 tuần"
                action_note = "Định hướng làm Tester/QA; bổ sung khóa thực chiến viết Test Case, Test Plan và Jira."
            # Kiểm tra Hệ thống / Mạng -> IT Support
            elif system_scores and sum(system_scores)/len(system_scores) >= 60.0:
                career_track = "Hỗ trợ Kỹ thuật & Vận hành (IT Support / Helpdesk)"
                readiness_tier = "Thực tập định hướng IT Support"
                action_note = "Hướng nghiệp vào bộ phận IT nội bộ, vận hành hệ thống hoặc triển khai phần mềm Onsite."
            else:
                # Nợ quá nhiều môn, không đạt bất kỳ chuẩn nào
                career_track = "Giữ lại Đào tạo lại Nền tảng (Học cùng K25)"
                readiness_tier = "Tạm hoãn thực tập"
                action_note = "Nợ nhiều môn cơ sở cốt lõi; cần học trả nợ dứt điểm cùng K25 để tránh bị xử lý học vụ."
                
    return {
        'avg_fe': round(avg_fe, 1) if avg_fe else None,
        'avg_be': round(avg_be, 1) if avg_be else None,
        'avg_project': round(avg_project, 1) if avg_project else None,
        'avg_eng': round(avg_eng, 1) if avg_eng else None,
        'avg_jpn': round(avg_jpn, 1) if avg_jpn else None,
        'lang_level': lang_level,
        'career_track': career_track,
        'readiness_tier': readiness_tier,
        'action_note': action_note
    }

