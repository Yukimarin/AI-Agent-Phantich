# Quản Lý Chất Lượng Đào Tạo Ngoại Ngữ — Đối Tác Tiếng Anh Jaxtina

> **Tài liệu nghiệp vụ chuyên biệt (Context Isolation)**  
> **Cập nhật:** 13/11/2026 | **Phụ trách:** Quản lý Chất lượng Đào tạo (QA/PMO)  
> **Đơn vị phối hợp:** Rikkei Academy x PTIT x Jaxtina English  
> **File đối soát đi kèm:** [Doi_Soat_Xep_Lop_Tieng_Anh_Jaxtina_vs_LarkBase_20261113.xlsx](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/Doi_Soat_Xep_Lop_Tieng_Anh_Jaxtina_vs_LarkBase_20261113.xlsx)

---

## 1. Tổng Quan Miền Nghiệp Vụ Ngoại Ngữ Jaxtina

Khối Tiếng Anh tại Viện Đào tạo Công nghệ PTIT x Rikkei được vận hành theo mô hình **Thuê ngoài trọn gói đối tác chuyên môn (Outsourced Academic Partner)** với Jaxtina English:
- **Mục tiêu đào tạo:** Chuẩn hóa năng lực tiếng Anh theo chuẩn đầu ra TOEIC quốc tế cho sinh viên các khóa KS24, KS25, KS26 qua 4 cấp độ (Level 1 $\rightarrow$ Level 4).
- **Hệ thống dữ liệu hiện tại:**
  1. **File Xếp lớp từ Jaxtina:** `1. Xếp lớp Rikkei - Jaxtina (2026 - 2027).xlsx` (2 sheet: `Khớp LARK HN ` và `Khớp LARK HCM`).
  2. **File Lark Base Rikkei:** `Tiếng Anh_Jaxtina_Quản lý sinh viên.xlsx` (Bảng tổng hợp quản lý học vụ 378 sinh viên).
  3. **Hệ thống CRM:** Dự kiến tích hợp dữ liệu đợt tiếp theo từ Quản lý đào tạo.

---

## 2. Kiến Trúc Ghép Nối Dự Án QLCL Chung (Context Hygiene)

Theo quy định tại **Điều 1 và Điều 5 trong `AGENTS.md`**, để **tránh gây phình to ngữ cảnh (Context Bloat)** và **chống nhiễm chéo dữ liệu (Context Hygiene)** giữa hệ thống LMS chuyên ngành và Ngoại ngữ đối tác, kiến trúc tích hợp được thiết kế phân tầng nghiêm ngặt:

```
[Ngoại Ngữ - Jaxtina Partner]                   [Chuyên Ngành CNTT / QTKD]
     (Lark Base / File Excel)                         (LMS MySQL / API)
               │                                              │
               ▼                                              ▼
 ┌───────────────────────────┐                  ┌───────────────────────────┐
 │ pmo/modules/english/      │                  │ pmo/metrics/lms_fe.py     │
 │ (Connector & Parser riêng)│                  │ (Tính CC, BT, EL, Rpoint) │
 └─────────────┬─────────────┘                  └─────────────┬─────────────┘
               │                                              │
               │ (Chỉ xuất Card KPI Cấp cao)                  │ (Chỉ số học vụ chi tiết)
               ▼                                              ▼
        ┌────────────────────────────────────────────────────────────┐
        │        BÁO CÁO GIAO BAN ĐÀO TẠO TUẦN (PMO DATA HUB)        │
        │        - 1 Card Widget Ngoại ngữ: Sĩ số, % Đạt, % Nợ       │
        │        - Không nhét danh sách 391 sinh viên vào context    │
        └────────────────────────────────────────────────────────────┘
```

### 4 Nguyên tắc Cách ly Ngữ cảnh:
1. **Tách biệt Pipeline tính toán (Zero Token Leakage):**
   - Môn Tiếng Anh Jaxtina chấm điểm theo đề thi Mid-term/Final riêng của Jaxtina, đánh giá theo chuẩn TOEIC, không dùng hệ số điểm danh / bài tập LMS Rikkei.
   - Tuyệt đối không nhồi dữ liệu Jaxtina vào `pmo/metrics/lms_fe.py` hay các bộ test golden của LMS.
2. **Module hóa Engine PMO:**
   - Tạo connector độc lập `pmo/connectors/lark_english.py` và script xử lý riêng trong `pmo/modules/english/`.
   - Lệnh kích hoạt khi cần phân tích ngoại ngữ: `uv run python -m pmo run --english` hoặc chạy ad-hoc task.
3. **Thu gọn Báo cáo Giao ban Tuần:**
   - Trên Dashboard HTML chung (`01_Bao_Cao_Giao_Ban_Dao_Tao_Tuan.html`) và bản Markdown tổng hợp (`00_Tong_Hop_Chi_So_Giao_Ban.md`), khối Ngoại ngữ chỉ chiếm **duy nhất 1 Widget KPI tổng quan** ($\le 15$ dòng: Sĩ số đang học, Tỷ lệ chuyên cần, Tỷ lệ Đạt chuẩn lên Level, Tỷ lệ Học lại).
4. **Lưu trữ chuyên biệt:**
   - Mọi danh sách đối soát chi tiết, biên bản làm việc với Jaxtina, phân lớp học vụ lưu tại `docs/domain/quan_ly_ngoai_ngu_jaxtina.md` và thư mục `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/`.
   - File `docs/STATUS.md` luôn giữ $\le 40$ dòng, chỉ ghi 1 dòng trạng thái ngoại ngữ khi có mốc quan trọng.

---

## 3. Kết Quả Đối Soát Xếp Lớp Jaxtina (2026 - 2027) vs Lark Base

*Dữ liệu được trích xuất và đối soát tự động từ 391 dòng Jaxtina và 378 dòng Lark Base:*

| Chỉ số Đối soát | Cơ sở Hà Nội | Cơ sở TP.HCM | Toàn hệ thống | Ghi chú & Đánh giá |
|---|:---:|:---:|:---:|---|
| **Sĩ số trên Lark Base** | 261 SV | 117 SV | **378 SV** | Hồ sơ chính thức quản lý trên hệ thống Lark |
| **Sĩ số theo file Jaxtina** | 267 SV | 124 dòng | **391 dòng** | Chênh lệch **+13 dòng** so với Lark Base |
| **Số SV trùng khớp hoàn toàn** | 227 SV | 105 SV | **332 SV** | Khớp 100% họ tên, trạng thái và điểm số |
| **Sinh viên CHỈ CÓ ở Jaxtina** | 6 SV | 6 SV | **12 SV** | Toàn bộ là diện *Thi sát hạch đầu năm* chưa có trên Lark |
| **Sinh viên TRÙNG LẶP ở Jaxtina** | 0 | 1 SV (2 dòng) | **1 SV** | SV Nguyễn Thành Phúc Nguyên xếp cả LV3 và LV4 |
| **Lệch trạng thái học viên** | 1 SV | 0 | **1 SV** | SV Cao Xuân Cường (Jaxtina: Đang học vs Lark: Bảo lưu) |
| **Lệch Kết quả / Buổi nghỉ** | 33 SV | 12 SV | **45 SV** | Do Jaxtina đã cập nhật đợt thi lại, Lark Base chưa đồng bộ |

### Chi tiết các sai lệch nghiêm trọng cần xử lý:

#### 1. 12 Sinh viên diện "Thi sát hạch đầu năm" chỉ có ở file Jaxtina:
- **Cơ sở Hà Nội (6 SV):**
  1. `Đặng Thanh Bình` (Điểm TOEIC: 325 $\rightarrow$ Xếp vào `LEVEL 1 - LỚP 1`)
  2. `Nguyễn Văn Kiên` (Điểm TOEIC: 265 $\rightarrow$ Xếp vào `LEVEL 1 - LỚP 1`)
  3. `Nguyễn Hoàng Long` (Điểm TOEIC: 195 $\rightarrow$ Xếp vào `LEVEL 1 - LỚP 1`)
  4. `Nguyễn Mạnh Hùng 3` (Điểm TOEIC: 450 $\rightarrow$ Xếp vào `LEVEL 2 - Lớp 3`)
  5. `Hoàng Trung Dũng` (Điểm TOEIC: 530 $\rightarrow$ Xếp vào `LEVEL 4 - Lớp 3`)
  6. `Nguyễn Ngọc Thanh` (Điểm TOEIC: 500 $\rightarrow$ Xếp vào `LEVEL 4 - Lớp 3`)
- **Cơ sở TP.HCM (6 SV):**
  7. `Lê Tấn Toàn` (Điểm TOEIC: 320 $\rightarrow$ Xếp vào `LEVEL 1 - LỚP 1`)
  8. `Trần Văn Mỹ` (Điểm TOEIC: 310 $\rightarrow$ Xếp vào `LEVEL 1 - LỚP 1`)
  9. `Vũ Đình Anh Tuấn` (Điểm TOEIC: 285 $\rightarrow$ Xếp vào `LEVEL 1 - LỚP 1`)
  10. `Văn Phúc Sang` (Điểm TOEIC: 420 $\rightarrow$ Xếp vào `LEVEL 2 - LỚP 1`)
  11. `Trần Phạm Minh Cường` (Điểm TOEIC: 455 $\rightarrow$ Xếp vào `LEVEL 3 - LỚP 1`)
  12. `Nguyễn Tá Thọ` (Điểm TOEIC: 500 $\rightarrow$ Xếp vào `LEVEL 4 - LỚP 1`)
> **Hành động đề xuất:** Khảo thí/Học vụ cần kiểm tra hồ sơ tuyển sinh/nhập học của 12 sinh viên này để tạo mới trên Lark Base và cấp mã lớp chính thức.

#### 2. Dữ liệu trùng lặp (Double Entry) tại Cơ sở TP.HCM:
- Sinh viên **`Nguyễn Thành Phúc Nguyên`** xuất hiện ở 2 vị trí khác nhau trong file Jaxtina:
  * *Vị trí 1 (Row 107 - Lớp `LEVEL 3 - LỚP 2`):* STT 23, có Key Lark `Nguyễn Thành Phúc Nguyên-4513-Phạm Ngọc Thùy`, lớp cũ 3.2, nghỉ 9 buổi, Không đủ điều kiện, Điểm HP 26.5, Kết quả `Học lại`.
  * *Vị trí 2 (Row 140 - Lớp `LEVEL 4 - LỚP 1`):* STT 22, không có Key Lark, ghi diện `Thi sát hạch đầu năm`, Điểm TOEIC `655`.
> **Hành động đề xuất:** Sinh viên này đã thi sát hạch đạt 655 điểm để vượt cấp lên Level 4. Cần xóa bỏ dòng ghi nhận học lại tại Level 3 (Row 107) để tránh tính phí học lại sai và trùng danh sách học.

#### 3. Sai lệch trạng thái học viên (Status Mismatch):
- Sinh viên **`Cao Xuân Cường`** (Cơ sở Hà Nội):
  * *Jaxtina:* Ghi nhận `Đang theo học`, kết quả Level 2 đạt 95 điểm (`Đạt`), được xếp lên `LEVEL 3 - Lớp 3`.
  * *Lark Base:* Đang treo trạng thái `Bảo lưu` tại lớp cũ `HN-ENG-LV2.6`.
> **Hành động đề xuất:** Cập nhật lại trạng thái trên Lark Base từ `Bảo lưu` sang `Đang theo học` để sinh viên có tên trên cổng điểm danh chính thức.

---

## 4. Báo Cáo Thiếu Sót Vận Hành & Khuyến Nghị Với Đối Tác Jaxtina

File danh sách do Jaxtina cung cấp hiện tại bộc lộ nhiều điểm nghẽn nghiêm trọng về tính sẵn sàng vận hành đào tạo:

```
┌────────────────────────────────────────────────────────────────────────┐
│               CÁC THIẾU SÓT VẬN HÀNH CHÍNH TỪ PHÍA JAXTINA             │
├────────────────────────────────┬───────────────────────────────────────┤
│ 1. Thời gian vận hành lớp      │ Hoàn toàn KHÔNG có Start Date và      │
│    (Timeline)                  │ End Date cho từng lớp.                │
├────────────────────────────────┼───────────────────────────────────────┤
│ 2. Lịch học & Ca học           │ KHÔNG có Thứ trong tuần (2-4-6 hay    │
│    (Schedule / Time slot)      │ 3-5-7), Ca học (Ca 1..4), Giờ học     │
│                                │ (Sáng / Chiều / Tối).                 │
├────────────────────────────────┼───────────────────────────────────────┤
│ 3. Phân kỳ & Trạng thái lớp    │ KHÔNG phân định theo Kỳ học cụ thể,   │
│    (Semester / Class Status)   │ KHÔNG có trạng thái (Chờ xếp lịch,    │
│                                │ Sắp khai giảng, Đang chạy).           │
├────────────────────────────────┼───────────────────────────────────────┤
│ 4. Nhân sự & Phòng học         │ Chưa phân công Giảng viên / Trợ giảng │
│    (Lecturer / Venue)          │ Jaxtina phụ trách, thiếu link Zoom/   │
│                                │ Meet và danh sách phòng học offline.  │
├────────────────────────────────┼───────────────────────────────────────┤
│ 5. Đặt tên mã lớp tạm bợ       │ Tên lớp ghi dạng thô "LEVEL 2 - Lớp 1"│
│    (Naming Convention)         │ không theo chuẩn Rikkei/PTIT.         │
└────────────────────────────────┴───────────────────────────────────────┘
```

### Yêu cầu Chuẩn Hóa Gửi Sang Đối Tác Jaxtina:
1. **Chuẩn hóa Mã lớp theo Quy chuẩn Viện:**
   - Định dạng chuẩn: `<CơSở>-ENG-<Level>.<SốLớp>` (Ví dụ: `HN-ENG-LV1.1`, `HN-ENG-LV2.1`, `HN-ENG-LV2.2`, `HCM-ENG-LV3.1`...).
2. **Bổ sung Khung Thời Gian & Lịch Học Chi Tiết:**
   - Ngày bắt đầu (Khai giảng), Ngày kết thúc dự kiến, Tổng số buổi học quy chuẩn (ví dụ: 24 buổi hoặc 36 buổi/cấp độ).
   - Lịch học cố định trong tuần để Phòng QLĐT sắp xếp tránh xung đột với TKB môn chuyên ngành của PTIT.
3. **Quy Trình Đồng Bộ Điểm & Thi Lại (SLA):**
   - Jaxtina phải gửi bảng điểm chốt sau mỗi đợt thi kết thúc môn/thi lại trong vòng tối đa **03 ngày làm việc** bằng form chuẩn có mã Key Lark để Học vụ đối soát tự động, không để tình trạng Lark Base treo "Thi lại" trong khi đối tác đã chuyển sang "Học lại" hoặc "Đạt".

---

## 5. File Đối Soát Thực Tế Đã Xuất

File Excel đối soát đã được khởi tạo hoàn chỉnh và lưu tại:  
👉 [Doi_Soat_Xep_Lop_Tieng_Anh_Jaxtina_vs_LarkBase_20261113.xlsx](file:///c:/Users/DELL/Desktop/AI-Agent/AI_PhantichchisoDT/output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/Doi_Soat_Xep_Lop_Tieng_Anh_Jaxtina_vs_LarkBase_20261113.xlsx)

Cấu trúc file gồm 3 sheet:
1. **`Doi_Soat_Sai_Lech`**: Tổng hợp toàn bộ 391 sinh viên, đánh dấu màu vàng nổi bật tại các trường sai lệch (SV chỉ có ở Jaxtina, SV trùng lặp, SV lệch trạng thái, SV lệch điểm thi lại), có bộ lọc AutoFilter và Freeze Panes.
2. **`File_Goc_Jaxtina`**: Lưu giữ nguyên vẹn 100% dữ liệu 2 cơ sở HN (289 dòng) và HCM (140 dòng thực tế) từ file gốc Jaxtina.
3. **`File_Goc_LarkBase_Rikkei`**: Lưu giữ nguyên bản 67 cột dữ liệu quản lý sinh viên của Lark Base.

