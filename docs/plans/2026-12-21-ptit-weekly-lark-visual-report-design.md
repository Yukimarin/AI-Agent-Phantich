# Thiết kế Hệ thống Xuất Báo cáo Tuần Tự động Trực quan lên Nhóm Lark (Hệ Dài Hạn PTIT)

- **Ngày chốt:** 21/12/2026
- **Đối tượng đọc:** Ban Giám đốc / Lãnh đạo (đọc nhanh trong 30 giây trên điện thoại & máy tính)
- **Phương án đã chọn:** **Phương án A** — Sinh 2 ảnh Infographic chuẩn Slide (`matplotlib` + `Pillow`) → Upload trực tiếp lên Lark (`im/v1/images`) → Gắn vào 1 Thẻ Lark Executive Card gọn sạch (tối đa 3 gạch đầu dòng hành động + nút mở Dashboard).

## 1. Luồng dữ liệu (Single Source of Truth)
1. `pmo/exporters/build_ptit_dashboard_v2.py` tổng hợp dữ liệu sạch từ LMS + Excel + Dự báo v3.1 → ghi `data/processed/ptit_dashboard_v2_payload.json` và `output/01_rikkei_bi/01_He_Dai_Han_PTIT.html`.
2. `pmo/exporters/render_ptit_weekly_slides.py` đọc `ptit_dashboard_v2_payload.json` → sinh 2 ảnh PNG độ phân giải cao (`1440×820px`, nền sáng sạch `#F4F6F9`, chữ `Segoe UI` cỡ lớn đọc rõ trên điện thoại):
   - **`slide_1_overview.png` — Toàn cảnh Sức khỏe Hệ PTIT:** Dải 4 thẻ KPI lớn (`Toàn hệ` · `HN` · `HCM`) + Biểu đồ Giữ chân 4 khóa `KS23–KS26` (kèm đường mức tổng) + Biểu đồ Chỉ số môn hiện tại (HN vs HCM + đường mức tổng).
   - **`slide_2_risk_competency.png` — Điểm nóng Rủi ro & Năng lực:** Biểu đồ Top 6 lớp dự báo thấp (gắn rõ nhãn `CNTT` / `QTKD` & cơ sở) + Đường cong tỷ lệ qua môn `KS25-CNTT` (nổi bật điểm gãy Backend `Python → FastAPI`).
3. `pmo/exporters/export_ptit_weekly_report.py`:
   - Nhúng trực tiếp 2 ảnh Slide vào file Word `Bao_Cao_Tuan_He_Dai_Han_PTIT_<week>.docx`.
   - Khi chạy `--send-lark`: dùng `LARK_APP_ID` + `LARK_APP_SECRET` lấy `tenant_access_token` → upload 2 ảnh qua `POST /open-apis/im/v1/images` lấy `img_key` → bắn Thẻ Lark Executive Card vào `LARK_WEBHOOK_URL`.

## 2. Cấu hình bảo mật (.env & GitHub Secrets)
- `LARK_WEBHOOK_URL`: URL webhook nhóm nhận báo cáo.
- `LARK_APP_ID` & `LARK_APP_SECRET`: thông tin Lark Internal App (chỉ cần cấp quyền `im:resource` để upload ảnh lên thẻ).
