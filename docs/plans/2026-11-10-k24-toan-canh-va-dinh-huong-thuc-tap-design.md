# Thiết Kế: Báo Cáo Toàn Cảnh Học Vụ Khóa K24 & Kế Hoạch Định Hướng Thực Tập

- **Mã kế hoạch:** `2026-11-10-k24-toan-canh-va-dinh-huong-thuc-tap-design`
- **Ngày phê duyệt:** 10/11/2026
- **Đối tượng:** Toàn bộ học viên Khóa KS24 (Hà Nội & TP. Hồ Chí Minh)
- **Mục tiêu:** Cung cấp số liệu toàn cảnh từ khi nhập học đến kỳ thực tập cuối cùng, phân loại năng lực công nghệ (FE, BE, Fullstack), định hướng nghề nghiệp cho nhóm sinh viên yếu nền tảng code, và lập danh sách chi tiết phục vụ điều phối thực tập doanh nghiệp.
- **Nguyên tắc văn phong:** 100% ngôn ngữ nghiệp vụ quản lý đào tạo, không sử dụng từ ngữ sáo rỗng hoặc AI hóa.

---

## 1. Cấu Trúc Nội Dung Báo Cáo

### Phần 1: Phễu Sinh Tồn Học Vụ & Tỷ Lệ Hao Hụt Qua Các Kỳ
- **Sĩ số nhập học ban đầu**: Tổng số sinh viên K24 khi khai giảng tại Hà Nội và TP.HCM.
- **Biến động qua từng học kỳ (Kỳ I ➜ Kỳ II ➜ Kỳ III ➜ Kỳ IV ➜ Kỳ Thực tập)**:
  - Số lượng sinh viên duy trì đúng tiến độ.
  - Số lượng sinh viên bảo lưu (nguyên nhân, thời hạn bảo lưu).
  - Số lượng sinh viên đình chỉ học tập / bỏ học.
  - Số lượng sinh viên bị trôi xuống các khóa sau (học lại cùng K25/K26).
- **Trực quan hóa**: Biểu đồ phễu (Funnel) và biểu đồ dòng chảy (Sankey).

### Phần 2: Hiện Trạng Phân Luồng Sinh Viên Thực Học Hiện Tại
- **Tổng số sinh viên còn học thực tế**.
- **Phân luồng 2 nhóm**:
  - Nhóm 1: Đang học đúng tiến độ cùng khóa K24 chuẩn bị đi thực tập.
  - Nhóm 2: Đã trôi xuống học cùng các lớp K25/K26 (được quản lý theo các mã lớp học lại/chuyển khóa).

### Phần 3: Đánh Giá Năng Lực Chuyên Môn & Độ Sẵn Sàng (Tech Stack Readiness)
Định lượng dựa trên dữ liệu điểm học tập các môn chuyên sâu và kỳ thi Đánh giá năng lực (ĐGNL) Đợt 1:
1. **Frontend (FE)**: Điểm Web, HTML/CSS, Javascript, React/Vue (`IT103A`, `IT103B`, `IT202`) $\ge 65/100$.
2. **Backend (BE)**: Điểm CSDL, Python/FastAPI, C/C++, Java/Spring Boot (`IT201`, `IT205`, `IT-215`) $\ge 65/100$.
3. **Fullstack**: Đạt đồng thời chuẩn FE + BE và có điểm Sản phẩm Dự án/Capstone $\ge 60/100$.
4. **Ngoại ngữ**: Điểm số và mức độ đạt chuẩn 3 học phần TOEIC (`ENG105`, `ENG205`, `ENG305`) hoặc Tiếng Nhật (`JPN-KS24`).

### Phần 4: Khung Định Hướng Nghề Nghiệp Dựa Trên Dữ Liệu Cho Nhóm Yếu Code (FE & BE đều dưới chuẩn)
Không ép sinh viên yếu lập trình ứng tuyển vị trí Developer; căn cứ vào các môn học khác để phân loại định hướng:
- **Định hướng Kiểm thử phần mềm (Software Tester / QA / QC)**: Điểm môn Agile/Scrum (`IT-206`), Kỹ năng làm việc nhóm đạt khá trở lên, tính cẩn thận, chuyên cần cao. Bổ sung đào tạo ngắn hạn về Test Case, Bug Tracking, Postman.
- **Định hướng Cầu nối IT / Junior BA (IT Comtor / BA)**: Sinh viên có ngoại ngữ nổi trội (Tiếng Nhật N4/N3 hoặc Tiếng Anh TOEIC $\ge 500$) nhưng kỹ năng code hạn chế.
- **Định hướng Hỗ trợ Kỹ thuật & Triển khai (IT Support / Helpdesk)**: Điểm các môn Mạng máy tính, Hệ điều hành, DevOps cơ bản (`IT-209`) tốt hơn điểm thuật toán.
- **Giữ lại Đào tạo lại Nền tảng (Học cùng K25/K26)**: Nợ quá nhiều môn cơ sở cốt lõi, chưa đủ tích lũy tín chỉ tối thiểu theo quy chế.

### Phần 5: Tỷ Lệ Hoàn Thành Chương Trình & Kế Hoạch Bổ Sung Kỹ Năng Trước Thực Tập
- Đo lường mức độ nợ môn: Nhóm sạch nợ môn (Đi thực tập ngay), Nhóm nợ 1-2 môn (Vừa học vừa làm), Nhóm nợ $\ge 3$ môn (Nguy cơ cao).
- Đề xuất kế hoạch tổ chức lớp bổ sung kỹ năng (Bootcamp 2-4 tuần) trước ngày bàn giao sinh viên cho doanh nghiệp.

---

## 2. Đầu Ra & Công Nghệ Triển Khai (Deliverables)

1. **Dashboard Quản Trị Tương Tác (`HTML/JS`)**:
   - Lưu tại: `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/09_Bao_Cao_Toan_Canh_Hoc_Vu_Va_Nang_Luc_K24.html`.
   - Chứa thẻ chỉ số KPI tổng quan, biểu đồ phễu rơi rụng qua từng kỳ, biểu đồ phân bổ năng lực.
   - **Bảng dữ liệu chi tiết danh sách sinh viên**: Đầy đủ Mã SV, Họ tên, Lớp, Trạng thái, Số môn nợ, Điểm FE, Điểm BE, Điểm Đồ án, Ngoại ngữ, Xếp loại năng lực & Định hướng thực tập đề xuất.
   - **Công cụ lọc & Nút "Xuất Excel" (Export to Excel)**: Tích hợp thư viện xuất dữ liệu ra file `.xlsx` chuẩn UTF-8 trực tiếp từ trình duyệt.
2. **File Excel Dữ Liệu Chi Tiết (`.xlsx`)**:
   - Lưu tại: `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/Bao_Cao_Nang_Luc_Va_Thuc_Tap_K24.xlsx`.
   - Gồm 4 sheets:
     * `01_Tong_Quan_Va_Phan_Luong`: Tổng hợp số liệu phễu qua các kỳ.
     * `02_Danh_Sach_Chi_Tiet_Sinh_Vien`: Toàn bộ sinh viên kèm xếp loại và định hướng.
     * `03_Nhom_San_Sang_Thuc_Tap`: Danh sách sinh viên đủ điều kiện bàn giao doanh nghiệp.
     * `04_Nhom_Dinh_Huong_Khac_Va_Hoc_Lai`: Danh sách các bạn chuyển hướng Tester/Comtor/Support hoặc giữ lại học bù.
3. **Báo Cáo Điều Hành Đào Tạo (`Markdown`)**:
   - Lưu tại: `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Markdown_Phan_Tich_Le/2026-11-10_Bao_Cao_Toan_Canh_K24_Va_Ke_Hoach_Thuc_Tap.md`.

---

## 3. Kiến Trúc Dữ Liệu & Nguồn Thông Tin
- **MySQL `qldt_el` (Port 3307)**:
  - Bảng `students`, `classes`, `student_class`: Sĩ số ban đầu, biến động lớp, trạng thái sinh viên (bảo lưu, đình chỉ, chuyển lớp).
  - Bảng `final_results`, `courses`: Điểm tổng kết và trạng thái đạt/trượt qua từng kỳ (Kỳ I, II, III, IV).
- **Kết quả Đánh giá năng lực (ĐGNL) Đợt 1**:
  - Dữ liệu tại `legacy/dgnl/inputs/ks24_pm_curriculum.xlsx` và `docs/domain/dgnl/ks24_ks25_detailed_analysis.md`.
- **Hồ sơ nợ môn & học lại**:
  - Đối soát với `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/Thong_Ke_No_Mon_K24_K25_Va_Ho_So_Sinh_Vien_Quay_Lai.xlsx`.

