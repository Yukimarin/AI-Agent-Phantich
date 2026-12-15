# Cổng Tra cứu Học tập Sinh viên (Dành riêng cho Tư vấn viên)

Ứng dụng web gọn nhẹ, **tách biệt hoàn toàn** khỏi các báo cáo nội bộ của Phòng QLĐT. Tư vấn viên chỉ tìm kiếm sinh viên và xem kết quả học tập **chia theo từng học kỳ** trên giao diện toàn trang.

## Kiến trúc 2 chế độ (Không cần dựng Backend phức tạp)

### Chế độ 1: Chạy trực tiếp trên máy (Local Proxy + MySQL + LMS AI)
- Nhấn đúp `Mo_Tra_Cuu_Sinh_Vien.bat` ở thư mục gốc hoặc chạy:
  ```powershell
  uv run python -m pmo crm
  ```
- Web tự động mở tại `http://127.0.0.1:8765/`.
- Khi mở hồ sơ một sinh viên **KS26** (hoặc SV có môn đang học trên LMS), bấm nút **🔄 Cập nhật Realtime LMS** để server proxy nhẹ (`student_lookup_app/server.py`) gọi trực tiếp `lms_course_class_statistics` trên LMS AI bằng `LMS_TOKEN` trong `.env` và cập nhật số liệu mới nhất ngay trên màn hình.
- Nếu cần mở nhanh không bật server (`file:///student_lookup_app/static/index.html`), giao diện tự đọc bản snapshot đóng gói sẵn tại `student_lookup_app/data/students_bundle.js`.

### Chế độ 2: Đưa lên Online miễn phí cho cả team Tư vấn viên (Serverless Proxy)
Vì LMS AI yêu cầu `Bearer LMS_TOKEN` (nếu nhúng thẳng vào HTML/JS sẽ lộ quyền admin và bị chặn CORS), cách tối giản nhất không cần thuê server hay dựng backend là dùng **Cloudflare Worker** (~100 dòng, miễn phí 100.000 lượt/ngày) làm cầu nối:

1. Di chuyển vào thư mục `student_lookup_app/cloudflare_worker/`:
   ```powershell
   npx wrangler login
   npx wrangler secret put LMS_TOKEN
   npx wrangler deploy
   ```
2. Xuất static site (`student_lookup_app/static/index.html` + `student_lookup_app/data/students_bundle.js`) lên Cloudflare Pages có bật **Cloudflare Access** (chỉ cho phép email nội bộ `@rikkeisoft.com` / `@rikkei.edu.vn` đăng nhập để bảo vệ thông tin sinh viên).

## Lưu ý bảo mật dữ liệu (PII)
- Thư mục `student_lookup_app/data/` và `data/crm/` chứa thông tin cá nhân sinh viên (SĐT, Email, CCCD) nên đã bị khóa trong `.gitignore`, **không bao giờ** đẩy lên GitHub hay GitHub Pages công khai.
