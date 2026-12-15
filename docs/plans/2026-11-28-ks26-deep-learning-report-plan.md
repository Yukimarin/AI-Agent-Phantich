# KS26 Deep Learning & Prediction Report Implementation Plan

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Goal:** Xây dựng trọn bộ Báo cáo chuyên sâu, HTML Dashboard tương tác (có Drill-down Modal từng lớp xem SV nguy cơ trượt kèm phân loại & lý do) và Excel Đa Sheet cho khóa KS26 (10 lớp CNTT & QTKD tại HN & HCM, không tính SSK101) sử dụng 100% dữ liệu từ 27 tools của LMS MCP.

**Architecture:** Hệ thống gồm 3 tầng deterministic Python (0 token): (1) `fetch_ks26_mcp_360.py` gọi và hợp nhất dữ liệu từ các tool LMS MCP (`lms_class_transcript`, `lms_class_learning_results`, `lms_learning_resources`, `lms_leave_requests`, `lms_academic_warnings`, `lms_homework_events`, `lms_homework_completion_by_class`, `lms_timetable_sessions`) cùng dữ liệu warehouse `2026-W48`; (2) `predict_ks26_students.py` chạy mô phỏng công thức dự báo KS24/KS25 ở cấp độ từng sinh viên (Per-student micro-simulation cho cả môn có tiên quyết và không có tiên quyết, ở 2 mốc Đầu môn & Giữa môn) rồi tổng hợp lên cấp Lớp×Môn kèm danh sách SV nguy cơ trượt và lý do chi tiết; (3) `generate_ks26_deliverables.py` kết xuất báo cáo Markdown 3 phần chuyên sâu, HTML Dashboard Dark Glassmorphism có Modal Drill-down, và file Excel 7 sheets.

**Tech Stack:** Python 3.12 (`uv run python`), `pmo.connectors.lms` (JSON-RPC 2.0 MCP), `openpyxl`, Chart.js 4.4, Tailwind/Custom Glassmorphism CSS.

---

### Task 1: Thu thập Dữ liệu 360° KS26 từ LMS MCP (`fetch_ks26_mcp_360.py`)

**Files:**
- Create: `C:\Users\DELL\.gemini\antigravity\brain\839f8e5f-14aa-4b47-aa69-0a545e08fa81\scratch\fetch_ks26_mcp_360.py`
- Output Data: `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Markdown_Phan_Tich_Le/ks26_mcp_360_data.json`

**Step 1: Viết script thu thập toàn diện cho 10 lớp KS26**
- Đọc 10 lớp từ `config/registry_seed.json`.
- Với mỗi `classId` (10 lớp):
  - Gọi `lms_class_transcript` lấy điểm thi (`score`, `bonus`, `scoreWithBonus`, `pass`, `approved`, `status`).
  - Gọi `lms_class_learning_results` lấy chỉ số tổng hợp, `scores` (`regular`, `midterm`, `final`, `passRate`, `courses`), `risk`, `reasons`.
  - Gọi `lms_academic_warnings` lấy toàn bộ cảnh báo học vụ/log chăm sóc trên hệ thống.
  - Gọi `lms_homework_completion_by_class` lấy `summary` và `perStudent` (`avgAiScorePct`, `pendingGrade`, `submitted`, `completed`).
  - Gọi `lms_learning_resources`, `lms_leave_requests`, `lms_homework_events` theo các cửa sổ 30 ngày (`2026-09-01`..`2026-11-27`) với `classId` để lấy đủ tài nguyên sau buổi học, đơn phép, và lịch sử nộp/chấm bài của cả 10 lớp.
  - Gọi `lms_timetable_sessions` để lấy khung giờ học thực tế (Sáng/Chiều) của 10 lớp.

**Step 2: Chạy và kiểm tra dữ liệu đầu ra**
Run: `uv run python "C:\Users\DELL\.gemini\antigravity\brain\839f8e5f-14aa-4b47-aa69-0a545e08fa81\scratch\fetch_ks26_mcp_360.py"`
Expected: Tạo thành công `ks26_mcp_360_data.json` chứa đủ dữ liệu cho 10 lớp KS26.

---

### Task 2: Engine Dự báo Per-Student (Công thức KS24/KS25) & Phân tích Đối sánh Đa Góc Nhìn (`build_ks26_analytics_engine.py`)

**Files:**
- Create: `C:\Users\DELL\.gemini\antigravity\brain\839f8e5f-14aa-4b47-aa69-0a545e08fa81\scratch\build_ks26_analytics_engine.py`
- Output Data: `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Markdown_Phan_Tich_Le/ks26_full_analytics_payload.json`

**Step 1: Cài đặt mô hình dự báo Per-Student theo 2 trường hợp (Có môn tiên quyết & Không có môn tiên quyết)**
- Thiết lập chuỗi thứ tự môn học của từng khối:
  - Khối CNTT: `SKL01` / `IT108-K26` (Môn mở đầu, không tiên quyết) → `IT206-K26` (Tiên quyết: `IT108-K26`) → `IT216-K26` (Tiên quyết: `IT108-K26`, `IT206-K26`), song song `ENG105-K26` / `JPN105-K26`.
  - Khối QTKD: `SSK102`, `SSK103`, `MAN101` (Môn nền tảng kỳ đầu) → `SEL101` (Tiên quyết: `MAN101`, `SSK103`) → `DA101`, `MKT101`, `AI101`, `PRJ101`.
- Tính xác suất Pass ở cấp độ từng SV (`P_start` đầu môn & `P_mid` giữa môn) theo đúng công thức gốc `agents/core/agent_2_academic_pred/run.py`:
  - `discipline_curr = 0.40 * (100 - CC%) + 0.40 * BT% + 0.20 * (100 - min(100, EL_late * 10))`
  - `discipline_val = 0.40 * discipline_prev + 0.60 * discipline_curr`
  - `P_prereq`: Nếu có môn tiên quyết → lấy từ kết quả Pass/R-point môn tiên quyết (`78.0` nếu Pass, `25.0–58.0` nếu Rớt tùy kỷ luật hiện tại). Nếu không có môn tiên quyết → dựa vào kỷ luật đầu môn và kết quả kiểm tra/AI score gần nhất (`65.0` chuẩn hoặc hiệu chỉnh theo `avgAiScorePct`).
  - `P_hack`: Điểm kiểm tra giữa môn (`midterm`) hoặc điểm thực hành AI (`avgAiScorePct`) hoặc ước lượng `(0.50*BT + 0.30*(100-CC) + 0.20*P_prereq)*0.82`, nhân hệ số phạt đứt gãy thực hành (`0.20` nếu `BT < 60%`, `0.50` nếu `BT < 80%`).
  - `P_eligible`: kết hợp `0.60 * (P_learning / CDC) + 0.40 * (discipline_val / 100)`, áp dụng `Homework Cliff` `(BT/80)^2` khi `BT < 80%`, nhân `mult_env` của lớp, và kiểm tra chốt chặn cấm thi quy chế (`CC > 20%` hoặc `Nợ BT > 20%` hoặc `Trễ EL > 3`).
- Phân loại từng SV vào 4 nhóm (`RED_BAN`: Cấm thi quy chế, `ORANGE_DROPOUT`: Bỏ học / Vắng toàn bộ, `YELLOW_ACADEMIC`: Rủi ro học lực / Đứt gãy thực hành, `GREEN_SAFE`: An toàn) kèm chuỗi `reasons` giải thích tường minh từng chỉ số.

**Step 2: Tổng hợp 5 chiều kiểm toán GV/TG và 2 chiều hành vi SV cho Phần 2**
- Tính toán chỉ số đối sánh Lớp Tốt Nhất vs Lớp Yếu Nhất và bảng kiểm chứng toàn bộ 10 lớp cho:
  - Phía SV: Ý thức chuyên cần (đúng giờ, muộn, phép, không phép, vắng toàn bộ) & Ma trận giờ nộp bài × ca học.
  - Phía GV/TG: (1) Tỷ lệ AI chấm vs GV chấm, thời gian phản hồi chấm, tỷ lệ chấm gộp < 60s (rubber-stamping), bài chờ chấm `pendingGrade`; (2) Tỷ lệ buổi học có up tài nguyên `VIDEO`/`DOCUMENT` & tỷ lệ trễ > 24h; (3) Thống kê duyệt đơn phép; (4) Số lượng log cảnh báo học vụ `lms_academic_warnings` so với số SV vắng không phép; (5) Thời điểm phát sinh/giao BTVN.

---

### Task 3: Kết xuất Báo cáo Markdown, Interactive HTML Dashboard (có Modal Drill-down) & Excel Đa Sheet (`generate_ks26_deliverables.py`)

**Files:**
- Create: `C:\Users\DELL\.gemini\antigravity\brain\839f8e5f-14aa-4b47-aa69-0a545e08fa81\scratch\generate_ks26_deliverables.py`
- Modify:
  - `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Markdown_Phan_Tich_Le/Bao_Cao_Tinh_Trang_Hoc_Tap_KS26.md`
  - `output/02_Thong_Ke_Dot_Xuat_Theo_Task/HTML_Chuyen_De_Le/BC_Tinh_Trang_Hoc_Tap_KS26.html`
  - `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/Bao_Cao_Tinh_Trang_Hoc_Tap_KS26.xlsx`

**Step 1: Render Markdown Report (`Bao_Cao_Tinh_Trang_Hoc_Tap_KS26.md`)**
- Cấu trúc rõ 3 Phần lớn đúng theo thiết kế đã duyệt, có đầy đủ bảng số liệu 4 cụm Cơ sở × Khối, phân tích sâu đối sánh Lớp Tốt vs Yếu mở rộng 10 lớp (SV & 5 tiêu chí GV/TG), và bảng Dự báo vs Thực tế kèm phân tích nguyên nhân sai số & danh sách SV nguy cơ trượt có lý do phân loại.

**Step 2: Render Interactive HTML Dashboard (`BC_Tinh_Trang_Hoc_Tap_KS26.html`)**
- Thiết kế Dark Glassmorphism chuẩn `premium-dashboard-charts`.
- Các Tab điều hướng:
  1. `Phần 1: Tổng quan & ĐK Thi / Pass Môn` (Bộ lọc 4 cụm `HN-CNTT`, `HN-QTKD`, `HCM-CNTT`, `HCM-QTKD` + Biểu đồ & Bảng chi tiết từng lớp-môn).
  2. `Phần 2A: Phân tích Sinh viên (Lớp Tốt vs Yếu & 10 Lớp)` (Ý thức đi học, Biểu đồ khung giờ nộp bài 24h đối chiếu lịch học).
  3. `Phần 2B: Kiểm toán GV/TG (5 Tiêu chí)` (Chấm BTVN & Rubber-stamping, Up tài nguyên Record/Doc, Duyệt phép, Log cảnh báo học vụ, Giao BTVN).
  4. `Phần 3: Dự báo Pass Môn & Drill-down SV Nguy cơ` (Bảng tổng quát 41 lớp-môn so sánh Dự báo Đầu môn / Giữa môn vs Thực tế + **Khi click vào bất kỳ dòng Lớp-Môn nào sẽ bật Modal chi tiết danh sách SV của lớp-môn đó**, lọc theo nhóm Nguy cơ trượt kèm Badge phân loại và Lý do giải thích từng chỉ số).

**Step 3: Render Excel Đa Sheet (`Bao_Cao_Tinh_Trang_Hoc_Tap_KS26.xlsx`) & Đồng bộ Downloads**
- Gồm 7 sheets: `1_Tong_Quan_Lop_Mon`, `2A_Phan_Tich_SV_10Lop`, `2B_Kiem_Toan_GV_TG`, `3_Du_Bao_Lop_Mon`, `4_Chi_Tiet_SV_Nguy_Co`, `5_Tai_Nguyen_Buoi_Hoc`, `6_Bang_Diem_Transcript`.
- Copy cả 3 file sang `C:\Users\DELL\Downloads\`.
