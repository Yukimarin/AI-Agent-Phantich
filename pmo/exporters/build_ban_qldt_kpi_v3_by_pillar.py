"""Sinh 2 Bản Excel Đánh giá Hiệu suất Ban QLĐT — Chuẩn Form Trung tâm Đào tạo Rikkei Education (Chi tiết 7–9 đầu việc cụ thể/người · 100% tiếng Việt quản trị · Tỷ trọng tròn 5% · 0% Lương).

Đầu ra:
  1. `KPI_BanQLDT_Chuan_Form_Rikkei_Ban_Trinh_GDDT.xlsx` — Bản trình GĐĐT (có cột Rank đề xuất & Sheet Khung Rank, 0% lương).
  2. `KPI_BanQLDT_Chuan_Form_Rikkei_Ban_Gui_Nhan_Su.xlsx` — Bản gửi Nhân sự hàng tháng (ẩn Rank nội bộ).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pmo.config import ROOT

OUT_DIR = ROOT / "output" / "02_qldt_ops" / "kpi_excel"
OUT_DIRECTOR = OUT_DIR / "KPI_BanQLDT_Chuan_Form_Rikkei_Ban_Trinh_GDDT.xlsx"
OUT_STAFF = OUT_DIR / "KPI_BanQLDT_Chuan_Form_Rikkei_Ban_Gui_Nhan_Su.xlsx"

# === GIAO DIỆN CHUẨN FORM TRUNG TÂM ĐÀO TẠO RIKKEI (#3B5F90 STEEL BLUE) ===
THIN = Side(border_style="thin", color="D0D7DE")
MED_BLUE = Side(border_style="medium", color="3B5F90")
BORDER_CELL = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
BORDER_TOT = Border(left=THIN, right=THIN, top=MED_BLUE, bottom=MED_BLUE)

FILL_HDR = PatternFill("solid", fgColor="3B5F90")
FILL_HDR_AI = PatternFill("solid", fgColor="2563EB")
FILL_ROW_ALT = PatternFill("solid", fgColor="F8FAFC")
FILL_WHITE = PatternFill("solid", fgColor="FFFFFF")
FILL_INPUT = PatternFill("solid", fgColor="FEF9C3")
FILL_SUBTOT = PatternFill("solid", fgColor="EEF2F7")
FILL_TOTAL = PatternFill("solid", fgColor="DBEAFE")
FILL_MGR_ROW = PatternFill("solid", fgColor="FFFBEB")

FONT_TITLE = Font(name="Calibri", size=15, bold=True, color="1E3A5F")
FONT_SUB = Font(name="Calibri", size=10.5, italic=True, color="64748B")
FONT_GRP = Font(name="Calibri", size=12, bold=True, color="1E3A5F")
FONT_GRP_AI = Font(name="Calibri", size=12, bold=True, color="1D4ED8")
FONT_HDR = Font(name="Calibri", size=10.5, bold=True, color="FFFFFF")
FONT_B = Font(name="Calibri", size=10, bold=True, color="1E293B")
FONT_N = Font(name="Calibri", size=10, bold=False, color="334155")
FONT_IN = Font(name="Calibri", size=10.5, bold=True, color="1D4ED8")
FONT_TOT = Font(name="Calibri", size=11, bold=True, color="1E3A5F")

ALIGN_C = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_L = Alignment(horizontal="left", vertical="center", wrap_text=True)


def _it(name: str, w: float, m1: str, m2: str, m3: str, m4: str, m5: str) -> dict[str, Any]:
    return {"name": name, "w": w, "m1": m1, "m2": m2, "m3": m3, "m4": m4, "m5": m5}


# === ĐỊNH NGHĨA CHI TIẾT 7–9 ĐẦU CÔNG VIỆC CỤ THỂ CHO TỪNG NHÂN SỰ (100% TRÒN 5% · KHÔNG LẪN VIỆC) ===
STAFF_ROSTER: list[dict[str, Any]] = [
    {
        "name": "Nguyễn Xuân Bách",
        "position": "Quản lý Ban QLĐT",
        "system": "Cả 2 hệ (HN & HCM)",
        "rank": "Senior 2 / Q.TP",
        "is_manager": True,
        "assign_display": {"QLDT": 0.45, "KHAO_THI": 0.15, "CSKH": 0.20, "AI": 0.20},
        "sections": [
            (
                "NHÓM I: QUẢN LÝ CHẤT LƯỢNG ĐÀO TẠO 2 HỆ (PTIT & NGẮN HẠN)",
                False,
                [
                    _it("1. Chất lượng chuyên cần & Đủ ĐK dự thi Hệ PTIT\n(Tỷ lệ trung bình các lớp đang học)", 0.15,
                        "< 78% đủ ĐK thi\nnhiều lớp báo động", "78% – 82%\nđủ ĐK dự thi", "83% – 87%\nđủ ĐK dự thi", "88% – 92%\nđủ ĐK dự thi", ">= 93% đủ ĐK thi\nổn định toàn khối"),
                    _it("2. Tiến độ & Chất lượng hoàn thành Hệ Ngắn hạn\n(Tỷ lệ lớp đúng tiến độ & hoàn thành Module)", 0.10,
                        "< 75% lớp đúng tiến độ\nnhiều lớp chậm/trống GV", "75% – 81% lớp\nđúng tiến độ", "82% – 87% lớp\nđúng tiến độ", "88% – 93% lớp\nđúng tiến độ", ">= 94% lớp đúng tiến độ\n0 lớp trống GV"),
                    _it("3. Kiểm soát tỷ lệ Duy trì & Kéo giảm Bảo lưu/Thôi học\n(Tỷ lệ rơi rụng kiểm soát được toàn khối)", 0.10,
                        "Tỷ lệ bảo lưu/bỏ học\ntăng mạnh > 3%", "Tăng nhẹ 1–3%\nchưa kiểm soát tốt", "Giữ ổn định\nso với kỳ trước", "Giảm 1–2%\ncứu nguy sớm tốt", "Giảm > 2% rõ rệt\nđạt mục tiêu BGĐ"),
                ],
            ),
            (
                "NHÓM II: ĐIỀU HÀNH VẬN HÀNH, QUY TRÌNH & ĐỘI NGŨ",
                False,
                [
                    _it("4. Hiệu suất hoàn thành KPI của đội ngũ tuyến dưới\n(Tỷ lệ nhân sự Ban QLĐT đạt KPI >= 3,5/5,0)", 0.15,
                        "< 60% nhân sự\nđạt chuẩn KPI", "60% – 74% nhân sự\nđạt chuẩn KPI", "75% – 84% nhân sự\nđạt chuẩn KPI", "85% – 94% nhân sự\nkèm tốt nhân sự mới", ">= 95% nhân sự đạt KPI\nnâng rõ năng lực phòng"),
                    _it("5. Xây dựng & Chuẩn hóa Quy định, Quy trình Đào tạo\n(Quy chế vận hành, khảo thí, bảo lãnh, CSKH)", 0.10,
                        "Thiếu quy trình\nvận hành sự vụ", "Quy trình rời rạc\nchưa đồng bộ 2 hệ", "Ban hành đủ quy trình\ncốt lõi đúng hạn", "Chuẩn hóa đồng bộ 2 hệ\náp dụng trơn tru", "Quy trình tinh gọn\n0 vướng mắc thực tế"),
                    _it("6. Hệ thống Báo cáo Điều hành trình Ban Giám đốc\n(Độ chính xác số liệu & tiến độ báo cáo ngày/tuần/tháng)", 0.10,
                        "Sai số liệu lớn\nhoặc trễ báo cáo > 3 lần", "Còn lệch số liệu\ntrễ 2–3 lần/tháng", "Đúng hạn cơ bản\nsai sót nhỏ", "100% đúng hạn\nsố liệu khớp LMS/Master", "100% tự động, chính xác\nhỗ trợ BGĐ ra quyết định"),
                    _it("7. Phối hợp liên phòng ban & Xử lý sự vụ phát sinh\n(Với Trung tâm ĐT, Tuyển sinh, Kế toán, Đối tác)", 0.10,
                        "Để sự vụ kéo dài\ngây ảnh hưởng uy tín", "Phối hợp chậm\ncần BGĐ đôn đốc", "Xử lý ổn định\ncác sự vụ phát sinh", "Chủ động phối hợp\ngiải quyết gọn trong 24h", "Điều phối mượt mà\n0 khiếu nại liên phòng"),
                ],
            ),
            (
                "NHÓM III: ỨNG DỤNG AI NÂNG CAO CHẤT LƯỢNG CÔNG VIỆC",
                True,
                [
                    _it("8. Xây dựng công cụ tự động hóa báo cáo & cảnh báo sớm\n(Giảm thao tác thủ công cho toàn Ban QLĐT)", 0.10,
                        "Chưa triển khai\ntự động hóa", "Thử nghiệm nhỏ lẻ\nchưa ổn định", "Vận hành cơ bản\ngiảm 15–20% giờ tay", "Vận hành ổn định\ngiảm >= 30% giờ thủ công", "Tự động hóa >= 80% việc lặp\n0 lỗi công thức"),
                    _it("9. Đào tạo & Chuyển giao ứng dụng AI cho đội ngũ\n(Tỷ lệ nhân sự trong phòng biết dùng công cụ AI)", 0.10,
                        "Chưa hướng dẫn\nnhân sự sử dụng", "< 50% nhân sự\náp dụng được", "50% – 70% nhân sự\nsử dụng cơ bản", "80% – 90% nhân sự\nvận hành thành thạo", "100% nhân sự dùng tốt\ncó cải tiến định kỳ"),
                ],
            ),
        ],
    },
    {
        "name": "Mai Xuân Chinh",
        "position": "Chuyên viên Khảo thí & TKB",
        "system": "Cả 2 hệ (HN & HCM)",
        "rank": "Junior 3",
        "is_manager": False,
        "assign_display": {"QLDT": 0.35, "KHAO_THI": 0.45, "CSKH": 0.00, "AI": 0.20},
        "sections": [
            (
                "NHÓM I: KHẢO THÍ (PTIT & HỆ NGẮN HẠN)",
                False,
                [
                    _it("1. Lập kế hoạch & Công bố lịch thi đúng hạn\n(Thi kết thúc môn PTIT & thi Module Ngắn hạn)", 0.15,
                        "Công bố trễ > 3 đợt\nhoặc sai lịch thi", "Trễ 2–3 đợt\ncòn phải đổi lịch", "Trễ nhẹ 1 đợt\nxử lý kịp thời", "100% đúng hạn\ntrước T-3 ngày", "100% chủ động sớm\n0 lần đổi lịch do lỗi chủ quan"),
                    _it("2. Tổ chức ca thi, Phòng thi & Danh sách dự thi\n(Đảm bảo đủ phòng, giám thị & đúng danh sách thi)", 0.15,
                        "Xảy ra sự cố ca thi\nhoặc sót SV đủ ĐK", "2–3 lỗi danh sách\nhoặc thiếu phòng", "Đạt chuẩn cơ bản\n1 lỗi nhỏ xử lý ngay", "100% ca thi suôn sẻ\ndanh sách chính xác", "100% chuẩn xác, 0 sự cố\n0 khiếu nại khảo thí"),
                    _it("3. Tổng hợp, đối soát & Trả kết quả thi đúng hạn\n(Chốt điểm lên hệ thống theo đúng SLA)", 0.15,
                        "Chậm trả điểm > 5 ngày\nhoặc sai điểm", "Chậm 3–4 ngày\nnhập sót điểm", "Trả điểm cơ bản\ntrễ nhẹ 1–2 lớp", "100% đúng hạn SLA\n<= 3 ngày làm việc", "Trả điểm sớm hơn SLA\nchính xác 100%"),
                ],
            ),
            (
                "NHÓM II: HỌC LẠI, THI LẠI & SẮP XẾP THỜI KHÓA BIỂU",
                False,
                [
                    _it("4. Tổ chức Thi lại & Ghép lớp Học lại đúng quy định\n(Lập danh sách, thông báo & xếp lớp học lại)", 0.15,
                        "Bỏ sót SV học lại\nkhông mở lớp kịp", "Chậm ghép lớp\n> 15% SV tồn đọng", "85% – 94% SV được\nxếp lịch đúng hạn", "95% – 99% đúng hạn\nquy trình rõ ràng", "100% xử lý dứt điểm\nkhông để SV tồn đọng"),
                    _it("5. Sắp xếp TKB & Điều phối giảng đường 2 hệ\n(Đảm bảo không trùng phòng, không trùng lịch GV)", 0.15,
                        "Trùng phòng/GV > 3 lần\nảnh hưởng giờ học", "Còn 2–3 lỗi trùng\nphải đổi phòng gấp", "Còn 1 lỗi nhỏ\nxử lý trong ngày", "100% không trùng\ncông bố TKB đúng hạn", "Tối ưu phòng & tải GV\n0 sự cố xếp lịch"),
                    _it("6. Cập nhật điều chỉnh lịch học phát sinh lên hệ thống\n(Đổi ca, bù buổi, lịch nghỉ lễ kịp thời)", 0.05,
                        "Quên cập nhật\ngây hiểu nhầm lớp", "Cập nhật chậm\nsau > 24h", "Cập nhật trong 24h\nđạt yêu cầu cơ bản", "Cập nhật trong 4h\nthông báo đủ các bên", "Cập nhật tức thì\n100% đồng bộ LMS"),
                ],
            ),
            (
                "NHÓM III: ỨNG DỤNG AI NÂNG CAO CHẤT LƯỢNG CÔNG VIỆC",
                True,
                [
                    _it("7. Ứng dụng AI tự động hóa xếp lịch & lọc danh sách thi\n(Cắt giảm thao tác thủ công trên Excel/LMS)", 0.10,
                        "Làm thủ công 100%\nkhông dùng AI", "Thử nghiệm rời rạc\nchưa hiệu quả", "Dùng AI cơ bản\ngiảm 15–25% giờ tay", "Thuần thục AI\ngiảm >= 30% giờ, 0 lỗi", "Tự động hóa >= 80%\ngiảm >= 40% thời gian"),
                    _it("8. Đề xuất cải tiến quy trình Khảo thí & TKB\n(Đánh giá theo chu kỳ Quý)", 0.10,
                        "Không có đề xuất\ncải tiến", "Mới nêu ý tưởng\nchưa áp dụng", "Phối hợp chuẩn hóa\ntài liệu quy trình", "Có 01 cải tiến AI\náp dụng hiệu quả", ">= 02 cải tiến nhân rộng\ngiảm rõ sai sót"),
                ],
            ),
        ],
    },
    {
        "name": "Nguyễn Thị Ngọc Ánh",
        "position": "Chuyên viên VH & CSKH Ngắn hạn",
        "system": "Hệ Ngắn hạn",
        "rank": "Junior 1",
        "is_manager": False,
        "assign_display": {"QLDT": 0.55, "KHAO_THI": 0.00, "CSKH": 0.25, "AI": 0.20},
        "sections": [
            (
                "NHÓM I: VẬN HÀNH & CHẤT LƯỢNG HỆ NGẮN HẠN",
                False,
                [
                    _it("1. Tổ chức Khai giảng, Mở lớp & Cập nhật TKB tổng\n(Đảm bảo đủ GV/Mentor, phòng/link & thông tin lớp)", 0.10,
                        "Để trống GV khai giảng\nhoặc sai thông tin lớp", "Chuẩn bị gấp\ncòn 2–3 thiếu sót", "90% lớp khai giảng\nđúng quy trình", "100% đúng hạn\n0 lớp trống GV", "100% chỉn chu, chuyên nghiệp\nkhai giảng đúng kế hoạch"),
                    _it("2. Theo dõi điểm danh, Tiến độ Module & Kỷ luật lớp\n(Đôn đốc GV/Mentor dạy đúng lộ trình 55 lớp)", 0.15,
                        "Mất kiểm soát tiến độ\nnhiều buổi không điểm danh", "Cập nhật trễ > 3 lần\nchậm nhắc lớp", "Đạt chuẩn cơ bản\ntrễ nhẹ 1–2 lần", "100% cập nhật đúng hạn\nkiểm soát sát tiến độ", "Chủ động cảnh báo sớm\n0 lớp trượt tiến độ"),
                    _it("3. Tổng hợp Chấm công Giảng viên / Mentor Ngắn hạn\n(Đối soát TKB tổng, gửi xác nhận đúng hạn hàng tháng)", 0.10,
                        "Sai sót giờ công nhiều\nhoặc trễ kỳ thanh toán", "Còn 2–3 sai lệch công\nphải điều chỉnh", "Đúng hạn, còn 1 lỗi\nnhỏ xử lý kịp", "100% chính xác\nđúng hạn kỳ công", "100% tự động đối soát\n0 sai sót & 0 khiếu nại"),
                    _it("4. Kiểm soát tỷ lệ Hoàn thành khóa & Tốt nghiệp\n(Đôn đốc học viên hoàn thành bài tập, bảo vệ cuối khóa)", 0.15,
                        "< 75% học viên\nhoàn thành đúng hạn", "75% – 80% hoàn thành\nnhiều HV nợ đầu ra", "81% – 85% hoàn thành\nđạt mức chuẩn", "86% – 91% hoàn thành\nkéo tốt nhóm nợ ĐK", ">= 92% hoàn thành\nđầu ra vượt mục tiêu"),
                    _it("5. Kỷ luật báo cáo định kỳ & Phối hợp nội bộ\n(Báo cáo tuần/tháng, phối hợp Tuyển sinh & Khảo thí)", 0.05,
                        "Trễ báo cáo > 3 lần\nthiếu phối hợp", "Trễ 2 lần/tháng\ncần nhắc nhở", "Đúng hạn cơ bản\nphối hợp ổn", "100% đúng hạn\nphối hợp chủ động", "Báo cáo sắc nét\nphối hợp xuất sắc"),
                ],
            ),
            (
                "NHÓM II: CHĂM SÓC & TRẢI NGHIỆM HỌC VIÊN NGẮN HẠN",
                False,
                [
                    _it("6. Kèm sát học viên yếu/vắng & Giảm bỏ học giữa khóa\n(Chủ động liên hệ ngay từ Module 1–2)", 0.15,
                        "Tỷ lệ bỏ học > 15%\nchỉ xử lý khi HV nghỉ", "Bỏ học 12% – 15%\nchăm sóc còn chậm", "Bỏ học 9% – 11%\nđạt chuẩn liên hệ", "Bỏ học 6% – 8%\ncứu nguy sớm tốt", "Bỏ học < 6%\nkéo HV bảo lưu quay lại"),
                    _it("7. Xử lý phản hồi học viên & Điểm hài lòng (CSAT)\n(Giải quyết vướng mắc trong 24h & khảo sát cuối môn)", 0.10,
                        "CSAT < 3,6/5,0\ncó khiếu nại lên BGĐ", "CSAT 3,6 – 3,9/5,0\nphản hồi còn trễ", "CSAT 4,0 – 4,1/5,0\n>= 85% đúng SLA", "CSAT 4,2 – 4,5/5,0\n>= 95% xong trong 24h", "CSAT >= 4,6/5,0\n100% đúng SLA, 0 leo thang"),
                ],
            ),
            (
                "NHÓM III: ỨNG DỤNG AI NÂNG CAO CHẤT LƯỢNG CÔNG VIỆC",
                True,
                [
                    _it("8. Ứng dụng AI vào chấm công, báo cáo & nhắc lịch HV\n(Giảm giờ thao tác thủ công hàng tháng)", 0.10,
                        "Không dùng AI\nlàm thủ công 100%", "Dùng rời rạc\nchưa giảm giờ làm", "Dùng AI cơ bản\ngiảm 15–25% giờ tay", "Thuần thục AI\ngiảm >= 30% giờ, 0 lỗi", "Tự động >= 80% việc lặp\ngiảm >= 40% thời gian"),
                    _it("9. Sáng kiến cải tiến vận hành & CSKH Ngắn hạn\n(Đánh giá theo chu kỳ Quý)", 0.10,
                        "Không có đóng góp\ncải tiến", "Mới nêu ý tưởng\nchưa triển khai", "Phối hợp chuẩn hóa\nquy trình ngắn hạn", "Có 01 cải tiến AI\náp dụng hiệu quả", ">= 02 cải tiến nhân rộng\ncho cả nhóm Ngắn hạn"),
                ],
            ),
        ],
    },
    {
        "name": "Nguyễn Thị Anh Thơ",
        "position": "Chủ trì CSKH & Trải nghiệm SV",
        "system": "Cả 2 hệ (Trọng tâm PTIT)",
        "rank": "Senior 1 / Junior 1",
        "is_manager": False,
        "assign_display": {"QLDT": 0.20, "KHAO_THI": 0.00, "CSKH": 0.60, "AI": 0.20},
        "sections": [
            (
                "NHÓM I: CHĂM SÓC & GIỮ CHÂN SINH VIÊN (TUYẾN 2 & HỆ THỐNG)",
                False,
                [
                    _it("1. Xây dựng & Vận hành quy chuẩn Trải nghiệm SV\n(Kịch bản CSKH, quy trình tiếp nhận & chăm sóc định kỳ)", 0.15,
                        "Chưa có kịch bản chuẩn\nlàm việc cảm tính", "Quy trình sơ sài\nkhó áp dụng rộng", "Ban hành đủ kịch bản\ncơ bản đúng hạn", "Vận hành đồng bộ\nphối hợp mượt Tuyến 1", "Hệ thống CSKH bài bản\nnâng rõ hình ảnh đào tạo"),
                    _it("2. Tư vấn cứu nguy SV Tầng Đỏ / Nguy cơ Bảo lưu – Thôi học\n(Tỷ lệ cứu nguy thành công — Save Rate)", 0.20,
                        "Save Rate < 50%\nbảo lưu/bỏ học tăng", "Save Rate 50% – 59%\ncan thiệp còn trễ", "Save Rate 60% – 69%\nđạt mức tiêu chuẩn", "Save Rate 70% – 79%\nkéo giảm rõ rơi rụng", "Save Rate >= 80%\ngiảm sâu bảo lưu/thôi học"),
                    _it("3. Chăm sóc & Thúc đẩy SV Bảo lưu quay lại học\n(Tỷ lệ tái nhập học đúng cam kết từng kỳ)", 0.10,
                        "Không theo dõi\nSV bảo lưu mất liên lạc", "Liên hệ rời rạc\ntỷ lệ quay lại < 20%", "Liên hệ đủ 100% DS\ntỷ lệ quay lại 20–35%", "Chăm sóc định kỳ tốt\ntỷ lệ quay lại 36–50%", "Tỷ lệ quay lại > 50%\nhồ sơ theo dõi chặt chẽ"),
                    _it("4. Tiếp nhận & Xử lý phản hồi SV / Phụ huynh (Tuyến 2)\n(Giải quyết dứt điểm kiến nghị khó trong 24–48h)", 0.15,
                        "Để phản hồi kéo dài\ngây bức xúc lên BGĐ", "Xử lý chậm > 48h\ncòn phản hồi lặp lại", ">= 85% xử lý đúng hạn\nđạt chuẩn cơ bản", ">= 95% xử lý gọn\ntrong 24–48h, 0 leo thang", "100% xử lý thấu đáo\nchuyển hóa hài lòng tốt"),
                ],
            ),
            (
                "NHÓM II: KHẢO SÁT TRẢI NGHIỆM & PHỐI HỢP HỌC VỤ",
                False,
                [
                    _it("5. Tổ chức Khảo sát hài lòng (CSAT) & Phân tích nguyên nhân\n(Định kỳ cuối môn/quý & đề xuất cải tiến chất lượng)", 0.10,
                        "Không tổ chức khảo sát\nhoặc tỷ lệ phản hồi < 30%", "Tổ chức chậm\nchỉ thống kê thô", "Đủ khảo sát định kỳ\nphản hồi >= 60%", "Phản hồi >= 75%, phân tích\nrõ nguyên nhân gốc", "CSAT >= 4,4/5,0, đề xuất\nhành động cải tiến sát thực"),
                    _it("6. Phối hợp chuẩn hóa Dữ liệu cảnh báo sớm & Báo cáo\n(Gắn 4 mã nguyên nhân rơi rụng, báo cáo tháng cho BGĐ)", 0.10,
                        "Dữ liệu thiếu mã\nkhông rõ nguyên nhân", "Cập nhật thiếu\nchậm báo cáo", "Cập nhật đủ 85%\nđúng hạn cơ bản", "100% SV nghỉ có mã\nnguyên nhân rõ ràng", "Báo cáo phân tích sâu\ngiúp phòng ngừa từ sớm"),
                ],
            ),
            (
                "NHÓM III: ỨNG DỤNG AI NÂNG CAO CHẤT LƯỢNG CÔNG VIỆC",
                True,
                [
                    _it("7. Ứng dụng AI lọc sớm SV nguy cơ & tổng hợp khảo sát\n(Khai thác danh sách cảnh báo trước 2–4 tuần)", 0.10,
                        "Không dùng AI\nchỉ chờ đơn xin nghỉ", "Dùng rời rạc\nchưa chủ động", "Khai thác AI cơ bản\ngiảm 15–25% giờ tay", "Khai thác tốt Radar AI\ncan thiệp sớm 2 tuần", "Tự động phân loại phản hồi\n& cảnh báo sớm xuất sắc"),
                    _it("8. Sáng kiến AI cá nhân hóa CSKH & Trải nghiệm SV\n(Đánh giá theo chu kỳ Quý)", 0.10,
                        "Không có đề xuất\ncải tiến", "Mới nêu ý tưởng\nchưa triển khai", "Đóng góp chuẩn hóa\nkịch bản CSKH", "Có 01 sáng kiến AI\náp dụng hiệu quả", ">= 02 sáng kiến nhân rộng\nnâng rõ chỉ số CSAT"),
                ],
            ),
        ],
    },
    {
        "name": "Trần Thị Mỹ Phước",
        "position": "Chuyên viên QLĐT & VH PTIT HCM",
        "system": "Hệ PTIT · HCM",
        "rank": "Junior 2",
        "is_manager": False,
        "assign_display": {"QLDT": 0.55, "KHAO_THI": 0.00, "CSKH": 0.25, "AI": 0.20},
        "sections": [
            (
                "NHÓM I: VẬN HÀNH & QUẢN LÝ CHẤT LƯỢNG PTIT HCM",
                False,
                [
                    _it("1. Kiểm soát chuyên cần, BTVN & E-Learning lớp HCM\n(Cập nhật & đôn đốc kỷ luật học tập hằng ngày)", 0.15,
                        "Trễ theo dõi > 3 lần\nnhiều lớp báo động đỏ", "Còn 2–3 lần trễ\nđôn đốc chưa đều", "Đạt chuẩn theo dõi\ncơ bản hằng ngày", "100% đúng hạn\nkéo giảm vi phạm CC/BT", "Chủ động kiểm soát sát\nnhiều lớp đạt Chuẩn mực"),
                    _it("2. Theo dõi & Nâng cao tỷ lệ SV đủ ĐK dự thi tại HCM\n(So với mục tiêu môn học & mốc dự báo)", 0.15,
                        "< 78% SV đủ ĐK thi\ncác lớp phụ trách", "78% – 82% SV\nđủ ĐK dự thi", "83% – 87% SV\nđủ ĐK dự thi", "88% – 92% SV\nđủ ĐK dự thi", ">= 93% SV đủ ĐK thi\nvượt mục tiêu cơ sở"),
                    _it("3. Đối soát hồ sơ học vụ (Master – LMS) & Đơn bảo lãnh HCM\n(Đảm bảo trạng thái SV sạch & hồ sơ bảo lãnh đúng hạn)", 0.10,
                        "Lệch hồ sơ > 5%\nhoặc sót đơn bảo lãnh", "Lệch 3% – 5%\nxử lý đơn chậm", "Lệch 2% – 3%\nđúng hạn cơ bản", "Lệch < 2%, 100% đơn\nbảo lãnh đúng 16:30 T-1", "Dữ liệu sạch tuyệt đối\n0 sai sót hồ sơ"),
                    _it("4. Xây dựng quy trình, quy định đào tạo & Báo cáo ngày\n(Đóng góp văn bản quy định & gửi báo cáo đúng hạn)", 0.10,
                        "Trễ báo cáo > 3 lần\nkhông cập nhật quy trình", "Trễ 2 lần/tháng\nvăn bản còn sơ sài", "Đúng hạn cơ bản\nhoàn thành đầu việc giao", "100% đúng hạn\nquy trình viết rõ, dễ dùng", "Chủ động chuẩn hóa quy trình\nbáo cáo chính xác 100%"),
                    _it("5. Điều phối giảng đường, thiết bị & Phối hợp GV/CVHT HCM\n(Đảm bảo điều kiện dạy học ổn định tại cơ sở HCM)", 0.05,
                        "Để xảy ra sự cố phòng\nảnh hưởng buổi học", "Xử lý sự cố chậm\nGV/SV phàn nàn", "Đáp ứng cơ bản\nđiều kiện lớp học", "100% lớp học suôn sẻ\nphối hợp tốt GV/CVHT", "Chủ động phòng ngừa sự cố\nđược GV/SV đánh giá cao"),
                ],
            ),
            (
                "NHÓM II: ĐỒNG HÀNH & PHẢN HỒI SINH VIÊN HCM (TUYẾN 1)",
                False,
                [
                    _it("6. Liên hệ sớm SV vắng/nguy cơ & Phối hợp giữ chân SV\n(Nhắc sớm Tuyến 1 & chuyển ca Tầng Đỏ sang Tuyến 2)", 0.15,
                        "Không gọi nhắc sớm\nSV nghỉ mới biết", "Liên hệ chậm\nchuyển ca thiếu thông tin", "Liên hệ đủ >= 80%\nSV có dấu hiệu vắng", "Liên hệ 100% trong 24h\nphối hợp cứu nguy hiệu quả", "Kiểm soát tốt rơi rụng HCM\ngiảm rõ SV vắng kéo dài"),
                    _it("7. Tiếp nhận & Giải quyết phản hồi SV / Phụ huynh HCM\n(Xử lý vướng mắc thường nhật trong 24–48h)", 0.10,
                        "CSAT < 3,6/5,0\nđể phản hồi tồn đọng", "CSAT 3,6 – 3,9/5,0\nxử lý quá 48h", "CSAT 4,0 – 4,1/5,0\n>= 85% đúng SLA", "CSAT 4,2 – 4,5/5,0\n>= 95% xong trong 24h", "CSAT >= 4,6/5,0\n100% đúng SLA, 0 leo thang"),
                ],
            ),
            (
                "NHÓM III: ỨNG DỤNG AI NÂNG CAO CHẤT LƯỢNG CÔNG VIỆC",
                True,
                [
                    _it("8. Ứng dụng AI tự động hóa báo cáo & cảnh báo lớp HCM\n(Giảm giờ thao tác thủ công hằng ngày)", 0.10,
                        "Không dùng AI\nlàm thủ công 100%", "Dùng rời rạc\nchưa giảm giờ làm", "Dùng AI cơ bản\ngiảm 15–25% giờ tay", "Thuần thục AI\ngiảm >= 30% giờ, 0 lỗi", "Tự động >= 80% việc lặp\ngiảm >= 40% thời gian"),
                    _it("9. Sáng kiến cải tiến vận hành cơ sở HCM bằng AI\n(Đánh giá theo chu kỳ Quý)", 0.10,
                        "Không có đề xuất\ncải tiến", "Mới nêu ý tưởng\nchưa áp dụng", "Đóng góp chuẩn hóa\ntài liệu cơ sở", "Có 01 cải tiến AI\náp dụng hiệu quả", ">= 02 cải tiến nhân rộng\ncho toàn khối PTIT"),
                ],
            ),
        ],
    },
    {
        "name": "Hoàng Phương Thúy",
        "position": "Chuyên viên Vận hành Thực tập (OJT)",
        "system": "Cả 2 hệ (OJT)",
        "rank": "Junior 3",
        "is_manager": False,
        "assign_display": {"QLDT": 0.60, "KHAO_THI": 0.00, "CSKH": 0.20, "AI": 0.20},
        "sections": [
            (
                "NHÓM I: VẬN HÀNH THỰC TẬP (HỆ PTIT & HỆ NGẮN HẠN)",
                False,
                [
                    _it("1. Lập kế hoạch đợt OJT, Phổ biến quy định & Phân bổ DN\n(Đảm bảo 100% SV đủ điều kiện có nơi thực tập đúng hạn)", 0.15,
                        "Chậm kế hoạch\n> 10% SV chưa có chỗ", "5% – 10% SV chậm\nphân bổ doanh nghiệp", "95% SV có chỗ thực tập\nđúng tiến độ", "100% SV phân bổ đúng hạn\nhồ sơ đầy đủ", "100% phân bổ sớm\nđúng chuyên ngành năng lực"),
                    _it("2. Theo dõi tiến độ & Đánh giá thực tập Hệ PTIT\n(Chấm công, báo cáo giữa/cuối kỳ & ĐGNL với DN)", 0.15,
                        "Thiếu báo cáo đánh giá\nkhông nắm tình hình SV", "Cập nhật chậm\nsót hồ sơ đánh giá", "Theo dõi đủ 90% SV\nđúng mốc cơ bản", "100% cập nhật đúng hạn\nđối soát chặt với DN", "Theo sát từng SV\ncảnh báo sớm nguy cơ trượt OJT"),
                    _it("3. Vận hành Thực tập & Hỗ trợ đầu ra Hệ Ngắn hạn\n(Điều phối OJT, kết nối phỏng vấn doanh nghiệp)", 0.15,
                        "Chậm triển khai OJT\nHV tồn đọng nhiều", "Kết nối chậm\ntỷ lệ tham gia < 75%", "75% – 84% HV tham gia\nđúng tiến độ", "85% – 92% HV hoàn thành\nkết nối DN tích cực", ">= 93% hoàn thành OJT\ntỷ lệ có việc làm tốt"),
                    _it("4. Tổng hợp hồ sơ, Báo cáo thực tập & Tỷ lệ hoàn thành\n(Chính xác điểm OJT & tỷ lệ SV hoàn thành đúng hạn)", 0.15,
                        "< 80% SV hoàn thành\nhồ sơ sai sót nhiều", "80% – 84% hoàn thành\nbáo cáo còn chậm", "85% – 89% hoàn thành\nbáo cáo đúng hạn", "90% – 94% hoàn thành\nhồ sơ sạch 100%", ">= 95% hoàn thành OJT\nbáo cáo sâu sắc cho BGĐ"),
                ],
            ),
            (
                "NHÓM II: ĐỒNG HÀNH & TRẢI NGHIỆM SINH VIÊN THỰC TẬP",
                False,
                [
                    _it("5. Xử lý phát sinh SV – Doanh nghiệp & Giảm bỏ thực tập\n(Giải quyết vướng mắc trong 24–48h, giữ chân SV)", 0.10,
                        "Tỷ lệ bỏ OJT > 10%\nđể mâu thuẫn kéo dài", "Bỏ OJT 7% – 10%\nxử lý còn chậm", "Bỏ OJT 5% – 6%\nxử lý ổn định", "Bỏ OJT 3% – 4%\ngiải quyết gọn <= 24h", "Bỏ OJT < 3%\n0 sự cố leo thang DN/BGĐ"),
                    _it("6. Mức độ hài lòng của SV & Doanh nghiệp tiếp nhận\n(Điểm khảo sát CSAT sau mỗi đợt thực tập)", 0.10,
                        "CSAT < 3,6/5,0\nDN phản hồi tiêu cực", "CSAT 3,6 – 3,9/5,0\ncòn nhiều góp ý", "CSAT 4,0 – 4,1/5,0\nđạt mức tiêu chuẩn", "CSAT 4,2 – 4,5/5,0\nDN đánh giá tốt", "CSAT >= 4,6/5,0\nDN chủ động đặt thêm SV"),
                ],
            ),
            (
                "NHÓM III: ỨNG DỤNG AI NÂNG CAO CHẤT LƯỢNG CÔNG VIỆC",
                True,
                [
                    _it("7. Ứng dụng AI tự động theo dõi tiến độ & tổng hợp OJT\n(Tự động nhắc nộp báo cáo, tổng hợp bảng điểm)", 0.10,
                        "Không dùng AI\nlàm thủ công 100%", "Dùng rời rạc\nchưa giảm giờ làm", "Dùng AI cơ bản\ngiảm 15–25% giờ tay", "Thuần thục AI\ngiảm >= 30% giờ, 0 lỗi", "Tự động >= 80% việc lặp\ngiảm >= 40% thời gian"),
                    _it("8. Sáng kiến cải tiến quy trình thực tập bằng AI\n(Đánh giá theo chu kỳ Quý)", 0.10,
                        "Không có đề xuất\ncải tiến", "Mới nêu ý tưởng\nchưa triển khai", "Chuẩn hóa mẫu hồ sơ\n& quy trình OJT", "Có 01 cải tiến AI\náp dụng hiệu quả", ">= 02 cải tiến giúp tăng\ntỷ lệ hoàn thành OJT"),
                ],
            ),
        ],
    },
    {
        "name": "Nguyễn Thị Ngọc Ánh 1",
        "position": "VH & CSKH Ngắn hạn (Thử việc)",
        "system": "Hệ Ngắn hạn",
        "rank": "Junior 4 / Thử việc",
        "is_manager": False,
        "assign_display": {"QLDT": 0.50, "KHAO_THI": 0.00, "CSKH": 0.35, "AI": 0.15},
        "sections": [
            (
                "NHÓM I: VẬN HÀNH LỚP NGẮN HẠN (GIAI ĐOẠN THỬ VIỆC)",
                False,
                [
                    _it("1. Kiểm tra điểm danh, Lịch học & Nhắc lớp đúng giờ\n(Đảm bảo lớp mở đúng giờ, không sót điểm danh)", 0.20,
                        "Quên nhắc/sót điểm danh\n> 4 lần/tháng", "Sót 3–4 lần/tháng\ncần người nhắc", "Sót 1–2 lần/tháng\nkhắc phục ngay", "100% đúng giờ\nkhông sót điểm danh", "100% chủ động, chính xác\nhỗ trợ tốt GV/Mentor"),
                    _it("2. Cập nhật tiến độ Module, DS học viên & Báo cáo ngày\n(Nhập liệu sạch, đúng mẫu và đúng hạn)", 0.15,
                        "Trễ báo cáo > 3 lần\nsai sót dữ liệu nhiều", "Trễ 2–3 lần\ncòn lỗi nhập liệu", "Đúng hạn cơ bản\n1–2 lỗi nhỏ", "100% đúng hạn\ndữ liệu sạch, rõ ràng", "100% chính xác\nkhông cần sửa lại"),
                    _it("3. Hỗ trợ tổng hợp Chấm công & Hồ sơ cuối khóa\n(Bàn giao đúng tiến độ cho phụ trách chính)", 0.15,
                        "Chậm bàn giao\nsai lệch số liệu lớn", "Còn 2–3 lỗi đối soát\nphải làm lại", "Hoàn thành đúng hạn\ncòn 1 lỗi nhỏ", "100% đúng hạn\nđối soát chuẩn xác", "Chủ động rà soát sớm\nphát hiện kịp bất thường"),
                ],
            ),
            (
                "NHÓM II: CHĂM SÓC HỌC VIÊN (TUYẾN 1)",
                False,
                [
                    _it("4. Liên hệ nhắc học viên vắng / thiếu bài tập kịp thời\n(Nhắc nhở ngay trong ngày phát sinh vắng)", 0.20,
                        "Không chủ động gọi\nđể HV vắng liên tiếp", "Nhắc chậm > 48h\nthiếu ghi nhận lý do", "Liên hệ >= 80% HV\ntrong 24–48h", "Liên hệ 100% trong 24h\nghi rõ nguyên nhân", "Chăm sóc sát sao\ngiúp HV đi học đều lại"),
                    _it("5. Tiếp nhận & Phản hồi vướng mắc học viên đúng hạn\n(Trả lời lịch sự, đúng quy định trong 24h)", 0.15,
                        "Bỏ sót tin nhắn\nhoặc phản hồi sai", "Phản hồi chậm > 24h\ncần nhắc nhở", ">= 85% phản hồi\nđúng hạn & đúng ý", ">= 95% xong trong 24h\nthái độ nhiệt tình", "100% nhanh, chuẩn xác\nHV phản hồi tích cực"),
                ],
            ),
            (
                "NHÓM III: ỨNG DỤNG AI & HỌC HỎI",
                True,
                [
                    _it("6. Sử dụng thành thạo công cụ AI sẵn có của phòng\n(Áp dụng vào tổng hợp dữ liệu & soạn thông báo)", 0.10,
                        "Không sử dụng\ncông cụ AI", "Còn lúng túng\ncần cầm tay chỉ việc", "Biết dùng cơ bản\ntheo hướng dẫn", "Dùng thành thạo\ntăng rõ tốc độ xử lý", "Dùng rất tốt, chủ động\ntối ưu thao tác cá nhân"),
                    _it("7. Tuân thủ quy trình & Đóng góp chuẩn hóa tài liệu\n(Tốc độ hòa nhập & kỷ luật trong thử việc)", 0.05,
                        "Chậm nắm quy trình\nlặp lỗi cũ nhiều lần", "Nắm quy trình chậm\ncòn lặp lỗi", "Nắm chắc quy trình\nđúng tiến độ thử việc", "Hòa nhập nhanh\n0 lỗi lặp lại", "Chủ động ghi chép, đề xuất\ncải tiến nhỏ hữu ích"),
                ],
            ),
        ],
    },
    {
        "name": "Doãn Thị Yến Nhi",
        "position": "QLĐT & VH PTIT HN (Thử việc)",
        "system": "Hệ PTIT · Hà Nội",
        "rank": "Junior 4 / Thử việc",
        "is_manager": False,
        "assign_display": {"QLDT": 0.55, "KHAO_THI": 0.00, "CSKH": 0.30, "AI": 0.15},
        "sections": [
            (
                "NHÓM I: VẬN HÀNH LỚP PTIT HÀ NỘI (GIAI ĐOẠN THỬ VIỆC)",
                False,
                [
                    _it("1. Kiểm tra chuyên cần, BTVN, E-Learning & Báo cáo ngày\n(Rà soát đủ các lớp HN được phân công đúng hạn)", 0.20,
                        "Trễ báo cáo > 3 lần\nsai số liệu lớp", "Trễ 2–3 lần\ncòn sót lớp", "Đúng hạn cơ bản\n1–2 lỗi nhỏ", "100% đúng hạn\nsố liệu chính xác", "100% chính xác\nchủ động cảnh báo lớp vắng"),
                    _it("2. Đối soát hồ sơ học vụ & Theo dõi ĐK dự thi lớp HN\n(Cập nhật trạng thái SV, danh sách cảnh báo sớm)", 0.20,
                        "Hồ sơ lệch nhiều\nkhông nắm DS nguy cơ", "Cập nhật chậm\nsót trạng thái SV", "Đạt chuẩn đối soát\nđịnh kỳ hàng tuần", "100% khớp hồ sơ\nnắm chắc nhóm SV nguy cơ", "Dữ liệu sạch 100%\nhỗ trợ kịp thời trước kỳ thi"),
                    _it("3. Hỗ trợ giảng đường, tài liệu & Phối hợp GV/CVHT HN\n(Chuẩn bị hậu cần lớp học, lịch định hướng tại HN)", 0.15,
                        "Để xảy ra thiếu sót\nảnh hưởng giờ học", "Phối hợp còn chậm\ncần nhắc nhở", "Đáp ứng cơ bản\ncông tác lớp học", "100% chu đáo, kịp thời\nphối hợp tốt GV/CVHT", "Chủ động chuẩn bị sớm\nđược GV/SV khen ngợi"),
                ],
            ),
            (
                "NHÓM II: ĐỒNG HÀNH & PHẢN HỒI SINH VIÊN HÀ NỘI (TUYẾN 1)",
                False,
                [
                    _it("4. Gọi nhắc sớm SV vắng nhiều / Có nguy cơ rơi rụng\n(Liên hệ Tuyến 1 & chuyển ca Tầng Đỏ sang Tuyến 2)", 0.15,
                        "Không gọi nhắc sớm\nbỏ sót SV vắng nhiều", "Liên hệ chậm > 48h\nthiếu ghi nhận", "Liên hệ >= 80% SV\ntrong 24–48h", "Liên hệ 100% trong 24h\nghi nhận rõ nguyên nhân", "Theo sát hiệu quả\ngiúp SV quay lại đi học đều"),
                    _it("5. Tiếp nhận & Xử lý phản hồi SV cơ sở HN đúng hạn\n(Giải đáp thủ tục, vướng mắc trong 24h)", 0.15,
                        "Bỏ sót yêu cầu\nhoặc trả lời sai quy định", "Phản hồi chậm > 24h\ncần nhắc nhở", ">= 85% phản hồi\nđúng hạn & rõ ràng", ">= 95% xong trong 24h\nthái độ chuyên nghiệp", "100% nhanh, chính xác\nSV hài lòng cao"),
                ],
            ),
            (
                "NHÓM III: ỨNG DỤNG AI & HỌC HỎI",
                True,
                [
                    _it("6. Sử dụng thành thạo công cụ AI sẵn có của phòng\n(Áp dụng vào kiểm tra số liệu & báo cáo ngày)", 0.10,
                        "Không sử dụng\ncông cụ AI", "Còn lúng túng\ncần cầm tay chỉ việc", "Biết dùng cơ bản\ntheo hướng dẫn", "Dùng thành thạo\ntăng rõ tốc độ xử lý", "Dùng rất tốt, chủ động\ntối ưu thao tác cá nhân"),
                    _it("7. Tuân thủ quy trình & Đóng góp chuẩn hóa tài liệu\n(Tốc độ hòa nhập & kỷ luật trong thử việc)", 0.05,
                        "Chậm nắm quy trình\nlặp lỗi cũ nhiều lần", "Nắm quy trình chậm\ncòn lặp lỗi", "Nắm chắc quy trình\nđúng tiến độ thử việc", "Hòa nhập nhanh\n0 lỗi lặp lại", "Chủ động ghi chép, đề xuất\ncải tiến nhỏ hữu ích"),
                ],
            ),
        ],
    },
]

EFF_SCALE = [
    (1, "4,50 – 5,00", "Vượt mức xuất sắc", 1.2),
    (2, "4,00 – <4,50", "Vượt mức", 1.1),
    (3, "3,50 – <4,00", "Đạt", 1.0),
    (4, "3,00 – <3,50", "Cần cải thiện", 0.9),
    (5, "2,00 – <3,00", "Cần cố gắng nhiều", 0.8),
    (6, "Dưới 2,00", "Không đạt", 0.7),
]

RANK_FRAMEWORK = [
    ("Trưởng Phòng", "Hoạch định chiến lược toàn khối", "Chịu trách nhiệm toàn diện KPI khối; xây quy định chuẩn & dẫn dắt chuyển đổi AI."),
    ("Q.TP / Senior 1", "Điều hành Ban / Chủ trì trụ cột chiến lược", "Quản trị chất lượng đa hệ hoặc chủ trì 1 trụ cột trọng yếu (QLĐT / CSKH); đào tạo đội ngũ."),
    ("Senior 2", "Quản lý nhóm / Phụ trách đa hệ độc lập", "Chủ trì vận hành đa hệ, tối ưu quy trình & ứng dụng AI giảm >= 30% tải thủ công."),
    ("Junior 1", "Chuyên viên vận hành độc lập (Tải cao)", "Vận hành trọn gói 1 hệ đào tạo hoặc mảng trọng điểm; làm chủ công cụ AI."),
    ("Junior 2", "Chuyên viên vững chuyên môn", "Phụ trách độc lập cơ sở HCM / mảng trọng yếu theo đúng chuẩn & SLA."),
    ("Junior 3", "Chuyên viên theo mảng / cụm lớp", "Vận hành tốt mảng Khảo thí / OJT / cụm lớp được giao, 100% đúng kỷ luật báo cáo."),
    ("Junior 4", "Chuyên viên mới / Thử việc", "Nắm chắc quy trình cơ bản, hoàn thành 100% đầu việc bàn giao đúng hạn."),
    ("Intern 1 – 2", "Thực tập sinh hỗ trợ", "Hỗ trợ nhập liệu, kiểm tra điểm danh & hậu cần lớp học / khảo thí."),
]


def _calc_h(texts: list[Any], widths: list[float], min_h: int = 36) -> int:
    max_lines = 1
    for txt, w in zip(texts, widths):
        s = str(txt or "")
        if not s or s.startswith("="):
            continue
        eff_w = max(w - 2.5, 10.0)
        lines = 0
        for part in s.split("\n"):
            lines += max(1, math.ceil(len(part) / eff_w))
        max_lines = max(max_lines, lines)
    return max(min_h, max_lines * 15 + 12)


def _setup_sheet(ws, freeze: str) -> None:
    ws.views.sheetView[0].showGridLines = False
    ws.freeze_panes = freeze
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def _write_clean_header(ws, end_col: str, title: str, subtitle: str) -> None:
    ws.merge_cells(f"A1:{end_col}1")
    ws["A1"] = title
    ws["A1"].font = FONT_TITLE
    ws["A1"].alignment = ALIGN_C
    ws.row_dimensions[1].height = 34

    ws.merge_cells(f"A2:{end_col}2")
    ws["A2"] = subtitle
    ws["A2"].font = FONT_SUB
    ws["A2"].alignment = ALIGN_C
    ws.row_dimensions[2].height = 20
    ws.row_dimensions[3].height = 10


def _build_workbook(out_path: Path, include_rank: bool) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    # === SHEET 1: BAN QLĐT ===
    ws1 = wb.active
    ws1.title = "Ban QLĐT"
    max_c1 = 7 if include_rank else 6
    end_c1 = get_column_letter(max_c1)
    _setup_sheet(ws1, "C5")
    _write_clean_header(
        ws1, end_c1,
        "BAN QUẢN LÝ ĐÀO TẠO — BẢNG TỔNG HỢP HIỆU SUẤT & ĐỀ XUẤT RANK" if include_rank else "BAN QUẢN LÝ ĐÀO TẠO — BẢNG TỔNG HỢP HIỆU SUẤT HÀNG THÁNG",
        "Chuẩn Form Trung tâm Đào tạo Rikkei Education · Rubric 5 mức ngang · Quy đổi hiệu suất 0,7 – 1,2",
    )

    h1 = ["STT", "Họ và tên", "Vị trí / Vai trò", "Hệ / Cơ sở", "Điểm đạt được", "Hiệu suất"]
    w1 = [7.0, 24.0, 32.0, 24.0, 16.0, 15.0]
    if include_rank:
        h1.insert(4, "Rank đề xuất")
        w1.insert(4, 20.0)
    ws1.append([])
    ws1.append(h1)
    ws1.row_dimensions[4].height = 30
    for c_i, w in enumerate(w1, 1):
        c = ws1.cell(4, c_i)
        c.fill = FILL_HDR; c.font = FONT_HDR; c.alignment = ALIGN_C; c.border = BORDER_CELL
        ws1.column_dimensions[get_column_letter(c_i)].width = w

    # === SHEET 2: CƠ CHẾ ĐÁNH GIÁ & MA TRẬN ASSIGN ===
    ws2 = wb.create_sheet("Cơ chế đánh giá")
    _setup_sheet(ws2, "A5")
    _write_clean_header(
        ws2, "H",
        "CƠ CHẾ ĐÁNH GIÁ HIỆU SUẤT & MA TRẬN ASSIGN TRỌNG SỐ",
        "Quy đổi điểm chuẩn Rikkei Education & Phân bổ tỷ trọng 4 Trụ cột cho 08 nhân sự Ban QLĐT",
    )
    ws2.merge_cells("A4:D4")
    ws2["A4"] = "I. BẢNG QUY ĐỔI ĐIỂM SANG HỆ SỐ HIỆU SUẤT"
    ws2["A4"].font = FONT_GRP
    ws2.row_dimensions[4].height = 24

    for c_i, title in enumerate(["STT", "Mức điểm", "Xếp loại", "Quy đổi hiệu suất"], 1):
        c = ws2.cell(5, c_i, title)
        c.fill = FILL_HDR; c.font = FONT_HDR; c.alignment = ALIGN_C; c.border = BORDER_CELL
    ws2.row_dimensions[5].height = 26

    for idx_e, (stt, rng, lbl, coef) in enumerate(EFF_SCALE, 6):
        for c_i, val in enumerate([stt, rng, lbl, coef], 1):
            c = ws2.cell(idx_e, c_i, val)
            c.border = BORDER_CELL
            c.font = FONT_B if c_i in (2, 4) else FONT_N
            c.alignment = ALIGN_C if c_i in (1, 2, 4) else ALIGN_L
            if c_i == 4:
                c.number_format = "0.0"
            c.fill = FILL_INPUT if coef == 1.0 else (FILL_ROW_ALT if idx_e % 2 == 1 else FILL_WHITE)
        ws2.row_dimensions[idx_e].height = 24

    ws2.row_dimensions[12].height = 14
    ws2.merge_cells("A13:H13")
    ws2["A13"] = "II. MA TRẬN ASSIGN TRỌNG SỐ 08 NHÂN SỰ × 4 TRỤ CỘT (TỔNG = 100%)"
    ws2["A13"].font = FONT_GRP
    ws2.row_dimensions[13].height = 24

    hm = ["STT", "Họ và tên", "Cấp đánh giá", "P1: QLĐT", "P2: Khảo thí", "P3: CSKH & TN SV", "P4: Ứng dụng AI", "Tổng"]
    wm = [7.0, 24.0, 26.0, 14.0, 14.0, 17.0, 16.0, 12.0]
    for c_i, (title, w) in enumerate(zip(hm, wm), 1):
        c = ws2.cell(14, c_i, title)
        c.fill = FILL_HDR; c.font = FONT_HDR; c.alignment = ALIGN_C; c.border = BORDER_CELL
        ws2.column_dimensions[get_column_letter(c_i)].width = w
    ws2.row_dimensions[14].height = 28

    for idx_s, st in enumerate(STAFF_ROSTER, 1):
        rr = 14 + idx_s
        ad = st["assign_display"]
        lvl_txt = "Quản lý (Điều hành & Đội ngũ)" if st["is_manager"] else "Chuyên viên"
        vals = [idx_s, st["name"], lvl_txt, ad["QLDT"], ad["KHAO_THI"], ad["CSKH"], ad["AI"], f"=SUM(D{rr}:G{rr})"]
        for c_i, v in enumerate(vals, 1):
            c = ws2.cell(rr, c_i, v)
            c.border = BORDER_CELL
            c.alignment = ALIGN_C if c_i in (1, 4, 5, 6, 7, 8) else ALIGN_L
            c.font = FONT_IN if c_i == 7 else (FONT_B if c_i in (2, 8) else FONT_N)
            if c_i >= 4:
                c.number_format = "0%"
            c.fill = FILL_MGR_ROW if st["is_manager"] else (FILL_ROW_ALT if idx_s % 2 == 0 else FILL_WHITE)
        ws2.row_dimensions[rr].height = 25

    r_note = 14 + len(STAFF_ROSTER) + 2
    ws2.row_dimensions[r_note - 1].height = 12
    ws2.merge_cells(f"A{r_note}:H{r_note}")
    ws2[f"A{r_note}"] = "III. NGUYÊN TẮC VẬN HÀNH & PHÂN ĐỊNH TRÁCH NHIỆM KHI ĐÁNH GIÁ"
    ws2[f"A{r_note}"].font = FONT_GRP
    ws2.row_dimensions[r_note].height = 24

    rules = [
        ("1. Phân tuyến CSKH (Tuyến 1 vs Tuyến 2):", "Vận hành cơ sở (Phước · Nhi · Ngọc Ánh) chịu Tuyến 1 (nhắc sớm trên lớp, xử lý sự vụ hàng ngày); Nguyễn Thị Anh Thơ chủ trì Tuyến 2 & Hệ thống (chuẩn hóa CSKH, đo CSAT và trực tiếp xử lý ca nguy cơ Bảo lưu – Thôi học)."),
        ("2. Chu kỳ đo Sáng kiến AI (10%):", "Đánh giá theo độ sâu áp dụng & hiệu quả tối ưu quy trình theo chu kỳ Quý (sáng kiến chất lượng được ghi nhận xuyên suốt 3 tháng trong quý, tránh chạy theo số lượng hình thức)."),
        ("3. Nguồn dữ liệu đối chiếu khách quan:", "Các chỉ số Đủ ĐK dự thi, Tiến độ lớp, Lệch hồ sơ Master–LMS và Tỷ lệ cứu nguy (Save Rate) lấy trực tiếp từ hệ thống LMS & báo cáo định kỳ chuẩn công thức."),
    ]
    for idx_rl, (k_txt, v_txt) in enumerate(rules, r_note + 1):
        ws2.merge_cells(f"A{idx_rl}:B{idx_rl}")
        ws2.merge_cells(f"C{idx_rl}:H{idx_rl}")
        ws2[f"A{idx_rl}"] = k_txt
        ws2[f"C{idx_rl}"] = v_txt
        for c_i in range(1, 9):
            c = ws2.cell(idx_rl, c_i)
            c.border = BORDER_CELL
            c.fill = FILL_ROW_ALT if idx_rl % 2 == 0 else FILL_WHITE
            c.font = FONT_B if c_i <= 2 else FONT_N
            c.alignment = ALIGN_L
        ws2.row_dimensions[idx_rl].height = 34

    # === SHEET 3 (CHỈ BẢN GĐĐT): KHUNG RANK ===
    if include_rank:
        ws3 = wb.create_sheet("Khung Rank")
        _setup_sheet(ws3, "B5")
        _write_clean_header(
            ws3, "C",
            "KHUNG RANK NHÂN SỰ VẬN HÀNH RIKKEI EDUCATION",
            "Tiêu chuẩn năng lực làm căn cứ đề xuất Rank nhân sự (không ghi dải lương)",
        )
        w3 = [20.0, 34.0, 72.0]
        for c_i, (title, w) in enumerate(zip(["Bậc Rank", "Định vị vai trò", "Tiêu chuẩn năng lực cốt lõi"], w3), 1):
            c = ws3.cell(4, c_i, title)
            c.fill = FILL_HDR; c.font = FONT_HDR; c.alignment = ALIGN_C; c.border = BORDER_CELL
            ws3.column_dimensions[get_column_letter(c_i)].width = w
        ws3.row_dimensions[4].height = 28
        for idx_r, (rk, pos, desc) in enumerate(RANK_FRAMEWORK, 5):
            for c_i, v in enumerate([rk, pos, desc], 1):
                c = ws3.cell(idx_r, c_i, v)
                c.border = BORDER_CELL
                c.font = FONT_B if c_i == 1 else FONT_N
                c.alignment = ALIGN_C if c_i == 1 else ALIGN_L
                c.fill = FILL_ROW_ALT if idx_r % 2 == 0 else FILL_WHITE
            ws3.row_dimensions[idx_r].height = _calc_h([rk, pos, desc], w3, min_h=30)

    # === 8 SHEET CÁ NHÂN (7–9 ĐẦU VIỆC CỤ THỂ/NGƯỜI · 100% TRÒN 5%) ===
    total_row_map: dict[str, int] = {}
    rubric_w = [30.0, 19.5, 19.5, 19.5, 19.5, 19.5, 13.5, 11.5, 13.5]
    rubric_hdr = [
        "Chỉ số định lượng",
        "Mức 1\n(1 điểm)", "Mức 2\n(2 điểm)", "Mức 3\n(3 điểm)", "Mức 4\n(4 điểm)", "Mức 5\n(5 điểm)",
        "Kết quả\nđạt được", "Trọng số", "Điểm\ncuối cùng",
    ]

    for st in STAFF_ROSTER:
        ws = wb.create_sheet(st["name"])
        _setup_sheet(ws, "B4")
        rank_part = f" · Rank đề xuất: {st['rank']}" if include_rank else ""
        _write_clean_header(
            ws, "I",
            f"FORM CHẤM ĐIỂM HIỆU SUẤT — {st['name'].upper()}",
            f"{st['position']} · {st['system']}{rank_part} · Nhập điểm (1–5) vào cột G (ô vàng)",
        )
        for c_i, w in enumerate(rubric_w, 1):
            ws.column_dimensions[get_column_letter(c_i)].width = w

        cur_r = 4
        subtot_rows: list[int] = []
        total_pct_check = 0

        for sec_title, is_ai, items in st["sections"]:
            sec_w = sum(it["w"] for it in items)
            ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=9)
            ws.cell(cur_r, 1, f"{sec_title}   (Trọng số: {int(round(sec_w*100))}%)")
            ws.cell(cur_r, 1).font = FONT_GRP_AI if is_ai else FONT_GRP
            ws.cell(cur_r, 1).alignment = ALIGN_L
            ws.row_dimensions[cur_r].height = 26
            cur_r += 1

            hdr_fill = FILL_HDR_AI if is_ai else FILL_HDR
            for c_i, title in enumerate(rubric_hdr, 1):
                c = ws.cell(cur_r, c_i, title)
                c.fill = hdr_fill; c.font = FONT_HDR; c.alignment = ALIGN_C; c.border = BORDER_CELL
            ws.row_dimensions[cur_r].height = 32
            cur_r += 1

            first_it = cur_r
            for idx_it, it in enumerate(items):
                eff_w = it["w"]
                pct_int = int(round(eff_w * 100))
                assert pct_int % 5 == 0, f"Tỷ trọng {pct_int}% của {st['name']} không tròn bội số 5%!"
                total_pct_check += pct_int
                vals = [it["name"], it["m1"], it["m2"], it["m3"], it["m4"], it["m5"], 4, eff_w, f"=G{cur_r}*H{cur_r}"]
                for c_i, v in enumerate(vals, 1):
                    c = ws.cell(cur_r, c_i, v)
                    c.border = BORDER_CELL
                    c.alignment = ALIGN_L if c_i == 1 else ALIGN_C
                    if c_i == 1:
                        c.font = FONT_B
                    elif c_i == 7:
                        c.font = FONT_IN; c.fill = FILL_INPUT; c.number_format = "0.0"
                    elif c_i == 8:
                        c.font = FONT_B; c.number_format = "0%"
                    elif c_i == 9:
                        c.font = FONT_B; c.number_format = "0.00"
                    else:
                        c.font = FONT_N
                    if c_i != 7:
                        c.fill = FILL_ROW_ALT if idx_it % 2 == 1 else FILL_WHITE
                ws.row_dimensions[cur_r].height = _calc_h(vals, rubric_w, min_h=44)
                cur_r += 1

            last_it = cur_r - 1
            for c_i, v in enumerate(["", "", "", "", "", "", "Cộng nhóm", f"=SUM(H{first_it}:H{last_it})", f"=SUM(I{first_it}:I{last_it})"], 1):
                c = ws.cell(cur_r, c_i, v)
                c.fill = FILL_SUBTOT; c.font = FONT_B; c.border = BORDER_CELL
                c.alignment = ALIGN_C if c_i >= 7 else ALIGN_L
                if c_i == 8:
                    c.number_format = "0%"
                elif c_i == 9:
                    c.number_format = "0.00"
            ws.row_dimensions[cur_r].height = 24
            subtot_rows.append(cur_r)
            cur_r += 1

            ws.row_dimensions[cur_r].height = 12
            cur_r += 1

        assert total_pct_check == 100, f"Tổng tỷ trọng {st['name']} = {total_pct_check}% != 100%!"
        sum_w = "+".join(f"H{r}" for r in subtot_rows)
        sum_i = "+".join(f"I{r}" for r in subtot_rows)
        for c_i, v in enumerate(["", "", "", "", "", "", "TỔNG ĐIỂM", f"={sum_w}", f"={sum_i}"], 1):
            c = ws.cell(cur_r, c_i, v)
            c.fill = FILL_TOTAL; c.font = FONT_TOT; c.border = BORDER_TOT
            c.alignment = ALIGN_C if c_i >= 7 else ALIGN_L
            if c_i == 8:
                c.number_format = "0%"
            elif c_i == 9:
                c.number_format = "0.00"
        ws.row_dimensions[cur_r].height = 30
        total_row_map[st["name"]] = cur_r

    # Điền Sheet 1 (`Ban QLĐT`)
    score_col = "F" if include_rank else "E"
    for idx_s, st in enumerate(STAFF_ROSTER, 1):
        r1 = idx_s + 4
        tot_r = total_row_map[st["name"]]
        score_f = f"=INDIRECT(\"'\" & B{r1} & \"'!I{tot_r}\")"
        eff_f = f"=IF({score_col}{r1}>=4.5,1.2,IF({score_col}{r1}>=4,1.1,IF({score_col}{r1}>=3.5,1,IF({score_col}{r1}>=3,0.9,IF({score_col}{r1}>=2,0.8,0.7)))))"
        vals = [idx_s, st["name"], st["position"], st["system"], score_f, eff_f]
        if include_rank:
            vals.insert(4, st["rank"])
        for c_i, v in enumerate(vals, 1):
            c = ws1.cell(r1, c_i, v)
            c.border = BORDER_CELL
            c.alignment = ALIGN_C if (c_i in (1, max_c1 - 1, max_c1) or (include_rank and c_i == 5)) else ALIGN_L
            c.font = FONT_TOT if c_i == max_c1 else (FONT_IN if (include_rank and c_i == 5) else (FONT_B if c_i in (2, max_c1 - 1) else FONT_N))
            if c_i == max_c1 - 1:
                c.number_format = "0.00"
            elif c_i == max_c1:
                c.number_format = "0.0"
            c.fill = FILL_MGR_ROW if st["is_manager"] else (FILL_ROW_ALT if idx_s % 2 == 0 else FILL_WHITE)
        ws1.row_dimensions[r1].height = 28

    try:
        wb.save(out_path)
        return out_path
    except PermissionError:
        alt_path = out_path.with_name(out_path.stem + "_Final.xlsx")
        wb.save(alt_path)
        return alt_path


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p1 = _build_workbook(OUT_DIRECTOR, include_rank=True)
    p2 = _build_workbook(OUT_STAFF, include_rank=False)
    for p in (p1, p2):
        wb = openpyxl.load_workbook(p, data_only=False)
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                for v in row:
                    s = str(v or "")
                    for bad in ("5.300.000", "16.000.000", "12.000.000", "11.000.000", "9.000.000", "75.000.000", "BI/Ops"):
                        assert bad not in s, f"RÒ RỈ {bad} trong {p.name} / {ws.title}"
        print(f"OK FINAL DETAILED (0 salary, 0 jargon): {p} | sheets={len(wb.sheetnames)}")


if __name__ == "__main__":
    main()
