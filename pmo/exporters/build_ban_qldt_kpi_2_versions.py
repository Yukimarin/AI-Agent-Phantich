"""Xuất 2 bản Excel hoàn chỉnh, chuẩn trình bày chuyên nghiệp từ `KPI_BanQLĐT.xlsx`:
- Chấm từng đầu việc mốc 1–5 (Cột F) × Tỷ trọng (Cột C) = Điểm sau tỷ trọng (Cột G).
- Quy đổi rõ ràng: 5.00 điểm = Hệ số KPI 1.00 = 100% lương KPI.
- Tích hợp Khung 4 Vai trò (Role) × 8 Bậc Rank chuẩn Rikkei Education với gạch đầu dòng rõ ràng,
  tự tính chiều cao dòng chống cắt chữ, tắt gridline thừa, zebra striping tinh tế & chuẩn in A4 ngang.

2 file đầu ra:
1. `KPI_BanQLDT_Ban_Trinh_GD_Dao_Tao.xlsx` — Bản trình Giám đốc Đào tạo duyệt (đầy đủ Lương · Rank · KPI).
2. `KPI_BanQLDT_Ban_Gui_Nhan_Su_Hang_Thang.xlsx` — Bản gửi Nhân sự hàng tháng (0% thông tin tiền lương).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from pmo.config import ROOT

SRC_FILE = Path(r"C:\Users\DELL\Downloads\KPI_BanQLĐT.xlsx")
OUT_DIR = ROOT / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx"
OUT_DIRECTOR = OUT_DIR / "KPI_BanQLDT_Ban_Trinh_GD_Dao_Tao.xlsx"
OUT_STAFF = OUT_DIR / "KPI_BanQLDT_Ban_Gui_Nhan_Su_Hang_Thang.xlsx"

# Bảng màu Rikkei Education — Clean Executive
THIN = Side(border_style="thin", color="CBD5E1")
MED_DARK = Side(border_style="medium", color="1E293B")
BORDER_ALL = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
BORDER_TOT = Border(left=THIN, right=THIN, top=MED_DARK, bottom=MED_DARK)

FILL_TITLE = PatternFill("solid", fgColor="991B1B")
FILL_SUB = PatternFill("solid", fgColor="FEF2F2")
FILL_HDR = PatternFill("solid", fgColor="1E293B")
FILL_SEC = PatternFill("solid", fgColor="E2E8F0")
FILL_SUBTOT = PatternFill("solid", fgColor="F1F5F9")
FILL_ZEBRA = PatternFill("solid", fgColor="F8FAFC")
FILL_WHITE = PatternFill("solid", fgColor="FFFFFF")
FILL_INPUT = PatternFill("solid", fgColor="FEF9C3")
FILL_BONUS = PatternFill("solid", fgColor="ECFDF5")
FILL_TOTAL = PatternFill("solid", fgColor="FEE2E2")
FILL_PROB = PatternFill("solid", fgColor="FFFBEB")

FONT_TITLE = Font(name="Arial", size=12.5, bold=True, color="FFFFFF")
FONT_SUB = Font(name="Arial", size=9.5, italic=True, color="7F1D1D")
FONT_HDR = Font(name="Arial", size=9.5, bold=True, color="FFFFFF")
FONT_SEC = Font(name="Arial", size=10, bold=True, color="0F172A")
FONT_B = Font(name="Arial", size=9.5, bold=True, color="0F172A")
FONT_N = Font(name="Arial", size=9.5, bold=False, color="1E293B")
FONT_IN = Font(name="Arial", size=9.5, bold=True, color="1D4ED8")
FONT_RED_B = Font(name="Arial", size=10, bold=True, color="B91C1C")
FONT_GREEN_B = Font(name="Arial", size=9.5, bold=True, color="047857")
FONT_MUTED = Font(name="Arial", size=9, italic=True, color="64748B")

ALIGN_C = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_L = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_L_TOP = Alignment(horizontal="left", vertical="top", wrap_text=True)
ALIGN_R = Alignment(horizontal="right", vertical="center", wrap_text=True)

STAFF_COL_WIDTHS = {
    "A": 26.0,
    "B": 64.0,
    "C": 11.0,
    "D": 14.5,
    "E": 15.0,
    "F": 15.0,
    "G": 15.5,
    "H": 48.0,
}

# Ánh xạ Role chuẩn & Bậc Rank — gạch đầu dòng rõ ràng từng ý
ROLE_RANK_MAP: dict[str, dict[str, str]] = {
    "Nguyễn Xuân Bách": {
        "role_std": "Role 1 · QLĐT & QLCL",
        "rank": "Senior 2",
        "band": "15 – 18 triệu",
        "eval": (
            "• Quy mô: Trực tiếp quản lý 2 hệ (36 lớp PTIT + 55 lớp NH = 91 lớp, ~2,100 HV/SV).\n"
            "• Điều hành: Quản lý 6 nhân sự, xây hệ thống báo cáo tự động & AI Dashboard.\n"
            "• Đánh giá: Thực tế đang đảm nhiệm phạm vi tầm Q.TP / Senior 1 (18–20tr)."
        ),
        "next": (
            "• Q1/2027: Ổn định vận hành bộ KPI mới & chuyển giao công cụ AI cho 6 nhân sự.\n"
            "• Lộ trình: Đạt KPI >= 4.75/5.0 trong 3 tháng liên tiếp -> xét nâng bậc Q.TP / Senior 1."
        ),
    },
    "Mai Xuân Chinh": {
        "role_std": "Role 3 · Khảo thí & TKB",
        "rank": "Junior 3",
        "band": "9 – 10 triệu",
        "eval": (
            "• Phạm vi: Gánh bổ ngang cả 2 hệ (91 lớp) cho 3 mảng: Khảo thí (40%), TKB (20%), Học lại (20%).\n"
            "• Đánh giá: Khối lượng đang chạm trần Junior 3, áp lực cao vào các đợt thi PTIT & module NH."
        ),
        "next": (
            "• Trọng tâm: Tự động hóa xếp lịch/phòng thi & tổng hợp DS học lại bằng AI (0 sai sót).\n"
            "• Lộ trình: Ưu tiên xét nâng lên Junior 2 (10–12tr) sau 6 tháng."
        ),
    },
    "Nguyễn Thị Ngọc Ánh": {
        "role_std": "Role 2 · VH & CSKH Lớp",
        "rank": "Junior 1",
        "band": "12 – 15 triệu",
        "eval": (
            "• Phạm vi: Chủ trì 60% hệ Ngắn hạn (33 lớp / 700 HV đang học) & kèm nhân sự mới.\n"
            "• Đánh giá: Đúng tầm Junior 1 khi chuyển trọng tâm sang CSKH chủ động & chịu trách nhiệm đầu ra."
        ),
        "next": (
            "• Trọng tâm: Khóa chặt 40% Đầu ra/CSKH (chuyên cần >=85%, duy trì >=90%) + 20% AI.\n"
            "• Lộ trình: Chuẩn hóa quy trình vận hành & CSKH dùng chung cho cả nhóm Ngắn hạn."
        ),
    },
    "Trần Thị Mỹ Phước": {
        "role_std": "Role 2 · VH & CSKH Lớp",
        "rank": "Junior 3",
        "band": "9 – 10 triệu",
        "eval": (
            "• Phạm vi: Phụ trách 10 lớp PTIT + Jaxtina HCM (240 SV), kiêm xây dựng quy trình đào tạo chung.\n"
            "• Đánh giá: Đúng tầm Junior 3; cần tận dụng đầu mục quy trình để cân tải với đầu cầu HN."
        ),
        "next": (
            "• Trọng tâm: Ban hành bộ quy trình đào tạo chuẩn & giữ tỷ lệ Đủ ĐK thi HCM >= 88%.\n"
            "• Lộ trình: Xét nâng lên Junior 2 (10–12tr) khi tự động hóa báo cáo & cảnh báo sớm HCM."
        ),
    },
    "Hoàng Phương Thúy": {
        "role_std": "Role 4 · OJT & Doanh nghiệp",
        "rank": "Junior 3",
        "band": "9 – 10 triệu",
        "eval": (
            "• Phạm vi: Xử lý toàn bộ thực tập OJT 2 hệ (PTIT + Ngắn hạn) & sự vụ dừng/đổi thực tập.\n"
            "• Đánh giá: Đúng tầm Junior 3, khối lượng có tính mùa vụ giữa các đợt OJT."
        ),
        "next": (
            "• Trọng tâm: Mở rộng đầu mối DN đối tác, tỷ lệ bố trí OJT đúng hạn >= 95% & tăng tỷ lệ offer.\n"
            "• Lộ trình: Xét nâng lên Junior 2 (10–12tr) khi chứng minh kết quả kết nối doanh nghiệp."
        ),
    },
    "Nguyễn Thị Ngọc Ánh 1": {
        "role_std": "Role 2 · VH & CSKH Lớp",
        "rank": "Junior 2",
        "band": "10 – 12 triệu",
        "eval": (
            "• Trạng thái: Đang thử việc (đệm 85%), nhận bàn giao 40% hệ Ngắn hạn (22 lớp / 466 HV).\n"
            "• Lưu ý: Mức khởi điểm 11tr (Junior 2) cao hơn 3 NS chính thức (9tr) -> cần tiêu chí chặt."
        ),
        "next": (
            "• Nghiệm thu TV: Tự chủ trọn vẹn 22 lớp, chuyên cần >= 85%, duy trì >= 90% & ứng dụng AI.\n"
            "• Khi lên chính thức: Đổi cột HĐ sang 'Chính thức' để tự động trả lương theo Hệ số KPI."
        ),
    },
    "Doãn Thị Yến Nhi": {
        "role_std": "Role 2 · VH & CSKH Lớp",
        "rank": "Junior 3",
        "band": "9 – 10 triệu",
        "eval": (
            "• Trạng thái: Đang thử việc (đệm 85%), tiếp nhận 14 lớp KS25–26 HN (572 SV — gấp >2 lần HCM).\n"
            "• Lưu ý: Toàn cơ sở HN thực tế có 26 lớp (gồm K24 & Jaxtina HN)."
        ),
        "next": (
            "• Trọng tâm: Dùng công cụ AI lọc cảnh báo vắng/BT tự động để tránh quá tải khi nhận thêm lớp.\n"
            "• Lộ trình: Hoàn tất thử việc -> mở lộ trình xét lên Junior 2 khi gánh trọn khối PTIT HN."
        ),
    },
}

RANK_LADDER = [
    (
        "Trưởng Phòng",
        "20 – 35 triệu",
        "Chỉ tiêu Leader",
        "• Chịu trách nhiệm chiến lược QLCL & KPI đầu ra cấp công ty.\n• Quản trị nhân sự, ngân sách & chỉ tiêu vận hành toàn khối.",
        "• Toàn hệ thống Rikkei Education\n• Đa cơ sở & các chương trình đối tác lớn",
        "• Chỉ đạo chuyển đổi số toàn khối\n• Thiết lập mô hình vận hành tinh gọn bằng AI",
    ),
    (
        "Q.TP / Senior 1",
        "18 – 20 triệu",
        "Thưởng",
        "• Quyền Trưởng phòng, quản trị toàn diện chất lượng 2 hệ.\n• Tối ưu chi phí vận hành & đại diện làm việc với đối tác.",
        "• Quy mô > 100 lớp toàn viện\n• Mở rộng cơ sở mới & chương trình mới",
        "• Kiến trúc tự động hóa liên phòng ban\n• Đồng bộ dữ liệu LMS – Lark – Tuyển sinh – Kế toán",
    ),
    (
        "Senior 2",
        "15 – 18 triệu",
        "Thưởng",
        "• Quản lý vận hành & QLCL đa hệ (PTIT + Ngắn hạn).\n• Điều phối đội ngũ 5–7 NS, ban hành quy trình & báo cáo BGĐ.",
        "• Quản trị trọn 2 hệ hiện hành\n• 36 lớp PTIT + 55 lớp Ngắn hạn (~2,100 HV/SV)",
        "• Thiết kế hệ thống Dashboard & Bot cảnh báo sớm\n• Đào tạo & chuyển giao quy trình AI cho toàn phòng",
    ),
    (
        "Junior 1",
        "12 – 15 triệu",
        "Thưởng",
        "• Chuyên viên chính, chủ trì 1 hệ hoặc 1 mảng trọng yếu.\n• Chịu trách nhiệm chỉ số đầu ra chung (CSAT, Đủ ĐK, tốt nghiệp) & kèm Junior.",
        "• Chủ trì >= 30 lớp Ngắn hạn (~700+ HV)\n• Hoặc phụ trách trọn 1 cơ sở lớn",
        "• Chuẩn hóa công cụ AI dùng chung cho cả nhóm\n• Giảm tối thiểu 20% thời gian xử lý báo cáo/CSKH",
    ),
    (
        "Junior 2",
        "10 – 12 triệu",
        "Thưởng",
        "• Tự chủ hoàn toàn mảng vận hành lớn, chủ động CSKH giữ chân HV.\n• Tối ưu chất lượng đầu ra & hỗ trợ đào tạo nhân sự mới.",
        "• 14–18 lớp PTIT (~500–700 SV)\n• Hoặc 22–30 lớp Ngắn hạn (~450–650 HV)",
        "• Tự xây kịch bản/công cụ AI cảnh báo sớm\n• Tự động hóa chăm sóc học viên theo từng khóa",
    ),
    (
        "Junior 3",
        "9 – 10 triệu",
        "Thưởng",
        "• Tự chủ vận hành độc lập nhóm lớp hoặc mảng chuyên môn (Khảo thí / OJT / PTIT cơ sở).\n• Xử lý yêu cầu & sự vụ học vụ đúng SLA <= 24h.",
        "• 10–14 lớp PTIT (~240–550 SV)\n• Hoặc 18–25 lớp Ngắn hạn (~350–500 HV)",
        "• Tự thiết lập quy trình AI lọc DS vắng/thiếu BT\n• Tự động hóa báo cáo ngày/tuần cho mảng phụ trách",
    ),
    (
        "Junior 4",
        "7 – 9 triệu",
        "Thưởng",
        "• Thực thi vận hành cơ bản theo đúng quy trình & hướng dẫn có sẵn.\n• Cần quản lý giám sát, rà soát chất lượng định kỳ.",
        "• 6–10 lớp PTIT (~150–250 SV)\n• Hoặc 12–18 lớp Ngắn hạn (~200–350 HV)",
        "• Sử dụng thành thạo mẫu AI có sẵn của phòng\n• Ứng dụng hỗ trợ tổng hợp điểm danh & báo cáo tuần",
    ),
    (
        "Intern 1 / Intern 2",
        "5–7tr / <=5tr",
        "Thưởng",
        "• Hỗ trợ tác vụ hành chính, điểm danh, nhắc lịch, chuẩn bị lớp học.\n• Làm việc dưới sự kèm cặp trực tiếp, chưa chịu trách nhiệm độc lập.",
        "• Hỗ trợ 3–6 lớp theo phân công\n• Tham gia hỗ trợ sự kiện/khai giảng",
        "• Biết dùng AI soạn thông báo & kiểm tra lỗi văn bản\n• Lọc danh sách học viên cơ bản",
    ),
]

ROLE_TEMPLATES = [
    (
        "Role 1\nQuản lý ĐT & QLCL",
        "Tỷ trọng: 30%\n• Quy mô lớp PTIT (36 lớp)\n• Quy mô lớp Ngắn hạn (55 lớp)\n• Điều hành & nghiệm thu KPI đội ngũ (6 NS)",
        "Tỷ trọng: 45%\n• % SV PTIT Đủ ĐK dự thi (>= 88%)\n• % Chuyên cần & đầu ra NH (>= 85%)\n• Điểm hài lòng CSAT 2 hệ (>= 4.5/5)\n• Xử lý sự cố & báo cáo BGĐ đúng hạn",
        "Tỷ trọng: 20%\n• Vận hành báo cáo & cảnh báo tự động\n• Đào tạo, chuyển giao quy trình AI cho phòng",
        "5%\n• Phối hợp liên phòng ban\n• Đo bằng số lần bị feedback",
    ),
    (
        "Role 2\nVH & CSKH Lớp học\n(PTIT & Ngắn hạn)",
        "Tỷ trọng: 35% – 40%\n• Số lớp trực tiếp vận hành (theo Rank)\n• Số SV/HV trực tiếp chăm sóc (theo Rank)\n• Khai giảng, đồng bộ LMS & báo cáo đúng hạn",
        "Tỷ trọng: 40% – 45%\n• % Chuyên cần / % Đủ ĐK dự thi\n• Duy trì sĩ số / Xử lý lớp vắng > 20%\n• % Đạt dự án cuối khóa hoặc Quy trình ĐT\n• CSAT & phản hồi yêu cầu SV/HV <= 24h",
        "Tỷ trọng: 15% – 20%\n• AI lọc cảnh báo SV/HV vắng, chậm bài\n• Tự động hóa báo cáo & kịch bản CSKH",
        "5%\n• Phối hợp GV, Khảo thí, OJT, Tuyển sinh\n• Đo bằng số lần bị feedback",
    ),
    (
        "Role 3\nKhảo thí, TKB & Học lại\n(Bổ ngang 2 hệ)",
        "Tỷ trọng: 40% (Khảo thí)\n• Số lớp thi kết thúc môn PTIT (14%)\n• Số lớp thi module Ngắn hạn (12%)\n• An toàn quy chế, bảo mật đề & điểm (9%)\n• Phúc khảo, bảo lãnh & thù lao coi thi (5%)",
        "Tỷ trọng: 40% (TKB 20% + Học lại 20%)\n• Sắp xếp TKB & GV lớp PTIT (8%) & NH (7%)\n• Độ chính xác lịch không trùng phòng/GV (5%)\n• Tổ chức học lại PTIT đúng quy trình (15%)\n• % Đủ ĐK thi lại & nhập điểm đúng hạn (5%)",
        "Tỷ trọng: 15%\n• AI tự động hóa xếp TKB/phòng thi (8%)\n• AI tổng hợp DS học lại & gửi thông báo (7%)",
        "5%\n• Phối hợp HN, HCM, Ngắn hạn & GV coi thi\n• Đo bằng số lần bị feedback",
    ),
    (
        "Role 4\nOJT & Kết nối Doanh nghiệp\n(Bổ ngang 2 hệ)",
        "Tỷ trọng: 35%\n• Số SV PTIT kỳ thực tập OJT (15%)\n• Số HV Ngắn hạn kết nối thực tập/việc làm (12%)\n• Mở rộng & chăm sóc đầu mối DN tiếp nhận (8%)",
        "Tỷ trọng: 45%\n• % SV/HV có nơi thực tập đúng hạn >= 95% (15%)\n• Xử lý đơn dừng/đổi nơi OJT <= 48h (12%)\n• % Hoàn thành OJT & có đánh giá DN (10%)\n• Lập kế hoạch & báo cáo OJT đúng hạn (8%)",
        "Tỷ trọng: 15%\n• AI rà soát/chuẩn hóa CV & ghép DN (8%)\n• AI tổng hợp nhật ký & báo cáo OJT (7%)",
        "5%\n• Phối hợp Đào tạo, CVHT 2 miền & Doanh nghiệp\n• Đo bằng số lần bị feedback",
    ),
]


def _calc_row_height(texts_and_widths: list[tuple[Any, float]], min_h: float = 24.0, line_h: float = 14.5, pad: float = 10.0) -> float:
    """Tính chiều cao dòng tự động theo số dòng thực tế (kể cả gạch đầu dòng \\n) để không bao giờ bị cắt chữ."""
    max_lines = 1
    for val, col_w in texts_and_widths:
        if val is None or str(val).startswith("="):
            continue
        s = str(val)
        eff_w = max(col_w - 3.0, 8.0)
        lines = 0
        for part in s.split("\n"):
            lines += max(1, math.ceil(len(part) / eff_w))
        if lines > max_lines:
            max_lines = lines
    return max(min_h, max_lines * line_h + pad)


def _setup_print_and_view(ws: openpyxl.worksheet.worksheet.Worksheet, freeze: str | None = None, fit_h: int = 0) -> None:
    ws.views.sheetView[0].showGridLines = False
    if freeze:
        ws.freeze_panes = freeze
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = fit_h
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = 0.35
    ws.page_margins.right = 0.35
    ws.page_margins.top = 0.45
    ws.page_margins.bottom = 0.45


def _rank_formula(score_cell: str, gate_cell: str) -> str:
    return (
        f'=IF({gate_cell}<1,"Mức 1 - Không đạt",'
        f'IF({score_cell}>5,"Mức 5 - Xuất sắc",'
        f'IF({score_cell}>=4.75,"Mức 4 - Đạt chuẩn",'
        f'IF({score_cell}>=4,"Mức 3 - Khá","Mức 2 - Cần cải thiện"))))'
    )


def _extract_staff_from_src(wb: openpyxl.Workbook) -> list[dict[str, Any]]:
    ws1 = wb["Tổng quan"]
    staff_sheets = [s for s in wb.sheetnames if s not in ("Tổng quan", "Dữ liệu các lớp")]
    out = []
    for i, sname in enumerate(staff_sheets):
        r = 5 + i
        name = str(ws1.cell(r, 2).value or "").strip()
        rr = ROLE_RANK_MAP.get(name, {"role_std": "Role 2 · VH & CSKH Lớp", "rank": "Junior 3"})
        out.append(
            {
                "code": ws1.cell(r, 1).value,
                "name": name,
                "role_std": rr["role_std"],
                "rank": rr["rank"],
                "role": str(ws1.cell(r, 3).value or "").strip(),
                "hd": str(ws1.cell(r, 4).value or "Chính thức").strip(),
                "target_salary": ws1.cell(r, 5).value,
                "base_salary": ws1.cell(r, 6).value,
                "sheet": sname,
            }
        )
    return out


def _polish_data_classes_sheet(ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
    """Chỉnh chu lại sheet `Dữ liệu các lớp` (font, zebra striping, row heights, tắt gridlines)."""
    widths = [8.0, 42.0, 26.0, 14.0, 16.0, 50.0]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for r in range(1, ws.max_row + 1):
        v1 = str(ws.cell(r, 1).value or "")
        if r == 1:
            ws.row_dimensions[r].height = 30.0
            ws.cell(r, 1).font, ws.cell(r, 1).fill, ws.cell(r, 1).alignment = FONT_TITLE, FILL_TITLE, ALIGN_L
        elif v1.startswith(("I.", "II.")):
            ws.row_dimensions[r].height = 24.0
            ws.cell(r, 1).font, ws.cell(r, 1).fill, ws.cell(r, 1).alignment = FONT_SEC, FILL_SEC, ALIGN_L
        elif v1 == "STT":
            ws.row_dimensions[r].height = 26.0
            for c in range(1, 7):
                ws.cell(r, c).font, ws.cell(r, c).fill, ws.cell(r, c).alignment, ws.cell(r, c).border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL
        elif v1 == "TỔNG":
            ws.row_dimensions[r].height = 26.0
            for c in range(1, 7):
                ws.cell(r, c).font = FONT_RED_B if c in (4, 5) else FONT_B
                ws.cell(r, c).fill, ws.cell(r, c).border = FILL_TOTAL, BORDER_TOT
        elif any(ws.cell(r, c).value is not None for c in range(1, 7)):
            ws.row_dimensions[r].height = _calc_row_height([(ws.cell(r, c).value, widths[c - 1]) for c in range(1, 7)], min_h=23.0)
            fill = FILL_ZEBRA if r % 2 == 0 else FILL_WHITE
            for c in range(1, 7):
                ws.cell(r, c).fill = fill
                ws.cell(r, c).border = BORDER_ALL
                ws.cell(r, c).font = FONT_B if c == 2 else FONT_N
                ws.cell(r, c).alignment = ALIGN_C if c in (1, 3, 4, 5) else ALIGN_L
        else:
            ws.row_dimensions[r].height = 12.0
    _setup_print_and_view(ws, freeze="A5", fit_h=1)


def _build_role_rank_sheet(
    wb: openpyxl.Workbook,
    staff_meta: list[dict[str, Any]],
    include_salary: bool,
) -> None:
    """Sheet Khung Rank & Đánh giá Role (gạch đầu dòng rõ ràng, chiều cao dòng tự động chống cắt chữ)."""
    title = "Khung Rank & Đánh giá Role" if include_salary else "Khung Rank & Lộ trình"
    ws = wb.create_sheet(title=title, index=1)

    if include_salary:
        widths = [20.0, 28.0, 30.0, 42.0, 30.0, 42.0]
    else:
        widths = [20.0, 42.0, 40.0, 42.0, 30.0]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    max_c = len(widths)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_c)
    ws["A1"] = (
        "KHUNG 4 VAI TRÒ (ROLE) × 8 BẬC RANK KHỐI VẬN HÀNH & ĐÁNH GIÁ HIỆN TRẠNG 07 NHÂN SỰ"
        if include_salary
        else "KHUNG 4 VAI TRÒ (ROLE) × 8 BẬC RANK & LỘ TRÌNH THĂNG TIẾN BAN QLĐT (BẢN NỘI BỘ)"
    )
    ws["A1"].font, ws["A1"].fill, ws["A1"].alignment = FONT_TITLE, FILL_TITLE, ALIGN_L
    ws.row_dimensions[1].height = 30.0

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_c)
    ws["A2"] = (
        "Căn cứ chuẩn hóa: Khung lương Khối Vận hành Rikkei Education · Chấm KPI mốc 1–5 × Tỷ trọng (5.00 = Hệ số 1.00 = 100% lương KPI) · Áp dụng tuyển mới & xét nâng Rank 6 tháng/lần."
        if include_salary
        else "Bản định hướng phát triển năng lực nội bộ (không hiển thị thông tin lương) · Áp dụng đánh giá KPI hàng tháng và xét nâng bậc Rank định kỳ 6 tháng/lần."
    )
    ws["A2"].font, ws["A2"].fill, ws["A2"].alignment = FONT_SUB, FILL_SUB, ALIGN_L
    ws.row_dimensions[2].height = 24.0
    ws.row_dimensions[3].height = 10.0

    # PHẦN I: MA TRẬN 8 BẬC RANK
    r = 4
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=max_c)
    ws.cell(r, 1, "I. MA TRẬN BẬC RANK CHUẨN KHỐI VẬN HÀNH (CĂN CỨ TUYỂN MỚI & XÉT NÂNG RANK)").font = FONT_SEC
    ws.cell(r, 1).fill, ws.cell(r, 1).alignment = FILL_SEC, ALIGN_L
    for c in range(1, max_c + 1):
        ws.cell(r, c).border = BORDER_ALL
    ws.row_dimensions[r].height = 25.0
    r += 1

    if include_salary:
        h1 = ["Bậc Rank (RE)", "Khung thu nhập\n(100% KPI)", "Cơ chế\nBonus", "Phạm vi & Mức độ tự chủ", "Định mức quy mô tham chiếu\n(Role 2: VH Lớp)", "Năng lực Ứng dụng AI\n(15–20% KPI)"]
    else:
        h1 = ["Bậc Rank (RE)", "Phạm vi & Mức độ tự chủ", "Định mức quy mô tham chiếu\n(Role 2: VH Lớp)", "Năng lực Ứng dụng AI\n(15–20% KPI)", "Điều kiện xét lên bậc"]
    ws.row_dimensions[r].height = 30.0
    for c, h in enumerate(h1, start=1):
        cell = ws.cell(r, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL
    r += 1

    for idx, (rank_name, band, bonus, scope, load, ai_lvl) in enumerate(RANK_LADDER):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        if include_salary:
            vals = [rank_name, band, bonus, scope, load, ai_lvl]
        else:
            cond = "• Đạt KPI >= 4.75/5.0 (3–6 tháng)\n• Đạt chuẩn quy mô lớp & năng lực AI bậc tiếp"
            vals = [rank_name, scope, load, ai_lvl, cond]
        ws.row_dimensions[r].height = _calc_row_height([(vals[c - 1], widths[c - 1]) for c in range(1, max_c + 1)], min_h=34.0)
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(r, c, v)
            cell.fill, cell.border = fill, BORDER_ALL
            cell.font = FONT_B if c == 1 else (FONT_RED_B if (include_salary and c == 2) else FONT_N)
            cell.alignment = ALIGN_C if (c == 1 or (include_salary and c in (2, 3))) else ALIGN_L_TOP
        r += 1

    # PHẦN II: BỘ TIÊU CHÍ CHUẨN 4 ROLE
    ws.row_dimensions[r].height = 12.0
    r += 1
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=max_c)
    ws.cell(r, 1, "II. BỘ TIÊU CHÍ KPI CHUẨN HÓA THEO 04 VAI TRÒ (CHẤM MỐC 1–5 × TỶ TRỌNG · 5.00 = HỆ SỐ 1.00)").font = FONT_SEC
    ws.cell(r, 1).fill, ws.cell(r, 1).alignment = FILL_SEC, ALIGN_L
    for c in range(1, max_c + 1):
        ws.cell(r, c).border = BORDER_ALL
    ws.row_dimensions[r].height = 25.0
    r += 1

    h2 = ["Vai trò chuẩn\n(Role)", "Nhiệm vụ chính\n(Sản lượng — trần 120%)", "Kết quả đầu ra & CSKH\n(Chất lượng — trần 100%)", "Ứng dụng AI\n(15–20%)", "Phối hợp\n(5%)"]
    if include_salary:
        h2.append("Nguyên tắc áp dụng\nkhi tuyển mới")
    ws.row_dimensions[r].height = 30.0
    for c, h in enumerate(h2, start=1):
        cell = ws.cell(r, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL
    r += 1

    for idx, (role_lbl, p1, p2, p3, p4) in enumerate(ROLE_TEMPLATES):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        vals = [role_lbl, p1, p2, p3, p4]
        if include_salary:
            vals.append("• Xác định Role (1–4) theo mảng tuyển\n• Đánh giá năng lực chốt Rank (J4/J3/J2)\n• Áp ngay khung lương & định mức lớp tương ứng")
        # Map width safely for 5 or 6 columns
        ws.row_dimensions[r].height = _calc_row_height([(vals[c - 1], widths[c - 1]) for c in range(1, max_c + 1)], min_h=58.0)
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(r, c, v)
            cell.fill, cell.border = fill, BORDER_ALL
            cell.font = FONT_B if c == 1 else FONT_N
            cell.alignment = ALIGN_C if c == 1 else ALIGN_L_TOP
        r += 1

    # PHẦN III: ĐÁNH GIÁ HIỆN TRẠNG 7 NHÂN SỰ (Bản GĐ) / QUY TẮC XÉT NÂNG RANK (Bản Nhân sự)
    ws.row_dimensions[r].height = 12.0
    r += 1
    if include_salary:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=max_c)
        ws.cell(r, 1, "III. ĐÁNH GIÁ HIỆN TRẠNG CÔNG VIỆC & LỘ TRÌNH RANK CỦA 07 NHÂN SỰ (TRÌNH GIÁM ĐỐC ĐÀO TẠO)").font = FONT_SEC
        ws.cell(r, 1).fill, ws.cell(r, 1).alignment = FILL_SEC, ALIGN_L
        for c in range(1, max_c + 1):
            ws.cell(r, c).border = BORDER_ALL
        ws.row_dimensions[r].height = 25.0
        r += 1

        h3 = ["Họ và tên", "Role chuẩn", "Rank & Mức hiện tại", "Đánh giá thực trạng công việc so với Rank", "Hợp đồng", "Khuyến nghị & Lộ trình nâng Rank"]
        ws.row_dimensions[r].height = 28.0
        for c, h in enumerate(h3, start=1):
            cell = ws.cell(r, c, h)
            cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL
        r += 1

        for idx, meta in enumerate(staff_meta):
            info = ROLE_RANK_MAP[meta["name"]]
            sal_m = f"{meta['target_salary'] / 1_000_000:.0f} triệu"
            is_prob = "thử việc" in meta["hd"].lower()
            fill = FILL_PROB if is_prob else (FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE)
            vals = [
                meta["name"],
                meta["role_std"],
                f"{info['rank']}\n({sal_m} · khung {info['band']})",
                info["eval"],
                meta["hd"],
                info["next"],
            ]
            ws.row_dimensions[r].height = _calc_row_height([(vals[c - 1], widths[c - 1]) for c in range(1, max_c + 1)], min_h=46.0)
            for c, v in enumerate(vals, start=1):
                cell = ws.cell(r, c, v)
                cell.fill, cell.border = fill, BORDER_ALL
                cell.font = FONT_B if c in (1, 3) else FONT_N
                cell.alignment = ALIGN_C if c in (2, 3, 5) else ALIGN_L_TOP
            r += 1
    else:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=max_c)
        ws.cell(r, 1, "III. QUY TẮC XÉT NÂNG RANK ĐỊNH KỲ (6 THÁNG / LẦN)").font = FONT_SEC
        ws.cell(r, 1).fill, ws.cell(r, 1).alignment = FILL_SEC, ALIGN_L
        for c in range(1, max_c + 1):
            ws.cell(r, c).border = BORDER_ALL
        ws.row_dimensions[r].height = 25.0
        r += 1

        rules = [
            "• Điều kiện KPI: Đạt điểm bình quân >= 4.75 / 5.00 (Xếp loại Mức 4 – Mức 5) trong tối thiểu 3–6 tháng liên tiếp và không vi phạm Cổng chặn lỗi nghiêm trọng.",
            "• Điều kiện Quy mô & Chất lượng: Đảm nhiệm đạt hoặc vượt định mức số lớp / học viên của bậc Rank kế tiếp và duy trì chỉ số đầu ra (chuyên cần, Đủ ĐK thi, CSAT) đạt chuẩn.",
            "• Điều kiện Ứng dụng AI: Có tối thiểu 01 quy trình hoặc công cụ AI được nghiệm thu giúp tối ưu năng suất vận hành cho mảng phụ trách hoặc chia sẻ cho đồng đội.",
        ]
        for txt in rules:
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=max_c)
            c = ws.cell(r, 1, txt)
            c.font, c.alignment, c.fill = FONT_N, ALIGN_L, FILL_WHITE
            for ci in range(1, max_c + 1):
                ws.cell(r, ci).border = BORDER_ALL
            ws.row_dimensions[r].height = 28.0
            r += 1

    _setup_print_and_view(ws, freeze="A6", fit_h=0)


def _transform_staff_sheet(
    ws: openpyxl.worksheet.worksheet.Worksheet,
    meta: dict[str, Any],
    s1_row: int,
    include_salary: bool,
    s1_base_col: str = "H",
    s1_kpi_col: str = "I",
) -> dict[str, int]:
    """Chuyển sheet nhân sự sang 8 cột chuẩn (A..H) với trình bày chỉnh chu & chiều cao dòng tự động."""
    hdr_r = next((rr for rr in range(1, 6) if str(ws.cell(rr, 1).value or "").strip() == "Mã KPI"), 3)

    sum_banner_r = None
    for r in range(hdr_r + 1, ws.max_row + 1):
        if "TỔNG HỢP ĐIỂM KPI" in str(ws.cell(r, 1).value or "").upper():
            sum_banner_r = r
            break
    assert sum_banner_r is not None, f"Cannot find summary banner on {ws.title}"

    for rng in list(ws.merged_cells.ranges):
        if rng.min_row >= sum_banner_r:
            ws.unmerge_cells(str(rng))
    ws.delete_rows(sum_banner_r, ws.max_row - sum_banner_r + 1)

    for rng in list(ws.merged_cells.ranges):
        if rng.min_col == 1 and rng.max_col == 7:
            r_min, r_max = rng.min_row, rng.max_row
            ws.unmerge_cells(str(rng))
            ws.merge_cells(start_row=r_min, start_column=1, end_row=r_max, end_column=8)

    # Row 1 title polish
    ws.row_dimensions[1].height = 30.0
    ws["A1"].font, ws["A1"].fill, ws["A1"].alignment = FONT_TITLE, FILL_TITLE, ALIGN_L

    if hdr_r >= 3:
        ws["A2"] = (
            f"{meta['role_std']} · Bậc Rank: {meta['rank']} | Nhập số liệu thực đạt vào ô màu vàng (Cột E). "
            "Mỗi đầu việc chấm theo mốc 1–5 (Cột F) rồi nhân Tỷ trọng (Cột G = F × C). Đạt 5.00 = Hệ số KPI 1.00."
        )
        ws["A2"].font, ws["A2"].fill, ws["A2"].alignment = FONT_SUB, FILL_SUB, ALIGN_L
        ws.row_dimensions[2].height = 24.0

    hdr_labels = [
        "Mã KPI",
        "Đầu việc con / Tiêu chí đánh giá",
        "Tỷ trọng",
        "Mục tiêu\n(100%)",
        "Thực đạt\n(Nhập)",
        "Điểm đánh giá\n(Mốc 1–5)",
        "Điểm sau\ntỷ trọng",
        "Công cụ / Nguồn đo lường",
    ]
    ws.row_dimensions[hdr_r].height = 30.0
    for c, h in enumerate(hdr_labels, start=1):
        cell = ws.cell(hdr_r, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL

    g_rows: list[tuple[int, str]] = []
    bonus_tot_r: int | None = None
    bonus_start_r: int | None = None
    bonus_end_r: int | None = None
    cur_group_start: int | None = None

    for r in range(hdr_r + 1, sum_banner_r):
        a_val = str(ws.cell(r, 1).value or "").strip()
        old_f = ws.cell(r, 6).value
        old_g = ws.cell(r, 7).value

        if not a_val:
            ws.row_dimensions[r].height = 12.0
            continue

        if a_val[0].isdigit() and "." in a_val[:4]:
            ws.cell(r, 1).font, ws.cell(r, 1).fill, ws.cell(r, 1).alignment = FONT_SEC, FILL_SEC, ALIGN_L
            for ci in range(1, 9):
                ws.cell(r, ci).fill = FILL_SEC
                ws.cell(r, ci).border = BORDER_ALL
            ws.row_dimensions[r].height = 24.0
            cur_group_start = r + 1
            continue

        if "ĐIỂM CỘNG PHÁT SINH" in a_val.upper():
            ws.cell(r, 1).value = "ĐIỂM CỘNG PHÁT SINH ĐỘT XUẤT (Tối đa +1.00 điểm hệ 5.0 khi 4 nhóm chính >= 4.00/5.00)"
            ws.cell(r, 1).font, ws.cell(r, 1).alignment = FONT_SEC, ALIGN_L
            for ci in range(1, 9):
                ws.cell(r, ci).fill = FILL_BONUS
                ws.cell(r, ci).border = BORDER_ALL
            ws.row_dimensions[r].height = 24.0
            bonus_start_r = r + 1
            continue

        ws.cell(r, 8).value = old_g
        ws.cell(r, 8).font = FONT_N
        ws.cell(r, 8).alignment = ALIGN_L
        ws.cell(r, 8).border = BORDER_ALL

        if a_val.startswith("TỔNG G"):
            g_end = r - 1
            assert cur_group_start is not None
            c_f = ws.cell(r, 6, f"=IF(C{r}=0,0,G{r}/C{r})")
            c_f.font, c_f.alignment, c_f.number_format = FONT_B, ALIGN_C, "0.00"
            c_g = ws.cell(r, 7, f"=SUM(G{cur_group_start}:G{g_end})")
            c_g.font, c_g.alignment, c_g.number_format = FONT_RED_B, ALIGN_C, "0.00"
            ws.cell(r, 8).value = None
            for ci in range(1, 9):
                ws.cell(r, ci).fill = FILL_SUBTOT
                ws.cell(r, ci).border = BORDER_ALL
            ws.row_dimensions[r].height = 24.0
            lbl = str(ws.cell(r, 2).value or "").replace("Tổng điểm ", "")
            g_rows.append((r, lbl))
            continue

        if a_val == "TỔNG THƯỞNG":
            bonus_tot_r = r
            bonus_end_r = r - 1
            ws.cell(r, 2).value = "Tổng điểm cộng phát sinh ngoài kế hoạch (trần +1.00 điểm hệ 5.0)"
            ws.cell(r, 6).value = None
            c_g = ws.cell(r, 7, f"=MIN(SUM(G{bonus_start_r}:G{bonus_end_r}),1)")
            c_g.font, c_g.alignment, c_g.number_format = FONT_GREEN_B, ALIGN_C, "0.00"
            ws.cell(r, 8).value = None
            for ci in range(1, 9):
                ws.cell(r, ci).fill = FILL_BONUS
                ws.cell(r, ci).border = BORDER_ALL
            ws.row_dimensions[r].height = 24.0
            continue

        if a_val.startswith("PS-"):
            d_num = ws.cell(r, 4).value
            if isinstance(d_num, (int, float)):
                ws.cell(r, 4).value = round(d_num / 20.0, 3)
                ws.cell(r, 4).number_format = "0.00"
            ws.cell(r, 6, None).border = BORDER_ALL
            c_g = ws.cell(r, 7, f"=E{r}*D{r}")
            c_g.font, c_g.alignment, c_g.number_format = FONT_B, ALIGN_C, "0.00"
            c_g.border = BORDER_ALL
            ws.row_dimensions[r].height = _calc_row_height([(ws.cell(r, 2).value, 64.0), (ws.cell(r, 8).value, 48.0)], min_h=25.0)
            continue

        if isinstance(old_f, str) and "MIN(" in old_f:
            cap = "1.2" if ",1.2)" in old_f else "1"
            c_f = ws.cell(r, 6, f"=IF(D{r}=0,0,MIN(E{r}/D{r},{cap})*5)")
            c_f.font, c_f.alignment, c_f.number_format = FONT_B, ALIGN_C, "0.00"
            c_f.border = BORDER_ALL

            c_g = ws.cell(r, 7, f"=F{r}*C{r}")
            c_g.font, c_g.alignment, c_g.number_format = FONT_B, ALIGN_C, "0.00"
            c_g.border = BORDER_ALL

            # Chuẩn hóa lại font & fill cho ô dữ liệu (giữ màu vàng ô nhập Cột E)
            ws.cell(r, 1).font, ws.cell(r, 1).alignment = FONT_B, ALIGN_C
            ws.cell(r, 2).font, ws.cell(r, 2).alignment = FONT_N, ALIGN_L
            ws.cell(r, 3).font, ws.cell(r, 3).alignment = FONT_N, ALIGN_C
            ws.cell(r, 4).font, ws.cell(r, 4).alignment = FONT_N, ALIGN_C
            ws.cell(r, 5).font, ws.cell(r, 5).alignment, ws.cell(r, 5).fill = FONT_IN, ALIGN_C, FILL_INPUT
            for ci in (1, 2, 3, 4, 6, 7, 8):
                ws.cell(r, ci).fill = FILL_WHITE
                ws.cell(r, ci).border = BORDER_ALL
            ws.cell(r, 5).border = BORDER_ALL
            ws.row_dimensions[r].height = _calc_row_height([(ws.cell(r, 2).value, 64.0), (ws.cell(r, 8).value, 48.0)], min_h=26.0)

    assert len(g_rows) == 4 and bonus_tot_r is not None, f"Expected 4 groups & bonus on {ws.title}"

    # Bảng Tổng hợp phía dưới
    cur_r = sum_banner_r
    ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=8)
    title_sum = (
        "TỔNG HỢP ĐIỂM KPI (MỐC 1–5 × TỶ TRỌNG) & TÍNH LƯƠNG KPI THÁNG"
        if include_salary
        else "TỔNG HỢP ĐIỂM KPI (MỐC 1–5 × TỶ TRỌNG) & QUY ĐỔI HỆ SỐ KPI THÁNG"
    )
    c_sh = ws.cell(cur_r, 1, title_sum)
    c_sh.font, c_sh.fill, c_sh.alignment = FONT_HDR, FILL_HDR, ALIGN_L
    ws.row_dimensions[cur_r].height = 25.0
    cur_r += 1

    if include_salary:
        sum_hdrs = ["Đầu mục lớn", "Tỷ trọng", "Điểm nhóm\n(1–5)", "Điểm sau\ntỷ trọng", "Điểm chốt\n(/5.0)", "Hệ số nhóm", "Quỹ lương KPI", "Ghi chú"]
    else:
        sum_hdrs = ["Đầu mục lớn", "Tỷ trọng", "Điểm nhóm\n(1–5)", "Điểm sau\ntỷ trọng", "Điểm chốt\n(/5.0)", "Đạt / Chuẩn\nnhóm", "Đóng góp\nHệ số KPI", "Ghi chú"]
    ws.row_dimensions[cur_r].height = 28.0
    for c, h in enumerate(sum_hdrs, start=1):
        cell = ws.cell(cur_r, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = FONT_B, FILL_SEC, ALIGN_C, BORDER_ALL
    cur_r += 1

    s_start = cur_r
    g_sum_rows: list[int] = []
    for idx_g, (g_r, g_lbl) in enumerate(g_rows):
        ws.row_dimensions[cur_r].height = 24.0
        fill = FILL_ZEBRA if idx_g % 2 == 1 else FILL_WHITE
        ws.cell(cur_r, 1, g_lbl).font = FONT_N
        ws.cell(cur_r, 1).alignment = ALIGN_L
        c2 = ws.cell(cur_r, 2, f"=C{g_r}")
        c2.font, c2.alignment, c2.number_format = FONT_N, ALIGN_C, "0%"
        c3 = ws.cell(cur_r, 3, f"=F{g_r}")
        c3.font, c3.alignment, c3.number_format = FONT_B, ALIGN_C, "0.00"
        c4 = ws.cell(cur_r, 4, f"=G{g_r}")
        c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.00"
        c5 = ws.cell(cur_r, 5, f"=D{cur_r}")
        c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.00"
        if include_salary:
            c6 = ws.cell(cur_r, 6, f"=E{cur_r}/5")
            c6.font, c6.alignment, c6.number_format = FONT_N, ALIGN_C, "0.00"
            c7 = ws.cell(cur_r, 7, f"='Tổng quan'!{s1_kpi_col}{s1_row}*B{cur_r}")
            c7.font, c7.alignment, c7.number_format = FONT_N, ALIGN_R, "#,##0"
        else:
            c6 = ws.cell(cur_r, 6, f"=IF(B{cur_r}=0,0,E{cur_r}/(B{cur_r}*5))")
            c6.font, c6.alignment, c6.number_format = FONT_N, ALIGN_C, "0.0%"
            c7 = ws.cell(cur_r, 7, f"=E{cur_r}/5")
            c7.font, c7.alignment, c7.number_format = FONT_B, ALIGN_C, "0.00"
        ws.cell(cur_r, 8, None)
        for col_i in range(1, 9):
            ws.cell(cur_r, col_i).fill = fill
            ws.cell(cur_r, col_i).border = BORDER_ALL
        g_sum_rows.append(cur_r)
        cur_r += 1
    s_main_end = cur_r - 1

    b_sum_r = cur_r
    ws.row_dimensions[cur_r].height = 24.0
    ws.cell(cur_r, 1, "Cộng thêm: Phát sinh đột xuất").font = FONT_N
    c2 = ws.cell(cur_r, 2, 0)
    c2.alignment, c2.number_format = ALIGN_C, "0%"
    ws.cell(cur_r, 3, None).alignment = ALIGN_C
    c4 = ws.cell(cur_r, 4, f"=G{bonus_tot_r}")
    c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.00"
    c5 = ws.cell(cur_r, 5, f"=IF(SUM(D{s_start}:D{s_main_end})>=4,D{cur_r},0)")
    c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.00"
    c6 = ws.cell(cur_r, 6, f"=E{cur_r}/5")
    c6.font, c6.alignment, c6.number_format = FONT_GREEN_B, ALIGN_C, "+0.0%"
    c7 = ws.cell(cur_r, 7, 0 if include_salary else f"=E{cur_r}/5")
    c7.font, c7.alignment = FONT_N, (ALIGN_R if include_salary else ALIGN_C)
    c7.number_format = "#,##0" if include_salary else "0.00"
    ws.cell(cur_r, 8, "Kích hoạt khi 4 nhóm chính >= 4.00 / 5.00").font = FONT_MUTED
    for col_i in range(1, 9):
        ws.cell(cur_r, col_i).fill = FILL_WHITE
        ws.cell(cur_r, col_i).border = BORDER_ALL
    cur_r += 1

    tot_r = cur_r
    ws.row_dimensions[cur_r].height = 26.0
    ws.cell(cur_r, 1, "TỔNG ĐIỂM KPI (THANG 5.0)").font = FONT_B
    c2 = ws.cell(cur_r, 2, f"=SUM(B{s_start}:B{s_main_end})")
    c2.font, c2.alignment, c2.number_format = FONT_B, ALIGN_C, "0%"
    c3 = ws.cell(cur_r, 3, f"=SUM(D{s_start}:D{s_main_end})")
    c3.font, c3.alignment, c3.number_format = FONT_B, ALIGN_C, "0.00"
    c4 = ws.cell(cur_r, 4, f"=SUM(D{s_start}:D{b_sum_r})")
    c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.00"
    c5 = ws.cell(cur_r, 5, f"=SUM(E{s_start}:E{b_sum_r})")
    c5.font, c5.alignment, c5.number_format = FONT_RED_B, ALIGN_C, "0.00"
    c6 = ws.cell(cur_r, 6, f"=E{cur_r}/5")
    c6.font, c6.alignment, c6.number_format = FONT_B, ALIGN_C, "0.0%"
    c7 = ws.cell(cur_r, 7, f"=SUM(G{s_start}:G{s_main_end})" if include_salary else f"=E{cur_r}/5")
    c7.font, c7.alignment = FONT_B, (ALIGN_R if include_salary else ALIGN_C)
    c7.number_format = "#,##0" if include_salary else "0.00"
    ws.cell(cur_r, 8, "5.00 điểm = Hệ số KPI 1.00 = 100% lương KPI").font = FONT_MUTED
    for col_i in range(1, 9):
        ws.cell(cur_r, col_i).fill = FILL_SUBTOT
        ws.cell(cur_r, col_i).border = BORDER_TOT
    cur_r += 1

    gate_r = cur_r
    ws.row_dimensions[cur_r].height = 25.0
    ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=3)
    ws.cell(cur_r, 1, "CỔNG CHẶN LỖI NGHIÊM TRỌNG? (Nhập 'Có' / 'Không')").font = FONT_B
    c4 = ws.cell(cur_r, 4, "Không")
    c4.font, c4.alignment, c4.fill = FONT_IN, ALIGN_C, FILL_INPUT
    c5 = ws.cell(cur_r, 5, f'=IF(OR(D{cur_r}="Có",E{tot_r}<3),0.5,1)')
    c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.0"
    ws.cell(cur_r, 6, "Hệ số KPI chốt:").font = FONT_B
    ws.cell(cur_r, 6).alignment = ALIGN_R
    c7 = ws.cell(cur_r, 7, f"=ROUND((E{tot_r}/5)*E{cur_r},2)")
    c7.font, c7.alignment, c7.number_format = FONT_RED_B, ALIGN_C, "0.00"
    c8 = ws.cell(cur_r, 8, _rank_formula(f"E{tot_r}", f"E{cur_r}"))
    c8.font, c8.alignment = FONT_B, ALIGN_C
    for col_i in range(1, 9):
        if col_i != 4:
            ws.cell(cur_r, col_i).fill = FILL_WHITE
        ws.cell(cur_r, col_i).border = BORDER_ALL
    cur_r += 1

    final_r = cur_r
    if include_salary:
        ws.row_dimensions[cur_r].height = 28.0
        ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=4)
        ws.cell(cur_r, 1, "LƯƠNG KPI THỰC LĨNH & TỔNG THU NHẬP THÁNG (CỨNG + KPI)").font = FONT_B
        ws.cell(cur_r, 5, "Lương KPI:").font = FONT_B
        ws.cell(cur_r, 5).alignment = ALIGN_R
        c6 = ws.cell(cur_r, 6, f"=ROUND(G{tot_r}*G{gate_r},-3)")
        c6.font, c6.alignment, c6.number_format = FONT_RED_B, ALIGN_R, "#,##0"
        c7 = ws.cell(cur_r, 7, f"='Tổng quan'!{s1_base_col}{s1_row}+F{cur_r}")
        c7.font, c7.alignment, c7.number_format = FONT_RED_B, ALIGN_R, "#,##0"
        ws.cell(cur_r, 8, "Đồng bộ Lương cứng & Quỹ KPI từ sheet Tổng quan").font = FONT_MUTED
        for col_i in range(1, 9):
            ws.cell(cur_r, col_i).fill = FILL_TOTAL
            ws.cell(cur_r, col_i).border = BORDER_TOT
    else:
        ws.row_dimensions[cur_r].height = 28.0
        ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=5)
        ws.cell(cur_r, 1, "KẾT QUẢ QUY ĐỔI HỆ SỐ KPI THÁNG (5.00 ĐIỂM = HỆ SỐ 1.00 = 100% LƯƠNG KPI)").font = FONT_B
        c6 = ws.cell(cur_r, 6, f"=G{gate_r}")
        c6.font, c6.alignment, c6.number_format = FONT_RED_B, ALIGN_C, "0.00"
        ws.merge_cells(start_row=cur_r, start_column=7, end_row=cur_r, end_column=8)
        c7 = ws.cell(cur_r, 7, f'=TEXT(G{gate_r},"0.0%") & " mức lương KPI mục tiêu"')
        c7.font, c7.alignment = FONT_B, ALIGN_C
        for col_i in range(1, 9):
            ws.cell(cur_r, col_i).fill = FILL_TOTAL
            ws.cell(cur_r, col_i).border = BORDER_TOT

        sig_r = cur_r + 2
        ws.row_dimensions[sig_r].height = 22.0
        ws.cell(sig_r, 2, "NHÂN SỰ XÁC NHẬN KẾT QUẢ KPI").font = FONT_B
        ws.cell(sig_r, 2).alignment = ALIGN_C
        ws.cell(sig_r, 8, "QUẢN LÝ TRỰC TIẾP XÁC NHẬN").font = FONT_B
        ws.cell(sig_r, 8).alignment = ALIGN_C
        ws.row_dimensions[sig_r + 1].height = 18.0
        ws.cell(sig_r + 1, 2, "(Ký và ghi rõ họ tên)").font = FONT_MUTED
        ws.cell(sig_r + 1, 2).alignment = ALIGN_C
        ws.cell(sig_r + 1, 8, "(Ký và ghi rõ họ tên)").font = FONT_MUTED
        ws.cell(sig_r + 1, 8).alignment = ALIGN_C

    for col_ltr, w in STAFF_COL_WIDTHS.items():
        ws.column_dimensions[col_ltr].width = w

    _setup_print_and_view(ws, freeze=f"C{hdr_r + 1}", fit_h=0)

    return {
        "g1": g_sum_rows[0],
        "g2": g_sum_rows[1],
        "g3": g_sum_rows[2],
        "g4": g_sum_rows[3],
        "bonus": b_sum_r,
        "tot": tot_r,
        "gate": gate_r,
        "final": final_r,
    }


def _build_version(out_path: Path, include_salary: bool) -> Path:
    wb = openpyxl.load_workbook(SRC_FILE, data_only=False)
    staff_meta = _extract_staff_from_src(wb)

    _build_role_rank_sheet(wb, staff_meta, include_salary=include_salary)
    _polish_data_classes_sheet(wb["Dữ liệu các lớp"])

    refs: dict[str, dict[str, int]] = {}
    for i, meta in enumerate(staff_meta):
        s1_row = 5 + i
        refs[meta["sheet"]] = _transform_staff_sheet(
            wb[meta["sheet"]],
            meta,
            s1_row=s1_row,
            include_salary=include_salary,
            s1_base_col="H",
            s1_kpi_col="I",
        )

    ws1 = wb["Tổng quan"]
    for rng in list(ws1.merged_cells.ranges):
        ws1.unmerge_cells(str(rng))
    ws1.delete_rows(1, ws1.max_row + 1)

    if include_salary:
        widths = [8.0, 23.0, 24.0, 12.0, 34.0, 11.0, 15.0, 14.0, 14.0, 12.0, 12.0, 11.0, 10.0, 12.0, 12.0, 13.0, 16.0]
        for i, w in enumerate(widths, start=1):
            ws1.column_dimensions[get_column_letter(i)].width = w

        ws1.merge_cells("A1:Q1")
        ws1["A1"] = "TỔNG QUAN CƠ CẤU LƯƠNG, RANK & KPI BAN QLĐT (07 NHÂN SỰ · BẢN TRÌNH GIÁM ĐỐC ĐÀO TẠO DUYỆT)"
        ws1["A1"].font, ws1["A1"].fill, ws1["A1"].alignment = FONT_TITLE, FILL_TITLE, ALIGN_L
        ws1.row_dimensions[1].height = 30.0

        ws1.merge_cells("A2:Q2")
        ws1["A2"] = (
            "Lương cứng: 5.310.000 đ | Quỹ chuẩn 100% KPI: 75.000.000 đ | Chuẩn hóa 4 Role × 8 Bậc Rank (Khung Vận hành Rikkei Education) | "
            "Chấm mốc 1–5 × Tỷ trọng → Tổng điểm /5.0 → Hệ số KPI (5.00 = 1.00 = 100% lương KPI)."
        )
        ws1["A2"].font, ws1["A2"].fill, ws1["A2"].alignment = FONT_SUB, FILL_SUB, ALIGN_L
        ws1.row_dimensions[2].height = 24.0
        ws1.row_dimensions[3].height = 10.0

        hdrs = [
            "Mã NS", "Họ và tên", "Role chuẩn", "Bậc Rank", "Vai trò phụ trách", "HĐ",
            "Thu nhập mục tiêu\n(100%)", "Lương cứng", "Lương KPI", "Nhiệm vụ\nchính",
            "Kết quả\nđầu ra", "Ứng dụng\nAI", "Phối hợp", "Tổng điểm\n(/5.0)",
            "Hệ số KPI", "Thưởng", "THỰC LĨNH\nTHÁNG",
        ]
        ws1.row_dimensions[4].height = 32.0
        for c, h in enumerate(hdrs, start=1):
            cell = ws1.cell(4, c, h)
            cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL

        for i, meta in enumerate(staff_meta):
            r = 5 + i
            sh = f"'{meta['sheet']}'"
            rf = refs[meta["sheet"]]
            is_prob = "thử việc" in meta["hd"].lower() or meta["hd"] == "Có"
            fill = FILL_PROB if is_prob else (FILL_ZEBRA if i % 2 == 1 else FILL_WHITE)
            ws1.row_dimensions[r].height = 28.0
            vals = [
                meta["code"], meta["name"], meta["role_std"], meta["rank"], meta["role"], meta["hd"],
                meta["target_salary"], meta["base_salary"], f"=G{r}-H{r}",
                f"={sh}!E{rf['g1']}", f"={sh}!E{rf['g2']}", f"={sh}!E{rf['g3']}", f"={sh}!E{rf['g4']}",
                f"={sh}!E{rf['tot']}", f"={sh}!G{rf['gate']}", 0,
                f'=IF(F{r}="Thử việc",ROUND(G{r}*0.85+P{r},-3),H{r}+{sh}!F{rf["final"]}+P{r})',
            ]
            for c, v in enumerate(vals, start=1):
                cell = ws1.cell(r, c, v)
                cell.border, cell.fill = BORDER_ALL, fill
                if c in (1, 4, 6):
                    cell.font, cell.alignment = FONT_B if c in (1, 4) else FONT_N, ALIGN_C
                elif c in (2, 3, 5):
                    cell.font, cell.alignment = FONT_B if c == 2 else FONT_N, ALIGN_L
                elif c in (7, 8, 9, 16, 17):
                    cell.font = FONT_RED_B if c == 17 else (FONT_IN if c in (7, 8, 16) else FONT_N)
                    cell.alignment, cell.number_format = ALIGN_R, "#,##0"
                else:
                    cell.font = FONT_RED_B if c in (14, 15) else FONT_N
                    cell.alignment, cell.number_format = ALIGN_C, "0.00"

        tot_r = 12
        ws1.row_dimensions[tot_r].height = 28.0
        ws1.cell(tot_r, 1, "TỔNG").font = FONT_B
        ws1.cell(tot_r, 1).alignment = ALIGN_C
        ws1.merge_cells(f"B{tot_r}:F{tot_r}")
        ws1.cell(tot_r, 2, "TỔNG QUỸ LƯƠNG BAN QLĐT (07 NHÂN SỰ)").font = FONT_B
        for col_i, form, fmt in [
            (7, "=SUM(G5:G11)", "#,##0"), (8, "=SUM(H5:H11)", "#,##0"), (9, "=SUM(I5:I11)", "#,##0"),
            (14, "=AVERAGE(N5:N11)", "0.00"), (15, "=AVERAGE(O5:O11)", "0.00"),
            (16, "=SUM(P5:P11)", "#,##0"), (17, "=SUM(Q5:Q11)", "#,##0"),
        ]:
            cell = ws1.cell(tot_r, col_i, form)
            cell.font = FONT_RED_B if col_i in (14, 15, 17) else FONT_B
            cell.alignment = ALIGN_C if col_i in (14, 15) else ALIGN_R
            cell.number_format = fmt
        for c in range(1, 18):
            ws1.cell(tot_r, c).fill = FILL_TOTAL
            ws1.cell(tot_r, c).border = BORDER_TOT

        sig_r = 15
        ws1.row_dimensions[sig_r].height = 30.0
        for cs, ce, lbl in [
            (1, 4, "NGƯỜI ĐỀ XUẤT\n(Trưởng phòng QLĐT)"),
            (7, 11, "GIÁM ĐỐC ĐÀO TẠO\n(Phê duyệt Khung Rank, KPI & Lương)"),
            (13, 17, "PHÒNG NHÂN SỰ (HR)\n(Xác nhận áp dụng)"),
        ]:
            ws1.merge_cells(start_row=sig_r, start_column=cs, end_row=sig_r, end_column=ce)
            c = ws1.cell(sig_r, cs, lbl)
            c.font, c.alignment = FONT_B, ALIGN_C
            ws1.merge_cells(start_row=sig_r + 1, start_column=cs, end_row=sig_r + 1, end_column=ce)
            c2 = ws1.cell(sig_r + 1, cs, "(Ký và ghi rõ họ tên)")
            c2.font, c2.alignment = FONT_MUTED, ALIGN_C
    else:
        widths = [8.0, 23.0, 24.0, 12.0, 34.0, 11.0, 13.0, 13.0, 12.0, 11.0, 11.0, 13.0, 11.0, 13.0, 20.0]
        for i, w in enumerate(widths, start=1):
            ws1.column_dimensions[get_column_letter(i)].width = w

        ws1.merge_cells("A1:O1")
        ws1["A1"] = "TỔNG HỢP ĐÁNH GIÁ KPI HÀNG THÁNG — BAN QLĐT (MỐC 1–5 × TỶ TRỌNG · BẢN GỬI NHÂN SỰ)"
        ws1["A1"].font, ws1["A1"].fill, ws1["A1"].alignment = FONT_TITLE, FILL_TITLE, ALIGN_L
        ws1.row_dimensions[1].height = 30.0

        ws1.merge_cells("A2:O2")
        ws1["A2"] = (
            "Bản đánh giá KPI nội bộ hàng tháng (không hiển thị thông tin lương) | "
            "Mỗi đầu việc chấm mốc 1–5 × Tỷ trọng → Tổng điểm /5.0 → Hệ số KPI (5.00 điểm = Hệ số 1.00 = 100% lương KPI)."
        )
        ws1["A2"].font, ws1["A2"].fill, ws1["A2"].alignment = FONT_SUB, FILL_SUB, ALIGN_L
        ws1.row_dimensions[2].height = 24.0
        ws1.row_dimensions[3].height = 10.0

        hdrs = [
            "Mã NS", "Họ và tên", "Role chuẩn", "Bậc Rank", "Vai trò phụ trách", "HĐ",
            "Nhiệm vụ\nchính", "Kết quả\nđầu ra", "Ứng dụng\nAI", "Phối hợp", "Phát sinh",
            "Tổng điểm\n(/5.0)", "Cổng chặn", "Hệ số KPI", "Xếp loại\n(Mức 1–5)",
        ]
        ws1.row_dimensions[4].height = 32.0
        for c, h in enumerate(hdrs, start=1):
            cell = ws1.cell(4, c, h)
            cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL

        for i, meta in enumerate(staff_meta):
            r = 5 + i
            sh = f"'{meta['sheet']}'"
            rf = refs[meta["sheet"]]
            is_prob = "thử việc" in meta["hd"].lower() or meta["hd"] == "Có"
            fill = FILL_PROB if is_prob else (FILL_ZEBRA if i % 2 == 1 else FILL_WHITE)
            ws1.row_dimensions[r].height = 28.0
            vals = [
                meta["code"], meta["name"], meta["role_std"], meta["rank"], meta["role"], meta["hd"],
                f"={sh}!E{rf['g1']}", f"={sh}!E{rf['g2']}", f"={sh}!E{rf['g3']}", f"={sh}!E{rf['g4']}",
                f"={sh}!E{rf['bonus']}", f"={sh}!E{rf['tot']}", f"={sh}!D{rf['gate']}",
                f"={sh}!G{rf['gate']}", f"={sh}!H{rf['gate']}",
            ]
            for c, v in enumerate(vals, start=1):
                cell = ws1.cell(r, c, v)
                cell.border, cell.fill = BORDER_ALL, fill
                if c in (1, 4, 6, 13):
                    cell.font, cell.alignment = FONT_B if c in (1, 4) else FONT_N, ALIGN_C
                elif c in (2, 3, 5):
                    cell.font, cell.alignment = FONT_B if c == 2 else FONT_N, ALIGN_L
                elif c == 15:
                    cell.font, cell.alignment = FONT_B, ALIGN_C
                else:
                    cell.font = FONT_RED_B if c in (12, 14) else FONT_N
                    cell.alignment, cell.number_format = ALIGN_C, "0.00"

        tot_r = 12
        ws1.row_dimensions[tot_r].height = 26.0
        ws1.cell(tot_r, 1, "TB").font = FONT_B
        ws1.cell(tot_r, 1).alignment = ALIGN_C
        ws1.merge_cells(f"B{tot_r}:F{tot_r}")
        ws1.cell(tot_r, 2, "BÌNH QUÂN KPI TOÀN BAN QLĐT (07 NHÂN SỰ)").font = FONT_B
        for col_i in (7, 8, 9, 10, 11, 12, 14):
            ltr = get_column_letter(col_i)
            cell = ws1.cell(tot_r, col_i, f"=AVERAGE({ltr}5:{ltr}11)")
            cell.font = FONT_RED_B if col_i in (12, 14) else FONT_B
            cell.alignment, cell.number_format = ALIGN_C, "0.00"
        for c in range(1, 16):
            ws1.cell(tot_r, c).fill = FILL_TOTAL
            ws1.cell(tot_r, c).border = BORDER_TOT

    _setup_print_and_view(ws1, freeze="C5", fit_h=1)
    wb.save(out_path)
    return out_path


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p1 = _build_version(OUT_DIRECTOR, include_salary=True)
    p2 = _build_version(OUT_STAFF, include_salary=False)
    print(f"OK BAN 1 (TRINH GD DAO TAO): {p1} ({p1.stat().st_size:,} bytes)")
    print(f"OK BAN 2 (GUI NHAN SU):      {p2} ({p2.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
