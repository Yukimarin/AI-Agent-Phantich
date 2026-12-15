# Rikkei Education BI & QLĐT Ops Automation (Harness – Loop – Graph) Implementation Plan

> **For Antigravity:** REQUIRED WORKFLOW: Execute this plan task-by-task in single-flow mode with full gate verification after every task.

**Goal:** Tái cấu trúc `AI_PhantichchisoDT` thành **1 Lõi dùng chung (`core/` + `knowledge/` + `data/ 3 tầng`) + 2 Dự án con độc lập (`projects/01_rikkei_bi/` và `projects/02_qldt_ops/`)** theo kiến trúc **Harness – Loop – Graph**, bổ sung biểu đồ Toàn cảnh theo Tháng/Năm, Dashboard KPI + Lark SMTP Mail (`--dry-run`), và Dashboard Chấm công hệ ngắn hạn từ file Thời khóa biểu tổng + Mail xác nhận.

**Architecture:** Giữ nguyên tương thích ngược cho `pmo/` và `Cap_Nhat_Bao_Cao.bat` (lịch tự động `12h10` & `16h15` không bị gián đoạn); chuẩn hóa đường ống dữ liệu 3 tầng `01_raw_inputs -> 02_clean_shared -> 03_contracts` sao cho 2 dự án con chỉ đọc hợp đồng JSON/MD siêu gọn; khóa toàn bộ bằng 4 cổng Harness (`G0–G3`) trong `pytest`.

**Tech Stack:** Python 3.11+ (`uv`), `openpyxl`, `smtplib` (Lark Mail SMTP), `Chart.js` (Light-Mode Editorial UI), `pytest` + `node --check`.

---

### Task 1: Tạo khung Lõi chung, 2 Dự án con, Tri thức `.md` & Khóa `.gitignore`

**Files:**
- Create: `knowledge/domain_ptit.md`
- Create: `knowledge/domain_shortterm.md`
- Create: `knowledge/domain_hr_kpi.md`
- Create: `projects/01_rikkei_bi/AGENTS.md`
- Create: `projects/02_qldt_ops/AGENTS.md`
- Create: `data/01_raw_inputs/.gitkeep`, `data/02_clean_shared/.gitkeep`, `data/03_contracts/.gitkeep`
- Create: `projects/01_rikkei_bi/dist/.gitkeep`, `projects/02_qldt_ops/outputs/.gitkeep`, `projects/02_qldt_ops/sandbox_adhoc/.gitkeep`
- Modify: `.gitignore` (chặn cứng `projects/02_qldt_ops/outputs/`, `data/01_raw_inputs/`, file `.env`)
- Test: `tests/regression/test_architecture_boundaries.py`

**Step 1: Write the failing test**
Tạo `tests/regression/test_architecture_boundaries.py` kiểm tra:
- Tồn tại đủ 2 `AGENTS.md` scoped (`01_rikkei_bi`, `02_qldt_ops`), 3 file `knowledge/domain_*.md` (`<= 4KB` mỗi file), và 3 tầng `data/01_raw_inputs`, `data/02_clean_shared`, `data/03_contracts`.
- `.gitignore` có quy tắc chặn `projects/02_qldt_ops/outputs/` và `data/01_raw_inputs/`.

**Step 2: Run test to verify it fails**
Run: `uv run pytest tests/regression/test_architecture_boundaries.py -v`
Expected: FAIL (chưa có thư mục & rule).

**Step 3: Implement minimal scaffold & scoped rules**
Tạo các thư mục, viết gọn 3 file `knowledge/domain_*.md` (mỗi file `<= 3KB`, 0-scan) và 2 file `AGENTS.md` quy định rõ phạm vi đọc/ghi của từng SubAgent; cập nhật `.gitignore`.

**Step 4: Run test to verify it passes**
Run: `uv run pytest tests/regression/test_architecture_boundaries.py -v`
Expected: PASS.

---

### Task 2: Xây dựng Đường ống Hợp đồng Dữ liệu 3 Tầng (`data/03_contracts/`) & Lịch sử Tháng/Năm

**Files:**
- Create: `pmo/contracts/build_contracts.py` (Node 1: Data-Cleaner — xuất `bi_monthly_history.json`, `bi_feed.json`, `ops_kpi_feed.json`)
- Modify: `pmo/loops/daily_loop.py` (gọi `build_contracts()` ngay sau khi quét LMS)
- Test: `tests/regression/test_contracts_layer.py`

**Step 1: Write the failing test**
Kiểm tra `data/03_contracts/bi_monthly_history.json`, `bi_feed.json`, `ops_kpi_feed.json` tồn tại, đúng schema, có chuỗi dữ liệu theo tháng/năm (2024–2026), và `ops_kpi_feed.json` không chứa thông tin lương hay PII sinh viên.

**Step 2: Run test to verify it fails**
Run: `uv run pytest tests/regression/test_contracts_layer.py -v`
Expected: FAIL.

**Step 3: Implement `build_contracts.py`**
- Tổng hợp dữ liệu sạch từ `master_student_summary.json`, `daily_metrics_history.json`, `ptit_risk_forecast.json`, `shortterm_summary.json` → sinh `03_contracts/bi_feed.json` & `ops_kpi_feed.json`.
- Khởi tạo & tự động cập nhật `03_contracts/bi_monthly_history.json` (theo từng tháng `YYYY-MM` và tổng hợp theo năm `2024 · 2025 · 2026` từ dữ liệu nhập học & snapshot định kỳ).

**Step 4: Run test to verify it passes**
Run: `uv run python -m pmo.contracts.build_contracts` rồi `uv run pytest tests/regression/test_contracts_layer.py -v`
Expected: PASS.

---

### Task 3: Nâng cấp Dự án con 1 (`01_rikkei_bi`) — Biểu đồ Toàn cảnh theo Tháng & Năm + Đồng bộ `dist/`

**Files:**
- Modify: `pmo/overview_builder.py` (đọc `data/03_contracts/bi_monthly_history.json`, bổ sung cụm biểu đồ **Chuyển đổi Theo Tháng / Theo Năm** ngay trên `00_Cong_Bao_Cao_QLDT.html`, giữ 2 cửa vào lớn xuống **Hệ PTIT KS23–KS26** và **Hệ Ngắn hạn**, kèm liên kết **Báo cáo ngày**)
- Create: `projects/01_rikkei_bi/sync_dist.py` (copy duy nhất 4 file HTML sạch `00/01/02/05` sang `projects/01_rikkei_bi/dist/` làm nguồn duy nhất để trình BGĐ / deploy GitHub Pages)
- Test: `tests/regression/test_portals_and_forecast_v2.py` (mở rộng kiểm tra `chTrendMonthlyYearly` & nút toggle Tháng/Năm + `node --check`)

**Step 1: Write the failing test**
Thêm assertion kiểm tra `00_Cong_Bao_Cao_QLDT.html` có biểu đồ xu hướng theo tháng/năm (`data-granularity="month"` & `"year"`) và `projects/01_rikkei_bi/dist/` có đủ 4 file HTML sạch.

**Step 2: Run test to verify it fails**
Run: `uv run pytest tests/regression/test_portals_and_forecast_v2.py -v`
Expected: FAIL.

**Step 3: Implement Overview Tháng/Năm + `sync_dist.py`**
Cập nhật `pmo/overview_builder.py` và chạy lại `daily_loop.py --no-lark` để kiểm tra HTML mới.

**Step 4: Run test to verify it passes**
Run: `uv run pytest tests/regression/test_portals_and_forecast_v2.py -v`
Expected: PASS (`node --check` 0 lỗi).

---

### Task 4: Xây dựng Bộ gửi Lark Mail SMTP An toàn (Có Cổng chặn G3 `--dry-run`)

**Files:**
- Create: `pmo/connectors/lark_mail.py` (gửi email HTML + file đính kèm qua Lark Mail SMTP `smtp.larksuite.com:465`, đọc `LARK_MAIL_USER` / `LARK_MAIL_APP_PASSWORD` từ `.env`, mặc định `dry_run=True` xuất bảng đối chiếu `outputs/mail_preview_*.html` trước khi gửi thật)
- Test: `tests/regression/test_lark_mail_safety.py`

**Step 1: Write the failing test**
Kiểm tra `send_batch_emails(..., dry_run=True)` không gọi kết nối SMTP thật, tự sinh bảng xem trước HTML/JSON gồm `(Tên | Email | Tiêu đề | Đính kèm)`, và báo lỗi ngay nếu thiếu email hoặc trùng người nhận sai file.

**Step 2: Run test to verify it fails**
Run: `uv run pytest tests/regression/test_lark_mail_safety.py -v`
Expected: FAIL.

**Step 3: Implement `pmo/connectors/lark_mail.py`**
Viết module gửi mail an toàn với cơ chế `dry_run=True` mặc định, yêu cầu cờ tường minh `--send` mới gửi thật qua SMTP SSL.

**Step 4: Run test to verify it passes**
Run: `uv run pytest tests/regression/test_lark_mail_safety.py -v`
Expected: PASS.

---

### Task 5: Xây dựng Dự án con 2 (`02_qldt_ops`) — Dashboard KPI Tháng & Chấm công Hệ Ngắn hạn

**Files:**
- Create: `projects/02_qldt_ops/kpi_monthly/build_kpi_dashboard.py` (đọc `KPI_BanQLDT_Ban_Gui_Nhan_Su_Hang_Thang.xlsx` + `data/03_contracts/ops_kpi_feed.json` → dựng Dashboard HTML KPI tháng + xuất lệnh gửi Lark Mail cá nhân từng nhân sự, tuyệt đối ẩn lương người khác)
- Create: `projects/02_qldt_ops/timesheet_shortterm/build_timesheet.py` (đọc file **Thời khóa biểu tổng** từ `data/01_raw_inputs/tkb_tong/` bao gồm cả **mentor ngoài** → chuẩn hóa số buổi/giờ dạy theo từng Mentor/GV → dựng Dashboard Chấm công HTML + Excel bảng công + tạo batch `--dry-run` gửi Mail xác nhận công)
- Create: `projects/02_qldt_ops/index.html` (Cổng Điều hành Nội bộ của riêng Trưởng phòng QLĐT: 4 nút vào **Báo cáo ngày**, **KPI Tháng & Mail**, **Chấm công Ngắn hạn & Mail**, **Việc phát sinh**)
- Test: `tests/regression/test_ops_studio.py`

**Step 1: Write the failing test**
Kiểm tra:
- Dashboard KPI sinh ra không chứa bất kỳ số lương nào (`5.300.000`, `16.000.000`, `12.000.000`) trong bản gửi nhân sự.
- Parser Chấm công ngắn hạn đọc đúng cả giảng viên nội bộ và mentor ngoài từ dữ liệu mẫu TKB tổng, không bỏ sót buổi và không nhân đôi dòng trùng.

**Step 2: Run test to verify it fails**
Run: `uv run pytest tests/regression/test_ops_studio.py -v`
Expected: FAIL.

**Step 3: Implement KPI Dashboard, Timesheet Parser & Ops Studio Portal**
Triển khai 2 module + trang cổng `projects/02_qldt_ops/index.html`.

**Step 4: Run test to verify it passes**
Run: `uv run pytest tests/regression/test_ops_studio.py -v`
Expected: PASS.

---

### Task 6: Vòng lặp Cuối tháng (`monthly_loop.py`) & Kiểm định Toàn hệ thống (Harness G0–G3)

**Files:**
- Create: `pmo/loops/monthly_loop.py` (chốt snapshot tháng vào `bi_monthly_history.json` → cập nhật biểu đồ Tháng/Năm → dựng nháp KPI & Chấm công ngắn hạn + xuất bảng Dry-Run Mail)
- Modify: `docs/DECISIONS.md` (1 dòng ghi nhận kiến trúc 1 Lõi + 2 Dự án con Harness–Loop–Graph)
- Modify: `docs/STATUS.md` (cập nhật trạng thái mới gọn <= 30 dòng)

**Step 1: Run full regression suite**
Run: `uv run pytest tests/regression/ -v`
Expected: 100% PASS (tất cả cổng G0, G1, G2, G3).

**Step 2: Smoke-test Daily Loop (no-lark) & Monthly Loop (dry-run)**
Run: `uv run python -m pmo.loops.daily_loop --no-lark` và `uv run python -m pmo.loops.monthly_loop --dry-run`
Expected: Exit code 0, toàn bộ HTML & bản xem trước Mail sinh ra đầy đủ, không gián đoạn lịch `12h10 / 16h15`.
