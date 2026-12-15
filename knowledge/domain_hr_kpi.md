# Tri thức Nghiệp vụ Dùng chung: KPI, Role/Rank & Bảo mật Nhân sự QLĐT

## 1. Cơ cấu Lương & Khung KPI Ban QLĐT (Chuẩn Form HR 2027)
- Lương cứng đồng loạt `5.300.000 đ`; lương mềm tính theo hệ số KPI (thang điểm `1–5` × tỷ trọng từng đầu việc, `5.00 = Hệ số KPI 1.00 = 100%`).
- 4 Nhóm vai trò (Role) gắn với 8 bậc Rank vận hành Rikkei:
  1. Quản lý Đào tạo & Chất lượng chung (`Nguyễn Xuân Bách`)
  2. Khảo thí & Điều phối Lịch học (`Mai Xuân Chinh`)
  3. Vận hành & CSKH Hệ Ngắn hạn (`Nguyễn Thị Ngọc Ánh`, `Nguyễn Thị Ngọc Ánh 1`)
  4. Quản lý Đào tạo PTIT & Thực tập (`Trần Thị Mỹ Phước`, `Doãn Thị Yến Nhi`, `Hoàng Phương Thúy`)

## 2. Quy tắc Bảo mật Tuyệt đối (Harness Gate G3)
- **Bản trình GĐĐT / HR:** Chứa đầy đủ mức lương và quỹ thưởng — giữ kín trong `projects/02_qldt_ops/outputs/` (bị chặn bởi `.gitignore`).
- **Bản gửi nhân sự hàng tháng & Lark Mail cá nhân:** Tuyệt đối **không chứa bất kỳ con số lương nào** và không để lộ điểm KPI của nhân sự khác.
- Bắt buộc xuất bản xem trước `--dry-run` trước mọi thao tác gửi mail hàng loạt.
