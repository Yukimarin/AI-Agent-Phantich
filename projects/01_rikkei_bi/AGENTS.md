# SCOPED RULES — Dự án con 1: Rikkei Education BI (`projects/01_rikkei_bi/`)

## Phạm vi & Quy tắc Tiết kiệm Token (0-Scan)
- **Phạm vi duy nhất:** Dashboard Toàn cảnh (theo Tháng/Năm), Hệ PTIT (`KS23–KS26`), Hệ Ngắn hạn, và Báo cáo Ngày (AI-Report).
- **Chỉ được đọc:** `data/03_contracts/*`, `knowledge/domain_ptit.md`, `knowledge/domain_shortterm.md`, và `pmo/metrics/lms_fe.py`.
- **Cấm tuyệt đối:**
  - Cấm đọc/nhúng dữ liệu từ `projects/02_qldt_ops/` (lương, KPI cá nhân, chấm công).
  - Cấm tự viết công thức CC/BT/EL ngoài `pmo/metrics/lms_fe.py`.
  - Cấm để lọt thuật ngữ kỹ thuật/AI jargon lên giao diện trình BGĐ.
- **Đầu ra sạch:** Chỉ xuất HTML sạch vào `projects/01_rikkei_bi/dist/` (đồng bộ từ `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/`). Đây là nguồn duy nhất được phép deploy cho BGĐ / GitHub Pages.
