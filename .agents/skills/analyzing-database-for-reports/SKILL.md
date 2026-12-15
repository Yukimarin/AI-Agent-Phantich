---
name: analyzing-database-for-reports
description: Use when raw database tables or SQL dumps must be analyzed to produce highly structured executive-level insights and interactive dashboards, especially when facing query bottlenecks or custom UI aesthetics requirements.
---

# Analyzing Database for Reports (Compact Token-Optimized Guide)

## 1. Khi nào dùng (và KHÔNG dùng)
- **Dùng khi:** Cần khai phá dữ liệu vận hành lớn (MySQL dump / bảng >100k dòng) để tìm vi phạm SLA, kẽ hở quy trình (duyệt phép lùi ngày, gom chấm BTVN `<30s`) và xuất Dashboard HTML điều hành.
- **KHÔNG dùng khi:** Đã có sẵn dữ liệu trong PMO Data Hub (`ai_digest.md`, `students_360.json`, `worklane_audit_detailed.json`) — hãy dùng `uv run python -m pmo lookup "<từ_khóa>"` hoặc skill `run-analytics` để tốn **0 token quét DB**.

## 2. Quy tắc Kỹ thuật Bắt buộc (Chống Treo & Lỗi Mã hóa)
1. **Bulk-Extract 1 lần, Join trong bộ nhớ Python:** Tuyệt đối **CẤM** chạy query SQL bên trong vòng lặp `for` (`O(N)` subprocess gây treo hệ thống). Xuất TSV/JSON 1 lần rồi lập chỉ mục bằng `dict` / `defaultdict`.
2. **An toàn UTF-8 & Cột lớn trên Windows:**
   - Luôn đặt `sys.stdout.reconfigure(encoding="utf-8")` ở đầu script Python.
   - Khi đọc TSV/CSV có cột JSON/Markdown dài: gọi `csv.field_size_limit(100_000_000)`.
3. **Đúng khóa bảng:** Liên kết `student_id` với bảng `students` (không nhầm với bảng `user` của nhân sự/giảng viên nội bộ).

## 3. Tiêu chuẩn Tổng hợp & Giao diện Báo cáo
- **Phân tích điều hành (không chỉ đếm thô):** Chỉ rõ tỷ lệ vi phạm SLA, xu hướng bất thường theo tuần/khối, và đề xuất hành động gắn vai trò cụ thể (`Giảng viên bộ môn`, `CVHT`, `Trợ giảng`).
- **Giao diện HTML chuẩn:**
  - Dùng font `Inter` + `JetBrains Mono` (số liệu), có thanh tìm kiếm tức thì (Vanilla JS), bộ lọc tab SPA không tải lại trang, không cắt cụt chữ (`truncate`).
  - Xuất báo cáo đúng thư mục chuẩn trong `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/` hoặc `output/02_Thong_Ke_Dot_Xuat_Theo_Task/HTML_Chuyen_De_Le/`.
