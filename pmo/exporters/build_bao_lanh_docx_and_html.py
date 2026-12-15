"""Xuất bộ tài liệu Quy định Bảo lãnh Điều kiện Dự thi chuẩn đào tạo (v2):
1. File Word (.docx) ban hành công khai cho Sinh viên & Giảng viên (văn phong quy chế đào tạo chuẩn mực,
   6 Điều + Phụ lục 01 Đơn cam kết; không chứa bảng rủi ro nội bộ/thuật ngữ vận hành).
2. File HTML trực quan hóa đồng bộ giao diện Rikkei Education (Clean Editorial Light-Mode, #C8102E, Be Vietnam Pro),
   trình bày đúng 04 mục tiêu:
   a. Quy định về bảo lãnh
   b. Luồng xử lý bảo lãnh & Người chịu trách nhiệm
   c. Đánh giá Giảng viên sau bảo lãnh (Mốc >= 80% SV qua môn theo học phần -> không trừ; < 80% -> trừ 0,02)
   d. Xử lý đối với Sinh viên thi trượt (Không được phép đăng ký thi lại Lần 2, bắt buộc học lại & khóa Lượt 2).
"""
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

from pmo.config import ROOT

OUT_DOCX = ROOT / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Quy_dinh_Bao_lanh_Dieu_Kien_Du_Thi_Chuan_Dao_Tao_2026.docx"
OUT_HTML = (
    ROOT
    / "output"
    / "01_Bao_Cao_Su_Dung_Thuong_Xuyen"
    / "HTML_Dashboards"
    / "04_Quy_Dinh_Va_Quy_Trinh_Bao_Lanh_Du_Thi.html"
)


def _set_cell_bg(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=80, bottom=80, left=110, right=110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, color="CBD5E1") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def _remove_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def _add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths_cm: list[float]) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl)

    hdr_row = tbl.rows[0]
    for i, h in enumerate(headers):
        cell = hdr_row.cells[i]
        cell.width = Cm(col_widths_cm[i])
        _set_cell_bg(cell, "991B1B")
        _set_cell_margins(cell, top=90, bottom=90, left=100, right=100)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(h)
        run.font.name = "Times New Roman"
        run.font.size = Pt(11)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, row_vals in enumerate(rows):
        row = tbl.rows[r_idx + 1]
        bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = row.cells[c_idx]
            cell.width = Cm(col_widths_cm[c_idx])
            _set_cell_bg(cell, bg)
            _set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx == 0 and len(val) <= 14 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            run = p.add_run(val)
            run.font.name = "Times New Roman"
            run.font.size = Pt(11)
            if c_idx == 0:
                run.font.bold = True


def _add_article_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x99, 0x1B, 0x1B)


def _add_body(doc: Document, text: str, bold_prefix: str = "", indent_cm: float = 0.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    if indent_cm > 0:
        p.paragraph_format.left_indent = Cm(indent_cm)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(12.5)
        rb.font.bold = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12.5)


def build_docx() -> Path:
    """Xuất văn bản Quy định chuẩn phong cách đào tạo ban hành công khai cho Sinh viên & Giảng viên."""
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin = Cm(2.5)
        sec.right_margin = Cm(1.8)

    # Quốc hiệu & Tiêu ngữ chuẩn Nghị định 30/2020/NĐ-CP
    hdr_tbl = doc.add_table(rows=1, cols=2)
    hdr_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _remove_table_borders(hdr_tbl)
    c_left, c_right = hdr_tbl.rows[0].cells
    c_left.width = Cm(7.5)
    c_right.width = Cm(9.2)

    pl = c_left.paragraphs[0]
    pl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = pl.add_run("CÔNG TY CỔ PHẦN RIKKEI EDUCATION\n")
    r1.font.name, r1.font.size, r1.font.bold = "Times New Roman", Pt(11.5), True
    r2 = pl.add_run("BAN QUẢN LÝ ĐÀO TẠO\n")
    r2.font.name, r2.font.size, r2.font.bold = "Times New Roman", Pt(11.5), True
    r3 = pl.add_run("Số: ...../2026/QĐ-RE")
    r3.font.name, r3.font.size, r3.font.italic = "Times New Roman", Pt(11), True

    pr = c_right.paragraphs[0]
    pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr1 = pr.add_run("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\n")
    rr1.font.name, rr1.font.size, rr1.font.bold = "Times New Roman", Pt(11.5), True
    rr2 = pr.add_run("Độc lập – Tự do – Hạnh phúc\n")
    rr2.font.name, rr2.font.size, rr2.font.bold = "Times New Roman", Pt(12), True
    rr3 = pr.add_run("Hà Nội, ngày ..... tháng 12 năm 2026")
    rr3.font.name, rr3.font.size, rr3.font.italic = "Times New Roman", Pt(11), True

    pt = doc.add_paragraph()
    pt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt.paragraph_format.space_before = Pt(14)
    pt.paragraph_format.space_after = Pt(4)
    rt = pt.add_run("QUY ĐỊNH\nVỀ VIỆC BẢO LÃNH ĐIỀU KIỆN DỰ THI KẾT THÚC HỌC PHẦN")
    rt.font.name, rt.font.size, rt.font.bold = "Times New Roman", Pt(15), True
    rt.font.color.rgb = RGBColor(0x99, 0x1B, 0x1B)

    ps = doc.add_paragraph()
    ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ps.paragraph_format.space_after = Pt(10)
    rs = ps.add_run("(Sửa đổi, bổ sung Phụ lục 02 — Ban hành kèm theo Quyết định số 18/2026/QĐ-RE)")
    rs.font.name, rs.font.size, rs.font.italic = "Times New Roman", Pt(12), True

    # Điều 1
    _add_article_heading(doc, "Điều 1. Mục đích, đối tượng áp dụng và nguyên tắc chung")
    _add_body(
        doc,
        "Tạo điều kiện cho sinh viên chưa đáp ứng đầy đủ điểm quá trình (R-point) nhưng có năng lực chuyên môn đạt chuẩn đầu ra học phần và có sự tiến bộ rõ rệt về ý thức, kỷ luật học tập được tham gia kỳ thi kết thúc học phần; đồng thời bảo đảm sự nghiêm túc, công bằng và minh bạch trong công tác đào tạo.",
        bold_prefix="1. Mục đích: ",
    )
    _add_body(
        doc,
        "Áp dụng đối với toàn thể Sinh viên, Giảng viên bộ môn, Cố vấn học tập, Ban Quản lý Đào tạo, Bộ phận Khảo thí và Ban Giám đốc Đào tạo tại Rikkei Education.",
        bold_prefix="2. Đối tượng áp dụng: ",
    )
    _add_body(
        doc,
        "Mọi kết quả chuyên cần, hoàn thành bài tập, điểm quá trình (R-point) và lịch sử học tập của sinh viên được bảo lưu nguyên trạng trên hệ thống quản lý học tập (LMS). Nghiêm cấm mọi hình thức chỉnh sửa, xóa bỏ dữ liệu học tập gốc và không giải quyết đề nghị bảo lãnh bổ sung sau thời điểm tổ chức thi.",
        bold_prefix="3. Nguyên tắc bảo lưu dữ liệu học tập: ",
    )

    # Điều 2
    _add_article_heading(doc, "Điều 2. Điều kiện dự thi gốc, hạn mức và điều kiện xét bảo lãnh")
    _add_body(
        doc,
        "Sinh viên đủ điều kiện dự thi kết thúc học phần khi đạt đồng thời các tiêu chí: Tổng điểm quá trình (R-point) ≥ 80/120 điểm; Tỷ lệ chuyên cần ≥ 80%; Tỷ lệ hoàn thành bài tập ≥ 80%; Số bài học trực tuyến (E-learning) nộp muộn ≤ 03 bài. Sinh viên chưa đạt một hoặc nhiều tiêu chí trên thuộc diện xem xét bảo lãnh theo quy định này.",
        bold_prefix="1. Điều kiện dự thi gốc: ",
    )
    _add_body(
        doc,
        "Mỗi sinh viên được xem xét bảo lãnh tối đa 02 (hai) học phần trong một học kỳ. Không giới hạn tỷ lệ phần trăm sĩ số lớp được bảo lãnh; chất lượng bảo lãnh được kiểm soát thông qua đánh giá định lượng, chấm thi độc lập và đánh giá kết quả sau thi.",
        bold_prefix="2. Hạn mức bảo lãnh: ",
    )
    _add_body(doc, "Sinh viên thuộc diện đề nghị bảo lãnh phải đáp ứng đồng thời các điều kiện ràng buộc sau:", bold_prefix="3. Điều kiện ràng buộc: ")
    _add_body(
        doc,
        "Sinh viên phải đạt tỷ lệ chuyên cần thực tế ≥ 60% và tỷ lệ hoàn thành bài tập ≥ 50%. Các trường hợp dưới ngưỡng sàn không thuộc diện xét bảo lãnh. Đối với trường hợp bất khả kháng (ốm đau nằm viện, tai nạn, tang sự có giấy xác nhận hợp lệ của cơ sở y tế hoặc cơ quan chức năng), sinh viên phải nộp minh chứng về Ban Quản lý Đào tạo trong vòng 48 giờ kể từ khi phát sinh sự việc (chậm nhất trước 11:30 ngày làm việc liền kề trước ngày thi); nếu nghỉ quá 50% thời lượng học phần vì lý do sức khỏe, sinh viên được hướng dẫn làm thủ tục hoãn thi hoặc học ghép theo quy chế.",
        bold_prefix="a) Ngưỡng sàn tối thiểu và trường hợp bất khả kháng: ",
        indent_cm=0.6,
    )
    _add_body(
        doc,
        "Nếu sinh viên đã sử dụng quyền bảo lãnh Lượt 1 trong học kỳ nhưng thi không đạt hoặc bỏ thi, quyền đề nghị bảo lãnh Lượt 2 trong phần còn lại của học kỳ tự động chấm dứt.",
        bold_prefix="b) Điều kiện giữ quyền bảo lãnh Lượt 2: ",
        indent_cm=0.6,
    )
    _add_body(
        doc,
        "Đối với đề nghị bảo lãnh Lượt 2 trong cùng học kỳ, yêu cầu đánh giá năng lực học phần được nâng lên tối thiểu 80% và Ban Quản lý Đào tạo gửi thông báo chính thức đến Cố vấn học tập và gia đình sinh viên để phối hợp đôn đốc học tập.",
        bold_prefix="c) Yêu cầu bổ sung đối với bảo lãnh Lượt 2: ",
        indent_cm=0.6,
    )

    # Điều 3
    _add_article_heading(doc, "Điều 3. Tiêu chí đánh giá hồ sơ bảo lãnh (Tỷ trọng 80 / 20)")
    _add_body(
        doc,
        "Giảng viên bộ môn đánh giá năng lực và sự tiến bộ của sinh viên trên thang 100 điểm kèm minh chứng học tập cụ thể. Không áp dụng việc lấy điểm tiến bộ kỷ luật để bù cho điểm năng lực chuyên môn:",
    )
    _add_styled_table(
        doc,
        ["Nhóm tiêu chí", "Nội dung đánh giá chi tiết", "Điểm tối đa", "Minh chứng học tập kèm theo", "Mức đạt Lượt 1", "Mức đạt Lượt 2"],
        [
            ["1. Năng lực đáp ứng chuẩn đầu ra học phần (80%)", "Bài kiểm tra đánh giá năng lực đầu ra (35đ)\nBài tập lớn / Sản phẩm thực hành (30đ)\nHoàn thành nội dung cốt lõi trên LMS (15đ)", "80đ\n(80%)", "Kết quả bài kiểm tra có xác nhận của GV; Sản phẩm thực hành/bài tập lớn kèm nhận xét; Tiến độ hoàn thành bài tập trọng tâm trên LMS", "≥ 56/80đ\n(70%)", "≥ 64/80đ\n(80%)"],
            ["2. Tiến bộ về ý thức và kỷ luật học tập (20%)", "Cải thiện chuyên cần và nộp bài trong 03–05 buổi cuối (12đ)\nThái độ hợp tác và cam kết học tập (8đ)", "20đ\n(20%)", "Lịch sử điểm danh và nộp bài giai đoạn cuối trên LMS; Nhận xét của GV và Bản cam kết của SV (Lượt 2 có thông báo CVHT/Gia đình)", "≥ 12/20đ\n(60%)\nKhông VP mới", "≥ 14/20đ\n(70%)\nThông báo CVHT/GĐ"],
            ["TỔNG ĐIỂM", "Đạt đồng thời điểm sàn từng nhóm và tổng điểm", "100đ", "Đầy đủ minh chứng học tập và Bản cam kết có chữ ký của Sinh viên", "≥ 70 / 100đ", "≥ 80 / 100đ"],
        ],
        [3.0, 3.8, 1.6, 4.3, 2.0, 2.0],
    )

    # Điều 4
    _add_article_heading(doc, "Điều 4. Trình tự, thời hạn tiếp nhận và phê duyệt hồ sơ")
    _add_body(
        doc,
        "Việc lập, thẩm định và phê duyệt danh sách sinh viên được bảo lãnh dự thi được hoàn tất trong ngày làm việc liền kề trước ngày thi (Ngày T-1; trường hợp lịch thi rơi vào sáng Thứ Hai thì Ngày T-1 là Thứ Sáu tuần liền trước) theo trình tự sau:",
    )
    _add_styled_table(
        doc,
        ["Bước", "Thời hạn (Ngày T-1)", "Đơn vị / Cá nhân phụ trách", "Nội dung thực hiện và trách nhiệm"],
        [
            ["Bước 1", "Trước 11:30", "Sinh viên & Giảng viên bộ môn", "Sinh viên ký Đơn đề nghị và Cam kết bảo lãnh; Giảng viên bộ môn chốt điểm quá trình trên LMS, chấm điểm đánh giá 80/20 kèm minh chứng gửi Ban Quản lý Đào tạo. Hồ sơ nộp sau 11:30 không được tiếp nhận."],
            ["Bước 2", "11:30 – 14:30", "Ban Quản lý Đào tạo", "Kiểm tra điều kiện ngưỡng sàn, lịch sử bảo lãnh trong học kỳ, đối chiếu minh chứng học tập trên LMS và trình danh sách đủ điều kiện lên Giám đốc Đào tạo (yêu cầu bổ sung trước 14:00 nếu thiếu minh chứng)."],
            ["Bước 3", "14:30 – 17:00", "Giám đốc Đào tạo & Ban QLĐT", "Giám đốc Đào tạo xem xét phê duyệt hoặc từ chối hồ sơ. Ban Quản lý Đào tạo chốt danh sách được phê duyệt cuối cùng chuyển Bộ phận Khảo thí đúng 17:00."],
            ["Bước 4", "17:00 – 18:00", "Bộ phận Khảo thí", "Cập nhật danh sách sinh viên đủ điều kiện vào phòng thi, bố trí Giảng viên chấm thi độc lập và thông báo chính thức lịch thi đến sinh viên."],
        ],
        [1.7, 2.6, 3.6, 8.8],
    )

    # Điều 5
    _add_article_heading(doc, "Điều 5. Tổ chức chấm thi độc lập và xử lý kết quả sau bảo lãnh")
    _add_body(
        doc,
        "Giảng viên phụ trách lớp đứng tên bảo lãnh không tham gia chấm bài thi của lớp đó dưới mọi hình thức (thi viết, thực hành, vấn đáp, bảo vệ dự án). Bộ phận Khảo thí phân công Giảng viên chấm chéo độc lập hoặc Hội đồng chấm thi (hỗ trợ chấm chéo trực tuyến giữa hai cơ sở Hà Nội – TP. Hồ Chí Minh đối với các học phần đặc thù).",
        bold_prefix="1. Nguyên tắc chấm thi độc lập: ",
    )
    _add_body(
        doc,
        "Sinh viên được phê duyệt bảo lãnh chỉ có 01 (một) cơ hội dự thi duy nhất tại kỳ thi Lần 1 của học phần:",
        bold_prefix="2. Xử lý kết quả đối với Sinh viên: ",
    )
    _add_body(
        doc,
        "Được công nhận hoàn thành học phần theo kết quả thi thực tế và được bảo lưu quyền xem xét bảo lãnh Lượt 2 trong học kỳ (nếu đây là Lượt 1).",
        bold_prefix="a) Trường hợp thi Đạt (qua môn Lần 1): ",
        indent_cm=0.6,
    )
    _add_body(
        doc,
        "Sinh viên KHÔNG ĐƯỢC PHÉP ĐĂNG KÝ THI LẠI (Lần 2), bị ghi nhận điểm không đạt học phần, bắt buộc đăng ký học lại học phần theo quy chế và tự động chấm dứt quyền bảo lãnh Lượt 2 trong phần còn lại của học kỳ.",
        bold_prefix="b) Trường hợp thi Không đạt hoặc Bỏ thi (Lần 1): ",
        indent_cm=0.6,
    )
    _add_body(
        doc,
        "Sau khi có kết quả thi Lần 1, Ban Quản lý Đào tạo tổng hợp tỷ lệ sinh viên được bảo lãnh thi đạt theo từng học phần (tính gộp trên toàn bộ các lớp cùng học phần do Giảng viên phụ trách):",
        bold_prefix="3. Đánh giá trách nhiệm đối với Giảng viên bảo lãnh: ",
    )
    _add_body(
        doc,
        "Nếu tỷ lệ sinh viên được bảo lãnh thi đạt Lần 1 đạt từ 80% trở lên (≥ 80%): Giảng viên KHÔNG bị trừ điểm hiệu suất.",
        bold_prefix="a) Đạt ngưỡng chất lượng (≥ 80% qua môn): ",
        indent_cm=0.6,
    )
    _add_body(
        doc,
        "Nếu tỷ lệ sinh viên được bảo lãnh thi đạt Lần 1 dưới 80% (< 80%): Giảng viên bị trừ 0,02 điểm hiệu suất cho học phần đó. Các trường hợp vi phạm quy trình bảo lãnh hoặc chỉnh sửa dữ liệu LMS bị xem xét xử lý kỷ luật theo quy định hiện hành của Công ty.",
        bold_prefix="b) Chưa đạt ngưỡng chất lượng (< 80% qua môn): ",
        indent_cm=0.6,
    )

    # Điều 6
    _add_article_heading(doc, "Điều 6. Hiệu lực thi hành")
    _add_body(
        doc,
        "Quy định này có hiệu lực kể từ ngày ký ban hành và thay thế các nội dung trước đây tại Phụ lục 02 kèm theo Quyết định số 18/2026/QĐ-RE. Ban Quản lý Đào tạo, Bộ phận Khảo thí, các Giảng viên, Cố vấn học tập và toàn thể Sinh viên chịu trách nhiệm phổ biến và thực hiện nghiêm túc Quy định này.",
    )

    doc.add_paragraph()
    sig_tbl = doc.add_table(rows=1, cols=3)
    sig_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _remove_table_borders(sig_tbl)
    for cell, title, sub in zip(
        sig_tbl.rows[0].cells,
        ["TRƯỞNG PHÒNG QLĐT", "GIÁM ĐỐC ĐÀO TẠO", "TỔNG GIÁM ĐỐC"],
        ["(Đề xuất & Thẩm định)\n\n\n\nNguyễn Xuân Bách", "(Phê duyệt chuyên môn)\n\n\n\nNguyễn Duy Quang", "(Ký ban hành)\n\n\n\nNguyễn Việt Lâm"],
    ):
        cell.width = Cm(5.5)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_t = p.add_run(title + "\n")
        r_t.font.name, r_t.font.size, r_t.font.bold = "Times New Roman", Pt(11.5), True
        r_s = p.add_run(sub)
        r_s.font.name, r_s.font.size, r_s.font.italic = "Times New Roman", Pt(11), True

    # Phụ lục 01: Mẫu Đơn & Cam kết Bảo lãnh Dự thi
    doc.add_page_break()
    pa = doc.add_paragraph()
    pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ra = pa.add_run("PHỤ LỤC 01\nĐƠN ĐỀ NGHỊ VÀ CAM KẾT BẢO LÃNH ĐIỀU KIỆN DỰ THI")
    ra.font.name, ra.font.size, ra.font.bold = "Times New Roman", Pt(13.5), True
    ra.font.color.rgb = RGBColor(0x99, 0x1B, 0x1B)

    _add_body(doc, "1. Họ và tên sinh viên: ..................................................   Mã SV: ......................   Lớp: ..........................")
    _add_body(doc, "2. Học phần đề nghị bảo lãnh: .....................................   Ngày thi: ..../..../202...   Lượt bảo lãnh: [ ] L1  [ ] L2")
    _add_body(doc, "3. Dữ liệu quá trình trên LMS: R-point: ....../120  |  Chuyên cần: ......% (≥60%)  |  Bài tập: ......% (≥50%)")
    _add_body(doc, "4. Đánh giá 80/20 của Giảng viên: Năng lực: ....../80đ  |  Tiến bộ: ....../20đ  |  Tổng: ....../100đ  |  Vi phạm mới: [ ] Không  [ ] Có")
    _add_body(doc, "5. Minh chứng kèm theo: [ ] Bài kiểm tra năng lực   [ ] Sản phẩm/BTL   [ ] Tiến độ LMS   [ ] Thông báo CVHT/Gia đình (nếu Lượt 2)")
    _add_body(
        doc,
        "Tôi đã đọc, hiểu rõ và tự nguyện cam kết tuân thủ Quy định về việc bảo lãnh điều kiện dự thi của Rikkei Education: (i) Tôi chỉ có 01 (một) cơ hội dự thi duy nhất ở kỳ thi Lần 1; (ii) Nếu thi không đạt hoặc bỏ thi, tôi KHÔNG ĐƯỢC PHÉP đăng ký thi lại Lần 2, chấp nhận học lại học phần và chấm dứt quyền bảo lãnh Lượt 2 trong học kỳ.",
        bold_prefix="6. Cam kết của Sinh viên: ",
    )

    sig2 = doc.add_table(rows=1, cols=3)
    sig2.alignment = WD_TABLE_ALIGNMENT.CENTER
    _remove_table_borders(sig2)
    for cell, lbl in zip(
        sig2.rows[0].cells,
        ["SINH VIÊN CAM KẾT\n(Ký, ghi rõ họ tên)\n\n\n", "GIẢNG VIÊN BẢO LÃNH\n(Ký, ghi rõ họ tên)\n\n\n", "BAN QLĐT / GĐĐT DUYỆT\n(Ký, ghi rõ họ tên)\n\n\n"],
    ):
        cell.width = Cm(5.5)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(lbl)
        r.font.name, r.font.size, r.font.bold = "Times New Roman", Pt(11), True

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)
    return OUT_DOCX


def build_unified_html() -> Path:
    """Trực quan hóa siêu gọn 1 trang: Luồng 6 bước rõ thời gian & người phụ trách + Mốc 75% (-0,01 HSNS) + Quy định cốt lõi."""
    html_doc = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Quy Trình Bảo Lãnh Điều Kiện Dự Thi — Rikkei Education</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
  :root {
    --crimson: #C8102E;
    --crimson-dark: #991B1B;
    --crimson-soft: #FDF2F4;
    --ink: #0F172A;
    --muted: #64748B;
    --line: #E2E8F0;
    --bg: #F8FAFC;
    --card: #FFFFFF;
    --green: #059669;
    --green-bg: #ECFDF5;
    --amber: #D97706;
    --amber-bg: #FFFBEB;
    --red: #DC2626;
    --red-bg: #FEF2F2;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: 'Be Vietnam Pro', system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.5;
    overflow-x: hidden;
  }
  .wrap { max-width: 1260px; margin: 0 auto; padding: 24px 20px 48px; }

  .hero {
    background: var(--card); border: 1px solid var(--line); border-top: 4px solid var(--crimson);
    border-radius: 16px; padding: 20px 24px; margin-bottom: 20px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, .04);
  }
  .hero-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; }
  .kicker { font-size: 11.5px; font-weight: 800; letter-spacing: .07em; text-transform: uppercase; color: var(--crimson); }
  h1 { margin: 4px 0 2px; font-size: 23px; font-weight: 800; color: var(--ink); }
  .sub { font-size: 13px; color: var(--muted); margin: 0; }
  .back-btn {
    text-decoration: none; font-size: 12.5px; font-weight: 700; color: var(--ink);
    background: #F1F5F9; padding: 8px 14px; border-radius: 999px; border: 1px solid var(--line);
  }
  .back-btn:hover { background: #E2E8F0; }

  .kpi-row {
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-top: 16px;
  }
  @media (max-width: 900px) { .kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .kpi {
    background: #F8FAFC; border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px;
  }
  .kpi-lbl { font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; }
  .kpi-val { font-size: 15px; font-weight: 800; color: var(--crimson-dark); margin-top: 3px; }
  .kpi-note { font-size: 12px; color: var(--muted); margin-top: 2px; }

  .section {
    background: var(--card); border: 1px solid var(--line); border-radius: 16px;
    padding: 20px 24px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(15, 23, 42, .04);
  }
  .sec-head {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
    margin-bottom: 16px; padding-bottom: 10px; border-bottom: 1px solid var(--line);
  }
  .sec-title { font-size: 16.5px; font-weight: 800; margin: 0; color: var(--ink); }
  .sec-tag { font-size: 12px; font-weight: 700; color: var(--crimson); background: var(--crimson-soft); padding: 4px 10px; border-radius: 999px; }

  .flow-grid {
    display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px;
  }
  @media (max-width: 960px) { .flow-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 640px) { .flow-grid { grid-template-columns: 1fr; } }

  .step-card {
    border: 1px solid var(--line); border-radius: 14px; padding: 16px;
    background: #FFFFFF; display: flex; flex-direction: column; gap: 8px;
    transition: border-color .15s, box-shadow .15s;
  }
  .step-card:hover { border-color: #FCA5A5; box-shadow: 0 4px 12px rgba(200, 16, 46, .06); }
  .step-card.step-final { border: 1.5px solid #FCA5A5; background: #FFFDFD; }

  .step-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .step-num {
    display: inline-flex; align-items: center; justify-content: center;
    background: var(--crimson); color: #fff; font-size: 11.5px; font-weight: 800;
    padding: 4px 10px; border-radius: 999px;
  }
  .step-time {
    font-size: 11.5px; font-weight: 700; color: var(--crimson-dark);
    background: var(--crimson-soft); padding: 3px 9px; border-radius: 6px;
  }
  .step-title { font-size: 14.5px; font-weight: 800; color: var(--ink); margin: 2px 0 0; }
  .step-owner {
    font-size: 12px; font-weight: 600; color: #334155;
    background: #F1F5F9; padding: 5px 10px; border-radius: 8px;
  }
  .step-owner b { color: var(--ink); }
  .step-bullets {
    margin: 2px 0 0; padding-left: 16px; font-size: 12.5px; color: #334155;
  }
  .step-bullets li { margin-bottom: 4px; }

  .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
  @media (max-width: 860px) { .grid-2 { grid-template-columns: 1fr; } }

  .rule-box { border-radius: 12px; padding: 16px 18px; border: 1px solid var(--line); }
  .rule-box.ok { background: var(--green-bg); border-color: #6EE7B7; }
  .rule-box.bad { background: var(--red-bg); border-color: #FCA5A5; }
  .rule-box h3 { margin: 0 0 8px; font-size: 14.5px; font-weight: 800; }
  .rule-box ul { margin: 0; padding-left: 18px; font-size: 13px; }
  .rule-box li { margin-bottom: 5px; }

  .bullet-panel { margin: 0; padding-left: 18px; font-size: 13.5px; color: #1E293B; }
  .bullet-panel li { margin-bottom: 9px; }

  .calc-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
  .field label { display: block; font-size: 12px; font-weight: 700; color: var(--muted); margin-bottom: 4px; }
  .field input {
    width: 100%; padding: 8px 10px; border: 1px solid #CBD5E1; border-radius: 8px;
    font-family: inherit; font-size: 14px; font-weight: 700;
  }
  .calc-out {
    margin-top: 10px; padding: 12px 14px; border-radius: 10px; font-size: 13px; font-weight: 700;
  }
  .calc-out.ok { background: var(--green-bg); color: #065F46; border: 1px solid #6EE7B7; }
  .calc-out.bad { background: var(--red-bg); color: #991B1B; border: 1px solid #FCA5A5; }

  .scen-btns { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
  .s-btn {
    border: 1px solid var(--line); background: #fff; color: var(--ink); font-family: inherit;
    font-size: 12px; font-weight: 700; padding: 6px 11px; border-radius: 999px; cursor: pointer;
  }
  .s-btn.active { background: var(--crimson); color: #fff; border-color: var(--crimson); }
  .scen-out {
    margin-top: 10px; padding: 10px 14px; border-radius: 10px; font-size: 12.5px;
    background: #F8FAFC; border: 1px solid var(--line); color: #1E293B;
  }

  .footer { text-align: center; font-size: 12px; color: var(--muted); margin-top: 18px; }
</style>
</head>
<body>
<div class="wrap">

  <!-- HEADER -->
  <div class="hero">
    <div class="hero-top">
      <div>
        <div class="kicker">Rikkei Education · Ban Quản lý Đào tạo (Phụ lục 02 — QĐ 18/2026/QĐ-RE)</div>
        <h1>Quy Trình Bảo Lãnh Điều Kiện Dự Thi</h1>
        <p class="sub">Luồng xử lý 06 bước trên hệ thống LMS, mốc thời gian, người phụ trách và đánh giá sau bảo lãnh</p>
      </div>
      <a class="back-btn" href="00_Cong_Bao_Cao_QLDT.html">← Về Cổng Báo Cáo QLĐT</a>
    </div>
    <div class="kpi-row">
      <div class="kpi">
        <div class="kpi-lbl">Hạn mức bảo lãnh</div>
        <div class="kpi-val">Tối đa 02 học phần / kỳ</div>
        <div class="kpi-note">Áp dụng cho mỗi sinh viên</div>
      </div>
      <div class="kpi">
        <div class="kpi-lbl">Thời hạn chốt DS</div>
        <div class="kpi-val">16:30 Ngày T-1</div>
        <div class="kpi-note">Khớp ca cuối 16:10 &amp; giờ hành chính</div>
      </div>
      <div class="kpi">
        <div class="kpi-lbl">Đánh giá Giảng viên</div>
        <div class="kpi-val">&ge; 75% qua môn = 0 trừ</div>
        <div class="kpi-note">&lt; 75% trừ 0,01 HSNS đào tạo tháng</div>
      </div>
      <div class="kpi">
        <div class="kpi-lbl">Nguyên tắc chấm thi</div>
        <div class="kpi-val">100% Chấm chéo độc lập</div>
        <div class="kpi-note">GV bảo lãnh không chấm lớp mình</div>
      </div>
    </div>
  </div>

  <!-- LUỒNG XỬ LÝ 6 BƯỚC -->
  <div class="section">
    <div class="sec-head">
      <h2 class="sec-title">01 · Luồng Xử Lý Bảo Lãnh Dự Thi (06 Bước Nối Tiếp)</h2>
      <span class="sec-tag">Hoàn tất đúng 16:30 Ngày T-1</span>
    </div>

    <div class="flow-grid">
      <div class="step-card">
        <div class="step-top">
          <span class="step-num">BƯỚC 1</span>
          <span class="step-time">Sau ca cuối (T-2)</span>
        </div>
        <div class="step-title">Sinh viên không đủ điều kiện thi</div>
        <div class="step-owner">Phụ trách: <b>Hệ thống LMS &amp; Sinh viên</b></div>
        <ul class="step-bullets">
          <li>Hệ thống LMS chốt R-point sau buổi học cuối cùng của học phần.</li>
          <li>Giữ nguyên điểm danh, bài tập, R-point gốc; không xóa/sửa dữ liệu.</li>
        </ul>
      </div>

      <div class="step-card">
        <div class="step-top">
          <span class="step-num">BƯỚC 2</span>
          <span class="step-time">16:10 (T-2) – 09:00 (T-1)</span>
        </div>
        <div class="step-title">GV đánh giá tiến bộ &amp; năng lực</div>
        <div class="step-owner">Phụ trách: <b>Giảng viên bộ môn</b></div>
        <ul class="step-bullets">
          <li>Rà soát năng lực chuyên môn đáp ứng chuẩn đầu ra học phần.</li>
          <li>Đánh giá sự tiến bộ về ý thức, thái độ và kỷ luật học tập của SV.</li>
        </ul>
      </div>

      <div class="step-card">
        <div class="step-top">
          <span class="step-num">BƯỚC 3</span>
          <span class="step-time">09:00 – 10:30 (T-1)</span>
        </div>
        <div class="step-title">GV làm đơn bảo lãnh trên hệ thống LMS</div>
        <div class="step-owner">Phụ trách: <b>Giảng viên bộ môn</b></div>
        <ul class="step-bullets">
          <li>Đính kèm <b>ảnh minh chứng</b> học tập / kết quả đánh giá năng lực.</li>
          <li><b>Viết đánh giá</b> rõ ràng về năng lực và tiến bộ của sinh viên.</li>
        </ul>
      </div>

      <div class="step-card">
        <div class="step-top">
          <span class="step-num">BƯỚC 4</span>
          <span class="step-time">10:30 – 13:30 (T-1)</span>
        </div>
        <div class="step-title">Ban QLĐT xem xét &amp; duyệt đơn</div>
        <div class="step-owner">Phụ trách: <b>Ban Quản lý Đào tạo</b></div>
        <ul class="step-bullets">
          <li>Đối chiếu dữ liệu R-point gốc, kiểm tra hạn mức bảo lãnh và minh chứng.</li>
          <li>Xác nhận duyệt thẩm định và trình danh sách lên Giám đốc Đào tạo.</li>
        </ul>
      </div>

      <div class="step-card">
        <div class="step-top">
          <span class="step-num">BƯỚC 5</span>
          <span class="step-time">13:30 – 16:30 (T-1)</span>
        </div>
        <div class="step-title">GĐĐT duyệt đơn &amp; Chốt khảo thí</div>
        <div class="step-owner">Phụ trách: <b>GĐĐT · Ban QLĐT · Khảo thí</b></div>
        <ul class="step-bullets">
          <li><b>13:30 – 15:30:</b> Giám đốc Đào tạo xem xét và phê duyệt đơn.</li>
          <li><b>15:30 – 16:00:</b> Nếu GĐĐT chưa xử lý, <b>Ban QLĐT hỗ trợ duyệt</b> kịp giờ thi.</li>
          <li><b>16:00 – 16:30:</b> Khảo thí chốt phòng thi &amp; bố trí chấm chéo.</li>
        </ul>
      </div>

      <div class="step-card step-final">
        <div class="step-top">
          <span class="step-num">BƯỚC 6</span>
          <span class="step-time">Sau khi có điểm thi</span>
        </div>
        <div class="step-title">Đánh giá sau bảo lãnh</div>
        <div class="step-owner">Phụ trách: <b>Ban QLĐT &amp; Bộ phận Khảo thí</b></div>
        <ul class="step-bullets">
          <li>Tổng hợp tỷ lệ qua môn của toàn bộ SV được GV bảo lãnh theo học phần.</li>
          <li><b>&ge; 75% qua môn:</b> Không trừ hiệu suất · <b>&lt; 75%:</b> Trừ <b>0,01 HSNS</b> đào tạo tháng.</li>
        </ul>
      </div>
    </div>
  </div>

  <!-- QUY ĐỊNH CỐT LÕI & CÔNG CỤ TÍNH NHANH -->
  <div class="grid-2">
    <div class="section" style="margin-bottom:0">
      <div class="sec-head">
        <h2 class="sec-title">02 · Quy Định Cốt Lõi &amp; Đánh Giá Bảo Lãnh</h2>
      </div>
      <ul class="bullet-panel">
        <li><b>Bảo lưu dữ liệu LMS:</b> Giữ nguyên điểm danh, bài tập, R-point gốc; cấm xóa/sửa; không bảo lãnh hồi tố.</li>
        <li><b>Hạn mức:</b> Tối đa <b>02 học phần / học kỳ</b> cho mỗi sinh viên.</li>
        <li><b>Đánh giá Giảng viên (theo học phần):</b> Đạt <b>&ge; 75%</b> SV được bảo lãnh qua môn → không trừ hiệu suất; dưới 75% → trừ <b>0,01 HSNS đào tạo tháng</b>.</li>
        <li><b>Chấm thi độc lập:</b> Giảng viên đứng tên bảo lãnh không tham gia chấm thi lớp mình (hỗ trợ chấm chéo trực tuyến HN – HCM).</li>
        <li><b>Mốc ngày làm việc:</b> Nếu lịch thi rơi vào sáng Thứ Hai, quy trình hoàn tất vào <b>16:30 Thứ Sáu</b> tuần liền trước.</li>
      </ul>
    </div>

    <div class="section" style="margin-bottom:0">
      <div class="sec-head">
        <h2 class="sec-title">03 · Công Cụ Tra Cứu Nhanh</h2>
      </div>
      <div style="font-size:13px;font-weight:700;color:var(--ink)">Tính nhanh HSNS Giảng viên (Mốc &ge; 75% qua môn theo học phần):</div>
      <div class="calc-row">
        <div class="field">
          <label>Tổng SV GV bảo lãnh trong môn</label>
          <input type="number" id="lec-total" min="1" max="100" value="8" oninput="runLec()" />
        </div>
        <div class="field">
          <label>Số SV thi ĐẠT</label>
          <input type="number" id="lec-pass" min="0" max="100" value="6" oninput="runLec()" />
        </div>
      </div>
      <div id="lec-out" class="calc-out ok"></div>

      <div style="font-size:13px;font-weight:700;color:var(--ink);margin-top:16px">Kiểm tra luồng duyệt mốc 15:30 (Bước 5):</div>
      <div class="scen-btns">
        <button class="s-btn active" id="sb1" onclick="showScen(1)">GĐĐT duyệt &lt; 15:30</button>
        <button class="s-btn" id="sb2" onclick="showScen(2)">GĐĐT chưa xử lý (&gt; 15:30)</button>
        <button class="s-btn" id="sb3" onclick="showScen(3)">GĐĐT từ chối</button>
      </div>
      <div id="scen-out" class="scen-out"></div>
    </div>
  </div>

  <div class="footer">Ban Quản lý Đào tạo · Rikkei Education · Quy định Bảo lãnh Điều kiện Dự thi</div>
</div>

<script>
function runLec() {
  const tot = Math.max(1, parseInt(document.getElementById('lec-total').value || '1', 10));
  let pass = Math.max(0, parseInt(document.getElementById('lec-pass').value || '0', 10));
  if (pass > tot) {
    pass = tot;
    document.getElementById('lec-pass').value = pass;
  }
  const pct = (pass / tot) * 100;
  const out = document.getElementById('lec-out');
  if (pct >= 75) {
    out.className = 'calc-out ok';
    out.textContent = `✓ Đạt ${pct.toFixed(1)}% (${pass}/${tot} SV qua môn) → Không bị trừ HSNS đào tạo tháng.`;
  } else {
    const need = Math.ceil(tot * 0.75);
    out.className = 'calc-out bad';
    out.textContent = `✗ Đạt ${pct.toFixed(1)}% (${pass}/${tot} SV qua môn, cần tối thiểu ${need}/${tot}) → Trừ 0,01 HSNS đào tạo tháng.`;
  }
}

function showScen(n) {
  ['sb1', 'sb2', 'sb3'].forEach((id, idx) => {
    document.getElementById(id).className = (idx + 1 === n) ? 's-btn active' : 's-btn';
  });
  const box = document.getElementById('scen-out');
  if (n === 1) {
    box.innerHTML = '<b>Kịch bản chuẩn:</b> GĐĐT duyệt trước 15:30 → Chuyển danh sách sang Khảo thí lúc 16:00 → Chốt phòng thi xong đúng 16:30.';
  } else if (n === 2) {
    box.innerHTML = '<b>Hỗ trợ kịp lịch thi:</b> Quá 15:30 GĐĐT chưa xử lý → Ban QLĐT hỗ trợ duyệt (15:30–16:00) → Chuyển Khảo thí chốt đúng 16:30 &amp; báo cáo lại GĐĐT.';
  } else {
    box.innerHTML = '<b>Dừng hồ sơ:</b> GĐĐT đã từ chối → Kết thúc hồ sơ ngay lập tức và phản hồi lại cho Giảng viên / Sinh viên.';
  }
}

runLec();
showScen(1);
</script>
</body>
</html>
"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    return OUT_HTML


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p_doc = build_docx()
    p_html = build_unified_html()
    print(f"OK DOCX (ACADEMIC STYLE): {p_doc} ({p_doc.stat().st_size:,} bytes)")
    print(f"OK HTML (4 PILLARS):      {p_html} ({p_html.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
