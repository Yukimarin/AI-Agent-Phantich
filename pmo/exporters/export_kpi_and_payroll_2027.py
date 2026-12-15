"""Xuất 2 file Excel tách biệt từ bản đề xuất KPI & Lương Phòng QLĐT 2027 (không ghi đè file gốc):

1. `01_Phieu_Danh_Gia_KPI_Nhan_Su_Phong_QLDT_Thang_5_0.xlsx`
   - Dành cho Quản lý làm việc & ký chốt KPI hàng tháng với từng nhân sự.
   - TUYỆT ĐỐI KHÔNG chứa bất kỳ thông tin tiền lương / quỹ lương nào.
   - Chấm theo thang điểm 5.0 (5.00 = 100% mục tiêu = Hệ số KPI 1.00), tự động quy đổi Hệ số KPI & Xếp loại (Mức 1–5).
   - Giữ nguyên 100% câu từ, mục tiêu, kích thước cột/dòng và thứ tự sheet (2 nhân sự thử việc ở cuối) từ file gốc.

2. `02_Bang_Tinh_Luong_Hang_Thang_Phong_QLDT_Gui_HR.xlsx`
   - Dành riêng cho Quản lý, GĐ Đào tạo & HR/Kế toán chốt bảng lương hàng tháng (bảo mật).
   - Chỉ cần nhập Điểm KPI (thang 5.0), Cổng chặn & Thưởng nóng từ File 1 -> tự tính Hệ số KPI, Xếp loại, Lương mềm & Thực lĩnh tháng.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from pmo.config import ROOT

BASE_DIR = ROOT / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx"
SRC_XLSX = BASE_DIR / "De_Xuat_KPI_Va_Luong_Phong_QLDT_Chuan_Form_HR_2027.xlsx"
OUT_STAFF_KPI = BASE_DIR / "01_Phieu_Danh_Gia_KPI_Nhan_Su_Phong_QLDT_Thang_5_0.xlsx"
OUT_HR_PAYROLL = BASE_DIR / "02_Bang_Tinh_Luong_Hang_Thang_Phong_QLDT_Gui_HR.xlsx"

THIN = Side(border_style="thin", color="CBD5E1")
MED_DARK = Side(border_style="medium", color="1E293B")
BORDER_ALL = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
BORDER_TOT = Border(left=THIN, right=THIN, top=MED_DARK, bottom=MED_DARK)

FILL_TITLE = PatternFill("solid", fgColor="991B1B")
FILL_SUB = PatternFill("solid", fgColor="FEF2F2")
FILL_HDR = PatternFill("solid", fgColor="1E293B")
FILL_SEC = PatternFill("solid", fgColor="E2E8F0")
FILL_SUBTOT = PatternFill("solid", fgColor="F8FAFC")
FILL_INPUT = PatternFill("solid", fgColor="FEF9C3")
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
FONT_GREEN_B = Font(name="Arial", size=10, bold=True, color="047857")

ALIGN_C = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_L = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_R = Alignment(horizontal="right", vertical="center", wrap_text=True)


def _rank_formula(score_cell: str, gate_cell: str) -> str:
    return (
        f'=IF({gate_cell}<1,"Mức 1 - Không đạt",'
        f'IF({score_cell}>5,"Mức 5 - Xuất sắc",'
        f'IF({score_cell}>=4.75,"Mức 4 - Đạt chuẩn",'
        f'IF({score_cell}>=4,"Mức 3 - Khá","Mức 2 - Cần cải thiện"))))'
    )


def build_staff_kpi_file() -> tuple[Path, list[dict[str, Any]]]:
    """Tạo File 1: Phiếu Đánh giá KPI Nhân sự (thang 5.0 -> Hệ số KPI 1.00, 0% thông tin lương)."""
    wb = openpyxl.load_workbook(SRC_XLSX, data_only=False)

    # Đọc danh sách nhân sự từ Sheet 1 gốc trước khi thay thế Sheet 1
    ws1_orig = wb["00_Tong_Quan_Luong_7NS"]
    staff_meta: list[dict[str, Any]] = []
    staff_sheets = [s for s in wb.sheetnames if s.startswith(("02_", "03_", "04_", "05_", "06_", "07_", "08_"))]
    for i, sname in enumerate(staff_sheets):
        r = 5 + i
        staff_meta.append(
            {
                "code": ws1_orig.cell(r, 1).value,
                "name": ws1_orig.cell(r, 2).value,
                "role": ws1_orig.cell(r, 3).value,
                "probation": ws1_orig.cell(r, 4).value,
                "target_salary": ws1_orig.cell(r, 5).value,
                "base_salary": ws1_orig.cell(r, 6).value,
                "sheet": sname,
            }
        )

    # Chuyển đổi từng sheet cá nhân sang thang 5.0 và xóa sạch phần tiền lương
    sheet_refs: dict[str, dict[str, int]] = {}
    for meta in staff_meta:
        sname = meta["sheet"]
        ws = wb[sname]

        # Tìm dòng header động (row 2 ở sheet Thầy Chinh, row 3 ở các sheet còn lại)
        hdr_r = next((rr for rr in range(1, 6) if str(ws.cell(rr, 1).value or "").strip() == "Mã KPI"), 3)
        if hdr_r >= 3:
            ws["A2"] = (
                f"Vai trò: {meta['role']} | Nhập số liệu thực đạt vào ô màu vàng (Cột E). "
                "Thang điểm KPI: 5.00 = Hoàn thành 100% mục tiêu (Hệ số KPI 1.00). "
                "Tiêu chí số lớp/SV vượt tối đa 120%; tiêu chí chất lượng (%) trần 100%."
            )
        ws.cell(hdr_r, 6, "Điểm (Hệ 5.0)")

        # Tìm vị trí các dòng tổng G1..G4, tổng thưởng, và bảng tổng hợp phía dưới
        g_rows: list[tuple[int, str]] = []
        bonus_tot_r: int | None = None
        sum_banner_r: int | None = None

        for r in range(hdr_r + 1, ws.max_row + 1):
            a_val = str(ws.cell(r, 1).value or "").strip()
            f_val = ws.cell(r, 6).value

            if "TỔNG HỢP ĐIỂM KPI" in a_val.upper():
                sum_banner_r = r
                break

            # Chuyển công thức tiêu chí con từ *100 sang *5
            if isinstance(f_val, str) and "*100" in f_val:
                ws.cell(r, 6).value = f_val.replace("*100", "*5")
                ws.cell(r, 6).number_format = "0.00"
            # Chuyển công thức điểm cộng phát sinh sang thang 5.0 (chia 20: 100đ = 5.0đ -> 1đ cũ = 0.05đ hệ 5.0)
            elif a_val.startswith("PS-") and isinstance(f_val, str) and f_val.startswith("=E"):
                # Đổi cột D (điểm/đơn vị) sang hệ 5.0 (chia 20)
                d_num = ws.cell(r, 4).value
                if isinstance(d_num, (int, float)):
                    ws.cell(r, 4).value = round(d_num / 20.0, 3)
                    ws.cell(r, 4).number_format = "0.00"
                ws.cell(r, 6).number_format = "0.00"
            elif "ĐIỂM CỘNG PHÁT SINH" in a_val.upper():
                ws.cell(r, 1).value = (
                    "ĐIỂM CỘNG PHÁT SINH ĐỘT XUẤT (Lớp mới / Ca thi đột xuất / Đối tác mới — Tối đa +1.00đ hệ 5.0 khi 4 nhóm chính >= 4.00đ)"
                )
            elif a_val == "TỔNG THƯỞNG":
                bonus_tot_r = r
                ws.cell(r, 2).value = "Tổng điểm cộng phát sinh ngoài kế hoạch (trần +1.00 điểm hệ 5.0)"
                if isinstance(f_val, str):
                    ws.cell(r, 6).value = f_val.replace(",20)", ",1)")
                ws.cell(r, 6).number_format = "0.00"
            elif a_val.startswith("TỔNG G"):
                lbl = str(ws.cell(r, 2).value or "").replace("Tổng điểm ", "")
                g_rows.append((r, lbl))
                ws.cell(r, 6).number_format = "0.00"

        assert sum_banner_r is not None and len(g_rows) == 4 and bonus_tot_r is not None, f"Unexpected layout on {sname}"

        # Xóa hoàn toàn bảng tính lương cũ từ sum_banner_r trở xuống và thay bằng bảng Quy đổi Hệ số KPI (0% tiền)
        # Gỡ merge cells cũ từ sum_banner_r trở xuống
        for rng in list(ws.merged_cells.ranges):
            if rng.min_row >= sum_banner_r:
                ws.unmerge_cells(str(rng))
        ws.delete_rows(sum_banner_r, ws.max_row - sum_banner_r + 1)

        cur_r = sum_banner_r
        ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=7)
        c_sh = ws.cell(cur_r, 1, "TỔNG HỢP ĐIỂM KPI (THANG 5.0) & QUY ĐỔI HỆ SỐ KPI THÁNG")
        c_sh.font, c_sh.fill, c_sh.alignment = FONT_HDR, FILL_HDR, ALIGN_L
        ws.row_dimensions[cur_r].height = 24.0
        cur_r += 1

        sum_hdrs = [
            "Đầu mục lớn",
            "Điểm chuẩn (Hệ 5.0)",
            "Trọng số",
            "Điểm thực đạt",
            "Điểm chốt KPI",
            "Tỷ lệ hoàn thành",
            "Ghi chú đánh giá",
        ]
        ws.row_dimensions[cur_r].height = 22.0
        for c, h in enumerate(sum_hdrs, start=1):
            cell = ws.cell(cur_r, c, h)
            cell.font, cell.fill, cell.alignment, cell.border = FONT_B, FILL_SEC, ALIGN_C, BORDER_ALL
        cur_r += 1

        s_start = cur_r
        g_sum_rows: list[int] = []
        for g_r, g_lbl in g_rows:
            ws.row_dimensions[cur_r].height = 22.0
            ws.cell(cur_r, 1, g_lbl).font = FONT_N
            ws.cell(cur_r, 1).alignment = ALIGN_L
            c2 = ws.cell(cur_r, 2, f"=C{g_r}*5")
            c2.font, c2.alignment, c2.number_format = FONT_N, ALIGN_C, "0.00"
            c3 = ws.cell(cur_r, 3, f"=C{g_r}")
            c3.font, c3.alignment, c3.number_format = FONT_N, ALIGN_C, "0%"
            c4 = ws.cell(cur_r, 4, f"=F{g_r}")
            c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.00"
            c5 = ws.cell(cur_r, 5, f"=D{cur_r}")
            c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.00"
            c6 = ws.cell(cur_r, 6, f"=IF(B{cur_r}=0,0,E{cur_r}/B{cur_r})")
            c6.font, c6.alignment, c6.number_format = FONT_N, ALIGN_C, "0.0%"
            ws.cell(cur_r, 7, None)
            for col_i in range(1, 8):
                ws.cell(cur_r, col_i).border = BORDER_ALL
            g_sum_rows.append(cur_r)
            cur_r += 1
        s_main_end = cur_r - 1

        # Dòng cộng thêm phát sinh
        b_sum_r = cur_r
        ws.row_dimensions[cur_r].height = 22.0
        ws.cell(cur_r, 1, "Cộng thêm: Phát sinh đột xuất").font = FONT_N
        ws.cell(cur_r, 2, 0).alignment = ALIGN_C
        c3 = ws.cell(cur_r, 3, 0)
        c3.alignment, c3.number_format = ALIGN_C, "0%"
        c4 = ws.cell(cur_r, 4, f"=F{bonus_tot_r}")
        c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.00"
        c5 = ws.cell(cur_r, 5, f"=IF(SUM(D{s_start}:D{s_main_end})>=4,D{cur_r},0)")
        c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.00"
        c6 = ws.cell(cur_r, 6, f"=E{cur_r}/5")
        c6.font, c6.alignment, c6.number_format = FONT_GREEN_B, ALIGN_C, "+0.0%"
        ws.cell(cur_r, 7, "Kích hoạt khi tổng 4 nhóm chính >= 4.00 / 5.00").font = FONT_N
        for col_i in range(1, 8):
            ws.cell(cur_r, col_i).border = BORDER_ALL
        cur_r += 1

        # Dòng Tổng điểm KPI (thang 5.0)
        tot_r = cur_r
        ws.row_dimensions[cur_r].height = 24.0
        ws.cell(cur_r, 1, "TỔNG ĐIỂM KPI (THANG 5.0)").font = FONT_B
        c2 = ws.cell(cur_r, 2, f"=SUM(B{s_start}:B{s_main_end})")
        c2.font, c2.alignment, c2.number_format = FONT_B, ALIGN_C, "0.00"
        c3 = ws.cell(cur_r, 3, f"=SUM(C{s_start}:C{s_main_end})")
        c3.font, c3.alignment, c3.number_format = FONT_B, ALIGN_C, "0%"
        c4 = ws.cell(cur_r, 4, f"=SUM(D{s_start}:D{b_sum_r})")
        c4.font, c4.alignment, c4.number_format = FONT_B, ALIGN_C, "0.00"
        c5 = ws.cell(cur_r, 5, f"=SUM(E{s_start}:E{b_sum_r})")
        c5.font, c5.alignment, c5.number_format = FONT_RED_B, ALIGN_C, "0.00"
        c6 = ws.cell(cur_r, 6, f"=E{cur_r}/5")
        c6.font, c6.alignment, c6.number_format = FONT_B, ALIGN_C, "0.0%"
        ws.cell(cur_r, 7, "5.00 điểm = Hoàn thành 100% mục tiêu (Hệ số KPI 1.00)").font = FONT_N
        for col_i in range(1, 8):
            ws.cell(cur_r, col_i).fill = FILL_SUBTOT
            ws.cell(cur_r, col_i).border = BORDER_TOT
        cur_r += 1

        # Dòng Cổng chặn
        gate_r = cur_r
        ws.row_dimensions[cur_r].height = 24.0
        ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=3)
        ws.cell(cur_r, 1, "CỔNG CHẶN LỖI NGHIÊM TRỌNG? (Nhập 'Có' / 'Không')").font = FONT_B
        c4 = ws.cell(cur_r, 4, "Không")
        c4.font, c4.alignment, c4.fill = FONT_IN, ALIGN_C, FILL_INPUT
        c5 = ws.cell(cur_r, 5, f'=IF(OR(D{cur_r}="Có",E{tot_r}<3),0.5,1)')
        c5.font, c5.alignment, c5.number_format = FONT_B, ALIGN_C, "0.0"
        ws.cell(cur_r, 6, "Xếp loại tháng:").font = FONT_B
        ws.cell(cur_r, 6).alignment = ALIGN_R
        c7 = ws.cell(cur_r, 7, _rank_formula(f"E{tot_r}", f"E{cur_r}"))
        c7.font, c7.alignment = FONT_RED_B, ALIGN_C
        for col_i in range(1, 8):
            ws.cell(cur_r, col_i).border = BORDER_ALL
        cur_r += 1

        # Dòng KẾT QUẢ QUY ĐỔI HỆ SỐ KPI (KHÔNG CÓ TIỀN LƯƠNG!)
        coef_r = cur_r
        ws.row_dimensions[cur_r].height = 26.0
        ws.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=4)
        ws.cell(cur_r, 1, "HỆ SỐ KPI QUY ĐỔI TỪ THANG 5.0 (1.00 = ĐẠT 100% LƯƠNG MỀM)").font = FONT_B
        c5 = ws.cell(cur_r, 5, f"=ROUND((E{tot_r}/5)*E{gate_r},2)")
        c5.font, c5.alignment, c5.number_format = FONT_RED_B, ALIGN_C, "0.00"
        ws.merge_cells(start_row=cur_r, start_column=6, end_row=cur_r, end_column=7)
        c6 = ws.cell(cur_r, 6, f'=TEXT(E{cur_r},"0.0%") & " mức lương mềm mục tiêu"')
        c6.font, c6.alignment = FONT_B, ALIGN_C
        for col_i in range(1, 8):
            ws.cell(cur_r, col_i).fill = FILL_TOTAL
            ws.cell(cur_r, col_i).border = BORDER_TOT
        cur_r += 2

        # Khung ký xác nhận KPI
        ws.row_dimensions[cur_r].height = 20.0
        ws.cell(cur_r, 2, "NHÂN SỰ XÁC NHẬN KPI").font = FONT_B
        ws.cell(cur_r, 2).alignment = ALIGN_C
        ws.cell(cur_r, 7, "QUẢN LÝ TRỰC TIẾP PHÊ DUYỆT").font = FONT_B
        ws.cell(cur_r, 7).alignment = ALIGN_C
        ws.row_dimensions[cur_r + 1].height = 18.0
        ws.cell(cur_r + 1, 2, "(Ký và ghi rõ họ tên)").font = FONT_N
        ws.cell(cur_r + 1, 2).alignment = ALIGN_C
        ws.cell(cur_r + 1, 7, "(Ký và ghi rõ họ tên)").font = FONT_N
        ws.cell(cur_r + 1, 7).alignment = ALIGN_C

        sheet_refs[sname] = {
            "g1": g_sum_rows[0],
            "g2": g_sum_rows[1],
            "g3": g_sum_rows[2],
            "g4": g_sum_rows[3],
            "bonus": b_sum_r,
            "tot": tot_r,
            "gate_in": gate_r,
            "coef": coef_r,
        }

    # Thay thế Sheet 1 bằng `00_Tong_Hop_KPI_Phong` (0% tiền lương!)
    ws1 = wb["00_Tong_Quan_Luong_7NS"]
    ws1.title = "00_Tong_Hop_KPI_Phong"
    for rng in list(ws1.merged_cells.ranges):
        ws1.unmerge_cells(str(rng))
    ws1.delete_rows(1, ws1.max_row + 1)

    s1_widths = [9, 24, 42, 12, 13, 13, 13, 13, 12, 14, 13, 14, 22]
    for i, w in enumerate(s1_widths, start=1):
        ws1.column_dimensions[get_column_letter(i)].width = w

    ws1.merge_cells("A1:M1")
    ws1["A1"] = "BẢNG TỔNG HỢP ĐÁNH GIÁ KPI THÁNG — PHÒNG VẬN HÀNH & QLĐT (THANG 5.0 · BẢN LÀM VIỆC VỚI NHÂN SỰ)"
    ws1["A1"].font, ws1["A1"].fill, ws1["A1"].alignment = FONT_TITLE, FILL_TITLE, ALIGN_L
    ws1.row_dimensions[1].height = 30

    ws1.merge_cells("A2:M2")
    ws1["A2"] = (
        "Bản đánh giá KPI nội bộ (không hiển thị thông tin lương) | Quy đổi chuẩn: 5.00 điểm = Hệ số KPI 1.00 = 100% lương mềm | "
        "Mức 5 (>5.00) · Mức 4 (4.75–5.00) · Mức 3 (4.00–4.74) · Mức 2 (3.00–3.99) · Mức 1 (<3.00 hoặc lỗi nghiêm trọng)."
    )
    ws1["A2"].font, ws1["A2"].fill, ws1["A2"].alignment = FONT_SUB, FILL_SUB, ALIGN_L
    ws1.row_dimensions[2].height = 24

    hdrs = [
        "Mã NS",
        "Họ và tên",
        "Vai trò phụ trách",
        "Trạng thái HĐ",
        "Nhóm 1 (Hệ 5.0)",
        "Nhóm 2 (Hệ 5.0)",
        "Nhóm 3 - AI (Hệ 5.0)",
        "Nhóm 4 - PH (Hệ 5.0)",
        "Cộng phát sinh",
        "Tổng điểm (/5.0)",
        "Cổng chặn",
        "Hệ số KPI (1.00=100%)",
        "Xếp loại (Mức 1–5)",
    ]
    ws1.row_dimensions[4].height = 30
    for c, h in enumerate(hdrs, start=1):
        cell = ws1.cell(4, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL

    for i, meta in enumerate(staff_meta):
        r = 5 + i
        sh = f"'{meta['sheet']}'"
        rf = sheet_refs[meta["sheet"]]
        is_prob = meta["probation"] == "Có"
        ws1.row_dimensions[r].height = 25
        row_vals = [
            meta["code"],
            meta["name"],
            meta["role"],
            "Thử việc" if is_prob else "Chính thức",
            f"={sh}!E{rf['g1']}",
            f"={sh}!E{rf['g2']}",
            f"={sh}!E{rf['g3']}",
            f"={sh}!E{rf['g4']}",
            f"={sh}!E{rf['bonus']}",
            f"={sh}!E{rf['tot']}",
            f"={sh}!D{rf['gate_in']}",
            f"={sh}!E{rf['coef']}",
            f"={sh}!G{rf['gate_in']}",
        ]
        for c, v in enumerate(row_vals, start=1):
            cell = ws1.cell(r, c, v)
            cell.border = BORDER_ALL
            if is_prob:
                cell.fill = FILL_PROB
            if c in (1, 4, 11):
                cell.font, cell.alignment = FONT_B if c == 1 else FONT_N, ALIGN_C
            elif c in (2, 3):
                cell.font, cell.alignment = FONT_B if c == 2 else FONT_N, ALIGN_L
            elif c == 13:
                cell.font, cell.alignment = FONT_B, ALIGN_C
            else:
                cell.font = FONT_RED_B if c in (10, 12) else FONT_N
                cell.alignment = ALIGN_C
                cell.number_format = "0.00"

    # Dòng bình quân phòng
    tot_r = 12
    ws1.row_dimensions[tot_r].height = 26
    ws1.cell(tot_r, 1, "TB").font = FONT_B
    ws1.cell(tot_r, 1).alignment = ALIGN_C
    ws1.merge_cells(f"B{tot_r}:D{tot_r}")
    ws1.cell(tot_r, 2, "BÌNH QUÂN KPI TOÀN PHÒNG (07 NHÂN SỰ)").font = FONT_B
    for col_i in (5, 6, 7, 8, 9, 10, 12):
        ltr = get_column_letter(col_i)
        cell = ws1.cell(tot_r, col_i, f"=AVERAGE({ltr}5:{ltr}11)")
        cell.font, cell.alignment, cell.number_format = FONT_RED_B if col_i in (10, 12) else FONT_B, ALIGN_C, "0.00"
    for c in range(1, 14):
        ws1.cell(tot_r, c).fill = FILL_TOTAL
        ws1.cell(tot_r, c).border = BORDER_TOT

    ws1.freeze_panes = "C5"
    ws1.page_setup.orientation = ws1.ORIENTATION_LANDSCAPE
    ws1.page_setup.fitToWidth = 1
    ws1.page_setup.fitToHeight = 1
    ws1.sheet_properties.pageSetUpPr.fitToPage = True

    wb.save(OUT_STAFF_KPI)
    return OUT_STAFF_KPI, staff_meta


def build_hr_payroll_file(staff_meta: list[dict[str, Any]]) -> Path:
    """Tạo File 2: Bảng Tính Lương Hàng Tháng gửi HR/Kế toán (Bảo mật, độc lập, không lỗi link)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "00_Bang_Luong_Thang_Gui_HR"

    widths = [8, 24, 38, 12, 16, 15, 16, 14, 13, 12, 14, 21, 16, 15, 18]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    ws.merge_cells("A1:O1")
    ws["A1"] = "BẢNG TÍNH LƯƠNG HÀNG THÁNG THEO KPI (THANG 5.0) — PHÒNG VẬN HÀNH & QLĐT (BẢN BẢO MẬT GỬI HR)"
    ws["A1"].font, ws["A1"].fill, ws["A1"].alignment = FONT_TITLE, FILL_TITLE, ALIGN_L
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:O2")
    ws["A2"] = (
        "Hướng dẫn HR & Quản lý: Cuối tháng nhập 3 cột màu vàng (H: Điểm KPI thang 5.0 từ File KPI Nhân sự · I: Cổng chặn Có/Không · N: Thưởng nóng). "
        "Hệ thống tự quy đổi Hệ số KPI (5.00 -> 1.00 = 100% lương mềm), Lương mềm thực lĩnh & Tổng thực lĩnh tháng."
    )
    ws["A2"].font, ws["A2"].fill, ws["A2"].alignment = FONT_SUB, FILL_SUB, ALIGN_L
    ws.row_dimensions[2].height = 24

    hdrs = [
        "Mã NS",
        "Họ và tên",
        "Vai trò phụ trách",
        "Thử việc?",
        "Thu nhập mục tiêu (100%)",
        "Lương cứng (HR)",
        "Lương mềm mục tiêu",
        "Điểm KPI (/5.0)\n(Nhập từ File 1)",
        "Lỗi nghiêm trọng?\n(Có / Không)",
        "Hệ số Cổng chặn",
        "Hệ số KPI\n(1.00 = 100%)",
        "Xếp loại tháng\n(Mức 1–5)",
        "Lương mềm thực lĩnh",
        "Thưởng nóng / Khác\n(Nhập)",
        "THỰC LĨNH THÁNG",
    ]
    ws.row_dimensions[4].height = 34
    for c, h in enumerate(hdrs, start=1):
        cell = ws.cell(4, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL

    for i, meta in enumerate(staff_meta):
        r = 5 + i
        is_prob = meta["probation"] == "Có"
        ws.row_dimensions[r].height = 25
        vals = [
            meta["code"],
            meta["name"],
            meta["role"],
            meta["probation"],
            meta["target_salary"],
            meta["base_salary"],
            f"=E{r}-F{r}",
            5.00,
            "Không",
            f'=IF(OR(I{r}="Có",H{r}<3),0.5,1)',
            f"=ROUND((H{r}/5)*J{r},4)",
            _rank_formula(f"H{r}", f"J{r}"),
            f"=ROUND(G{r}*K{r},-3)",
            0,
            f'=IF(D{r}="Có",ROUND(E{r}*0.85+N{r},-3),F{r}+M{r}+N{r})',
        ]
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(r, c, v)
            cell.border = BORDER_ALL
            if c in (8, 9, 14):
                cell.fill = FILL_INPUT
                cell.font = FONT_IN
            elif is_prob:
                cell.fill = FILL_PROB

            if c in (1, 4, 9):
                cell.font = FONT_B if c == 1 else (FONT_IN if c == 9 else FONT_N)
                cell.alignment = ALIGN_C
            elif c in (2, 3):
                cell.font = FONT_B if c == 2 else FONT_N
                cell.alignment = ALIGN_L
            elif c in (5, 6, 7, 13, 14, 15):
                if c == 15:
                    cell.font = FONT_RED_B
                elif c == 13:
                    cell.font = FONT_B
                elif c != 14:
                    cell.font = FONT_N
                cell.alignment = ALIGN_R
                cell.number_format = "#,##0"
            elif c == 8:
                cell.alignment, cell.number_format = ALIGN_C, "0.00"
            elif c == 10:
                cell.font, cell.alignment, cell.number_format = FONT_N, ALIGN_C, "0.0"
            elif c == 11:
                cell.font, cell.alignment, cell.number_format = FONT_RED_B, ALIGN_C, "0.00"
            elif c == 12:
                cell.font, cell.alignment = FONT_B, ALIGN_C

    # Dòng tổng quỹ lương
    tot_r = 12
    ws.row_dimensions[tot_r].height = 28
    ws.cell(tot_r, 1, "TỔNG").font = FONT_B
    ws.cell(tot_r, 1).alignment = ALIGN_C
    ws.merge_cells(f"B{tot_r}:D{tot_r}")
    ws.cell(tot_r, 2, "TỔNG QUỸ LƯƠNG PHÒNG VẬN HÀNH – QLĐT (07 NHÂN SỰ)").font = FONT_B
    for col_i, form, fmt in [
        (5, "=SUM(E5:E11)", "#,##0"),
        (6, "=SUM(F5:F11)", "#,##0"),
        (7, "=SUM(G5:G11)", "#,##0"),
        (8, "=AVERAGE(H5:H11)", "0.00"),
        (11, "=AVERAGE(K5:K11)", "0.00"),
        (13, "=SUM(M5:M11)", "#,##0"),
        (14, "=SUM(N5:N11)", "#,##0"),
        (15, "=SUM(O5:O11)", "#,##0"),
    ]:
        cell = ws.cell(tot_r, col_i, form)
        cell.font = FONT_RED_B if col_i in (11, 15) else FONT_B
        cell.alignment = ALIGN_C if col_i in (8, 11) else ALIGN_R
        cell.number_format = fmt
    for c in range(1, 16):
        ws.cell(tot_r, c).fill = FILL_TOTAL
        ws.cell(tot_r, c).border = BORDER_TOT

    # Khung ký duyệt HR / BGĐ
    sig_r = 15
    ws.row_dimensions[sig_r].height = 22
    for col_s, col_e, lbl in [
        (1, 3, "NGƯỜI LẬP BẢNG\n(Trưởng phòng QLĐT)"),
        (5, 7, "GIÁM ĐỐC ĐÀO TẠO\n(Xác nhận KPI)"),
        (9, 11, "PHÒNG NHÂN SỰ (HR)\n(Kiểm tra chế độ)"),
        (13, 15, "BAN GIÁM ĐỐC / KẾ TOÁN\n(Phê duyệt chi lương)"),
    ]:
        ws.merge_cells(start_row=sig_r, start_column=col_s, end_row=sig_r + 1, end_column=col_e)
        c = ws.cell(sig_r, col_s, lbl)
        c.font, c.alignment = FONT_B, ALIGN_C

    ws.freeze_panes = "C5"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    # Sheet 2: Quy chế quy đổi KPI thang 5.0 -> Hệ số KPI 1.00
    ws2 = wb.create_sheet("01_Quy_Che_Quy_Doi_KPI")
    for col_ltr, w in [("A", 18), ("B", 22), ("C", 22), ("D", 24), ("E", 54)]:
        ws2.column_dimensions[col_ltr].width = w

    ws2.merge_cells("A1:E1")
    ws2["A1"] = "QUY CHẾ QUY ĐỔI THANG ĐIỂM KPI (5.0) SANG HỆ SỐ LƯƠNG MỀM (1.00 = 100%)"
    ws2["A1"].font, ws2["A1"].fill, ws2["A1"].alignment = FONT_TITLE, FILL_TITLE, ALIGN_L
    ws2.row_dimensions[1].height = 28

    for c, h in enumerate(["Cấp xếp loại", "Khoảng điểm (Thang 5.0)", "Hệ số KPI quy đổi", "% Lương mềm hưởng", "Ý nghĩa & Cơ chế áp dụng"], start=1):
        cell = ws2.cell(3, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = FONT_HDR, FILL_HDR, ALIGN_C, BORDER_ALL
    ws2.row_dimensions[3].height = 24

    tiers = [
        ("Mức 5 - Xuất sắc", "> 5.00 (tối đa 6.00)", "> 1.00 (tối đa 1.20)", "> 100% – 120%", "Vượt định mức số lớp/HV được giao hoặc hoàn thành xuất sắc công việc phát sinh đột xuất."),
        ("Mức 4 - Đạt chuẩn", "4.75 – 5.00", "0.95 – 1.00", "95% – 100%", "Hoàn thành đầy đủ mục tiêu quy mô lớp/HV, chất lượng đầu ra và ứng dụng AI theo chuẩn phòng."),
        ("Mức 3 - Khá", "4.00 – 4.74", "0.80 – 0.948", "80% – 94.8%", "Hoàn thành cơ bản nhiệm vụ, có 1–2 chỉ tiêu cần cải thiện; vẫn đủ điều kiện kích hoạt điểm cộng phát sinh."),
        ("Mức 2 - Cần cải thiện", "3.00 – 3.99", "0.60 – 0.798", "60% – 79.8%", "Hiệu suất giảm dưới chuẩn, chưa đạt yêu cầu tiến độ/chất lượng; không kích hoạt điểm phát sinh."),
        ("Mức 1 - Không đạt", "< 3.00 hoặc Lỗi nghiêm trọng", "× 0.50 (Cổng chặn)", "Giảm 50% lương mềm", "Áp dụng khi tổng điểm < 3.00/5.00 hoặc để xảy ra lỗi nghiêm trọng (lộ đề, sai lịch gây hủy ca, khiếu nại cấp BGĐ)."),
    ]
    for idx, row_t in enumerate(tiers, start=4):
        ws2.row_dimensions[idx].height = 28
        for c, v in enumerate(row_t, start=1):
            cell = ws2.cell(idx, c, v)
            cell.font = FONT_B if c == 1 else FONT_N
            cell.alignment = ALIGN_C if c in (1, 2, 3, 4) else ALIGN_L
            cell.border = BORDER_ALL

    notes = [
        "QUY TRÌNH VẬN HÀNH HÀNG THÁNG (BẢO MẬT LƯƠNG 100%):",
        "1. Bước 1 (Ngày 28–30 hàng tháng): Quản lý & từng nhân sự đối chiếu số lớp/HV thực tế trên File 1 (`01_Phieu_Danh_Gia_KPI_Nhan_Su_Phong_QLDT_Thang_5_0.xlsx` — không có lương) và ký xác nhận Điểm thang 5.0 + Hệ số KPI.",
        "2. Bước 2 (Ngày 01–02 tháng sau): Quản lý nhập 7 con số `Điểm KPI (/5.0)` & `Cổng chặn` từ File 1 sang File 2 này để tự động ra bảng lương tháng gửi HR & Kế toán.",
        "3. Quy tắc Thử việc: Nhân sự đang thử việc (`Thử việc? = Có`) vẫn chấm đủ KPI để đánh giá lên chính thức; cột Thực lĩnh tự động áp mức đệm 85% thu nhập mục tiêu. Khi lên chính thức chỉ cần đổi `Có` -> `Chính thức`.",
    ]
    for j, txt in enumerate(notes, start=11):
        ws2.merge_cells(start_row=j, start_column=1, end_row=j, end_column=5)
        c = ws2.cell(j, 1, txt)
        c.font = FONT_B if j == 11 else FONT_N
        c.alignment = ALIGN_L
        ws2.row_dimensions[j].height = 24

    wb.save(OUT_HR_PAYROLL)
    return OUT_HR_PAYROLL


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p1, meta = build_staff_kpi_file()
    p2 = build_hr_payroll_file(meta)
    print(f"OK FILE 1 (STAFF KPI 5.0 - NO SALARY): {p1} ({p1.stat().st_size:,} bytes)")
    print(f"OK FILE 2 (HR MONTHLY PAYROLL):        {p2} ({p2.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
