---
name: shorttern-visual-report
description: Hệ thống thiết kế UI/UX chuẩn AI-Shorttern (Clean Editorial Light-Mode, Be Vietnam Pro, Crimson #9f1239, Dot-Grid Causal Canvas, Stage Cards & Chart.js xuất ảnh PNG Giao ban). Dùng khi thiết kế báo cáo khảo sát sinh viên, phân tích khó khăn/trở ngại, trực quan hóa quy trình vận hành SOP hoặc báo cáo chất lượng QLĐT.
---

# Chuẩn Thiết Kế Báo Cáo Trực Quan AI-Shorttern (`shorttern-visual-report`)

Kết hợp quy trình kiểm chứng dữ liệu của `AI-Shorttern` (`generate-quality-reports` + `visualize-ops-process`) với hệ thống UI Light-Mode tối giản, sắc nét, chụp/xuất ảnh PNG dán thẳng vào slide/tài liệu giao ban không bị lem nền tối.

## 1. Design Tokens Bắt Buộc (Calm Editorial Light-Mode)
- **Typography:** Google Font `'Be Vietnam Pro'` (`weights: 400, 500, 600` — tuyệt đối tránh `800/900` gây nặng mắt), `font-size: 13.5px`, `line-height: 1.55`, `-webkit-font-smoothing: antialiased`.
- **Bảng màu nền & viền:**
  - `--bg: #f8fafc` · `--surface: #ffffff` · `--canvas: #fcfcfd` · `--head-bg: #fafafa`
  - `--border: #e2e8f0` · `--border-strong: #cbd5e1`
  - `--text-primary: #0f172a` · `--text-body: #334155` · `--text-muted: #64748b`
  - `--accent: #9f1239` (Crimson) · `--accent-soft: #fff1f2` · `--accent-border: #fecdd3`
- **Semantic Role/Issue Pills (`border-radius: 999px; font-size: 11.5px; font-weight: 500; padding: 3px 10px`):**
  - `r-crimson` (Ưu tiên P1 / QLĐT): `#9f1239` / `#fff1f2` / `#fecdd3`
  - `r-amber` (Cảnh báo P2 / Vận hành): `#92400e` / `#fffbeb` / `#fde68a`
  - `r-blue` (Sinh viên / Học liệu): `#1e40af` / `#eff6ff` / `#bfdbfe`
  - `r-purple` (Hệ thống / Công nghệ / Quy định): `#5b21b6` / `#f5f3ff` / `#ddd6fe`
  - `r-emerald` (Điểm sáng / Đạt chuẩn): `#065f46` / `#ecfdf5` / `#a7f3d0`
  - `r-teal` (Cơ sở vật chất / Đối tác): `#115e59` / `#f0fdfa` / `#99f6e4`

## 2. Cấu Trúc Layout & Phân Tầng Thông Tin
1. **`.top-header`:** Thẻ trắng bo `12px`, tiêu đề `19px` (`font-weight: 600`), dòng phụ nêu rõ **cỡ mẫu `N`**, nguồn dữ liệu, thời điểm chốt, kèm cụm `.role-pill` chú giải hoặc nút xuất ảnh PNG.
2. **`.tabs`:** Thanh điều hướng gạch chân mảnh (`border-bottom: 2px solid var(--accent)` khi active), chia tách mạch lạc:
   - *Tab 1:* Tổng quan KPI, Biểu đồ xếp hạng Khó khăn & Sơ đồ Nhân quả (`.canvas` chấm bi `radial-gradient(#e2e8f0 1px, transparent 1px)` `18px 18px`) — tối ưu chụp ảnh Giao ban.
   - *Tab 2:* Bóc tách chi tiết từng Nhóm Khó khăn & Trở ngại theo thẻ `.stage-section` + bộ lọc `.group-bar` (`background: #e2e8f0; padding: 4px; border-radius: 10px`). Mỗi nhóm trình bày rõ **3 cột**: *(1) Biểu hiện & Trở ngại cụ thể (gắn mã lớp/phòng)* · *(2) Tiếng nói nguyên văn của SV (`Mã SV · Lớp`)* · *(3) Giải pháp & Đầu mối xử lý*.
   - *Tab 3:* Bảng tra cứu & lọc toàn văn phản hồi thực tế theo Cơ sở / Lớp / Nhóm vấn đề / Từ khóa.
   - *Tab 4 (nếu là khảo sát):* Kiểm soát chất lượng phiếu (bóc tách feedback linh tinh/đối phó & giải pháp chặn từ UX Form).

## 3. Quy Tắc Biểu Đồ Giao Ban & Chống Suy Diễn
- **Chart.js Light-Mode:** Nền trắng `#ffffff`, lưới mờ `#f1f5f9`, nhãn trục `#334155`, bật `ChartDataLabels` hiển thị trực tiếp `Số SV (Tỷ lệ %)` trên đầu thanh ngang để ảnh xuất PNG tự đọc được mà không cần rê chuột.
- **Zero-Fabrication:** Mọi số đếm, tỷ lệ `%` và trích dẫn SV phải trích xuất trực tiếp từ dữ liệu nguồn; tách bạch khóa học (Cohort Hygiene) và chuẩn danh xưng (`Giảng viên bộ môn`, `Trợ giảng`, `CVHT`, `Mentor`).
