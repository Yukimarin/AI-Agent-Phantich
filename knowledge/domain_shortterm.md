# Tri thức Nghiệp vụ Dùng chung: Hệ Ngắn hạn & Chấm công Mentor

## 1. Quy chuẩn Đếm Lớp & Học viên Đang học (Active)
- Tách rõ từng **Khóa học độc lập** (Frontend, Backend, Tester, Data, AI, Nhật ngữ, Xueba...).
- Loại trừ lớp đã kết thúc (không có TKB phát sinh trong tháng) và học viên đã có trạng thái **Tốt nghiệp**.
- Định mức chuẩn vận hành ngắn hạn (theo khung HR): `15` lớp quy đổi / `220` học viên trên mỗi nhân sự vận hành.

## 2. Quy chuẩn Chấm công Hệ Ngắn hạn
- **Nguồn chính:** File **Thời khóa biểu tổng** thả vào `data/01_raw_inputs/tkb_tong/` (bắt buộc dùng TKB tổng vì có cả **Mentor ngoài** chưa đồng bộ đủ trên LMS).
- **Nguyên tắc làm sạch (Gate G0):**
  - Chuẩn hóa tên Mentor/GV (bỏ khoảng trắng thừa, chuẩn Unicode NFC).
  - Phân biệt rõ vai trò: **Giảng viên chính**, **Trợ giảng**, **Mentor ngoài**.
  - Khử dòng trùng theo khóa `(Ngày | Ca/Khung giờ | Mã lớp | Họ tên Mentor)`.
- **Quy trình gửi Mail xác nhận công (Gate G3):**
  - Luôn chạy chế độ `--dry-run` xuất bảng đối chiếu `(Mentor | Email | Số buổi | Tổng giờ | Lớp phụ trách)` để Trưởng phòng duyệt trước khi gửi Lark Mail thật.
