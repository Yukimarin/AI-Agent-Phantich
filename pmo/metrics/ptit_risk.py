"""PTIT RISK CLASSIFICATION & PASS FORECAST ENGINE (Pure Python — 0 Token).

Tính toán chuẩn 3 tầng cảnh báo sớm (An toàn · Cần kèm sát · Nguy cơ rất cao) và
tỷ lệ dự báo qua môn cho ĐÚNG 20 LỚP KS25 & KS26 HIỆN TẠI ĐANG CÓ MÔN HỌC TRÊN HỆ THỐNG:
- KS25 (10 lớp · 422 SV): 8 lớp CNTT (IT-301) + 2 lớp QTKD (DA301)
- KS26 (10 lớp · 370 SV): 6 lớp CNTT (IT216-K26) + 4 lớp QTKD (MKT101)

Nguồn dữ liệu đồng bộ 100% với Báo cáo Ngày trên LMS:
1. Danh sách & chỉ số live 20 lớp đang học (`data/processed/daily_metrics_history.json`)
2. Chi tiết vi phạm & ĐK thi KS25 (`data/processed/ks25_lms_current_courses.json`)
3. Chi tiết từng SV KS26 CNTT (`data/warehouse/<kỳ>/raw/lms/*.json`)
4. Hồ sơ sinh viên & Tình trạng học vụ (`data/crm/students_360.json`, Hồ sơ Master)
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

import openpyxl

from pmo.config import ROOT
from pmo.warehouse import current_period

MASTER_XLSX = ROOT / "data" / "inputs" / "Quan_ly_hoc_vien_Rikkei_Education.xlsx"
COURSE_META = ROOT / "data" / "inputs" / "course_metadata.json"
DAILY_HIST = ROOT / "data" / "processed" / "daily_metrics_history.json"
KS25_CURR = ROOT / "data" / "processed" / "ks25_lms_current_courses.json"
OUT_CACHE = ROOT / "data" / "processed" / "ptit_risk_forecast.json"
BASELINE_LOCK_FILE = ROOT / "config" / "pass_forecast_baseline_lock.json"

# Tham số hiệu chuẩn v4.0 (R-Point Bayesian LOCO Backtest trên 140 lớp KS25 & KS26: KS25_CNTT MAE=7.7%, KS25_QTKD MAE=6.0%, KS26_QTKD MAE=3.8%)
# COURSE_PRIOR_MAP: Xác suất đỗ có điều kiện P(pass | R-point >= 80) thực tế theo lịch sử PTIT (không trừ kép không đủ ĐK)
COURSE_PRIOR_MAP = {
    "IT-301": 0.88,      # Cấu trúc DL & GT (KS25 CNTT: thực tế P(pass | RP>=80) = 88.0%)
    "DA301": 0.95,       # AI Agent QTKD (KS25 QTKD: thực tế P(pass | RP>=80) = 95.5%)
    "IT103A-K26": 0.93,  # Phát triển giao diện web (HTML/CSS — KS26 CNTT)
    "IT216-K26": 0.93,   # Thiết kế Giao diện Web / UI-UX (KS26 CNTT)
    "MKT101": 0.96,      # Digital Marketing (KS26 QTKD: MAN101/SSK103 ~95–96%)
}
COURSE_CDC_MAP = {
    "IT-301": 1.50,
    "DA301": 1.15,
    "IT103A-K26": 1.25,
    "IT216-K26": 1.20,
    "MKT101": 1.05,
}
EXCLUDE_HIST_PREFIXES = ("ENG205", "ENG305", "JPN205", "ENG105", "JPN105", "ENG", "JPN")


def _student_hist_pass_rate(s360_rec: dict[str, Any], cohort: str) -> float:
    """Tính tỷ lệ đỗ lịch sử sạch của riêng sinh viên (loại ngoại ngữ, học lại RETAKE/RL và môn khóa cũ treo pass=0)."""
    courses = s360_rec.get("courses") or []
    passed = []
    for c in courses:
        cc = str(c.get("courseCode") or "").strip().upper()
        if not cc or cc.startswith(EXCLUDE_HIST_PREFIXES):
            continue
        if "RETAKE" in cc or "RL" in cc:
            continue
        if cohort == "KS25" and ("K24" in cc or "K23" in cc):
            continue
        if cohort == "KS26" and ("K25" in cc or "K24" in cc or "K23" in cc):
            continue
        if c.get("pass") in (0, 1):
            passed.append(int(c["pass"]))
    if len(passed) >= 2:
        return sum(passed) / len(passed)
    return 0.90 if cohort == "KS26" else 0.82


def _load_calibration_params() -> dict[str, dict[str, float]]:
    if COURSE_META.exists():
        try:
            meta = json.loads(COURSE_META.read_text(encoding="utf-8"))
            return meta.get("calibration_params", {})
        except Exception:
            pass
    return {}


def _predict_student_pass_calibrated(
    *,
    cohort: str,
    course_code: str,
    att_val: float,
    hw_miss_val: float,
    curr_elig: bool | None,
    hist_pass_rate: float,
    mult_env: float,
    is_inactive: bool,
    rpoint: float | None = None,
    rpoint_locked: bool = False,
) -> tuple[float, float]:
    """Mô hình dự báo hiệu chuẩn v4.0 (R-Point Bayesian — LOCO Backtest 140 lớp KS25 & KS26).

    Nguyên lý xác suất có điều kiện P(pass) = P(đủ ĐK thi) * P(pass | đủ ĐK thi):
      1. Cấm thi KHÔNG THỂ GỠ (0%): Đã nghỉ/bảo lưu, hoặc (vắng >20% & không đủ ĐK), hoặc đã khóa danh sách thi (`rpoint_locked=True`) mà `curr_elig=False`.
      2. Tạm dưới 80đ R-point khi môn ĐANG HỌC (`rpoint_locked=False`, `att <= 20%`): giảm mượt theo độ hụt R-point (`gap = max(0, 80 - rpoint)`).
      3. Đủ ĐK thi (`curr_elig=True` hoặc `rpoint >= 80`): phối hợp `P(pass | RP>=80)` của môn (65%) + lịch sử sạch của SV (25%) + kỷ luật học tập (10%), không trừ kép `mult_env`.
    """
    prior_elig = COURSE_PRIOR_MAP.get(course_code, 0.90)
    att_score = max(0.0, min(1.0, (100.0 - float(att_val)) / 100.0))
    hw_score = max(0.0, min(1.0, (100.0 - float(hw_miss_val)) / 100.0))
    disc = 0.60 * att_score + 0.40 * hw_score

    if cohort == "KS25":
        base_prob = (0.65 * prior_elig + 0.25 * hist_pass_rate + 0.10 * disc) * mult_env
    else:
        base_prob = (0.50 * prior_elig + 0.15 * hist_pass_rate + 0.35 * disc) * mult_env

    # Phạt nhẹ khi thiếu BTVN nặng (>20%) thay vì cắt cứng về 0%
    if hw_miss_val > 20.0:
        base_prob *= max(0.75, 1.0 - (float(hw_miss_val) - 20.0) * 0.004)

    p_old_pct = min(98.5, max(0.0, base_prob * 100.0))

    # 1. Cấm thi không thể gỡ -> 0% (không đánh 0% oan cho SV vẫn đang examEligible=True)
    hard_inelig = (
        bool(is_inactive)
        or (float(att_val) > 20.0 and curr_elig is not True)
        or (bool(rpoint_locked) and curr_elig is False)
    )
    if hard_inelig:
        p_new_pct = 0.0
    elif curr_elig is False:
        # 2. Môn đang học (chưa khóa danh sách thi) & vắng <= 20%: giảm theo đường cong R-point thực nghiệm PTIT
        if rpoint is not None:
            rp = float(rpoint)
            gap = max(0.0, 80.0 - rp)
            if cohort == "KS25":
                # KS25 giữa môn: thực nghiệm RP 70–79 đỗ ~28–45%, <70 đỗ ~12–25%
                if rp >= 75.0:
                    recover_factor = max(0.55, 0.80 - gap * 0.05)
                elif rp >= 70.0:
                    recover_factor = max(0.35, 0.55 - (75.0 - rp) * 0.04)
                else:
                    recover_factor = max(0.15, 0.30 - (70.0 - rp) * 0.012)
            else:
                # KS26 đầu môn: hụt nhẹ 1–5đ R-point (RP >= 75) vẫn gỡ tốt; hụt sâu (<70) giảm mạnh
                if rp >= 75.0:
                    recover_factor = max(0.85, 1.0 - gap * 0.025)
                elif rp >= 70.0:
                    recover_factor = max(0.50, 0.80 - (75.0 - rp) * 0.06)
                else:
                    recover_factor = max(0.20, 0.45 - (70.0 - rp) * 0.015)
        else:
            recover_factor = 0.85 if float(att_val) <= 15.0 else 0.50
        p_new_pct = min(98.5, max(0.0, base_prob * recover_factor * 100.0))
    else:
        p_new_pct = min(98.5, max(0.0, base_prob * 100.0))

    return round(p_new_pct, 1), round(p_old_pct, 1)

INACTIVE_MASTER_STATUSES = {
    "bảo lưu",
    "bỏ học",
    "nghỉ học có thời hạn",
    "đình chỉ học",
}


def _norm_name(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or "").strip().lower()))


def _load_master_ptit_status_map() -> tuple[dict[str, str], dict[str, str]]:
    """Trả về (by_code, by_name) -> tình trạng học vụ gốc từ File Master cho SV PTIT Đã nhập học."""
    by_code: dict[str, str] = {}
    by_name: dict[str, str] = {}
    if not MASTER_XLSX.exists():
        return by_code, by_name
    wb = openpyxl.load_workbook(MASTER_XLSX, read_only=True, data_only=True)
    ws = wb["Student"]
    ws.reset_dimensions()
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return by_code, by_name
    headers = [str(h).strip() if h is not None else "" for h in rows[0]]
    idx = {h: i for i, h in enumerate(headers)}

    def _get(r, name: str) -> str:
        i = idx.get(name, -1)
        return str(r[i]).strip() if 0 <= i < len(r) and r[i] is not None else ""

    for r in rows[1:]:
        if _get(r, "Tình trạng nhập học") != "Đã nhập học":
            continue
        if "PTIT" not in _get(r, "Loại hình khóa học").upper():
            continue
        st = _get(r, "Tình trạng học viên") or "Đang theo học"
        code = _get(r, "Mã học viên/ sinh viên").upper()
        name = _norm_name(_get(r, "Họ và tên học viên"))
        if code:
            by_code[code] = st
        if name:
            by_name[name] = st
    return by_code, by_name


def _load_active_classes() -> tuple[str, dict[str, dict[str, Any]]]:
    """Đọc đúng 20 lớp KS25 & KS26 đang có môn học trên LMS từ snapshot mới nhất."""
    if not DAILY_HIST.exists():
        return "", {}
    hist = json.loads(DAILY_HIST.read_text(encoding="utf-8"))
    dates = sorted(hist.keys())
    if not dates:
        return "", {}
    latest = dates[-1]
    raw = hist[latest]
    items = raw.values() if isinstance(raw, dict) else raw
    active: dict[str, dict[str, Any]] = {}
    for r in items:
        cname = str(r.get("className") or "").strip()
        coh = str(r.get("cohort") or "").strip().upper()
        blk = str(r.get("block") or "").strip().upper()
        if not cname or coh not in ("KS25", "KS26") or blk == "NGOAI_NGU":
            continue
        campus = "HCM" if cname.upper().startswith("HCM") else "HN"
        major = blk or ("QTKD" if "QTKD" in cname.upper() else "CNTT")
        total = int(r.get("total") or 0)
        elig = int(r.get("elig") if r.get("elig") is not None else total)
        active[cname] = {
            "cohort": coh,
            "major": major,
            "campus": campus,
            "className": cname,
            "courseCode": str(r.get("courseCode") or ""),
            "total": total,
            "elig": elig,
            "eligPct": round(elig * 100.0 / total, 1) if total else 0.0,
            "cc": float(r.get("cc") or 0.0),
            "bt": float(r.get("bt") or 0.0),
            "el": float(r.get("el") or 0.0),
        }
    return latest, active


def _load_ks26_cntt_raw() -> dict[str, list[dict[str, Any]]]:
    """Đọc danh sách từng SV của 6 lớp KS26 CNTT — ưu tiên cache live mới nhất (IT103A-K26), fallback warehouse."""
    live_path = ROOT / "data" / "processed" / "ks26_cntt_live_students.json"
    if live_path.exists():
        try:
            live = json.loads(live_path.read_text(encoding="utf-8"))
            by_class_live: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for cls_name, cinfo in (live.get("classes") or {}).items():
                ccode = cinfo.get("courseCode") or ""
                for s in cinfo.get("students") or []:
                    code = str(s.get("studentCode") or "").strip().upper()
                    if not code:
                        continue
                    lrn = s.get("learning") or {}
                    rp = lrn.get("rpoint") or {}
                    abs_rate = lrn.get("absenceRate")
                    if abs_rate is None:
                        abs_rate = (s.get("absence") or {}).get("rate")
                    hw_miss = lrn.get("homeworkMissingRate")
                    if hw_miss is None:
                        hw_rate = (s.get("homework") or {}).get("rate")
                        hw_miss = round(100.0 - float(hw_rate), 1) if hw_rate is not None else 0.0
                    rp_score = rp.get("totalScore") if rp.get("totalScore") is not None else rp.get("total")
                    by_class_live[cls_name].append({
                        "code": code,
                        "fullName": str(s.get("fullName") or "").strip(),
                        "className": cls_name,
                        "courseCode": ccode,
                        "absRate": round(float(abs_rate or 0.0), 1),
                        "hwMissingRate": round(float(hw_miss or 0.0), 1),
                        "rpoint": float(rp_score) if rp_score is not None else None,
                        "rpointLocked": bool(rp.get("isLocked")),
                        "examEligible": rp.get("examEligible"),
                    })
            if by_class_live:
                return by_class_live
        except Exception:
            pass

    period = current_period()
    wh = ROOT / "data" / "warehouse" / period
    sm_path = wh / "student_metrics.json"
    raw_dir = wh / "raw" / "lms"
    if not sm_path.exists() or not raw_dir.exists():
        return {}
    sm = json.loads(sm_path.read_text(encoding="utf-8"))
    target_cids = {
        r["courseClassId"]: (r["className"], r["courseCode"])
        for r in sm
        if r.get("courseCode") == "IT216-K26" and r.get("courseClassId")
    }
    by_class: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for fp in raw_dir.glob("*.json"):
        if fp.name.startswith("registry_"):
            continue
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        cid = (d.get("courseClass") or {}).get("courseClassId")
        if cid not in target_cids:
            continue
        cls_name, ccode = target_cids[cid]
        for s in d.get("students") or []:
            code = str(s.get("studentCode") or "").strip().upper()
            if not code:
                continue
            lrn = s.get("learning") or {}
            rp = lrn.get("rpoint") or {}
            abs_rate = lrn.get("absenceRate")
            if abs_rate is None:
                abs_rate = (s.get("absence") or {}).get("rate")
            hw_miss = lrn.get("homeworkMissingRate")
            if hw_miss is None:
                hw_rate = (s.get("homework") or {}).get("rate")
                hw_miss = round(100.0 - float(hw_rate), 1) if hw_rate is not None else 0.0
            by_class[cls_name].append({
                "code": code,
                "fullName": str(s.get("fullName") or "").strip(),
                "className": cls_name,
                "courseCode": ccode,
                "absRate": round(float(abs_rate or 0.0), 1),
                "hwMissingRate": round(float(hw_miss or 0.0), 1),
                "rpoint": rp.get("total"),
                "examEligible": rp.get("examEligible"),
            })
    return by_class


def _load_ks25_live_raw() -> dict[str, list[dict[str, Any]]]:
    """Đọc danh sách từng SV live của 10 lớp KS25 (IT-301 / DA301) từ cache daily_loop (khớp 100% LMS live)."""
    live_path = ROOT / "data" / "processed" / "ks25_live_students.json"
    if not live_path.exists():
        return {}
    try:
        live = json.loads(live_path.read_text(encoding="utf-8"))
        by_class_live: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for cls_name, cinfo in (live.get("classes") or {}).items():
            ccode = cinfo.get("courseCode") or ""
            for s in cinfo.get("students") or []:
                code = str(s.get("studentCode") or "").strip().upper()
                if not code:
                    continue
                lrn = s.get("learning") or {}
                rp = lrn.get("rpoint") or {}
                abs_rate = lrn.get("absenceRate")
                if abs_rate is None:
                    abs_rate = (s.get("absence") or {}).get("rate")
                hw_miss = lrn.get("homeworkMissingRate")
                if hw_miss is None:
                    hw_rate = (s.get("homework") or {}).get("rate")
                    hw_miss = round(100.0 - float(hw_rate), 1) if hw_rate is not None else 0.0
                rp_score = rp.get("totalScore") if rp.get("totalScore") is not None else rp.get("total")
                by_class_live[cls_name].append({
                    "code": code,
                    "fullName": str(s.get("fullName") or "").strip(),
                    "className": cls_name,
                    "courseCode": ccode,
                    "absRate": round(float(abs_rate or 0.0), 1),
                    "hwMissingRate": round(float(hw_miss or 0.0), 1),
                    "rpoint": float(rp_score) if rp_score is not None else None,
                    "rpointLocked": bool(rp.get("isLocked")),
                    "examEligible": rp.get("examEligible"),
                })
        return by_class_live
    except Exception:
        return {}


def _load_ks25_violations_by_class() -> dict[str, dict[str, dict[str, Any]]]:
    """Đọc chi tiết vi phạm CC, BT và chưa đủ ĐK thi của 10 lớp KS25 đang học."""
    if not KS25_CURR.exists():
        return {}
    d25 = json.loads(KS25_CURR.read_text(encoding="utf-8"))
    by_class: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for c in d25.get("classes", []):
        if c.get("courseCode") not in ("IT-301", "DA301") or not c.get("totalStudents"):
            continue
        cls_name = c["className"]
        ccode = c["courseCode"]

        def _ensure(code: str, name: str = "") -> dict[str, Any]:
            cu = code.strip().upper()
            if cu not in by_class[cls_name]:
                by_class[cls_name][cu] = {
                    "code": cu,
                    "fullName": name.strip(),
                    "className": cls_name,
                    "courseCode": ccode,
                    "absRate": 0.0,
                    "hwMissingRate": 0.0,
                    "rpoint": None,
                    "examEligible": True,
                }
            elif name and not by_class[cls_name][cu]["fullName"]:
                by_class[cls_name][cu]["fullName"] = name.strip()
            return by_class[cls_name][cu]

        for det in (c.get("cc") or {}).get("details") or []:
            if det.get("code"):
                rec = _ensure(det["code"], det.get("name", ""))
                rec["absRate"] = max(rec["absRate"], round(float(det.get("absRate") or 0.0), 1))
        for det in (c.get("bt") or {}).get("details") or []:
            if det.get("code"):
                rec = _ensure(det["code"], det.get("name", ""))
                rec["hwMissingRate"] = max(
                    rec["hwMissingRate"],
                    round(float(det.get("missingRate") or det.get("hwMissingRate") or 25.0), 1),
                )
        for inel in c.get("ineligibleStudents") or []:
            if isinstance(inel, dict):
                code = inel.get("code") or inel.get("studentCode") or ""
                name = inel.get("name") or inel.get("fullName") or ""
                if code:
                    rec = _ensure(code, name)
                    rec["examEligible"] = False
                    if inel.get("rpoint") is not None:
                        rec["rpoint"] = inel.get("rpoint")
            elif inel:
                rec = _ensure(str(inel))
                rec["examEligible"] = False
    return by_class


def _classify_student_risk(
    *,
    curr_elig: bool | None,
    curr_abs: float,
    curr_hw_miss: float,
    curr_rp: float | None,
    curr_course: str,
    master_status: str,
    lms_status: str,
) -> tuple[str, str, list[str], bool]:
    """Phân tầng 3 mức (RED / AMBER / GREEN) bám sát môn hiện hành trên LMS."""
    red_reasons: list[str] = []
    amber_reasons: list[str] = []

    ms_low = master_status.strip().lower()
    is_inactive = ms_low in INACTIVE_MASTER_STATUSES or lms_status.upper() in ("BẢO LƯU", "BỎ HỌC", "ĐÌNH CHỈ")

    if curr_elig is False:
        red_reasons.append(f"Chưa đủ ĐK thi ({curr_course})")
    if curr_abs > 20.0:
        red_reasons.append(f"Vắng CC {curr_abs:.1f}% ({curr_course})")
    if is_inactive and not red_reasons:
        red_reasons.append(f"Học vụ: {master_status}")

    if not red_reasons:
        if 10.0 <= curr_abs <= 20.0:
            amber_reasons.append(f"Vắng CC {curr_abs:.1f}% ({curr_course})")
        if curr_hw_miss > 20.0:
            amber_reasons.append(f"Thiếu BT {curr_hw_miss:.1f}% ({curr_course})")
        if curr_rp is not None and float(curr_rp) < 75.0:
            amber_reasons.append(f"R-Point sát ngưỡng ({float(curr_rp):.0f}đ)")

    if red_reasons:
        return "RED", "Nguy cơ rất cao", red_reasons, is_inactive
    if amber_reasons:
        return "AMBER", "Cần kèm sát", amber_reasons, is_inactive
    return "GREEN", "An toàn", ["Chuyên cần & học tập ổn định"], is_inactive


def build_ptit_risk_forecast() -> dict[str, Any]:
    snapshot_date, active_classes = _load_active_classes()
    master_by_code, master_by_name = _load_master_ptit_status_map()
    ks26_cntt_raw = _load_ks26_cntt_raw()
    ks25_live_raw = _load_ks25_live_raw()
    ks25_viol_by_cls = _load_ks25_violations_by_class()

    p360 = ROOT / "data" / "crm" / "students_360.json"
    raw360 = json.loads(p360.read_text(encoding="utf-8")) if p360.exists() else []
    students_360 = raw360 if isinstance(raw360, list) else raw360.get("students", [])

    s360_by_code: dict[str, dict[str, Any]] = {}
    s360_by_class: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in students_360:
        code = str(s.get("studentCode") or s.get("uid") or "").strip().upper()
        if code:
            s360_by_code[code] = s
        mc = str(s.get("mainClass") or "").strip()
        if mc in active_classes:
            s360_by_class[mc].append(s)

    records: list[dict[str, Any]] = []
    class_forecasts: list[dict[str, Any]] = []

    for cls_name, info in sorted(active_classes.items(), key=lambda kv: (kv[1]["cohort"], kv[1]["major"], kv[0])):
        cohort = info["cohort"]
        major = info["major"]
        campus = info["campus"]
        ccode = info["courseCode"]
        total_lms = info["total"]
        elig_lms = info["elig"]
        inelig_lms = max(0, total_lms - elig_lms)

        cls_records: list[dict[str, Any]] = []

        live_raw_students = ks26_cntt_raw.get(cls_name) or ks25_live_raw.get(cls_name)
        if live_raw_students:
            # Có đủ từng SV trực tiếp từ LMS live (6 lớp KS26 CNTT + 10 lớp KS25 IT-301/DA301)
            for st in live_raw_students:
                code = st["code"]
                s360 = s360_by_code.get(code, {})
                full_name = st["fullName"] or str(s360.get("fullName") or code)
                lms_status = str(s360.get("status") or "ĐANG HỌC").strip()
                master_status = master_by_code.get(code) or master_by_name.get(_norm_name(full_name)) or lms_status
                tier, label, reasons, is_inact = _classify_student_risk(
                    curr_elig=st["examEligible"],
                    curr_abs=st["absRate"],
                    curr_hw_miss=st["hwMissingRate"],
                    curr_rp=st["rpoint"],
                    curr_course=ccode,
                    master_status=master_status,
                    lms_status=lms_status,
                )
                cls_records.append({
                    "code": code,
                    "fullName": full_name,
                    "cohort": cohort,
                    "campus": campus,
                    "major": major,
                    "className": cls_name,
                    "courseCode": ccode,
                    "lmsStatus": lms_status,
                    "masterStatus": master_status,
                    "isInactiveAcademic": is_inact,
                    "currAbs": st["absRate"],
                    "currHwMiss": st["hwMissingRate"],
                    "currEligible": st["examEligible"],
                    "rpoint": st.get("rpoint"),
                    "rpointLocked": bool(st.get("rpointLocked")),
                    "avgAbs": round(float((s360.get("summary") or {}).get("avgAbsenceRate") or st["absRate"]), 1),
                    "riskTier": tier,
                    "riskLabel": label,
                    "reasons": " · ".join(reasons),
                })

            n = len(cls_records)
            red_n = sum(1 for x in cls_records if x["riskTier"] == "RED")
            amb_n = sum(1 for x in cls_records if x["riskTier"] == "AMBER")
            grn_n = n - red_n - amb_n

        elif cohort == "KS25":
            # 10 lớp KS25: dùng danh sách vi phạm thực tế trên môn hiện hành (IT-301 / DA301) + SV active từ 360
            viol_map = ks25_viol_by_cls.get(cls_name, {})
            seen_codes: set[str] = set()

            # 1. Trước hết đưa toàn bộ SV có ghi nhận vi phạm / chưa đủ ĐK thi trên LMS
            for code, st in viol_map.items():
                seen_codes.add(code)
                s360 = s360_by_code.get(code, {})
                full_name = st["fullName"] or str(s360.get("fullName") or code)
                lms_status = str(s360.get("status") or "ĐANG HỌC").strip()
                master_status = master_by_code.get(code) or master_by_name.get(_norm_name(full_name)) or lms_status
                tier, label, reasons, is_inact = _classify_student_risk(
                    curr_elig=st["examEligible"],
                    curr_abs=st["absRate"],
                    curr_hw_miss=st["hwMissingRate"],
                    curr_rp=st["rpoint"],
                    curr_course=ccode,
                    master_status=master_status,
                    lms_status=lms_status,
                )
                cls_records.append({
                    "code": code,
                    "fullName": full_name,
                    "cohort": cohort,
                    "campus": campus,
                    "major": major,
                    "className": cls_name,
                    "courseCode": ccode,
                    "lmsStatus": lms_status,
                    "masterStatus": master_status,
                    "isInactiveAcademic": is_inact,
                    "currAbs": st["absRate"],
                    "currHwMiss": st["hwMissingRate"],
                    "currEligible": st["examEligible"],
                    "rpoint": st.get("rpoint"),
                    "rpointLocked": bool(st.get("rpointLocked")),
                    "avgAbs": round(float((s360.get("summary") or {}).get("avgAbsenceRate") or st["absRate"]), 1),
                    "riskTier": tier,
                    "riskLabel": label,
                    "reasons": " · ".join(reasons),
                })

            # 2. Bổ sung SV đang học bình thường của lớp từ students_360 cho đủ sĩ số LMS (chỉ lấy SV active)
            active_pool = [
                s for s in s360_by_class.get(cls_name, [])
                if str(s.get("studentCode") or s.get("uid") or "").strip().upper() not in seen_codes
                and str(s.get("status") or "ĐANG HỌC").strip().upper() == "ĐANG HỌC"
            ]
            # Ưu tiên người có tình trạng Master cũng đang học
            active_pool.sort(
                key=lambda s: (
                    (master_by_code.get(str(s.get("studentCode") or "").upper(), "Đang theo học").lower() in INACTIVE_MASTER_STATUSES),
                    str(s.get("fullName") or ""),
                )
            )
            need_more = max(0, total_lms - len(cls_records))
            for s in active_pool[:need_more]:
                code = str(s.get("studentCode") or s.get("uid") or "").strip().upper()
                full_name = str(s.get("fullName") or code).strip()
                lms_status = str(s.get("status") or "ĐANG HỌC").strip()
                master_status = master_by_code.get(code) or master_by_name.get(_norm_name(full_name)) or lms_status
                cls_records.append({
                    "code": code,
                    "fullName": full_name,
                    "cohort": cohort,
                    "campus": campus,
                    "major": major,
                    "className": cls_name,
                    "courseCode": ccode,
                    "lmsStatus": lms_status,
                    "masterStatus": master_status,
                    "isInactiveAcademic": False,
                    "currAbs": 0.0,
                    "currHwMiss": 0.0,
                    "currEligible": True,
                    "avgAbs": round(float((s.get("summary") or {}).get("avgAbsenceRate") or 0.0), 1),
                    "riskTier": "GREEN",
                    "riskLabel": "An toàn",
                    "reasons": "Chuyên cần & học tập ổn định",
                })

            # Chuẩn hóa sĩ số lớp khớp đúng sĩ số LMS đang học (total_lms)
            n = total_lms
            red_n = sum(1 for x in cls_records if x["riskTier"] == "RED")
            amb_n = sum(1 for x in cls_records if x["riskTier"] == "AMBER")
            # Nếu số SV chưa đủ ĐK thi trên LMS lớn hơn red_n (hiếm), lấy max
            red_n = max(red_n, inelig_lms)
            if red_n + amb_n > n:
                amb_n = max(0, n - red_n)
            grn_n = max(0, n - red_n - amb_n)

        else:
            # 4 lớp KS26 QTKD (MKT101): lấy sĩ số & ĐK thi chuẩn từ LMS snapshot ngày 10/12
            n = total_lms
            red_n = inelig_lms
            # Ước lượng tầng Vàng từ tỷ lệ vắng CC / thiếu BT trên LMS (phần chưa nằm trong Đỏ)
            warn_cnt = int(round(max(info["cc"], info["bt"]) * n / 100.0))
            amb_n = max(0, min(n - red_n, warn_cnt - red_n if warn_cnt > red_n else warn_cnt))
            if info["cc"] == 0.0 and info["bt"] == 0.0:
                amb_n = 0
            grn_n = max(0, n - red_n - amb_n)

            # Đưa danh sách SV active của lớp vào bảng tra cứu SV
            pool = [
                s for s in s360_by_class.get(cls_name, [])
                if str(s.get("status") or "ĐANG HỌC").strip().upper() == "ĐANG HỌC"
            ]
            # Sắp xếp người có vắng tích lũy cao lên trước để gán đúng số lượng Đỏ / Vàng
            pool.sort(key=lambda s: (-float((s.get("summary") or {}).get("avgAbsenceRate") or 0.0), str(s.get("fullName") or "")))
            for i_s, s in enumerate(pool[:n]):
                code = str(s.get("studentCode") or s.get("uid") or "").strip().upper()
                full_name = str(s.get("fullName") or code).strip()
                lms_status = str(s.get("status") or "ĐANG HỌC").strip()
                master_status = master_by_code.get(code) or master_by_name.get(_norm_name(full_name)) or lms_status
                avg_a = round(float((s.get("summary") or {}).get("avgAbsenceRate") or 0.0), 1)
                if i_s < red_n:
                    tier, label, rsn, elig_flag = "RED", "Nguy cơ rất cao", f"Chưa đủ ĐK thi ({ccode})", False
                elif i_s < red_n + amb_n:
                    tier, label, rsn, elig_flag = "AMBER", "Cần kèm sát", f"Cần đôn đốc CC/BT ({ccode})", True
                else:
                    tier, label, rsn, elig_flag = "GREEN", "An toàn", "Chuyên cần & học tập ổn định", True
                cls_records.append({
                    "code": code,
                    "fullName": full_name,
                    "cohort": cohort,
                    "campus": campus,
                    "major": major,
                    "className": cls_name,
                    "courseCode": ccode,
                    "lmsStatus": lms_status,
                    "masterStatus": master_status,
                    "isInactiveAcademic": False,
                    "currAbs": avg_a if tier != "GREEN" else 0.0,
                    "currHwMiss": 0.0,
                    "currEligible": elig_flag,
                    "avgAbs": avg_a,
                    "riskTier": tier,
                    "riskLabel": label,
                    "reasons": rsn,
                })

        # Tính Dự báo Qua môn v4.0 (không trừ kép mult_env khi đã có dữ liệu R-Point/CC từng SV live)
        calib_all = _load_calibration_params()
        calib_key = "QTKD" if major == "QTKD" else ("KS25" if cohort == "KS25" else "KS24")
        env_threshold = float((calib_all.get(calib_key) or {}).get("env_threshold", 7.5))
        v_class = (info["cc"] + info["bt"] + info["el"]) / 3.0
        if live_raw_students:
            mult_env = 1.0
        else:
            mult_env = max(0.94, 1.0 - 0.35 * (v_class - env_threshold) / 100.0) if v_class > env_threshold else 1.0
        cdc_val = COURSE_CDC_MAP.get(ccode, 1.20)

        sum_p_new = 0.0
        sum_p_old = 0.0
        for rec in cls_records:
            s360_rec = s360_by_code.get(rec["code"], {})
            h_rate = _student_hist_pass_rate(s360_rec, cohort)
            p_new, p_old = _predict_student_pass_calibrated(
                cohort=cohort,
                course_code=ccode,
                att_val=float(rec["currAbs"]),
                hw_miss_val=float(rec["currHwMiss"]),
                curr_elig=rec["currEligible"],
                hist_pass_rate=h_rate,
                mult_env=mult_env,
                is_inactive=bool(rec["isInactiveAcademic"]),
                rpoint=rec.get("rpoint"),
                rpoint_locked=bool(rec.get("rpointLocked")),
            )
            rec["histPassRate"] = round(h_rate * 100.0, 1)
            rec["predPassNew"] = p_new
            rec["predPassOld"] = p_old
            sum_p_new += p_new
            sum_p_old += p_old

        # Nếu sĩ số LMS > len(cls_records), phần SV bình thường còn lại tính theo hồ sơ an toàn chuẩn
        missing_n = max(0, n - len(cls_records))
        if missing_n > 0:
            p_def_new, p_def_old = _predict_student_pass_calibrated(
                cohort=cohort,
                course_code=ccode,
                att_val=0.0,
                hw_miss_val=0.0,
                curr_elig=True,
                hist_pass_rate=0.88 if cohort == "KS26" else 0.78,
                mult_env=mult_env,
                is_inactive=False,
            )
            sum_p_new += missing_n * p_def_new
            sum_p_old += missing_n * p_def_old

        denom = max(n, len(cls_records))
        pass_new_pct = round(sum_p_new / denom, 1) if denom else 0.0
        pass_old_pct = round(sum_p_old / denom, 1) if denom else 0.0

        records.extend(cls_records)

        pass_safe_pct = round(grn_n * 100.0 / n, 1) if n else 0.0
        # Khóa cứng mốc Dự báo Qua môn đầu môn (không điều chỉnh theo từng buổi điểm danh để đo sai số chuẩn sau thi)
        if BASELINE_LOCK_FILE.exists():
            try:
                _lock_data = json.loads(BASELINE_LOCK_FILE.read_text(encoding="utf-8"))
            except Exception:
                _lock_data = {}
        else:
            _lock_data = {}
        _lock_key = f"{cls_name}|{ccode}"
        if _lock_key in _lock_data and isinstance(_lock_data[_lock_key], dict):
            locked_fc_pct = float(_lock_data[_lock_key]["lockedPassForecastPct"])
            locked_at = str(_lock_data[_lock_key].get("lockedDate") or snapshot_date)
        else:
            locked_fc_pct = pass_new_pct
            locked_at = snapshot_date
            _lock_data[_lock_key] = {
                "cohort": cohort,
                "className": cls_name,
                "courseCode": ccode,
                "lockedDate": locked_at,
                "lockedPassForecastPct": locked_fc_pct,
                "coursePriorPct": round(COURSE_PRIOR_MAP.get(ccode, 0.85) * 100.0, 1),
                "note": "Mốc dự báo cố định khóa đầu môn (không đổi hàng ngày để kiểm định sai số sau thi)",
            }
            BASELINE_LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
            BASELINE_LOCK_FILE.write_text(json.dumps(_lock_data, ensure_ascii=False, indent=2), encoding="utf-8")

        elig_live_pct = float(info["eligPct"])
        forecast_gap_pct = round(elig_live_pct - locked_fc_pct, 1)

        class_forecasts.append({
            "cohort": cohort,
            "major": major,
            "campus": campus,
            "className": cls_name,
            "courseCode": ccode,
            "cdc": cdc_val,
            "multEnv": round(mult_env, 3),
            "total": n,
            "elig": elig_lms,
            "eligPct": elig_live_pct,
            "cc": info["cc"],
            "bt": info["bt"],
            "green": grn_n,
            "amber": amb_n,
            "red": red_n,
            "passSafePct": pass_safe_pct,
            "passForecastPct": locked_fc_pct,
            "passForecastLockedDate": locked_at,
            "forecastGapPct": forecast_gap_pct,
            "passForecastOldPct": pass_old_pct,
            "redPct": round(red_n * 100.0 / n, 1) if n else 0.0,
        })

    # Sắp xếp ưu tiên lớp có dự báo qua môn thấp nhất lên trước
    class_forecasts.sort(key=lambda x: (x["passForecastPct"], -x["red"], x["cohort"], x["className"]))

    tier_order = {"RED": 0, "AMBER": 1, "GREEN": 2}
    records.sort(key=lambda x: (tier_order[x["riskTier"]], -x["currAbs"], x["cohort"], x["className"], x["fullName"]))

    # Tổng hợp theo khóa (tính gia quyền theo sĩ số từ đúng 20 lớp đang học trên hệ thống)
    cohort_summary: dict[str, dict[str, Any]] = {}
    for coh in ("KS25", "KS26"):
        sub = [c for c in class_forecasts if c["cohort"] == coh]
        n = sum(c["total"] for c in sub)
        g_n = sum(c["green"] for c in sub)
        a_n = sum(c["amber"] for c in sub)
        r_n = sum(c["red"] for c in sub)
        el_n = sum(c["elig"] for c in sub)
        fc_new = round(sum(c["passForecastPct"] * c["total"] for c in sub) / n, 1) if n else 0.0
        fc_old = round(sum(c["passForecastOldPct"] * c["total"] for c in sub) / n, 1) if n else 0.0
        cohort_summary[coh] = {
            "classes": len(sub),
            "total": n,
            "elig": el_n,
            "eligPct": round(el_n * 100.0 / n, 1) if n else 0.0,
            "green": g_n,
            "amber": a_n,
            "red": r_n,
            "greenPct": round(g_n * 100.0 / n, 1) if n else 0.0,
            "amberPct": round(a_n * 100.0 / n, 1) if n else 0.0,
            "redPct": round(r_n * 100.0 / n, 1) if n else 0.0,
            "passForecastPct": fc_new,
            "passForecastOldPct": fc_old,
        }

    total_n = sum(c["total"] for c in class_forecasts)
    tot_g = sum(c["green"] for c in class_forecasts)
    tot_a = sum(c["amber"] for c in class_forecasts)
    tot_r = sum(c["red"] for c in class_forecasts)
    tot_el = sum(c["elig"] for c in class_forecasts)
    tot_fc_new = round(sum(c["passForecastPct"] * c["total"] for c in class_forecasts) / total_n, 1) if total_n else 0.0
    tot_fc_old = round(sum(c["passForecastOldPct"] * c["total"] for c in class_forecasts) / total_n, 1) if total_n else 0.0

    payload = {
        "snapshotDate": snapshot_date,
        "activeClassCount": len(class_forecasts),
        "totalStudents": total_n,
        "summary": {
            "elig": tot_el,
            "eligPct": round(tot_el * 100.0 / total_n, 1) if total_n else 0.0,
            "green": tot_g,
            "amber": tot_a,
            "red": tot_r,
            "greenPct": round(tot_g * 100.0 / total_n, 1) if total_n else 0.0,
            "amberPct": round(tot_a * 100.0 / total_n, 1) if total_n else 0.0,
            "redPct": round(tot_r * 100.0 / total_n, 1) if total_n else 0.0,
            "passForecastPct": tot_fc_new,
            "passForecastOldPct": tot_fc_old,
        },
        "byCohort": cohort_summary,
        "classForecasts": class_forecasts,
        "students": records,
    }
    OUT_CACHE.parent.mkdir(parents=True, exist_ok=True)
    OUT_CACHE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: {len(class_forecasts)} lớp đang học ({total_n} SV) · Snapshot {snapshot_date}")
    print(
        f"  An toàn: {tot_g} ({payload['summary']['greenPct']}%) | "
        f"Cần kèm: {tot_a} ({payload['summary']['amberPct']}%) | "
        f"Nguy cơ cao: {tot_r} ({payload['summary']['redPct']}%) | "
        f"Dự báo qua môn: {payload['summary']['passForecastPct']}%"
    )
    for coh, cs in cohort_summary.items():
        print(
            f"  - {coh} ({cs['classes']} lớp · {cs['total']} SV): "
            f"Xanh {cs['green']} | Vàng {cs['amber']} | Đỏ {cs['red']} | "
            f"Đủ ĐK thi {cs['eligPct']}% | Dự báo qua môn {cs['passForecastPct']}%"
        )
    return payload


if __name__ == "__main__":
    build_ptit_risk_forecast()
