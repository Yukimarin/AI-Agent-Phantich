"""Dựng Dashboard Hệ Dài Hạn PTIT v2 (5 Trụ cột · Lọc theo Khóa · So sánh HN vs HCM).

Đầu ra:
  - output/01_rikkei_bi/01_He_Dai_Han_PTIT.html
  - data/processed/ptit_dashboard_v2_payload.json (nguồn dữ liệu chuẩn cho Báo cáo Tuần tự động)
"""
from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from pmo.config import OUTPUT_DIR, ROOT

OUT_HTML = OUTPUT_DIR / "01_rikkei_bi" / "01_He_Dai_Han_PTIT.html"
OUT_PUBLIC_PAYLOAD = OUTPUT_DIR / "01_rikkei_bi" / "ptit_dashboard_v2_payload.json"
OUT_PAYLOAD = ROOT / "data" / "processed" / "ptit_dashboard_v2_payload.json"
S360_PATH = ROOT / "data" / "crm" / "students_360.json"
RISK_PATH = ROOT / "data" / "processed" / "ptit_risk_forecast.json"
SUBMIT_PATH = ROOT / "data" / "processed" / "khung_gio_nop_bai_ks25_ks26.json"


def _norm_camp(c: str | None) -> str:
    s = str(c or "").strip().upper()
    if "HCM" in s or "HỒ CHÍ MINH" in s:
        return "HCM"
    return "HN"


def _norm_major(m: str | None) -> str:
    s = str(m or "").strip().upper()
    return "QTKD" if "QTKD" in s else "CNTT"


def _norm_status(st: str | None) -> str:
    s = str(st or "").strip().upper()
    if "BẢO LƯU" in s:
        return "BẢO LƯU"
    if "BỎ HỌC" in s:
        return "BỎ HỌC"
    if "ĐÌNH CHỈ" in s:
        return "ĐÌNH CHỈ"
    return "ĐANG HỌC"


def _build_payload() -> dict[str, Any]:
    s360_raw = json.loads(S360_PATH.read_text(encoding="utf-8"))
    students_all: list[dict[str, Any]] = (
        s360_raw.get("students", s360_raw) if isinstance(s360_raw, dict) else s360_raw
    )
    risk_raw = json.loads(RISK_PATH.read_text(encoding="utf-8"))
    class_forecasts: list[dict[str, Any]] = risk_raw.get("classForecasts", [])
    risk_students: list[dict[str, Any]] = risk_raw.get("students", [])

    # 1. Retention & Competency slice generator by (cohort, campus, major)
    # Also include KS23 baseline from Master Excel (56 SV: HN 44, HCM 12 — Thực tập / Chuẩn bị tốt nghiệp)
    ks23_seed = [
        {"cohort": "KS23", "campus": "HN", "major": "CNTT", "status": "ĐANG HỌC"} for _ in range(41)
    ] + [
        {"cohort": "KS23", "campus": "HN", "major": "CNTT", "status": "BẢO LƯU"} for _ in range(3)
    ] + [
        {"cohort": "KS23", "campus": "HCM", "major": "CNTT", "status": "ĐANG HỌC"} for _ in range(11)
    ] + [
        {"cohort": "KS23", "campus": "HCM", "major": "CNTT", "status": "BẢO LƯU"} for _ in range(1)
    ]

    # Compact per-student record for client-side dynamic filtering across ALL combinations (Khóa x Cơ sở x Ngành)
    compact_students: list[dict[str, Any]] = []
    for s in ks23_seed:
        compact_students.append({
            "co": s["cohort"], "ca": s["campus"], "ma": s["major"], "st": s["status"],
            "pr": None, "sc": None, "d0": None, "d3": None, "ti": None,
        })

    for s in students_all:
        co = str(s.get("cohort") or "").strip().upper()
        if co not in ("KS24", "KS25", "KS26"):
            continue
        ca = _norm_camp(s.get("campus"))
        ma = _norm_major(s.get("major"))
        st = _norm_status(s.get("status"))
        cs = s.get("courses") or []
        dec = [c for c in cs if c.get("pass") in (0, 1)]
        pr = None
        d0 = None
        d3 = None
        if dec:
            p = sum(1 for c in dec if c.get("pass") == 1)
            f = len(dec) - p
            pr = round(p * 100.0 / len(dec), 1)
            d0 = 1 if f == 0 else 0
            d3 = 1 if f >= 3 else 0
        sc_vals = []
        for c in cs:
            vs = [c.get(k) for k in ("hackathon1", "hackathon2", "project") if isinstance(c.get(k), (int, float)) and c.get(k) > 0]
            if vs:
                sc_vals.append(sum(vs) / len(vs))
        sc = round(sum(sc_vals) / len(sc_vals), 1) if sc_vals else None
        ti = None
        if sc is not None:
            ti = "G" if sc >= 80 else ("K" if sc >= 70 else ("T" if sc >= 50 else "Y"))
        compact_students.append({
            "co": co, "ca": ca, "ma": ma, "st": st,
            "pr": pr, "sc": sc, "d0": d0, "d3": d3, "ti": ti,
        })

    # 2. Active classes (from ptit_risk_forecast)
    classes_out: list[dict[str, Any]] = []
    for c in class_forecasts:
        tot = int(c.get("total") or 0)
        el_val = c.get("el")
        if el_val is None:
            # Estimate EL from known live HCM/HN values or 0 if not stored
            el_val = 0.0
        classes_out.append({
            "co": c.get("cohort", ""),
            "ca": _norm_camp(c.get("campus")),
            "ma": _norm_major(c.get("major")),
            "cls": c.get("className", ""),
            "course": c.get("courseCode", ""),
            "n": tot,
            "cc": round(float(c.get("cc") or 0.0), 1),
            "bt": round(float(c.get("bt") or 0.0), 1),
            "elig": round(float(c.get("eligPct") or 0.0), 1),
            "pass": round(float(c.get("passForecastPct") or 0.0), 1),
            "g": int(c.get("green") or 0),
            "a": int(c.get("amber") or 0),
            "r": int(c.get("red") or 0),
        })

    # 3. Risk root causes per (cohort, campus, major)
    risk_causes_compact: list[dict[str, Any]] = []
    for s in risk_students:
        tier = s.get("riskTier")
        if tier not in ("RED", "AMBER"):
            continue
        if s.get("isInactiveAcademic"):
            cause = "INACTIVE"
        elif s.get("currEligible") is False:
            if (s.get("currAbs") or 0) > 20 and (s.get("currHwMiss") or 0) > 20:
                cause = "DUAL"
            elif (s.get("currAbs") or 0) > 20:
                cause = "CC"
            else:
                cause = "BT_EL"
        else:
            cause = "AMBER"
        risk_causes_compact.append({
            "co": s.get("cohort", ""),
            "ca": _norm_camp(s.get("campus")),
            "ma": _norm_major(s.get("major")),
            "cause": cause,
        })

    # 4. Subject progression curves (KS25-CNTT core subjects + KS24 DGNL 4 skills + KS26 Semester 1)
    ks25_subjects = [
        ("IT108", "Nhập môn CNTT"),
        ("IT102", "Lập trình C"),
        ("IT103A", "HTML & CSS"),
        ("IT103B", "JavaScript"),
        ("IT202", "Cơ sở dữ liệu"),
        ("IT205", "Python"),
        ("IT215", "FastAPI"),
    ]
    ks25_curve = {"labels": [x[1] for x in ks25_subjects], "hn": [], "hcm": []}
    for code, _ in ks25_subjects:
        for camp_key in ("HN", "HCM"):
            passes = []
            for s in students_all:
                if s.get("cohort") != "KS25" or _norm_major(s.get("major")) != "CNTT" or _norm_camp(s.get("campus")) != camp_key:
                    continue
                if _norm_status(s.get("status")) != "ĐANG HỌC":
                    continue
                for c in s.get("courses") or []:
                    cc = str(c.get("courseCode") or "").upper().replace("-", "").replace("[", "").replace("]", "")
                    cn = str(c.get("courseName") or "").upper()
                    hit = (code in cc) or (code == "IT215" and ("FASTAPI" in cn or "IT215" in cc or "IT2215" in cc))
                    if hit and c.get("pass") in (0, 1):
                        passes.append(c["pass"])
                        break
            pct = round(sum(passes) * 100.0 / len(passes), 1) if passes else 0.0
            ks25_curve[camp_key.lower()].append(pct)

    # KS24 DGNL 4-skill pass rates (from official Bao_cao_GĐ_DGNL_K24_HN_HCM.pdf)
    ks24_curve = {
        "labels": ["Frontend", "Backend", "DevOps", "Ứng dụng AI"],
        "hn": [77.3, 84.8, 53.0, 69.7],
        "hcm": [94.6, 86.5, 89.2, 83.8],
    }

    # KS26 Semester 1 subjects
    ks26_subjects = [
        ("IT108", "Nhập môn CNTT"),
        ("IT102", "Lập trình C"),
        ("IT206", "Ứng dụng AI"),
        ("IT103A", "HTML & CSS"),
    ]
    ks26_curve = {"labels": [x[1] for x in ks26_subjects], "hn": [], "hcm": []}
    for code, _ in ks26_subjects:
        for camp_key in ("HN", "HCM"):
            passes = []
            for s in students_all:
                if s.get("cohort") != "KS26" or _norm_camp(s.get("campus")) != camp_key:
                    continue
                for c in s.get("courses") or []:
                    cc = str(c.get("courseCode") or "").upper().replace("-", "").replace("[", "").replace("]", "")
                    if code in cc and c.get("pass") in (0, 1):
                        passes.append(c["pass"])
                        break
            pct = round(sum(passes) * 100.0 / len(passes), 1) if passes else 0.0
            ks26_curve[camp_key.lower()].append(pct)

    # 5. Submission time windows (verified 01/12–16/12, 6,990 submissions) & T12 Survey hot themes
    submit_hours = {
        "labels": ["00–05h", "06–08h", "09–11h", "12–14h", "15–17h", "18–20h", "21–23h"],
        "hn": [5.6, 5.3, 15.3, 14.8, 18.5, 20.0, 20.6],
        "hcm": [9.5, 5.6, 14.2, 8.5, 12.8, 18.7, 30.8],
    }
    survey_t12 = {
        "responseRatePct": 99.6,
        "responsesCount": 234,
        "themes": [
            {"label": "Tiến độ nhanh / Dồn kiến thức / Xin nghỉ sau thi", "count": 27, "scope": "Cả 6 lớp HCM"},
            {"label": "Hệ thống LMS & LMS PM (lỗi chấm, EL, UI/UX)", "count": 14, "scope": "KS26 & KS25"},
            {"label": "Thiếu ổ điện / ổ cắm (phòng 2E34...)", "count": 13, "scope": "KS26-CNTT2/1"},
            {"label": "Chia nhóm OJT lệch năng lực ('gánh team')", "count": 13, "scope": "KS25-CNTT5/6/7"},
            {"label": "Lịch học 7h sáng quá sớm / Gửi TKB chậm", "count": 12, "scope": "QTKD1 & CNTT"},
            {"label": "WiFi yếu, rớt mạng lúc thi", "count": 10, "scope": "KS26-CNTT2/1"},
            {"label": "Học liệu E-learning lệch bài đọc & video", "count": 10, "scope": "Cả 6 lớp HCM"},
        ],
    }

    now_vn = datetime.now().strftime("%d/%m/%Y %H:%M")
    iso_week = datetime.now().strftime("%Y-W%W")
    return {
        "generatedAt": now_vn,
        "weekCode": iso_week,
        "snapshotDate": risk_raw.get("snapshotDate", "2026-12-18"),
        "dataQualityNote": "Đối soát 21/12/2026: phát hiện 43 SV đã Bảo lưu/Bỏ học/Đình chỉ trong Excel (15/12) còn nằm trong 20 lớp LMS hiện hành & 114 bản ghi học lại khóa sau đang chuẩn hóa.",
        "students": compact_students,
        "classes": classes_out,
        "riskCauses": risk_causes_compact,
        "curves": {
            "ALL": ks25_curve,
            "KS25": ks25_curve,
            "KS24": ks24_curve,
            "KS26": ks26_curve,
            "KS23": ks24_curve,
        },
        "submitHours": submit_hours,
        "surveyT12": survey_t12,
    }


def build_ptit_dashboard_v2() -> tuple[Path, Path]:
    payload = _build_payload()
    payload_text = json.dumps(payload, ensure_ascii=False, indent=2)
    OUT_PAYLOAD.parent.mkdir(parents=True, exist_ok=True)
    OUT_PAYLOAD.write_text(payload_text, encoding="utf-8")
    OUT_PUBLIC_PAYLOAD.parent.mkdir(parents=True, exist_ok=True)
    OUT_PUBLIC_PAYLOAD.write_text(payload_text, encoding="utf-8")

    payload_js = json.dumps(payload, ensure_ascii=False)
    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Dashboard Hệ Dài Hạn PTIT — Điều hành & So sánh HN vs TP.HCM</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0/dist/chartjs-plugin-datalabels.min.js"></script>
  <style>
    :root {{
      --bg: #F4F6F9;
      --surface: #FFFFFF;
      --soft: #F8FAFC;
      --border: #E2E8F0;
      --border-sub: #EDF2F7;
      --text: #0F172A;
      --muted: #475569;
      --subtle: #64748B;
      --hn: #1B365D;
      --hn-light: #EFF6FF;
      --hn-border: #BFDBFE;
      --hcm: #C8102E;
      --hcm-light: #FFF1F2;
      --hcm-border: #FECDD3;
      --ok: #0F766E;
      --ok-bg: #ECFDF5;
      --warn: #B45309;
      --warn-bg: #FFFBEB;
      --danger: #B91C1C;
      --danger-bg: #FEF2F2;
      --radius: 16px;
      --radius-sm: 10px;
      --shadow: 0 1px 2px rgba(15,23,42,.04), 0 6px 18px rgba(15,23,42,.04);
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      font-family: 'Be Vietnam Pro', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
      overflow-x: hidden;
    }}

    /* Topbar */
    .topbar {{
      background: rgba(255,255,255,.97);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 50;
    }}
    .topbar-row1 {{
      max-width: 1320px;
      margin: 0 auto;
      padding: 13px 24px 10px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .brand {{ display: flex; align-items: center; gap: 12px; min-width: 0; }}
    .brand-bar {{
      width: 5px; height: 38px; border-radius: 99px; flex-shrink: 0;
      background: linear-gradient(180deg, var(--hn) 0%, var(--hcm) 100%);
    }}
    .brand h1 {{ font-size: 18px; font-weight: 800; letter-spacing: -0.02em; }}
    .brand p {{ font-size: 12px; color: var(--subtle); margin-top: 2px; }}
    .top-btns {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
    .btn {{
      display: inline-flex; align-items: center; gap: 6px;
      padding: 7px 13px; border-radius: 999px; font-family: inherit;
      font-size: 12px; font-weight: 700; text-decoration: none; cursor: pointer;
      border: 1px solid var(--border); background: var(--surface); color: var(--muted);
      transition: all .15s ease;
    }}
    .btn:hover {{ border-color: var(--hn); color: var(--hn); background: var(--hn-light); }}
    .btn-primary {{ background: var(--hcm); border-color: var(--hcm); color: #fff; }}
    .btn-primary:hover {{ background: #A60D26; color: #fff; border-color: #A60D26; }}

    /* Sticky Global Filter Bar */
    .filter-strip {{
      background: var(--soft);
      border-top: 1px solid var(--border-sub);
    }}
    .filter-inner {{
      max-width: 1320px;
      margin: 0 auto;
      padding: 10px 24px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .filter-group {{
      display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
    }}
    .filter-lbl {{
      font-size: 11px; font-weight: 800; text-transform: uppercase;
      letter-spacing: .05em; color: var(--subtle); margin-right: 2px;
    }}
    .seg {{
      display: inline-flex; background: #E2E8F0; padding: 3px; border-radius: 999px; gap: 2px;
    }}
    .seg button {{
      border: 0; background: transparent; font-family: inherit; font-size: 12px;
      font-weight: 700; color: var(--muted); padding: 5px 12px; border-radius: 999px;
      cursor: pointer; transition: all .15s ease; white-space: nowrap;
    }}
    .seg button.active {{
      background: var(--surface); color: var(--hn);
      box-shadow: 0 1px 3px rgba(15,23,42,.12);
    }}
    .seg.camp button.active[data-val="HCM"] {{ color: var(--hcm); }}

    /* Main Container */
    .container {{
      max-width: 1320px;
      margin: 0 auto;
      padding: 20px 24px 60px;
      display: flex;
      flex-direction: column;
      gap: 22px;
    }}

    /* Data Quality Banner */
    .dq-banner {{
      background: #FFFBEB;
      border: 1px solid #FDE68A;
      border-left: 4px solid #D97706;
      border-radius: var(--radius-sm);
      padding: 11px 16px;
      font-size: 12.5px;
      color: #78350F;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }}

    /* Quick Pillar Nav */
    .pillar-nav {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .pillar-nav a {{
      text-decoration: none; font-size: 12px; font-weight: 700; color: var(--muted);
      background: var(--surface); border: 1px solid var(--border);
      padding: 6px 13px; border-radius: 999px; transition: all .15s ease;
    }}
    .pillar-nav a:hover {{ border-color: var(--hn); color: var(--hn); background: var(--hn-light); }}

    /* KPI Grid */
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 16px;
    }}
    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 20px;
      box-shadow: var(--shadow);
      display: flex; flex-direction: column; justify-content: space-between; gap: 12px;
      min-width: 0;
    }}
    .kpi-top {{ display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }}
    .kpi-lbl {{ font-size: 12px; font-weight: 700; color: var(--muted); }}
    .delta {{ font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 999px; white-space: nowrap; }}
    .d-bad {{ background: var(--danger-bg); color: var(--danger); }}
    .d-good {{ background: var(--ok-bg); color: var(--ok); }}
    .d-warn {{ background: var(--warn-bg); color: var(--warn); }}
    .d-neutral {{ background: #F1F5F9; color: var(--muted); }}
    .kpi-nums {{
      display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 12px;
    }}
    .kpi-div {{ width: 1px; height: 34px; background: var(--border); }}
    .kpi-col .camp {{ font-size: 10.5px; font-weight: 800; text-transform: uppercase; letter-spacing: .04em; }}
    .kpi-col.hn .camp, .kpi-col.hn .val {{ color: var(--hn); }}
    .kpi-col.hcm .camp, .kpi-col.hcm .val {{ color: var(--hcm); }}
    .kpi-col .val {{ font-size: 24px; font-weight: 800; letter-spacing: -0.03em; font-variant-numeric: tabular-nums; }}
    .kpi-foot {{ font-size: 12px; color: var(--subtle); padding-top: 9px; border-top: 1px solid var(--border-sub); }}

    /* Section Card */
    .section {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 22px 26px;
      box-shadow: var(--shadow);
      scroll-margin-top: 130px;
      display: flex; flex-direction: column; gap: 18px;
      min-width: 0;
    }}
    .sec-head {{
      display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between;
      gap: 10px; padding-bottom: 12px; border-bottom: 1px solid var(--border-sub);
    }}
    .sec-kicker {{
      font-size: 11px; font-weight: 800; text-transform: uppercase;
      letter-spacing: .06em; color: var(--hcm);
    }}
    .sec-head h2 {{ font-size: 17.5px; font-weight: 800; letter-spacing: -0.015em; margin-top: 2px; }}
    .sec-head p {{ font-size: 12.8px; color: var(--subtle); margin-top: 2px; }}

    .grid-2 {{
      display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; align-items: start;
    }}
    .grid-2 > * {{ min-width: 0; }}
    .subcard {{
      background: var(--soft); border: 1px solid var(--border);
      border-radius: var(--radius-sm); padding: 16px 18px; min-width: 0;
    }}
    .sub-title {{ font-size: 13.5px; font-weight: 700; color: var(--text); margin-bottom: 12px; }}
    .chart-box {{ position: relative; width: 100%; height: 300px; min-width: 0; }}
    .chart-box.tall {{ height: 330px; }}

    .table-wrap {{
      width: 100%; overflow-x: auto; border: 1px solid var(--border);
      border-radius: var(--radius-sm); background: var(--surface);
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12.8px; }}
    thead th {{
      background: #F1F5F9; color: var(--muted); font-size: 11px; font-weight: 700;
      text-transform: uppercase; letter-spacing: .03em; padding: 10px 12px;
      text-align: left; border-bottom: 1px solid var(--border); white-space: nowrap;
    }}
    thead th.num, tbody td.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
    tbody td {{ padding: 10px 12px; border-bottom: 1px solid var(--border-sub); }}
    tbody tr:last-child td {{ border-bottom: none; }}
    tbody tr:hover {{ background: #F8FAFC; }}
    .badge {{
      display: inline-flex; align-items: center; padding: 3px 8px; border-radius: 999px;
      font-size: 11px; font-weight: 700; white-space: nowrap;
    }}
    .b-red {{ background: var(--danger-bg); color: var(--danger); }}
    .b-amber {{ background: var(--warn-bg); color: var(--warn); }}
    .b-ok {{ background: var(--ok-bg); color: var(--ok); }}
    .b-hn {{ background: var(--hn-light); color: var(--hn); }}
    .b-hcm {{ background: var(--hcm-light); color: var(--hcm); }}

    .insight {{
      padding: 12px 15px; border-radius: var(--radius-sm); background: var(--soft);
      border: 1px solid var(--border); border-left: 4px solid var(--hn);
      font-size: 12.8px; color: var(--muted);
    }}
    .insight.alert {{
      background: var(--hcm-light); border-color: var(--hcm-border);
      border-left-color: var(--hcm); color: #7F1D1D;
    }}
    .insight strong {{ color: var(--text); }}
    .insight.alert strong {{ color: var(--hcm); }}

    .footer {{ text-align: center; font-size: 12px; color: var(--subtle); padding-top: 6px; }}

    @media (max-width: 1080px) {{
      .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .grid-2 {{ grid-template-columns: 1fr; }}
    }}
    @media (max-width: 640px) {{
      .kpi-grid {{ grid-template-columns: 1fr; }}
      .topbar-row1, .filter-inner, .container {{ padding-left: 14px; padding-right: 14px; }}
      .section {{ padding: 18px 16px; }}
    }}
    @media print {{
      .topbar {{ position: static; }}
      .filter-strip, .pillar-nav, .top-btns {{ display: none !important; }}
      .section {{ break-inside: avoid; box-shadow: none; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-row1">
      <div class="brand">
        <div class="brand-bar"></div>
        <div>
          <h1>Dashboard Hệ Dài Hạn PTIT (KS23 · KS24 · KS25 · KS26)</h1>
          <p>Điều hành toàn diện 5 trụ cột &amp; So sánh song song Hà Nội vs TP.HCM · Cập nhật: <b id="lblGenAt"></b></p>
        </div>
      </div>
      <div class="top-btns">
        <a class="btn" href="00_Cong_Bao_Cao_QLDT.html">← Toàn cảnh Rikkei</a>
        <a class="btn" href="Bao_Cao_Tuan_He_Dai_Han_PTIT_{payload['weekCode']}.docx" download>📥 Tải Báo cáo Tuần (.docx)</a>
        <button type="button" class="btn btn-primary" onclick="window.print()">📄 In / Xuất PDF</button>
      </div>
    </div>

    <div class="filter-strip">
      <div class="filter-inner">
        <div class="filter-group">
          <span class="filter-lbl">Khóa:</span>
          <div class="seg" id="segCohort">
            <button type="button" class="active" data-val="ALL">Toàn hệ PTIT</button>
            <button type="button" data-val="KS23">KS23</button>
            <button type="button" data-val="KS24">KS24</button>
            <button type="button" data-val="KS25">KS25</button>
            <button type="button" data-val="KS26">KS26</button>
          </div>
        </div>
        <div class="filter-group">
          <span class="filter-lbl">Cơ sở:</span>
          <div class="seg camp" id="segCampus">
            <button type="button" class="active" data-val="COMPARE">So sánh HN vs HCM</button>
            <button type="button" data-val="HN">Chỉ Hà Nội</button>
            <button type="button" data-val="HCM">Chỉ TP.HCM</button>
          </div>
        </div>
        <div class="filter-group">
          <span class="filter-lbl">Ngành:</span>
          <div class="seg" id="segMajor">
            <button type="button" class="active" data-val="ALL">Tất cả</button>
            <button type="button" data-val="CNTT">CNTT</button>
            <button type="button" data-val="QTKD">QTKD</button>
          </div>
        </div>
      </div>
    </div>
  </header>

  <main class="container">
    <div class="dq-banner">
      <div>⚠️ <b>Lưu ý làm sạch dữ liệu:</b> <span id="lblDqNote"></span> Sau khi chuẩn hóa học vụ xong, chỉ cần chạy lại 1 lệnh cập nhật để toàn bộ 5 trụ cột tự đồng bộ.</div>
    </div>

    <nav class="pillar-nav">
      <a href="#p1">01. Sĩ số &amp; Giữ chân</a>
      <a href="#p2">02. Vận hành &amp; Chỉ số lớp</a>
      <a href="#p3">03. Năng lực &amp; Lộ trình môn</a>
      <a href="#p4">04. Dự báo &amp; Nhóm nguy cơ</a>
      <a href="#p5">05. Hành vi &amp; Khảo sát SV</a>
    </nav>

    <!-- Executive KPI Strip (Dynamic by Filter) -->
    <section class="kpi-grid" id="kpiStrip"></section>

    <!-- PILLAR 1: RETENTION & ATTRITION -->
    <section class="section" id="p1">
      <div class="sec-head">
        <div>
          <span class="sec-kicker">Trụ cột 01 · Sức khỏe sĩ số &amp; Giữ chân</span>
          <h2>Cơ cấu trạng thái học vụ &amp; Tỷ lệ giữ chân (HN vs TP.HCM)</h2>
          <p>Đánh giá khả năng giữ chân sinh viên theo từng khóa và cơ sở — tách rõ Đang học, Bảo lưu (có thể kéo lại) và Bỏ học / Đình chỉ.</p>
        </div>
      </div>
      <div class="grid-2">
        <div class="subcard">
          <div class="sub-title">Phân bố tỷ lệ trạng thái học vụ (% theo từng cơ sở)</div>
          <div class="chart-box"><canvas id="chartRetention"></canvas></div>
        </div>
        <div class="subcard">
          <div class="sub-title">Tỷ lệ giữ chân (% Đang học) theo 4 Khóa KS23 – KS26</div>
          <div class="chart-box"><canvas id="chartRetentionCohort"></canvas></div>
        </div>
      </div>
      <div class="insight alert" id="insightP1"></div>
    </section>

    <!-- PILLAR 2: OPERATIONAL LEARNING METRICS -->
    <section class="section" id="p2">
      <div class="sec-head">
        <div>
          <span class="sec-kicker">Trụ cột 02 · Kỷ luật vận hành học tập (LMS thực thời)</span>
          <h2>So sánh chỉ số môn hiện tại (kèm đường chuẩn Tổng toàn hệ) &amp; Tách bảng CNTT / QTKD</h2>
          <p>Theo dõi 20 lớp chính khóa KS25–KS26 trên LMS (chụp ngày <b id="lblSnapDate"></b>). Đường nét đứt xanh lá thể hiện <b>mức bình quân toàn hệ PTIT</b>.</p>
        </div>
      </div>
      <div class="chart-box tall"><canvas id="chartOpsMetrics"></canvas></div>
      <div id="classTablesContainer" style="display:flex;flex-direction:column;gap:16px;"></div>
    </section>

    <!-- PILLAR 3: COMPETENCY & SKILL PROGRESSION -->
    <section class="section" id="p3">
      <div class="sec-head">
        <div>
          <span class="sec-kicker">Trụ cột 03 · Năng lực thực chất &amp; Đầu ra</span>
          <h2>Phân tầng năng lực 4 mức &amp; Đường cong tiến triển theo lộ trình môn</h2>
          <p>Đo chiều sâu năng lực thực hành/đồ án (Giỏi ≥80 · Khá 70–79 · TB 50–69 · Yếu &lt;50) đối chiếu với đường chuẩn Tổng toàn hệ.</p>
        </div>
      </div>
      <div class="subcard">
        <div class="sub-title">Phân tầng năng lực sinh viên đang học (% theo 4 mức điểm — kèm đường chuẩn Tổng toàn hệ)</div>
        <div class="chart-box"><canvas id="chartTiers"></canvas></div>
      </div>
      <div class="subcard">
        <div class="sub-title" id="lblCurveTitle">Đường cong tỷ lệ qua môn theo lộ trình môn cốt lõi (%)</div>
        <div class="chart-box tall"><canvas id="chartCurve"></canvas></div>
      </div>
      <div class="insight" id="insightP3"></div>
    </section>

    <!-- PILLAR 4: PREDICTIVE RISK & ROOT CAUSES -->
    <section class="section" id="p4">
      <div class="sec-head">
        <div>
          <span class="sec-kicker">Trụ cột 04 · Dự báo rủi ro &amp; Phân loại nhóm nguy cơ</span>
          <h2>Cơ cấu 3 tầng rủi ro &amp; 5 nhóm nguyên nhân gốc (HN vs TP.HCM)</h2>
          <p>Tách rõ nhóm SV có thể cứu nhanh trước thi (Thiếu BTVN / Trễ EL / R-point) khỏi nhóm vắng cứng (&gt;20%) hoặc bỏ học thực tế.</p>
        </div>
      </div>
      <div class="grid-2">
        <div class="subcard">
          <div class="sub-title">Cơ cấu 3 tầng rủi ro (Toàn hệ · Hà Nội · TP.HCM)</div>
          <div class="chart-box tall"><canvas id="chartRiskTiers"></canvas></div>
        </div>
        <div class="subcard">
          <div class="sub-title">5 nhóm nguyên nhân gốc (% trong nhóm SV nguy cơ)</div>
          <div class="chart-box tall"><canvas id="chartRiskCauses"></canvas></div>
        </div>
      </div>
      <div class="insight alert" id="insightP4"></div>
    </section>

    <!-- PILLAR 5: VOICE OF STUDENT & LEARNING BEHAVIOR -->
    <section class="section" id="p5">
      <div class="sec-head">
        <div>
          <span class="sec-kicker">Trụ cột 05 · Hành vi học tập &amp; Tiếng nói sinh viên</span>
          <h2>Khung giờ nộp bài tập (HN vs TP.HCM) &amp; Điểm nóng Khảo sát T12</h2>
          <p>Mỗi biểu đồ hiển thị toàn chiều ngang để dễ đọc nhãn số, không chồng chéo.</p>
        </div>
      </div>
      <div class="subcard">
        <div class="sub-title">Phân bố % lượt nộp BTVN theo 7 khung giờ (6,990 lượt · UTC+7 · kèm đường trung bình toàn hệ)</div>
        <div class="chart-box tall"><canvas id="chartSubmitHours"></canvas></div>
      </div>
      <div class="subcard">
        <div class="sub-title">Top 7 chủ đề nóng nhất từ Khảo sát T12 TP.HCM (234 phiếu · 99.6%)</div>
        <div class="chart-box tall"><canvas id="chartSurvey"></canvas></div>
      </div>
    </section>

    <footer class="footer">
      Phòng Quản lý Đào tạo · Rikkei Education · Dashboard Hệ Dài Hạn PTIT v2 (Chuẩn hóa 5 trụ cột &amp; So sánh HN vs TP.HCM)
    </footer>
  </main>

  <script>
    const PTIT = {payload_js};
    Chart.register(ChartDataLabels);
    Chart.defaults.font.family = "'Be Vietnam Pro', -apple-system, sans-serif";
    Chart.defaults.color = '#475569';

    const C_HN = '#1B365D';
    const C_HN_S = 'rgba(27, 54, 93, 0.88)';
    const C_HCM = '#C8102E';
    const C_HCM_S = 'rgba(200, 16, 46, 0.88)';

    const state = {{ cohort: 'ALL', campus: 'COMPARE', major: 'ALL' }};
    const charts = {{}};

    document.getElementById('lblGenAt').textContent = PTIT.generatedAt;
    document.getElementById('lblDqNote').textContent = PTIT.dataQualityNote;
    document.getElementById('lblSnapDate').textContent = PTIT.snapshotDate;

    function destroyChart(id) {{
      if (charts[id]) {{ charts[id].destroy(); delete charts[id]; }}
    }}

    function filterItems(arr, campOverride) {{
      return arr.filter((x) => {{
        if (state.cohort !== 'ALL' && x.co !== state.cohort) return false;
        if (state.major !== 'ALL' && x.ma !== state.major) return false;
        const c = campOverride || (state.campus === 'COMPARE' ? null : state.campus);
        if (c && x.ca !== c) return false;
        return true;
      }});
    }}

    function pct(a, b) {{ return b > 0 ? +(a * 100 / b).toFixed(1) : 0; }}
    function fmtPct(v) {{ return Number(v || 0).toFixed(1) + '%'; }}

    function calcRetention(rows) {{
      const n = rows.length;
      const act = rows.filter((r) => r.st === 'ĐANG HỌC').length;
      const bl = rows.filter((r) => r.st === 'BẢO LƯU').length;
      const bh = rows.filter((r) => r.st === 'BỎ HỌC').length;
      const dc = rows.filter((r) => r.st === 'ĐÌNH CHỈ').length;
      return {{ n, act, bl, bh, dc, retPct: pct(act, n), dropPct: pct(bl + bh + dc, n) }};
    }}

    function calcOps(clsRows) {{
      const tot = clsRows.reduce((s, c) => s + c.n, 0);
      if (!tot) return {{ tot: 0, cc: 0, bt: 0, elig: 0, pass: 0, g: 0, a: 0, r: 0 }};
      const wAvg = (k) => +(clsRows.reduce((s, c) => s + c[k] * c.n, 0) / tot).toFixed(1);
      return {{
        tot,
        cc: wAvg('cc'),
        bt: wAvg('bt'),
        elig: wAvg('elig'),
        pass: wAvg('pass'),
        g: clsRows.reduce((s, c) => s + c.g, 0),
        a: clsRows.reduce((s, c) => s + c.a, 0),
        r: clsRows.reduce((s, c) => s + c.r, 0),
      }};
    }}

    function calcComp(rows) {{
      const act = rows.filter((r) => r.st === 'ĐANG HỌC');
      const withSc = act.filter((r) => r.sc !== null);
      const withDec = act.filter((r) => r.d0 !== null);
      const avgSc = withSc.length ? +(withSc.reduce((s, r) => s + r.sc, 0) / withSc.length).toFixed(1) : 0;
      const g = withSc.filter((r) => r.ti === 'G').length;
      const k = withSc.filter((r) => r.ti === 'K').length;
      const t = withSc.filter((r) => r.ti === 'T').length;
      const y = withSc.filter((r) => r.ti === 'Y').length;
      const d0 = withDec.filter((r) => r.d0 === 1).length;
      const d3 = withDec.filter((r) => r.d3 === 1).length;
      return {{
        nSc: withSc.length,
        avgSc,
        gPct: pct(g, withSc.length),
        kPct: pct(k, withSc.length),
        tPct: pct(t, withSc.length),
        yPct: pct(y, withSc.length),
        gkPct: pct(g + k, withSc.length),
        d0Pct: pct(d0, withDec.length),
        d3Pct: pct(d3, withDec.length),
      }};
    }}

    const C_TOT = '#0F766E';

    function buildDatasets(hnData, hcmData, labelSuffix = '', totalBenchData = null) {{
      const ds = [];
      if (state.campus !== 'HCM') {{
        ds.push({{
          type: 'bar', label: 'Hà Nội' + labelSuffix, data: hnData,
          backgroundColor: C_HN_S, borderColor: C_HN, borderRadius: 6,
          maxBarThickness: 36, categoryPercentage: 0.66, barPercentage: 0.78, order: 2
        }});
      }}
      if (state.campus !== 'HN') {{
        ds.push({{
          type: 'bar', label: 'TP.HCM' + labelSuffix, data: hcmData,
          backgroundColor: C_HCM_S, borderColor: C_HCM, borderRadius: 6,
          maxBarThickness: 36, categoryPercentage: 0.66, barPercentage: 0.78, order: 2
        }});
      }}
      if (Array.isArray(totalBenchData)) {{
        ds.push({{
          type: 'line',
          label: 'Mức tổng toàn hệ',
          data: totalBenchData,
          borderColor: C_TOT,
          backgroundColor: C_TOT,
          borderWidth: 2.4,
          borderDash: [6, 4],
          pointRadius: 4,
          pointBackgroundColor: '#FFFFFF',
          pointBorderColor: C_TOT,
          pointBorderWidth: 2,
          tension: 0.15,
          order: 1,
          datalabels: {{ display: false }}
        }});
      }}
      return ds;
    }}

    function renderClassTableBlock(title, badgeCls, rows) {{
      if (!rows.length) return '';
      const agg = calcOps(rows);
      const bodyHtml = rows.map((c) => {{
        const stBadge = c.pass < 72 ? '<span class="badge b-red">Báo động</span>' : (c.pass < 85 ? '<span class="badge b-amber">Đôn đốc</span>' : '<span class="badge b-ok">Chuẩn mực</span>');
        const campBadge = c.ca === 'HCM' ? '<span class="badge b-hcm">TP.HCM</span>' : '<span class="badge b-hn">Hà Nội</span>';
        return `<tr>
          <td><b>${{c.cls}}</b></td>
          <td>${{c.co}}</td>
          <td>${{campBadge}}</td>
          <td>${{c.course}}</td>
          <td class="num">${{c.n}}</td>
          <td class="num" style="${{c.cc >= 20 ? 'color:var(--danger);font-weight:700;' : ''}}">${{c.cc.toFixed(1)}}%</td>
          <td class="num">${{c.bt.toFixed(1)}}%</td>
          <td class="num"><b>${{c.elig.toFixed(1)}}%</b></td>
          <td class="num" style="font-weight:800;color:${{c.pass < 75 ? 'var(--danger)' : (c.pass < 85 ? 'var(--warn)' : 'var(--ok)')}};">${{c.pass.toFixed(1)}}%</td>
          <td>${{stBadge}}</td>
        </tr>`;
      }}).join('');
      return `
        <div class="subcard">
          <div class="sub-title" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
            <span><span class="badge ${{badgeCls}}" style="margin-right:6px;">${{title}}</span> ${{rows.length}} lớp · ${{agg.tot}} sinh viên</span>
            <span style="font-size:12px;color:var(--subtle);font-weight:600;">TB ngành: Đủ ĐK thi <b style="color:var(--text)">${{agg.elig.toFixed(1)}}%</b> · Dự báo pass <b style="color:var(--text)">${{agg.pass.toFixed(1)}}%</b></span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Lớp học</th><th>Khóa</th><th>Cơ sở</th><th>Môn hiện tại</th>
                  <th class="num">Sĩ số</th><th class="num">Vắng CC</th><th class="num">Thiếu BTVN</th>
                  <th class="num">Đủ ĐK thi</th><th class="num">Dự báo qua môn</th><th>Mức độ</th>
                </tr>
              </thead>
              <tbody>
                ${{bodyHtml}}
                <tr style="background:#F1F5F9;font-weight:700;">
                  <td colspan="4">Bình quân ${{title}} (${{rows.length}} lớp)</td>
                  <td class="num">${{agg.tot}}</td>
                  <td class="num">${{agg.cc.toFixed(1)}}%</td>
                  <td class="num">${{agg.bt.toFixed(1)}}%</td>
                  <td class="num">${{agg.elig.toFixed(1)}}%</td>
                  <td class="num">${{agg.pass.toFixed(1)}}%</td>
                  <td>—</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>`;
    }}

    function renderAll() {{
      const stAll = filterItems(PTIT.students, null);
      const stHN = filterItems(PTIT.students, 'HN');
      const stHCM = filterItems(PTIT.students, 'HCM');
      const retAll = calcRetention(stAll);
      const retHN = calcRetention(stHN);
      const retHCM = calcRetention(stHCM);

      const clsAll = filterItems(PTIT.classes, null);
      const clsHN = filterItems(PTIT.classes, 'HN');
      const clsHCM = filterItems(PTIT.classes, 'HCM');
      const opsAll = calcOps(clsAll);
      const opsHN = calcOps(clsHN);
      const opsHCM = calcOps(clsHCM);

      const compAll = calcComp(stAll);
      const compHN = calcComp(stHN);
      const compHCM = calcComp(stHCM);

      // 0. KPI Strip
      const diffRet = +(retHCM.retPct - retHN.retPct).toFixed(1);
      const diffElig = +(opsHCM.elig - opsHN.elig).toFixed(1);
      const diffGK = +(compHCM.gkPct - compHN.gkPct).toFixed(1);
      const redHN = pct(opsHN.r, opsHN.tot);
      const redHCM = pct(opsHCM.r, opsHCM.tot);
      const diffRed = +(redHCM - redHN).toFixed(1);

      const kpiCards = [
        {{
          lbl: 'Tỷ lệ giữ chân (Đang học)',
          hn: retHN.n ? fmtPct(retHN.retPct) : '—',
          hcm: retHCM.n ? fmtPct(retHCM.retPct) : '—',
          delta: (retHN.n && retHCM.n) ? ((diffRet >= 0 ? '+' : '') + diffRet + ' điểm %') : '1 cơ sở',
          dCls: diffRet < -3 ? 'd-bad' : (diffRet > 2 ? 'd-good' : 'd-neutral'),
          foot: `Đang học: HN <b>${{retHN.act}}/${{retHN.n}}</b> · HCM <b>${{retHCM.act}}/${{retHCM.n}}</b> SV`
        }},
        {{
          lbl: 'Đủ ĐK dự thi (Môn hiện tại)',
          hn: opsHN.tot ? fmtPct(opsHN.elig) : '—',
          hcm: opsHCM.tot ? fmtPct(opsHCM.elig) : '—',
          delta: (opsHN.tot && opsHCM.tot) ? ((diffElig >= 0 ? '+' : '') + diffElig + ' điểm %') : 'KS25–26',
          dCls: diffElig < -3 ? 'd-bad' : (diffElig > 2 ? 'd-good' : 'd-neutral'),
          foot: `Dự báo qua môn v3.1: HN <b>${{opsHN.tot ? fmtPct(opsHN.pass) : '—'}}</b> · HCM <b>${{opsHCM.tot ? fmtPct(opsHCM.pass) : '—'}}</b>`
        }},
        {{
          lbl: 'Năng lực Giỏi + Khá (≥70 điểm)',
          hn: compHN.nSc ? fmtPct(compHN.gkPct) : '—',
          hcm: compHCM.nSc ? fmtPct(compHCM.gkPct) : '—',
          delta: (compHN.nSc && compHCM.nSc) ? ((diffGK >= 0 ? '+' : '') + diffGK + ' điểm %') : 'Đang học',
          dCls: diffGK < -5 ? 'd-bad' : (diffGK > 3 ? 'd-good' : 'd-neutral'),
          foot: `Điểm TB: HN <b>${{compHN.avgSc || '—'}}</b> (nợ ≥3 môn: ${{compHN.d3Pct}}%) · HCM <b>${{compHCM.avgSc || '—'}}</b> (${{compHCM.d3Pct}}%)`
        }},
        {{
          lbl: 'SV Nguy cơ rất cao (Mức Đỏ)',
          hn: opsHN.tot ? fmtPct(redHN) : '—',
          hcm: opsHCM.tot ? fmtPct(redHCM) : '—',
          delta: (opsHN.tot && opsHCM.tot) ? ((diffRed >= 0 ? '+' : '') + diffRed + ' điểm %') : 'KS25–26',
          dCls: diffRed > 2 ? 'd-bad' : (diffRed < -2 ? 'd-good' : 'd-neutral'),
          foot: `Số lượng Mức Đỏ: HN <b>${{opsHN.r}} SV</b> · HCM <b>${{opsHCM.r}} SV</b>`
        }},
      ];
      document.getElementById('kpiStrip').innerHTML = kpiCards.map((k) => `
        <div class="kpi-card">
          <div class="kpi-top"><div class="kpi-lbl">${{k.lbl}}</div><span class="delta ${{k.dCls}}">${{k.delta}}</span></div>
          <div class="kpi-nums">
            <div class="kpi-col hn"><div class="camp">Hà Nội</div><div class="val">${{state.campus === 'HCM' ? '—' : k.hn}}</div></div>
            <div class="kpi-div"></div>
            <div class="kpi-col hcm"><div class="camp">TP.HCM</div><div class="val">${{state.campus === 'HN' ? '—' : k.hcm}}</div></div>
          </div>
          <div class="kpi-foot">${{k.foot}}</div>
        </div>
      `).join('');

      // 1. Pillar 1 Charts (kèm đường mức tổng toàn hệ)
      destroyChart('chartRetention');
      charts.chartRetention = new Chart(document.getElementById('chartRetention'), {{
        type: 'bar',
        data: {{
          labels: ['Đang học', 'Bảo lưu', 'Bỏ học', 'Đình chỉ'],
          datasets: buildDatasets(
            [pct(retHN.act, retHN.n), pct(retHN.bl, retHN.n), pct(retHN.bh, retHN.n), pct(retHN.dc, retHN.n)],
            [pct(retHCM.act, retHCM.n), pct(retHCM.bl, retHCM.n), pct(retHCM.bh, retHCM.n), pct(retHCM.dc, retHCM.n)],
            '',
            [pct(retAll.act, retAll.n), pct(retAll.bl, retAll.n), pct(retAll.bh, retAll.n), pct(retAll.dc, retAll.n)]
          )
        }},
        options: {{
          responsive: true, maintainAspectRatio: false,
          layout: {{ padding: {{ top: 28, right: 8 }} }},
          plugins: {{
            legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, padding: 12, font: {{ weight: '600', size: 11.5 }} }} }},
            datalabels: {{
              anchor: 'end', align: 'top', offset: 3, clamp: true,
              font: {{ weight: '700', size: 10 }},
              formatter: (v) => v >= 1 ? v.toFixed(1) + '%' : ''
            }}
          }},
          scales: {{ y: {{ beginAtZero: true, max: 112, ticks: {{ callback: (v) => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
        }}
      }});

      const coList = ['KS23', 'KS24', 'KS25', 'KS26'];
      const coRetAll = coList.map((c) => calcRetention(PTIT.students.filter((s) => s.co === c && (state.major === 'ALL' || s.ma === state.major))).retPct);
      const coRetHN = coList.map((c) => calcRetention(PTIT.students.filter((s) => s.co === c && s.ca === 'HN' && (state.major === 'ALL' || s.ma === state.major))).retPct);
      const coRetHCM = coList.map((c) => calcRetention(PTIT.students.filter((s) => s.co === c && s.ca === 'HCM' && (state.major === 'ALL' || s.ma === state.major))).retPct);
      destroyChart('chartRetentionCohort');
      charts.chartRetentionCohort = new Chart(document.getElementById('chartRetentionCohort'), {{
        type: 'bar',
        data: {{ labels: coList, datasets: buildDatasets(coRetHN, coRetHCM, '', coRetAll) }},
        options: {{
          responsive: true, maintainAspectRatio: false,
          layout: {{ padding: {{ top: 28, right: 8 }} }},
          plugins: {{
            legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, padding: 12, font: {{ weight: '600', size: 11.5 }} }} }},
            datalabels: {{
              anchor: 'end', align: 'top', offset: 3, clamp: true,
              font: {{ weight: '700', size: 10 }},
              formatter: (v) => v > 0 ? v.toFixed(1) + '%' : ''
            }}
          }},
          scales: {{ y: {{ beginAtZero: true, max: 115, ticks: {{ callback: (v) => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
        }}
      }});

      document.getElementById('insightP1').innerHTML =
        `<strong>Đối chiếu với Mức tổng toàn hệ (${{retAll.retPct}}% đang học):</strong> Trong lát cắt đang chọn (<b>${{state.cohort === 'ALL' ? 'Toàn hệ PTIT' : state.cohort}}</b> · <b>${{state.major === 'ALL' ? 'Tất cả ngành' : state.major}}</b>), tỷ lệ hao hụt ở <b>Hà Nội là ${{retHN.dropPct}}% (${{retHN.bl + retHN.bh + retHN.dc}} SV)</b>, <b>TP.HCM là ${{retHCM.dropPct}}% (${{retHCM.bl + retHCM.bh + retHCM.dc}} SV)</b> so với bình quân chung <b>${{retAll.dropPct}}%</b>.`;

      // 2. Pillar 2 Chart (kèm đường mức tổng) & Tách bảng CNTT / QTKD
      destroyChart('chartOpsMetrics');
      charts.chartOpsMetrics = new Chart(document.getElementById('chartOpsMetrics'), {{
        type: 'bar',
        data: {{
          labels: ['Vắng chuyên cần', 'Thiếu BTVN', 'Đủ ĐK dự thi', 'Dự báo qua môn v3.1'],
          datasets: buildDatasets(
            [opsHN.cc, opsHN.bt, opsHN.elig, opsHN.pass],
            [opsHCM.cc, opsHCM.bt, opsHCM.elig, opsHCM.pass],
            '',
            [opsAll.cc, opsAll.bt, opsAll.elig, opsAll.pass]
          )
        }},
        options: {{
          responsive: true, maintainAspectRatio: false,
          layout: {{ padding: {{ top: 28, right: 12 }} }},
          plugins: {{
            legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, padding: 14, font: {{ weight: '600', size: 12 }} }} }},
            datalabels: {{ anchor: 'end', align: 'top', offset: 4, font: {{ weight: '700', size: 11.5 }}, formatter: (v) => v > 0 ? v.toFixed(1) + '%' : '' }}
          }},
          scales: {{ y: {{ beginAtZero: true, max: 112, ticks: {{ callback: (v) => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
        }}
      }});

      const shownClasses = filterItems(PTIT.classes).sort((a, b) => a.pass - b.pass);
      const cnttClasses = shownClasses.filter((c) => c.ma === 'CNTT');
      const qtkdClasses = shownClasses.filter((c) => c.ma === 'QTKD');
      const containerTbl = document.getElementById('classTablesContainer');
      if (!shownClasses.length) {{
        containerTbl.innerHTML = '<div class="subcard" style="text-align:center;color:var(--subtle);padding:20px;">Khóa đang chọn hiện không nằm trong 20 lớp học phần KS25–KS26 đang chạy trên LMS (xem Trụ cột 1 &amp; 3 để theo dõi giữ chân và kết quả ĐGNL).</div>';
      }} else {{
        containerTbl.innerHTML =
          renderClassTableBlock('Khối ngành CNTT', 'b-hn', cnttClasses) +
          renderClassTableBlock('Khối ngành QTKD', 'b-amber', qtkdClasses);
      }}

      // 3. Pillar 3 Charts (Full-width, non-overlapping dynamic labels + Total benchmark line)
      destroyChart('chartTiers');
      charts.chartTiers = new Chart(document.getElementById('chartTiers'), {{
        type: 'bar',
        data: {{
          labels: ['Giỏi (≥80)', 'Khá (70–79)', 'Trung bình (50–69)', 'Yếu (<50)'],
          datasets: buildDatasets(
            [compHN.gPct, compHN.kPct, compHN.tPct, compHN.yPct],
            [compHCM.gPct, compHCM.kPct, compHCM.tPct, compHCM.yPct],
            '',
            [compAll.gPct, compAll.kPct, compAll.tPct, compAll.yPct]
          )
        }},
        options: {{
          responsive: true, maintainAspectRatio: false,
          layout: {{ padding: {{ top: 28, right: 12 }} }},
          plugins: {{
            legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, padding: 14, font: {{ weight: '600', size: 12 }} }} }},
            datalabels: {{ anchor: 'end', align: 'top', offset: 4, font: {{ weight: '700', size: 11 }}, formatter: (v) => v > 0 ? v.toFixed(1) + '%' : '' }}
          }},
          scales: {{ y: {{ beginAtZero: true, max: 82, ticks: {{ callback: (v) => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
        }}
      }});

      const curveKey = state.cohort === 'ALL' ? 'KS25' : state.cohort;
      const curveObj = PTIT.curves[curveKey] || PTIT.curves.KS25;
      const curveAvg = curveObj.labels.map((_, i) => +(((curveObj.hn[i] || 0) + (curveObj.hcm[i] || 0)) / 2).toFixed(1));
      document.getElementById('lblCurveTitle').textContent =
        curveKey === 'KS24' || curveKey === 'KS23'
          ? 'Kết quả Đánh giá năng lực KS24 theo 4 kỹ năng (Tỷ lệ Đạt % — kèm đường chuẩn trung bình)'
          : `Đường cong tỷ lệ qua môn cốt lõi (${{curveKey === 'KS26' ? 'KS26 Kỳ I' : 'KS25-CNTT Kỳ I → Kỳ II'}})`;

      const lineDs = [];
      if (state.campus !== 'HCM') {{
        lineDs.push({{
          label: 'Hà Nội (%)', data: curveObj.hn, borderColor: C_HN, backgroundColor: 'rgba(27,54,93,.06)',
          borderWidth: 3, pointRadius: 5, pointBackgroundColor: C_HN, tension: 0.22,
          datalabels: {{
            align: (ctx) => {{
              const hnV = curveObj.hn[ctx.dataIndex] ?? 0;
              const hcmV = curveObj.hcm[ctx.dataIndex] ?? 0;
              return hnV >= hcmV ? 'top' : 'bottom';
            }},
            offset: 7, font: {{ weight: '700', size: 11 }}, color: C_HN,
            formatter: (v) => v > 0 ? v.toFixed(1) + '%' : ''
          }}
        }});
      }}
      if (state.campus !== 'HN') {{
        lineDs.push({{
          label: 'TP.HCM (%)', data: curveObj.hcm, borderColor: C_HCM, backgroundColor: 'rgba(200,16,46,.06)',
          borderWidth: 3, pointRadius: 5, pointBackgroundColor: C_HCM, tension: 0.22,
          datalabels: {{
            align: (ctx) => {{
              const hnV = curveObj.hn[ctx.dataIndex] ?? 0;
              const hcmV = curveObj.hcm[ctx.dataIndex] ?? 0;
              return hcmV > hnV ? 'top' : 'bottom';
            }},
            offset: 7, font: {{ weight: '700', size: 11 }}, color: C_HCM,
            formatter: (v) => v > 0 ? v.toFixed(1) + '%' : ''
          }}
        }});
      }}
      lineDs.push({{
        label: 'Mức trung bình chung', data: curveAvg, borderColor: C_TOT, borderWidth: 2,
        borderDash: [6, 4], pointRadius: 0, tension: 0.22, datalabels: {{ display: false }}
      }});

      destroyChart('chartCurve');
      charts.chartCurve = new Chart(document.getElementById('chartCurve'), {{
        type: 'line',
        data: {{ labels: curveObj.labels, datasets: lineDs }},
        options: {{
          responsive: true, maintainAspectRatio: false,
          layout: {{ padding: {{ top: 28, right: 20, bottom: 10 }} }},
          plugins: {{
            legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, padding: 14, font: {{ weight: '600', size: 12 }} }} }}
          }},
          scales: {{ y: {{ beginAtZero: true, max: 112, ticks: {{ callback: (v) => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
        }}
      }});

      document.getElementById('insightP3').innerHTML =
        `<strong>Đọc sâu Năng lực:</strong> Tỷ lệ SV không nợ môn: <b>Toàn hệ ${{compAll.d0Pct}}%</b> (HN ${{compHN.d0Pct}}% · HCM ${{compHCM.d0Pct}}%); nhóm nợ ≥3 môn: <b>Toàn hệ ${{compAll.d3Pct}}%</b> (HN ${{compHN.d3Pct}}% · HCM ${{compHCM.d3Pct}}%). Trên lộ trình KS25-CNTT, TP.HCM dẫn trước cả 5 môn nền tảng nhưng <b>gãy mạnh khi bước sang Backend (Python 55.6% → FastAPI 44.3%)</b>.`;

      // 4. Pillar 4 Charts (thêm dòng Toàn hệ để đối chiếu)
      const rtLabels = [];
      const rtG = [], rtA = [], rtR = [];
      if (opsAll.tot) {{
        rtLabels.push(`Toàn hệ PTIT (${{opsAll.tot}} SV)`);
        rtG.push(pct(opsAll.g, opsAll.tot)); rtA.push(pct(opsAll.a, opsAll.tot)); rtR.push(pct(opsAll.r, opsAll.tot));
      }}
      if (state.campus !== 'HCM' && opsHN.tot) {{
        rtLabels.push(`Hà Nội (${{opsHN.tot}} SV)`);
        rtG.push(pct(opsHN.g, opsHN.tot)); rtA.push(pct(opsHN.a, opsHN.tot)); rtR.push(pct(opsHN.r, opsHN.tot));
      }}
      if (state.campus !== 'HN' && opsHCM.tot) {{
        rtLabels.push(`TP.HCM (${{opsHCM.tot}} SV)`);
        rtG.push(pct(opsHCM.g, opsHCM.tot)); rtA.push(pct(opsHCM.a, opsHCM.tot)); rtR.push(pct(opsHCM.r, opsHCM.tot));
      }}
      destroyChart('chartRiskTiers');
      charts.chartRiskTiers = new Chart(document.getElementById('chartRiskTiers'), {{
        type: 'bar',
        data: {{
          labels: rtLabels.length ? rtLabels : ['Không có lớp đang học'],
          datasets: [
            {{ label: 'An toàn (Xanh)', data: rtG, backgroundColor: '#0F766E', borderRadius: 5, barThickness: 28 }},
            {{ label: 'Cần kèm sát (Vàng)', data: rtA, backgroundColor: '#F59E0B', borderRadius: 5, barThickness: 28 }},
            {{ label: 'Nguy cơ rất cao (Đỏ)', data: rtR, backgroundColor: '#C8102E', borderRadius: 5, barThickness: 28 }},
          ]
        }},
        options: {{
          indexAxis: 'y', responsive: true, maintainAspectRatio: false,
          plugins: {{
            legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ weight: '600', size: 11.5 }} }} }},
            datalabels: {{ color: '#fff', font: {{ weight: '700', size: 11 }}, display: (ctx) => ctx.dataset.data[ctx.dataIndex] >= 5.5, formatter: (v) => v.toFixed(1) + '%' }}
          }},
          scales: {{ x: {{ stacked: true, max: 100, ticks: {{ callback: (v) => v + '%' }} }}, y: {{ stacked: true, grid: {{ display: false }} }} }}
        }}
      }});

      const rcAll = filterItems(PTIT.riskCauses, null);
      const rcHN = filterItems(PTIT.riskCauses, 'HN');
      const rcHCM = filterItems(PTIT.riskCauses, 'HCM');
      const causeKeys = [
        ['BT_EL', 'Thiếu BTVN / Trễ EL / R-point'],
        ['AMBER', 'Đủ ĐK thi nhưng cần kèm sát'],
        ['CC', 'Vắng chuyên cần (>20%)'],
        ['INACTIVE', 'Bỏ học thực tế / Bảo lưu'],
        ['DUAL', 'Vi phạm kép (CC + BTVN)'],
      ];
      const rcDataHN = causeKeys.map(([k]) => pct(rcHN.filter((x) => x.cause === k).length, rcHN.length));
      const rcDataHCM = causeKeys.map(([k]) => pct(rcHCM.filter((x) => x.cause === k).length, rcHCM.length));
      destroyChart('chartRiskCauses');
      charts.chartRiskCauses = new Chart(document.getElementById('chartRiskCauses'), {{
        type: 'bar',
        data: {{ labels: causeKeys.map((x) => x[1]), datasets: buildDatasets(rcDataHN, rcDataHCM, ' (% nguy cơ)') }},
        options: {{
          indexAxis: 'y', responsive: true, maintainAspectRatio: false,
          layout: {{ padding: {{ right: 56 }} }},
          plugins: {{
            legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ weight: '600', size: 11.5 }} }} }},
            datalabels: {{ anchor: 'end', align: 'right', offset: 5, font: {{ weight: '700', size: 10.5 }}, formatter: (v) => v > 0 ? v.toFixed(1) + '%' : '' }}
          }},
          scales: {{ x: {{ beginAtZero: true, max: 68, ticks: {{ callback: (v) => v + '%' }}, grid: {{ color: '#EEF2F6' }} }}, y: {{ grid: {{ display: false }} }} }}
        }}
      }});

      document.getElementById('insightP4').innerHTML =
        `<strong>Cơ hội cứu điểm trước thi:</strong> Toàn hệ có <b>${{opsAll.r}} SV Mức Đỏ (${{pct(opsAll.r, opsAll.tot)}}%)</b>. Riêng TP.HCM, <b>${{rcDataHCM[0] || 0}}%</b> SV nguy cơ chỉ vướng <b>BTVN / E-learning / R-point</b> (có thể kéo lại trong 5 ngày), trong khi <b>Bỏ học thực tế</b> chiếm <b>${{rcDataHCM[3] || 0}}%</b> nhóm nguy cơ (cao gấp ~7 lần Hà Nội).`;
    }}

    // 5. Pillar 5 Static Charts (Full-width, kèm đường trung bình toàn hệ, không đè chữ)
    const submitAvg = PTIT.submitHours.labels.map((_, i) => +(((PTIT.submitHours.hn[i] * 4751) + (PTIT.submitHours.hcm[i] * 2239)) / 6990).toFixed(1));
    new Chart(document.getElementById('chartSubmitHours'), {{
      type: 'bar',
      data: {{
        labels: PTIT.submitHours.labels,
        datasets: [
          {{ type: 'bar', label: 'Hà Nội (% lượt nộp)', data: PTIT.submitHours.hn, backgroundColor: C_HN_S, borderRadius: 6, maxBarThickness: 36, order: 2 }},
          {{ type: 'bar', label: 'TP.HCM (% lượt nộp)', data: PTIT.submitHours.hcm, backgroundColor: C_HCM_S, borderRadius: 6, maxBarThickness: 36, order: 2 }},
          {{ type: 'line', label: 'Mức tổng toàn hệ', data: submitAvg, borderColor: C_TOT, borderWidth: 2.2, borderDash: [6, 4], pointRadius: 3.5, pointBackgroundColor: '#fff', tension: 0.2, order: 1, datalabels: {{ display: false }} }},
        ]
      }},
      options: {{
        responsive: true, maintainAspectRatio: false,
        layout: {{ padding: {{ top: 26, right: 12 }} }},
        plugins: {{
          legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, padding: 14, font: {{ weight: '600', size: 12 }} }} }},
          datalabels: {{ anchor: 'end', align: 'top', offset: 3, font: {{ weight: '700', size: 10.5 }}, formatter: (v) => v.toFixed(1) + '%' }}
        }},
        scales: {{ y: {{ beginAtZero: true, max: 36, ticks: {{ callback: (v) => v + '%', stepSize: 6 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
      }}
    }});

    new Chart(document.getElementById('chartSurvey'), {{
      type: 'bar',
      data: {{
        labels: PTIT.surveyT12.themes.map((t) => t.label),
        datasets: [{{
          label: 'Số lượt sinh viên phản ánh (T12)',
          data: PTIT.surveyT12.themes.map((t) => t.count),
          backgroundColor: ['#C8102E', '#DC2626', '#E11D48', '#D97706', '#1B365D', '#334155', '#64748B'],
          borderRadius: 6,
          barThickness: 24
        }}]
      }},
      options: {{
        indexAxis: 'y', responsive: true, maintainAspectRatio: false,
        layout: {{ padding: {{ right: 64, top: 4 }} }},
        plugins: {{
          legend: {{ display: false }},
          datalabels: {{ anchor: 'end', align: 'right', offset: 6, font: {{ weight: '700', size: 11.5 }}, color: '#0F172A', formatter: (v) => v + ' lượt' }}
        }},
        scales: {{ x: {{ beginAtZero: true, max: 32, grid: {{ color: '#EEF2F6' }} }}, y: {{ grid: {{ display: false }}, ticks: {{ font: {{ size: 11.5, weight: '600' }} }} }} }}
      }}
    }});

    // Wire segment filters
    function bindSeg(segId, key) {{
      const el = document.getElementById(segId);
      el.querySelectorAll('button').forEach((btn) => {{
        btn.addEventListener('click', () => {{
          state[key] = btn.getAttribute('data-val');
          el.querySelectorAll('button').forEach((b) => b.classList.toggle('active', b === btn));
          renderAll();
        }});
      }});
    }}
    bindSeg('segCohort', 'cohort');
    bindSeg('segCampus', 'campus');
    bindSeg('segMajor', 'major');

    renderAll();

    // Auto-refresh live payload every 5 min when hosted online (synced every 30 min by GitHub Actions)
    async function syncLivePayload() {{
      try {{
        const res = await fetch('ptit_dashboard_v2_payload.json?t=' + Date.now(), {{ cache: 'no-store' }});
        if (!res.ok) return;
        const fresh = await res.json();
        if (fresh && fresh.generatedAt && fresh.generatedAt !== PTIT.generatedAt) {{
          Object.assign(PTIT, fresh);
          renderAll();
        }}
      }} catch (e) {{ /* offline file:// mode uses embedded snapshot */ }}
    }}
    if (location.protocol.startsWith('http')) {{
      syncLivePayload();
      setInterval(syncLivePayload, 300000);
    }}
  </script>
</body>
</html>
"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    return OUT_HTML, OUT_PAYLOAD


if __name__ == "__main__":
    html_p, json_p = build_ptit_dashboard_v2()
    print(f"OK HTML: {html_p} ({html_p.stat().st_size:,} bytes)")
    print(f"OK JSON: {json_p} ({json_p.stat().st_size:,} bytes)")
