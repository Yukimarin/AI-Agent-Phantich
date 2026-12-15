# Thiết kế Chi tiết — Nhánh Hệ Dài hạn PTIT (`01_He_Dai_Han_PTIT.html`)

- **Ngày phê duyệt:** 09/12/2026
- **Phương án được chọn:** Kết hợp (1 Cổng Tổng hợp cho Ban Giám đốc + file rời `01_He_Dai_Han_PTIT.html` gửi Trưởng hệ PTIT), tổ chức theo **4 Mục tiêu Quản trị (Phương án A)**.
- **Nguyên tắc ngôn từ & giao diện:** 100% chuẩn giáo dục (không thuật ngữ kỹ thuật/AI), nhận diện Rikkei Education (`#BC2228` + Logo SVG), font `Be Vietnam Pro`, UTF-8 BOM, `0 iframe`, `0` cuộn ngang.

## 1. Cấu trúc 4 Mục trong `01_He_Dai_Han_PTIT.html`
1. **`01 · Dashboard Hệ PTIT`**: Toàn cảnh 3 khóa vận hành (`KS24`, `KS25`, `KS26`) + `K23`, tỷ lệ tình trạng học vụ từ Hồ sơ Master (`1,288` SV), tóm tắt 3 tầng cảnh báo sớm `KS25–KS26`, tóm tắt phân luồng `KS24`, và hộp đối soát lệch trạng thái LMS vs Master (`208` SV lệch trạng thái, `30` SV chưa chuyển Đã nhập học).
2. **`02 · Phân loại Năng lực & OJT (KS24)`**: Toàn bộ số liệu từ `Bao_cao_GĐ_DGNL_K24_HN_HCM.pdf` (`169` SV · `5` lớp HN & HCM · `5` kỹ năng FE/DB/BE/DevOps/AI · Trước PV vs Sau PV · 4 nguyên nhân gốc rễ · phân luồng 4 nhóm Junior/Fresher/Intern/Chưa ĐG · KPI GĐ2).
3. **`03 · Báo cáo Ngày & Điều kiện Dự thi (KS25 · KS26)`**: Báo cáo ngày từng khối/lớp (`IT-301`, `DA301`, `IT216`, `MKT101`), tô màu ngưỡng `<10%` Xanh / `10–20%` Vàng / `>20%` Đỏ + biến động `▲/▼ %` theo ngày, so sánh tỷ lệ đủ ĐK thi qua các môn.
4. **`04 · Cảnh báo Sớm & Dự báo Qua môn (KS25 · KS26)`**:
   - Tỷ lệ dự báo qua môn của từng lớp (An toàn qua môn / Cần kèm để qua / Nguy cơ trượt môn).
   - Phân loại **từng sinh viên theo 3 tầng**:
     - **Nguy cơ Rất cao (Đỏ):** Vắng CC `>20%`, hoặc không đủ ĐK thi môn hiện hành, hoặc vắng/trượt từ `2` môn trở lên, hoặc hồ sơ Master đang ghi Chuyển khóa sau/Bảo lưu/Đình chỉ.
     - **Cần kèm sát (Vàng):** Vắng CC `10–20%`, hoặc thiếu BT `>20%`, hoặc R-Point sát ngưỡng.
     - **An toàn (Xanh):** Đủ ĐK thi, vắng CC `<10%`, thiếu BT `≤20%`.
   - Bộ lọc Khóa / Cơ sở / Lớp / Mức nguy cơ / Tìm kiếm tên-MSSV + nút xuất CSV/Excel danh sách SV nguy cơ cho CVHT.
