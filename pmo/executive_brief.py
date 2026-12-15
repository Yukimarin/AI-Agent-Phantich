"""Sinh tự động bản tóm tắt điều hành siêu gọn `data/processed/executive_brief.md` (<= 3KB).

Mục tiêu:
- Cho phép AI đọc đúng 1 file duy nhất (<= 3KB, ~700 token) thay vì quét nhiều JSON lớn
  mỗi khi trả lời giao ban / nhận định tình hình đào tạo hàng ngày hoặc hàng tuần.
- Chạy hoàn toàn bằng Python (0 token AI), tự động gắn vào `daily_loop.py`.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from pmo.config import ROOT

OUT_BRIEF = ROOT / "data" / "processed" / "executive_brief.md"
MASTER_JSON = ROOT / "data" / "processed" / "rikkei_master_roster.json"
RISK_JSON = ROOT / "data" / "processed" / "ptit_risk_forecast.json"
ST_JSON = ROOT / "data" / "processed" / "shortterm_lms_snapshot.json"
DAILY_JSON = ROOT / "data" / "processed" / "daily_metrics_history.json"


def _load(p: Path) -> dict:
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def build_executive_brief() -> Path:
    master = _load(MASTER_JSON)
    risk = _load(RISK_JSON)
    st = _load(ST_JSON)
    daily = _load(DAILY_JSON)

    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    snap_date = risk.get("snapshotDate") or (sorted(daily.keys())[-1] if daily else "N/A")

    # 1. Toàn cảnh Rikkei Education
    enrolled = master.get("enrolledTotal", 0)
    ptit_tot = master.get("ptitTotal", 0)
    st_tot = master.get("shorttermTotal", 0)
    rec = master.get("lmsReconcile") or {}
    mismatch = rec.get("lmsActiveMasterInactive", 0)

    # 2. PTIT 20 lớp KS25 & KS26
    rs = risk.get("summary") or {}
    bc = risk.get("byCohort") or {}
    k25 = bc.get("KS25") or {}
    k26 = bc.get("KS26") or {}
    cls_fc = risk.get("classForecasts") or []
    bottom5 = cls_fc[:5]

    # Top lớp vắng CC > 20% từ daily snapshot mới nhất
    red_cc = []
    if daily and snap_date in daily:
        items = daily[snap_date].values() if isinstance(daily[snap_date], dict) else daily[snap_date]
        red_cc = sorted(
            [r for r in items if float(r.get("cc") or 0) > 20.0],
            key=lambda x: -float(x.get("cc") or 0),
        )[:5]

    # 3. Hệ Ngắn hạn
    st_classes = st.get("classes") or []
    st_red = sum(1 for c in st_classes if str(c.get("badge") or "").upper() in ("RED", "BÁO ĐỘNG"))
    st_amb = sum(1 for c in st_classes if str(c.get("badge") or "").upper() in ("AMBER", "ĐÔN ĐỐC"))
    st_grn = sum(1 for c in st_classes if str(c.get("badge") or "").upper() in ("GREEN", "CHUẨN MỰC"))
    st_hv = st.get("totalStudents", 0)

    lines = [
        f"# TÓM TẮT ĐIỀU HÀNH ĐÀO TẠO — RIKKEI EDUCATION (Snapshot {snap_date})",
        f"> Tự sinh: {now_str} · Nguồn chuẩn 1 file cho giao ban & nhận định (0-scan)",
        "",
        "## 1. Toàn cảnh Quy mô & Độ sạch Dữ liệu",
        f"- **Tổng đã nhập học:** `{enrolled:,}` HV (**Hệ PTIT:** `{ptit_tot:,}` · **Hệ Ngắn hạn:** `{st_tot:,}` · `20` khóa ngắn hạn).",
        f"- **Lệch trạng thái Học vụ (Master vs LMS PTIT):** `{mismatch}` SV đang mở trên LMS nhưng Hồ sơ đã ngừng/chuyển.",
        "",
        f"## 2. Hệ Dài hạn PTIT — {risk.get('activeClassCount', 0)} Lớp Đang học ({risk.get('totalStudents', 0)} SV · Dự báo v2 MAE ~6,5%)",
        f"- **Chung KS25 & KS26:** Đủ ĐK thi `{rs.get('eligPct', 0):.1f}%` · **Dự báo qua môn `{rs.get('passForecastPct', 0):.1f}%`** (An toàn `{rs.get('green', 0)}` · Cần kèm `{rs.get('amber', 0)}` · Nguy cơ cao `{rs.get('red', 0)}`).",
        f"- **KS25 (`{k25.get('classes', 0)}` lớp · `{k25.get('total', 0)}` SV — IT-301 & DA301):** Đủ ĐK `{k25.get('eligPct', 0):.1f}%` · Dự báo qua môn **`{k25.get('passForecastPct', 0):.1f}%`**.",
        f"- **KS26 (`{k26.get('classes', 0)}` lớp · `{k26.get('total', 0)}` SV — IT216-K26 & MKT101):** Đủ ĐK `{k26.get('eligPct', 0):.1f}%` · Dự báo qua môn **`{k26.get('passForecastPct', 0):.1f}%`**.",
        "- **KS24 OJT & ĐGNL:** `169` SV (`5` lớp HN/HCM) · Đạt thực chất Junior+Fresher `112/169` (`66,3%`) · Hạ bậc sau PV `67,9%` HN.",
        "",
        "### Top 5 Lớp Dự báo Qua môn Thấp nhất (Ưu tiên Can thiệp)",
    ]
    for c in bottom5:
        lines.append(
            f"- `{c['className']}` ({c['courseCode']}, {c['total']} SV): Đủ ĐK `{c['eligPct']:.1f}%` · Dự báo **`{c['passForecastPct']:.1f}%`** (Đỏ `{c['red']}`, Vàng `{c['amber']}`)"
        )

    if red_cc:
        lines.append("")
        lines.append("### Top Lớp Vắng Chuyên cần > 20% (Báo cáo Ngày)")
        for r in red_cc:
            lines.append(f"- `{r['className']}` ({r['courseCode']}): Vắng CC **`{float(r['cc']):.1f}%`** · Thiếu BT `{float(r.get('bt') or 0):.1f}%`")

    lines.extend([
        "",
        f"## 3. Hệ Ngắn hạn — {len(st_classes)} Lớp Đang mở ({st_hv} HV LMS · {st.get('totalMentors', 0)} Mentor)",
        f"- **Phân tầng sức khỏe:** `{st_red}` Đỏ · `{st_amb}` Vàng · `{st_grn}` Xanh · `{max(0, len(st_classes) - st_red - st_amb - st_grn)}` lớp TKB mới (`FE-K5`, `FE-K6`).",
        "- **Tải vận hành quy đổi (chuẩn HR):** `31,1` lớp quy đổi (chia 2 nhân sự Ngắn hạn, định mức `15` lớp QĐ / `220` HV).",
    ])

    content = "\n".join(lines).strip() + "\n"
    OUT_BRIEF.parent.mkdir(parents=True, exist_ok=True)
    OUT_BRIEF.write_text(content, encoding="utf-8")
    print(f"OK: {OUT_BRIEF} ({len(content.encode('utf-8')):,} bytes)")
    return OUT_BRIEF


if __name__ == "__main__":
    build_executive_brief()
