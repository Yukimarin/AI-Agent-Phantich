"""PUBLISHER — Chuẩn hóa tên file Tiếng Việt dễ hiểu & Phân tách định dạng đầu ra.

Giải quyết 3 vấn đề cốt lõi cho người dùng:
1. Tách biệt hoàn toàn theo định dạng file (.html, .md, .xlsx, .docx) — không trộn lẫn.
2. Tách biệt "Báo cáo sử dụng thường xuyên (Định kỳ)" và "Thống kê đột xuất theo task lẻ".
3. Đặt lại tên file Tiếng Việt có đánh số thứ tự ưu tiên để bất kỳ ai mở thư mục cũng hiểu ngay.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from pmo.config import OUTPUT_DIR, ROOT
from pmo.warehouse import current_period

REGULAR_DIR = OUTPUT_DIR / "01_Bao_Cao_Su_Dung_Thuong_Xuyen"
REGULAR_HTML_DIR = REGULAR_DIR / "HTML_Dashboards"
REGULAR_MD_DIR = REGULAR_DIR / "Markdown_Tong_Hop"

ADHOC_DIR = OUTPUT_DIR / "02_Thong_Ke_Dot_Xuat_Theo_Task"
ADHOC_XLSX_DIR = ADHOC_DIR / "Excel_Xlsx"
ADHOC_DOCX_DIR = ADHOC_DIR / "Word_Docx"
ADHOC_MD_DIR = ADHOC_DIR / "Markdown_Phan_Tich_Le"
ADHOC_HTML_DIR = ADHOC_DIR / "HTML_Chuyen_De_Le"

# Ánh xạ từ file kỹ thuật nội bộ sang tên Tiếng Việt chuẩn, đánh số thứ tự theo mức độ ưu tiên sử dụng
HTML_PUBLISH_MAP = [
    ("output/dashboards/core/agent_5_master_portal.html", "00_Cong_Tong_Hop_Toan_Vien.html"),
    ("output/dashboards/management/weekly_director_report.html", "01_Bao_Cao_Giao_Ban_Dao_Tao_Tuan.html"),
    ("output/dashboards/management/worklane_staff_audit.html", "02_Kiem_Toan_Hieu_Suat_Nhan_Su_Worklane.html"),
    ("output/dashboards/management/director_cockpit.html", "03_Bang_Dieu_Khien_Giam_Doc_Dao_Tao.html"),
    ("output/dashboards/core/agent_1_student_discipline.html", "04_Theo_Doi_Ne_Nep_Hoc_Tap_Sinh_Vien.html"),
    ("output/dashboards/core/agent_2_academic_prediction.html", "05_Du_Bao_Ket_Qua_Hoc_Tap_Va_Nguy_Co.html"),
    ("output/dashboards/core/agent_3_ops_discipline.html", "06_Kiem_Toan_Ky_Luat_Tac_Nghiep_GV_TG.html"),
    ("output/dashboards/core/agent_4_daily_logs.html", "07_Phan_Tich_Nhat_Ky_Bao_Cao_Ngay.html"),
]

ACADEMIC_COHORT_HTML_MAP = [
    ("output/dashboards/academic/index.html", "00_Cong_Hoc_Vu_Ba_Khoa_KS24_25_26.html"),
    ("output/dashboards/academic/ks24/it214_microservices_cntt.html", "KS24_CNTT_Microservices_IT214.html"),
    ("output/dashboards/academic/ks25/it105_fastapi_cntt.html", "KS25_CNTT_FastAPI_IT105.html"),
    ("output/dashboards/academic/ks25/man107_qtkd.html", "KS25_QTKD_QuanTriChienLuoc_MAN107.html"),
    ("output/dashboards/academic/ks26/ssk101_cntt.html", "KS26_CNTT_KyNangHocTap_SSK101.html"),
    ("output/dashboards/academic/ks26/ssk101_qtkd.html", "KS26_QTKD_KyNangHocTap_SSK101.html"),
]

MD_PUBLISH_MAP = [
    ("output/reports/core/agent_5_master_portal.md", "02_Danh_Gia_KPI_Giang_Vien_Tro_Giang.md"),
    ("output/reports/management/director_cockpit.md", "03_Bao_Cao_Giam_Doc_Dao_Tao.md"),
    ("output/reports/core/agent_1_student_discipline.md", "04_Chi_Tiet_Ne_Nep_Sinh_Vien.md"),
    ("output/reports/core/agent_2_academic_prediction.md", "05_Chi_Tiet_Du_Bao_Hoc_Vu.md"),
    ("output/reports/core/agent_3_ops_discipline.md", "06_Chi_Tiet_Vi_Pham_Tac_Nghiep_GV_TG.md"),
    ("output/reports/core/agent_4_daily_logs.md", "07_Chi_Tiet_Bao_Cao_Ngay_Worklane.md"),
]


def publish_regular_reports(period: str | None = None) -> dict[str, int]:
    """Đồng bộ toàn bộ báo cáo định kỳ sang thư mục 01_Bao_Cao_Su_Dung_Thuong_Xuyen với tên tiếng Việt chuẩn."""
    period = period or current_period()
    REGULAR_HTML_DIR.mkdir(parents=True, exist_ok=True)
    REGULAR_MD_DIR.mkdir(parents=True, exist_ok=True)

    copied_html = 0
    for src_rel, dst_name in HTML_PUBLISH_MAP:
        src = ROOT / src_rel
        if src.exists():
            shutil.copy2(src, REGULAR_HTML_DIR / dst_name)
            copied_html += 1

    copied_md = 0
    tong_hop_src = OUTPUT_DIR / period / "tong_hop.md"
    if tong_hop_src.exists():
        shutil.copy2(tong_hop_src, REGULAR_MD_DIR / f"01_Bao_Cao_Tong_Hop_Tuan_{period}.md")
        copied_md += 1

    for src_rel, dst_name in MD_PUBLISH_MAP:
        src = ROOT / src_rel
        if src.exists():
            shutil.copy2(src, REGULAR_MD_DIR / dst_name)
            copied_md += 1

    return {"html": copied_html, "md": copied_md}


def organize_adhoc_and_mixed_files() -> dict[str, int]:
    """Dọn dẹp các file thống kê đột xuất / trái định dạng về đúng phân khu 02_Thong_Ke_Dot_Xuat_Theo_Task."""
    for d in (ADHOC_XLSX_DIR, ADHOC_DOCX_DIR, ADHOC_MD_DIR, ADHOC_HTML_DIR):
        d.mkdir(parents=True, exist_ok=True)

    moved = {"xlsx": 0, "docx": 0, "md": 0, "html": 0}

    # 1. Các file .xlsx nằm lẫn trong output/ root, output/dashboards/management/, output/reports/
    xlsx_Moves = [
        ("output/Danh_Sach_Sinh_Vien_KS26_Theo_Tung_Lop.xlsx", "KS26_Danh_Sach_Sinh_Vien_Theo_Tung_Lop.xlsx"),
        ("output/Thoi_Khoa_Bieu_Tung_Lop_KS26.xlsx", "KS26_Thoi_Khoa_Bieu_Tung_Lop.xlsx"),
        ("output/dashboards/management/K26_Danh_Sach_Sinh_Vien_Va_Phan_Nhom.xlsx", "KS26_Danh_Sach_SV_Va_Phan_Nhom.xlsx"),
        ("output/dashboards/management/K26_Danh_Sach_Sinh_Vien_Va_Phan_Nhom_MoiNhat.xlsx", "KS26_Danh_Sach_SV_Va_Phan_Nhom_MoiNhat.xlsx"),
        ("output/dashboards/management/K26_Danh_Sach_Theo_Tung_Nhom_Vi_Pham.xlsx", "KS26_Danh_Sach_Theo_Tung_Nhom_Vi_Pham.xlsx"),
        ("output/dashboards/management/K26_Theo_Doi_Chuyen_Dich_Hanh_Vi_Va_Giai_Phap.xlsx", "KS26_Theo_Doi_Chuyen_Dich_Hanh_Vi_Va_Giai_Phap.xlsx"),
        ("output/reports/K26_Danh_Sach_Sinh_Vien_Va_Phan_Nhom.xlsx", "KS26_Danh_Sach_SV_Va_Phan_Nhom.xlsx"),
        ("output/reports/K26_Danh_Sach_Sinh_Vien_Va_Phan_Nhom_MoiNhat.xlsx", "KS26_Danh_Sach_SV_Va_Phan_Nhom_MoiNhat.xlsx"),
        ("output/reports/K26_Danh_Sach_Theo_Tung_Nhom_Vi_Pham.xlsx", "KS26_Danh_Sach_Theo_Tung_Nhom_Vi_Pham.xlsx"),
        ("output/reports/k26_violation_analysis.xlsx", "KS26_Phan_Tich_Chi_Tiet_Vi_Pham.xlsx"),
        ("output/reports/KPI_Master_Khoi_Ngoai_Ngu.xlsx", "Worklane_KPI_Master_Khoi_Ngoai_Ngu.xlsx"),
        ("output/reports/proposed_kpi_master.xlsx", "Worklane_De_Xuat_KPI_Master_Chung.xlsx"),
    ]
    for src_rel, dst_name in xlsx_Moves:
        src = ROOT / src_rel
        if src.exists():
            shutil.move(str(src), str(ADHOC_XLSX_DIR / dst_name))
            moved["xlsx"] += 1

    # 2. Các file .docx nằm lẫn trong output/reports/
    docx_moves = [
        ("output/reports/Bao_Cao_Vi_Pham_K26.docx", "KS26_Bao_Cao_Vi_Pham_Ban_Dau.docx"),
        ("output/reports/Bao_Cao_Vi_Pham_K26_BanGiamDoc.docx", "KS26_Bao_Cao_Vi_Pham_Trinh_BGĐ.docx"),
        ("output/reports/Bao_Cao_Vi_Pham_K26_MoiNhat.docx", "KS26_Bao_Cao_Vi_Pham_Cap_Nhat_Moi_Nhat.docx"),
    ]
    for src_rel, dst_name in docx_moves:
        src = ROOT / src_rel
        if src.exists():
            shutil.move(str(src), str(ADHOC_DOCX_DIR / dst_name))
            moved["docx"] += 1

    # 3. Các file .md đột xuất nằm lẫn trong output/reports/ hoặc các thư mục con đột xuất trong output/2026-Wxx/
    md_moves = [
        ("output/reports/Bao_Cao_Vi_Pham_K26_BanGiamDoc.md", "KS26_Bao_Cao_Vi_Pham_Trinh_BGĐ.md"),
        ("output/reports/k26_violation_analysis_report.md", "KS26_Phan_Tich_Chi_Tiet_Vi_Pham.md"),
        ("output/2026-W41/khai_giang_hn/bao_cao.md", "2026-10-06_Thong_Ke_Khai_Giang_Ha_Noi.md"),
        ("output/2026-W41/ks25_hoc_ghep/bao_cao.md", "2026-10-08_Phan_Tich_SV_KS25_Hoc_Ghep_QTKD.md"),
        ("output/2026-W42/ket_qua_mon_ks26/tong_hop.md", "2026-10-14_Ket_Qua_Thi_Ket_Thuc_Mon_KS26.md"),
        ("output/2026-W42/ket_qua_ssk102/tong_hop.md", "2026-10-15_Ket_Qua_Mon_SSK102_QTKD.md"),
        ("output/2026-W42/kiem_toan_worklane/tong_hop.md", "2026-10-16_Kiem_Toan_Worklane_Giua_Tuan.md"),
        ("output/2026-W42/thong_ke_ks24_25_26/tong_hop.md", "2026-10-14_Thong_Ke_Chi_So_KS24_KS25_KS26.md"),
        ("output/2026-W43/thong_ke_nguy_co_ks26.md", "2026-10-19_Thong_Ke_Sinh_Vien_Nguy_Co_Cao_KS26.md"),
    ]
    for src_rel, dst_name in md_moves:
        src = ROOT / src_rel
        if src.exists():
            shutil.copy2(str(src), str(ADHOC_MD_DIR / dst_name))
            if src_rel.startswith("output/reports/"):
                src.unlink()
            moved["md"] += 1

    # 4. Các file HTML chuyên đề đột xuất trong output/dashboards/management/
    html_moves = [
        ("output/dashboards/management/bao_cao_k26_chuyen_dich_hanh_vi.html", "KS26_Chuyen_De_Chuyen_Dich_Hanh_Vi.html"),
        ("output/dashboards/management/k26_violation_dashboard.html", "KS26_Chuyen_De_Phan_Tich_Vi_Pham.html"),
    ]
    for src_rel, dst_name in html_moves:
        src = ROOT / src_rel
        if src.exists():
            shutil.move(str(src), str(ADHOC_HTML_DIR / dst_name))
            moved["html"] += 1

    # 5. Dọn các file .xlsx bị đặt trùng ở thư mục gốc data/ và file 0-byte data/qldt.db
    for loose_xlsx in (
        "data/Danh_Sach_Sinh_Vien_KS26_Theo_Tung_Lop.xlsx",
        "data/K26_Danh_Sach_Sinh_Vien_Va_Phan_Nhom.xlsx",
        "data/K26_Danh_Sach_Theo_Tung_Nhom_Vi_Pham.xlsx",
        "data/K26_Theo_Doi_Chuyen_Dich_Hanh_Vi_Va_Giai_Phap.xlsx",
        "data/Thoi_Khoa_Bieu_Tung_Lop_KS26.xlsx",
    ):
        p = ROOT / loose_xlsx
        if p.exists():
            p.unlink()

    empty_db = ROOT / "data" / "qldt.db"
    if empty_db.exists() and empty_db.stat().st_size == 0:
        empty_db.unlink()

    # 6. Dọn các file trái định dạng (.html, .xlsx) trong docs/domain/ sang legacy/archive_docs/
    archive_docs = ROOT / "legacy" / "archive_docs"
    for p in (ROOT / "docs").rglob("*"):
        if p.is_file() and p.suffix.lower() in (".xlsx", ".html", ".docx"):
            archive_docs.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(archive_docs / p.name))

    return moved

