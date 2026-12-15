# Thiết kế Kiến trúc Tái cấu trúc: Rikkei Education BI & QLĐT Ops Automation (Harness – Loop – Graph)

- **Ngày phê duyệt:** 2026-12-15
- **Phạm vi:** Tái cấu trúc `AI_PhantichchisoDT` thành **1 Lõi dùng chung + 2 Dự án con độc lập** vận hành theo kiến trúc **Harness – Loop – Graph**.
- **Nguyên tắc bất di bất dịch:**
  1. **Zero Downtime:** Lịch tự động Báo cáo ngày (`12h10` & `16h15` T2–T6) và các file HTML hiện hành không bị gián đoạn trong suốt quá trình chuyển đổi.
  2. **Single Source of Truth:** Duy nhất `core/metrics/lms_fe.py` được phép tính `CC / BT / EL`; mọi module khác cấm tự chế công thức.
  3. **Zero PII / Salary Leak:** Dữ liệu nhạy cảm (KPI cá nhân, lương, chấm công, mail) cô lập tuyệt đối trong `projects/02_qldt_ops/outputs/` và bị chặn cứng trong `.gitignore`.
  4. **Zero-Scan Token Economy:** 2 dự án con không gọi chéo code của nhau — chỉ giao tiếp qua `data/03_contracts/` (JSON/MD gọn nhẹ).

---

## 1. Cấu trúc Thư mục Mục tiêu

```text
AI_PhantichchisoDT/
├── core/                           # Lõi dùng chung (0-token Python)
│   ├── connectors/                 # LMS AI (READ-ONLY), Lark Webhook, Lark SMTP Mail
│   ├── cleaners/                   # Bronze -> Silver: chuẩn hóa Master, TKB tổng (gồm mentor ngoài), LMS
│   ├── metrics/                    # Nguồn công thức duy nhất: lms_fe.py, ptit_risk.py (fixed baseline)
│   └── harness/                    # 4 Cổng kiểm định G0–G3
│
├── knowledge/                      # Tri thức training AI dùng chung (.md gọn <= 3KB/file)
│   ├── domain_ptit.md
│   ├── domain_shortterm.md
│   ├── domain_hr_kpi.md
│   └── DECISIONS.md
│
├── data/                           # Đường ống dữ liệu 3 tầng (Bronze -> Silver -> Gold)
│   ├── 01_raw_inputs/              # [Bronze] File thô đầu vào (Excel Master, TKB tổng, LMS raw)
│   ├── 02_clean_shared/            # [Silver] Dữ liệu sạch đã chuẩn hóa
│   └── 03_contracts/               # [Gold] Hợp đồng JSON/MD siêu gọn cho từng dự án con
│       ├── bi_monthly_history.json # Chuỗi lịch sử Tháng/Năm cho Dashboard Toàn cảnh
│       ├── bi_feed.json            # Dữ liệu sạch cho 01_rikkei_bi
│       ├── ops_kpi_feed.json       # Chỉ số lớp/HV gọn cho 02_qldt_ops tính KPI
│       ├── timesheet_clean.json    # Bảng buổi dạy sạch từ TKB tổng (gồm mentor ngoài)
│       └── executive_brief.md      # Tóm tắt điều hành <= 3KB (0-scan)
│
├── projects/
│   ├── 01_rikkei_bi/               # DỰ ÁN CON 1: TOÀN CẢNH & CHẤT LƯỢNG ĐÀO TẠO (Trình BGĐ)
│   │   ├── AGENTS.md               # Scoped rules cho SubAgent BI
│   │   ├── builders/               # 00 Toàn cảnh (Tháng/Năm), 01 PTIT (KS23-KS26), 02 Ngắn hạn, 03 Báo cáo ngày
│   │   └── dist/                   # HTML sạch 100% — nguồn duy nhất được phép deploy BGĐ / GitHub Pages
│   │
│   └── 02_qldt_ops/                # DỰ ÁN CON 2: VẬN HÀNH NỘI BỘ, KPI, CHẤM CÔNG & MAIL
│       ├── AGENTS.md               # Scoped rules cho SubAgent Ops
│       ├── kpi_monthly/            # Dashboard KPI tháng (1-5) + Lark SMTP Mail cá nhân (Dry-Run bắt buộc)
│       ├── timesheet_shortterm/    # Dashboard Chấm công ngắn hạn (từ TKB tổng) + Mail xác nhận công
│       ├── sandbox_adhoc/          # Hộp cát việc phát sinh theo YYYY-MM_<task>/
│       └── outputs/                # Chặn cứng trong .gitignore
│
└── loops/                          # Vòng lặp tự hành (0 Token AI)
    ├── daily_loop.py               # 12h10 & 16h15: LMS -> Gate -> Báo cáo ngày -> Lark
    └── monthly_loop.py             # Cuối tháng: Chốt Snapshot Tháng/Năm + Nháp KPI & Chấm công
```

---

## 2. Kiến trúc Đa Agent: Harness – Loop – Graph

### 2.1. Graph (4 Node phân quyền rạch ròi)
1. **Node 1 — `Data-Cleaner` (Tầng 0 Python, 0 token):** Quét LMS (read-only), đọc file Excel Master & TKB tổng (gồm mentor ngoài), chuẩn hóa tên/đơn vị, lọc KS23/tốt nghiệp, xuất `02_clean_shared/` & `03_contracts/`.
2. **Node 2 — `SubAgent BI` (`projects/01_rikkei_bi/`):** Chỉ đọc `03_contracts/` + `knowledge/domain_ptit.md` + `knowledge/domain_shortterm.md`. Dựng 4 dashboard chuẩn giáo dục sạch:
   - `00` Toàn cảnh Rikkei Education (có bộ lọc chuyển đổi **Tháng / Năm**).
   - `01` Hệ PTIT (`KS23 · KS24 · KS25 · KS26`, Đủ ĐK dự thi vs Dự báo cố định).
   - `02` Hệ Ngắn hạn (phân tách từng khóa học & từng lớp).
   - `03` Báo cáo ngày (AI-Report chuẩn form mẫu).
3. **Node 3 — `SubAgent Ops` (`projects/02_qldt_ops/`):** Chỉ đọc `03_contracts/` + `knowledge/domain_hr_kpi.md`. Quản lý:
   - Dashboard Đánh giá KPI hàng tháng + kịch bản gửi Lark Mail cá nhân.
   - Dashboard Chấm công hệ ngắn hạn (từ TKB tổng, gồm mentor ngoài) + gửi Mail xác nhận.
   - Hộp cát `sandbox_adhoc/` cho các công việc ngoài lề (Jaxtina, Bảo lãnh, Worklane...).
4. **Node 4 — `Harness Gate` (Trọng tài độc lập — `pytest` + kiểm định tĩnh):** Chạy bắt buộc trước khi xuất file hoặc gửi thông báo.

### 2.2. Harness (4 Cổng kiểm định bắt buộc)
- **G0 (Data Hygiene):** Kiểm tra đơn vị phần trăm (không lệch `0.5%` vs `50%`), trùng lặp, cột bắt buộc trên file TKB tổng / Master.
- **G1 (LMS FE Parity):** Quét tĩnh cấm tự viết công thức `> 0.20` hoặc tính CC/BT/EL ngoài `core/metrics/lms_fe.py`.
- **G2 (UI & Language Integrity):** `node --check` cho mọi `<script>`, cấm từ ngữ kỹ thuật/AI jargon trên giao diện BGĐ, kiểm tra số lớp & bất biến dự báo.
- **G3 (Mail & Privacy Safety):** Bắt buộc chạy `--dry-run` xuất bảng đối chiếu `(Họ tên | Email | Tiêu đề | File đính kèm | Tổng công/Điểm KPI)` để Trưởng phòng xác nhận trước khi gửi mail thật; cấm rò rỉ lương người khác vào bản gửi cá nhân.

### 2.3. Loop (2 Vòng lặp tự hành)
- **Daily Loop (`12h10` & `16h15` T2–T6):** `Node 1 → G0/G1 → Node 2 (Báo cáo ngày + BI) → G2 → Đẩy Lark AI-Report (chỉ khi có dữ liệu mới)`.
- **Monthly Loop (Cuối tháng):** `Node 1 (chốt snapshot tháng vào bi_monthly_history.json + làm sạch TKB tổng) → Node 2 (cập nhật biểu đồ Tháng/Năm) + Node 3 (dựng nháp KPI & Chấm công + Dry-Run Mail) → Human Approval → Gửi Lark Mail hàng loạt`.

---

## 3. Lộ trình Triển khai An toàn (4 Giai đoạn)
1. **Giai đoạn 1 — Khung Lõi & Hợp đồng dữ liệu (`data/ 3 tầng` + `knowledge/` + `projects/` + `.gitignore`):** Tạo cấu trúc thư mục mới, viết `AGENTS.md` scoped cho từng dự án con, chuyển `lms_fe` & `ptit_risk` làm lõi chung (giữ tương thích ngược để `Cap_Nhat_Bao_Cao.bat` chạy bình thường).
2. **Giai đoạn 2 — Nâng cấp Dự án con 1 (`01_rikkei_bi`):** Bổ sung kho lịch sử `bi_monthly_history.json` và **biểu đồ Toàn cảnh theo Tháng & Năm** trên `00_Cong_Bao_Cao_QLDT.html`, nối mượt vào `01 PTIT (KS23–KS26)`, `02 Hệ Ngắn hạn`, `03 Báo cáo ngày`.
3. **Giai đoạn 3 — Xây dựng Dự án con 2 (`02_qldt_ops`):**
   - Module **KPI hàng tháng** (Dashboard HTML + Lark Mail SMTP có `--dry-run`).
   - Module **Chấm công hệ ngắn hạn** (Parser đọc file TKB tổng gồm cả mentor ngoài + Dashboard HTML + Mail xác nhận có `--dry-run`).
   - Dọn & gom các đầu việc phát sinh (Jaxtina, Bảo lãnh, Worklane) vào `sandbox_adhoc/`.
4. **Giai đoạn 4 — Khóa Harness Gate G0–G3 & Nghiệm thu End-to-End:** Chạy toàn bộ test tự động, kiểm thử `--dry-run` gửi mail, và cập nhật `docs/DECISIONS.md` + `docs/STATUS.md`.
