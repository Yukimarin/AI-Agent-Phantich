# Kiến Trúc Hệ Thống Education CRM & Cấu Trúc Dự Án

> Thiết lập ngày 25/11/2026 trên nền PMO Data Hub (`pmo/`) và kho phân tích PTIT × Rikkei.

## 1. Cấu trúc tổng thể dự án sau chuẩn hóa

| Thành phần | Thư mục / Đường dẫn | Vai trò |
|---|---|---|
| **Core Data Hub** | `pmo/` (`cli.py`, `data_agent.py`, `metrics/`, `gates/`, `modules/`, `publisher.py`) | Pipeline chuẩn lấy dữ liệu LMS/Worklane/Excel, kiểm định Gate G0–G4, xuất báo cáo |
| **Education CRM App** | `pmo/crm/` (`student_builder.py`, `server.py`, `static/index.html`) | Web CRM nội bộ: Tra cứu Student 360° (KS24/KS25/KS26) + Cổng Báo cáo hợp nhất |
| **Kho dữ liệu CRM (PII)** | `data/crm/` (`students_360.json`, `crm_notes.json`) | Dữ liệu cá nhân SV & nhật ký chăm sóc CVHT — **được `.gitignore` chặn tuyệt đối** |
| **Báo cáo Định kỳ** | `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/` | Dashboard tuần/tháng chuẩn hóa tên tiếng Việt đánh số `00..13` |
| **Báo cáo Đột xuất** | `output/02_Thong_Ke_Dot_Xuat_Theo_Task/` | Đã dọn sạch trùng lặp; tách theo định dạng `Excel_Xlsx/`, `Word_Docx/`, `HTML_Chuyen_De_Le/`, `Markdown_Phan_Tich_Le/` |
| **Web Public (Non-PII)** | `deploy_web/` | Các dashboard tổng hợp không chứa PII chi tiết dùng cho GitHub Pages |
| **Lưu trữ cũ** | `legacy/` (`archive_adhoc_duplicates/`, `scratch_archive/`, `archive_periods/`) | Lưu trữ an toàn bản cũ/nháp, giữ sạch cây làm việc |

## 2. Nguyên tắc bảo mật & tách biệt PII
- Dữ liệu `data/crm/` chứa thông tin cá nhân sinh viên (SĐT, Email, CCCD, Ngày sinh, Nhật ký CVHT), **chỉ phục vụ cục bộ trên `http://127.0.0.1:8765`** qua lệnh `uv run python -m pmo crm` (hoặc `Mo_CRM_Dao_Tao.bat`).
- Tuyệt đối không copy `students_360.json` vào `deploy_web/` hoặc đẩy lên Git.

## 3. Lộ trình phát triển Education CRM (4 Pha)
- **Pha 1 (Đã hoàn thành — 25/11/2026)**: Student 360° (hợp nhất KS24/KS25 MySQL + KS26 LMS Warehouse), tra cứu không dấu, nhật ký CVHT, xuất Excel 1-click, tích hợp Kho Báo cáo Định kỳ & Đột xuất.
- **Pha 2 (Vận hành Lớp học & Điểm danh)**: Theo dõi điểm danh chi tiết từng buổi, đồng bộ thời khóa biểu & cảnh báo conflict GV/Phòng.
- **Pha 3 (Quản trị Nhân sự & Skill Matrix)**: Tích hợp Worklane Audit & Ma trận Năng lực Giảng viên/Trợ giảng (Mô hình QLĐT Tập trung).
- **Pha 4 (Phân quyền & Triển khai nội bộ)**: Tách giao diện React/API nếu cần phân quyền RBAC theo vai trò (Ban Giám đốc, QLĐT, CVHT, Leader).
