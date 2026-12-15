"""Cập nhật đồng bộ file KPI & Lương Phòng Vận hành – QLĐT (Chuẩn Form HR 2027 · v2).

Đặc điểm chuẩn trình Ban Lãnh đạo:
- Giữ nguyên sheet tham chiếu `01_Quy_Chuan_Va_26_Lop_NH`.
- Sắp xếp 5 nhân sự Chính thức trước, 2 nhân sự Thử việc (Ngọc Ánh 1, Yến Nhi) ở CUỐI CÙNG
  cả trên Sheet 1 (`00_Tong_Quan_Luong_7NS`) lẫn thứ tự tab (`07`, `08`).
- Đồng bộ 2 chiều tuyệt đối (0 vòng lặp, 0 gõ cứng tiền):
  + Sheet 1 giữ Lương cứng = 5.310.000 đ (F) & Lương mềm mục tiêu = E - F (G).
  + 7 sheet cá nhân tự tham chiếu F & G từ Sheet 1.
  + Nhập số liệu ở bất kỳ sheet cá nhân nào (tăng hay giảm hiệu suất) -> Sheet 1 tự cập nhật ngay.
- Cơ chế tính điểm chuẩn cả TĂNG & GIẢM:
  + Tiêu chí sản lượng (Số lớp / Số SV / Số ca thi / Số hồ sơ OJT): tuyến tính, vượt tối đa 120% (`MIN(E/D, 1.2)`).
  + Tiêu chí chất lượng (% / điểm CSAT / tỷ lệ): tuyến tính, trần 100% (`MIN(E/D, 1.0)`).
  + Điểm cộng phát sinh đột xuất (lớp mới/ca thi đối tác): tối đa +20 điểm khi tổng 4 nhóm chính >= 80đ.
  + Cổng chặn: Lỗi nghiêm trọng ("Có") hoặc Tổng điểm < 60 -> nhân hệ số 0.5 trên lương mềm.
- Thầy Mai Xuân Chinh: PA 2 (Khảo thí 40% · TKB 20% · Học lại 20% · AI 15% · Phối hợp 5%), tách rõ
  số lượng lớp/ca thi Dài hạn PTIT và Ngắn hạn.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from pmo.config import ROOT

XLSX_PATH = (
    ROOT
    / "output"
    / "02_Thong_Ke_Dot_Xuat_Theo_Task"
    / "Excel_Xlsx"
    / "De_Xuat_KPI_Va_Luong_Phong_QLDT_Chuan_Form_HR_2027.xlsx"
)

BASE_SALARY = 5_310_000

# Styles
THIN = Side(border_style="thin", color="CBD5E1")
MED_DARK = Side(border_style="medium", color="1E293B")
BORDER_ALL = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
BORDER_TOT = Border(left=THIN, right=THIN, top=MED_DARK, bottom=MED_DARK)

FILL_TITLE = PatternFill("solid", fgColor="991B1B")  # Rikkei Crimson Dark
FILL_SUB = PatternFill("solid", fgColor="FEF2F2")
FILL_HDR = PatternFill("solid", fgColor="1E293B")
FILL_SEC = PatternFill("solid", fgColor="E2E8F0")
FILL_SUBTOT = PatternFill("solid", fgColor="F8FAFC")
FILL_INPUT = PatternFill("solid", fgColor="FEF9C3")  # Vàng nhạt cho ô nhập liệu
FILL_BONUS = PatternFill("solid", fgColor="ECFDF5")
FILL_TOTAL = PatternFill("solid", fgColor="FEE2E2")
FILL_PROB = PatternFill("solid", fgColor="FFFBEB")

FONT_TITLE = Font(name="Arial", size=13, bold=True, color="FFFFFF")
FONT_SUB = Font(name="Arial", size=9.5, italic=True, color="7F1D1D")
FONT_HDR = Font(name="Arial", size=10, bold=True, color="FFFFFF")
FONT_SEC = Font(name="Arial", size=10, bold=True, color="0F172A")
FONT_B = Font(name="Arial", size=10, bold=True, color="0F172A")
FONT_N = Font(name="Arial", size=10, bold=False, color="1E293B")
FONT_IN = Font(name="Arial", size=10, bold=True, color="1D4ED8")
FONT_RED_B = Font(name="Arial", size=10, bold=True, color="B91C1C")

ALIGN_C = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_L = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_R = Alignment(horizontal="right", vertical="center", wrap_text=True)


def _staff_specs() -> list[dict[str, Any]]:
    """Định nghĩa 7 nhân sự: 5 Chính thức trước (rows 5..9), 2 Thử việc ở cuối (rows 10..11)."""
    return [
        # 1. NGUYỄN XUÂN BÁCH
        {
            "code": "NS01",
            "name": "Nguyễn Xuân Bách",
            "role": "Quản lý đào tạo & Quản lý chất lượng các hệ đào tạo",
            "probation": "Chính thức",
            "target_salary": 16_000_000,
            "sheet": "02_Phieu_QL_Xuan_Bach",
            "groups": [
                {
                    "title": "1. QUẢN TRỊ QUY MÔ & VẬN HÀNH 2 HỆ (PTIT + NGẮN HẠN) — 30%",
                    "short": "1. Quản trị quy mô 2 hệ",
                    "slot": "A",
                    "items": [
                        ("QL-01", "Quy mô lớp Hệ Dài hạn PTIT & Jaxtina quản lý trực tiếp (số lớp)", 0.12, 32, 32, "vol", "Cổng Báo cáo QLĐT / LMS AI"),
                        ("QL-02", "Quy mô lớp Hệ Ngắn hạn đang vận hành & quản trị (số lớp)", 0.10, 26, 26, "vol", "LMS AI / Bảng theo dõi 26 lớp NH"),
                        ("QL-03", "Điều hành, phân công & nghiệm thu KPI đội ngũ nhân sự phòng (số nhân sự)", 0.08, 6, 6, "vol", "Bảng đánh giá KPI phòng hàng tháng"),
                    ],
                },
                {
                    "title": "2. QUẢN LÝ CHẤT LƯỢNG ĐẦU RA & CHỈ SỐ SỨC KHỎE 2 HỆ — 45%",
                    "short": "2. QLCL & Đầu ra 2 hệ",
                    "slot": "B2",
                    "items": [
                        ("CL-01", "[PTIT] Tỷ lệ sinh viên Đủ điều kiện dự thi bình quân toàn khối (%)", 0.15, 88, 88, "qual", "Báo cáo Hệ PTIT / LMS AI"),
                        ("CL-02", "[Ngắn hạn] Tỷ lệ chuyên cần & hoàn thành đầu ra/dự án cuối khóa (%)", 0.12, 85, 85, "qual", "Báo cáo Hệ Ngắn hạn / LMS AI"),
                        ("CL-03", "Điểm hài lòng học viên/sinh viên bình quân 2 hệ (CSAT thang 5.0)", 0.10, 4.5, 4.5, "qual", "Khảo sát cuối môn / cuối khóa"),
                        ("CL-04", "Xử lý sự cố học vụ trọng yếu & gửi báo cáo tuần/tháng cho BGĐ đúng hạn (%)", 0.08, 100, 100, "qual", "Biên bản giao ban BGĐ / Lark"),
                    ],
                },
                {
                    "title": "3. ỨNG DỤNG AI & TỰ ĐỘNG HÓA QUẢN TRỊ ĐÀO TẠO — 20%",
                    "short": "3. Ứng dụng AI",
                    "slot": "B1",
                    "items": [
                        ("AI-01", "Vận hành hệ thống báo cáo tự động, cảnh báo sớm LMS & đồng bộ Lark (%)", 0.12, 100, 100, "qual", "Cổng QLĐT / Lark Bot tự động"),
                        ("AI-02", "Đào tạo, chuyển giao quy trình/công cụ AI cho nhân sự trong phòng (số quy trình)", 0.08, 2, 2, "vol", "Tài liệu quy trình & nghiệm thu"),
                    ],
                },
                {
                    "title": "4. PHỐI HỢP LIÊN PHÒNG BAN & TRÁCH NHIỆM — 5%",
                    "short": "4. Phối hợp liên phòng ban",
                    "slot": "C",
                    "items": [
                        ("PH-01", "Phối hợp hiệu quả với Đào tạo, Tuyển sinh, Kế toán, Đối tác PTIT/Jaxtina (%)", 0.05, 100, 100, "qual", "Đánh giá của GĐ Đào tạo / BGĐ"),
                    ],
                },
            ],
            "bonuses": [
                ("PS-01", "Mở mới/tiếp nhận vận hành thêm chương trình hoặc đối tác mới (số chương trình)", 5.0, 0, "Quyết định BGĐ"),
                ("PS-02", "Sáng kiến AI cắt giảm >30% thời gian vận hành được BGĐ phê duyệt (số sáng kiến)", 5.0, 0, "Biên bản nghiệm thu BGĐ"),
            ],
        },
        # 2. MAI XUÂN CHINH (PA 2: 40% Khảo thí · 20% TKB · 20% Học lại · 15% AI · 5% Phối hợp — tách rõ PTIT & Ngắn hạn)
        {
            "code": "NS02",
            "name": "Mai Xuân Chinh",
            "role": "Phụ trách Khảo thí, Thời khóa biểu & Tổ chức Học lại (2 hệ)",
            "probation": "Chính thức",
            "target_salary": 9_000_000,
            "sheet": "03_Phieu_KT_Xuan_Chinh",
            "groups": [
                {
                    "title": "1. CÔNG TÁC KHẢO THÍ 2 HỆ (TÁCH RÕ DÀI HẠN PTIT & NGẮN HẠN) — 40%",
                    "short": "1. Khảo thí 2 hệ (40%)",
                    "slot": "A",
                    "items": [
                        ("KT-PTIT", "[Dài hạn PTIT] Số lớp/ca thi kết thúc môn tổ chức đúng tiến độ (số lớp thi; nhập = mục tiêu nếu tháng không có lịch thi PTIT)", 0.14, 10, 10, "vol", "Kế hoạch khảo thí PTIT / LMS AI"),
                        ("KT-NH", "[Ngắn hạn] Số lớp thi kết thúc module hàng tháng tổ chức đúng hạn (số lớp thi)", 0.12, 12, 12, "vol", "Lịch thi module NH / LMS AI"),
                        ("KT-AT", "An toàn quy chế, bảo mật đề thi & độ chính xác bảng điểm 2 hệ (%)", 0.09, 100, 100, "qual", "Biên bản coi thi & đối soát điểm"),
                        ("KT-PK", "Xử lý phúc khảo, hồ sơ bảo lãnh & bảng kê thù lao coi thi đúng hạn (%)", 0.05, 100, 100, "qual", "Hồ sơ khảo thí / Kế toán"),
                    ],
                },
                {
                    "title": "2. THỜI KHÓA BIỂU & GIẢNG ĐƯỜNG (20%) + TỔ CHỨC HỌC LẠI (20%) — 40% (TÁCH RÕ PTIT & NGẮN HẠN)",
                    "short": "2. TKB (20%) & Học lại (20%)",
                    "slot": "B2",
                    "items": [
                        ("TKB-PTIT", "[Dài hạn PTIT] Xếp TKB & phân bổ giảng đường đúng hạn (số lớp PTIT + Jaxtina)", 0.08, 32, 32, "vol", "Thời khóa biểu LMS AI"),
                        ("TKB-NH", "[Ngắn hạn] Xếp TKB, phòng học & điều phối lịch phát sinh (số lớp Ngắn hạn)", 0.07, 26, 26, "vol", "TKB tổng Lark Base / LMS AI"),
                        ("TKB-CX", "Độ chính xác lịch học 2 hệ (không trùng phòng, trùng GV, trùng ca SV) (%)", 0.05, 98, 98, "qual", "Kiểm tra thực tế LMS & giảng đường"),
                        ("HL-PTIT", "[Dài hạn PTIT] Tổng hợp DS SV rớt môn (<=5 ngày), mở lớp & xếp lịch học lại/thi lại (số lớp học lại)", 0.10, 4, 4, "vol", "Quyết định mở lớp / LMS AI"),
                        ("HL-NH", "[Ngắn hạn] Xếp lịch thi lại module / ghép lớp học lại cho HV chưa đạt (số lớp/đợt)", 0.05, 4, 4, "vol", "LMS AI / Báo cáo Ngắn hạn"),
                        ("HL-CL", "Tỷ lệ Đủ điều kiện thi lại & hoàn tất nhập điểm sau học lại đúng hạn (%)", 0.05, 90, 90, "qual", "Hệ thống khảo thí & LMS AI"),
                    ],
                },
                {
                    "title": "3. ỨNG DỤNG AI VÀO KHẢO THÍ & XẾP LỊCH — 15%",
                    "short": "3. Ứng dụng AI (15%)",
                    "slot": "B1",
                    "items": [
                        ("AI-01", "Ứng dụng AI tự động hóa xếp TKB/phòng thi & kiểm tra trùng lịch (%)", 0.08, 100, 100, "qual", "Biên bản nghiệm thu từ Quản lý"),
                        ("AI-02", "Ứng dụng AI tổng hợp DS học lại/thi lại & gửi thông báo tự động (%)", 0.07, 100, 100, "qual", "Biên bản nghiệm thu từ Quản lý"),
                    ],
                },
                {
                    "title": "4. PHỐI HỢP LIÊN PHÒNG BAN & TRÁCH NHIỆM — 5%",
                    "short": "4. Phối hợp liên phòng ban (5%)",
                    "slot": "C",
                    "items": [
                        ("PH-01", "Phối hợp giữa HN, HCM, Khối Ngắn hạn & Giảng viên coi thi/chấm thi (%)", 0.05, 100, 100, "qual", "Quản lý trực tiếp đánh giá"),
                    ],
                },
            ],
            "bonuses": [
                ("PS-01", "Phát sinh xếp TKB & phòng cho lớp Ngắn hạn mới / lớp đối tác yêu cầu thêm (số lớp)", 1.5, 0, "Xác nhận khai giảng / LMS"),
                ("PS-02", "Phát sinh tổ chức đợt thi / ca thi đột xuất ngoài kế hoạch tháng (số ca thi)", 1.0, 0, "Biên bản coi thi"),
                ("PS-03", "Phát sinh mở thêm lớp học lại / thi lại tăng cường đột xuất (số lớp)", 1.5, 0, "Quyết định mở lớp / LMS"),
            ],
        },
        # 3. NGUYỄN THỊ NGỌC ÁNH (Chính thức — VH & CSKH Hệ Ngắn hạn)
        {
            "code": "NS03",
            "name": "Nguyễn Thị Ngọc Ánh",
            "role": "Vận hành & CSKH Hệ Ngắn hạn (Chủ trì chất lượng đầu ra)",
            "probation": "Chính thức",
            "target_salary": 12_000_000,
            "sheet": "04_Phieu_NH_Ngoc_Anh",
            "groups": [
                {
                    "title": "1. VẬN HÀNH TRỰC TIẾP CÁC LỚP HỆ NGẮN HẠN (SẢN LƯỢNG LỚP & HV) — 35%",
                    "short": "1. Vận hành lớp NH",
                    "slot": "A",
                    "items": [
                        ("NH-01", "Quy mô lớp Ngắn hạn trực tiếp vận hành & điều phối giảng viên (số lớp)", 0.15, 15, 15, "vol", "LMS AI / Bảng 26 lớp Ngắn hạn"),
                        ("NH-02", "Quy mô học viên đang học trực tiếp chăm sóc & theo dõi tiến độ (số học viên)", 0.10, 180, 180, "vol", "Danh sách HV đang học LMS"),
                        ("NH-03", "Khai giảng, cập nhật điểm danh, bài tập & hồ sơ lớp đúng hạn 100% (%)", 0.10, 100, 100, "qual", "Kiểm tra định kỳ LMS AI"),
                    ],
                },
                {
                    "title": "2. CSKH & CHẤT LƯỢNG ĐẦU RA HỆ NGẮN HẠN — 40%",
                    "short": "2. CSKH & Đầu ra NH",
                    "slot": "B2",
                    "items": [
                        ("CS-01", "Tỷ lệ chuyên cần bình quân các lớp Ngắn hạn phụ trách (%)", 0.12, 85, 85, "qual", "Báo cáo điểm danh LMS AI"),
                        ("CS-02", "Tỷ lệ duy trì sĩ số (không bỏ học / bảo lưu ngoài kế hoạch) (%)", 0.12, 90, 90, "qual", "Báo cáo biến động học viên"),
                        ("CS-03", "Tỷ lệ học viên đạt dự án cuối module / tốt nghiệp đúng hạn (%)", 0.10, 85, 85, "qual", "Bảng điểm bảo vệ / LMS AI"),
                        ("CS-04", "Điểm hài lòng CSAT học viên & phản hồi yêu cầu CSKH <= 24h (thang 5.0)", 0.06, 4.5, 4.5, "qual", "Khảo sát HV / Nhật ký CSKH"),
                    ],
                },
                {
                    "title": "3. ỨNG DỤNG AI VÀO VẬN HÀNH & CSKH NGẮN HẠN — 20%",
                    "short": "3. Ứng dụng AI",
                    "slot": "B1",
                    "items": [
                        ("AI-01", "Ứng dụng AI quét cảnh báo HV vắng/chậm bài & tự động gửi nhắc nhở (%)", 0.12, 100, 100, "qual", "Sản phẩm/Luồng chạy nghiệm thu"),
                        ("AI-02", "Ứng dụng AI chuẩn hóa báo cáo tiến độ tuần & kịch bản CSKH theo khóa (%)", 0.08, 100, 100, "qual", "Biên bản nghiệm thu từ Quản lý"),
                    ],
                },
                {
                    "title": "4. PHỐI HỢP LIÊN PHÒNG BAN & TRÁCH NHIỆM — 5%",
                    "short": "4. Phối hợp liên phòng ban",
                    "slot": "C",
                    "items": [
                        ("PH-01", "Phối hợp với Tuyển sinh, Giảng viên, Khảo thí, OJT & kèm nhân sự mới (%)", 0.05, 100, 100, "qual", "Quản lý trực tiếp đánh giá"),
                    ],
                },
            ],
            "bonuses": [
                ("PS-01", "Tiếp nhận mở mới/vận hành thêm lớp Ngắn hạn hoặc lớp doanh nghiệp (số lớp)", 2.0, 0, "Quyết định khai giảng"),
                ("PS-02", "Học viên giới thiệu bạn đăng ký mới / upsell khóa nâng cao (số HV)", 1.5, 0, "Xác nhận Tuyển sinh"),
            ],
        },
        # 4. TRẦN THỊ MỸ PHƯỚC (Chính thức — QLĐT & VH PTIT HCM)
        {
            "code": "NS04",
            "name": "Trần Thị Mỹ Phước",
            "role": "QLĐT & Vận hành Hệ PTIT TP.HCM · Xây dựng quy trình",
            "probation": "Chính thức",
            "target_salary": 9_000_000,
            "sheet": "05_Phieu_PTIT_My_Phuoc",
            "groups": [
                {
                    "title": "1. QUẢN LÝ VẬN HÀNH CÁC LỚP PTIT & JAXTINA TP.HCM (SỐ LỚP & SV) — 35%",
                    "short": "1. Vận hành PTIT HCM",
                    "slot": "A",
                    "items": [
                        ("HCM-01", "Quy mô lớp PTIT HCM trực tiếp vận hành (số lớp chính khóa + Jaxtina HCM)", 0.15, 10, 10, "vol", "LMS AI / Lịch học cơ sở HCM"),
                        ("HCM-02", "Quy mô sinh viên HCM trực tiếp quản lý học vụ & đôn đốc (số sinh viên)", 0.10, 240, 240, "vol", "Cổng Tra cứu SV / LMS AI"),
                        ("HCM-03", "Cập nhật điểm danh, đồng bộ LMS, đối soát báo cáo ngày HCM đúng hạn (%)", 0.10, 100, 100, "qual", "Báo cáo ngày PTIT / LMS AI"),
                    ],
                },
                {
                    "title": "2. QLCL HỌC TẬP, HỖ TRỢ SINH VIÊN & QUY TRÌNH ĐÀO TẠO — 45%",
                    "short": "2. QLCL & Quy trình HCM",
                    "slot": "B2",
                    "items": [
                        ("CL-01", "Tỷ lệ sinh viên HCM Đủ điều kiện dự thi các môn trong tháng (%)", 0.15, 88, 88, "qual", "Báo cáo Hệ PTIT / LMS AI"),
                        ("CL-02", "Xử lý cảnh báo SV vắng >20%, liên hệ phụ huynh & lưu hồ sơ xử lý (%)", 0.12, 100, 100, "qual", "Nhật ký gọi PH / LMS AI"),
                        ("CL-03", "Phản hồi, giải đáp thủ tục học vụ cho SV HCM đúng SLA <= 24h (%)", 0.10, 95, 95, "qual", "Kênh hỗ trợ SV / Lark"),
                        ("CL-04", "Xây dựng, rà soát và ban hành quy trình, quy định đào tạo đúng hạn (%)", 0.08, 100, 100, "qual", "Kho quy trình Phòng QLĐT"),
                    ],
                },
                {
                    "title": "3. ỨNG DỤNG AI VÀO VẬN HÀNH & BÁO CÁO HCM — 15%",
                    "short": "3. Ứng dụng AI",
                    "slot": "B1",
                    "items": [
                        ("AI-01", "Ứng dụng AI theo dõi cảnh báo sớm SV nguy cơ rớt môn tại cơ sở HCM (%)", 0.08, 100, 100, "qual", "Biên bản nghiệm thu từ Quản lý"),
                        ("AI-02", "Ứng dụng AI tự động hóa báo cáo điểm danh & tổng hợp phản hồi SV (%)", 0.07, 100, 100, "qual", "Biên bản nghiệm thu từ Quản lý"),
                    ],
                },
                {
                    "title": "4. PHỐI HỢP LIÊN PHÒNG BAN & TRÁCH NHIỆM — 5%",
                    "short": "4. Phối hợp liên phòng ban",
                    "slot": "C",
                    "items": [
                        ("PH-01", "Phối hợp với Giảng viên HCM, CVHT, Khảo thí, Jaxtina HCM & đầu cầu HN (%)", 0.05, 100, 100, "qual", "Quản lý trực tiếp đánh giá"),
                    ],
                },
            ],
            "bonuses": [
                ("PS-01", "Hỗ trợ tiếp nhận thêm lớp khai giảng mới / lớp học lại tại HCM (số lớp)", 2.0, 0, "Lịch khai giảng HCM"),
                ("PS-02", "Sự kiện định hướng/workshop sinh viên HCM tổ chức thành công (số sự kiện)", 2.0, 0, "Báo cáo sự kiện"),
            ],
        },
        # 5. HOÀNG PHƯƠNG THÚY (Chính thức — Vận hành Thực tập OJT các hệ)
        {
            "code": "NS05",
            "name": "Hoàng Phương Thúy",
            "role": "Vận hành Thực tập (OJT) & Kết nối doanh nghiệp các hệ",
            "probation": "Chính thức",
            "target_salary": 9_000_000,
            "sheet": "06_Phieu_OJT_Phuong_Thuy",
            "groups": [
                {
                    "title": "1. ĐIỀU PHỐI QUY MÔ THỰC TẬP OJT 2 HỆ (PTIT + NGẮN HẠN) — 35%",
                    "short": "1. Quy mô OJT 2 hệ",
                    "slot": "A",
                    "items": [
                        ("OJT-PTIT", "[Dài hạn PTIT] Quản lý hồ sơ & theo dõi tiến độ SV thực tập (số SV kỳ OJT)", 0.15, 120, 120, "vol", "Danh sách OJT PTIT / LMS"),
                        ("OJT-NH", "[Ngắn hạn] Hỗ trợ kết nối thực tập/việc làm cho HV tốt nghiệp (số HV)", 0.12, 30, 30, "vol", "Báo cáo OJT & Việc làm NH"),
                        ("OJT-DN", "Mở rộng, duy trì & chăm sóc đầu mối doanh nghiệp tiếp nhận OJT (số DN)", 0.08, 10, 10, "vol", "Danh sách đối tác doanh nghiệp"),
                    ],
                },
                {
                    "title": "2. CHẤT LƯỢNG XỬ LÝ SỰ VỤ, ĐẦU RA OJT & BÁO CÁO — 45%",
                    "short": "2. Chất lượng & Báo cáo OJT",
                    "slot": "B2",
                    "items": [
                        ("CL-01", "Tỷ lệ SV/HV có đơn vị thực tập đúng hạn theo kế hoạch từng đợt (%)", 0.15, 95, 95, "qual", "Báo cáo bố trí thực tập"),
                        ("CL-02", "Xử lý gọn 100% đơn xin dừng/đổi nơi thực tập & sự cố tại DN <= 48h (%)", 0.12, 100, 100, "qual", "Hồ sơ xử lý sự vụ OJT"),
                        ("CL-03", "Tỷ lệ SV hoàn thành kỳ thực tập đạt yêu cầu & có đánh giá từ DN (%)", 0.10, 90, 90, "qual", "Phiếu đánh giá doanh nghiệp"),
                        ("CL-04", "Lập kế hoạch đợt thực tập & gửi báo cáo tổng hợp định kỳ đúng hạn (%)", 0.08, 100, 100, "qual", "Báo cáo OJT gửi BGĐ"),
                    ],
                },
                {
                    "title": "3. ỨNG DỤNG AI VÀO VẬN HÀNH THỰC TẬP — 15%",
                    "short": "3. Ứng dụng AI",
                    "slot": "B1",
                    "items": [
                        ("AI-01", "Ứng dụng AI rà soát/chuẩn hóa CV, ghép nhu cầu tuyển dụng DN với SV (%)", 0.08, 100, 100, "qual", "Biên bản nghiệm thu từ Quản lý"),
                        ("AI-02", "Ứng dụng AI tổng hợp nhật ký, trạng thái hồ sơ & báo cáo OJT tự động (%)", 0.07, 100, 100, "qual", "Biên bản nghiệm thu từ Quản lý"),
                    ],
                },
                {
                    "title": "4. PHỐI HỢP LIÊN PHÒNG BAN & TRÁCH NHIỆM — 5%",
                    "short": "4. Phối hợp liên phòng ban",
                    "slot": "C",
                    "items": [
                        ("PH-01", "Phối hợp với Khối Đào tạo, CVHT 2 miền, Khối Ngắn hạn & Doanh nghiệp (%)", 0.05, 100, 100, "qual", "Quản lý trực tiếp đánh giá"),
                    ],
                },
            ],
            "bonuses": [
                ("PS-01", "Kết nối thêm doanh nghiệp mới ký tiếp nhận thực tập/tuyển dụng (số DN mới)", 3.0, 0, "Email/Biên bản hợp tác DN"),
                ("PS-02", "Kết nối thành công HV/SV nhận offer chính thức sau OJT vượt chỉ tiêu (số HV)", 1.5, 0, "Xác nhận doanh nghiệp"),
            ],
        },
        # 6. NGUYỄN THỊ NGỌC ÁNH 1 (THỬ VIỆC — để ở cuối cùng)
        {
            "code": "NS06",
            "name": "Nguyễn Thị Ngọc Ánh 1",
            "role": "THỬ VIỆC — Vận hành & CSKH Hệ Ngắn hạn (Đệm thử việc 85%)",
            "probation": "Có",
            "target_salary": 11_000_000,
            "sheet": "07_Phieu_NH_Ngoc_Anh_1",
            "groups": [
                {
                    "title": "1. TIẾP NHẬN VẬN HÀNH NHÓM LỚP NGẮN HẠN BÀN GIAO (SỐ LỚP & HV) — 40%",
                    "short": "1. Vận hành lớp NH (TV)",
                    "slot": "A",
                    "items": [
                        ("TV-01", "Quy mô lớp Ngắn hạn trực tiếp tiếp nhận vận hành (số lớp bàn giao)", 0.18, 11, 11, "vol", "Danh sách phân công lớp NH"),
                        ("TV-02", "Quy mô học viên trực tiếp chăm sóc, điểm danh & theo dõi bài tập (số HV)", 0.12, 140, 140, "vol", "Hệ thống LMS AI"),
                        ("TV-03", "Nắm vững quy trình vận hành, sản phẩm khóa học & thao tác LMS chuẩn xác (%)", 0.10, 100, 100, "qual", "Kiểm tra nghiệp vụ thử việc"),
                    ],
                },
                {
                    "title": "2. CSKH & CHẤT LƯỢNG LỚP PHỤ TRÁCH — 40%",
                    "short": "2. CSKH & Chất lượng NH",
                    "slot": "B2",
                    "items": [
                        ("CS-01", "Tỷ lệ chuyên cần bình quân nhóm lớp Ngắn hạn bàn giao (%)", 0.15, 85, 85, "qual", "Báo cáo điểm danh LMS AI"),
                        ("CS-02", "Tỷ lệ duy trì sĩ số học viên & đôn đốc hoàn thành bài tập đúng hạn (%)", 0.15, 90, 90, "qual", "Báo cáo tiến độ học viên"),
                        ("CS-03", "Phản hồi thắc mắc học viên <= 24h & ghi nhận nhật ký CSKH đầy đủ (%)", 0.10, 95, 95, "qual", "Kênh CSKH / Đánh giá quản lý"),
                    ],
                },
                {
                    "title": "3. ỨNG DỤNG AI HỖ TRỢ VẬN HÀNH & CSKH — 15%",
                    "short": "3. Ứng dụng AI",
                    "slot": "B1",
                    "items": [
                        ("AI-01", "Ứng dụng AI tổng hợp điểm danh, soạn thông báo lớp & báo cáo tuần (%)", 0.15, 100, 100, "qual", "Sản phẩm thực tế & nghiệm thu"),
                    ],
                },
                {
                    "title": "4. PHỐI HỢP LIÊN PHÒNG BAN & KỶ LUẬT — 5%",
                    "short": "4. Phối hợp liên phòng ban",
                    "slot": "C",
                    "items": [
                        ("PH-01", "Phối hợp với chị Ngọc Ánh, Giảng viên, Tuyển sinh & tuân thủ kỷ luật (%)", 0.05, 100, 100, "qual", "Quản lý trực tiếp đánh giá"),
                    ],
                },
            ],
            "bonuses": [
                ("PS-01", "Chủ động nhận vận hành thêm lớp Ngắn hạn mới vượt định mức thử việc (số lớp)", 2.0, 0, "Phân công của Quản lý"),
            ],
        },
        # 7. DOÃN THỊ YẾN NHI (THỬ VIỆC — để ở cuối cùng)
        {
            "code": "NS07",
            "name": "Doãn Thị Yến Nhi",
            "role": "THỬ VIỆC — QLĐT & Vận hành Hệ PTIT Hà Nội (Đệm thử việc 85%)",
            "probation": "Có",
            "target_salary": 9_000_000,
            "sheet": "08_Phieu_PTIT_Yen_Nhi",
            "groups": [
                {
                    "title": "1. TIẾP NHẬN VẬN HÀNH CÁC LỚP PTIT & JAXTINA HÀ NỘI (SỐ LỚP & SV) — 40%",
                    "short": "1. Vận hành PTIT HN (TV)",
                    "slot": "A",
                    "items": [
                        ("HN-01", "Quy mô lớp PTIT HN & Jaxtina HN trực tiếp vận hành (số lớp bàn giao)", 0.18, 14, 14, "vol", "LMS AI / Lịch học cơ sở HN"),
                        ("HN-02", "Quy mô sinh viên HN trực tiếp theo dõi chuyên cần, BTVN, EL (số SV)", 0.12, 500, 500, "vol", "Cổng Tra cứu SV / LMS AI"),
                        ("HN-03", "Nắm quy chế PTIT, đồng bộ LMS & cập nhật báo cáo ngày HN đúng hạn (%)", 0.10, 100, 100, "qual", "Kiểm tra nghiệp vụ & LMS AI"),
                    ],
                },
                {
                    "title": "2. QLCL HỌC TẬP & HỖ TRỢ SINH VIÊN HÀ NỘI — 40%",
                    "short": "2. QLCL & Hỗ trợ SV HN",
                    "slot": "B2",
                    "items": [
                        ("CL-01", "Đôn đốc các lớp PTIT HN vắng >20%, liên hệ SV/phụ huynh kịp thời (%)", 0.15, 100, 100, "qual", "Báo cáo ngày PTIT / Nhật ký PH"),
                        ("CL-02", "Tỷ lệ sinh viên các lớp phụ trách Đủ điều kiện dự thi (%)", 0.15, 88, 88, "qual", "Báo cáo Hệ PTIT / LMS AI"),
                        ("CL-03", "Phản hồi yêu cầu học vụ của SV HN <= 24h & hỗ trợ sự kiện định hướng (%)", 0.10, 95, 95, "qual", "Kênh hỗ trợ SV / Quản lý"),
                    ],
                },
                {
                    "title": "3. ỨNG DỤNG AI HỖ TRỢ VẬN HÀNH HÀ NỘI — 15%",
                    "short": "3. Ứng dụng AI",
                    "slot": "B1",
                    "items": [
                        ("AI-01", "Ứng dụng AI lọc DS SV vắng/thiếu BT, xuất báo cáo & gửi nhắc tự động (%)", 0.15, 100, 100, "qual", "Sản phẩm thực tế & nghiệm thu"),
                    ],
                },
                {
                    "title": "4. PHỐI HỢP LIÊN PHÒNG BAN & KỶ LUẬT — 5%",
                    "short": "4. Phối hợp liên phòng ban",
                    "slot": "C",
                    "items": [
                        ("PH-01", "Phối hợp với Giảng viên HN, Khảo thí, Jaxtina HN & đầu cầu HCM (%)", 0.05, 100, 100, "qual", "Quản lý trực tiếp đánh giá"),
                    ],
                },
            ],
            "bonuses": [
                ("PS-01", "Tiếp nhận vận hành thêm lớp mới / lớp học lại vượt định mức bàn giao (số lớp)", 2.0, 0, "Phân công của Quản lý"),
            ],
        },
    ]


def _build_staff_sheet(wb: openpyxl.Workbook, spec: dict[str, Any], s1_row: int) -> dict[str, int]:
    """Tạo 1 sheet phiếu KPI chuẩn 7 cột (A..G), đồng bộ 2 chiều với Sheet 1."""
    ws = wb.create_sheet(title=spec["sheet"])
    widths = [12, 52, 11, 13, 14, 14, 30]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Row 1: Title
    ws.merge_cells("A1:G1")
    tag_tv = " [THỬ VIỆC]" if spec["probation"] == "Có" else ""
    ws["A1"] = f"PHIẾU ĐÁNH GIÁ KPI THÁNG — {spec['name'].upper()}{tag_tv}"
    ws["A1"].font = FONT_TITLE
    ws["A1"].fill = FILL_TITLE
    ws["A1"].alignment = ALIGN_L
    ws.row_dimensions[1].height = 28

    # Row 2: Subtitle
    ws.merge_cells("A2:G2")
    ws["A2"] = (
        f"Vai trò: {spec['role']} | Nhập số liệu thực đạt vào ô màu vàng (Cột E). "
        "Tiêu chí số lớp/SV vượt tối đa 120%; tiêu chí chất lượng (%) trần 100%; tự động đồng bộ về Sheet 1."
    )
    ws["A2"].font = FONT_SUB
    ws["A2"].fill = FILL_SUB
    ws["A2"].alignment = ALIGN_L
    ws.row_dimensions[2].height = 22

    # Row 3: Header
    headers = [
        "Mã KPI",
        "Đầu việc con / Tiêu chí đánh giá",
        "Trọng số",
        "Mục tiêu (100%)",
        "Thực đạt (Nhập)",
        "Điểm quy đổi",
        "Công cụ / Nguồn đo lường",
    ]
    ws.row_dimensions[3].height = 24
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(3, c, h)
        cell.font = FONT_HDR
        cell.fill = FILL_HDR
        cell.alignment = ALIGN_C
        cell.border = BORDER_ALL

    cur_r = 4
    group_subtot_rows: list[tuple[dict[str, Any], int, float]] = []

    for g_idx, grp in enumerate(spec["groups"], start=1):
        # Section banner
        ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=7)
        c_sec = ws.cell(cur_r, 1, grp["title"])
        c_sec.font = FONT_SEC
        c_sec.fill = FILL_SEC
        c_sec.alignment = ALIGN_L
        for c in range(1, 8):
            ws.cell(cur_r, c).border = BORDER_ALL
        ws.row_dimensions[cur_r].height = 22
        cur_r += 1

        start_item_r = cur_r
        w_sum = 0.0
        for code, desc, w, target, actual, mode, source in grp["items"]:
            w_sum += w
            ws.row_dimensions[cur_r].height = 24
            c1 = ws.cell(cur_r, 1, code)
            c2 = ws.cell(cur_r, 2, desc)
            c3 = ws.cell(cur_r, 3, w)
            c4 = ws.cell(cur_r, 4, target)
            c5 = ws.cell(cur_r, 5, actual)
            cap = 1.2 if mode == "vol" else 1.0
            c6 = ws.cell(cur_r, 6, f"=IF(D{cur_r}=0,0,MIN(E{cur_r}/D{cur_r},{cap})*C{cur_r}*100)")
            c7 = ws.cell(cur_r, 7, source)

            c1.font, c1.alignment = FONT_B, ALIGN_C
            c2.font, c2.alignment = FONT_N, ALIGN_L
            c3.font, c3.alignment, c3.number_format = FONT_N, ALIGN_C, "0%"
            c4.font, c4.alignment = FONT_N, ALIGN_C
            c4.number_format = "0.0" if isinstance(target, float) else "#,##0"
            c5.font, c5.alignment, c5.fill = FONT_IN, ALIGN_C, FILL_INPUT
            c5.number_format = c4.number_format
            c6.font, c6.alignment, c6.number_format = FONT_B, ALIGN_C, "0.0"
            c7.font, c7.alignment = FONT_N, ALIGN_L

            for col_i in range(1, 8):
                ws.cell(cur_r, col_i).border = BORDER_ALL
            cur_r += 1

        end_item_r = cur_r - 1
        ws.row_dimensions[cur_r].height = 22
        ws.cell(cur_r, 1, f"TỔNG G{g_idx}").font = FONT_B
        ws.cell(cur_r, 1).alignment = ALIGN_C
        ws.cell(cur_r, 2, f"Tổng điểm {grp['short']}").font = FONT_B
        ws.cell(cur_r, 2).alignment = ALIGN_L
        c_w = ws.cell(cur_r, 3, f"=SUM(C{start_item_r}:C{end_item_r})")
        c_w.font, c_w.alignment, c_w.number_format = FONT_B, ALIGN_C, "0%"
        c_f = ws.cell(cur_r, 6, f"=SUM(F{start_item_r}:F{end_item_r})")
        c_f.font, c_f.alignment, c_f.number_format = FONT_B, ALIGN_C, "0.0"
        for col_i in range(1, 8):
            ws.cell(cur_r, col_i).fill = FILL_SUBTOT
            ws.cell(cur_r, col_i).border = BORDER_ALL
        group_subtot_rows.append((grp, cur_r, round(w_sum, 4)))
        cur_r += 1

    # Bonus section
    ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=7)
    c_bsec = ws.cell(
        cur_r,
        1,
        "ĐIỂM CỘNG PHÁT SINH ĐỘT XUẤT (Lớp mới / Ca thi đột xuất / Đối tác mới — Tối đa +20đ khi 4 nhóm chính >= 80đ)",
    )
    c_bsec.font = FONT_SEC
    c_bsec.fill = FILL_BONUS
    c_bsec.alignment = ALIGN_L
    for c in range(1, 8):
        ws.cell(cur_r, c).border = BORDER_ALL
    ws.row_dimensions[cur_r].height = 22
    cur_r += 1

    b_start = cur_r
    for bcode, bdesc, pts_per_unit, actual, bsrc in spec["bonuses"]:
        ws.row_dimensions[cur_r].height = 22
        ws.cell(cur_r, 1, bcode).font = FONT_B
        ws.cell(cur_r, 1).alignment = ALIGN_C
        ws.cell(cur_r, 2, bdesc).font = FONT_N
        ws.cell(cur_r, 2).alignment = ALIGN_L
        ws.cell(cur_r, 3, "Cộng thêm").font = FONT_N
        ws.cell(cur_r, 3).alignment = ALIGN_C
        c4 = ws.cell(cur_r, 4, pts_per_unit)
        c4.font, c4.alignment, c4.number_format = FONT_N, ALIGN_C, "0.0"
        c5 = ws.cell(cur_r, 5, actual)
        c5.font, c5.alignment, c5.fill, c5.number_format = FONT_IN, ALIGN_C, FILL_INPUT, "#,##0"
        c6 = ws.cell(cur_r, 6, f"=E{cur_r}*D{cur_r}")
        c6.font, c6.alignment, c6.number_format = FONT_B, ALIGN_C, "0.0"
        ws.cell(cur_r, 7, bsrc).font = FONT_N
        ws.cell(cur_r, 7).alignment = ALIGN_L
        for col_i in range(1, 8):
            ws.cell(cur_r, col_i).border = BORDER_ALL
        cur_r += 1
    b_end = cur_r - 1

    bonus_tot_r = cur_r
    ws.row_dimensions[cur_r].height = 22
    ws.cell(cur_r, 1, "TỔNG THƯỞNG").font = FONT_B
    ws.cell(cur_r, 1).alignment = ALIGN_C
    ws.cell(cur_r, 2, "Tổng điểm cộng phát sinh ngoài kế hoạch (trần +20 điểm)").font = FONT_B
    ws.cell(cur_r, 3, "Thưởng").alignment = ALIGN_C
    c_bt = ws.cell(cur_r, 6, f"=MIN(SUM(F{b_start}:F{b_end}),20)")
    c_bt.font, c_bt.alignment, c_bt.number_format = FONT_B, ALIGN_C, "0.0"
    for col_i in range(1, 8):
        ws.cell(cur_r, col_i).fill = FILL_BONUS
        ws.cell(cur_r, col_i).border = BORDER_ALL
    cur_r += 2

    # Summary & Salary Calculation Block (linked 2-way to Sheet 1 F & G!)
    ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=7)
    c_sh = ws.cell(cur_r, 1, "TỔNG HỢP ĐIỂM KPI & TÍNH LƯƠNG MỀM (ĐỒNG BỘ TỰ ĐỘNG TỪ SHEET 1)")
    c_sh.font = FONT_HDR
    c_sh.fill = FILL_HDR
    c_sh.alignment = ALIGN_L
    ws.row_dimensions[cur_r].height = 24
    cur_r += 1

    sum_hdrs = [
        "Đầu mục lớn",
        "Điểm chuẩn",
        "Trọng số",
        "Điểm thực tế",
        "Điểm tính lương",
        "Quỹ mềm mục tiêu",
        "Ghi chú cơ chế",
    ]
    ws.row_dimensions[cur_r].height = 22
    for c, h in enumerate(sum_hdrs, start=1):
        cell = ws.cell(cur_r, c, h)
        cell.font = FONT_B
        cell.fill = FILL_SEC
        cell.alignment = ALIGN_C
        cell.border = BORDER_ALL
    cur_r += 1

    s1_soft_ref = f"'00_Tong_Quan_Luong_7NS'!G{s1_row}"
    s1_base_ref = f"'00_Tong_Quan_Luong_7NS'!F{s1_row}"

    sum_start = cur_r
    slot_rows: dict[str, int] = {}
    for grp, sub_r, w_val in group_subtot_rows:
        ws.row_dimensions[cur_r].height = 22
        ws.cell(cur_r, 1, grp["short"]).font = FONT_N
        ws.cell(cur_r, 1).alignment = ALIGN_L
        c2 = ws.cell(cur_r, 2, round(w_val * 100))
        c2.font, c2.alignment, c2.number_format = FONT_N, ALIGN_C, "0"
        c3 = ws.cell(cur_r, 3, f"=C{sub_r}")
        c3.font, c3.alignment, c3.number_format = FONT_N, ALIGN_C, "0%"
        c4 = ws.cell(cur_r, 4, f"=F{sub_r}")
        c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.0"
        c5 = ws.cell(cur_r, 5, f"=D{cur_r}")
        c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.0"
        c6 = ws.cell(cur_r, 6, f"={s1_soft_ref}*C{cur_r}")
        c6.font, c6.alignment, c6.number_format = FONT_N, ALIGN_R, "#,##0"
        ws.cell(cur_r, 7, f"Tỷ trọng {int(round(w_val*100))}% quỹ mềm").font = FONT_N
        ws.cell(cur_r, 7).alignment = ALIGN_L
        for col_i in range(1, 8):
            ws.cell(cur_r, col_i).border = BORDER_ALL
        slot_rows[grp["slot"]] = cur_r
        cur_r += 1
    sum_main_end = cur_r - 1

    # Bonus row in summary
    bonus_sum_r = cur_r
    ws.row_dimensions[cur_r].height = 22
    ws.cell(cur_r, 1, "Cộng thêm: Phát sinh đột xuất").font = FONT_N
    ws.cell(cur_r, 2, 0).alignment = ALIGN_C
    c3 = ws.cell(cur_r, 3, 0)
    c3.alignment, c3.number_format = ALIGN_C, "0%"
    c4 = ws.cell(cur_r, 4, f"=F{bonus_tot_r}")
    c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.0"
    c5 = ws.cell(cur_r, 5, f"=IF(SUM(D{sum_start}:D{sum_main_end})>=80,D{cur_r},0)")
    c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.0"
    c6 = ws.cell(cur_r, 6, 0)
    c6.alignment, c6.number_format = ALIGN_R, "#,##0"
    ws.cell(cur_r, 7, "Kích hoạt khi tổng 4 nhóm chính >= 80đ").font = FONT_N
    for col_i in range(1, 8):
        ws.cell(cur_r, col_i).border = BORDER_ALL
    cur_r += 1

    # Total score & soft pool row
    total_r = cur_r
    ws.row_dimensions[cur_r].height = 24
    ws.cell(cur_r, 1, "TỔNG CỘNG").font = FONT_B
    c2 = ws.cell(cur_r, 2, f"=SUM(B{sum_start}:B{sum_main_end})")
    c2.font, c2.alignment = FONT_B, ALIGN_C
    c3 = ws.cell(cur_r, 3, f"=SUM(C{sum_start}:C{sum_main_end})")
    c3.font, c3.alignment, c3.number_format = FONT_B, ALIGN_C, "0%"
    c4 = ws.cell(cur_r, 4, f"=SUM(D{sum_start}:D{bonus_sum_r})")
    c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.0"
    c5 = ws.cell(cur_r, 5, f"=SUM(E{sum_start}:E{bonus_sum_r})")
    c5.font, c5.alignment, c5.number_format = FONT_RED_B, ALIGN_C, "0.0"
    c6 = ws.cell(cur_r, 6, f"=SUM(F{sum_start}:F{sum_main_end})")
    c6.font, c6.alignment, c6.number_format = FONT_B, ALIGN_R, "#,##0"
    ws.cell(cur_r, 7, "100đ = đủ quỹ mềm; >100đ = tăng thưởng; <100đ = giảm tương ứng").font = FONT_N
    for col_i in range(1, 8):
        ws.cell(cur_r, col_i).fill = FILL_SUBTOT
        ws.cell(cur_r, col_i).border = BORDER_TOT
    cur_r += 1

    # Gate row
    gate_r = cur_r
    ws.row_dimensions[cur_r].height = 24
    ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=3)
    ws.cell(cur_r, 1, "CỔNG CHẶN LỖI NGHIÊM TRỌNG? (Nhập 'Có' / 'Không')").font = FONT_B
    c4 = ws.cell(cur_r, 4, "Không")
    c4.font, c4.alignment, c4.fill = FONT_IN, ALIGN_C, FILL_INPUT
    c5 = ws.cell(cur_r, 5, f'=IF(OR(D{cur_r}="Có",E{total_r}<60),0.5,1)')
    c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.0"
    ws.cell(cur_r, 6, "Lương mềm thực lĩnh:").font = FONT_B
    ws.cell(cur_r, 6).alignment = ALIGN_R
    c7 = ws.cell(cur_r, 7, f"=ROUND(F{total_r}*(E{total_r}/100)*E{cur_r},-3)")
    c7.font, c7.alignment, c7.number_format = FONT_RED_B, ALIGN_R, "#,##0"
    for col_i in range(1, 8):
        ws.cell(cur_r, col_i).border = BORDER_ALL
    cur_r += 1

    # Final monthly income row (pulls base salary directly from Sheet 1!)
    income_r = cur_r
    ws.row_dimensions[cur_r].height = 26
    ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=5)
    ws.cell(cur_r, 1, "TỔNG THU NHẬP DỰ KIẾN (LƯƠNG CỨNG TỪ SHEET 1 + LƯƠNG MỀM KPI)").font = FONT_B
    c6 = ws.cell(cur_r, 6, f"={s1_base_ref}")
    c6.font, c6.alignment, c6.number_format = FONT_B, ALIGN_R, "#,##0"
    c7 = ws.cell(cur_r, 7, f"=F{cur_r}+G{gate_r}")
    c7.font, c7.alignment, c7.number_format = FONT_RED_B, ALIGN_R, "#,##0"
    for col_i in range(1, 8):
        ws.cell(cur_r, col_i).fill = FILL_TOTAL
        ws.cell(cur_r, col_i).border = BORDER_TOT

    ws.freeze_panes = "C4"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    return {
        "A": slot_rows["A"],
        "B2": slot_rows["B2"],
        "B1": slot_rows["B1"],
        "C": slot_rows["C"],
        "total_r": total_r,
        "gate_r": gate_r,
    }


def rebuild_workbook() -> Path:
    # 1. Đọc giữ nguyên sheet 01_Quy_Chuan_Va_26_Lop_NH từ file hiện tại
    old_wb = openpyxl.load_workbook(XLSX_PATH, data_only=False)
    ref_sheet_name = "01_Quy_Chuan_Va_26_Lop_NH"
    ref_data: list[list[Any]] = []
    ref_widths: dict[int, float] = {}
    if ref_sheet_name in old_wb.sheetnames:
        old_ref = old_wb[ref_sheet_name]
        for r in range(1, old_ref.max_row + 1):
            ref_data.append([old_ref.cell(r, c).value for c in range(1, old_ref.max_column + 1)])
        for c in range(1, old_ref.max_column + 1):
            w = old_ref.column_dimensions[get_column_letter(c)].width
            if w:
                ref_widths[c] = w

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "00_Tong_Quan_Luong_7NS"

    # Copy sheet 01_Quy_Chuan_Va_26_Lop_NH vào vị trí thứ 2
    ws_ref = wb.create_sheet(title=ref_sheet_name)
    for r_idx, row_vals in enumerate(ref_data, start=1):
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws_ref.cell(r_idx, c_idx, val)
            if r_idx == 1:
                cell.font = FONT_TITLE
                cell.fill = FILL_TITLE
            elif r_idx == 4:
                cell.font = FONT_HDR
                cell.fill = FILL_HDR
                cell.alignment = ALIGN_C
            else:
                cell.font = FONT_N
                cell.border = BORDER_ALL
    for c_idx, w in ref_widths.items():
        ws_ref.column_dimensions[get_column_letter(c_idx)].width = w

    # 2. Tạo 7 sheet cá nhân (5 Chính thức -> 2 Thử việc ở cuối)
    specs = _staff_specs()
    refs_map: list[tuple[dict[str, Any], int, dict[str, int]]] = []
    for idx, sp in enumerate(specs):
        s1_row = 5 + idx
        row_refs = _build_staff_sheet(wb, sp, s1_row=s1_row)
        refs_map.append((sp, s1_row, row_refs))

    # 3. Dựng Sheet 1 (`00_Tong_Quan_Luong_7NS`) đồng bộ 2 chiều
    s1_widths = [8, 24, 42, 12, 16, 15, 16, 13, 13, 13, 13, 14, 12, 14, 17]
    for i, w in enumerate(s1_widths, start=1):
        ws1.column_dimensions[get_column_letter(i)].width = w

    ws1.merge_cells("A1:O1")
    ws1["A1"] = "TỔNG QUAN CƠ CẤU LƯƠNG & KPI PHÒNG VẬN HÀNH – QLĐT (07 NHÂN SỰ · CHUẨN FORM HR 2027)"
    ws1["A1"].font = FONT_TITLE
    ws1["A1"].fill = FILL_TITLE
    ws1["A1"].alignment = ALIGN_L
    ws1.row_dimensions[1].height = 30

    ws1.merge_cells("A2:O2")
    ws1["A2"] = (
        "Lương cứng đồng loạt: 5.310.000 đ | Quỹ chuẩn 100% KPI: 75.000.000 đ | "
        "Đồng bộ 2 chiều với 7 Phiếu cá nhân (5 Chính thức trước · 2 Thử việc ở cuối) | "
        "Sản lượng lớp/SV tăng giảm tuyến tính (vượt tối đa 120%)."
    )
    ws1["A2"].font = FONT_SUB
    ws1["A2"].fill = FILL_SUB
    ws1["A2"].alignment = ALIGN_L
    ws1.row_dimensions[2].height = 22

    headers_s1 = [
        "Mã NS",
        "Họ và tên",
        "Vai trò phụ trách",
        "Thử việc?",
        "Thu nhập mục tiêu (100%)",
        "Lương cứng (HR)",
        "Lương mềm mục tiêu",
        "Điểm Nghiệp vụ lõi",
        "Điểm Chất lượng / ĐRa",
        "Điểm Ứng dụng AI",
        "Điểm Phối hợp (5%)",
        "Tổng điểm KPI",
        "Hệ số Cổng chặn",
        "Thưởng nóng / Khác",
        "THỰC LĨNH THÁNG",
    ]
    ws1.row_dimensions[4].height = 30
    for c, h in enumerate(headers_s1, start=1):
        cell = ws1.cell(4, c, h)
        cell.font = FONT_HDR
        cell.fill = FILL_HDR
        cell.alignment = ALIGN_C
        cell.border = BORDER_ALL

    for sp, r, rmap in refs_map:
        sh = f"'{sp['sheet']}'"
        ws1.row_dimensions[r].height = 24
        is_prob = sp["probation"] == "Có"
        row_fill = FILL_PROB if is_prob else None

        vals = [
            sp["code"],
            sp["name"],
            sp["role"],
            sp["probation"],
            sp["target_salary"],
            BASE_SALARY,
            f"=E{r}-F{r}",
            f"={sh}!E{rmap['A']}",
            f"={sh}!E{rmap['B2']}",
            f"={sh}!E{rmap['B1']}",
            f"={sh}!E{rmap['C']}",
            f"={sh}!E{rmap['total_r']}",
            f"={sh}!E{rmap['gate_r']}",
            0,
            f'=IF(D{r}="Có",ROUND(E{r}*0.85+N{r},-3),F{r}+{sh}!G{rmap["gate_r"]}+N{r})',
        ]
        for c, v in enumerate(vals, start=1):
            cell = ws1.cell(r, c, v)
            cell.border = BORDER_ALL
            if row_fill:
                cell.fill = row_fill
            if c in (1, 4):
                cell.font, cell.alignment = FONT_B, ALIGN_C
            elif c in (2, 3):
                cell.font, cell.alignment = (FONT_B if c == 2 else FONT_N), ALIGN_L
            elif c in (5, 6, 7, 14, 15):
                cell.font = FONT_RED_B if c == 15 else (FONT_IN if c in (5, 6, 14) else FONT_N)
                cell.alignment = ALIGN_R
                cell.number_format = "#,##0"
            elif c in (8, 9, 10, 11, 12, 13):
                cell.font = FONT_B if c == 12 else FONT_N
                cell.alignment = ALIGN_C
                cell.number_format = "0.0"

    # Row 12: Total
    tot_r = 12
    ws1.row_dimensions[tot_r].height = 28
    ws1.cell(tot_r, 1, "TỔNG").font = FONT_B
    ws1.cell(tot_r, 1).alignment = ALIGN_C
    ws1.merge_cells(f"B{tot_r}:D{tot_r}")
    ws1.cell(tot_r, 2, "TỔNG QUỸ LƯƠNG PHÒNG VẬN HÀNH – QLĐT (07 NHÂN SỰ)").font = FONT_B
    for col_idx, formula, fmt in [
        (5, "=SUM(E5:E11)", "#,##0"),
        (6, "=SUM(F5:F11)", "#,##0"),
        (7, "=SUM(G5:G11)", "#,##0"),
        (12, "=AVERAGE(L5:L11)", "0.0"),
        (14, "=SUM(N5:N11)", "#,##0"),
        (15, "=SUM(O5:O11)", "#,##0"),
    ]:
        cell = ws1.cell(tot_r, col_idx, formula)
        cell.font = FONT_RED_B if col_idx == 15 else FONT_B
        cell.alignment = ALIGN_C if col_idx == 12 else ALIGN_R
        cell.number_format = fmt
    for c in range(1, 16):
        ws1.cell(tot_r, c).fill = FILL_TOTAL
        ws1.cell(tot_r, c).border = BORDER_TOT

    ws1.freeze_panes = "C5"
    ws1.page_setup.orientation = ws1.ORIENTATION_LANDSCAPE
    ws1.page_setup.fitToWidth = 1
    ws1.page_setup.fitToHeight = 1
    ws1.sheet_properties.pageSetUpPr.fitToPage = True

    wb.save(XLSX_PATH)
    return XLSX_PATH


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = rebuild_workbook()
    print(f"OK REBUILT: {p} ({p.stat().st_size:,} bytes)")
