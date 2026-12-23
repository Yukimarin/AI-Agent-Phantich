# STATUS — đọc đầu mỗi phiên (≤ 25 dòng)

> Cập nhật: 23/12/2026 23:40 · `LMS_TOKEN` đã nâng cấp lên PAT 90 ngày (hạn `23/03/2027`) trên `.env` local & Vercel `jaxtina-live-api`.

## Trạng thái Hiện hành (`Snapshot 23/12/2026`)
- **1. Báo cáo Điều hành PTIT cho TGĐ Nguyễn Việt Lâm (`KS24 → KS26` · 2 Tầng Tuần/Tháng):**
  * **Link Vercel (Production, mở thẳng):** https://ptit-executive-report-yukimarin1.vercel.app · Local: [06_Bao_Cao_Dieu_Hanh_PTIT_Executive.html](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/output/01_rikkei_bi/06_Bao_Cao_Dieu_Hanh_PTIT_Executive.html)
  * Đồng bộ 100% nguồn gốc (`1,207` nhập học · `1,021` đang học `84.6%` · `113` Bảo lưu · `73` Thôi học · `119 SV` Dự báo nguy cơ học vụ) giữa `ceo_ptit_payload.json`, `bi_feed.json` và Thẻ BOT Lark `AI Report`.
- **2. Báo cáo Ngày PTIT & Thống kê Khung giờ nộp BTVN:**
  * [05_Bang_Chi_So_Sau_Diem_Danh_AI_Report.html](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/output/01_rikkei_bi/05_Bang_Chi_So_Sau_Diem_Danh_AI_Report.html) (`20` lớp KS25–KS26 + `9` lớp Ngoại ngữ KS26 + Bảng tỷ lệ nộp BTVN 6 khung giờ hàng ngày).
- **3. Cổng Điểm danh Đối tác Jaxtina (`12` lớp · Bảo mật PII & API Scope):**
  * Online: https://yukimarin.github.io/AI-Agent-Phantich/jaxtina-daily/ · API `jaxtina-live-api.vercel.app` (`HTTP 200` Jaxtina · `HTTP 403` lớp ngoài · khóa thứ tự SV theo Mã SV · hiển thị tỷ lệ đi học lũy kế 12/12 lớp · đã gỡ toàn bộ SĐT/Email/Ngày sinh khỏi bản công khai).
- **4. Đề xuất Vận hành QLĐT & Công nghệ RA HCM 2027 (Họp Thứ 6, 25/12 14:30):**
  * Online (Vercel): https://ra-hcm-2027-ops-yukimarin1.vercel.app · Local: [06_De_Xuat_Van_Hanh_Tu_Chu_RA_HCM_2027.html](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/output/03_chuyen_de_va_tai_lieu/06_De_Xuat_Van_Hanh_Tu_Chu_RA_HCM_2027.html)
  * Gồm Ma trận RACI · Bộ 10 chỉ số vận hành riêng HCM (3 nhóm) · Lộ trình 3 giai đoạn kèm Gate + Auto-Escalation · 4 đầu việc chốt với anh Phước.
- **5. Kiểm định hệ thống:** `pytest tests/regression/test_portals_and_forecast_v2.py` (`8/8 passed`) · `main: 6602672` · `gh-pages: 7a3eb39`.
