# Thiết kế Dự án 1 (`projects/01_rikkei_bi/`): Executive Visual Dashboard + Near-Realtime (GitHub Actions)

- **Ngày phê duyệt:** 2026-12-16
- **Kiến trúc dữ liệu:** Tách hoàn toàn dữ liệu thành `projects/01_rikkei_bi/dist/live_data.json` (có fallback nhúng sẵn `window.__INITIAL_DATA__` để mở local `file://` không bị CORS, và tự `fetch('./live_data.json?t=...')` mỗi 5 phút khi mở trên GitHub Pages).
- **Cơ chế Near-Realtime (PA 1):**
  - `.github/workflows/bi_realtime_sync.yml`: Chạy tự động mỗi **30 phút trong giờ hành chính T2–T6 (08:00–18:00 ICT)** + hỗ trợ bấm tay `workflow_dispatch`.
  - Quét LMS AI (READ-ONLY) bằng duy nhất `pmo/metrics/lms_fe.py` → cập nhật `live_data.json` + dựng lại `00 / 01 / 02` → chạy Harness Gate → tự publish `projects/01_rikkei_bi/dist/` lên nhánh `gh-pages` (`/bi/`).
- **3 Trang Visual Cockpit (80% Biểu đồ · 0 tab cũ · 0 đoạn văn dài):**
  1. **`index.html` / `00_Cong_Bao_Cao_QLDT.html`**: Toàn cảnh Rikkei Education (Biểu đồ Xu hướng Tháng/Năm + 2 cửa vào lớn `Hệ PTIT` & `Hệ Ngắn hạn`, bỏ sạch link báo cáo cũ, hiển thị badge **`● Live · Cập nhật HH:mm`**).
  2. **`01_He_Dai_Han_PTIT.html`**: 1 màn hình cuộn mượt 4 cụm biểu đồ cho BGĐ:
     - Thanh 5 KPI Đèn giao thông (Tổng nhập học · Duy trì · Bảo lưu · Thôi học · Đủ ĐK thi vs Dự báo cố định).
     - Biểu đồ **Stacked Bar 100% Rơi rụng theo 4 khóa (`KS23 → KS26`)**.
     - Biểu đồ **Donut + Bar 4 nhóm Nguyên nhân gốc & % Rơi rụng Kiểm soát được** (suy luận từ Master + LMS + Khảo sát + lệch Master/LMS).
     - Biểu đồ **Radar Phát hiện Sớm (T-4 / T-2 / T-1 tuần)** & **Biểu đồ Đủ ĐK dự thi thực tế vs Mốc Dự báo qua môn cố định (`20` lớp KS25–KS26)** + tóm tắt OJT KS24.
  3. **`02_He_Ngan_Han.html`**: 1 màn hình cuộn mượt 4 cụm biểu đồ cho BGĐ:
     - Thanh 5 KPI Đèn giao thông (Tổng nhập học · Đang học · Tốt nghiệp · Bảo lưu/Thôi học · Chưa đủ ĐK TN).
     - Biểu đồ **Xếp hạng Khóa học có tỷ lệ Bảo lưu/Thôi học cao nhất vs Giữ chân tốt nhất**.
     - Biểu đồ **Ma trận Bong bóng 4 góc (Quy mô × Tỷ lệ Duy trì)** hỗ trợ BGĐ quyết định mở rộng / cứu chất lượng / rà soát khóa học.
     - Biểu đồ **Đèn giao thông `26` lớp đang mở (`Đỏ / Vàng / Xanh`)** + **Phân rã 4 nhóm nguyên nhân rơi rụng Hệ Ngắn hạn**.
