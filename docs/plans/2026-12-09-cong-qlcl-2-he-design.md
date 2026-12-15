# Thiết kế Cổng Báo cáo Quản lý Chất lượng Đào tạo 2 Hệ (PTIT & Hệ Ngắn hạn)

- **Ngày chốt:** 09/12/2026
- **Đối tượng sử dụng:** Ban Giám đốc, Giám đốc Đào tạo và đội ngũ Quản lý Chất lượng (QLCL) Rikkei Education.
- **Kiến trúc:** 1 Cổng điều hành duy nhất (`00_Cong_Bao_Cao_QLDT.html`, giao diện sáng chuẩn thương hiệu Rikkei Education `#BC2228`, không cuộn ngang, ngôn từ chuẩn giáo dục).
- **Khung đánh giá 4 Trụ cột (`0–100` điểm; Xanh $\ge 80$ · Vàng `65–79` · Đỏ `< 65`):**
  1. **Học viên & Chuyên cần (`30%`)**
  2. **Chất lượng Giảng dạy GV / Mentor (`25%`)**
  3. **Học liệu & Tiến độ Bài tập (`25%`)**
  4. **Phản hồi Học viên & Kết quả Đầu ra (`20%`)**
- **Cấu trúc 2 Tầng:**
  - **Trang 00:** Toàn cảnh chất lượng 2 hệ (PTIT vs Hệ Ngắn hạn) + Top điểm cần lưu ý.
  - **Nhánh 1 (Hệ Dài hạn PTIT):** `PTIT-01..05` (Giao ban tuần, Báo cáo ngày 4 khối & ĐK thi, Thực tập K24, Kỷ luật giảng dạy Worklane, Phản hồi SV).
  - **Nhánh 2 (Hệ Ngắn hạn):** `NH-01..03` (Tổng hợp 5 nhóm khóa học, Chi tiết lớp đang mở trên LMS, Hoạt động & chấm công Mentor).
