# Quy tắc Dự án: Phân tích Chỉ số Đào tạo & KPI GV/TG (PTIT x Rikkei)

## 1. Đầu phiên / Cuối phiên & Kỷ luật Tiết kiệm Token
- **Đầu phiên**: chỉ đọc `docs/STATUS.md` (≤ 30 dòng). CẤM đọc tràn lan tài liệu/code hoặc chạy `Get-ChildItem -Recurse` quét thư mục khi chưa cần.
- **Khi viết nhận định / giao ban**: chỉ đọc duy nhất `output/<kỳ>/ai_digest.md` (≤ 5KB, đã gom đủ KS26 M1+M4, Excel KS25, Worklane và `dataAt`).
- **Khi gặp câu hỏi tra cứu lẻ (SV, Lớp, GV, Xuất Excel SV)**: chạy ngay **1 lệnh 0-scan** `uv run python -m pmo lookup "<tên/mã>" [--excel]` thay vì viết script Python mới hay đọc cả file JSON lớn vào context.
- **Cuối phiên**: cập nhật gọn `docs/STATUS.md`; quyết định kiến trúc/nghiệp vụ mới → ghi đúng **1 dòng** vào `docs/DECISIONS.md`.

## 2. Định tuyến Dữ liệu & Cache Tức thì (Zero-Scan Routing)
| Yêu cầu Prompt | Lệnh CLI / File Cache Chuẩn (Đọc thẳng, CẤM quét lại Excel/API thô) |
|---|---|
| Cập nhật chỉ số tuần / Giao ban | `uv run python -m pmo pipeline [--refresh] [--fast]` (tự dọn file & đồng bộ UI) → đọc `output/<kỳ>/ai_digest.md` |
| Danh mục báo cáo & Đồng bộ UI | Đọc `config/report_catalog.json` (0-scan); chạy `uv run python -m pmo theme-sync` để dọn rác & đồng bộ UI sáng |
| Tra cứu 1 SV / Xuất Excel hồ sơ SV | `uv run python -m pmo lookup "<Tên hoặc Mã SV>" --excel` (tự đọc `data/crm/students_360.json`, xuất chuẩn 11 cột `A..K`) |
| Tra cứu GV bộ môn / Lớp-Môn | `uv run python -m pmo lookup "<Tên GV hoặc Mã lớp>"` (đọc `config/registry_seed.json` + M1 hiện hành) |
| Build lại Cổng Tra cứu SV (`1,340` SV) | `uv run python -m pmo crm --build-only` (`data/crm/lms_k24_k25_cache.json` + `students_360.json`) |
| Kiểm toán Worklane & Lỗi GV/TG | Đọc `data/processed/worklane_audit_detailed.json` & `data/processed/november_2026_gvtg_violations.json` |
| Xếp lớp Tiếng Anh Jaxtina | Đối chiếu trong `output/02_Thong_Ke_Dot_Xuat_Theo_Task/Excel_Xlsx/01_Tieng_Anh_Jaxtina/` + `students_360.json` |

## 3. Mô hình PMO Data Hub & Phân công Model (Model Routing)
- **Script tính, AI nhận định**: AI không tự nhẩm CC/BT/EL, không sửa số đầu ra; viết `nhan_dinh.json` (khớp `dataAt`) và `tong_hop.md`.
- **Gate là trọng tài (`G0 · G1 · G2 · G4`)**: Gate FAIL ⇒ dừng ngay và báo lỗi theo `run_report.md`. Lỗi mới phát hiện ⇒ khóa thành test trong `tests/`.
- **Tách cấu hình**: Lớp-môn LMS tại `config/registry_seed.json`; Nhân sự & lịch nghỉ Worklane tại `config/worklane_roster.json`; bí mật tại `.env`.
- **Phân tầng Model**: **Tầng 0 (Pure Python, 0 token)** tính chỉ số, chạy Gate, `pmo lookup`, xuất Excel/HTML · **Tầng 1 (`flash`/`flash_lite`)** kiểm thử UI, tác vụ lặp · **Tầng 2 (`pro` Medium)** điều phối pipeline & nhận định · **Tầng 3 (`pro` High)** kiến trúc & nhân quả đa nguồn.

## 4. Cấu trúc Thư mục Chuẩn
- `.agents/` (`AGENTS.md`, `skills/`) · `config/` (`registry_seed.json`, `worklane_roster.json`) · `pmo/` (Core Engine, `crm/`, `lookup.py`, `gates/`) · `data/` (`inputs/`, `warehouse/<kỳ>/`, `crm/`, `processed/`) · `output/` (`01_Bao_Cao_Su_Dung_Thuong_Xuyen/`, `02_Thong_Ke_Dot_Xuat_Theo_Task/`, `2026-Wxx/` giữ 2 kỳ gần nhất) · `tests/` · `docs/` (`STATUS.md`, `DECISIONS.md`, `archive/`) · `legacy/`.

## 5. Chống Nhiễm Chéo Ngữ Cảnh & Cách Ly Nghiệp Vụ (Context Hygiene)
- **Tách bạch Học vụ (Đào tạo) vs Tài chính (Kế toán)**: Không trộn chung Công nợ/Thu phí/Đình chỉ học phí với Chuyên cần/BTVN/Xét thi. Khi chuyển mảng sang Kế toán ⇒ dùng Subagent riêng hoặc nhắc `/compact`.
- **Chuẩn hóa danh xưng vai trò**: `subject_lecturer` = **Giảng viên bộ môn** (chỉ lấy từ `config/registry_seed.json` theo `[className, courseCode]`) · `class_advisor` = **CVHT** · `finance_officer` = **Kế toán/Thu hồi nợ**. Cấm viết chung chung *"GV"* gây lẫn Giảng viên bộ môn và CVHT.
