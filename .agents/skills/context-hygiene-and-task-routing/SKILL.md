---
name: context-hygiene-and-task-routing
description: Use whenever a session mixes ad-hoc statistics/exports with recurring analytics, switches between business domains (PTIT/Short-term reports, HR/KPI/Salary, Jaxtina, Gambaru, Finance), or modifies any academic forecast/KPI formula — prevents context drift, forgotten calibrated formulas, and output file bloat.
---

# Context Hygiene & Ad-hoc Task Routing (Phòng QLĐT Rikkei Education)

## Khi nào kích hoạt Skill này
Bắt buộc kích hoạt ngay khi:
1. Người dùng đưa ra yêu cầu thống kê/xuất file đột xuất trong phiên đang làm báo cáo định kỳ.
2. Yêu cầu chuyển từ **mảng nghiệp vụ này sang mảng nghiệp vụ khác** trong cùng một cuộc trò chuyện.
3. Sắp viết hoặc sửa **bất kỳ công thức tính toán nào** (dự báo qua môn, cảnh báo sớm, KPI phòng, cơ cấu lương, chỉ số LMS).

---

## 1. Phân làn 05 Mảng Nghiệp vụ Độc lập (Domain Switch Guard)

| Làn | Phạm vi nghiệp vụ | Nguồn chân lý (Single Source of Truth) | Thư mục đầu ra cho phép |
|---|---|---|---|
| **Làn 1 · Báo cáo Định kỳ** | Chỉ số ngày/tuần PTIT & Hệ Ngắn hạn, Cổng `00 / 01 / 02` | `docs/STATUS.md`, `pmo/metrics/`, `data/processed/daily_metrics_history.json` | `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/` |
| **Làn 2 · Tra cứu Lẻ** | Tra 1 SV, 1 lớp, 1 GV bộ môn, xuất hồ sơ Excel SV | `uv run python -m pmo lookup "<tên/mã>" [--excel]` | Không tạo script mới; xuất vào `02_Thong_Ke_Dot_Xuat_Theo_Task/` |
| **Làn 3 · Đối tác & Lịch đặc thù** | Xếp lớp/TKB Jaxtina, lịch định hướng BGĐ | `data/processed/jaxtina_lms_audit.json`, `docs/domain/quan_ly_ngoai_ngu_jaxtina.md` | `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/01_Tieng_Anh_Jaxtina/` |
| **Làn 4 · Nhân sự, KPI & Lương** | KPI phòng QLĐT, cơ cấu lương HR, định mức Worklane | `docs/domain/kpi_master_qldt.md`, `pmo/exporters/export_ops_kpi_hr_form.py` | `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/` |
| **Làn 5 · Tư vấn & Tài chính** | Mô hình Gambaru, Công nợ, Thu phí, Đình chỉ học phí | Cách ly tuyệt đối với Làn 1–4 | Thư mục chuyên đề riêng |

### Quy tắc Chuyển làn
- Nếu phát hiện yêu cầu mới **khác Làn** với lượt trước trong cùng phiên → **báo ngắn gọn 1 câu** ở đầu hoặc cuối phản hồi: *"Lưu ý: Đầu việc này thuộc [Làn X], khác mảng [Làn Y] trước đó — anh có thể gõ `/compact` hoặc mở phiên mới sau khi xong để tránh trượt ngữ cảnh."*
- **Tuyệt đối không trộn** Học vụ (Làn 1) với Tài chính/Kế toán (Làn 5) hoặc Nhân sự/Lương (Làn 4).

---

## 2. Chống Quên Quy chuẩn & Công thức Đã chốt (Anti-Drift Gate)

**CẤM tuyệt đối tự bịa công thức mới khi trong dự án đã có công thức hiệu chuẩn.**

Trước khi viết hoặc sửa bất kỳ công thức nào (dự báo qua môn, cảnh báo 3 tầng, KPI, lương, chỉ số CC/BT/EL):
1. **Đọc 15 dòng đầu `docs/DECISIONS.md`** (mất < 1 giây, ≤ 500 token) để kiểm tra quy chuẩn mới nhất đã chốt.
2. **Kiểm tra module gốc đang giữ công thức:**
   - Chỉ số LMS (`CC/BT/EL`): `pmo/metrics/lms_fe.py`
   - Dự báo qua môn & Cảnh báo sớm PTIT: `pmo/metrics/ptit_risk.py` (mô hình v2 đã backtest MAE ~6,5%) + `data/inputs/course_metadata.json`
   - KPI & Lương phòng QLĐT (chuẩn Form HR): `pmo/exporters/export_ops_kpi_hr_form.py`
3. Nếu cần thay đổi công thức đã chốt → **bắt buộc kiểm chứng (backtest/đối soát số liệu thật)** trước khi cập nhật, và ghi khóa **đúng 1 dòng** lên đầu `docs/DECISIONS.md`.

---

## 3. Quy tắc Chống Rác File & Script (Zero-Bloat Export Rule)

1. **Cách ly vật lý:** Mọi thống kê/Excel đột xuất chỉ ghi vào `output/02_Thong_Ke_Dot_Xuat_Theo_Task/`. CẤM ghi file tạm hoặc file đột xuất vào `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/` hay thư mục gốc.
2. **Nguyên tắc Thay thế — Không chồng nháp (Replace-Not-Pile):**
   - Khi một đầu việc tạo ra phiên bản mới chính thức thay thế bản nháp cũ (ví dụ bản Excel chuẩn Form HR thay thế bản nháp trước khi họp HR), **di chuyển ngay bản nháp cũ và script cũ** vào `legacy/one_off_pmo/archive_YYYY_MM/` ngay trong cùng lượt làm việc.
   - Không giữ đồng thời 2 file Excel cùng nghiệp vụ (`_v1`, `_v2`, `_old`) trong thư mục `output/02_Thong_Ke_Dot_Xuat_Theo_Task/`.
3. **Không viết script mới cho tra cứu lẻ:** Dùng ngay `uv run python -m pmo lookup "<tên/mã>" [--excel]`.

---

## 4. Khóa Cuối Phiên (End-of-Session Lock)
Sau khi hoàn tất 1 mốc công việc quan trọng:
- Cập nhật `docs/STATUS.md` giữ gọn **≤ 25 dòng**.
- Ghi **đúng 1 dòng** vào đầu `docs/DECISIONS.md` cho mỗi quy chuẩn/công thức/cơ cấu mới được phê duyệt.

## Anti-Patterns cần tránh (Bài học thực tế đã xảy ra)
- ❌ Tự viết công thức ước lượng đơn giản cho Tab 04 mà không kiểm tra `docs/DECISIONS.md` và mô hình hiệu chuẩn có sẵn.
- ❌ Để tồn song song file Excel nháp cũ và file chính thức sau khi chốt với HR.
- ❌ Trộn 4–5 mảng nghiệp vụ khác nhau trong 1 phiên kéo dài nhiều ngày mà không nhắc `/compact` hoặc tách phiên.
