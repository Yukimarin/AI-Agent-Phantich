# SCOPED RULES — Dự án con 2: QLĐT Ops Automation (`projects/02_qldt_ops/`)

## Phạm vi & Quy tắc Tiết kiệm Token (0-Scan)
- **Phạm vi duy nhất:**
  1. `kpi_monthly/` — Dashboard đánh giá KPI hàng tháng & gửi Lark Mail cá nhân.
  2. `timesheet_shortterm/` — Chấm công hệ ngắn hạn (từ file TKB tổng gồm cả mentor ngoài) & gửi Mail xác nhận.
  3. `sandbox_adhoc/` — Công việc phát sinh đột xuất (theo thư mục `YYYY-MM_<ten_task>/`).
- **Chỉ được đọc:** `data/03_contracts/ops_kpi_feed.json`, `data/01_raw_inputs/tkb_tong/`, `knowledge/domain_shortterm.md`, `knowledge/domain_hr_kpi.md`.
- **Cấm tuyệt đối:**
  - Cấm sửa code của `projects/01_rikkei_bi/` hoặc `pmo/metrics/lms_fe.py`.
  - Cấm đẩy `projects/02_qldt_ops/outputs/` lên Git / GitHub Pages.
  - Cấm gửi Lark Mail thật nếu chưa chạy `--dry-run` và chưa có xác nhận của Trưởng phòng.
