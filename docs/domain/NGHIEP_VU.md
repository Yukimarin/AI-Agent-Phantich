# BẢN ĐỒ NGHIỆP VỤ ĐÀO TẠO & KIỂM TOÁN (PTIT x Rikkei)

> Cập nhật: 17/11/2026. File này là nguồn duy nhất định vị ngữ cảnh nghiệp vụ toàn viện (≤ 150 dòng).

---

## 1. Ma Trận Khóa Học & Môn Đang Học Thực Tế

| Khóa | Quy mô | Môn đang học | Môn đã xong | Giảng viên / Trợ giảng | Nguồn dữ liệu |
|---|---|---|---|---|---|
| **KS24 (Năm 3)** | 5 lớp · 181 SV | **IT214 DevOps & CI/CD** | Microservices, JavaWeb | Bùi Thanh Hải, Hồ Xuân Hùng, Minh Đạo | Excel `KS24_DevOps` |
| **KS25 CNTT (Năm 2)** | 8 lớp (5 HN, 3 HCM) | **PTTKHT** (HN) · **Agile** (HCM) | FastAPI (xong) | Quảng An, Tuấn Bình, Đức Minh, Quốc Tuấn | Excel `KS25_Phantichthietkehethong`, `KS25_Agile` |
| **KS25 QTKD (Năm 2)** | 2 lớp · 86 SV | **Ứng dụng AI Agent** | MAN107, Môn BI | Thầy Lê Thành Ngọc · TG: Như Quỳnh | Excel `KS25_QTKD_AI_Agent` |
| **KS26 (Tân SV)** | 10 lớp · 396 SV | **SEL101** (QTKD) · **IT206** (CNTT) · **SSK101** (toàn khóa) · **Ngoại ngữ** | IT108 (Thi 11/11) | Hậu, Trang, Oanh, Mi (QTKD) · Tuấn, Hùng, Hai, Sang (CNTT) | LMS API (Data Hub `2026-Wxx`) |

---

## 2. Tiêu Chí Chỉ Số & Ngưỡng Đánh Giá Chuẩn Viện

| Chỉ số | Cách tính chuẩn | Ngưỡng Chuẩn mực (🟢) | Ngưỡng Đôn đốc (🟡) | Ngưỡng Báo động (🚨) |
|---|---|---|---|---|
| **Chuyên cần vắng (CC)** | Số buổi nghỉ / Tổng số buổi đã học | $\le 10.0\%$ | $10.1\% - 20.0\%$ | $> 20.0\%$ (hoặc vắng $\ge 2$ buổi) |
| **Nợ Bài tập (BT)** | Số SV nợ bài / Sĩ số lớp | $\le 5.0\%$ | $5.1\% - 15.0\%$ | $> 15.0\%$ |
| **Chậm Elearning (EL)** | Số SV trễ bài lý thuyết / Sĩ số lớp | $\le 10.0\%$ | $10.1\% - 20.0\%$ | $> 20.0\%$ |

*Nguyên tắc xếp loại lớp*: Đạt 🟢 Chuẩn mực khi cả 3 chỉ số đều xanh; Dính 🚨 Báo động khi có ít nhất 1 chỉ số đỏ.

---

## 3. Phân Định Rõ Ràng Vai Trò Nhân Sự (Chống Nhầm Lẫn)

- **`subject_lecturer` (Giảng viên bộ môn)**: Phụ trách chuyên môn buổi học, điểm danh đầu giờ trên hệ thống, chấm bài tập. Lấy duy nhất từ `config/registry_seed.json` theo cặp `[className, courseCode]`.
- **`class_advisor` (Cố vấn học tập - CVHT)**: Quản lý nề nếp chung của lớp, liên hệ phụ huynh khi sinh viên vắng $\ge 2$ buổi hoặc có nguy cơ cấm thi.
- **`teaching_assistant` (Trợ giảng - TG)**: Mở ca phụ đạo, đôn đốc nộp BTVN và hoàn thành bài tập Elearning trước giờ vào lớp.
- **`finance_officer` (Kế toán / Thu học phí)**: Phụ trách công nợ, thu tiền học phí/tín chỉ. *Tuyệt đối cách ly không xử lý chung luồng với Đào tạo*.
- **Trưởng ban QLĐT (`bachnx@rikkeiacademy.com`)**: Miễn trừ 100% khỏi các thuật toán kiểm toán chấm công/giờ tác nghiệp Worklane.

---

## 4. Quy Chuẩn Nhận Định Đào Tạo (Chuẩn 4 Phần)

Mọi nhận định gửi Giám đốc hoặc đưa vào báo cáo bắt buộc phải đủ 4 yếu tố:
1. **Số liệu cụ thể**: Nêu rõ tỷ lệ % kèm số lượng sinh viên tuyệt đối và thời điểm lấy dữ liệu (`dataAt`).
2. **Đối chiếu tiến độ**: So sánh với buổi trước hoặc tuần trước ($\Delta$ tăng/giảm).
3. **Nguyên nhân xác thực**: Chỉ rõ lý do thực tế (lệch danh sách, dồn nợ cuối kỳ, sinh viên bỏ học...).
4. **Hành động & Phụ trách**: Nêu rõ việc cần làm, người phụ trách (GV hay CVHT) và hạn chót hoàn thành.
*Cấm tuyệt đối*: Dùng tính từ cảm tính chung chung ("vượt bậc", "ấn tượng", "hoàn hảo") mà không có số liệu chứng minh.

---

## 5. Quy Trình Vận Hành & Lệnh Chuẩn

- **Báo cáo định kỳ / Cập nhật số liệu**: `uv run python -m pmo pipeline --fast`
- **Chỉ lấy dữ liệu & kiểm tra cổng**: `uv run python -m pmo run --refresh`
- **Kiểm định chất lượng**: `uv run python -m pmo verify`
- **Thư mục báo cáo sử dụng thường xuyên**: `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/`
