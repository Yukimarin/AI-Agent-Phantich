# Legacy Boilerplate Archive — `analyzing-database-for-reports`

Lưu trữ phần mã mẫu SQL Docker (`education-db-analytic-mariadb`) và CSS/HTML Boilerplate cũ được tách khỏi `.agents/skills/analyzing-database-for-reports/SKILL.md` vào ngày `04/12/2026` nhằm cắt giảm ~87% dung lượng nạp token mỗi khi gọi skill.

- Các dashboard chính thức hiện tại sử dụng hệ thống builder chuẩn hóa trong `pmo/` và `scripts/build_4_ai_qldt_reports.py`.
- Để tra cứu nhanh hồ sơ SV / Lớp / Giảng viên mà không cần viết script quét DB lẻ, dùng lệnh `uv run python -m pmo lookup "<từ_khóa>" [--excel]`.
