"""Regression Harness Gate: Khóa chất lượng 3 cổng QLCL (00/01/02), Dự báo v2 & executive_brief.md.

Chạy 0-token trong ~3 giây sau mỗi lần cập nhật để ngăn triệt để:
- Lỗi cú pháp JS làm đơ tab trình duyệt (`node --check`)
- Lọt lớp cũ / lớp ngoại ngữ (`ENG/JPN/CSSV/RL`) vào Tab 04 PTIT
- Trượt công thức Dự báo Qua môn v2 (khóa các bất biến đã kiểm chứng MAE ~6,5%)
- Rò rỉ từ ngữ kỹ thuật / AI jargon lên giao diện trình BGĐ
- Phình dung lượng `executive_brief.md` (> 3.5 KB)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HTML_DIR = ROOT / "output" / "01_rikkei_bi"
RISK_JSON = ROOT / "data" / "processed" / "ptit_risk_forecast.json"
BRIEF_MD = ROOT / "data" / "processed" / "executive_brief.md"

PORTAL_FILES = [
    HTML_DIR / "00_Cong_Bao_Cao_QLDT.html",
    HTML_DIR / "01_He_Dai_Han_PTIT.html",
    HTML_DIR / "02_He_Ngan_Han.html",
]

FORBIDDEN_UI_TERMS = [
    "PMO Data Hub",
    "Gates G0",
    "Snapshot M1",
    "vibe-coding",
    "codebase",
    "Zero-Scroll",
    "Health Score",
    "<iframe",
]


@pytest.mark.parametrize("html_path", PORTAL_FILES, ids=lambda p: p.name)
def test_portal_html_valid_js_and_clean_language(html_path: Path):
    assert html_path.exists(), f"Thiếu file cổng báo cáo: {html_path}"
    content = html_path.read_text(encoding="utf-8-sig")
    assert len(content) > 10_000, f"File quá nhỏ bất thường: {html_path.name}"

    low = content.lower()
    found_bad = [w for w in FORBIDDEN_UI_TERMS if w.lower() in low]
    assert not found_bad, f"{html_path.name} chứa từ ngữ/thẻ bị cấm: {found_bad}"

    if shutil.which("node"):
        scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", content, re.S)
        inline_js = "\n".join(s for s in scripts if s.strip())
        if inline_js.strip():
            tmp = Path(tempfile.gettempdir()) / f"harness_{html_path.stem}.js"
            tmp.write_text(inline_js, encoding="utf-8")
            res = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
            assert res.returncode == 0, f"Lỗi cú pháp JS trong {html_path.name}:\n{res.stderr}"


def test_ptit_forecast_v2_exact_active_classes_and_invariants():
    assert RISK_JSON.exists(), "Thiếu cache data/processed/ptit_risk_forecast.json"
    d = json.loads(RISK_JSON.read_text(encoding="utf-8"))
    cfs = d.get("classForecasts") or []

    # 1. Đúng 20 lớp KS25 & KS26 đang có môn học, không lọt lớp rác/ngoại ngữ
    assert len(cfs) == 20, f"Kỳ vọng đúng 20 lớp đang học, thực tế: {len(cfs)}"
    for c in cfs:
        cname = c["className"].upper()
        assert not any(tok in cname for tok in ("ENG", "JPN", "CSSV", "RL", "BẢO LƯU", "RGS")), (
            f"Lọt lớp không hợp lệ vào Tab 04: {c['className']}"
        )

    # 2. Khóa bất biến hiệu chuẩn v3.1 (MAE = 4.08% cuối môn; chống tụt ảo đầu môn & chống lệch sĩ số)
    by_name = {c["className"]: c for c in cfs}
    hist_all = json.loads((ROOT / "data" / "processed" / "daily_metrics_history.json").read_text(encoding="utf-8"))
    latest_hist = hist_all[sorted(hist_all.keys())[-1]]
    for c in cfs:
        k = f"{c['className']}|{c['courseCode']}"
        if k in latest_hist:
            assert c["total"] == latest_hist[k]["total"], (
                f"{k}: lệch sĩ số dự báo ({c['total']}) vs LMS live ({latest_hist[k]['total']})"
            )
    assert by_name["HN-KS26-CNTT3"]["passForecastPct"] >= 85.0, (
        "HN-KS26-CNTT3 (CC=0%, BT=0%, mới đầu môn) không được bị ép tụt ảo dưới 85% vì R-point tạm <80"
    )
    assert by_name["HN-KS26-CNTT3"]["passForecastPct"] > by_name["HN-KS26-CNTT4"]["passForecastPct"], (
        "HN-KS26-CNTT3 (lịch sử >95%, CC=0%) phải có dự báo cao hơn HN-KS26-CNTT4"
    )
    assert by_name["HN-KS26-CNTT4"]["total"] == 20, "HN-KS26-CNTT4 phải khớp đúng 20 SV live từ LMS"
    assert 60.0 <= d["byCohort"]["KS25"]["passForecastPct"] <= 85.0
    assert 80.0 <= d["byCohort"]["KS26"]["passForecastPct"] <= 96.0


def test_forecast_v31_separates_locked_ineligible_vs_recoverable_rpoint():
    """Khóa vĩnh viễn lỗi đánh 0% oan cho SV đầu môn chỉ hụt nhẹ R-point (<80)."""
    from pmo.metrics.ptit_risk import _predict_student_pass_calibrated

    # 1. Cuối môn đã khóa danh sách thi (rpoint_locked=True) + không đủ ĐK -> 0.0%
    p_locked, _ = _predict_student_pass_calibrated(
        cohort="KS26", course_code="IT103A-K26", att_val=5.0, hw_miss_val=5.0,
        curr_elig=False, hist_pass_rate=0.95, mult_env=1.0, is_inactive=False,
        rpoint=78.0, rpoint_locked=True,
    )
    assert p_locked == 0.0

    # 2. Đầu môn chưa khóa (rpoint_locked=False), vắng 2.2%, R-point=78.26 -> KHÔNG được về 0%
    p_early, _ = _predict_student_pass_calibrated(
        cohort="KS26", course_code="IT103A-K26", att_val=2.2, hw_miss_val=8.7,
        curr_elig=False, hist_pass_rate=0.95, mult_env=1.0, is_inactive=False,
        rpoint=78.26, rpoint_locked=False,
    )
    assert p_early >= 80.0, f"SV đầu môn chỉ hụt 1.74đ R-point phải >= 80%, thực tế: {p_early}%"

    # 3. Vắng > 20% tổng số buổi (không thể cứu) -> 0.0% ngay cả khi chưa khóa
    p_abs25, _ = _predict_student_pass_calibrated(
        cohort="KS26", course_code="IT103A-K26", att_val=25.0, hw_miss_val=0.0,
        curr_elig=False, hist_pass_rate=0.95, mult_env=1.0, is_inactive=False,
        rpoint=75.0, rpoint_locked=False,
    )
    assert p_abs25 == 0.0


def test_executive_brief_exists_and_compact():
    assert BRIEF_MD.exists(), "Thiếu file tóm tắt 0-scan data/processed/executive_brief.md"
    size_bytes = BRIEF_MD.stat().st_size
    assert 300 <= size_bytes <= 4096, f"executive_brief.md nên gọn <= 4KB, hiện tại: {size_bytes} bytes"


def test_daily_loop_uses_official_lms_fe_single_source_of_truth():
    """Khóa vĩnh viễn lỗi tự chế công thức CC/BT/EL (> 0.20) trong daily_loop.py — bắt buộc gọi pmo.metrics.lms_fe."""
    src = (ROOT / "pmo" / "loops" / "daily_loop.py").read_text(encoding="utf-8")
    assert "from pmo.metrics.lms_fe import" in src and "calc_all_metrics(" in src, (
        "daily_loop.py bắt buộc phải gọi calc_all_metrics() từ pmo.metrics.lms_fe (nguồn duy nhất khớp LMS FE)"
    )
    assert "> 0.20" not in src and "elearningLateCount > 3" not in src, (
        "Phát hiện công thức tự chế sai đơn vị (> 0.20) trong daily_loop.py!"
    )


def test_overview_has_monthly_yearly_trend_and_clean_dist():
    ov = (HTML_DIR / "00_Cong_Bao_Cao_QLDT.html").read_text(encoding="utf-8-sig")
    assert "chTrendMonthlyYearly" in ov, "00_Cong_Bao_Cao_QLDT.html phải có biểu đồ xu hướng Tháng/Năm"
    assert 'data-granularity="month"' in ov and 'data-granularity="year"' in ov
    for name in ("index.html", "00_Cong_Bao_Cao_QLDT.html", "01_He_Dai_Han_PTIT.html", "02_He_Ngan_Han.html", "live_data.json"):
        assert (HTML_DIR / name).exists(), f"Thiếu file BI sạch trong output/01_rikkei_bi/: {name}"
    if shutil.which("node"):
        for name in ("index.html", "01_He_Dai_Han_PTIT.html", "02_He_Ngan_Han.html"):
            c = (HTML_DIR / name).read_text(encoding="utf-8")
            scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", c, re.S)
            js = "\n".join(s for s in scripts if s.strip())
            tmp = Path(tempfile.gettempdir()) / f"harness_bi_{name}.js"
            tmp.write_text(js, encoding="utf-8")
            res = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
            assert res.returncode == 0, f"Lỗi cú pháp JS trong output/01_rikkei_bi/{name}:\n{res.stderr}"
