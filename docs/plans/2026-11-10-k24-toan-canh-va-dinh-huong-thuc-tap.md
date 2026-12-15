# Kế Hoạch Triển Khai: Báo Cáo Toàn Cảnh Học Vụ Khóa K24 & Định Hướng Thực Tập

> **For Antigravity:** REQUIRED WORKFLOW: Use `executing-plans` and `single-flow-task-execution` to execute this plan task-by-task.

**Goal:** Xây dựng trọn bộ hệ thống báo cáo toàn cảnh K24 từ ngày nhập học đến kỳ thực tập cuối cùng: phân tích phễu rơi rụng qua các kỳ, phân loại năng lực (FE, BE, Fullstack, Ngoại ngữ), định hướng dựa trên dữ liệu cho nhóm sinh viên yếu nền tảng code (Tester, Comtor/BA, IT Support, Học lại K25), kèm Dashboard HTML có nút Xuất Excel và file Excel vật lý hoàn chỉnh.

**Architecture:** Sử dụng Python kết nối MySQL port 3307 trích xuất dữ liệu lịch sử học tập K24, kết hợp dữ liệu thi ĐGNL Đợt 1 và hồ sơ nợ môn. Xây dựng pipeline xử lý dữ liệu chuẩn hóa, xuất file Excel đa sheet bằng `openpyxl`, sinh Dashboard HTML độc lập (responsive, tích hợp biểu đồ Chart.js và thư viện `xlsx.full.min.js` để xuất Excel trực tiếp), và tạo Báo cáo điều hành Markdown.

**Tech Stack:** Python 3.14 (`mysql-connector-python`, `openpyxl`), HTML5/CSS3 (Tailwind CSS CDN, Chart.js), Vanilla JS (`xlsx.full.min.js`).

---

### Task 1: Trích Xuất & Xử Lý Dữ Liệu Lịch Sử K24 (Phễu Học Vụ & Tình Trạng Thực Học)

**Files:**
- Create: `pmo/modules/k24_extractor.py`
- Test: `tests/test_k24_extractor.py`

**Mô tả:**
- Truy vấn toàn bộ sinh viên K24 từ MySQL `qldt_el` (bao gồm các lớp `HN-KS24-CNTT1..6`, `HCM-KS24-CNTT1..3`, các lớp nợ môn/chuyển khóa `[HCM-K24] LỚP ĐÌNH CHỈ...`, `K24 quay lại học K25`).
- Phân tích phễu rơi rụng qua từng học kỳ: Kỳ I ➜ Kỳ II ➜ Kỳ III ➜ Kỳ IV ➜ Hiện tại.
- Thống kê phân luồng: Số sinh viên đang học đúng tiến độ K24, số sinh viên đã chuyển/trôi xuống các khóa dưới (K25, K26), số sinh viên bảo lưu/đình chỉ.

**Test:**
- `uv run pytest tests/test_k24_extractor.py` kiểm tra tổng số sinh viên K24 khớp với cơ sở dữ liệu và không trùng lặp mã sinh viên.

---

### Task 2: Xây Dựng Thuật Toán Đánh Giá Năng Lực & Khung Định Hướng Nghề Nghiệp

**Files:**
- Create: `pmo/modules/k24_competency.py`
- Test: `tests/test_k24_competency.py`

**Mô tả:**
- Căn cứ vào điểm chi tiết các môn chuyên ngành và kết quả thi ĐGNL Đợt 1:
  * Điểm FE: Trung bình các môn Web cơ bản & nâng cao (`IT103A`, `IT103B`, `IT202`).
  * Điểm BE: Trung bình các môn CSDL (`IT201`), Python/FastAPI (`IT205`, `IT-215`), C/C++, Java.
  * Điểm Fullstack: Điểm Đồ án/Capstone Project $\ge 60$ và đạt cả FE + BE $\ge 65$.
  * Ngoại ngữ: Chuẩn Tiếng Anh TOEIC (`ENG105/205/305`) và Tiếng Nhật (`JPN-KS24`).
- **Thuật toán định hướng thay thế cho nhóm yếu cả FE & BE**:
  * Định hướng **Kiểm thử phần mềm (Tester/QA)** nếu điểm Agile/Scrum (`IT-206`) khá, chuyên cần tốt.
  * Định hướng **Cầu nối IT / Junior BA (IT Comtor / BA)** nếu có tiếng Nhật tương đương N4/N3 hoặc tiếng Anh TOEIC $\ge 500$.
  * Định hướng **Hỗ trợ Kỹ thuật & Triển khai (IT Support / Helpdesk)** nếu điểm Mạng, Hệ điều hành, DevOps cơ bản (`IT-209`) ổn định.
  * Định hướng **Giữ lại đào tạo lại nền tảng (Học cùng K25)** nếu nợ quá nhiều môn cơ sở cốt lõi.

**Test:**
- `uv run pytest tests/test_k24_competency.py` kiểm tra logic phân loại không gán nhầm sinh viên và phủ kín 100% sinh viên K24.

---

### Task 3: Xuất Bản File Excel Chi Tiết Đa Sheet

**Files:**
- Create: `pmo/modules/k24_excel_builder.py`
- Output: `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/Bao_Cao_Nang_Luc_Va_Thuc_Tap_K24.xlsx`

**Mô tả:**
- Xây dựng file Excel hoàn chỉnh gồm 4 sheet:
  * `01_Tong_Quan_Va_Phan_Luong`: Bảng tổng kết số liệu phễu rơi rụng qua từng kỳ và tỷ lệ hoàn thành chương trình.
  * `02_Danh_Sach_Chi_Tiet_Sinh_Vien`: Danh sách toàn bộ sinh viên K24 (Mã SV, Họ tên, Lớp gốc, Trạng thái hiện tại, Số môn nợ, Điểm FE, Điểm BE, Điểm Đồ án, Ngoại ngữ, Xếp loại năng lực & Định hướng).
  * `03_Nhom_San_Sang_Thuc_Tap`: Danh sách sinh viên đạt chuẩn Dev (FE, BE, Fullstack) sẵn sàng đi thực tập.
  * `04_Nhom_Dinh_Huong_Khac_Va_Hoc_Lai`: Danh sách các bạn chuyển hướng Tester, Comtor/BA, IT Support hoặc giữ lại học bù.

---

### Task 4: Xây Dựng Dashboard HTML Quản Trị Tương Tác

**Files:**
- Create: `pmo/modules/k24_dashboard_builder.py`
- Output: `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/09_Bao_Cao_Toan_Canh_Hoc_Vu_Va_Nang_Luc_K24.html`

**Mô tả:**
- Giao diện Dashboard quản trị hiện đại, chuyên nghiệp, responsive.
- Thẻ chỉ số tổng quan (KPI Cards): Sĩ số nhập học, Số lượng thực học, Tỷ lệ hao hụt, Số SV sẵn sàng thực tập Dev, Số SV chuyển hướng Tester/Comtor/Support, Số SV cần giữ lại học bù.
- Biểu đồ trực quan: Phễu rơi rụng sinh viên qua các kỳ (Funnel/Bar Chart), Biểu đồ tròn cơ cấu năng lực (Fullstack vs FE vs BE vs Chuyển hướng).
- Bảng dữ liệu tương tác: Phân trang, ô tìm kiếm nhanh, bộ lọc đa điều kiện.
- **Tính năng Xuất Excel (Export to Excel)**: Nút bấm màu xanh lá tích hợp sẵn JavaScript xuất file `.xlsx` chuẩn UTF-8 trực tiếp từ trình duyệt theo đúng dữ liệu người dùng đang lọc.

---

### Task 5: Soạn Thảo Báo Cáo Điều Hành Đào Tạo (Markdown)

**Files:**
- Output: `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Markdown_Phan_Tich_Le/2026-11-10_Bao_Cao_Toan_Canh_K24_Va_Ke_Hoach_Thuc_Tap.md`

**Mô tả:**
- Báo cáo phân tích chuyên sâu bằng ngôn ngữ quản lý đào tạo thực tế (100% không AI hóa):
  * Đánh giá chi tiết nguyên nhân rơi rụng qua từng kỳ học.
  * Bức tranh năng lực thực tế của KS24 và điểm nghẽn phỏng vấn tuyển dụng.
  * Đề xuất kế hoạch tổ chức lớp bổ sung kỹ năng (Bootcamp 2-4 tuần) trước khi bàn giao cho doanh nghiệp.
  * Kế hoạch đối soát rủi ro học vụ kép giữa Rikkei và trường PTIT.

---

### Task 6: Kiểm Thử, Đối Soát Toàn Diện & Báo Cáo Kết Quả

**Files:**
- Modify: `docs/STATUS.md`
- Modify: `docs/DECISIONS.md`

**Mô tả:**
- Chạy toàn bộ pipeline kiểm thử.
- Mở và kiểm tra giao diện Dashboard HTML trên trình duyệt (thử nghiệm tính năng lọc và nút xuất Excel).
- Cập nhật nhật ký dự án vào `docs/STATUS.md` và `docs/DECISIONS.md`.

