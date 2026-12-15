# Thiết Kế Báo Cáo Chuyên Sâu Tình Trạng Học Tập & Dự Báo KS26 (100% LMS MCP)

> **Ngày thiết kế:** 28/11/2026  
> **Phạm vi:** 10 lớp KS26 (6 lớp CNTT + 4 lớp QTKD tại Hà Nội & TP.HCM), không tính môn `SSK101` (Kỹ năng học tập chủ động).  
> **Nguồn dữ liệu:** 100% qua hệ thống LMS MCP API (27 tools).

---

## 1. Mục tiêu & Kiến trúc Tổng thể

Báo cáo được thiết kế theo phương án **Đối sánh Cực trị (Lớp Tốt vs Yếu) kết hợp Kiểm chứng diện rộng trên 10 lớp** và **Mô phỏng Dự báo 2 tầng (Tổng quát Lớp × Môn → Drill-down Modal Cá nhân SV rủi ro)**.

### Đầu ra (Deliverables):
1. **Báo cáo Phân tích Chuyên sâu (Markdown):** `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Markdown_Phan_Tich_Le/Bao_Cao_Tinh_Trang_Hoc_Tap_KS26.md`
2. **Interactive SaaS HTML Dashboard (Dark Glassmorphism):** `output/02_Thong_Ke_Dot_Xuat_Theo_Task/HTML_Chuyen_De_Le/BC_Tinh_Trang_Hoc_Tap_KS26.html`
3. **Sổ cái Dữ liệu Đa Sheet (Excel):** `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/Bao_Cao_Tinh_Trang_Hoc_Tap_KS26.xlsx`
4. **Bản sao tại Downloads:** Tự động đồng bộ cả 3 file sang `C:\Users\DELL\Downloads\`.

---

## 2. Thiết kế Chi tiết 3 Phần Trọng Tâm

### PHẦN 1: Tổng quan & Thống kê từng lớp theo Khối và Cơ sở (Đủ ĐK thi & Tỷ lệ Pass môn)
- **Phân tách 4 cụm rõ ràng:** `HN — CNTT` (4 lớp), `HN — QTKD` (3 lớp), `HCM — CNTT` (2 lớp), `HCM — QTKD` (1 lớp).
- **Nguồn dữ liệu MCP:** Kết hợp `lms_course_class_statistics` (chỉ số CC%, BT%, EL%, R-Point, Đủ ĐK thi), `lms_class_transcript` & `lms_class_learning_results` (Điểm thi `scoreWithBonus`, `pass`, `approved`, `midterm`, `final`, `passRate`).
- **Hiển thị:**
  - Với mọi lớp-môn: Sĩ số, Số buổi, `% Vắng CC`, `% Hoàn thành BT`, `% Hoàn thành EL`, **Số lượng & Tỷ lệ Đủ ĐK Thi (`examEligible`)**.
  - **Với môn đã có điểm thi (`lms_class_transcript` / `scores`):** Hiển thị thêm cột **Điểm TB**, **Số SV Đậu / Tổng SV có điểm**, **Tỷ lệ Pass thực tế (%)**, và **Chênh lệch giữa Đủ ĐK thi vs Pass thực tế** (để nhận diện trường hợp đủ điều kiện đi thi nhưng rớt điểm thi cuối kỳ).

### PHẦN 2: So sánh Lớp Tốt nhất vs Yếu nhất & Phân tích Đa góc nhìn (Kiểm chứng diện rộng 10 lớp)
- **Cấu trúc đối sánh:** Đặt cạnh nhau cặp cực trị của từng khối (VD CNTT: `HN-KS26-CNTT3` [100% ĐK thi] vs `HN-KS26-CNTT4` [62.1%] & `HCM-KS26-CNTT1` [55.6%]; QTKD: `HCM-K26-QTKD1` [100%] & `HN-K26-QTKD2` [95%+] vs `HN-K26-QTKD3` [78.6%]), đồng thời **mở rộng bảng kiểm chứng ra toàn bộ 10 lớp** để chứng minh các đặc điểm dẫn đến thành công hay thất bại có tính quy luật hệ thống hay không.
- **Góc nhìn 2A — Phía Sinh viên:**
  1. *Ý thức đi học qua từng môn (`lms_attendance_by_class`, `lms_attendance_by_student`, `lms_course_class_statistics`):* Phân tích tỷ lệ đi học đúng giờ, đi muộn (`late`), vắng có phép (`absentExcused`), vắng không phép (`absentUnexcused`), số SV vắng toàn bộ buổi, và độ sụt giảm chuyên cần từ môn đầu sang môn sau.
  2. *Khung giờ nộp BTVN × Lịch học thực tế (`lms_homework_events` × `lms_timetable_sessions`):* Đối chiếu giờ ca học kết thúc (ca sáng/chiều 3 tiếng: 2h lý thuyết + 1h thực hành tại lớp) với timestamp nộp bài thực tế (`SUBMITTED`/`RESUBMITTED`). Làm rõ: Tại sao có 1 tiếng cuối ca nhưng tỷ lệ nộp ngay tại lớp thấp, bao nhiêu % dồn vào 21h–02h đêm, và tương quan trực tiếp giữa thói quen nộp bài khuya với tỷ lệ vắng/đi muộn ca sáng hôm sau.
- **Góc nhìn 2B — Phía Giảng viên / Trợ giảng (5 tiêu chí kiểm toán từ MCP):**
  1. *Chất lượng chấm BTVN (`lms_homework_events` & `lms_homework_completion_by_class`):* Tỷ lệ AI chấm vs GV/TG chấm tay (`by: staffId`); tốc độ chấm (turnaround time); phát hiện hiện tượng **"chấm gộp / đổi trạng thái hàng loạt" (Rubber-stamping)** (khoảng cách giữa 2 bài chấm liên tiếp < 30–60 giây) đặc biệt ở các nhóm/lớp yếu thay vì chấm kỹ; số lượng bài `pendingGrade` tồn đọng.
  2. *Upload tài nguyên sau buổi học (`lms_learning_resources`):* Quét toàn bộ buổi học thực tế của 10 lớp để thống kê tỷ lệ buổi có đủ `VIDEO` (record Lark) + `DOCUMENT`, tỷ lệ buổi trống (`resources: []`), và độ trễ `uploadedAt` so với giờ kết thúc ca học (chuẩn ≤ 24h).
  3. *Tình hình duyệt đơn phép (`lms_leave_requests`):* Thống kê tổng đơn xin nghỉ của 10 lớp (`APPROVED`, `REJECTED`, `PENDING`), thời gian phản hồi duyệt đơn (`firstReviewedAt - createdAt`), hoặc chỉ rõ nghịch lý nếu SV vắng nhiều nhưng hệ thống ghi nhận 0 đơn.
  4. *Log chăm sóc & Cảnh báo học vụ SV nghỉ không phép (`lms_academic_warnings` & `lms_class_learning_results`):* Kiểm tra các SV vắng không phép cao / nguy cơ trượt đã được hệ thống/GV/CVHT tạo cảnh báo học vụ (`level 1 -> 4`, `triggeredBy`) và phân loại `needIntervention` trên LMS chưa, hay bị bỏ trống log.
  5. *Thời điểm giao/khởi tạo BTVN (`lms_get_course_outline` & `lms_homework_events`):* Kiểm tra cấu trúc bài tập gắn ở cấp buổi và mốc sự kiện đầu tiên phát sinh sau ca học để đánh giá việc mở/giao bài tập có kịp thời ngay trong ca học cho SV làm luôn không.

### PHẦN 3: Dự báo Tỷ lệ Pass môn (Công thức KS24/KS25) — Từ Tổng quát Lớp×Môn đến Drill-down SV Nguy cơ
- **Cơ chế áp dụng công thức KS24/KS25 cho từng SV của KS26 (2 trường hợp):**
  - *Trường hợp 1 (Môn có môn tiên quyết — VD: `IT206-K26`, `SEL101`, `MAN101`...):* Tính từ **Kỷ luật tích lũy** (`40% R-Point/Kỷ luật môn trước + 60% Kỷ luật hiện tại [CC 40% + BT 40% + EL 20%]`) + **Kết quả môn tiên quyết (`P_prereq`)** + **Điểm đánh giá giữa môn / năng lực thực hành (`midterm` / `avgAiScorePct` -> `P_hack`)** chia cho **Hệ số độ khó (`CDC`)** và nhân **Hệ số phạt môi trường lớp (`mult_env`)**.
  - *Trường hợp 2 (Môn đầu tiên không có môn tiên quyết — VD: `IT108-K26`, `SSK102`, `SSK103`):* Tính từ **Kỷ luật sinh viên từ đầu môn**, **Kết quả bài kiểm tra/thi gần nhất hoặc điểm AI thực hành (`avgAiScorePct`)** và cập nhật ở mốc **Giữa môn** khi có điểm đánh giá.
- **Hiển thị 2 tầng (Macro -> Micro Drill-down):**
  1. **Tầng Tổng quát (Bảng & Biểu đồ cấp Lớp × Môn):** Mỗi lớp ở từng môn có: `Dự báo Đầu môn (%)` → `Dự báo Giữa môn (%)` → `Tỷ lệ Đủ ĐK thi / Pass Thực tế (%)` → `Độ lệch Sai số (Delta %)` → `Nguyên nhân sai số của lớp` (Do SV bỏ học/vắng toàn bộ đột ngột, do "Homework Cliff" nợ BT > 20% nửa cuối môn, hay do rớt điểm thi cuối kỳ).
  2. **Tầng Chi tiết khi Click vào từng Lớp-Môn trên Dashboard (Interactive Drill-down Modal / Drawer):**
     - Hiển thị danh sách toàn bộ **Sinh viên nguy cơ trượt** của lớp-môn đó.
     - **Phân loại rõ ràng từng SV** thành 4 nhóm nhãn:
       * 🔴 `CẤM THI QUY CHẾ` (Vi phạm ngưỡng cứng: Vắng CC > 20% hoặc Nợ BT > 20% hoặc Trễ EL > 3 bài).
       * 🟠 `BỎ HỌC / VẮNG TOÀN BỘ` (Vắng 100% số buổi hoặc dừng nộp bài liên tiếp không phép).
       * 🟡 `RỦI RO HỌC LỰC / ĐỨT GÃY THỰC HÀNH` (Đủ chuyên cần nhưng BT < 80% dẫn đến hiệu ứng Homework Cliff hoặc điểm AI/Midterm thấp < 50, nguy cơ rớt thi cuối kỳ).
       * 🟢 `AN TOÀN / ĐẠT CHUẨN` (Xác suất Pass ≥ 70% và không vi phạm quy chế).
     - **Cột Lý do chi tiết (Explainable Reason):** Ghi rõ từng con số dẫn đến phân loại của SV đó (VD: *"Xác suất Pass: 28.4% — Phân loại: Cấm thi quy chế & Đứt gãy thực hành vì Vắng CC 27.3% (>20%), Nợ BTVN 43.7% (>20%), Điểm AI TB 42/100; Môn trước SSK102 cũng trượt"*).
