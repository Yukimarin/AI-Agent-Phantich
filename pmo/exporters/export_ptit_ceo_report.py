"""Báo cáo Tình hình Đào tạo Hệ Đại học PTIT — Bản Trình Ban Giám đốc (Tách bạch theo từng Khóa).

Thiết kế Hybrid tối ưu cho Tổng Giám đốc:
  - Dải quy mô đầu trang chỉ tổng hợp số lượng tuyệt đối (không trộn tỷ lệ giữa các khóa).
  - Thanh lọc nhanh: Tổng quan 4 khóa | KS26 | KS25 | KS24 | KS23.
  - Mặc định hiển thị 4 thẻ hành trình theo đúng giai đoạn từng khóa + 2 biểu đồ đối chiếu HN vs TP.HCM + Bảng ma trận 4 Khóa × 2 Cơ sở.
  - Bấm chọn từng khóa để xem chi tiết tách riêng CNTT và QTKD của đúng khóa đó.
  - Ngôn từ quản lý giáo dục tự nhiên, bỏ bảng giải thích dài dòng.

Đầu ra:
  - output/01_rikkei_bi/06_Bao_Cao_Dieu_Hanh_PTIT_Executive.html
  - output/01_rikkei_bi/ceo_ptit_payload.json
  - Tùy chọn `--send-lark`: Gửi thẻ báo cáo trực quan theo từng khóa vào nhóm Lark.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

from pmo.config import OUTPUT_DIR, ROOT, _load_dotenv

MASTER_XLSX = ROOT / "data" / "inputs" / "Quan_ly_hoc_vien_Rikkei_Education.xlsx"
S360_PATH = ROOT / "data" / "crm" / "students_360.json"
RISK_PATH = ROOT / "data" / "processed" / "ptit_risk_forecast.json"
SURVEY_PATH = ROOT / "data" / "processed" / "hcm_t12_survey_summary.json"
OUT_HTML = OUTPUT_DIR / "01_rikkei_bi" / "06_Bao_Cao_Dieu_Hanh_PTIT_Executive.html"
OUT_JSON = OUTPUT_DIR / "01_rikkei_bi" / "ceo_ptit_payload.json"

COHORTS = ("KS26", "KS25", "KS24", "KS23")


def _pct(a: float, b: float) -> float:
    return round(a * 100.0 / b, 1) if b > 0 else 0.0


def _is_clean_settled_course(cc: str, coh: str) -> bool:
    u = str(cc or "").strip().upper()
    if not u or u.startswith(("ENG", "JPN")) or "RETAKE" in u or "RL" in u:
        return False
    if coh == "KS25" and ("K24" in u or "K23" in u):
        return False
    if coh == "KS26" and ("K25" in u or "K24" in u or "K23" in u):
        return False
    return True


def compute_ceo_ptit_payload() -> dict[str, Any]:
    """Tổng hợp chính xác số liệu theo từng khóa (KS23–KS26) × Cơ sở (HN/HCM) × Ngành (CNTT/QTKD)."""
    wb = openpyxl.load_workbook(MASTER_XLSX, read_only=True, data_only=True)
    ws = wb["Student"]
    ws.reset_dimensions()
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(h or "").strip() for h in rows[0]]
    idx = {h: i for i, h in enumerate(hdr)}

    def g(r, col: str) -> str:
        i = idx.get(col, -1)
        return str(r[i]).strip() if 0 <= i < len(r) and r[i] is not None else ""

    # Retention buckets keyed by (coh, camp, maj) where '*' means aggregate
    ret_b: dict[tuple[str, str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for r in rows[1:]:
        loai = g(r, "Loại hình khóa học")
        if "PTIT" not in loai.upper() or g(r, "Tình trạng nhập học") != "Đã nhập học":
            continue
        maj = "QTKD" if "QTKD" in loai.upper() else "CNTT"
        cs = g(r, "Cơ sở đào tạo").upper()
        lop = g(r, "Mã lớp hiện tại") or g(r, "Lớp học hiện tại") or ""
        ma = g(r, "Mã học viên/ sinh viên").upper()
        khoa_raw = (g(r, "Khóa (Theo mã lớp học)") or g(r, "Khóa (Theo MSSV)") or "").upper()
        camp = "HCM" if ("HCM" in cs or "HỒ CHÍ MINH" in cs or lop.upper().startswith("HCM") or ma.startswith("N2")) else "HN"
        comb = f"{khoa_raw} {lop} {ma}".upper()
        if any(k in comb for k in ("KS26", "K26", "B26", "N26", "PTIT-K4")):
            coh = "KS26"
        elif any(k in comb for k in ("KS25", "K25", "B25", "N25", "PTIT-K3")):
            coh = "KS25"
        elif any(k in comb for k in ("KS24", "K24", "B24", "N24", "PTIT-K2")):
            coh = "KS24"
        elif any(k in comb for k in ("KS23", "K23", "B23", "N23", "PTIT-K1")):
            coh = "KS23"
        else:
            continue

        st_raw = g(r, "Tình trạng học viên").lower()
        if "bảo lưu" in st_raw or "nghỉ học có thời hạn" in st_raw:
            st = "BAO_LUU"
        elif "bỏ học" in st_raw:
            st = "BO_HOC"
        elif "đình chỉ" in st_raw:
            st = "DINH_CHI"
        else:
            st = "DANG_HOC"

        for k in (
            ("ALL", "ALL", "ALL"),
            ("ALL", camp, "ALL"),
            (coh, "ALL", "ALL"),
            (coh, camp, "ALL"),
            (coh, camp, maj),
            (coh, "ALL", maj),
        ):
            ret_b[k][st] += 1
            ret_b[k]["TOTAL"] += 1

    def pack_ret(k: tuple[str, str, str]) -> dict[str, Any]:
        d = ret_b[k]
        tot = d.get("TOTAL", 0)
        act = d.get("DANG_HOC", 0)
        bl = d.get("BAO_LUU", 0)
        bh = d.get("BO_HOC", 0)
        dc = d.get("DINH_CHI", 0)
        return {
            "total": tot,
            "active": act,
            "bl": bl,
            "bh": bh,
            "dc": dc,
            "retentionPct": _pct(act, tot),
            "dropoutPct": _pct(bh, tot),
            "reservePct": _pct(bl, tot),
        }

    # Academic & Tiers keyed by (coh, camp, maj)
    s360_raw = json.loads(S360_PATH.read_text(encoding="utf-8"))
    s360 = s360_raw if isinstance(s360_raw, list) else s360_raw.get("students", [])
    acad_b: dict[tuple[str, str, str], dict[str, int]] = defaultdict(lambda: {"pass": 0, "tot": 0, "sv": 0, "d0": 0, "d12": 0, "d3p": 0})
    tier_b: dict[tuple[str, str, str], dict[str, int]] = defaultdict(lambda: {"G": 0, "K": 0, "TB": 0, "Y": 0, "N": 0})

    for s in s360:
        coh = str(s.get("cohort") or "").upper()
        if coh not in ("KS24", "KS25", "KS26"):
            continue
        if str(s.get("status") or "").upper() != "ĐANG HỌC":
            continue
        camp = "HCM" if "HCM" in str(s.get("campus") or s.get("mainClass") or "").upper() else "HN"
        maj = "QTKD" if "QTKD" in str(s.get("major") or s.get("mainClass") or "").upper() else "CNTT"
        cs = s.get("courses") or []
        dec = [int(c["pass"]) for c in cs if _is_clean_settled_course(c.get("courseCode"), coh) and c.get("pass") in (0, 1)]
        if dec:
            p = sum(dec)
            f = len(dec) - p
            for k in ((coh, "ALL", "ALL"), (coh, camp, "ALL"), (coh, camp, maj), (coh, "ALL", maj)):
                acad_b[k]["pass"] += p
                acad_b[k]["tot"] += len(dec)
                acad_b[k]["sv"] += 1
                if f == 0:
                    acad_b[k]["d0"] += 1
                elif f <= 2:
                    acad_b[k]["d12"] += 1
                else:
                    acad_b[k]["d3p"] += 1

        vals = []
        for c in cs:
            vs = [c.get(k) for k in ("hackathon1", "hackathon2", "project") if isinstance(c.get(k), (int, float)) and c.get(k) > 0]
            if vs:
                vals.append(sum(vs) / len(vs))
        if vals:
            sc = sum(vals) / len(vals)
            t = "G" if sc >= 80 else ("K" if sc >= 70 else ("TB" if sc >= 50 else "Y"))
            for k in ((coh, "ALL", "ALL"), (coh, camp, "ALL"), (coh, camp, maj)):
                tier_b[k][t] += 1
                tier_b[k]["N"] += 1

    def pack_acad(k: tuple[str, str, str]) -> dict[str, Any] | None:
        a = acad_b[k]
        if a["sv"] == 0:
            return None
        return {
            "sv": a["sv"],
            "passPct": _pct(a["pass"], a["tot"]),
            "d0Pct": _pct(a["d0"], a["sv"]),
            "d12Pct": _pct(a["d12"], a["sv"]),
            "d3p": a["d3p"],
            "d3pPct": _pct(a["d3p"], a["sv"]),
            "onTrackPct": _pct(a["d0"] + a["d12"], a["sv"]),
        }

    def pack_tier(k: tuple[str, str, str]) -> dict[str, Any] | None:
        d = tier_b[k]
        n = d["N"]
        if n == 0:
            return None
        return {
            "n": n,
            "gioiPct": _pct(d["G"], n),
            "khaPct": _pct(d["K"], n),
            "khaGioiPct": _pct(d["G"] + d["K"], n),
            "tbPct": _pct(d["TB"], n),
            "yeuPct": _pct(d["Y"], n),
        }

    # Forecast & hard abs>20% per cohort x campus x major (KS25 & KS26)
    rf = json.loads(RISK_PATH.read_text(encoding="utf-8"))
    cfs = rf.get("classForecasts", [])
    sts = rf.get("students", [])

    def pack_fc(coh: str, camp: str | None = None, maj: str | None = None) -> dict[str, Any] | None:
        sub = [
            c for c in cfs
            if c["cohort"] == coh
            and (camp is None or c["campus"] == camp)
            and (maj is None or c["major"] == maj)
        ]
        n = sum(c["total"] for c in sub)
        if n == 0:
            return None
        fc = round(sum(c["passForecastPct"] * c["total"] for c in sub) / n, 1)
        abs20 = sum(
            1 for s in sts
            if s["cohort"] == coh
            and not s.get("isInactiveAcademic")
            and float(s.get("currAbs") or 0) > 20.0
            and (camp is None or s["campus"] == camp)
            and (maj is None or s["major"] == maj)
        )
        return {"classes": len(sub), "n": n, "forecastPct": fc, "hardAbs20": abs20, "hardAbs20Pct": _pct(abs20, n)}

    # Build structured per-cohort blocks
    by_cohort: dict[str, Any] = {}
    stage_meta = {
        "KS26": {"stage": "Năm 1", "focus": "Duy trì sĩ số năm đầu và kết quả học kỳ nền tảng"},
        "KS25": {"stage": "Năm 2", "focus": "Chất lượng chuyên ngành giữa Hà Nội và TP.HCM"},
        "KS24": {"stage": "Năm 3", "focus": "Tiến độ hoàn thành học phần và xử lý nhóm nợ từ 3 môn trở lên"},
        "KS23": {"stage": "Năm cuối", "focus": "Sĩ số đang học và tiến độ hoàn tất tốt nghiệp"},
    }
    for coh in COHORTS:
        by_cohort[coh] = {
            "stage": stage_meta[coh]["stage"],
            "focus": stage_meta[coh]["focus"],
            "ret": {
                "ALL": pack_ret((coh, "ALL", "ALL")),
                "HN": pack_ret((coh, "HN", "ALL")),
                "HCM": pack_ret((coh, "HCM", "ALL")),
                "CNTT_HN": pack_ret((coh, "HN", "CNTT")),
                "CNTT_HCM": pack_ret((coh, "HCM", "CNTT")),
                "QTKD_HN": pack_ret((coh, "HN", "QTKD")),
                "QTKD_HCM": pack_ret((coh, "HCM", "QTKD")),
            },
            "acad": {
                "ALL": pack_acad((coh, "ALL", "ALL")),
                "HN": pack_acad((coh, "HN", "ALL")),
                "HCM": pack_acad((coh, "HCM", "ALL")),
                "CNTT_HN": pack_acad((coh, "HN", "CNTT")),
                "CNTT_HCM": pack_acad((coh, "HCM", "CNTT")),
                "QTKD_HN": pack_acad((coh, "HN", "QTKD")),
                "QTKD_HCM": pack_acad((coh, "HCM", "QTKD")),
            },
            "tiers": {
                "ALL": pack_tier((coh, "ALL", "ALL")),
                "HN": pack_tier((coh, "HN", "ALL")),
                "HCM": pack_tier((coh, "HCM", "ALL")),
                "CNTT_HN": pack_tier((coh, "HN", "CNTT")),
                "CNTT_HCM": pack_tier((coh, "HCM", "CNTT")),
                "QTKD_HN": pack_tier((coh, "HN", "QTKD")),
                "QTKD_HCM": pack_tier((coh, "HCM", "QTKD")),
            },
            "fc": {
                "ALL": pack_fc(coh),
                "HN": pack_fc(coh, "HN"),
                "HCM": pack_fc(coh, "HCM"),
                "CNTT_HN": pack_fc(coh, "HN", "CNTT"),
                "CNTT_HCM": pack_fc(coh, "HCM", "CNTT"),
                "QTKD_HN": pack_fc(coh, "HN", "QTKD"),
                "QTKD_HCM": pack_fc(coh, "HCM", "QTKD"),
            },
        }

    survey = {"responseRatePct": 99.6, "responded": 234, "total": 235}
    if SURVEY_PATH.exists():
        try:
            sv_raw = json.loads(SURVEY_PATH.read_text(encoding="utf-8"))
            if isinstance(sv_raw, dict) and sv_raw.get("totalResponses"):
                survey["responded"] = int(sv_raw["totalResponses"])
        except Exception:
            pass

    now = datetime.now()
    iso_year, iso_week, _ = now.isocalendar()
    return {
        "weekCode": f"Tuần {iso_week:02d}/{iso_year}",
        "generatedAt": now.strftime("%d/%m/%Y %H:%M"),
        "snapshotDate": rf.get("snapshotDate", now.strftime("%Y-%m-%d")),
        "headcount": {
            "ALL": pack_ret(("ALL", "ALL", "ALL")),
            "HN": pack_ret(("ALL", "HN", "ALL")),
            "HCM": pack_ret(("ALL", "HCM", "ALL")),
        },
        "dataCleanup": {"done": 45, "total": 51, "pct": 88.2, "hcmDonePct": 100.0, "hnRemaining": 6},
        "cohorts": by_cohort,
        "survey": survey,
    }


def build_ceo_ptit_html(data: dict[str, Any]) -> tuple[Path, Path]:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    payload_js = json.dumps(data, ensure_ascii=False)
    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Báo Cáo Tình Hình Đào Tạo Hệ Đại Học PTIT — Theo Từng Khóa</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0/dist/chartjs-plugin-datalabels.min.js"></script>
  <style>
    :root {{
      --bg: #F4F6F9; --card: #FFFFFF; --border: #E2E8F0; --text: #0F172A; --muted: #475569;
      --navy: #1B365D; --crimson: #C8102E; --ok: #0F766E; --ok-bg: #ECFDF5;
      --warn: #B45309; --warn-bg: #FFFBEB; --bad: #B91C1C; --bad-bg: #FEF2F2;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: 'Be Vietnam Pro', system-ui, sans-serif; background: var(--bg); color: var(--text); overflow-x: hidden; }}
    .wrap {{ max-width: 1220px; margin: 0 auto; padding: 20px 18px 48px; }}
    .hdr {{ background: var(--card); border: 1px solid var(--border); border-top: 4px solid var(--crimson); border-radius: 14px; padding: 18px 22px; margin-bottom: 14px; display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px; }}
    .hdr h1 {{ margin: 0; font-size: 20px; font-weight: 800; color: var(--navy); }}
    .hdr-sub {{ font-size: 12.5px; color: var(--muted); margin-top: 5px; line-height: 1.55; }}
    .badge-date {{ padding: 6px 12px; border-radius: 999px; background: var(--ok-bg); color: var(--ok); font-size: 12px; font-weight: 700; white-space: nowrap; }}
    .headcount-bar {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }}
    .hc {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }}
    .hc-lbl {{ font-size: 11px; color: var(--muted); font-weight: 600; }}
    .hc-val {{ font-size: 19px; font-weight: 800; color: var(--navy); margin-top: 2px; }}
    .filter-bar {{ display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 10px 14px; margin-bottom: 16px; position: sticky; top: 8px; z-index: 20; box-shadow: 0 2px 8px rgba(15,23,42,0.04); }}
    .seg {{ display: inline-flex; gap: 6px; flex-wrap: wrap; }}
    .seg button {{ border: 1px solid var(--border); background: #F8FAFC; color: var(--text); font-family: inherit; font-size: 12.5px; font-weight: 700; padding: 7px 14px; border-radius: 8px; cursor: pointer; transition: all .15s; }}
    .seg button:hover {{ border-color: var(--navy); }}
    .seg button.active {{ background: var(--navy); color: #fff; border-color: var(--navy); }}
    .filter-hint {{ font-size: 12px; color: var(--muted); }}
    .sec-title {{ font-size: 14px; font-weight: 800; color: var(--navy); text-transform: uppercase; letter-spacing: 0.3px; margin: 18px 0 10px; display: flex; align-items: center; gap: 8px; }}
    .sec-title span {{ display: inline-block; width: 4px; height: 16px; background: var(--crimson); border-radius: 2px; }}
    .cohort-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }}
    .c-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 15px 16px; display: flex; flex-direction: column; justify-content: space-between; cursor: pointer; transition: border-color .15s, box-shadow .15s; }}
    .c-card:hover {{ border-color: var(--navy); box-shadow: 0 4px 12px rgba(27,54,93,0.08); }}
    .c-top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 6px; }}
    .c-name {{ font-size: 16px; font-weight: 800; color: var(--navy); }}
    .c-stage {{ font-size: 11px; color: var(--muted); font-weight: 600; margin-top: 2px; }}
    .c-big {{ font-size: 26px; font-weight: 800; margin: 10px 0 2px; }}
    .c-big-lbl {{ font-size: 11px; color: var(--muted); margin-bottom: 8px; }}
    .c-lines {{ font-size: 12px; color: var(--muted); border-top: 1px solid #F1F5F9; padding-top: 8px; display: flex; flex-direction: column; gap: 5px; }}
    .m-row {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
    .m-row span {{ color: var(--muted); }}
    .m-row b {{ color: var(--text); font-variant-numeric: tabular-nums; text-align: right; }}
    .kpi-grid-4 {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }}
    .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 15px 16px; }}
    .kpi-lbl {{ font-size: 11.5px; font-weight: 700; color: var(--muted); text-transform: uppercase; line-height: 1.35; }}
    .kpi-val {{ font-size: 26px; font-weight: 800; color: var(--text); margin: 8px 0 6px; }}
    .kpi-lines {{ font-size: 12px; color: var(--muted); border-top: 1px solid #F1F5F9; padding-top: 8px; display: flex; flex-direction: column; gap: 5px; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 14px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; min-width: 0; }}
    .card h3 {{ margin: 0 0 4px; font-size: 14.5px; font-weight: 800; color: var(--navy); }}
    .card .note {{ font-size: 12px; color: var(--muted); margin-bottom: 12px; }}
    .chart-box {{ position: relative; height: 290px; width: 100%; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
    th {{ background: #F8FAFC; color: var(--muted); font-size: 11px; text-transform: uppercase; font-weight: 700; padding: 10px 8px; border-bottom: 2px solid var(--border); text-align: left; }}
    td {{ padding: 9px 8px; border-bottom: 1px solid #F1F5F9; vertical-align: middle; line-height: 1.45; }}
    .r {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11.5px; font-weight: 700; }}
    .p-ok {{ background: var(--ok-bg); color: var(--ok); }}
    .p-warn {{ background: var(--warn-bg); color: var(--warn); }}
    .p-bad {{ background: var(--bad-bg); color: var(--bad); }}
    .summary-box {{ background: #FFF8F8; border: 1px solid #FECDD3; border-left: 4px solid var(--crimson); border-radius: 10px; padding: 14px 18px; margin-top: 14px; }}
    .summary-box h4 {{ margin: 0 0 8px; font-size: 13.5px; font-weight: 800; color: var(--crimson); }}
    .summary-list {{ margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.7; color: var(--text); }}
    .summary-list li {{ margin-bottom: 6px; }}
    @media (max-width: 1024px) {{ .cohort-grid, .kpi-grid-4 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .headcount-bar {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
    @media (max-width: 720px) {{ .cohort-grid, .kpi-grid-4, .grid-2 {{ grid-template-columns: 1fr; }} .headcount-bar {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
  </style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1>BÁO CÁO TÌNH HÌNH ĐÀO TẠO HỆ ĐẠI HỌC PTIT</h1>
      <div class="hdr-sub" id="hdrMeta">
        Tổng quan theo từng khóa đào tạo và đối chiếu cơ sở Hà Nội – TP.HCM
      </div>
    </div>
    <div class="badge-date" id="liveBadge">Cập nhật định kỳ</div>
  </div>

  <div class="headcount-bar" id="headcountBar"></div>

  <div class="filter-bar">
    <div class="seg" id="segCohort">
      <button class="active" data-coh="ALL">Tổng quan 4 khóa</button>
      <button data-coh="KS26">Khóa KS26</button>
      <button data-coh="KS25">Khóa KS25</button>
      <button data-coh="KS24">Khóa KS24</button>
      <button data-coh="KS23">Khóa KS23</button>
    </div>
    <div class="filter-hint" id="filterHint">Chọn từng khóa để xem chi tiết Hà Nội – TP.HCM và CNTT – QTKD</div>
  </div>

  <div class="sec-title"><span></span><div id="sec1Title">Phần I — Tình hình theo từng khóa đào tạo</div></div>
  <div id="cardsContainer"></div>

  <div class="sec-title"><span></span><div id="sec2Title">Phần II — Đối chiếu cơ sở Hà Nội và TP.HCM</div></div>
  <div class="grid-2">
    <div class="card">
      <h3 id="ch1Title">1. Tỷ lệ duy trì sĩ số từng khóa</h3>
      <div class="note" id="ch1Note">So sánh cơ sở Hà Nội và TP.HCM trên mức chung của từng khóa</div>
      <div class="chart-box"><canvas id="ch1"></canvas></div>
    </div>
    <div class="card">
      <h3 id="ch2Title">2. Tỷ lệ học lực Khá – Giỏi từng khóa</h3>
      <div class="note" id="ch2Note">Tổng hợp từ điểm thi và đồ án các học phần đã hoàn thành</div>
      <div class="chart-box"><canvas id="ch2"></canvas></div>
    </div>
  </div>

  <div class="card" style="margin-top:14px;">
    <h3 id="tblTitle">3. Bảng đối chiếu theo Khóa và Cơ sở</h3>
    <div class="note" id="tblNote">Số liệu học tập tính trên các học phần đã chốt điểm chính thức</div>
    <table>
      <thead id="tblHead"></thead>
      <tbody id="tblBody"></tbody>
    </table>

    <div class="summary-box">
      <h4 id="sumTitle">Nhận định chính theo từng khóa</h4>
      <ul class="summary-list" id="sumList"></ul>
    </div>
  </div>
</div>

<script>
Chart.register(ChartDataLabels);
const DATA = {payload_js};
let activeCoh = 'ALL';
let chart1 = null, chart2 = null;

function pillHtml(val, hi, mid) {{
  if (val === null || val === undefined) return '—';
  const cls = val >= hi ? 'p-ok' : (val >= mid ? 'p-warn' : 'p-bad');
  return `<span class="pill ${{cls}}">${{val}}%</span>`;
}}

function mRow(label, value, color) {{
  const st = color ? ` style="color:${{color}}"` : '';
  return `<div class="m-row"><span>${{label}}</span><b${{st}}>${{value}}</b></div>`;
}}

function renderHeadcount() {{
  const hAll = DATA.headcount.ALL, hHN = DATA.headcount.HN, hHCM = DATA.headcount.HCM;
  document.getElementById('liveBadge').textContent = `${{DATA.weekCode}} · Chốt ${{DATA.snapshotDate}}`;
  document.getElementById('hdrMeta').innerHTML =
    `Tổng quan theo từng khóa đào tạo và đối chiếu cơ sở Hà Nội – TP.HCM<br/>Cập nhật lúc <b>${{DATA.generatedAt}}</b>`;

  document.getElementById('headcountBar').innerHTML = `
    <div class="hc"><div class="hc-lbl">Tổng đã nhập học</div><div class="hc-val">${{hAll.total.toLocaleString('vi-VN')}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Tổng đang theo học</div><div class="hc-val" style="color:var(--ok)">${{hAll.active.toLocaleString('vi-VN')}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Đang học tại Hà Nội</div><div class="hc-val">${{hHN.active.toLocaleString('vi-VN')}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Đang học tại TP.HCM</div><div class="hc-val" style="color:var(--crimson)">${{hHCM.active.toLocaleString('vi-VN')}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Đang bảo lưu</div><div class="hc-val" style="color:var(--warn)">${{hAll.bl}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Đã thôi học</div><div class="hc-val" style="color:var(--bad)">${{hAll.bh}} SV</div></div>
  `;
}}

function renderAllCohortsView() {{
  document.getElementById('sec1Title').textContent = 'Phần I — Tình hình theo từng khóa đào tạo';
  document.getElementById('sec2Title').textContent = 'Phần II — Đối chiếu cơ sở Hà Nội và TP.HCM';

  const order = ['KS26', 'KS25', 'KS24', 'KS23'];
  const cardsHtml = order.map(co => {{
    const c = DATA.cohorts[co];
    const r = c.ret.ALL, rHN = c.ret.HN, rHCM = c.ret.HCM;
    const a = c.acad.ALL, f = c.fc.ALL;
    const retColor = r.retentionPct >= 90 ? 'var(--ok)' : (r.retentionPct >= 75 ? 'var(--navy)' : 'var(--warn)');
    let rows = [
      mRow('Đang học / Nhập học', `${{r.active}} / ${{r.total}} SV`),
      mRow('Duy trì tại Hà Nội', `${{rHN.retentionPct}}%`),
      mRow('Duy trì tại TP.HCM', `${{rHCM.retentionPct}}%`),
      mRow('Đã thôi học', `${{r.bh}} SV — ${{r.dropoutPct}}%`),
      mRow('Đang bảo lưu', `${{r.bl}} SV — ${{r.reservePct}}%`),
    ];
    if (co === 'KS26') {{
      rows.push(
        mRow('Đạt môn kỳ đầu', `${{a.passPct}}%`),
        mRow('Đi đúng tiến độ', `${{a.onTrackPct}}%`),
        mRow('Ước tính kỳ này', `${{f.forecastPct}}%`)
      );
    }} else if (co === 'KS25') {{
      rows.push(
        mRow('Đạt môn lũy kế', `${{a.passPct}}%`),
        mRow('Nợ từ 3 môn trở lên', `${{a.d3p}} SV — ${{a.d3pPct}}%`),
        mRow('Khá – Giỏi Hà Nội', `${{c.tiers.HN.khaGioiPct}}%`),
        mRow('Khá – Giỏi TP.HCM', `${{c.tiers.HCM.khaGioiPct}}%`, 'var(--crimson)'),
        mRow('Ước tính kỳ này', `${{f.forecastPct}}%`)
      );
    }} else if (co === 'KS24') {{
      rows.push(
        mRow('Đạt môn lũy kế', `${{a.passPct}}%`),
        mRow('Nợ từ 3 môn trở lên', `${{a.d3p}} SV — ${{a.d3pPct}}%`, 'var(--crimson)'),
        mRow('Khá – Giỏi Hà Nội', `${{c.tiers.HN.khaGioiPct}}%`),
        mRow('Khá – Giỏi TP.HCM', `${{c.tiers.HCM.khaGioiPct}}%`)
      );
    }} else {{
      rows.push(
        mRow('Hà Nội đang học', `${{rHN.active}} / ${{rHN.total}} SV`),
        mRow('TP.HCM đang học', `${{rHCM.active}} / ${{rHCM.total}} SV`)
      );
    }}
    return `
      <div class="c-card" onclick="selectCohort('${{co}}')">
        <div>
          <div class="c-top"><div class="c-name">${{co}}</div><span class="pill p-ok" style="font-size:10.5px;">Chi tiết →</span></div>
          <div class="c-stage">${{c.stage}}</div>
          <div class="c-big" style="color:${{retColor}}">${{r.retentionPct}}%</div>
          <div class="c-big-lbl">Tỷ lệ duy trì sĩ số</div>
        </div>
        <div class="c-lines">${{rows.join('')}}</div>
      </div>
    `;
  }}).join('');
  document.getElementById('cardsContainer').innerHTML = `<div class="cohort-grid">${{cardsHtml}}</div>`;

  // Chart 1: Retention across 4 cohorts
  document.getElementById('ch1Title').textContent = '1. Tỷ lệ duy trì sĩ số từng khóa';
  document.getElementById('ch1Note').textContent = 'So sánh Hà Nội và TP.HCM cùng đường mức chung của từng khóa';
  const cLabels = ['KS23', 'KS24', 'KS25', 'KS26'];
  if (chart1) chart1.destroy();
  chart1 = new Chart(document.getElementById('ch1'), {{
    type: 'bar',
    data: {{
      labels: cLabels,
      datasets: [
        {{ type: 'bar', label: 'Hà Nội', data: cLabels.map(c => DATA.cohorts[c].ret.HN.retentionPct), backgroundColor: '#1B365D', borderRadius: 6, maxBarThickness: 34, order: 2 }},
        {{ type: 'bar', label: 'TP.HCM', data: cLabels.map(c => DATA.cohorts[c].ret.HCM.retentionPct), backgroundColor: '#C8102E', borderRadius: 6, maxBarThickness: 34, order: 2 }},
        {{ type: 'line', label: 'Mức chung từng khóa', data: cLabels.map(c => DATA.cohorts[c].ret.ALL.retentionPct), borderColor: '#0F172A', borderWidth: 2.2, borderDash: [6, 4], pointRadius: 4, pointBackgroundColor: '#fff', order: 1, datalabels: {{ display: false }} }},
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ top: 24 }} }},
      plugins: {{
        legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ size: 11.5, weight: '600' }} }} }},
        datalabels: {{ anchor: 'end', align: 'top', offset: 2, font: {{ size: 10.5, weight: '700' }}, formatter: v => v.toFixed(1) + '%' }}
      }},
      scales: {{ y: {{ beginAtZero: true, max: 110, ticks: {{ callback: v => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
    }}
  }});

  // Chart 2: Academic Tier Khá-Giỏi across KS24, KS25, KS26
  document.getElementById('ch2Title').textContent = '2. Tỷ lệ học lực Khá – Giỏi từng khóa';
  document.getElementById('ch2Note').textContent = 'Tổng hợp từ điểm thi và đồ án các học phần đã hoàn thành';
  const tLabels = ['KS24', 'KS25', 'KS26'];
  if (chart2) chart2.destroy();
  chart2 = new Chart(document.getElementById('ch2'), {{
    type: 'bar',
    data: {{
      labels: tLabels,
      datasets: [
        {{ type: 'bar', label: 'Hà Nội', data: tLabels.map(c => DATA.cohorts[c].tiers.HN.khaGioiPct), backgroundColor: '#1B365D', borderRadius: 6, maxBarThickness: 36, order: 2 }},
        {{ type: 'bar', label: 'TP.HCM', data: tLabels.map(c => DATA.cohorts[c].tiers.HCM.khaGioiPct), backgroundColor: '#C8102E', borderRadius: 6, maxBarThickness: 36, order: 2 }},
        {{ type: 'line', label: 'Mức chung từng khóa', data: tLabels.map(c => DATA.cohorts[c].tiers.ALL.khaGioiPct), borderColor: '#0F172A', borderWidth: 2.2, borderDash: [6, 4], pointRadius: 4, pointBackgroundColor: '#fff', order: 1, datalabels: {{ display: false }} }},
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ top: 24 }} }},
      plugins: {{
        legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ size: 11.5, weight: '600' }} }} }},
        datalabels: {{ anchor: 'end', align: 'top', offset: 2, font: {{ size: 10.5, weight: '700' }}, formatter: v => v.toFixed(1) + '%' }}
      }},
      scales: {{ y: {{ beginAtZero: true, max: 70, ticks: {{ callback: v => v + '%', stepSize: 10 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
    }}
  }});

  // Table: 4 Cohorts x 2 Campuses
  document.getElementById('tblTitle').textContent = '3. Bảng đối chiếu theo Khóa và Cơ sở';
  document.getElementById('tblHead').innerHTML = `
    <tr>
      <th>Khóa và Cơ sở</th>
      <th class="r">Đang học / Nhập học</th>
      <th class="r">Duy trì sĩ số</th>
      <th class="r">Thôi học</th>
      <th class="r">Bảo lưu</th>
      <th class="r">Đạt môn lũy kế</th>
      <th class="r">Nợ từ 3 môn</th>
      <th class="r">Khá – Giỏi</th>
      <th class="r">Ước tính kỳ này</th>
    </tr>`;
  const rowsHtml = [];
  for (const co of order) {{
    const c = DATA.cohorts[co];
    for (const camp of ['HN', 'HCM']) {{
      const r = c.ret[camp], a = c.acad[camp], t = c.tiers[camp], f = c.fc[camp];
      rowsHtml.push(`
        <tr>
          <td><b>${{co}}</b> — ${{camp === 'HN' ? 'Hà Nội' : 'TP.HCM'}}</td>
          <td class="r">${{r.active}} / ${{r.total}}</td>
          <td class="r">${{pillHtml(r.retentionPct, 85, 75)}}</td>
          <td class="r">${{r.bh}} SV<br/><span style="font-size:11px;color:var(--muted)">${{r.dropoutPct}}%</span></td>
          <td class="r">${{r.bl}} SV<br/><span style="font-size:11px;color:var(--muted)">${{r.reservePct}}%</span></td>
          <td class="r">${{a ? a.passPct + '%' : '—'}}</td>
          <td class="r">${{a ? `${{a.d3p}} SV<br/><span style="font-size:11px;color:var(--muted)">${{a.d3pPct}}%</span>` : '—'}}</td>
          <td class="r">${{t ? t.khaGioiPct + '%' : '—'}}</td>
          <td class="r">${{f ? pillHtml(f.forecastPct, 80, 75) : '—'}}</td>
        </tr>
      `);
    }}
  }}
  document.getElementById('tblBody').innerHTML = rowsHtml.join('');

  const k26 = DATA.cohorts.KS26, k25 = DATA.cohorts.KS25, k24 = DATA.cohorts.KS24;
  document.getElementById('sumTitle').textContent = 'Nhận định chính theo từng khóa';
  document.getElementById('sumList').innerHTML = `
    <li><b>Khóa KS26:</b><br/>Tỷ lệ duy trì sĩ số đạt <b>${{k26.ret.ALL.retentionPct}}%</b>, thôi học ở mức thấp <b>${{k26.ret.ALL.dropoutPct}}%</b>.<br/>Tỷ lệ đi đúng tiến độ đạt <b>${{k26.acad.ALL.onTrackPct}}%</b> ở cả hai cơ sở.</li>
    <li><b>Khóa KS25:</b><br/>Chênh lệch chất lượng giữa hai cơ sở tập trung tại khóa này.<br/>Học lực Khá – Giỏi tại TP.HCM đạt <b>${{k25.tiers.HCM.khaGioiPct}}%</b>, thấp hơn Hà Nội ở mức <b>${{k25.tiers.HN.khaGioiPct}}%</b>.<br/>Cần tăng cường phụ đạo các môn lập trình chuyên sâu cho KS25 TP.HCM.</li>
    <li><b>Khóa KS24:</b><br/>Hiện có <b>${{k24.acad.ALL.d3p}} SV</b> chiếm <b>${{k24.acad.ALL.d3pPct}}%</b> đang nợ từ 3 môn trở lên, gồm <b>${{k24.acad.HN.d3p}} SV</b> tại Hà Nội và <b>${{k24.acad.HCM.d3p}} SV</b> tại TP.HCM.<br/>Cần sớm chốt kế hoạch học lại và thi lại để đảm bảo tiến độ tốt nghiệp.</li>
    <li><b>Chăm sóc bảo lưu và hạ tầng TP.HCM:</b><br/>Toàn hệ có <b>${{DATA.headcount.ALL.bl}} SV</b> đang bảo lưu cần chăm sóc để quay lại học.<br/>Tại TP.HCM, khảo sát tháng 12 ghi nhận ưu tiên hàng đầu là nâng cấp WiFi và ổ điện phòng học.</li>
  `;
}}

function renderSingleCohortView(co) {{
  const c = DATA.cohorts[co];
  const r = c.ret.ALL, rHN = c.ret.HN, rHCM = c.ret.HCM;
  const a = c.acad.ALL, t = c.tiers.ALL, f = c.fc.ALL;

  document.getElementById('sec1Title').textContent = `Phần I — Chi tiết Khóa ${{co}} — ${{c.stage}}`;
  document.getElementById('sec2Title').textContent = `Phần II — Đối chiếu Hà Nội và TP.HCM riêng Khóa ${{co}}`;

  document.getElementById('cardsContainer').innerHTML = `
    <div class="kpi-grid-4">
      <div class="kpi">
        <div class="kpi-lbl">1. Duy trì sĩ số ${{co}}</div>
        <div class="kpi-val" style="color:var(--navy)">${{r.retentionPct}}%</div>
        <div class="kpi-lines">
          ${{mRow('Đang học / Nhập học', `${{r.active}} / ${{r.total}} SV`)}}
          ${{mRow('Hà Nội', `${{rHN.retentionPct}}% — ${{rHN.active}}/${{rHN.total}}`)}}
          ${{mRow('TP.HCM', `${{rHCM.retentionPct}}% — ${{rHCM.active}}/${{rHCM.total}}`)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-lbl">2. Biến động học vụ ${{co}}</div>
        <div class="kpi-val" style="color:var(--crimson)">${{r.dropoutPct}}%</div>
        <div class="kpi-lines">
          ${{mRow('Thôi học toàn khóa', `${{r.bh}} SV`)}}
          ${{mRow('Thôi học HN / HCM', `${{rHN.bh}} / ${{rHCM.bh}} SV`)}}
          ${{mRow('Đang bảo lưu', `${{r.bl}} SV — ${{r.reservePct}}%`)}}
          ${{f ? mRow('Nghỉ >20% kỳ này', `${{f.hardAbs20}} SV — ${{f.hardAbs20Pct}}%`) : mRow('Đình chỉ', `${{r.dc}} SV`)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-lbl">3. Đạt môn và Tiến độ ${{co}}</div>
        <div class="kpi-val" style="color:var(--ok)">${{a ? a.passPct + '%' : '—'}}</div>
        <div class="kpi-lines">
          ${{a ? [
            mRow('Đạt môn Hà Nội', `${{c.acad.HN.passPct}}%`),
            mRow('Đạt môn TP.HCM', `${{c.acad.HCM.passPct}}%`),
            mRow('Đi đúng tiến độ', `${{a.onTrackPct}}%`),
            mRow('Nợ từ 3 môn trở lên', `${{a.d3p}} SV — ${{a.d3pPct}}%`)
          ].join('') : '<div>Khóa năm cuối đang hoàn tất tốt nghiệp</div>'}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-lbl">4. Học lực Khá – Giỏi ${{co}}</div>
        <div class="kpi-val" style="color:var(--navy)">${{t ? t.khaGioiPct + '%' : '—'}}</div>
        <div class="kpi-lines">
          ${{t ? [
            mRow('Khá – Giỏi Hà Nội', `${{c.tiers.HN.khaGioiPct}}%`),
            mRow('Khá – Giỏi TP.HCM', `${{c.tiers.HCM.khaGioiPct}}%`),
            mRow('Trung bình / Yếu', `${{t.tbPct}}% / ${{t.yeuPct}}%`)
          ].join('') : '<div>Theo dõi tiến độ tốt nghiệp</div>'}}
          ${{f ? mRow('Ước tính kỳ này', `${{f.forecastPct}}%`) : ''}}
        </div>
      </div>
    </div>
  `;

  // Chart 1: Compare HN vs HCM for this cohort
  document.getElementById('ch1Title').textContent = `1. So sánh chỉ số Khóa ${{co}}: Hà Nội và TP.HCM`;
  document.getElementById('ch1Note').textContent = `Đối chiếu hai cơ sở trên mức chung của Khóa ${{co}}`;
  const labels1 = ['Duy trì sĩ số'];
  const hn1 = [rHN.retentionPct], hcm1 = [rHCM.retentionPct], all1 = [r.retentionPct];
  if (a) {{
    labels1.push('Đạt môn lũy kế', 'Đúng tiến độ');
    hn1.push(c.acad.HN.passPct, c.acad.HN.onTrackPct);
    hcm1.push(c.acad.HCM.passPct, c.acad.HCM.onTrackPct);
    all1.push(a.passPct, a.onTrackPct);
  }}
  if (t) {{
    labels1.push('Khá – Giỏi');
    hn1.push(c.tiers.HN.khaGioiPct); hcm1.push(c.tiers.HCM.khaGioiPct); all1.push(t.khaGioiPct);
  }}
  if (f) {{
    labels1.push('Ước tính kỳ này');
    hn1.push(c.fc.HN.forecastPct); hcm1.push(c.fc.HCM.forecastPct); all1.push(f.forecastPct);
  }}
  if (chart1) chart1.destroy();
  chart1 = new Chart(document.getElementById('ch1'), {{
    type: 'bar',
    data: {{
      labels: labels1,
      datasets: [
        {{ type: 'bar', label: 'Hà Nội', data: hn1, backgroundColor: '#1B365D', borderRadius: 6, maxBarThickness: 32, order: 2 }},
        {{ type: 'bar', label: 'TP.HCM', data: hcm1, backgroundColor: '#C8102E', borderRadius: 6, maxBarThickness: 32, order: 2 }},
        {{ type: 'line', label: `Mức chung ${{co}}`, data: all1, borderColor: '#0F172A', borderWidth: 2.2, borderDash: [6, 4], pointRadius: 4, pointBackgroundColor: '#fff', order: 1, datalabels: {{ display: false }} }},
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ top: 24 }} }},
      plugins: {{
        legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ size: 11.5, weight: '600' }} }} }},
        datalabels: {{ anchor: 'end', align: 'top', offset: 2, font: {{ size: 10.5, weight: '700' }}, formatter: v => v.toFixed(1) + '%' }}
      }},
      scales: {{ y: {{ beginAtZero: true, max: 110, ticks: {{ callback: v => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
    }}
  }});

  if (chart2) chart2.destroy();
  if (t) {{
    document.getElementById('ch2Title').textContent = `2. Phân bố học lực Khóa ${{co}}`;
    document.getElementById('ch2Note').textContent = 'Tổng hợp từ điểm thi và đồ án thực tế';
    chart2 = new Chart(document.getElementById('ch2'), {{
      type: 'bar',
      data: {{
        labels: ['Giỏi', 'Khá', 'Trung bình', 'Yếu'],
        datasets: [
          {{ label: 'Hà Nội', data: [c.tiers.HN.gioiPct, c.tiers.HN.khaPct, c.tiers.HN.tbPct, c.tiers.HN.yeuPct], backgroundColor: '#1B365D', borderRadius: 6, maxBarThickness: 36 }},
          {{ label: 'TP.HCM', data: [c.tiers.HCM.gioiPct, c.tiers.HCM.khaPct, c.tiers.HCM.tbPct, c.tiers.HCM.yeuPct], backgroundColor: '#C8102E', borderRadius: 6, maxBarThickness: 36 }},
        ]
      }},
      options: {{
        responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ top: 24 }} }},
        plugins: {{
          legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ size: 11.5, weight: '600' }} }} }},
          datalabels: {{ anchor: 'end', align: 'top', offset: 2, font: {{ size: 10.5, weight: '700' }}, formatter: v => v.toFixed(1) + '%' }}
        }},
        scales: {{ y: {{ beginAtZero: true, max: 80, ticks: {{ callback: v => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
      }}
    }});
  }} else {{
    document.getElementById('ch2Title').textContent = `2. Cơ cấu trạng thái học vụ Khóa ${{co}}`;
    document.getElementById('ch2Note').textContent = 'Số lượng sinh viên theo cơ sở Hà Nội và TP.HCM';
    chart2 = new Chart(document.getElementById('ch2'), {{
      type: 'bar',
      data: {{
        labels: ['Đang học', 'Bảo lưu', 'Thôi học', 'Đình chỉ'],
        datasets: [
          {{ label: 'Hà Nội', data: [rHN.active, rHN.bl, rHN.bh, rHN.dc], backgroundColor: '#1B365D', borderRadius: 6, maxBarThickness: 36 }},
          {{ label: 'TP.HCM', data: [rHCM.active, rHCM.bl, rHCM.bh, rHCM.dc], backgroundColor: '#C8102E', borderRadius: 6, maxBarThickness: 36 }},
        ]
      }},
      options: {{
        responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ top: 24 }} }},
        plugins: {{
          legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ size: 11.5, weight: '600' }} }} }},
          datalabels: {{ anchor: 'end', align: 'top', offset: 2, font: {{ size: 10.5, weight: '700' }} }}
        }},
        scales: {{ y: {{ beginAtZero: true, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
      }}
    }});
  }}

  document.getElementById('tblTitle').textContent = `3. Chi tiết Khóa ${{co}} theo Ngành và Cơ sở`;
  document.getElementById('tblHead').innerHTML = `
    <tr>
      <th>Ngành và Cơ sở</th>
      <th class="r">Đang học / Nhập học</th>
      <th class="r">Duy trì sĩ số</th>
      <th class="r">Thôi học</th>
      <th class="r">Bảo lưu</th>
      <th class="r">Đạt môn lũy kế</th>
      <th class="r">Nợ từ 3 môn</th>
      <th class="r">Khá – Giỏi</th>
      <th class="r">Ước tính kỳ này</th>
    </tr>`;
  const slices = [
    ['Tổng Khóa ' + co, 'ALL', true],
    ['Ngành CNTT — Hà Nội', 'CNTT_HN', false],
    ['Ngành CNTT — TP.HCM', 'CNTT_HCM', false],
    ['Ngành QTKD — Hà Nội', 'QTKD_HN', false],
    ['Ngành QTKD — TP.HCM', 'QTKD_HCM', false],
  ];
  const rHtml = [];
  for (const [lbl, key, isTot] of slices) {{
    const sr = c.ret[key];
    if (!sr || sr.total === 0) continue;
    const sa = c.acad[key], st = c.tiers[key], sf = c.fc[key];
    rHtml.push(`
      <tr style="${{isTot ? 'background:#F8FAFC;font-weight:700;' : ''}}">
        <td>${{lbl}}</td>
        <td class="r">${{sr.active}} / ${{sr.total}}</td>
        <td class="r">${{pillHtml(sr.retentionPct, 85, 75)}}</td>
        <td class="r">${{sr.bh}} SV<br/><span style="font-size:11px;color:var(--muted)">${{sr.dropoutPct}}%</span></td>
        <td class="r">${{sr.bl}} SV<br/><span style="font-size:11px;color:var(--muted)">${{sr.reservePct}}%</span></td>
        <td class="r">${{sa ? sa.passPct + '%' : '—'}}</td>
        <td class="r">${{sa ? `${{sa.d3p}} SV<br/><span style="font-size:11px;color:var(--muted)">${{sa.d3pPct}}%</span>` : '—'}}</td>
        <td class="r">${{st ? st.khaGioiPct + '%' : '—'}}</td>
        <td class="r">${{sf ? pillHtml(sf.forecastPct, 80, 75) : '—'}}</td>
      </tr>
    `);
  }}
  document.getElementById('tblBody').innerHTML = rHtml.join('');

  document.getElementById('sumTitle').textContent = `Nhận định riêng Khóa ${{co}}`;
  document.getElementById('sumList').innerHTML = `
    <li><b>Trọng tâm giai đoạn:</b><br/>${{c.focus}}.</li>
    <li><b>Sĩ số và duy trì:</b><br/>Đang theo học <b>${{r.active}} / ${{r.total}} SV</b>, đạt <b>${{r.retentionPct}}%</b>.<br/>Hà Nội đạt <b>${{rHN.retentionPct}}%</b>, TP.HCM đạt <b>${{rHCM.retentionPct}}%</b>.</li>
    ${{a ? `<li><b>Tiến độ học tập:</b><br/>Tỷ lệ đạt môn lũy kế đạt <b>${{a.passPct}}%</b>.<br/>Nhóm nợ từ 3 môn trở lên gồm <b>${{a.d3p}} SV</b>, trong đó Hà Nội <b>${{c.acad.HN.d3p}} SV</b> và TP.HCM <b>${{c.acad.HCM.d3p}} SV</b>.</li>` : ''}}
    ${{t ? `<li><b>Chất lượng học lực:</b><br/>Tỷ lệ Khá – Giỏi tại Hà Nội là <b>${{c.tiers.HN.khaGioiPct}}%</b>.<br/>Tỷ lệ Khá – Giỏi tại TP.HCM là <b>${{c.tiers.HCM.khaGioiPct}}%</b>.</li>` : ''}}
  `;
}}

function selectCohort(co) {{
  activeCoh = co;
  document.querySelectorAll('#segCohort button').forEach(b => b.classList.toggle('active', b.getAttribute('data-coh') === co));
  if (co === 'ALL') renderAllCohortsView();
  else renderSingleCohortView(co);
}}

document.querySelectorAll('#segCohort button').forEach(btn => {{
  btn.addEventListener('click', () => selectCohort(btn.getAttribute('data-coh')));
}});

renderHeadcount();
renderAllCohortsView();

async function syncLive() {{
  try {{
    const res = await fetch('ceo_ptit_payload.json?t=' + Date.now(), {{ cache: 'no-store' }});
    if (!res.ok) return;
    const fresh = await res.json();
    if (fresh && fresh.generatedAt && fresh.generatedAt !== DATA.generatedAt) {{
      Object.assign(DATA, fresh);
      renderHeadcount();
      selectCohort(activeCoh);
    }}
  }} catch (e) {{}}
}}
if (location.protocol.startsWith('http')) {{
  syncLive();
  setInterval(syncLive, 300000);
}}
</script>
</body>
</html>"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    return OUT_HTML, OUT_JSON


def send_ceo_lark_card(data: dict[str, Any]) -> dict[str, Any]:
    """Gửi thẻ báo cáo tuần tách bạch theo từng khóa vào nhóm Lark (không trộn tỷ lệ 4 khóa)."""
    _load_dotenv()
    webhook = os.getenv("LARK_WEBHOOK_URL", "").strip()
    if not webhook:
        raise RuntimeError("Thiếu LARK_WEBHOOK_URL trong .env")

    k26, k25, k24, k23 = data["cohorts"]["KS26"], data["cohorts"]["KS25"], data["cohorts"]["KS24"], data["cohorts"]["KS23"]
    hc = data["headcount"]["ALL"]

    ret_vals = []
    for co in ("KS23", "KS24", "KS25", "KS26"):
        ret_vals.append({"cohort": co, "campus": "Hà Nội", "val": data["cohorts"][co]["ret"]["HN"]["retentionPct"]})
        ret_vals.append({"cohort": co, "campus": "TP.HCM", "val": data["cohorts"][co]["ret"]["HCM"]["retentionPct"]})

    kg_vals = []
    for co in ("KS24", "KS25", "KS26"):
        kg_vals.append({"cohort": co, "campus": "Hà Nội", "val": data["cohorts"][co]["tiers"]["HN"]["khaGioiPct"]})
        kg_vals.append({"cohort": co, "campus": "TP.HCM", "val": data["cohorts"][co]["tiers"]["HCM"]["khaGioiPct"]})

    def kpi_col(title: str, big: str, lines: list[str]) -> dict[str, Any]:
        body_txt = "\n".join(lines)
        return {
            "tag": "column",
            "width": "weighted",
            "weight": 1,
            "vertical_align": "top",
            "elements": [{"tag": "markdown", "content": f"<font color='grey'>{title}</font>\n**{big}**\n<font color='grey'>{body_txt}</font>"}],
        }

    card = {
        "msg_type": "interactive",
        "card": {
            "schema": "2.0",
            "config": {"wide_screen_mode": True},
            "header": {
                "template": "blue",
                "title": {"tag": "plain_text", "content": f"📊 BÁO CÁO TUẦN HỆ ĐẠI HỌC PTIT — {data['weekCode']}"},
                "subtitle": {"tag": "plain_text", "content": f"Chốt số liệu {data['snapshotDate']} · Đang học: {hc['active']}/{hc['total']} SV"},
            },
            "body": {
                "elements": [
                    {
                        "tag": "column_set",
                        "flex_mode": "bisect",
                        "background_style": "grey",
                        "horizontal_spacing": "default",
                        "columns": [
                            kpi_col("KHÓA KS26", f"{k26['ret']['ALL']['retentionPct']}%", [f"Hà Nội: {k26['ret']['HN']['retentionPct']}%", f"TP.HCM: {k26['ret']['HCM']['retentionPct']}%", f"Đạt môn: {k26['acad']['ALL']['passPct']}%"]),
                            kpi_col("KHÓA KS25", f"{k25['ret']['ALL']['retentionPct']}%", [f"Hà Nội: {k25['ret']['HN']['retentionPct']}%", f"TP.HCM: {k25['ret']['HCM']['retentionPct']}%", f"Khá-Giỏi HCM: {k25['tiers']['HCM']['khaGioiPct']}%"]),
                            kpi_col("KHÓA KS24", f"{k24['ret']['ALL']['retentionPct']}%", [f"Hà Nội: {k24['ret']['HN']['retentionPct']}%", f"TP.HCM: {k24['ret']['HCM']['retentionPct']}%", f"Nợ ≥3 môn: {k24['acad']['ALL']['d3p']} SV"]),
                            kpi_col("KHÓA KS23", f"{k23['ret']['ALL']['retentionPct']}%", [f"Đang học: {k23['ret']['ALL']['active']}/{k23['ret']['ALL']['total']} SV", f"Bảo lưu: {k23['ret']['ALL']['bl']} SV", f"Thôi học: {k23['ret']['ALL']['bh']} SV"]),
                        ],
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "bar",
                            "title": {"text": "1. Tỷ lệ duy trì sĩ số từng khóa"},
                            "data": {"values": ret_vals},
                            "xField": ["cohort", "campus"],
                            "yField": "val",
                            "seriesField": "campus",
                            "color": ["#1B365D", "#C8102E"],
                            "legends": {"visible": True, "orient": "top"},
                            "label": {"visible": True},
                        },
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "bar",
                            "title": {"text": "2. Tỷ lệ học lực Khá – Giỏi từng khóa"},
                            "data": {"values": kg_vals},
                            "xField": ["cohort", "campus"],
                            "yField": "val",
                            "seriesField": "campus",
                            "color": ["#1B365D", "#C8102E"],
                            "legends": {"visible": True, "orient": "top"},
                            "label": {"visible": True},
                        },
                    },
                    {
                        "tag": "markdown",
                        "content": (
                            "**NHẬN ĐỊNH CHÍNH THEO TỪNG KHÓA**\n\n"
                            f"**1. Khóa KS26**\n"
                            f"• Duy trì sĩ số đạt **{k26['ret']['ALL']['retentionPct']}%**, thôi học ở mức thấp **{k26['ret']['ALL']['dropoutPct']}%**.\n"
                            f"• Tỷ lệ đi đúng tiến độ đạt **{k26['acad']['ALL']['onTrackPct']}%** ở cả hai cơ sở.\n\n"
                            f"**2. Khóa KS25**\n"
                            f"• Học lực Khá – Giỏi tại TP.HCM đạt **{k25['tiers']['HCM']['khaGioiPct']}%**, thấp hơn Hà Nội ở mức **{k25['tiers']['HN']['khaGioiPct']}%**.\n"
                            f"• Cần tập trung phụ đạo các môn lập trình chuyên sâu cho KS25 TP.HCM.\n\n"
                            f"**3. Khóa KS24**\n"
                            f"• Hiện còn **{k24['acad']['ALL']['d3p']} SV** nợ từ 3 môn trở lên — Hà Nội **{k24['acad']['HN']['d3p']} SV**, TP.HCM **{k24['acad']['HCM']['d3p']} SV**.\n"
                            f"• Cần chốt sớm kế hoạch học lại và thi lại để đảm bảo tiến độ tốt nghiệp.\n\n"
                            f"**4. Bảo lưu toàn hệ**\n"
                            f"• Hiện có **{hc['bl']} SV** đang bảo lưu và **{hc['bh']} SV** đã thôi học.\n\n"
                            "🔗 [Mở báo cáo chi tiết theo từng khóa](https://yukimarin.github.io/AI-Agent-Phantich/bi/06_Bao_Cao_Dieu_Hanh_PTIT_Executive.html)"
                        ),
                    },
                ]
            },
        },
    }

    req = urllib.request.Request(
        webhook,
        data=json.dumps(card, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


if __name__ == "__main__":
    payload = compute_ceo_ptit_payload()
    html_p, json_p = build_ceo_ptit_html(payload)
    print(f"OK HTML: {html_p} ({html_p.stat().st_size:,} bytes)")
    print(f"OK JSON: {json_p} ({json_p.stat().st_size:,} bytes)")
    if "--send-lark" in sys.argv:
        res = send_ceo_lark_card(payload)
        print("OK LARK:", json.dumps(res, ensure_ascii=False))
