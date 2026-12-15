# Tri thức Nghiệp vụ Dùng chung: Hệ Dài hạn PTIT (KS23 · KS24 · KS25 · KS26)

## 1. Công thức Chỉ số LMS (Nguồn duy nhất: `pmo/metrics/lms_fe.py`)
- **Chuyên cần (CC):** `learning.absenceRate >= 10` (đơn vị `0–100`, gồm KP×1 + CP×0.5 + Muộn×0.5 / buổi kế hoạch × 100).
- **Bài tập (BT):** `learning.homeworkMissingRate >= 10` (đơn vị `0–100`).
- **E-Learning (EL):** `elearning.rate < 100`.
- **Cấm tuyệt đối:** Không viết công thức tự chế (`> 0.20`, `elearningLateCount > 3`) ở bất kỳ module hay script nào ngoài `pmo/metrics/lms_fe.py`.

## 2. Mốc Dự báo Qua môn Cố định (`config/pass_forecast_baseline_lock.json`)
- Khóa cứng 1 lần đầu môn theo cặp `className|courseCode` để kiểm định sai số thực tế (MAE mục tiêu `5–7%`) sau thi.
- Hiển thị song song **Đủ ĐK dự thi (Thực tế LMS)** vs **Dự báo (Cố định)**; tự động báo động đỏ khi `Đủ ĐK dự thi < Dự báo cố định`.

## 3. Phân tách Vai trò & Quy định Bảo lãnh
- Chuẩn hóa danh xưng: **Giảng viên bộ môn** (`subject_lecturer`) · **CVHT** (`class_advisor`) · **Kế toán** (`finance_officer`).
- Bảo lãnh dự thi: 6 bước khép kín trước `16:30 (T-1)`; hạn mức tối đa `02` học phần/học kỳ; nếu `< 75%` SV được bảo lãnh qua môn thì GV bị trừ `0.01` HSNS.
