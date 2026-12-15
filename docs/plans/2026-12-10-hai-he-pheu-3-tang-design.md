# Thiết kế Hệ thống Báo cáo Quản lý Chất lượng 2 Hệ — Phễu 3 Tầng Họp Ban Giám đốc

- **Ngày phê duyệt:** 10/12/2026
- **Kiến trúc tổng thể:**
  - `00_Cong_Bao_Cao_QLDT.html` (Toàn cảnh Rikkei Education) có **2 nút điều hướng trực tiếp**:
    1. **"Mở Dashboard & Báo cáo Hệ PTIT →"** → `01_He_Dai_Han_PTIT.html`
    2. **"Mở Dashboard & Báo cáo Hệ Ngắn hạn →"** → `02_He_Ngan_Han.html`
  - Mỗi hệ có file HTML rời gửi riêng cho Trưởng hệ và có nút **"← Toàn cảnh Rikkei Education"** quay lại.
- **Tư duy trình bày đồng nhất (Phễu 3 tầng trên Tab 01 của cả 2 hệ):**
  1. **Tầng 1 · Sức khỏe Hệ & Ma trận Đỏ–Vàng–Xanh tách rõ từng khóa học**
  2. **Tầng 2 · Chẩn đoán "Vấn đề đang nằm ở đâu?"** (dẫn chứng số liệu thực tế từ LMS & Hồ sơ Master)
  3. **Tầng 3 · Kế hoạch Hành động Cải thiện Chất lượng** (đọc từ `config/action_plan.json` để dễ cập nhật hằng tuần: Khóa/Hạng mục · Vấn đề · Hành động & Đầu mối · KPI mục tiêu & Hạn)
- **Các Tab chuyên sâu phía sau:**
  - `01_He_Dai_Han_PTIT.html`: `01 Dashboard 3 tầng` · `02 ĐGNL & OJT KS24` · `03 Báo cáo Ngày KS25/KS26` · `04 Cảnh báo Sớm & Dự báo Qua môn từng SV`
  - `02_He_Ngan_Han.html`: `01 Dashboard 3 tầng (tách rõ từng khóa)` · `02 Hồ sơ Chi tiết Từng Khóa học` · `03 Theo dõi 26 Lớp Đang mở` · `04 Hoạt động 19 Mentor`
- **Ngôn từ & giao diện:** 100% chuẩn hành chính giáo dục (không AI hóa), thương hiệu Rikkei Education `#BC2228`, `0 iframe`, `0` cuộn ngang, UTF-8 BOM, kiểm tra cú pháp JS bằng `node --check`.
