# KPI MASTER — PHÒNG QUẢN LÝ ĐÀO TẠO (QLĐT) (CHUẨN FORM NGOẠI NGỮ)

> **Tệp nguồn Excel**: [config/kpi_masters/04_KPI_Master_Phong_QLDT_Foreign_Lang_Style.xlsx](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/config/kpi_masters/04_KPI_Master_Phong_QLDT_Foreign_Lang_Style.xlsx)  
> *(Khi Excel đóng, tệp sẽ được đồng bộ chính thức tại [04_KPI_Master_Phong_QLDT.xlsx](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/config/kpi_masters/04_KPI_Master_Phong_QLDT.xlsx))*  
> **Cấu trúc chuẩn**: Kế thừa 100% form chuẩn của Khối Ngoại Ngữ (`03_KPI_Master_Khoi_Ngoai_Ngu_ENG_JPN.xlsx`) gồm 3 Sheet:
> 1. `KPI_MASTER_MA_TRAN (VERSION 1)`: Ma trận 17 cột, công thức tự động tính phút `=IF(...,ROUND(...*60,0))`, Header Navy `#1F4E79`.
> 2. `IMPORT_WORKLANE_DROPDOWN`: 10 cột danh mục dropdown import trực tiếp lên Worklane.
> 3. `MAPPING_WORKLANE_TASKS`: 13 cột đối soát thực tế với lịch sử công việc của các nhân sự QLĐT.
>
> **Lưu ý nghiệp vụ quan trọng**: **Đã loại bỏ 100% các đầu việc Trợ giảng lớp** (check BTVN, điểm danh ca học, chữa bài tập, trực lớp) của thầy Mai Xuân Chinh thời kỳ kiêm nhiệm lớp K24 ra khỏi danh mục Phòng QLĐT. Phòng QLĐT chỉ giữ các nghiệp vụ thuần túy về Khảo thí, Học vụ, TKB, Đề án và Hoạch định.

---

## PHẦN 1: BẢNG TỔNG HỢP ĐỊNH MỨC THEO CẤP RANK & VAI TRÒ

| Cấp Rank | Chức danh chuẩn | Nhân sự đại diện | Trọng tâm năng lực | Định mức chuẩn / task | Tổng danh mục |
|:---:|---|---|---|:---:|:---:|
| **R0** | Phát sinh / Khẩn cấp | Tất cả nhân sự | Sự cố ngoài kế hoạch, việc khẩn chỉ đạo từ BLĐ | Giờ thực tế | 0.00h (Tự mô tả) |
| **R1 (Junior 1)** | Chuyên viên Khảo thí Cơ sở | **Mai Xuân Chinh** | Lập danh sách thi, in ấn niêm phong đề thi, coi thi, nhập điểm thi, đơn từ thủ tục SV | **30 – 90 phút** | **6.75 giờ** (11 đầu việc) |
| **R2 (Junior 2)** | Chuyên viên Học vụ & Quản trị Điểm | **Trần Thị Mỹ Phước**<br>**Nguyễn Huyền Trang** | Xử lý bảo lưu/thôi học, cảnh cáo học vụ, chốt danh sách thi/Rpoint, đồ án tốt nghiệp | **20 – 90 phút** | **11.08 giờ** (16 đầu việc) |
| **R3 (Junior 3)** | Chuyên viên QLĐT Bậc 3 | *(Senior Specialist)* | Điều phối ĐGNL toàn viện, TKB phát sinh liên cơ sở, giải quyết khiếu nại, quy hoạch lớp học lại | **45 – 120 phút** | **8.25 giờ** (7 đầu việc) |
| **R4 (Senior)** | Quản lý / Chuyên gia Trưởng Đào tạo | **Nguyễn Xuân Bách** | Dashboard toàn viện, TKB tổng thể, hoạch định CTĐT, xây dựng KPI Master, giao ban BLĐ | **60 – 180 phút** | **10.50 giờ** (6 đầu việc) |
| **R5 (Lead)** | Trưởng Phòng Quản lý Đào tạo | **Cô Nguyễn Thị Tươi** | Phê duyệt CTĐT, thẩm định TKB, ban hành quy chế học vụ, chỉ đạo giao ban BLĐ | **60 – 120 phút** | **9.50 giờ** (6 đầu việc) |

---

## PHẦN 2: BẢNG MA TRẬN ĐỊNH MỨC KPI MASTER (THEO FORM NGOẠI NGỮ)

*Sheet `KPI_MASTER_MA_TRAN (VERSION 1)` trong tệp Excel [04_KPI_Master_Phong_QLDT_Foreign_Lang_Style.xlsx](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/config/kpi_masters/04_KPI_Master_Phong_QLDT_Foreign_Lang_Style.xlsx)*

| STT | Nhóm công việc | Tên đầu việc chuẩn | ĐVT | Vai trò | Định mức Giờ [R1 \| R2 \| R3 \| R4 \| R5] | Định mức Phút [R1 \| R2 \| R3 \| R4 \| R5] | Mã Key Worklane | Sản phẩm đầu ra & Tiêu chuẩn chất lượng (SLA) |
|:---:|---|---|:---:|:---:|:---:|:---:|:---:|---|
| **1.1** | Khảo thí & Vận hành thi | Lập danh sách thí sinh dự thi & chia phòng thi | Đợt thi | R1, R2 | 1.50 \| 1.00 \| — \| — \| — | 90 \| 60 \| — \| — \| — | `QLDT-KT-LISTTHI` | Danh sách thí sinh đủ điều kiện + số báo danh ban hành chậm nhất 48h trước giờ thi |
| **1.2** | Khảo thí & Vận hành thi | In ấn, bảo mật đề thi & niêm phong túi đề/bài thi | Đợt thi | R1, R2 | 1.00 \| 0.75 \| — \| — \| — | 60 \| 45 \| — \| — \| — | `QLDT-KT-INDETHI` | Túi đề thi niêm phong có chữ ký người in; số lượng đề khớp 100% danh sách phòng thi |
| **1.3** | Khảo thí & Vận hành thi | Trông thi & giám sát phòng thi định kỳ | Ca thi | R1, R2, R3 | 1.50 \| 1.25 \| 1.00 \| — \| — | 90 \| 75 \| 60 \| — \| — | `QLDT-KT-TRONGTHI` | Biên bản coi thi + túi bài thi niêm phong đủ chữ ký thí sinh và giám thị coi thi |
| **1.4** | Khảo thí & Vận hành thi | Tiếp nhận, đối soát bài thi & bàn giao bài chấm | Ca thi | R1, R2 | 0.75 \| 0.50 \| — \| — \| — | 45 \| 30 \| — \| — \| — | `QLDT-KT-BANGIAO` | Biên bản bàn giao bài thi cho giảng viên chấm có đủ chữ ký xác nhận trong 24h |
| **1.5** | Khảo thí & Vận hành thi | Nhập điểm thi, công bố điểm & thông báo kết quả thi | Môn-lớp | R1, R2 | 0.75 \| 0.50 \| — \| — \| — | 45 \| 30 \| — \| — \| — | `QLDT-KT-NHAPDIEM` | Điểm thi nhập lên hệ thống trong 24h sau khi nhận bài chấm; gửi thông báo kết quả cho lớp |
| **1.6** | Khảo thí & Vận hành thi | Tiếp nhận đơn phúc khảo & tổng hợp danh sách phúc khảo | Đợt | R1, R2 | 0.50 \| 0.50 \| — \| — \| — | 30 \| 30 \| — \| — \| — | `QLDT-KT-PHUCKHAO` | Tiếp nhận đơn đúng thời hạn (trong 3 ngày sau công bố điểm); lập danh sách gửi bộ môn |
| **1.7** | Khảo thí & Vận hành thi | Lập đề xuất & dự toán thù lao coi thi ngoài giờ | Đợt | R1, R2 | 0.75 \| 0.50 \| — \| — \| — | 45 \| 30 \| — \| — \| — | `QLDT-KT-THULAOCOITHI` | Bảng tổng hợp ca coi thi ngoài giờ khớp biên bản coi thi; trình ký trước ngày 05 hàng tháng |
| **2.1** | Học vụ & Hồ sơ SV | Tiếp nhận & chuẩn hóa hồ sơ nhập học sinh viên | Hồ sơ | R1, R2 | 0.50 \| 0.50 \| — \| — \| — | 30 \| 30 \| — \| — \| — | `QLDT-HV-TIEPNHANHS` | Kiểm tra tính hợp lệ văn bằng/giấy tờ; nhập dữ liệu vào hệ thống quản lý học viên |
| **2.2** | Học vụ & Hồ sơ SV | Xử lý đơn từ, thủ tục cấp giấy tờ học vụ | Đơn | R1, R2 | 0.50 \| 0.33 \| — \| — \| — | 30 \| 20 \| — \| — \| — | `QLDT-HV-CAPGIAYTO` | Cấp giấy xác nhận sinh viên, giấy vay vốn trong vòng 24h làm việc kể từ khi nhận đơn |
| **2.3** | Học vụ & Hồ sơ SV | Phân loại & luân chuyển phản ánh của SV/PH | Vụ việc | R1, R2 | 0.50 \| 0.50 \| — \| — \| — | 30 \| 30 \| — \| — \| — | `QLDT-HV-LUANCHUYEN` | Tiếp nhận, ghi nhận vào sổ theo dõi và chuyển đến đúng bộ môn/giảng viên xử lý < 2h |
| **2.4** | Học vụ & Hồ sơ SV | Hậu kiểm & lưu trữ hồ sơ bảng điểm, học bạ | Khóa | R1, R2 | 0.75 \| 0.50 \| — \| — \| — | 45 \| 30 \| — \| — \| — | `QLDT-HV-LUUTRUKETQUA` | Hồ sơ điểm thi, bài thi lưu trữ đúng quy cách kho lưu trữ; số hóa lưu trữ drive an toàn |
| **3.1** | Học vụ chuyên sâu | Xử lý hồ sơ bảo lưu, thôi học, chuyển lớp/chuyển ngành | Hồ sơ | R2, R3 | — \| 1.00 \| 0.75 \| — \| — | — \| 60 \| 45 \| — \| — | `QLDT-HV-BAOLUU` | Đầy đủ hồ sơ theo quy chế (Đơn, Xác nhận tài chính, Ý kiến GV); hoàn tất Quyết định < 48h |
| **3.2** | Học vụ chuyên sâu | Lập danh sách & gửi thông báo cảnh cáo học vụ định kỳ | Đợt | R2, R3 | — \| 0.75 \| 0.50 \| — \| — | — \| 45 \| 30 \| — \| — | `QLDT-HV-CANHCAO` | Danh sách rà soát đúng 100% tiêu chí vi phạm CC/BT/EL; gửi xác nhận thông báo PH |
| **3.3** | Học vụ chuyên sâu | Chốt điểm rèn luyện (Rpoint) & hậu kiểm duyệt đơn phép | Lớp | R2, R3 | — \| 0.75 \| 0.50 \| — \| — | — \| 45 \| 30 \| — \| — | `QLDT-KT-CHOTRPOINT` | Duyệt đơn phép trước khi chốt; cộng điểm theo đúng quy chế (SV max +10đ, BCS max +20đ) |
| **3.4** | Học vụ chuyên sâu | Làm việc chuyên sâu với sinh viên có nguy cơ thôi học | SV | R2, R3 | — \| 1.00 \| 0.75 \| — \| — | — \| 60 \| 45 \| — \| — | `QLDT-HV-SVNGUYCO` | Biên bản làm việc chi tiết 3 bên (QLĐT, GV, SV/PH); lập kế hoạch cải thiện học tập |
| **3.5** | Học vụ chuyên sâu | Tổ chức & lập hồ sơ hội đồng bảo vệ đồ án tốt nghiệp | Hội đồng | R2, R3 | — \| 1.50 \| 1.00 \| — \| — | — \| 90 \| 60 \| — \| — | `QLDT-HV-HOIDONGDOAN` | Quyết định thành lập hội đồng + danh sách phân ban + lịch phản biện chuẩn quy chế |
| **4.1** | Điều phối & Đề án | Tổ chức & điều phối kỳ thi ĐGNL toàn viện | Kỳ thi | R3, R4 | — \| — \| 2.00 \| 1.50 \| — | — \| — \| 120 \| 90 \| — | `QLDT-DA-DGNL` | Kế hoạch ĐGNL toàn viện + Phân phối ca thi + Ma trận kết quả năng lực chuẩn xác |
| **4.2** | Điều phối & Đề án | Quản trị & điều phối TKB phát sinh liên cơ sở | Lần | R3, R4 | — \| — \| 1.00 \| 0.75 \| — | — \| — \| 60 \| 45 \| — | `QLDT-DA-TKBPHATSINH` | Xử lý bù/đổi lịch < 24h; không trùng phòng/GV giữa các cơ sở Hà Nội - TP.HCM |
| **4.3** | Điều phối & Đề án | Phân tích nợ môn & lập kế hoạch mở lớp học lại | Kế hoạch | R3, R4 | — \| — \| 1.50 \| 1.00 \| — | — \| — \| 90 \| 60 \| — | `QLDT-DA-LOPHOCLAI` | Tối ưu quy mô lớp ghép; phân tích dữ liệu sinh viên trượt môn; phương án tài chính khả thi |
| **4.4** | Điều phối & Đề án | Giải quyết khiếu nại điểm & tranh chấp học vụ | Vụ việc | R3, R4 | — \| — \| 1.50 \| 1.00 \| — | — \| — \| 90 \| 60 \| — | `QLDT-DA-KHIEUNAI` | Biên bản giải quyết khiếu nại liên tịch (QLĐT, GV, PH, SV) tuân thủ đúng quy chế |
| **4.5** | Điều phối & Đề án | Kiểm toán tuân thủ quy trình & chất lượng dữ liệu | Tuần | R3, R4 | — \| — \| 1.00 \| 0.75 \| — | — \| — \| 60 \| 45 \| — | `QLDT-DA-KIEMTOAN` | Báo cáo kiểm toán dữ liệu LMS, tính chính xác của điểm danh và tỷ lệ nộp bài tập |
| **5.1** | Chiến lược & Lãnh đạo | Phân tích, tổng hợp Dashboard chỉ số đào tạo | Kỳ/BC | R4, R5 | — \| — \| — \| 1.50 \| 1.00 | — \| — \| — \| 90 \| 60 | `QLDT-QL-DASHBOARD` | Dashboard HTML + AI Digest nhận định giao ban xuất bản đúng hạn; 100% khớp LMS |
| **5.2** | Chiến lược & Lãnh đạo | Xếp Thời khóa biểu tổng thể kỳ mới & tối ưu nguồn lực | Học kỳ | R4, R5 | — \| — \| — \| 3.00 \| 2.00 | — \| — \| — \| 180 \| 120 | `QLDT-QL-TKBTOMGTHE` | Tối ưu công suất phòng học; không trùng lịch giảng viên; ban hành trước khai giảng 7 ngày |
| **5.3** | Chiến lược & Lãnh đạo | Hoạch định khung CTĐT & ma trận chuẩn đầu ra | Môn/CTĐT | R4, R5 | — \| — \| — \| 3.00 \| 2.00 | — \| — \| — \| 180 \| 120 | `QLDT-QL-KHUNGCTDT` | Đề cương chi tiết học phần + Chuẩn đầu ra được Hội đồng Khoa học thẩm định phê duyệt |
| **5.4** | Chiến lược & Lãnh đạo | Xây dựng, chuẩn hóa & tối ưu Khung KPI Master QLĐT | Đợt | R4, R5 | — \| — \| — \| 2.00 \| 1.50 | — \| — \| — \| 120 \| 90 | `QLDT-QL-TOIUUKPI` | Khung định mức chuẩn + Bộ công cụ kiểm toán định mức Worklane phòng QLĐT |
| **5.5** | Chiến lược & Lãnh đạo | Chủ trì giao ban học vụ với Ban Lãnh đạo & Trưởng Bộ môn | Cuộc họp | R4, R5 | — \| — \| — \| 1.50 \| 1.00 | — \| — \| — \| 90 \| 60 | `QLDT-QL-GIAOBANBLD` | Biên bản kết luận giao ban + Action items rõ nhân sự, đầu việc và thời hạn hoàn thành |
| **5.6** | Chiến lược & Lãnh đạo | Thẩm định & ban hành quy chế, chính sách đào tạo | Quy chế | R5 | — \| — \| — \| — \| 2.00 | — \| — \| — \| — \| 120 | `QLDT-QL-QUYCHE` | Văn bản quy chế đào tạo, khảo thí, rèn luyện được phê duyệt và phổ biến toàn viện |

---

## PHẦN 3: ĐỐI SOÁT DỮ LIỆU THỰC TẾ WORKLANE (LOẠI BỎ VIỆC TRỢ GIẢNG)

- **Thầy Mai Xuân Chinh (Junior 1)**:
  * Trong giai đoạn tháng 7-9, thầy Chinh có các task gắn với mã `PTITTRIE-*` thuộc vai trò Trợ giảng lớp K24 (chữa BTVN, điểm danh từng ca học, trực lớp, hỗ trợ dự án sinh viên). Các task này **thuộc Khối CNTT**, đã được chuyển giao cho trợ giảng chuyên trách và **loại bỏ 100% khỏi danh mục KPI của Phòng QLĐT**.
  * Trong Phòng QLĐT (`Khối QLCLĐT Hà Nội`), công việc thực tế của thầy Chinh gồm các task khảo thí cơ sở (`EXAM-104`, `EXAM-105`, `EXAM-106`, `EXAM-107`, `EXAM-108`, `EXAM-109`, `EXAM-110`, `EXAM-111`...): xếp lịch thi PTIT/Ngắn hạn, in ấn và niêm phong đề thi, trông thi, nhập điểm thi, thông báo điểm thi ngoại ngữ, tiếp nhận đơn phúc khảo, lập đề xuất chi phí coi thi ngoài giờ và bàn giao bài thi. Định mức chuẩn: **30 – 90 phút/task**.
- **Cô Trần Thị Mỹ Phước & Cô Nguyễn Huyền Trang (Junior 2)**:
  * Xử lý thủ tục bảo lưu, thôi học, chuyển ngành; lập danh sách và gửi cảnh cáo học vụ; chốt Rpoint, xét duyệt điều kiện thi và tổ chức hội đồng đồ án tốt nghiệp. Định mức chuẩn: **30 – 90 phút/task**.
- **Thầy Nguyễn Xuân Bách (Senior)**:
  * Quản trị Dashboard chỉ số toàn viện, TKB tổng thể, đề án môn học, xây dựng KPI Master, giao ban với Ban Lãnh đạo. Định mức chuẩn: **60 – 180 phút/task**.
- **Cô Nguyễn Thị Tươi (Lead)**:
  * Thẩm định TKB, phê duyệt khung chương trình đào tạo, ban hành quy chế học vụ, đánh giá hiệu suất nhân sự. Định mức chuẩn: **60 – 120 phút/task**.
