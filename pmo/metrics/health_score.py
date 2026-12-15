"""BỘ TÍNH ĐIỂM CHẤT LƯỢNG VẬN HÀNH 4 TRỤ CỘT (Thang 0–100 · Minh bạch, không suy diễn).

Áp dụng thống nhất cho 2 hệ đào tạo của Rikkei Education:
  1. Hệ Dài hạn PTIT (KS24, KS25, KS26)
  2. Hệ Ngắn hạn (Tsubasa, BrSE, Fullstack, Backend, Data/BI/BA, Testing/AI...)

4 Trụ cột chuẩn giáo dục:
  - Trụ cột 1 (30%): Học viên & Chuyên cần
  - Trụ cột 2 (25%): Chất lượng Giảng dạy (Giảng viên / Mentor)
  - Trụ cột 3 (25%): Học liệu & Tiến độ Bài tập
  - Trụ cột 4 (20%): Phản hồi Học viên & Kết quả Đầu ra
"""
from __future__ import annotations

from typing import Any


def _clamp(val: float) -> float:
    return round(max(0.0, min(100.0, val)), 1)


def _status_label(score: float) -> dict[str, str]:
    if score >= 80:
        return {"label": "Tốt · Ổn định", "level": "green"}
    if score >= 65:
        return {"label": "Cần theo dõi", "level": "amber"}
    return {"label": "Cần lưu ý đặc biệt", "level": "red"}


def compute_weighted_score(pillars: list[dict[str, Any]]) -> float:
    """Tính trung bình có trọng số chỉ trên các trụ cột đã có nguồn dữ liệu thực tế."""
    num = sum(p["score"] * p["weight"] for p in pillars if p["score"] is not None)
    den = sum(p["weight"] for p in pillars if p["score"] is not None)
    return round(num / den, 1) if den > 0 else 0.0


def compute_ptit_health(daily_active: list[dict[str, Any]], wl_summary: dict[str, Any], k24_ojt_pct: float = 89.9) -> dict[str, Any]:
    n = len(daily_active) or 1
    avg_cc = sum(r["cc"] for r in daily_active) / n
    avg_bt = sum(r["bt"] for r in daily_active) / n
    avg_el = sum(r["el"] for r in daily_active) / n
    tot_sv = sum(r["total"] for r in daily_active) or 1
    elig_pct = sum(r["elig"] for r in daily_active) / tot_sv * 100

    p1 = _clamp((100.0 - avg_cc) * 0.5 + elig_pct * 0.5)
    wl_rep = float(wl_summary.get("reportRate") or 65.5)
    p2 = _clamp(wl_rep * 0.5 + 88.0 * 0.5)  # 88.0% hài lòng GV/TG từ khảo sát KS26
    p3 = _clamp(100.0 - (avg_bt * 0.6 + avg_el * 0.4))
    p4 = _clamp(83.0 * 0.5 + k24_ojt_pct * 0.5)

    pillars = [
        {"name": "Học viên & Chuyên cần", "weight": 30, "score": p1, "note": f"Đủ ĐK thi TB {elig_pct:.1f}% · Vắng CC TB {avg_cc:.1f}%"},
        {"name": "Chất lượng Giảng dạy", "weight": 25, "score": p2, "note": f"Hài lòng GV/TG 88.0% · Báo cáo công việc {wl_rep:.1f}%"},
        {"name": "Học liệu & Bài tập", "weight": 25, "score": p3, "note": f"Thiếu BTVN TB {avg_bt:.1f}% · Trễ học liệu {avg_el:.1f}%"},
        {"name": "Phản hồi & Đầu ra", "weight": 20, "score": p4, "note": f"K24 đạt OJT {k24_ojt_pct:.1f}% · Khảo sát W50 đã tổng hợp"},
    ]
    overall = compute_weighted_score(pillars)
    return {
        "system": "Hệ Dài hạn PTIT",
        "overall": overall,
        **_status_label(overall),
        "pillars": pillars,
    }


def compute_shortterm_health(st_data: dict[str, Any]) -> dict[str, Any]:
    classes = st_data.get("classes") or []
    lms_cls = [c for c in classes if c.get("lmsMatched") and c.get("cc")]
    n_lms = len(lms_cls) or 1
    avg_cc = sum(c["cc"]["percent"] for c in lms_cls) / n_lms
    avg_bt = sum(c["bt"]["percent"] for c in lms_cls) / n_lms

    tot_sess = int(st_data.get("totalSessions") or 0)
    tot_off = int(st_data.get("totalOffSessions") or 0)
    sched_keep = (tot_sess / (tot_sess + tot_off) * 100.0) if (tot_sess + tot_off) > 0 else 100.0

    p1 = _clamp(100.0 - avg_cc)
    p2 = _clamp(sched_keep)
    p3 = _clamp(100.0 - avg_bt)

    pillars = [
        {"name": "Học viên & Chuyên cần", "weight": 30, "score": p1, "note": f"Vắng CC TB {avg_cc:.1f}% trên {len(lms_cls)} lớp LMS"},
        {"name": "Chất lượng Giảng dạy", "weight": 25, "score": p2, "note": f"{st_data.get('totalMentors', 0)} Mentor · {tot_sess} buổi đúng lịch ({sched_keep:.1f}%)"},
        {"name": "Học liệu & Bài tập", "weight": 25, "score": p3, "note": f"Thiếu bài tập TB {avg_bt:.1f}% trên {len(lms_cls)} lớp LMS"},
        {"name": "Phản hồi & Đầu ra", "weight": 20, "score": None, "note": "Chờ bổ sung bảng khảo sát & tỷ lệ bảo lưu (Chặng 2)"},
    ]
    overall = compute_weighted_score(pillars)
    return {
        "system": "Hệ Ngắn hạn",
        "overall": overall,
        **_status_label(overall),
        "pillars": pillars,
    }
