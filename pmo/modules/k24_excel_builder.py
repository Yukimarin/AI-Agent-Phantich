import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from pmo.modules.k24_extractor import get_k24_raw_data, analyze_k24_funnel
from pmo.modules.k24_competency import evaluate_student_competency

def build_k24_excel(output_path: str = None) -> str:
    if output_path is None:
        output_path = os.path.join(
            'output', '02_Thong_Ke_Dot_Xuat_Theo_Task', 'Excel_Xlsx', 'Bao_Cao_Nang_Luc_Va_Thuc_Tap_K24.xlsx'
        )
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # 1. Trích xuất và đánh giá dữ liệu
    raw = get_k24_raw_data()
    funnel = analyze_k24_funnel(raw)
    records = funnel['records']
    
    for r in records:
        comp = evaluate_student_competency(r)
        r.update(comp)
        
    wb = openpyxl.Workbook()
    # Xóa sheet mặc định
    wb.remove(wb.active)
    
    # Định nghĩa Styles chuẩn quản trị
    font_title = Font(name='Calibri', size=14, bold=True, color='1F4E79')
    font_subtitle = Font(name='Calibri', size=11, italic=True, color='595959')
    font_header = Font(name='Calibri', size=10, bold=True, color='FFFFFF')
    font_data = Font(name='Calibri', size=10)
    font_bold = Font(name='Calibri', size=10, bold=True)
    
    fill_header = PatternFill(start_color='1F4E79', end_color='1F4E79', fill_type='solid')
    fill_sub_header = PatternFill(start_color='2F5597', end_color='2F5597', fill_type='solid')
    fill_alt = PatternFill(start_color='F2F5F9', end_color='F2F5F9', fill_type='solid')
    
    fill_green = PatternFill(start_color='E2EFDA', end_color='E2EFDA', fill_type='solid')
    fill_yellow = PatternFill(start_color='FFF2CC', end_color='FFF2CC', fill_type='solid')
    fill_red = PatternFill(start_color='FCE4D6', end_color='FCE4D6', fill_type='solid')
    
    align_center = Alignment(horizontal='center', vertical='center', wrap_text=True)
    align_left = Alignment(horizontal='left', vertical='center', wrap_text=True)
    align_right = Alignment(horizontal='right', vertical='center')
    
    thin_border = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )
    
    # =========================================================================
    # SHEET 1: 01_Tong_Quan_Va_Phan_Luong
    # =========================================================================
    ws1 = wb.create_sheet('01_Tong_Quan_Va_Phan_Luong')
    ws1.views.sheetView[0].showGridLines = True
    
    ws1.merge_cells('A1:G1')
    ws1['A1'] = "BÁO CÁO TOÀN CẢNH HỌC VỤ KHÓA K24 (KS24) & KẾ HOẠCH THỰC TẬP"
    ws1['A1'].font = font_title
    ws1['A1'].alignment = Alignment(horizontal='left', vertical='center')
    ws1.row_dimensions[1].height = 25
    
    ws1.merge_cells('A2:G2')
    ws1['A2'] = f"Thời điểm trích xuất dữ liệu: 10/11/2026 | Nguồn: Hệ thống LMS AI & Kho dữ liệu PMO"
    ws1['A2'].font = font_subtitle
    ws1.row_dimensions[2].height = 18
    
    # Bảng 1: Phễu sinh tồn học vụ
    ws1['A4'] = "I. BẢNG PHỄU SINH TỒN HỌC VỤ & PHÂN LUỒNG HIỆN TẠI (TỔNG INTAKE K24)"
    ws1['A4'].font = font_bold
    
    headers_s1_1 = ["STT", "Chỉ số Học vụ / Phân luồng", "Số lượng (SV)", "Tỷ lệ (%)", "Ghi chú Nghiệp vụ"]
    ws1.append([]) # A5
    for col_idx, h in enumerate(headers_s1_1, start=1):
        cell = ws1.cell(row=5, column=col_idx, value=h)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_center
        cell.border = thin_border
    ws1.row_dimensions[5].height = 22
    
    total = funnel['total_intake']
    prog = funnel['progression_stats']
    
    funnel_rows = [
        (1, "Tổng số sinh viên K24 nhập học ban đầu", total, 100.0, "Bao gồm cả cơ sở Hà Nội và TP.HCM"),
        (2, "  • Sinh viên cơ sở Hà Nội (HN)", funnel['campus_stats']['HN'], round(funnel['campus_stats']['HN']/total*100, 1), "Chiếm 73.9% tổng quy mô"),
        (3, "  • Sinh viên cơ sở TP.HCM (HCM)", funnel['campus_stats']['HCM'], round(funnel['campus_stats']['HCM']/total*100, 1), "Chiếm 26.1% tổng quy mô"),
        (4, "Sinh viên đang học đúng tiến độ K24", prog['dung_tien_do_k24'], round(prog['dung_tien_do_k24']/total*100, 1), "Nhóm đối tượng chính chuẩn bị đi thực tập cuối kỳ"),
        (5, "Sinh viên đã trôi xuống học cùng K25", prog['xuong_k25'], round(prog['xuong_k25']/total*100, 1), "Nợ nhiều môn cơ sở, phải học lại cùng khóa sau"),
        (6, "Sinh viên đang trong tình trạng bảo lưu", prog['bao_luu'], round(prog['bao_luu']/total*100, 1), "Tạm dừng học có đơn xin phép chính thức"),
        (7, "Sinh viên bị đình chỉ / thôi học / bỏ học", prog['dinh_chi_thoi_hoc'], round(prog['dinh_chi_thoi_hoc']/total*100, 1), "Hao hụt tự nhiên qua 4 học kỳ")
    ]
    
    curr_r = 6
    for row_data in funnel_rows:
        ws1.row_dimensions[curr_r].height = 20
        for col_idx, val in enumerate(row_data, start=1):
            cell = ws1.cell(row=curr_r, column=col_idx, value=val)
            cell.font = font_data
            cell.border = thin_border
            if col_idx in [1, 3, 4]:
                cell.alignment = align_center
            else:
                cell.alignment = align_left
        curr_r += 1
        
    # Bảng 2: Cơ cấu năng lực của nhóm thực học
    curr_r += 2
    ws1.cell(row=curr_r, column=1, value="II. CƠ CẤU PHÂN LOẠI NĂNG LỰC & ĐỊNH HƯỚNG THỰC TẬP (NHÓM THỰC HỌC K24)").font = font_bold
    curr_r += 1
    
    headers_s1_2 = ["STT", "Nhóm Năng Lực & Định Hướng Nghề Nghiệp", "Số lượng (SV)", "Tỷ lệ (%)", "Phương án Bố trí / Đào tạo bổ sung"]
    for col_idx, h in enumerate(headers_s1_2, start=1):
        cell = ws1.cell(row=curr_r, column=col_idx, value=h)
        cell.font = font_header
        cell.fill = fill_sub_header
        cell.alignment = align_center
        cell.border = thin_border
    ws1.row_dimensions[curr_r].height = 22
    curr_r += 1
    
    active_records = [r for r in records if r['flow_status'] in ['Đang học đúng tiến độ K24', 'Xuống học cùng K25']]
    total_active = len(active_records)
    
    career_counts = {}
    for r in active_records:
        ct = r['career_track']
        career_counts[ct] = career_counts.get(ct, 0) + 1
        
    stt = 1
    for ct, cnt in sorted(career_counts.items(), key=lambda x: x[1], reverse=True):
        ws1.row_dimensions[curr_r].height = 20
        pct = round(cnt / total_active * 100, 1) if total_active > 0 else 0
        
        # Phương án tương ứng
        if 'Fullstack' in ct:
            note = "Bàn giao ngay cho doanh nghiệp đối tác vị trí Fullstack Developer"
        elif 'Backend' in ct:
            note = "Bàn giao ngay cho doanh nghiệp đối tác vị trí Backend Developer (Python/API)"
        elif 'Frontend' in ct:
            note = "Bàn giao ngay cho doanh nghiệp đối tác vị trí Frontend Developer (Web/JS)"
        elif 'Comtor' in ct or 'BA' in ct:
            note = "Bổ sung kỹ năng đọc tài liệu phần mềm, giới thiệu thực tập IT Comtor / BA"
        elif 'Tester' in ct:
            note = "Tổ chức Bootcamp 2-3 tuần luyện viết Test Case & Bug Tool trước khi bàn giao"
        elif 'Support' in ct:
            note = "Giới thiệu thực tập bộ phận IT nội bộ, Helpdesk, Onsite Support"
        else:
            note = "Tạm hoãn thực tập, bố trí học trả nợ dứt điểm cùng K25"
            
        row_vals = [stt, ct, cnt, pct, note]
        for col_idx, val in enumerate(row_vals, start=1):
            cell = ws1.cell(row=curr_r, column=col_idx, value=val)
            cell.font = font_data
            cell.border = thin_border
            if col_idx in [1, 3, 4]:
                cell.alignment = align_center
            else:
                cell.alignment = align_left
        stt += 1
        curr_r += 1

    # =========================================================================
    # SHEET 2: 02_Danh_Sach_Chi_Tiet_Sinh_Vien
    # =========================================================================
    ws2 = wb.create_sheet('02_Danh_Sach_Chi_Tiet_Sinh_Vien')
    ws2.views.sheetView[0].showGridLines = True
    
    headers_s2 = [
        "STT", "Cơ sở", "Mã SV", "Họ và Tên", "Email", "Số ĐT", "Lớp Học Tập", 
        "Trạng thái Học vụ", "Số môn nợ", "Danh sách môn nợ", 
        "Điểm FE", "Điểm BE", "Điểm Đồ án", "Ngoại ngữ", 
        "Xếp loại Năng lực & Định hướng", "Mức độ Sẵn sàng", "Ghi chú Hành động Đào tạo"
    ]
    
    ws2.append(headers_s2)
    ws2.row_dimensions[1].height = 25
    for col_idx in range(1, len(headers_s2)+1):
        cell = ws2.cell(row=1, column=col_idx)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_center
        cell.border = thin_border
        
    for idx, r in enumerate(records, start=1):
        r_idx = idx + 1
        ws2.row_dimensions[r_idx].height = 20
        
        row_data = [
            idx,
            r['campus'],
            r['student_code'],
            r['full_name'],
            r['email'],
            r['phone'],
            r['classes'],
            r['flow_status'],
            r['failed_count'],
            ', '.join(str(c) for c in r['failed_courses_list'] if c),
            r['avg_fe'] if r['avg_fe'] is not None else '-',
            r['avg_be'] if r['avg_be'] is not None else '-',
            r['avg_project'] if r['avg_project'] is not None else '-',
            r['lang_level'],
            r['career_track'],
            r['readiness_tier'],
            r['action_note']
        ]
        
        for col_idx, val in enumerate(row_data, start=1):
            cell = ws2.cell(row=r_idx, column=col_idx, value=val)
            cell.font = font_data
            cell.border = thin_border
            
            # Alignments
            if col_idx in [1, 2, 3, 6, 9, 11, 12, 13, 14, 16]:
                cell.alignment = align_center
            else:
                cell.alignment = align_left
                
            # Tô màu trạng thái sẵn sàng
            if col_idx == 16:
                if 'Sẵn sàng' in str(val):
                    cell.fill = fill_green
                elif 'Bootcamp' in str(val) or 'Non-Dev' in str(val) or 'Support' in str(val):
                    cell.fill = fill_yellow
                else:
                    cell.fill = fill_red

    # =========================================================================
    # SHEET 3: 03_Nhom_San_Sang_Thuc_Tap (Dev Ready)
    # =========================================================================
    ws3 = wb.create_sheet('03_Nhom_San_Sang_Thuc_Tap')
    ws3.views.sheetView[0].showGridLines = True
    
    headers_s3 = [
        "STT", "Cơ sở", "Mã SV", "Họ và Tên", "Lớp", "Vị trí Đạt chuẩn", 
        "Điểm FE", "Điểm BE", "Điểm Đồ án", "Trình độ Ngoại ngữ", "Số môn nợ", "Phương án Bố trí"
    ]
    ws3.append(headers_s3)
    ws3.row_dimensions[1].height = 25
    for col_idx in range(1, len(headers_s3)+1):
        cell = ws3.cell(row=1, column=col_idx)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_center
        cell.border = thin_border
        
    dev_ready = [r for r in records if r['readiness_tier'] == 'Sẵn sàng thực tập ngay']
    for idx, r in enumerate(dev_ready, start=1):
        r_idx = idx + 1
        ws3.row_dimensions[r_idx].height = 20
        row_data = [
            idx,
            r['campus'],
            r['student_code'],
            r['full_name'],
            r['classes'],
            r['career_track'],
            r['avg_fe'] or '-',
            r['avg_be'] or '-',
            r['avg_project'] or '-',
            r['lang_level'],
            r['failed_count'],
            r['action_note']
        ]
        for col_idx, val in enumerate(row_data, start=1):
            cell = ws3.cell(row=r_idx, column=col_idx, value=val)
            cell.font = font_data
            cell.border = thin_border
            if col_idx in [1, 2, 3, 7, 8, 9, 10, 11]:
                cell.alignment = align_center
            else:
                cell.alignment = align_left

    # =========================================================================
    # SHEET 4: 04_Dinh_Huong_Khac_Va_Hoc_Lai
    # =========================================================================
    ws4 = wb.create_sheet('04_Dinh_Huong_Khac_Va_Hoc_Lai')
    ws4.views.sheetView[0].showGridLines = True
    
    headers_s4 = [
        "STT", "Cơ sở", "Mã SV", "Họ và Tên", "Lớp", "Định hướng Chuyển đổi", 
        "Căn cứ Dữ liệu Điểm", "Số môn nợ", "Kế hoạch Bổ sung Kỹ năng / Xử lý"
    ]
    ws4.append(headers_s4)
    ws4.row_dimensions[1].height = 25
    for col_idx in range(1, len(headers_s4)+1):
        cell = ws4.cell(row=1, column=col_idx)
        cell.font = font_header
        cell.fill = fill_sub_header
        cell.alignment = align_center
        cell.border = thin_border
        
    non_dev_list = [r for r in records if r['flow_status'] in ['Đang học đúng tiến độ K24', 'Xuống học cùng K25'] and r['readiness_tier'] != 'Sẵn sàng thực tập ngay']
    for idx, r in enumerate(non_dev_list, start=1):
        r_idx = idx + 1
        ws4.row_dimensions[r_idx].height = 20
        
        # Căn cứ điểm
        basis = f"FE: {r['avg_fe'] or '-'} | BE: {r['avg_be'] or '-'} | Ngoại ngữ: {r['lang_level']}"
        
        row_data = [
            idx,
            r['campus'],
            r['student_code'],
            r['full_name'],
            r['classes'],
            r['career_track'],
            basis,
            r['failed_count'],
            r['action_note']
        ]
        for col_idx, val in enumerate(row_data, start=1):
            cell = ws4.cell(row=r_idx, column=col_idx, value=val)
            cell.font = font_data
            cell.border = thin_border
            if col_idx in [1, 2, 3, 7, 8]:
                cell.alignment = align_center
            else:
                cell.alignment = align_left
                
    # Auto-adjust column widths for all sheets
    for ws in [ws1, ws2, ws3, ws4]:
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or '')
                if '\n' in val_str:
                    lines = val_str.split('\n')
                    max_len = max(max_len, max(len(l) for l in lines))
                else:
                    max_len = max(max_len, len(val_str))
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 10), 45)
            
    wb.save(output_path)
    print(f"Đã xuất bản file Excel thành công: {output_path}")
    return output_path

if __name__ == '__main__':
    build_k24_excel()
