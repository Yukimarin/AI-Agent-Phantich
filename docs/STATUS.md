# STATUS — đọc đầu mỗi phiên (≤ 25 dòng)

> Cập nhật: 15/12/2026 23:28 · Kiến trúc **Harness – Loop – Graph**: 1 Lõi chung (`pmo/` + `knowledge/` + `data/03_contracts/`) + 2 Dự án con (`projects/01_rikkei_bi/` & `projects/02_qldt_ops/`)

## Trạng thái Hiện hành (`Snapshot 15/12/2026`)
- **1. Dự án con 1 — Rikkei Education BI (`projects/01_rikkei_bi/dist/` · sạch 100% trình BGĐ):**
  * **Toàn cảnh (có biểu đồ Xu hướng Tháng / Năm):** [00_Cong_Bao_Cao_QLDT.html](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/projects/01_rikkei_bi/dist/00_Cong_Bao_Cao_QLDT.html) (`4,570` HV đã nhập học · PTIT `1,288` · Ngắn hạn `3,282`).
  * **Hệ Dài hạn PTIT (`KS23–KS26`):** [01_He_Dai_Han_PTIT.html](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/projects/01_rikkei_bi/dist/01_He_Dai_Han_PTIT.html) — `20` lớp KS25 & KS26 (`808` SV), khóa cứng mốc **Dự báo qua môn cố định** tại `config/pass_forecast_baseline_lock.json`.
  * **Hệ Ngắn hạn:** [02_He_Ngan_Han.html](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/projects/01_rikkei_bi/dist/02_He_Ngan_Han.html) (`20` khóa học độc lập · `26` lớp LMS đang mở).
  * **Báo cáo Ngày AI-Report (tự động `12h10` & `16h15` T2–T6):** [05_Bang_Chi_So_Sau_Diem_Danh_AI_Report.html](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/projects/01_rikkei_bi/dist/05_Bang_Chi_So_Sau_Diem_Danh_AI_Report.html) — khóa 100% công thức `pmo/metrics/lms_fe.py`.
- **2. Dự án con 2 — QLĐT Ops Studio (`projects/02_qldt_ops/` · riêng tư, chặn bởi `.gitignore`):**
  * **Cổng Điều hành Nội bộ:** [index.html](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/projects/02_qldt_ops/index.html) (4 mục: Báo cáo ngày · KPI tháng & Mail · Chấm công Ngắn hạn & Mail · Việc ngoài lề).
  * **KPI Hàng tháng & Lark Mail (`--dry-run`):** `projects/02_qldt_ops/kpi_monthly/build_kpi_dashboard.py` (`0%` rò rỉ lương).
  * **Chấm công Hệ Ngắn hạn (TKB tổng + Mentor ngoài):** thả `.xlsx` vào `data/01_raw_inputs/tkb_tong/` rồi chạy `projects/02_qldt_ops/timesheet_shortterm/build_timesheet.py`.
- **3. Vòng lặp & Cổng Kiểm định (Harness G0–G3):**
  * `pmo/loops/daily_loop.py` (12h10 & 16h15) · `pmo/loops/monthly_loop.py` (cuối tháng) · `pmo/connectors/lark_mail.py` (SMTP + Dry-Run).
  * Chạy kiểm định toàn hệ thống: `uv run pytest tests/regression/ -v`.
