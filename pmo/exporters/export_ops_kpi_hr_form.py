"""Xuất File Excel KPI & Cơ cấu Lương Phòng Vận hành – QLĐT chuẩn Form HR (áp dụng 01/01/2027).

Kế thừa 100% khung C&B của HR ([HR] Đề xuất tiêu chí đánh giá - NS.CTSV.xlsx):
- Lương cứng đồng loạt: 5.300.000 đ/tháng
- Quỹ lương mục tiêu (100% KPI): 75.000.000 đ (gồm Ngọc Ánh 12.000.000 đ)
- Cấu trúc 3 nhóm A (Khối lượng · trần 120%) + B (B1 Vận hành & AI + B2 Đầu ra & CSKH) + C (Trách nhiệm 10%)
- Bổ sung Cổng chặn Chất lượng: B < 80% chuẩn -> khóa trần A ở 100%; B < 60% -> giảm 50% lương mềm
- Kèm danh sách thực tế 26 lớp Ngắn hạn đang phát sinh điểm danh (31,1 lớp quy đổi · 409 HV LMS)

Output:
  output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/De_Xuat_KPI_Va_Luong_Phong_QLDT_Chuan_Form_HR_2027.xlsx
"""

from __future__ import annotations

import json
from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
ST_SNAPSHOT = ROOT / "data" / "processed" / "shortterm_lms_snapshot.json"
OUT_PATH = (
    ROOT
    / "output"
    / "02_Thong_Ke_Dot_Xuat_Theo_Task"
    / "Excel_Xlsx"
    / "De_Xuat_KPI_Va_Luong_Phong_QLDT_Chuan_Form_HR_2027.xlsx"
)

BASE_SALARY = 5_300_000

# Styles (Rikkei Education x HR Clean Corporate)
RED_DARK = "991B1B"
RED_MAIN = "B91C1C"
RED_SOFT = "FEE2E2"
NAVY = "1E293B"
BLUE_SOFT = "DBEAFE"
GREEN_SOFT = "DCFCE7"
AMBER_SOFT = "FEF3C7"
ZEBRA = "F8FAFC"
BORDER_C = "CBD5E1"
WHITE = "FFFFFF"

thin = Side(style="thin", color=BORDER_C)
med = Side(style="medium", color=NAVY)
B_ALL = Border(left=thin, right=thin, top=thin, bottom=thin)
B_TOT = Border(left=thin, right=thin, top=med, bottom=med)

F_TITLE = Font(name="Calibri", size=14, bold=True, color=WHITE)
F_SUB = Font(name="Calibri", size=10, italic=True, color="475569")
F_SEC = Font(name="Calibri", size=11, bold=True, color=RED_DARK)
F_HDR = Font(name="Calibri", size=10, bold=True, color=WHITE)
F_BOLD = Font(name="Calibri", size=10, bold=True, color=NAVY)
F_NORM = Font(name="Calibri", size=10, color=NAVY)
F_IN = Font(name="Calibri", size=10, bold=True, color="1D4ED8")
F_TOT = Font(name="Calibri", size=10, bold=True, color=RED_DARK)

FL_TITLE = PatternFill("solid", fgColor=RED_DARK)
FL_HDR = PatternFill("solid", fgColor=NAVY)
FL_HDR_RED = PatternFill("solid", fgColor=RED_MAIN)
FL_SEC = PatternFill("solid", fgColor=RED_SOFT)
FL_IN = PatternFill("solid", fgColor=BLUE_SOFT)
FL_GREEN = PatternFill("solid", fgColor=GREEN_SOFT)
FL_AMBER = PatternFill("solid", fgColor=AMBER_SOFT)
FL_ZEBRA = PatternFill("solid", fgColor=ZEBRA)

AL_L = Alignment(horizontal="left", vertical="center", wrap_text=True)
AL_C = Alignment(horizontal="center", vertical="center", wrap_text=True)
AL_R = Alignment(horizontal="right", vertical="center", wrap_text=True)

FMT_VND = "#,##0"
FMT_PCT = "0.0%"
FMT_DEC = "0.0"


def style_range(ws, c1, r1, c2, r2, *, font=None, fill=None, border=None, align=None, num_fmt=None):
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            cell = ws.cell(r, c)
            if font:
                cell.font = font
            if fill:
                cell.fill = fill
            if border:
                cell.border = border
            if align:
                cell.alignment = align
            if num_fmt:
                cell.number_format = num_fmt


def banner(ws, max_col: int, title: str, sub: str):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c1.font = F_TITLE
    c1.fill = FL_TITLE
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c2 = ws.cell(2, 1, sub)
    c2.font = F_SUB
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20


def set_widths(ws, widths: dict[int, float]):
    for col, w in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = w


# ---------------------------------------------------------------------------
# Cấu hình 7 nhân sự & danh mục tiêu chí chi tiết (A / B1 / B2 / C)
# ---------------------------------------------------------------------------
STAFF_SPECS = [
    {
        "sheet": "02_Phieu_QL_Xuan_Bach",
        "code": "NS01",
        "name": "Nguyễn Xuân Bách",
        "role": "Quản lý chung & QLCL các khóa đào tạo",
        "target_income": 16_000_000,
        "probation": "Không",
        "wA": 25,
        "wB1": 30,
        "wB2": 35,
        "wC": 10,
        "A": [
            ("QL-A1", "Quy mô quản trị toàn phòng (lớp quy đổi 2 hệ)", 0.15, 55, 55, "Quản lý chung 20 lớp PTIT + 26 lớp Ngắn hạn + 5 lớp OJT; tối ưu phân bổ tải cho 6 nhân sự", "Tổng lớp quy đổi 2 hệ / 55"),
            ("QL-A2", "Thiết lập khung khóa mới & Đề án phát sinh", 0.10, 10, 10, "Ban hành quy trình & khung vận hành cho 100% khóa học mới; xử lý đề án BGĐ giao", "Điểm nghiệm thu đề án / 10 (thang 1-3-5)"),
        ],
        "B1": [
            ("QL-B1", "Chuẩn hóa quy trình & Ứng dụng AI toàn phòng", 0.15, 100, 100, "Dẫn dắt >= 80% nhân sự dùng AI giảm giờ hành chính; vận hành hệ thống báo cáo QLCL tự động", "% nhân sự áp dụng AI & nghiệm thu quy trình"),
            ("QL-B2", "Xử lý sự cố leo thang (<= 48h) & Báo cáo tuần 02 định vị", 0.15, 100, 100, "Xử lý dứt điểm 100% sự cố leo thang <= 48h; gửi BC tuần 02 định vị trước 17h Thứ 6", "% đúng hạn BC tuần & SLA sự cố (Mục tiêu 100%)"),
        ],
        "B2": [
            ("QL-B3", "Chỉ số sức khỏe & Đủ ĐK thi bình quân 2 hệ (%)", 0.15, 85, 85, "PTIT đủ ĐK thi >= 85%; Ngắn hạn duy trì học tập >= 85%", "Cổng báo cáo QLĐT (2 hệ)"),
            ("QL-B4", "Điểm hài lòng học viên (CSAT) bình quân toàn phòng (%)", 0.10, 86, 86, "Điểm hài lòng toàn phòng >= 4,3/5,0 (quy đổi 86%)", "Phiếu khảo sát định kỳ 2 hệ"),
            ("QL-B5", "Hiệu quả đầu ra OJT & Kết nối Doanh nghiệp (%)", 0.10, 92, 92, "Giám sát chỉ tiêu OJT đúng hạn (>= 95%), hoàn thành OJT (>= 92%) & kết nối DN", "Báo cáo OJT & kết nối DN"),
        ],
    },
    {
        "sheet": "03_Phieu_KT_Xuan_Chinh",
        "code": "NS02",
        "name": "Mai Xuân Chinh",
        "role": "TKB (15%) · Khảo thí 2 hệ (35%) · Học lại (30%) · Ứng dụng AI (15%) · Trách nhiệm (5%)",
        "target_income": 9_000_000,
        "probation": "Không",
        "has_ptit_exam_toggle": True,
        "custom_groups": [
            {
                "key": "G1",
                "title": "1. SẮP XẾP THỜI KHÓA BIỂU & GIẢNG ĐƯỜNG — 15% (PTIT + Đối tác Jaxtina)",
                "short": "1. TKB & Giảng đường",
                "weight": 15,
                "cap_mult": 1.0,
                "items": [
                    ("TKB-01", "Xếp TKB tuần/học kỳ & phân bổ giảng đường đúng hạn (%)", 0.05, 100, 100, "Checklist: (1) Xếp lịch phòng HN/HCM & Jaxtina -> (2) Kiểm tra giới hạn phòng HCM <16h30 -> (3) Đồng bộ LMS trước 17h Thứ 6", "Số buổi xếp đúng hạn / Tổng buổi mở (LMS + Bảng giảng đường)"),
                    ("TKB-02", "Độ chính xác lịch học (không trùng phòng/GV/ca SV) (%)", 0.05, 98, 98, "Checklist: (1) 0 trùng phòng -> (2) 0 trùng GV bộ môn -> (3) 0 đổi lịch gấp <24h do lỗi xếp lịch", "Số buổi chuẩn lịch / Tổng buổi học tháng (>= 98%, LMS)"),
                    ("TKB-03", "Điều chỉnh lịch phát sinh & tối ưu sử dụng phòng (%)", 0.05, 100, 100, "Checklist: (1) Xử lý bù buổi/nghỉ lễ/lịch định hướng <=4h -> (2) Thông báo đủ GV/CVHT -> (3) 0 ca hủy do thiếu phòng", "Số ca điều chỉnh đúng SLA / Tổng ca phát sinh (LMS/Group)"),
                ],
            },
            {
                "key": "G2",
                "title": "2. CÔNG TÁC KHẢO THÍ 2 HỆ (TÁCH PTIT & NGẮN HẠN) — 35%",
                "short": "2. Khảo thí 2 hệ",
                "weight": 35,
                "cap_mult": 1.0,
                "items": [
                    ("KT-PTIT", "Khảo thí Hệ Dài hạn PTIT (tự động quy đổi theo KT-NH nếu tháng không có ca thi PTIT) (%)", 0.10, 100, 100, "Checklist 6 bước: (1) Chốt R-Point/bảo lãnh >=48h -> (2) Chia phòng/SBD -> (3) In & niêm phong đề -> (4) Coi thi/biên bản -> (5) Bàn giao chấm <=24h -> (6) Nhập điểm <=24h", "Số đợt thi PTIT đạt đủ 6 bước / Tổng đợt phát sinh (LMS)"),
                    ("KT-NH", "Khảo thí Hệ Ngắn hạn — Thi kết thúc module hàng tháng (%)", 0.10, 100, 100, "Checklist 4 bước: (1) Lập DS lớp đến hạn thi module -> (2) Xếp lịch thi/Hội đồng Mentor -> (3) Tổ chức giám sát/đánh giá -> (4) Cập nhật kết quả module <=48h", "Số lớp Ngắn hạn thi module đúng hạn / Tổng lớp đến hạn"),
                    ("KT-AT", "An toàn quy chế, bảo mật đề & chính xác điểm thi 2 hệ (%)", 0.10, 100, 100, "Checklist: (1) 0 lỗi sai/thiếu/lộ đề -> (2) 0 lỗi nhập nhầm điểm -> (3) 100% ca thi đủ biên bản niêm phong lưu kho", "Biên bản bàn giao đề & Biên bản coi thi (Kho khảo thí)"),
                    ("KT-PK", "Xử lý phúc khảo, hồ sơ bảo lãnh & bảng kê thù lao coi thi (%)", 0.05, 100, 100, "Checklist: (1) Tiếp nhận & giải quyết phúc khảo <=3 ngày -> (2) Cập nhật bảo lãnh trước thi -> (3) Chốt bảng thù lao coi thi trước ngày 05", "DS phúc khảo & Xác nhận Phòng Kế toán"),
                ],
            },
            {
                "key": "G3",
                "title": "3. TỔ CHỨC HỌC LẠI & HỌC GHÉP (PTIT 24% · NGẮN HẠN 6%) — 30%",
                "short": "3. Tổ chức Học lại",
                "weight": 30,
                "cap_mult": 1.0,
                "items": [
                    ("HL-PTIT-01", "[PTIT] Tổng hợp DS SV trượt môn (<=5 ngày) & phân luồng lớp học lại (%)", 0.08, 100, 100, "Checklist: (1) Rà soát 100% SV trượt sau công bố điểm <=5 ngày -> (2) Phân loại học lại/học ghép -> (3) Gửi thông báo đăng ký rõ lộ trình", "Số SV trượt PTIT được phân luồng đúng hạn / Tổng SV cần học lại"),
                    ("HL-PTIT-02", "[PTIT] Mở lớp, xếp lịch không trùng chính khóa & đồng bộ LMS (%)", 0.06, 100, 100, "Checklist: (1) Mở lớp đúng kế hoạch -> (2) Đối chiếu 0 trùng lịch chính khóa của SV -> (3) Tạo lớp & gán đủ tài khoản SV/GV trên LMS", "Số lớp học lại PTIT mở đúng hạn & 0 trùng lịch / Tổng lớp mở"),
                    ("HL-PTIT-03", "[PTIT] Theo dõi chuyên cần & tỷ lệ Đủ ĐK thi lại của lớp học lại (%)", 0.05, 85, 85, "Checklist: (1) Theo dõi điểm danh hàng tuần -> (2) Phối hợp QLĐT cơ sở nhắc SV vắng -> (3) Đạt tỷ lệ Đủ ĐK thi lại >=85%", "Tỷ lệ Đủ ĐK thi lại các lớp học lại (Báo cáo LMS)"),
                    ("HL-PTIT-04", "[PTIT] Tổ chức thi lại & cập nhật xóa nợ môn lên LMS (<=48h) (%)", 0.05, 100, 100, "Checklist: (1) Tổ chức thi lại đúng quy chế -> (2) Nhập điểm & cập nhật trạng thái QUA MÔN lên LMS <=48h -> (3) 0 SV bị treo nợ môn ảo", "Đối soát bảng điểm thi lại vs Hồ sơ SV trên LMS"),
                    ("HL-NH-01", "[Ngắn hạn] Xếp lịch thi lại module / ghép học lại module cho HV chưa đạt (%)", 0.06, 100, 100, "Checklist: (1) Chốt DS HV trượt module sau thi <=3 ngày -> (2) Phối hợp CTSV xếp lịch thi lại/ghép lớp học lại -> (3) Cập nhật kết quả đạt module", "Số HV trượt module được sắp xếp thi/học lại đúng hạn / Tổng HV cần xử lý"),
                ],
            },
            {
                "key": "G4",
                "title": "4. ỨNG DỤNG AI VÀO VẬN HÀNH — 15% (TRỌNG TÂM TỐI ƯU CÔNG NGHỆ)",
                "short": "4. Ứng dụng AI",
                "weight": 15,
                "cap_mult": 1.0,
                "items": [
                    ("AI-01", "Ứng dụng AI/công cụ rà soát trùng TKB & lọc DS ĐK dự thi 2 hệ (%)", 0.06, 100, 100, "Checklist: (1) Áp dụng công cụ tự động kiểm tra trùng phòng/GV -> (2) Tự động lọc DS ĐK thi từ LMS -> (3) Giảm >=30% thời gian làm thủ công", "Công cụ/quy trình chạy thực tế (QL phòng nghiệm thu tháng)"),
                    ("AI-02", "Ứng dụng AI tổng hợp DS Học lại & gửi thông báo lịch/điểm tự động (%)", 0.05, 100, 100, "Checklist: (1) Tự động lọc SV trượt & kiểm tra trùng lịch khi ghép lớp học lại -> (2) Tự động hóa thông báo lịch thi/điểm thi cho SV & GV", "Sản phẩm/luồng tự động đang vận hành (QL phòng nghiệm thu)"),
                    ("AI-03", "Đóng góp sáng kiến cải tiến / Chuẩn hóa mẫu AI dùng chung cho phòng (%)", 0.04, 100, 100, "Checklist: (1) Tối thiểu 1 cải tiến/mẫu prompt hoặc bảng tự động mỗi tháng -> (2) Bàn giao hướng dẫn dùng chung cho team QLĐT", "Nhật ký sáng kiến AI & nghiệm thu hàng tháng"),
                ],
            },
            {
                "key": "G5",
                "title": "5. TRÁCH NHIỆM & PHỐI HỢP NỘI BỘ — 5% (CHUẨN HR)",
                "short": "5. Trách nhiệm & Phối hợp",
                "weight": 5,
                "cap_mult": 1.0,
                "items": [
                    ("TN-01", "Trách nhiệm, chủ động & phối hợp liên cơ sở (HN/HCM/Ngắn hạn) (thang 40–100)", 0.05, 100, 100, "Checklist: (1) Tuân thủ giao ban tuần -> (2) Phản hồi phối hợp kịp thời -> (3) Không đứt gãy thông tin giữa PTIT & Ngắn hạn", "Thang hành vi 40–100 chuẩn HR (QL phòng chấm)"),
                ],
            },
        ],
        "extra_bonuses": [
            ("PS-01", "Phát sinh xếp TKB & phòng cho lớp Ngắn hạn mới / lớp đối tác yêu cầu thêm", 1.5, 0, "Cộng +1,5 điểm cho mỗi lớp mới phát sinh ngoài kế hoạch tháng (VD: lớp đối tác Jaxtina, khóa ngắn hạn mới mở)", "Xác nhận khai giảng / Lịch học LMS"),
            ("PS-02", "Phát sinh tổ chức đợt thi / ca thi đột xuất ngoài kế hoạch", 1.0, 0, "Cộng +1,0 điểm cho mỗi ca thi phát sinh đột xuất được tổ chức an toàn, đúng SLA", "Biên bản coi thi & DS phòng thi"),
            ("PS-03", "Phát sinh mở thêm lớp học lại / thi lại tăng cường đột xuất", 1.5, 0, "Cộng +1,5 điểm cho mỗi lớp học lại/thi lại phát sinh ngoài kế hoạch tháng", "Quyết định mở lớp / LMS"),
        ],
        "gate_note": "Lỗi nghiêm trọng (lộ/nhầm đề thi, nhập sai điểm ảnh hưởng xét học vụ, để lớp trống phòng gây khiếu nại tập thể) -> giảm 50% lương mềm.",
    },
    {
        "sheet": "04_Phieu_NH_Ngoc_Anh",
        "code": "NS03",
        "name": "Nguyễn Thị Ngọc Ánh",
        "role": "Vận hành Ngắn hạn (35%) · Chất lượng Đầu ra (40%) · Ứng dụng AI (15%) · Phối hợp (10%)",
        "target_income": 12_000_000,
        "probation": "Không",
        "custom_groups": [
            {
                "key": "G1",
                "title": "1. PHỤ TRÁCH VẬN HÀNH TOÀN BỘ CÁC KHÓA HỆ NGẮN HẠN — 35%",
                "short": "1. Vận hành Ngắn hạn",
                "weight": 35,
                "cap_mult": 1.0,
                "items": [
                    ("NH-VH-01", "Vận hành & theo dõi tiến độ toàn bộ các lớp Ngắn hạn đang mở (26 lớp / 409+ HV) (%)", 0.12, 100, 100, "Checklist: (1) Khởi tạo lớp, tài khoản, Orientation đúng lịch -> (2) Theo dõi điểm danh & tiến độ từng buổi -> (3) Phối hợp Mentor xử lý phát sinh lớp", "Số lớp vận hành đúng tiến độ & đủ quy trình / Tổng lớp mở (LMS)"),
                    ("NH-VH-02", "Độ sạch dữ liệu trạng thái HV & tiến độ báo cáo lớp đúng hạn (%)", 0.13, 95, 95, "Checklist: (1) Cập nhật Đang học/Bảo lưu/Nghỉ <=48h -> (2) Không lệch dữ liệu LMS vs Danh sách tổng -> (3) Nộp báo cáo tuần đúng hạn", "% việc đúng hạn & độ khớp trạng thái HV (>= 95%, LMS/Lark)"),
                    ("NH-VH-03", "Phản hồi & xử lý yêu cầu phát sinh của HV/Mentor đúng SLA (%)", 0.10, 95, 95, "Checklist: (1) Phản hồi HV <4h hành chính -> (2) Xử lý gọn phát sinh học vụ/chuyển lớp/bảo lưu -> (3) Không để tồn đọng yêu cầu quá hạn", "Số yêu cầu xử lý đúng SLA / Tổng yêu cầu phát sinh (>= 95%)"),
                ],
            },
            {
                "key": "G2",
                "title": "2. PHỤ TRÁCH CHẤT LƯỢNG ĐẦU RA CÁC HỆ NGẮN HẠN — 40% (TRỌNG TÂM TGĐ)",
                "short": "2. Chất lượng Đầu ra NH",
                "weight": 40,
                "cap_mult": 1.0,
                "items": [
                    ("NH-CL-01", "Tỷ lệ duy trì học tập, chuyên cần & kéo HV vắng quay lại học (%)", 0.15, 85, 85, "Checklist: (1) Liên hệ 100% HV vắng 2 buổi liên tiếp trong 24h -> (2) Chuyên cần TB >=85% -> (3) Kiểm soát tỷ lệ bỏ ngang <=8%", "Chuyên cần TB & tỷ lệ duy trì trên LMS + Nhật ký CSKH"),
                    ("NH-CL-02", "Tỷ lệ hoàn thành khóa học / dự án đầu ra & bàn giao sang mảng Việc làm (%)", 0.15, 85, 85, "Checklist: (1) Đôn đốc 100% HV làm dự án cuối khóa -> (2) Tỷ lệ hoàn thành khóa >=85% -> (3) Bàn giao đủ hồ sơ đầu ra cho mảng Thực tập/DN (Chị Thúy)", "Tỷ lệ HV hoàn thành đầu ra cuối khóa (>= 85%) & Biên bản bàn giao"),
                    ("NH-CL-03", "CSKH chủ động định kỳ & Điểm hài lòng về dịch vụ CTSV (%)", 0.10, 90, 90, "Checklist: (1) Chăm sóc định kỳ hàng tuần -> (2) Thu thập khảo sát lớp đúng hạn -> (3) Tỷ lệ hài lòng dịch vụ CTSV >=90% (tách bạch lỗi GV)", "Tỷ lệ phản hồi 4-5 sao về CTSV (>= 90%, Khảo sát lớp)"),
                ],
            },
            {
                "key": "G3",
                "title": "3. ỨNG DỤNG AI VÀO CÔNG VIỆC — 15%",
                "short": "3. Ứng dụng AI",
                "weight": 15,
                "cap_mult": 1.0,
                "items": [
                    ("NH-AI-01", "Ứng dụng AI soạn bản tin CSKH, nhắc học & tổng hợp báo cáo lớp (%)", 0.08, 100, 100, "Checklist: (1) Dùng AI cá nhân hóa nội dung CSKH/nhắc bài -> (2) Tự động tổng hợp báo cáo lớp -> (3) Giảm >=30% thời gian hành chính", "Sản phẩm/mẫu AI chạy thực tế (QL phòng nghiệm thu tháng)"),
                    ("NH-AI-02", "Đóng góp sáng kiến quy trình AI & hướng dẫn nhân sự thử việc áp dụng (%)", 0.07, 100, 100, "Checklist: (1) Tối thiểu 1 cải tiến quy trình/công cụ AI mỗi tháng cho hệ Ngắn hạn -> (2) Đào tạo Ngọc Ánh 1 áp dụng đồng bộ", "Nhật ký sáng kiến AI & nghiệm thu hàng tháng"),
                ],
            },
            {
                "key": "G4",
                "title": "4. PHỐI HỢP & TRÁCH NHIỆM CÔNG VIỆC — 10%",
                "short": "4. Phối hợp & Trách nhiệm",
                "weight": 10,
                "cap_mult": 1.0,
                "items": [
                    ("NH-TN-01", "Kèm cặp, phân bổ & kiểm soát chất lượng công việc nhân sự thử việc (%)", 0.05, 100, 100, "Checklist: (1) Lộ trình bàn giao lớp rõ ràng cho Ngọc Ánh 1 -> (2) Review lỗi hàng tuần -> (3) Đánh giá khách quan kết quả thử việc", "Lộ trình kèm cặp & đánh giá của QL phòng"),
                    ("NH-TN-02", "Trách nhiệm, chủ động & phối hợp Khảo thí / Thực tập / Mentor (thang 40–100)", 0.05, 100, 100, "Checklist: (1) Phối hợp Chinh chốt lịch thi module -> (2) Phối hợp Thúy bàn giao HV thực tập/việc làm -> (3) Chủ động báo cáo sớm rủi ro lớp", "Thang hành vi 40–100 chuẩn HR (QL phòng chấm)"),
                ],
            },
        ],
        "extra_bonuses": [
            ("NH-PS1", "Triển khai vận hành trọn quy trình cho khóa Ngắn hạn sản phẩm mới mở", 2.0, 0, "Cộng +2,0 điểm cho mỗi khóa sản phẩm mới mở lần đầu được chuẩn hóa quy trình vận hành trọn gói", "Nghiệm thu khai giảng khóa mới"),
            ("NH-PS2", "Phụ trách thêm lớp Ngắn hạn mới phát sinh vượt định mức chuẩn (15 lớp QĐ/bạn)", 1.5, 0, "Cộng +1,5 điểm cho mỗi lớp mới nhận thêm vượt định mức chuẩn mà vẫn giữ chất lượng >=80%", "Danh sách phân công lớp tháng"),
            ("NH-PS3", "Học viên cũ đăng ký học tiếp khóa nâng cao nhờ CSKH tốt", 1.0, 0, "Cộng +1,0 điểm cho mỗi HV cũ tái đăng ký khóa mới có ghi nhận từ hoạt động CSKH", "Xác nhận Tuyển sinh / Kế toán"),
        ],
        "gate_note": "Lỗi nghiêm trọng (gian lận dữ liệu HV, bỏ mặc phản ánh gây khiếu nại tập thể/khủng hoảng) -> giảm 50% lương mềm.",
    },
    {
        "sheet": "05_Phieu_NH_Ngoc_Anh_1",
        "code": "NS04",
        "name": "Nguyễn Thị Ngọc Ánh 1",
        "role": "THỬ VIỆC — Vận hành & CSKH Hệ Ngắn hạn (Đệm thử việc 85%)",
        "target_income": 11_000_000,
        "probation": "Có",
        "is_probation_eval": True,
        "custom_groups": [
            {
                "key": "G1",
                "title": "1. NẮM BẮT QUY TRÌNH, SẢN PHẨM & HỆ THỐNG NGẮN HẠN — 25% (TIÊU CHÍ THỬ VIỆC)",
                "short": "1. Nắm quy trình & LMS",
                "weight": 25,
                "cap_mult": 1.0,
                "items": [
                    ("TVNH-01", "Nắm vững quy trình vận hành, chính sách học vụ & thao tác LMS/Lark (%)", 0.15, 85, 85, "Checklist: (1) Đọc hiểu 100% quy chế vận hành Ngắn hạn -> (2) Thao tác chuẩn tạo lớp, điểm danh, cập nhật trạng thái -> (3) Bài kiểm tra nghiệp vụ >=85%", "Bài kiểm tra nghiệp vụ cuối tháng 1 & QL nghiệm thu"),
                    ("TVNH-02", "Hiểu lộ trình & đặc thù các khóa Ngắn hạn được bàn giao (%)", 0.10, 100, 100, "Checklist: (1) Nắm cấu trúc module, yêu cầu đầu ra của các khóa phụ trách (BrSE, Java, BA, AI...) -> (2) Giải đáp đúng thắc mắc cơ bản của HV", "Đánh giá của Ngọc Ánh (mentor) & QL phòng"),
                ],
            },
            {
                "key": "G2",
                "title": "2. THỰC THI VẬN HÀNH & CSKH TRÊN NHÓM LỚP BÀN GIAO — 40% (TIÊU CHÍ THỬ VIỆC)",
                "short": "2. Thực thi lớp & CSKH",
                "weight": 40,
                "cap_mult": 1.0,
                "items": [
                    ("TVNH-03", "Vận hành độc lập nhóm lớp bàn giao (T1: 5–6 lớp · T2: 10–12 lớp) (%)", 0.15, 100, 100, "Checklist: (1) Điểm danh, gửi tài nguyên, nhắc lịch học đúng giờ -> (2) Phối hợp Mentor không để sót buổi -> (3) Hoàn thành đủ tiến độ bàn giao lớp", "Số lớp vận hành độc lập đúng chuẩn / Kế hoạch thử việc"),
                    ("TVNH-04", "Thực hiện CSKH chủ động & cập nhật sạch dữ liệu học viên (%)", 0.15, 95, 95, "Checklist: (1) Gọi/nhắn 100% HV vắng 2 buổi liên tiếp trong 24h -> (2) Phản hồi HV <4h -> (3) Cập nhật trạng thái Đang học/Bảo lưu đúng thực tế", "Log CSKH & đối soát trạng thái HV trên LMS (>= 95%)"),
                    ("TVNH-05", "Độ chính xác nghiệp vụ & báo cáo lớp (giảm lỗi lặp lại) (%)", 0.10, 95, 95, "Checklist: (1) Nộp báo cáo lớp đúng hạn -> (2) Không mắc lỗi lặp lại đã được nhắc nhở -> (3) Độ chính xác dữ liệu >=95%", "Kiểm tra chéo của Ngọc Ánh & QL phòng (>= 95%)"),
                ],
            },
            {
                "key": "G3",
                "title": "3. ỨNG DỤNG CÔNG CỤ / AI CƠ BẢN TRONG CÔNG VIỆC — 15% (TIÊU CHÍ THỬ VIỆC)",
                "short": "3. Ứng dụng AI cơ bản",
                "weight": 15,
                "cap_mult": 1.0,
                "items": [
                    ("TVNH-06", "Áp dụng thành thạo mẫu AI & công cụ tự động của phòng vào CSKH/Báo cáo (%)", 0.15, 100, 100, "Checklist: (1) Dùng AI soạn bản tin chăm sóc lớp, nhắc bài học viên -> (2) Tổng hợp phản hồi khảo sát & báo cáo tuần nhanh gọn", "Sản phẩm thực tế nộp hàng tuần (QL nghiệm thu)"),
                ],
            },
            {
                "key": "G4",
                "title": "4. THÁI ĐỘ, KỶ LUẬT & HÒA NHẬP ĐỘI NGŨ — 20% (TIÊU CHÍ THỬ VIỆC)",
                "short": "4. Thái độ & Kỷ luật",
                "weight": 20,
                "cap_mult": 1.0,
                "items": [
                    ("TVNH-07", "Kỷ luật giờ giấc, báo cáo định kỳ & tinh thần tiếp thu góp ý (thang 40–100)", 0.10, 100, 100, "Checklist: (1) Đúng giờ làm việc & họp giao ban -> (2) Báo cáo cuối ngày/tuần đủ -> (3) Cầu thị, sửa sai nhanh", "Đánh giá của QL phòng & Mentor hướng dẫn"),
                    ("TVNH-08", "Chủ động phối hợp với Ngọc Ánh, Mentor & các mảng liên quan (thang 40–100)", 0.10, 100, 100, "Checklist: (1) Chủ động hỏi khi gặp ca khó, không tự ý xử lý sai quy chế -> (2) Phối hợp tốt Khảo thí & Thực tập", "Thang hành vi 40–100 chuẩn HR"),
                ],
            },
        ],
        "gate_note": "Điều kiện Đạt Thử việc: Tổng điểm >= 80/100 và không có mục lớn nào dưới 70% trọng số -> Đề xuất ký hợp đồng chính thức.",
    },
    {
        "sheet": "06_Phieu_PTIT_My_Phuoc",
        "code": "NS05",
        "name": "Trần Thị Mỹ Phước",
        "role": "PTIT HCM (25%) · QLCL HCM (25%) · Quy trình ĐT (15%) · Phản hồi SV (20%) · AI (15%)",
        "target_income": 9_000_000,
        "probation": "Không",
        "custom_groups": [
            {
                "key": "G1",
                "title": "1. PHỤ TRÁCH VẬN HÀNH CÁC LỚP PTIT CƠ SỞ HCM — 25%",
                "short": "1. Vận hành PTIT HCM",
                "weight": 25,
                "cap_mult": 1.0,
                "items": [
                    ("HCM-VH-01", "Vận hành toàn bộ các lớp PTIT HCM (KS25, KS26, KS24 OJT & lớp đối tác HCM) (%)", 0.15, 100, 100, "Checklist: (1) Theo dõi lịch học, điểm danh, phối hợp GV bộ môn/TG hàng ngày -> (2) Chốt R-Point đúng hạn -> (3) Điều phối thủ tục học vụ cơ sở HCM", "Số lớp HCM vận hành đúng tiến độ / Tổng lớp HCM (LMS)"),
                    ("HCM-VH-02", "Độ sạch dữ liệu học vụ HCM (đồng bộ LMS – Danh sách Master <=48h) (%)", 0.10, 95, 95, "Checklist: (1) Cập nhật mọi ca Bảo lưu/Chuyển khóa/Đình chỉ <=48h -> (2) Xử lý dứt điểm lệch trạng thái giữa LMS & Hồ sơ tổng", "% cập nhật đúng hạn & 0 lệch trạng thái (>= 95%)"),
                ],
            },
            {
                "key": "G2",
                "title": "2. PHỤ TRÁCH QUẢN LÝ CHẤT LƯỢNG (QLCL) CÁC LỚP HCM — 25%",
                "short": "2. QLCL các lớp HCM",
                "weight": 25,
                "cap_mult": 1.0,
                "items": [
                    ("HCM-QL-01", "Chỉ số học tập & Tỷ lệ sinh viên HCM Đủ điều kiện dự thi (%)", 0.15, 85, 85, "Checklist: (1) Theo dõi cảnh báo vắng CC/thiếu BT hằng ngày -> (2) Đôn đốc giảm lớp Đỏ >20% (như HCM-CNTT7, HCM-K26-CNTT1) -> (3) Đủ ĐK thi TB >=85%", "Tỷ lệ Đủ ĐK thi TB cơ sở HCM (>= 85%, Cổng báo cáo QLĐT)"),
                    ("HCM-QL-02", "Cố vấn học tập 1–1 nhóm SV cảnh báo Đỏ/Vàng & liên hệ phụ huynh (%)", 0.10, 95, 95, "Checklist: (1) Liên hệ 100% SV tầng Đỏ/Vàng & PH (khi cần) -> (2) Ghi nhận nguyên nhân & phương án kèm cặp -> (3) Theo dõi chuyển tầng xanh/vàng", "% SV Đỏ/Vàng HCM được cố vấn đúng quy trình (>= 95%, Log)"),
                ],
            },
            {
                "key": "G3",
                "title": "3. LÀM QUY TRÌNH, QUY ĐỊNH ĐÀO TẠO — 15%",
                "short": "3. Quy trình & Quy định",
                "weight": 15,
                "cap_mult": 1.0,
                "items": [
                    ("HCM-QT-01", "Soạn thảo, cập nhật & chuẩn hóa quy trình, quy định, biểu mẫu đào tạo (%)", 0.10, 100, 100, "Checklist: (1) Xây dựng/sửa đổi quy trình học vụ đúng tiến độ QL giao -> (2) Biểu mẫu rõ ràng, áp dụng được ngay cho 2 cơ sở HN & HCM", "Số tài liệu quy trình hoàn thành & được QL/BGĐ phê duyệt"),
                    ("HCM-QT-02", "Rà soát tuân thủ quy định đào tạo & đề xuất khắc phục điểm bất cập (%)", 0.05, 100, 100, "Checklist: (1) Kiểm tra chéo việc tuân thủ quy chế học vụ định kỳ -> (2) Tổng hợp các lỗ hổng thực tế & đề xuất bản cập nhật quy định", "Báo cáo rà soát tuân thủ quy định định kỳ"),
                ],
            },
            {
                "key": "G4",
                "title": "4. TRAO ĐỔI & PHẢN HỒI SINH VIÊN — 20%",
                "short": "4. Trao đổi & Phản hồi SV",
                "weight": 20,
                "cap_mult": 1.0,
                "items": [
                    ("HCM-PH-01", "Tốc độ phản hồi (<4h) & xử lý dứt điểm thắc mắc/thủ tục của SV–PH HCM (%)", 0.10, 95, 95, "Checklist: (1) Phản hồi mọi yêu cầu SV/PH <4h giờ hành chính -> (2) Cấp giấy tờ/xử lý đơn từ đúng hạn -> (3) Không bỏ sót phản ánh", "Số yêu cầu xử lý đúng SLA / Tổng yêu cầu tiếp nhận (>= 95%)"),
                    ("HCM-PH-02", "Điểm hài lòng của SV HCM về dịch vụ hỗ trợ QLĐT & 0 khiếu nại leo thang (%)", 0.10, 90, 90, "Checklist: (1) Giao tiếp chuẩn mực giáo dục, xử lý thấu đáo -> (2) CSAT dịch vụ QLĐT >=90% -> (3) Không phát sinh khiếu nại leo thang do chậm trễ", "Khảo sát hài lòng SV định kỳ (>= 90%) & Nhật ký sự cố"),
                ],
            },
            {
                "key": "G5",
                "title": "5. ỨNG DỤNG AI VÀO CÔNG VIỆC — 15%",
                "short": "5. Ứng dụng AI",
                "weight": 15,
                "cap_mult": 1.0,
                "items": [
                    ("HCM-AI-01", "Ứng dụng AI/công cụ cảnh báo sớm, gửi thông báo PH & báo cáo cơ sở HCM (%)", 0.08, 100, 100, "Checklist: (1) Dùng Cổng QLĐT & AI lọc nhanh SV nguy cơ hàng ngày -> (2) Tự động hóa soạn thông báo/thư cố vấn gửi SV & phụ huynh", "Công cụ/quy trình chạy thực tế (QL phòng nghiệm thu)"),
                    ("HCM-AI-02", "Ứng dụng AI chuẩn hóa văn bản quy trình đào tạo & đóng góp sáng kiến tháng (%)", 0.07, 100, 100, "Checklist: (1) Dùng AI rà soát, cấu trúc hóa tài liệu quy định đào tạo nhanh chuẩn -> (2) Đóng góp ít nhất 1 cải tiến quy trình/tháng", "Tài liệu nghiệm thu & Nhật ký sáng kiến AI"),
                ],
            },
        ],
        "extra_bonuses": [
            ("HCM-PS1", "Phụ trách thêm lớp mới / lớp đối tác (Jaxtina) phát sinh thêm tại cơ sở HCM", 1.5, 0, "Cộng +1,5 điểm cho mỗi lớp phát sinh thêm ngoài danh sách lớp HCM đầu tháng", "Danh sách phân công lớp HCM"),
            ("HCM-PS2", "Hoàn thiện & ban hành bộ quy trình/quy định trọng yếu áp dụng toàn viện", 2.0, 0, "Cộng +2,0 điểm cho mỗi bộ quy chế/quy trình lớn được BGĐ phê duyệt ban hành toàn hệ thống", "Quyết định ban hành của BGĐ"),
        ],
        "gate_note": "Lỗi nghiêm trọng (sai lệch dữ liệu học vụ cố ý, bỏ mặc khiếu nại SV/PH gây khủng hoảng tại cơ sở HCM) -> giảm 50% lương mềm.",
    },
    {
        "sheet": "07_Phieu_OJT_Phuong_Thuy",
        "code": "NS06",
        "name": "Hoàng Phương Thúy",
        "role": "Thực tập PTIT (35%) · Thực tập Ngắn hạn (30%) · Kế hoạch & Báo cáo (20%) · AI (15%)",
        "target_income": 9_000_000,
        "probation": "Không",
        "custom_groups": [
            {
                "key": "G1",
                "title": "1. XỬ LÝ CÁC VẤN ĐỀ THỰC TẬP HỆ DÀI HẠN PTIT — 35%",
                "short": "1. Thực tập PTIT",
                "weight": 35,
                "cap_mult": 1.0,
                "items": [
                    ("TT-PT-01", "Tỷ lệ SV PTIT có vị trí thực tập OJT đúng hạn & đủ hồ sơ chuẩn (%)", 0.15, 95, 95, "Checklist: (1) Đảm bảo >=95% SV đủ ĐK (KS24: 169 SV & các kỳ mới) có nơi OJT đúng hạn -> (2) 100% đủ hồ sơ, nhật ký, đánh giá DN trên hệ thống", "Danh sách phân bổ OJT & Hồ sơ lưu hệ thống (>= 95%)"),
                    ("TT-PT-02", "Tỷ lệ hoàn thành kỳ OJT đạt chuẩn & xử lý phát sinh DN–SV (<=48h) (%)", 0.10, 92, 92, "Checklist: (1) Theo sát quá trình OJT, hạn chế bỏ ngang/bị DN trả về (>=92% đạt) -> (2) Xử lý dứt điểm 100% phát sinh/đổi vị trí <=48h", "Đánh giá DN cuối kỳ & Nhật ký xử lý phát sinh OJT"),
                    ("TT-PT-03", "Kết nối giới thiệu việc làm / Tỷ lệ SV PTIT được DN giữ lại sau OJT (%)", 0.10, 100, 100, "Checklist: (1) Phối hợp DN đánh giá năng lực đầu ra -> (2) Đạt 100% chỉ tiêu tỷ lệ có việc làm / được DN giữ lại theo đợt", "Xác nhận nhận việc / Offer từ Doanh nghiệp"),
                ],
            },
            {
                "key": "G2",
                "title": "2. XỬ LÝ CÁC VẤN ĐỀ THỰC TẬP & VIỆC LÀM HỆ NGẮN HẠN — 30%",
                "short": "2. Thực tập Ngắn hạn",
                "weight": 30,
                "cap_mult": 1.0,
                "items": [
                    ("TT-NH-01", "Tiếp nhận đầu ra Ngắn hạn, hỗ trợ CV/phỏng vấn & phân bổ cơ hội DN (%)", 0.15, 100, 100, "Checklist: (1) Tiếp nhận 100% hồ sơ HV tốt nghiệp từ Ngọc Ánh -> (2) Hỗ trợ hoàn thiện CV, mock interview -> (3) Gửi hồ sơ ứng tuyển đúng hẹn", "Số HV Ngắn hạn đủ ĐK được kết nối / Tổng HV bàn giao"),
                    ("TT-NH-02", "Duy trì, mở rộng đối tác DN & đạt chỉ tiêu ca kết nối việc làm Ngắn hạn (%)", 0.15, 100, 100, "Checklist: (1) Chăm sóc & mở mới đối tác DN tiếp nhận HV Ngắn hạn -> (2) Theo dõi kết quả phỏng vấn -> (3) Đạt 100% chỉ tiêu chốt việc làm đợt", "Danh sách DN đối tác & Xác nhận phỏng vấn/nhận việc"),
                ],
            },
            {
                "key": "G3",
                "title": "3. LÊN KẾ HOẠCH & TỔNG HỢP CÁC BÁO CÁO THỰC TẬP — 20%",
                "short": "3. Kế hoạch & Báo cáo TT",
                "weight": 20,
                "cap_mult": 1.0,
                "items": [
                    ("TT-KH-01", "Lập kế hoạch thực tập chi tiết từng kỳ/đợt cho 2 hệ (trước >=15 ngày) (%)", 0.10, 100, 100, "Checklist: (1) Ban hành kế hoạch OJT đầy đủ mốc thời gian, phân bổ DN, tiêu chí nghiệm thu trước kỳ >=15 ngày -> (2) Phối hợp thống nhất với QLĐT & CTSV", "Kế hoạch OJT được QL phòng / BGĐ phê duyệt đúng hạn"),
                    ("TT-KH-02", "Tổng hợp báo cáo tiến độ & cảnh báo rủi ro thực tập hàng tuần (17h T6) (%)", 0.10, 100, 100, "Checklist: (1) Nộp báo cáo tuần đúng hạn 17h Thứ 6 -> (2) Số liệu khớp 100% thực tế 2 hệ -> (3) Cảnh báo sớm SV có nguy cơ dừng thực tập", "Báo cáo tuần OJT gửi QL phòng & BGĐ"),
                ],
            },
            {
                "key": "G4",
                "title": "4. ỨNG DỤNG AI VÀO CÔNG VIỆC — 15%",
                "short": "4. Ứng dụng AI",
                "weight": 15,
                "cap_mult": 1.0,
                "items": [
                    ("TT-AI-01", "Ứng dụng AI rà soát/tối ưu CV, matching HV–DN & nhắc nhật ký OJT tự động (%)", 0.08, 100, 100, "Checklist: (1) Dùng AI góp ý & chuẩn hóa CV hàng loạt -> (2) Dùng AI đối chiếu kỹ năng HV với JD của DN -> (3) Tự động nhắc nộp nhật ký OJT", "Công cụ/luồng AI chạy thực tế (QL phòng nghiệm thu)"),
                    ("TT-AI-02", "Ứng dụng AI tổng hợp phản hồi DN & báo cáo tuần (giảm >=30% giờ thủ công) (%)", 0.07, 100, 100, "Checklist: (1) Tự động hóa tổng hợp đánh giá DN và báo cáo tuần OJT -> (2) Đóng góp ít nhất 1 cải tiến quy trình/công cụ AI mỗi tháng", "Báo cáo mẫu & Nhật ký sáng kiến AI"),
                ],
            },
        ],
        "extra_bonuses": [
            ("TT-PS1", "Mở mới Doanh nghiệp đối tác ký kết tiếp nhận OJT / tuyển dụng HV Rikkei", 1.5, 0, "Cộng +1,5 điểm cho mỗi DN đối tác mới phát sinh ngoài kế hoạch tháng có tiếp nhận SV/HV", "Biên bản hợp tác / Xác nhận tiếp nhận của DN"),
            ("TT-PS2", "Kết nối thành công ca nhận việc / Offer vượt chỉ tiêu tháng", 1.0, 0, "Cộng +1,0 điểm cho mỗi HV/SV nhận việc chính thức vượt chỉ tiêu kết nối của đợt", "Xác nhận Offer / Nhận việc từ DN"),
        ],
        "gate_note": "Lỗi nghiêm trọng (bỏ mặc sự cố gây mất đối tác DN, báo cáo sai thực tế tình hình OJT) -> giảm 50% lương mềm.",
    },
    {
        "sheet": "08_Phieu_PTIT_Yen_Nhi",
        "code": "NS07",
        "name": "Doãn Thị Yên Nhi",
        "role": "THỬ VIỆC — QLĐT & Vận hành PTIT Hà Nội (Đệm thử việc 85%)",
        "target_income": 9_000_000,
        "probation": "Có",
        "is_probation_eval": True,
        "custom_groups": [
            {
                "key": "G1",
                "title": "1. NẮM BẮT QUY CHẾ PTIT, HỌC VỤ & HỆ THỐNG LMS — 25% (TIÊU CHÍ THỬ VIỆC)",
                "short": "1. Nắm quy chế & LMS",
                "weight": 25,
                "cap_mult": 1.0,
                "items": [
                    ("TVPT-01", "Nắm vững quy chế ĐK dự thi (R-Point, CC, BT, EL), bảo lưu/bảo lãnh & LMS (%)", 0.15, 85, 85, "Checklist: (1) Hiểu đúng quy chế PTIT & quy trình xử lý hồ sơ học vụ -> (2) Thao tác chuẩn LMS, đối soát Master -> (3) Bài kiểm tra nghiệp vụ >=85%", "Bài kiểm tra nghiệp vụ cuối tháng 1 & QL nghiệm thu"),
                    ("TVPT-02", "Nắm rõ danh sách, đặc thù các lớp KS25/KS26 HN & đầu mối GV/TG (%)", 0.10, 100, 100, "Checklist: (1) Nắm danh sách lớp, GV bộ môn, Trợ giảng cơ sở HN -> (2) Hiểu tình trạng nhóm lớp Đỏ/Vàng cần ưu tiên", "Đánh giá trực tiếp của QL phòng"),
                ],
            },
            {
                "key": "G2",
                "title": "2. THỰC THI VẬN HÀNH & CỐ VẤN HỌC TẬP LỚP PTIT HN — 40% (TIÊU CHÍ THỬ VIỆC)",
                "short": "2. Vận hành & Cố vấn HN",
                "weight": 40,
                "cap_mult": 1.0,
                "items": [
                    ("TVPT-03", "Vận hành độc lập nhóm lớp PTIT HN bàn giao (T1: 4–5 lớp · T2: 8–10 lớp) (%)", 0.15, 100, 100, "Checklist: (1) Theo dõi điểm danh/BTVN hằng ngày -> (2) Phối hợp GV bộ môn/TG xử lý phát sinh lớp -> (3) Đạt tiến độ nhận bàn giao lớp", "Số lớp HN vận hành độc lập đúng chuẩn / Kế hoạch thử việc"),
                    ("TVPT-04", "Cố vấn 1–1 nhóm SV Đỏ/Vàng, phản hồi <4h & cập nhật dữ liệu <=48h (%)", 0.15, 95, 95, "Checklist: (1) Liên hệ cố vấn 1-1 SV Đỏ/Vàng & PH (khi cần) -> (2) Phản hồi SV <4h -> (3) Cập nhật Bảo lưu/Chuyển khóa <=48h", "Log cố vấn & đối soát trạng thái học vụ (>= 95%)"),
                    ("TVPT-05", "Độ chính xác báo cáo ngày/tuần & hỗ trợ chốt R-Point đúng hạn (%)", 0.10, 95, 95, "Checklist: (1) Nộp báo cáo đúng hạn -> (2) Không sót SV khi chốt ĐK thi -> (3) Giảm dần lỗi nhắc nhở qua từng tuần", "Kiểm tra chéo của QL phòng (>= 95%)"),
                ],
            },
            {
                "key": "G3",
                "title": "3. ỨNG DỤNG CÔNG CỤ / AI CƠ BẢN TRONG CÔNG VIỆC — 15% (TIÊU CHÍ THỬ VIỆC)",
                "short": "3. Ứng dụng AI cơ bản",
                "weight": 15,
                "cap_mult": 1.0,
                "items": [
                    ("TVPT-06", "Sử dụng thành thạo Cổng báo cáo QLĐT & mẫu AI soạn tin nhắn cố vấn SV/PH (%)", 0.15, 100, 100, "Checklist: (1) Biết đọc & lọc SV Đỏ/Vàng trên Cổng PTIT -> (2) Dùng AI soạn thông báo/thư cố vấn nhanh, chuẩn ngôn phong giáo dục", "Sản phẩm thực tế & QL phòng nghiệm thu"),
                ],
            },
            {
                "key": "G4",
                "title": "4. THÁI ĐỘ, KỶ LUẬT & HÒA NHẬP ĐỘI NGŨ — 20% (TIÊU CHÍ THỬ VIỆC)",
                "short": "4. Thái độ & Kỷ luật",
                "weight": 20,
                "cap_mult": 1.0,
                "items": [
                    ("TVPT-07", "Kỷ luật giờ giấc, báo cáo định kỳ & tinh thần cầu thị (thang 40–100)", 0.10, 100, 100, "Checklist: (1) Đúng giờ làm việc & giao ban -> (2) Báo cáo cuối ngày/tuần đầy đủ -> (3) Tiếp thu góp ý & sửa sai nhanh", "Đánh giá của QL phòng"),
                    ("TVPT-08", "Chủ động phối hợp Khảo thí (Chinh), Thực tập (Thúy) & HCM (Phước) (thang 40–100)", 0.10, 100, 100, "Checklist: (1) Chủ động hỏi khi gặp ca học vụ khó -> (2) Phối hợp mượt lịch thi, lịch định hướng & học lại tại HN", "Thang hành vi 40–100 chuẩn HR"),
                ],
            },
        ],
        "gate_note": "Điều kiện Đạt Thử việc: Tổng điểm >= 80/100 và không có mục lớn nào dưới 70% trọng số -> Đề xuất ký hợp đồng chính thức.",
    },
]


def build_custom_staff_sheet(ws, spec: dict) -> dict[str, str]:
    """Dựng Phiếu đánh giá cá nhân theo các Đầu mục lớn riêng của vị trí (tổng 100%, liên kết chuẩn Form HR)."""
    soft_target = spec["target_income"] - BASE_SALARY
    groups = spec["custom_groups"]
    banner(
        ws,
        8,
        f"PHIẾU ĐÁNH GIÁ KPI THÁNG — {spec['name'].upper()} ({spec['role']})",
        f"Lương cứng: {BASE_SALARY:,.0f} đ  |  Lương mềm mục tiêu (100%): {soft_target:,.0f} đ  |  Thu nhập mục tiêu: {spec['target_income']:,.0f} đ  |  Nhập kết quả thực tế vào cột E (nền xanh dương).",
    )

    # Nếu có công tắc xử lý tháng PTIT không có ca thi (riêng thầy Chinh)
    ptit_toggle_row = None
    if spec.get("has_ptit_exam_toggle"):
        ptit_toggle_row = 3
        ws.merge_cells("A3:C3")
        ws.cell(3, 1, "THÁNG NÀY HỆ PTIT CÓ PHÁT SINH CA THI KHÔNG? (Chọn Có / Không):").font = F_BOLD
        ws.cell(3, 1).alignment = AL_R
        c_tg = ws.cell(3, 4, "Có")
        c_tg.font = F_IN
        c_tg.fill = FL_IN
        c_tg.alignment = AL_C
        c_tg.border = B_ALL
        dv_tg = DataValidation(type="list", formula1='"Có,Không"', allow_blank=False)
        ws.add_data_validation(dv_tg)
        dv_tg.add(c_tg)
        ws.merge_cells("E3:H3")
        ws.cell(3, 5, "Nếu chọn 'Không', chỉ số KT-PTIT (10%) tự động quy đổi theo % hoàn thành của KT-NH (Khảo thí Ngắn hạn) để không bị thiệt oan do mùa vụ.").font = F_SUB
        ws.cell(3, 5).alignment = AL_L
        ws.row_dimensions[3].height = 22

    headers = [
        "Mã KPI",
        "Đầu việc con / Tiêu chí đánh giá",
        "Trọng số",
        "Mục tiêu (100%)",
        "Thực đạt (Nhập)",
        "Điểm quy đổi",
        "Checklist đầu việc con bắt buộc thực hiện",
        "Chỉ số đo lường & Nguồn kiểm chứng",
    ]
    for c, h in enumerate(headers, 1):
        ws.cell(4, c, h)
    style_range(ws, 1, 4, 8, 4, font=F_HDR, fill=FL_HDR, border=B_ALL, align=AL_C)
    ws.row_dimensions[4].height = 28

    r = 5
    grp_tot_rows: list[tuple[dict, int]] = []
    code_row_map: dict[str, int] = {}
    for g in groups:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
        ws.cell(r, 1, g["title"])
        style_range(ws, 1, r, 8, r, font=F_SEC, fill=FL_SEC, border=B_ALL, align=AL_L)
        ws.row_dimensions[r].height = 24
        r += 1

        g_start = r
        cap = g.get("cap_mult", 1.0)
        for code, title, w, target, actual, tasks, metric in g["items"]:
            code_row_map[code] = r
            ws.cell(r, 1, code).alignment = AL_C
            ws.cell(r, 2, title).alignment = AL_L
            ws.cell(r, 3, w).number_format = FMT_PCT
            ws.cell(r, 4, target).number_format = FMT_DEC
            c_a = ws.cell(r, 5, actual)
            c_a.number_format = FMT_DEC
            c_a.font = F_IN
            c_a.fill = FL_IN
            ws.cell(r, 6, f"=MIN(E{r}/D{r},{cap})*C{r}*100").number_format = FMT_DEC
            ws.cell(r, 7, tasks).alignment = AL_L
            ws.cell(r, 8, metric).alignment = AL_L
            for ci in range(1, 9):
                ws.cell(r, ci).border = B_ALL
                if ci != 5:
                    ws.cell(r, ci).font = F_BOLD if ci == 1 else F_NORM
                if ci in (1, 3, 6):
                    ws.cell(r, ci).alignment = AL_C
                elif ci in (4, 5):
                    ws.cell(r, ci).alignment = AL_R
            ws.row_dimensions[r].height = 36
            r += 1
        g_end = r - 1

        # Nối công thức tự động cho KT-PTIT nếu có toggle tháng không thi PTIT
        if ptit_toggle_row and "KT-PTIT" in code_row_map and "KT-NH" in code_row_map:
            r_pt = code_row_map["KT-PTIT"]
            r_nh = code_row_map["KT-NH"]
            ws.cell(r_pt, 6, f'=IF($D$3="Không",MIN(E{r_nh}/D{r_nh},{cap})*C{r_pt}*100,MIN(E{r_pt}/D{r_pt},{cap})*C{r_pt}*100)')

        ws.cell(r, 1, f"TỔNG {g['key']}")
        ws.cell(r, 2, f"Tổng điểm {g['short']}")
        ws.cell(r, 3, f"=SUM(C{g_start}:C{g_end})").number_format = FMT_PCT
        ws.cell(r, 4, "")
        ws.cell(r, 5, "")
        ws.cell(r, 6, f"=SUM(F{g_start}:F{g_end})").number_format = FMT_DEC
        ws.cell(r, 7, f"Đạt 100% mục tiêu nhóm = {g['weight']} điểm")
        ws.cell(r, 8, "Tự động cộng từ các đầu việc con")
        style_range(ws, 1, r, 8, r, font=F_BOLD, fill=FL_ZEBRA, border=B_ALL)
        for ci in (1, 3, 4, 5, 6):
            ws.cell(r, ci).alignment = AL_C
        ws.row_dimensions[r].height = 24
        grp_tot_rows.append((g, r))
        r += 1

    # Khối Điểm cộng Phát sinh thêm lớp Ngắn hạn / Đối tác / Ca thi đột xuất (nếu có)
    bonus_tot_row = None
    extra_bonuses = spec.get("extra_bonuses") or []
    if extra_bonuses:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
        ws.cell(r, 1, "ĐIỂM CỘNG PHÁT SINH / VƯỢT ĐỊNH MỨC (Khi mở thêm lớp Ngắn hạn mới, lớp đối tác yêu cầu, ca thi đột xuất — tối đa +20 điểm)")
        style_range(ws, 1, r, 8, r, font=F_SEC, fill=FL_AMBER, border=B_ALL, align=AL_L)
        ws.row_dimensions[r].height = 24
        r += 1

        b_start = r
        for bcode, btitle, bpts, bact, bdesc, bsrc in extra_bonuses:
            ws.cell(r, 1, bcode).alignment = AL_C
            ws.cell(r, 2, btitle).alignment = AL_L
            ws.cell(r, 3, "Cộng thêm").alignment = AL_C
            ws.cell(r, 4, bpts).number_format = FMT_DEC
            c_a = ws.cell(r, 5, bact)
            c_a.number_format = FMT_VND
            c_a.font = F_IN
            c_a.fill = FL_IN
            ws.cell(r, 6, f"=E{r}*D{r}").number_format = FMT_DEC
            ws.cell(r, 7, bdesc).alignment = AL_L
            ws.cell(r, 8, bsrc).alignment = AL_L
            for ci in range(1, 9):
                ws.cell(r, ci).border = B_ALL
                if ci != 5:
                    ws.cell(r, ci).font = F_BOLD if ci == 1 else F_NORM
                if ci in (1, 3, 6):
                    ws.cell(r, ci).alignment = AL_C
                elif ci in (4, 5):
                    ws.cell(r, ci).alignment = AL_R
            ws.row_dimensions[r].height = 28
            r += 1
        b_end = r - 1

        bonus_tot_row = r
        ws.cell(r, 1, "TỔNG CỘNG THÊM")
        ws.cell(r, 2, "Tổng điểm thưởng phát sinh thêm lớp / ca thi ngoài kế hoạch")
        ws.cell(r, 3, "Thưởng")
        ws.cell(r, 4, "")
        ws.cell(r, 5, "")
        ws.cell(r, 6, f"=MIN(SUM(F{b_start}:F{b_end}),20)").number_format = FMT_DEC
        ws.cell(r, 7, "Chỉ được cộng thưởng khi tổng 5 mục chính đạt >= 80 điểm (không lấy phát sinh bù chất lượng kém)")
        ws.cell(r, 8, "Nhập số lớp/ca phát sinh vào cột E")
        style_range(ws, 1, r, 8, r, font=F_BOLD, fill=FL_ZEBRA, border=B_ALL)
        for ci in (1, 3, 4, 5, 6):
            ws.cell(r, ci).alignment = AL_C
        ws.row_dimensions[r].height = 24
        r += 1

    r += 1
    # Khối tổng hợp & Xác định lương mềm
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
    ws.cell(r, 1, "XÁC ĐỊNH ĐIỂM TÍNH LƯƠNG MỀM & CỔNG CHẶN CHẤT LƯỢNG (CHUẨN FORM HR)")
    style_range(ws, 1, r, 8, r, font=F_HDR, fill=FL_HDR_RED, border=B_ALL, align=AL_L)
    ws.row_dimensions[r].height = 24
    r += 1

    sum_hdrs = ["Đầu mục lớn", "Điểm chuẩn", "Trọng số", "Điểm thực tế", "Điểm tính lương", "Quỹ mềm mục tiêu", "Lương mềm thực nhận", "Ghi chú"]
    for ci, h in enumerate(sum_hdrs, 1):
        ws.cell(r, ci, h)
    style_range(ws, 1, r, 8, r, font=F_HDR, fill=FL_HDR, border=B_ALL, align=AL_C)
    ws.row_dimensions[r].height = 24
    r += 1

    sum_start = r
    for g, g_tot_r in grp_tot_rows:
        ws.cell(r, 1, g["short"])
        ws.cell(r, 2, g["weight"]).number_format = FMT_DEC
        ws.cell(r, 3, g["weight"] / 100.0).number_format = FMT_PCT
        ws.cell(r, 4, f"=F{g_tot_r}").number_format = FMT_DEC
        ws.cell(r, 5, f"=D{r}").number_format = FMT_DEC
        ws.cell(r, 6, f"={soft_target}*C{r}").number_format = FMT_VND
        ws.cell(r, 7, f"={soft_target}*E{r}/100").number_format = FMT_VND
        ws.cell(r, 8, f"Trọng số {g['weight']}% tổng quỹ mềm")
        style_range(ws, 1, r, 8, r, font=F_NORM, border=B_ALL)
        ws.cell(r, 1).font = F_BOLD
        for ci in (2, 3, 4, 5):
            ws.cell(r, ci).alignment = AL_C
        for ci in (6, 7):
            ws.cell(r, ci).alignment = AL_R
        ws.row_dimensions[r].height = 23
        r += 1
    sum_end = r - 1

    # Nếu có khối Điểm cộng phát sinh -> thêm 1 dòng thưởng ngay trước TỔNG CỘNG
    if bonus_tot_row:
        ws.cell(r, 1, "Cộng thêm: Lớp/Ca phát sinh")
        ws.cell(r, 2, 0).number_format = FMT_DEC
        ws.cell(r, 3, 0).number_format = FMT_PCT
        ws.cell(r, 4, f"=F{bonus_tot_row}").number_format = FMT_DEC
        # Chỉ cộng thưởng khi tổng 5 mục chính đạt >= 80 điểm
        ws.cell(r, 5, f"=IF(SUM(D{sum_start}:D{sum_end})>=80,D{r},0)").number_format = FMT_DEC
        ws.cell(r, 6, 0).number_format = FMT_VND
        ws.cell(r, 7, f"={soft_target}*E{r}/100").number_format = FMT_VND
        ws.cell(r, 8, "Cộng thêm khi phát sinh lớp Ngắn hạn mới / lớp đối tác (yêu cầu 5 mục chính >= 80đ)")
        style_range(ws, 1, r, 8, r, font=F_BOLD, fill=FL_AMBER, border=B_ALL)
        for ci in (2, 3, 4, 5):
            ws.cell(r, ci).alignment = AL_C
        for ci in (6, 7):
            ws.cell(r, ci).alignment = AL_R
        ws.row_dimensions[r].height = 24
        sum_end_with_bonus = r
        r += 1
    else:
        sum_end_with_bonus = sum_end

    row_sum_TOT = r
    ws.cell(r, 1, "TỔNG CỘNG")
    ws.cell(r, 2, f"=SUM(B{sum_start}:B{sum_end})").number_format = FMT_DEC
    ws.cell(r, 3, f"=SUM(C{sum_start}:C{sum_end})").number_format = FMT_PCT
    ws.cell(r, 4, f"=SUM(D{sum_start}:D{sum_end_with_bonus})").number_format = FMT_DEC
    ws.cell(r, 5, f"=SUM(E{sum_start}:E{sum_end_with_bonus})").number_format = FMT_DEC
    ws.cell(r, 6, f"=SUM(F{sum_start}:F{sum_end})").number_format = FMT_VND
    ws.cell(r, 7, f"=SUM(G{sum_start}:G{sum_end_with_bonus})").number_format = FMT_VND
    ws.cell(r, 8, "Đạt 100 điểm = đủ lương mềm mục tiêu; > 100 điểm (nhờ phát sinh) = thưởng thêm")
    style_range(ws, 1, r, 8, r, font=F_TOT, fill=FL_ZEBRA, border=B_TOT)
    for ci in (2, 3, 4, 5):
        ws.cell(r, ci).alignment = AL_C
    for ci in (6, 7):
        ws.cell(r, ci).alignment = AL_R
    ws.row_dimensions[r].height = 24
    r += 1

    row_gate = r
    dv_yn = DataValidation(type="list", formula1='"Không,Có"', allow_blank=False)
    ws.add_data_validation(dv_yn)
    ws.cell(r, 1, "CỔNG CHẶN LỖI NGHIÊM TRỌNG?")
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
    c_g = ws.cell(r, 4, "Không")
    dv_yn.add(c_g)
    ws.cell(r, 5, f'=IF(OR(D{r}="Có",E{row_sum_TOT}<60),0.5,1)').number_format = FMT_DEC
    ws.cell(r, 6, "Lương mềm sau cổng chặn:")
    ws.cell(r, 7, f"=G{row_sum_TOT}*E{r}").number_format = FMT_VND
    ws.cell(r, 8, spec.get("gate_note", "Nếu tổng điểm < 60 hoặc lỗi nghiêm trọng -> giảm 50% lương mềm"))
    style_range(ws, 1, r, 8, r, font=F_BOLD, fill=FL_AMBER, border=B_ALL)
    c_g.fill = FL_IN
    c_g.font = F_IN
    c_g.alignment = AL_C
    ws.cell(r, 5).alignment = AL_C
    ws.cell(r, 6).alignment = AL_R
    ws.cell(r, 7).alignment = AL_R
    ws.row_dimensions[r].height = 26
    r += 1

    row_final = r
    if spec.get("is_probation_eval"):
        ws.cell(r, 1, "KẾT LUẬN THỬ VIỆC & THU NHẬP THỬ VIỆC (85% MỨC CHÍNH THỨC)")
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
        ws.cell(r, 6, f"=ROUND({spec['target_income']}*0.85,-3)").number_format = FMT_VND
        ws.cell(r, 7, f'=IF(E{row_sum_TOT}>=80,"ĐẠT THỬ VIỆC (>= 80đ)","CHƯA ĐẠT / CẦN KÈM THÊM")')
        ws.cell(r, 8, "Đạt >= 80đ & không mục nào < 70% -> Đề xuất chuyển chính thức")
        style_range(ws, 1, r, 8, r, font=F_TOT, fill=FL_GREEN, border=B_TOT)
        ws.cell(r, 6).alignment = AL_R
        ws.cell(r, 7).alignment = AL_C
        ws.row_dimensions[r].height = 26
    else:
        ws.cell(r, 1, "TỔNG THU NHẬP THÁNG (CỨNG 5.300.000 đ + MỀM)")
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
        ws.cell(r, 6, BASE_SALARY).number_format = FMT_VND
        ws.cell(r, 7, f"=F{r}+G{row_gate}").number_format = FMT_VND
        ws.cell(r, 8, f'=IF(G{r}>={spec["target_income"]},"Đạt / Vượt mục tiêu","Dưới mục tiêu chuẩn")')
        style_range(ws, 1, r, 8, r, font=F_TOT, fill=FL_GREEN, border=B_TOT)
        ws.cell(r, 6).alignment = AL_R
        ws.cell(r, 7).alignment = AL_R
        ws.row_dimensions[r].height = 26

    set_widths(ws, {1: 12, 2: 38, 3: 11, 4: 14, 5: 14, 6: 16, 7: 44, 8: 36})
    ws.freeze_panes = "A5"

    # Map về 4 cột A / B1 / B2 / C trên Sheet 00 (hỗ trợ cả 4 hoặc 5 đầu mục lớn, tổng luôn = 100%)
    if len(groups) == 5:
        a_expr = f"'{spec['sheet']}'!E{sum_start}+'{spec['sheet']}'!E{sum_start + 2}"  # TKB (15) + Học lại (30) = 45
        b1_expr = f"'{spec['sheet']}'!E{sum_start + 1}"                                # Khảo thí 2 hệ (35)
        b2_expr = f"'{spec['sheet']}'!E{sum_start + 3}"                                # Ứng dụng AI (15)
        c_expr = f"'{spec['sheet']}'!E{sum_end}"                                       # Trách nhiệm (5)
    else:
        a_expr = f"'{spec['sheet']}'!E{sum_start}"
        b1_expr = f"'{spec['sheet']}'!E{sum_start + 1}"
        b2_expr = f"'{spec['sheet']}'!E{sum_start + 2}"
        c_expr = f"'{spec['sheet']}'!E{sum_end}"

    return {
        "a_cell": a_expr,
        "b1_cell": b1_expr,
        "b2_cell": b2_expr,
        "c_cell": c_expr,
        "tot_pts_cell": f"'{spec['sheet']}'!E{row_sum_TOT}",
        "gate_mult_cell": f"'{spec['sheet']}'!E{row_gate}",
        "soft_final_cell": f"'{spec['sheet']}'!G{row_gate}",
    }


def build_staff_sheet(ws, spec: dict) -> dict[str, str]:
    """Dựng Phiếu đánh giá cá nhân chuẩn Form HR. Trả về địa chỉ các ô tổng để link về Sheet 00."""
    if spec.get("custom_groups"):
        return build_custom_staff_sheet(ws, spec)
    soft_target = spec["target_income"] - BASE_SALARY
    banner(
        ws,
        8,
        f"PHIẾU ĐÁNH GIÁ KPI THÁNG — {spec['name'].upper()} ({spec['role']})",
        f"Lương cứng: {BASE_SALARY:,.0f} đ  |  Lương mềm mục tiêu (100%): {soft_target:,.0f} đ  |  Thu nhập mục tiêu: {spec['target_income']:,.0f} đ  |  Nhập kết quả thực tế vào cột E (nền xanh dương).",
    )

    # Header row 4
    headers = [
        "Mã KPI",
        "Tiêu chí đánh giá",
        "Trọng số",
        "Định mức / Mục tiêu",
        "Kết quả thực tế (Nhập)",
        "Điểm quy đổi",
        "Đầu việc cụ thể cần thực hiện trong tháng",
        "Thước đo & Nguồn kiểm chứng cuối tháng",
    ]
    for c, h in enumerate(headers, 1):
        ws.cell(4, c, h)
    style_range(ws, 1, 4, 8, 4, font=F_HDR, fill=FL_HDR, border=B_ALL, align=AL_C)
    ws.row_dimensions[4].height = 28

    r = 5
    # --- NHÓM A ---
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
    ws.cell(r, 1, f"A. KHỐI LƯỢNG VẬN HÀNH — {spec['wA']}% (Tối đa 120% = {spec['wA']*1.2:.0f} điểm nếu Nhóm B đạt >= 80% chuẩn)")
    style_range(ws, 1, r, 8, r, font=F_SEC, fill=FL_SEC, border=B_ALL, align=AL_L)
    ws.row_dimensions[r].height = 23
    r += 1

    a_start = r
    for code, title, w, target, actual, tasks, metric in spec["A"]:
        ws.cell(r, 1, code).alignment = AL_C
        ws.cell(r, 2, title).alignment = AL_L
        c_w = ws.cell(r, 3, w)
        c_w.alignment = AL_C
        c_w.number_format = FMT_PCT
        c_t = ws.cell(r, 4, target)
        c_t.alignment = AL_R
        c_t.number_format = FMT_VND if target >= 20 else FMT_DEC
        c_a = ws.cell(r, 5, actual)
        c_a.alignment = AL_R
        c_a.number_format = FMT_VND if target >= 20 else FMT_DEC
        c_a.font = F_IN
        c_a.fill = FL_IN
        # Trần từng chỉ số nhóm A = 120%
        c_p = ws.cell(r, 6, f"=MIN(E{r}/D{r},1.2)*C{r}*100")
        c_p.alignment = AL_C
        c_p.number_format = FMT_DEC
        ws.cell(r, 7, tasks).alignment = AL_L
        ws.cell(r, 8, metric).alignment = AL_L
        for ci in range(1, 9):
            ws.cell(r, ci).border = B_ALL
            if ci != 5:
                ws.cell(r, ci).font = F_BOLD if ci == 1 else F_NORM
        ws.row_dimensions[r].height = 30
        r += 1
    a_end = r - 1

    # Tổng A (trước cổng chặn)
    a_tot_row = r
    ws.cell(r, 1, "TỔNG A").alignment = AL_C
    ws.cell(r, 2, "Tổng điểm Khối lượng (vượt định mức khi phát sinh thêm lớp/HV)").alignment = AL_L
    ws.cell(r, 3, f"=SUM(C{a_start}:C{a_end})").number_format = FMT_PCT
    ws.cell(r, 4, "").alignment = AL_C
    ws.cell(r, 5, "").alignment = AL_C
    ws.cell(r, 6, f"=SUM(F{a_start}:F{a_end})").number_format = FMT_DEC
    ws.cell(r, 7, "Vượt định mức khi nhận thêm lớp/HV mới chỉ được tính thưởng khi Nhóm B >= 80%").alignment = AL_L
    ws.cell(r, 8, "Khớp quy tắc bù trừ HR").alignment = AL_L
    style_range(ws, 1, r, 8, r, font=F_BOLD, fill=FL_ZEBRA, border=B_ALL)
    for ci in (1, 3, 4, 5, 6):
        ws.cell(r, ci).alignment = AL_C
    ws.row_dimensions[r].height = 24
    r += 1

    # --- NHÓM B1 ---
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
    ws.cell(r, 1, f"B1. CHẤT LƯỢNG VẬN HÀNH & TINH GỌN AI — {spec['wB1']}% (Chỉ số dẫn dắt · 100% nhân sự kiểm soát)")
    style_range(ws, 1, r, 8, r, font=F_SEC, fill=FL_SEC, border=B_ALL, align=AL_L)
    ws.row_dimensions[r].height = 23
    r += 1

    b1_start = r
    for code, title, w, target, actual, tasks, metric in spec["B1"]:
        ws.cell(r, 1, code).alignment = AL_C
        ws.cell(r, 2, title).alignment = AL_L
        ws.cell(r, 3, w).number_format = FMT_PCT
        ws.cell(r, 4, target).number_format = FMT_DEC
        c_a = ws.cell(r, 5, actual)
        c_a.number_format = FMT_DEC
        c_a.font = F_IN
        c_a.fill = FL_IN
        ws.cell(r, 6, f"=MIN(E{r}/D{r},1)*C{r}*100").number_format = FMT_DEC
        ws.cell(r, 7, tasks).alignment = AL_L
        ws.cell(r, 8, metric).alignment = AL_L
        for ci in range(1, 9):
            ws.cell(r, ci).border = B_ALL
            if ci != 5:
                ws.cell(r, ci).font = F_BOLD if ci == 1 else F_NORM
            if ci in (1, 3, 6):
                ws.cell(r, ci).alignment = AL_C
            elif ci in (4, 5):
                ws.cell(r, ci).alignment = AL_R
        ws.row_dimensions[r].height = 30
        r += 1
    b1_end = r - 1

    b1_tot_row = r
    ws.cell(r, 1, "TỔNG B1")
    ws.cell(r, 2, "Tổng điểm B1 — Chất lượng Vận hành & AI")
    ws.cell(r, 3, f"=SUM(C{b1_start}:C{b1_end})").number_format = FMT_PCT
    ws.cell(r, 4, "")
    ws.cell(r, 5, "")
    ws.cell(r, 6, f"=SUM(F{b1_start}:F{b1_end})").number_format = FMT_DEC
    ws.cell(r, 7, "Không trừ lỗi khách quan ngoài phạm vi trách nhiệm (quy tắc R70 HR)")
    ws.cell(r, 8, "Kiểm chứng LMS / Lark / Nghiệm thu QL")
    style_range(ws, 1, r, 8, r, font=F_BOLD, fill=FL_ZEBRA, border=B_ALL)
    for ci in (1, 3, 4, 5, 6):
        ws.cell(r, ci).alignment = AL_C
    ws.row_dimensions[r].height = 24
    r += 1

    # --- NHÓM B2 ---
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
    ws.cell(r, 1, f"B2. CHẤT LƯỢNG GIÁ TRỊ ĐẦU RA HỌC VIÊN & CSKH — {spec['wB2']}% (Định vị trọng tâm TGĐ)")
    style_range(ws, 1, r, 8, r, font=F_SEC, fill=FL_SEC, border=B_ALL, align=AL_L)
    ws.row_dimensions[r].height = 23
    r += 1

    b2_start = r
    for code, title, w, target, actual, tasks, metric in spec["B2"]:
        ws.cell(r, 1, code).alignment = AL_C
        ws.cell(r, 2, title).alignment = AL_L
        ws.cell(r, 3, w).number_format = FMT_PCT
        ws.cell(r, 4, target).number_format = FMT_DEC
        c_a = ws.cell(r, 5, actual)
        c_a.number_format = FMT_DEC
        c_a.font = F_IN
        c_a.fill = FL_IN
        ws.cell(r, 6, f"=MIN(E{r}/D{r},1)*C{r}*100").number_format = FMT_DEC
        ws.cell(r, 7, tasks).alignment = AL_L
        ws.cell(r, 8, metric).alignment = AL_L
        for ci in range(1, 9):
            ws.cell(r, ci).border = B_ALL
            if ci != 5:
                ws.cell(r, ci).font = F_BOLD if ci == 1 else F_NORM
            if ci in (1, 3, 6):
                ws.cell(r, ci).alignment = AL_C
            elif ci in (4, 5):
                ws.cell(r, ci).alignment = AL_R
        ws.row_dimensions[r].height = 30
        r += 1
    b2_end = r - 1

    b2_tot_row = r
    ws.cell(r, 1, "TỔNG B2")
    ws.cell(r, 2, "Tổng điểm B2 — Giá trị Đầu ra & CSKH")
    ws.cell(r, 3, f"=SUM(C{b2_start}:C{b2_end})").number_format = FMT_PCT
    ws.cell(r, 4, "")
    ws.cell(r, 5, "")
    ws.cell(r, 6, f"=SUM(F{b2_start}:F{b2_end})").number_format = FMT_DEC
    ws.cell(r, 7, "Đo lường kết quả thực chất mang lại cho học viên & doanh nghiệp")
    ws.cell(r, 8, "Cổng báo cáo QLĐT / Khảo sát CSAT / OJT")
    style_range(ws, 1, r, 8, r, font=F_BOLD, fill=FL_ZEBRA, border=B_ALL)
    for ci in (1, 3, 4, 5, 6):
        ws.cell(r, ci).alignment = AL_C
    ws.row_dimensions[r].height = 24
    r += 1

    # --- NHÓM C ---
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
    ws.cell(r, 1, f"C. TRÁCH NHIỆM & PHỐI HỢP — {spec['wC']}% (Thang hành vi 40 – 100 điểm của HR)")
    style_range(ws, 1, r, 8, r, font=F_SEC, fill=FL_SEC, border=B_ALL, align=AL_L)
    ws.row_dimensions[r].height = 23
    r += 1

    c_start = r
    c_items = [
        ("C-01", "Trách nhiệm với công việc được giao", 0.04, 100, 100, "Theo sát và chịu trách nhiệm đến cùng đầu việc, không đùn đẩy", "Thang 40-100 HR"),
        ("C-02", "Chủ động xử lý vấn đề & đề xuất cải tiến", 0.03, 100, 100, "Chủ động phát hiện rủi ro sớm & đề xuất cách làm gọn hơn", "Thang 40-100 HR"),
        ("C-03", "Phối hợp nội bộ & bàn giao đúng cam kết", 0.03, 100, 100, "Phối hợp mượt giữa HN/HCM, Khảo thí, OJT, Mentor & bàn giao đủ", "Thang 40-100 HR"),
    ]
    for code, title, w, target, actual, tasks, metric in c_items:
        ws.cell(r, 1, code).alignment = AL_C
        ws.cell(r, 2, title).alignment = AL_L
        ws.cell(r, 3, w).number_format = FMT_PCT
        ws.cell(r, 4, target).number_format = FMT_VND
        c_a = ws.cell(r, 5, actual)
        c_a.number_format = FMT_VND
        c_a.font = F_IN
        c_a.fill = FL_IN
        ws.cell(r, 6, f"=MIN(E{r},100)*C{r}").number_format = FMT_DEC
        ws.cell(r, 7, tasks).alignment = AL_L
        ws.cell(r, 8, metric).alignment = AL_L
        for ci in range(1, 9):
            ws.cell(r, ci).border = B_ALL
            if ci != 5:
                ws.cell(r, ci).font = F_BOLD if ci == 1 else F_NORM
            if ci in (1, 3, 6):
                ws.cell(r, ci).alignment = AL_C
            elif ci in (4, 5):
                ws.cell(r, ci).alignment = AL_R
        ws.row_dimensions[r].height = 24
        r += 1
    c_end = r - 1

    c_tot_row = r
    ws.cell(r, 1, "TỔNG C")
    ws.cell(r, 2, "Tổng điểm C — Trách nhiệm & Phối hợp")
    ws.cell(r, 3, f"=SUM(C{c_start}:C{c_end})").number_format = FMT_PCT
    ws.cell(r, 4, "")
    ws.cell(r, 5, "")
    ws.cell(r, 6, f"=SUM(F{c_start}:F{c_end})").number_format = FMT_DEC
    ws.cell(r, 7, "Hạn chế đánh giá cảm tính (chiếm đúng 10% theo chuẩn HR)")
    ws.cell(r, 8, "QL phòng / GĐĐT đánh giá")
    style_range(ws, 1, r, 8, r, font=F_BOLD, fill=FL_ZEBRA, border=B_ALL)
    for ci in (1, 3, 4, 5, 6):
        ws.cell(r, ci).alignment = AL_C
    ws.row_dimensions[r].height = 24
    r += 2

    # --- KHỐI TỔNG HỢP & XÁC ĐỊNH LƯƠNG MỀM (CHUẨN FORM HR + CỔNG CHẶN CHẤT LƯỢNG) ---
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
    ws.cell(r, 1, "XÁC ĐỊNH ĐIỂM TÍNH LƯƠNG MỀM & CỔNG CHẶN CHẤT LƯỢNG (CHUẨN FORM HR)")
    style_range(ws, 1, r, 8, r, font=F_HDR, fill=FL_HDR_RED, border=B_ALL, align=AL_L)
    ws.row_dimensions[r].height = 24
    r += 1

    sum_hdrs = ["Nhóm", "Điểm chuẩn", "Trọng số", "Điểm thực tế", "Điểm sau Cổng chặn", "Quỹ mềm nhóm (100%)", "Lương mềm thực nhận", "Ghi chú kiểm soát"]
    for ci, h in enumerate(sum_hdrs, 1):
        ws.cell(r, ci, h)
    style_range(ws, 1, r, 8, r, font=F_HDR, fill=FL_HDR, border=B_ALL, align=AL_C)
    ws.row_dimensions[r].height = 24
    r += 1

    row_sum_A = r
    row_sum_B = r + 1
    row_sum_C = r + 2
    row_sum_TOT = r + 3
    row_gate = r + 4
    row_final = r + 5

    wB = spec["wB1"] + spec["wB2"]
    # Row A: nếu % đạt nhóm B < 80% thì khóa trần A = wA (100%)
    ws.cell(row_sum_A, 1, "A. Khối lượng")
    ws.cell(row_sum_A, 2, spec["wA"]).number_format = FMT_DEC
    ws.cell(row_sum_A, 3, spec["wA"] / 100.0).number_format = FMT_PCT
    ws.cell(row_sum_A, 4, f"=F{a_tot_row}").number_format = FMT_DEC
    ws.cell(row_sum_A, 5, f"=IF(D{row_sum_B}/B{row_sum_B}<0.8,MIN(D{row_sum_A},B{row_sum_A}),D{row_sum_A})").number_format = FMT_DEC
    ws.cell(row_sum_A, 6, f"={soft_target}*C{row_sum_A}").number_format = FMT_VND
    ws.cell(row_sum_A, 7, f"={soft_target}*E{row_sum_A}/100").number_format = FMT_VND
    ws.cell(row_sum_A, 8, "Khóa trần 100% nếu Nhóm B < 80% chuẩn")

    # Row B (B1 + B2)
    ws.cell(row_sum_B, 1, "B. Chất lượng (B1+B2)")
    ws.cell(row_sum_B, 2, wB).number_format = FMT_DEC
    ws.cell(row_sum_B, 3, wB / 100.0).number_format = FMT_PCT
    ws.cell(row_sum_B, 4, f"=F{b1_tot_row}+F{b2_tot_row}").number_format = FMT_DEC
    ws.cell(row_sum_B, 5, f"=D{row_sum_B}").number_format = FMT_DEC
    ws.cell(row_sum_B, 6, f"={soft_target}*C{row_sum_B}").number_format = FMT_VND
    ws.cell(row_sum_B, 7, f"={soft_target}*E{row_sum_B}/100").number_format = FMT_VND
    ws.cell(row_sum_B, 8, f"B1 ({spec['wB1']}%) + B2 ({spec['wB2']}%)")

    # Row C
    ws.cell(row_sum_C, 1, "C. Trách nhiệm")
    ws.cell(row_sum_C, 2, spec["wC"]).number_format = FMT_DEC
    ws.cell(row_sum_C, 3, spec["wC"] / 100.0).number_format = FMT_PCT
    ws.cell(row_sum_C, 4, f"=F{c_tot_row}").number_format = FMT_DEC
    ws.cell(row_sum_C, 5, f"=D{row_sum_C}").number_format = FMT_DEC
    ws.cell(row_sum_C, 6, f"={soft_target}*C{row_sum_C}").number_format = FMT_VND
    ws.cell(row_sum_C, 7, f"={soft_target}*E{row_sum_C}/100").number_format = FMT_VND
    ws.cell(row_sum_C, 8, "Thang hành vi 40-100 HR")

    for rr in (row_sum_A, row_sum_B, row_sum_C):
        style_range(ws, 1, rr, 8, rr, font=F_NORM, border=B_ALL)
        ws.cell(rr, 1).font = F_BOLD
        for ci in (2, 3, 4, 5):
            ws.cell(rr, ci).alignment = AL_C
        for ci in (6, 7):
            ws.cell(rr, ci).alignment = AL_R
        ws.row_dimensions[rr].height = 23

    # Row Tổng cộng
    ws.cell(row_sum_TOT, 1, "TỔNG CỘNG")
    ws.cell(row_sum_TOT, 2, f"=SUM(B{row_sum_A}:B{row_sum_C})").number_format = FMT_DEC
    ws.cell(row_sum_TOT, 3, f"=SUM(C{row_sum_A}:C{row_sum_C})").number_format = FMT_PCT
    ws.cell(row_sum_TOT, 4, f"=SUM(D{row_sum_A}:D{row_sum_C})").number_format = FMT_DEC
    ws.cell(row_sum_TOT, 5, f"=SUM(E{row_sum_A}:E{row_sum_C})").number_format = FMT_DEC
    ws.cell(row_sum_TOT, 6, f"=SUM(F{row_sum_A}:F{row_sum_C})").number_format = FMT_VND
    ws.cell(row_sum_TOT, 7, f"=SUM(G{row_sum_A}:G{row_sum_C})").number_format = FMT_VND
    ws.cell(row_sum_TOT, 8, "Chưa gồm giảm trừ Cổng chặn nặng (nếu có)")
    style_range(ws, 1, row_sum_TOT, 8, row_sum_TOT, font=F_TOT, fill=FL_ZEBRA, border=B_TOT)
    for ci in (2, 3, 4, 5):
        ws.cell(row_sum_TOT, ci).alignment = AL_C
    for ci in (6, 7):
        ws.cell(row_sum_TOT, ci).alignment = AL_R
    ws.row_dimensions[row_sum_TOT].height = 24

    # Row Cổng chặn lỗi nghiêm trọng
    dv_yn = DataValidation(type="list", formula1='"Không,Có"', allow_blank=False)
    ws.add_data_validation(dv_yn)

    ws.cell(row_gate, 1, "CỔNG CHẶN LỖI NGHIÊM TRỌNG?")
    ws.merge_cells(start_row=row_gate, start_column=1, end_row=row_gate, end_column=3)
    c_g = ws.cell(row_gate, 4, "Không")
    dv_yn.add(c_g)
    ws.cell(row_gate, 5, f'=IF(OR(D{row_gate}="Có",D{row_sum_B}/B{row_sum_B}<0.6),0.5,1)')
    ws.cell(row_gate, 5).number_format = FMT_DEC
    ws.cell(row_gate, 6, "Lương mềm sau cổng chặn:")
    ws.cell(row_gate, 7, f"=G{row_sum_TOT}*E{row_gate}").number_format = FMT_VND
    ws.cell(row_gate, 8, "Nếu B < 60% hoặc lỗi nghiêm trọng -> giảm 50% lương mềm")
    style_range(ws, 1, row_gate, 8, row_gate, font=F_BOLD, fill=FL_AMBER, border=B_ALL)
    c_g.fill = FL_IN
    c_g.font = F_IN
    c_g.alignment = AL_C
    ws.cell(row_gate, 5).alignment = AL_C
    ws.cell(row_gate, 6).alignment = AL_R
    ws.cell(row_gate, 7).alignment = AL_R
    ws.row_dimensions[row_gate].height = 24

    # Row Tổng thu nhập tháng
    ws.cell(row_final, 1, "TỔNG THU NHẬP THÁNG (CỨNG 5.300.000 đ + MỀM)")
    ws.merge_cells(start_row=row_final, start_column=1, end_row=row_final, end_column=5)
    ws.cell(row_final, 6, BASE_SALARY).number_format = FMT_VND
    ws.cell(row_final, 7, f"=F{row_final}+G{row_gate}").number_format = FMT_VND
    ws.cell(row_final, 8, f'=IF(G{row_final}>={spec["target_income"]},"Đạt / Vượt mục tiêu","Dưới mục tiêu chuẩn")')
    style_range(ws, 1, row_final, 8, row_final, font=F_TOT, fill=FL_GREEN, border=B_TOT)
    ws.cell(row_final, 6).alignment = AL_R
    ws.cell(row_final, 7).alignment = AL_R
    ws.row_dimensions[row_final].height = 26

    set_widths(ws, {1: 12, 2: 34, 3: 11, 4: 15, 5: 15, 6: 16, 7: 44, 8: 34})
    ws.freeze_panes = "A5"

    return {
        "a_cell": f"'{spec['sheet']}'!E{row_sum_A}",
        "b1_cell": f"'{spec['sheet']}'!F{b1_tot_row}",
        "b2_cell": f"'{spec['sheet']}'!F{b2_tot_row}",
        "c_cell": f"'{spec['sheet']}'!E{row_sum_C}",
        "tot_pts_cell": f"'{spec['sheet']}'!E{row_sum_TOT}",
        "gate_mult_cell": f"'{spec['sheet']}'!E{row_gate}",
        "soft_final_cell": f"'{spec['sheet']}'!G{row_gate}",
    }


def build_sheet_rules_and_shortterm(ws):
    banner(
        ws,
        7,
        "QUY CHUẨN ĐÁNH GIÁ (KẾ THỪA FORM HR) & DANH SÁCH 26 LỚP NGẮN HẠN THỰC TẾ",
        "Làm căn cứ đối chiếu định mức cho HR và TGĐ khi rà soát tải công việc của phòng Vận hành – QLĐT.",
    )

    # Khối 1: Quy chuẩn lớp quy đổi (1,0 / 1,2 / 1,5) & Điểm phát sinh (1 / 3 / 5)
    ws.merge_cells("A4:G4")
    ws.cell(4, 1, "1. QUY CHUẨN QUY ĐỔI LỚP, NGHIỆP VỤ PHÁT SINH & CỔNG CHẶN CHẤT LƯỢNG (THEO FORM HR)")
    style_range(ws, 1, 4, 7, 4, font=F_SEC, fill=FL_SEC, border=B_ALL, align=AL_L)
    ws.row_dimensions[4].height = 24

    hdr1 = ["Hạng mục", "Phân loại", "Hệ số / Điểm", "Đặc điểm áp dụng", "Ví dụ thực tế tại Rikkei Education", "Phạm vi áp dụng", "Ghi chú"]
    for i, h in enumerate(hdr1, 1):
        ws.cell(5, i, h)
    style_range(ws, 1, 5, 7, 5, font=F_HDR, fill=FL_HDR, border=B_ALL, align=AL_C)
    ws.row_dimensions[5].height = 24

    rules = [
        ("Hệ số lớp", "Lớp tiêu chuẩn", 1.0, "Vận hành ổn định, quy trình sẵn", "BA, Tester, PTIT học kỳ bình thường", "Ngắn hạn & PTIT", "Chuẩn HR"),
        ("Hệ số lớp", "Lớp phức tạp", 1.2, "Cam kết đầu ra, OJT, dự án, tốt nghiệp, BrSE", "BrSE, Java/Tsubasa, Fullstack JS, PTIT OJT", "Ngắn hạn & PTIT", "Chuẩn HR"),
        ("Hệ số lớp", "Lớp đặc biệt / Khóa mới", 1.5, "Sản phẩm mới mở, quy trình chưa hoàn thiện", "AI-SDLC, FE-K5/K6, các khóa mới mở 2027", "Mọi khóa mới mở", "Tự động áp khi mở khóa mới"),
        ("Phát sinh", "Đơn giản", 1, "Việc phát sinh ngắn, xử lý trong 1 buổi", "Khảo sát đột xuất, thủ tục đơn từ", "Cả 7 nhân sự", "Thang 1-3-5 HR"),
        ("Phát sinh", "Trung bình", 3, "Cần điều phối nhiều bên hoặc theo dõi nhiều ngày", "Cố vấn đặc biệt, Orientation, chốt R-Point, lịch đối tác", "Cả 7 nhân sự", "Thang 1-3-5 HR"),
        ("Phát sinh", "Phức tạp", 5, "Đề án lớn, quy trình mới, sự kiện lớn", "Tổ chức OJT, đào tạo nội bộ, triển khai AI/sản phẩm mới", "Cả 7 nhân sự", "Thang 1-3-5 HR"),
        ("Cổng chặn", "Cổng chặn 1 (Khóa trần A)", "B < 80%", "Nhóm B (B1+B2) dưới 80% chuẩn của nhóm B", "Ôm nhiều lớp nhưng để vắng cao/CSAT thấp", "Cả 7 nhân sự", "Khóa trần Nhóm A ở 100%"),
        ("Cổng chặn", "Cổng chặn 2 (Giảm 50% mềm)", "B < 60% / Lỗi nặng", "Nhóm B < 60% hoặc gian lận/bỏ mặc khủng hoảng", "Sai lệch điểm thi, bỏ mặc khiếu nại tập thể", "Cả 7 nhân sự", "Nhân 0,5 lương mềm tháng"),
    ]
    for idx, row_v in enumerate(rules, start=6):
        for ci, val in enumerate(row_v, 1):
            cell = ws.cell(idx, ci, val)
            cell.border = B_ALL
            cell.font = F_BOLD if ci in (1, 3) else F_NORM
            cell.alignment = AL_C if ci in (1, 3) else AL_L
            if isinstance(val, float):
                cell.number_format = FMT_DEC
            if idx % 2 == 1:
                cell.fill = FL_ZEBRA
        ws.row_dimensions[idx].height = 24

    # Khối 2: Bảng 26 lớp Ngắn hạn thực tế từ LMS snapshot
    r_sec2 = 15
    ws.merge_cells(f"A{r_sec2}:G{r_sec2}")
    ws.cell(r_sec2, 1, "2. DANH SÁCH 26 LỚP NGẮN HẠN ĐANG PHÁT SINH LỊCH HỌC & ĐIỂM DANH GẦN ĐÂY (CĂN CỨ ĐỊNH MỨC NHÓM A)")
    style_range(ws, 1, r_sec2, 7, r_sec2, font=F_SEC, fill=FL_SEC, border=B_ALL, align=AL_L)
    ws.row_dimensions[r_sec2].height = 24

    hdr2 = ["STT", "Mã lớp Ngắn hạn", "Môn / Chương trình", "Số buổi phát sinh", "Sĩ số HV (LMS)", "Hệ số quy đổi (HR)", "Lớp quy đổi"]
    for i, h in enumerate(hdr2, 1):
        ws.cell(r_sec2 + 1, i, h)
    style_range(ws, 1, r_sec2 + 1, 7, r_sec2 + 1, font=F_HDR, fill=FL_HDR_RED, border=B_ALL, align=AL_C)
    ws.row_dimensions[r_sec2 + 1].height = 24

    classes = []
    if ST_SNAPSHOT.exists():
        snap = json.loads(ST_SNAPSHOT.read_text(encoding="utf-8"))
        classes = snap.get("classes", [])

    start_st = r_sec2 + 2
    for idx, c in enumerate(classes, start=1):
        rr = start_st + idx - 1
        cname = str(c.get("className") or "")
        ccode = str(c.get("courseCode") or "Khóa mới (TKB)")
        sess = int(c.get("sessions") or 0)
        sv = c.get("totalStudents")
        sv_val = int(sv) if isinstance(sv, int) else 0

        up = cname.upper()
        if up.startswith(("AI-", "FE-")):
            coef = 1.5
        elif up.startswith(("BRSE", "JB-", "TSU-", "JS-")):
            coef = 1.2
        else:
            coef = 1.0

        ws.cell(rr, 1, idx).alignment = AL_C
        ws.cell(rr, 2, cname).alignment = AL_L
        ws.cell(rr, 3, ccode).alignment = AL_L
        ws.cell(rr, 4, sess).alignment = AL_C
        ws.cell(rr, 5, sv_val).alignment = AL_R
        ws.cell(rr, 5).number_format = FMT_VND
        c_cf = ws.cell(rr, 6, coef)
        c_cf.alignment = AL_C
        c_cf.number_format = FMT_DEC
        c_cf.font = F_IN
        c_cf.fill = FL_IN
        c_eq = ws.cell(rr, 7, f"=1*F{rr}")
        c_eq.alignment = AL_C
        c_eq.number_format = FMT_DEC

        for ci in range(1, 8):
            ws.cell(rr, ci).border = B_ALL
            if ci != 6:
                ws.cell(rr, ci).font = F_BOLD if ci == 2 else F_NORM
                if idx % 2 == 0:
                    ws.cell(rr, ci).fill = FL_ZEBRA
        ws.row_dimensions[rr].height = 21

    end_st = start_st + len(classes) - 1
    tot_st = end_st + 1
    ws.cell(tot_st, 1, "TỔNG")
    ws.cell(tot_st, 2, f"{len(classes)} lớp Ngắn hạn đang hoạt động (chia cho 2 nhân sự: Ngọc Ánh & Ngọc Ánh 1)")
    ws.merge_cells(start_row=tot_st, start_column=2, end_row=tot_st, end_column=3)
    ws.cell(tot_st, 4, f"=SUM(D{start_st}:D{end_st})")
    ws.cell(tot_st, 5, f"=SUM(E{start_st}:E{end_st})").number_format = FMT_VND
    ws.cell(tot_st, 6, "Định mức/bạn: 15 lớp QĐ")
    ws.cell(tot_st, 7, f"=SUM(G{start_st}:G{end_st})").number_format = FMT_DEC
    style_range(ws, 1, tot_st, 7, tot_st, font=F_TOT, fill=FL_GREEN, border=B_TOT)
    for ci in (1, 4, 6, 7):
        ws.cell(tot_st, ci).alignment = AL_C
    ws.cell(tot_st, 5).alignment = AL_R
    ws.row_dimensions[tot_st].height = 25

    set_widths(ws, {1: 14, 2: 26, 3: 20, 4: 18, 5: 22, 6: 22, 7: 24})
    ws.freeze_panes = "A4"


def build_sheet_overview(ws, links: dict[str, dict[str, str]]):
    banner(
        ws,
        15,
        "TỔNG QUAN CƠ CẤU LƯƠNG & KPI PHÒNG VẬN HÀNH – QLĐT (07 NHÂN SỰ · CHUẨN FORM HR 2027)",
        "Lương cứng đồng loạt: 5.300.000 đ | Quỹ chuẩn 100% KPI: 75.000.000 đ (đã cập nhật Ngọc Ánh 12.000.000 đ) | Tự động liên kết từ 7 Phiếu đánh giá cá nhân.",
    )

    headers = [
        "Mã NS",
        "Họ và tên",
        "Vai trò phụ trách",
        "Thử việc?",
        "Thu nhập mục tiêu (100%)",
        "Lương cứng (HR)",
        "Lương mềm mục tiêu",
        "Điểm A (Khối lượng)",
        "Điểm B1 (VH & AI)",
        "Điểm B2 (Đầu ra)",
        "Điểm C (Trách nhiệm)",
        "Tổng điểm tính lương",
        "Hệ số Cổng chặn",
        "Thưởng AI / Mở rộng",
        "THỰC LĨNH THÁNG",
    ]
    for ci, h in enumerate(headers, 1):
        ws.cell(4, ci, h)
    style_range(ws, 1, 4, 15, 4, font=F_HDR, fill=FL_HDR, border=B_ALL, align=AL_C)
    ws.cell(4, 15).fill = FL_HDR_RED
    ws.row_dimensions[4].height = 32

    dv_yn = DataValidation(type="list", formula1='"Không,Có"', allow_blank=False)
    ws.add_data_validation(dv_yn)

    start_r = 5
    for idx, spec in enumerate(STAFF_SPECS):
        r = start_r + idx
        lk = links[spec["code"]]

        ws.cell(r, 1, spec["code"]).alignment = AL_C
        ws.cell(r, 2, spec["name"]).alignment = AL_L
        ws.cell(r, 3, spec["role"]).alignment = AL_L

        c_prob = ws.cell(r, 4, spec["probation"])
        c_prob.alignment = AL_C
        c_prob.font = F_IN
        c_prob.fill = FL_IN
        dv_yn.add(c_prob)

        ws.cell(r, 5, spec["target_income"]).number_format = FMT_VND
        ws.cell(r, 6, BASE_SALARY).number_format = FMT_VND
        ws.cell(r, 7, f"=E{r}-F{r}").number_format = FMT_VND

        ws.cell(r, 8, f"={lk['a_cell']}").number_format = FMT_DEC
        ws.cell(r, 9, f"={lk['b1_cell']}").number_format = FMT_DEC
        ws.cell(r, 10, f"={lk['b2_cell']}").number_format = FMT_DEC
        ws.cell(r, 11, f"={lk['c_cell']}").number_format = FMT_DEC
        ws.cell(r, 12, f"={lk['tot_pts_cell']}").number_format = FMT_DEC
        ws.cell(r, 13, f"={lk['gate_mult_cell']}").number_format = FMT_DEC

        c_ai = ws.cell(r, 14, 0)
        c_ai.number_format = FMT_VND
        c_ai.font = F_IN
        c_ai.fill = FL_IN

        # Thực lĩnh: nếu Thử việc = "Có" -> áp đệm 85% thu nhập mục tiêu + thưởng AI; còn lại -> Cứng + Mềm thực nhận + Thưởng AI
        ws.cell(r, 15, f'=IF(D{r}="Có",ROUND(E{r}*0.85+N{r},-3),F{r}+{lk["soft_final_cell"]}+N{r})').number_format = FMT_VND

        for ci in range(1, 16):
            cell = ws.cell(r, ci)
            cell.border = B_ALL
            if ci not in (4, 14):
                cell.font = F_BOLD if ci in (2, 12, 15) else F_NORM
                if ci == 15:
                    cell.fill = FL_GREEN
                elif idx % 2 == 1:
                    cell.fill = FL_ZEBRA
            if ci in (5, 6, 7, 14, 15):
                cell.alignment = AL_R
            elif ci in (1, 4, 8, 9, 10, 11, 12, 13):
                cell.alignment = AL_C
        ws.row_dimensions[r].height = 25

    end_r = start_r + len(STAFF_SPECS) - 1
    tot_r = end_r + 1
    ws.cell(tot_r, 1, "TỔNG")
    ws.cell(tot_r, 2, "TỔNG QUỸ LƯƠNG PHÒNG VẬN HÀNH – QLĐT (07 NHÂN SỰ)")
    ws.merge_cells(start_row=tot_r, start_column=2, end_row=tot_r, end_column=4)
    for ci in (5, 6, 7, 14, 15):
        ltr = get_column_letter(ci)
        c = ws.cell(tot_r, ci, f"=SUM({ltr}{start_r}:{ltr}{end_r})")
        c.number_format = FMT_VND
        c.alignment = AL_R
    ws.cell(tot_r, 12, f"=AVERAGE(L{start_r}:L{end_r})").number_format = FMT_DEC
    ws.cell(tot_r, 12).alignment = AL_C
    style_range(ws, 1, tot_r, 15, tot_r, font=F_TOT, fill=FL_SEC, border=B_TOT)
    ws.row_dimensions[tot_r].height = 27

    # Bảng Demo 5 tình huống xử lý chuẩn HR (cho Ngọc Ánh 12tr)
    r_demo = tot_r + 2
    ws.merge_cells(f"A{r_demo}:O{r_demo}")
    ws.cell(r_demo, 1, "MÔ PHỎNG 05 TÌNH HUỐNG THỰC TẾ (ÁP DỤNG CỔNG CHẶN CHẤT LƯỢNG — MINH HỌA VỊ TRÍ NGỌC ÁNH 12.000.000 đ)")
    style_range(ws, 1, r_demo, 15, r_demo, font=F_SEC, fill=FL_SEC, border=B_ALL, align=AL_L)
    ws.row_dimensions[r_demo].height = 24

    dhdr = ["Tình huống thực tế", "Nhóm A (45đ)", "Nhóm B (45đ)", "Nhóm C (10đ)", "Cổng chặn?", "Điểm tính lương", "Thu nhập thực lĩnh", "Diễn giải cơ chế"]
    ws.merge_cells(start_row=r_demo + 1, start_column=1, end_row=r_demo + 1, end_column=3)
    ws.cell(r_demo + 1, 1, dhdr[0])
    ws.cell(r_demo + 1, 4, dhdr[1])
    ws.cell(r_demo + 1, 5, dhdr[2])
    ws.cell(r_demo + 1, 6, dhdr[3])
    ws.cell(r_demo + 1, 7, dhdr[4])
    ws.cell(r_demo + 1, 8, dhdr[5])
    ws.cell(r_demo + 1, 9, dhdr[6])
    ws.merge_cells(start_row=r_demo + 1, start_column=10, end_row=r_demo + 1, end_column=15)
    ws.cell(r_demo + 1, 10, dhdr[7])
    style_range(ws, 1, r_demo + 1, 15, r_demo + 1, font=F_HDR, fill=FL_HDR, border=B_ALL, align=AL_C)
    ws.row_dimensions[r_demo + 1].height = 24

    demos = [
        ("1. Hoàn thành đúng định mức (100% KPI)", 45, 45, 10, "Không", "Đạt đủ 100 điểm -> hưởng đúng 12.000.000 đ"),
        ("2. Vượt định mức tải (120% A), chất lượng tốt (95% B)", 54, 42.75, 10, "Không", "B đạt 95% >= 80% -> được cộng thưởng vượt tải (+452.250 đ)"),
        ("3. Ôm vượt tải (120% A) NHƯNG chất lượng kém (75% B)", 54, 33.75, 10, "Khóa trần A", "B < 80% -> Cổng chặn khóa A về 45đ, không được lấy số lượng bù chất lượng!"),
        ("4. Không hoàn thành do cá nhân (80% A, 85% B)", 36, 38.25, 9, "Không", "Thu nhập giảm tương ứng hiệu suất thực tế"),
        ("5. Chất lượng dưới ngưỡng yếu (B < 60%) hoặc lỗi nặng", 45, 25, 8, "Giảm 50% mềm", "Cổng chặn 2 kích hoạt -> giảm 50% lương mềm tháng"),
    ]
    for idx, (label, a_v, b_v, c_v, g_lbl, desc) in enumerate(demos):
        rr = r_demo + 2 + idx
        ws.merge_cells(start_row=rr, start_column=1, end_row=rr, end_column=3)
        ws.cell(rr, 1, label)
        ws.cell(rr, 4, a_v).number_format = FMT_DEC
        ws.cell(rr, 5, b_v).number_format = FMT_DEC
        ws.cell(rr, 6, c_v).number_format = FMT_DEC
        ws.cell(rr, 7, g_lbl)
        # Điểm sau cổng chặn
        ws.cell(rr, 8, f"=IF(E{rr}/45<0.8,MIN(D{rr},45),D{rr})+E{rr}+F{rr}").number_format = FMT_DEC
        ws.cell(rr, 9, f"=5300000+6700000*(H{rr}/100)*IF(E{rr}/45<0.6,0.5,1)").number_format = FMT_VND
        ws.merge_cells(start_row=rr, start_column=10, end_row=rr, end_column=15)
        ws.cell(rr, 10, desc)
        style_range(ws, 1, rr, 15, rr, font=F_NORM, border=B_ALL)
        ws.cell(rr, 1).font = F_BOLD
        ws.cell(rr, 9).font = F_BOLD
        for ci in (4, 5, 6, 7, 8):
            ws.cell(rr, ci).alignment = AL_C
        ws.cell(rr, 9).alignment = AL_R
        if idx == 2:
            ws.cell(rr, 7).fill = FL_AMBER
        elif idx == 4:
            ws.cell(rr, 7).fill = FL_SEC
        ws.row_dimensions[rr].height = 24

    set_widths(
        ws,
        {
            1: 9, 2: 24, 3: 32, 4: 11, 5: 15, 6: 14, 7: 15, 8: 12,
            9: 12, 10: 12, 11: 12, 12: 13, 13: 11, 14: 14, 15: 17,
        },
    )
    ws.freeze_panes = "D5"


def main():
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    ws_ov = wb.active
    ws_ov.title = "00_Tong_Quan_Luong_7NS"
    ws_rules = wb.create_sheet("01_Quy_Chuan_Va_26_Lop_NH")

    links: dict[str, dict[str, str]] = {}
    for spec in STAFF_SPECS:
        ws_s = wb.create_sheet(spec["sheet"])
        links[spec["code"]] = build_staff_sheet(ws_s, spec)

    build_sheet_rules_and_shortterm(ws_rules)
    build_sheet_overview(ws_ov, links)

    target = OUT_PATH
    try:
        wb.save(target)
    except PermissionError:
        target = OUT_PATH.with_name(OUT_PATH.stem + "_v2.xlsx")
        wb.save(target)

    fcnt = sum(
        1
        for ws in wb.worksheets
        for row in ws.iter_rows(values_only=True)
        for v in row
        if isinstance(v, str) and v.startswith("=")
    )
    print(f"OK: {target} ({target.stat().st_size:,} bytes)")
    print(f"Sheets ({len(wb.sheetnames)}): {wb.sheetnames}")
    print(f"Total Excel formulas: {fcnt}")


if __name__ == "__main__":
    main()
