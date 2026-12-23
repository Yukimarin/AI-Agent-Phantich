"""Báo cáo Tuần Hệ Đại học PTIT — Bản Kết hợp Tối ưu (Khóa gốc MSSV · 6 ô Quy mô · Thẻ 5 dòng · 2 Biểu đồ tương tác · Bảng 8 cột).

Đầu ra:
  - output/01_rikkei_bi/06_Bao_Cao_Dieu_Hanh_PTIT_Executive.html
  - output/01_rikkei_bi/ceo_ptit_payload.json
  - Tùy chọn `--send-lark`: Gửi thẻ Báo cáo Tuần tự động vào nhóm Lark.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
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
OUT_HTML = OUTPUT_DIR / "01_rikkei_bi" / "06_Bao_Cao_Dieu_Hanh_PTIT_Executive.html"
OUT_JSON = OUTPUT_DIR / "01_rikkei_bi" / "ceo_ptit_payload.json"

COHORTS = ("KS26", "KS25", "KS24", "KS23")


def _pct(a: float, b: float) -> float:
    return round(a * 100.0 / b, 1) if b > 0 else 0.0


def _norm_name(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or "").strip().lower()))


def _parse_cohort(s: str) -> str:
    u = str(s or "").upper().strip()
    if re.search(r"(KS26|K26|B26|N26|RK26|PTIT-K4\b|^K4$)", u):
        return "KS26"
    if re.search(r"(KS25|K25|B25|N25|PTIT-K3\b|^K3$)", u):
        return "KS25"
    if re.search(r"(KS24|K24|B24|N24|PTIT-K2\b|^K2$)", u):
        return "KS24"
    if re.search(r"(KS23|K23|B23|N23|PTIT-K1\b|^K1$)", u):
        return "KS23"
    return ""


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
    """Tính toán chuẩn hóa 100% theo Khóa gốc nhập học (MSSV), tách rõ Học đúng khóa và Học xuống khóa."""
    wb = openpyxl.load_workbook(MASTER_XLSX, read_only=True, data_only=True)
    ws = wb["Student"]
    ws.reset_dimensions()
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(h or "").strip() for h in rows[0]]
    idx = {h: i for i, h in enumerate(hdr)}

    def g(r, col: str) -> str:
        i = idx.get(col, -1)
        return str(r[i]).strip() if 0 <= i < len(r) and r[i] is not None else ""

    master_coh_by_code: dict[str, str] = {}
    master_coh_by_name: dict[str, str] = {}
    ret_b: dict[tuple[str, str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for r in rows[1:]:
        loai = g(r, "Loại hình khóa học")
        if "PTIT" not in loai.upper() or g(r, "Tình trạng nhập học") != "Đã nhập học":
            continue
        maj = "QTKD" if "QTKD" in loai.upper() else "CNTT"
        cs = g(r, "Cơ sở đào tạo").upper()
        lop = g(r, "Mã lớp hiện tại") or g(r, "Lớp học hiện tại") or ""
        ma = g(r, "Mã học viên/ sinh viên").upper()
        ten_n = _norm_name(g(r, "Họ và tên học viên"))
        camp = "HCM" if ("HCM" in cs or "HỒ CHÍ MINH" in cs or lop.upper().startswith("HCM") or ma.startswith("N2")) else "HN"

        k_orig = _parse_cohort(g(r, "Khóa (Theo MSSV)")) or _parse_cohort(ma)
        k_lop = _parse_cohort(g(r, "Khóa (Theo mã lớp học)")) or _parse_cohort(lop)
        if not k_orig:
            k_orig = k_lop
        if k_orig not in COHORTS:
            continue

        if ma:
            master_coh_by_code[ma] = k_orig
        if ten_n:
            master_coh_by_name[ten_n] = k_orig

        st_raw = g(r, "Tình trạng học viên").lower()
        if "bảo lưu" in st_raw or "nghỉ học có thời hạn" in st_raw:
            st = "BAO_LUU"
        elif "bỏ học" in st_raw:
            st = "BO_HOC"
        elif "đình chỉ" in st_raw:
            st = "DINH_CHI"
        else:
            is_down = bool(k_lop and k_lop != k_orig)
            st = "XUONG_KHOA" if is_down else "DUNG_KHOA"

        for k in (
            ("ALL", "ALL", "ALL"),
            ("ALL", camp, "ALL"),
            (k_orig, "ALL", "ALL"),
            (k_orig, camp, "ALL"),
            (k_orig, camp, maj),
        ):
            ret_b[k][st] += 1
            ret_b[k]["TOTAL"] += 1

    def pack_ret(k: tuple[str, str, str]) -> dict[str, Any]:
        d = ret_b[k]
        tot = d.get("TOTAL", 0)
        dk = d.get("DUNG_KHOA", 0)
        xk = d.get("XUONG_KHOA", 0)
        act = dk + xk
        bl = d.get("BAO_LUU", 0)
        bh = d.get("BO_HOC", 0)
        dc = d.get("DINH_CHI", 0)
        return {
            "total": tot,
            "active": act,
            "onTrack": dk,
            "downCohort": xk,
            "bl": bl,
            "bh": bh,
            "dc": dc,
            "retentionPct": _pct(act, tot),
            "onTrackPct": _pct(dk, tot),
            "downCohortPct": _pct(xk, tot),
            "reservePct": _pct(bl, tot),
            "dropoutPct": _pct(bh + dc, tot),
            "pureDropoutPct": _pct(bh, tot),
        }

    # Kết quả học tập & học lực chuẩn hóa theo Khóa gốc
    s360_raw = json.loads(S360_PATH.read_text(encoding="utf-8"))
    s360 = s360_raw if isinstance(s360_raw, list) else s360_raw.get("students", [])
    acad_b: dict[tuple[str, str, str], dict[str, int]] = defaultdict(lambda: {"pass": 0, "tot": 0, "sv": 0, "d3p": 0})
    tier_b: dict[tuple[str, str, str], dict[str, int]] = defaultdict(lambda: {"G": 0, "K": 0, "TB": 0, "Y": 0, "N": 0})

    for s in s360:
        if str(s.get("status") or "").upper() != "ĐANG HỌC":
            continue
        sc = str(s.get("studentCode") or "").strip().upper()
        nm = _norm_name(str(s.get("fullName") or ""))
        coh = master_coh_by_code.get(sc) or master_coh_by_name.get(nm) or _parse_cohort(sc) or str(s.get("cohort") or "").upper()
        if coh not in ("KS24", "KS25", "KS26"):
            continue
        camp = "HCM" if "HCM" in str(s.get("campus") or s.get("mainClass") or "").upper() else "HN"
        maj = "QTKD" if "QTKD" in str(s.get("major") or s.get("mainClass") or "").upper() else "CNTT"
        cs = s.get("courses") or []
        dec = [int(c["pass"]) for c in cs if _is_clean_settled_course(c.get("courseCode"), coh) and c.get("pass") in (0, 1)]
        if dec:
            p = sum(dec)
            f = len(dec) - p
            for k in ((coh, "ALL", "ALL"), (coh, camp, "ALL"), (coh, camp, maj)):
                acad_b[k]["pass"] += p
                acad_b[k]["tot"] += len(dec)
                acad_b[k]["sv"] += 1
                if f >= 3:
                    acad_b[k]["d3p"] += 1

        vals = []
        for c in cs:
            vs = [c.get(k) for k in ("hackathon1", "hackathon2", "project") if isinstance(c.get(k), (int, float)) and c.get(k) > 0]
            if vs:
                vals.append(sum(vs) / len(vs))
        if vals:
            score = sum(vals) / len(vals)
            t = "G" if score >= 80 else ("K" if score >= 70 else ("TB" if score >= 50 else "Y"))
            for k in ((coh, "ALL", "ALL"), (coh, camp, "ALL"), (coh, camp, maj)):
                tier_b[k][t] += 1
                tier_b[k]["N"] += 1

    def pack_acad(k: tuple[str, str, str]) -> dict[str, Any] | None:
        a = acad_b[k]
        if a["sv"] == 0:
            return None
        return {"sv": a["sv"], "passPct": _pct(a["pass"], a["tot"]), "d3p": a["d3p"], "d3pPct": _pct(a["d3p"], a["sv"])}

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

    # Ước tính đạt môn học kỳ hiện tại (KS25 & KS26)
    rf = json.loads(RISK_PATH.read_text(encoding="utf-8"))
    cfs = rf.get("classForecasts", [])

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
        return {"n": n, "forecastPct": fc}

    by_cohort: dict[str, Any] = {}
    stage_labels = {"KS26": "Năm 1", "KS25": "Năm 2", "KS24": "Năm 3", "KS23": "Năm cuối"}
    for coh in COHORTS:
        by_cohort[coh] = {
            "stage": stage_labels[coh],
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
        "cohorts": by_cohort,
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
  <title>Báo Cáo Tuần Hệ Đại Học PTIT</title>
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
    .wrap {{ max-width: 1200px; margin: 0 auto; padding: 20px 18px 48px; }}
    .hdr {{ background: var(--card); border: 1px solid var(--border); border-top: 4px solid var(--crimson); border-radius: 14px; padding: 18px 22px; margin-bottom: 14px; display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px; }}
    .hdr h1 {{ margin: 0; font-size: 20px; font-weight: 800; color: var(--navy); }}
    .hdr-sub {{ font-size: 12.5px; color: var(--muted); margin-top: 5px; line-height: 1.55; }}
    .badge-date {{ padding: 6px 12px; border-radius: 999px; background: var(--ok-bg); color: var(--ok); font-size: 12px; font-weight: 700; white-space: nowrap; }}
    .headcount-bar {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }}
    .hc {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }}
    .hc-lbl {{ font-size: 11px; color: var(--muted); font-weight: 600; }}
    .hc-val {{ font-size: 19px; font-weight: 800; color: var(--navy); margin-top: 3px; }}
    .filter-bar {{ display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 10px 14px; margin-bottom: 16px; position: sticky; top: 8px; z-index: 20; box-shadow: 0 2px 8px rgba(15,23,42,0.04); }}
    .seg {{ display: inline-flex; gap: 6px; flex-wrap: wrap; }}
    .seg button {{ border: 1px solid var(--border); background: #F8FAFC; color: var(--text); font-family: inherit; font-size: 12.5px; font-weight: 700; padding: 7px 14px; border-radius: 8px; cursor: pointer; transition: all .15s; }}
    .seg button:hover {{ border-color: var(--navy); }}
    .seg button.active {{ background: var(--navy); color: #fff; border-color: var(--navy); }}
    .seg-sm button {{ font-size: 11.5px; padding: 5px 10px; }}
    .cohort-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }}
    .c-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; cursor: pointer; transition: border-color .15s, box-shadow .15s; }}
    .c-card:hover {{ border-color: var(--navy); box-shadow: 0 4px 12px rgba(27,54,93,0.08); }}
    .c-top {{ display: flex; justify-content: space-between; align-items: baseline; }}
    .c-name {{ font-size: 16px; font-weight: 800; color: var(--navy); }}
    .c-stage {{ font-size: 11.5px; color: var(--muted); font-weight: 600; }}
    .c-big {{ font-size: 27px; font-weight: 800; margin: 10px 0 2px; }}
    .c-big-lbl {{ font-size: 11.5px; color: var(--muted); margin-bottom: 11px; }}
    .c-lines {{ font-size: 12.5px; border-top: 1px solid #F1F5F9; padding-top: 9px; display: flex; flex-direction: column; gap: 6px; }}
    .m-row {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
    .m-row span {{ color: var(--muted); }}
    .m-row b {{ color: var(--text); font-variant-numeric: tabular-nums; text-align: right; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-bottom: 16px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; min-width: 0; }}
    .card-head {{ display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }}
    .card h3 {{ margin: 0; font-size: 14.5px; font-weight: 800; color: var(--navy); }}
    .card .note {{ font-size: 12px; color: var(--muted); margin-top: 3px; }}
    .chart-box {{ position: relative; height: 290px; width: 100%; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 8px; }}
    th {{ background: #F8FAFC; color: var(--muted); font-size: 11px; text-transform: uppercase; font-weight: 700; padding: 10px 8px; border-bottom: 2px solid var(--border); text-align: left; }}
    td {{ padding: 10px 8px; border-bottom: 1px solid #F1F5F9; vertical-align: middle; line-height: 1.5; }}
    .r {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .pill {{ display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; }}
    .p-ok {{ background: var(--ok-bg); color: var(--ok); }}
    .p-warn {{ background: var(--warn-bg); color: var(--warn); }}
    .p-bad {{ background: var(--bad-bg); color: var(--bad); }}
    .summary-box {{ background: #FFF8F8; border: 1px solid #FECDD3; border-left: 4px solid var(--crimson); border-radius: 10px; padding: 14px 18px; margin-top: 16px; }}
    .summary-box h4 {{ margin: 0 0 8px; font-size: 13.5px; font-weight: 800; color: var(--crimson); }}
    .summary-list {{ margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.75; color: var(--text); }}
    .summary-list li {{ margin-bottom: 6px; }}
    @media (max-width: 1024px) {{ .cohort-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .headcount-bar {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
    @media (max-width: 720px) {{ .cohort-grid, .grid-2 {{ grid-template-columns: 1fr; }} .headcount-bar {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
  </style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1>BÁO CÁO TUẦN HỆ ĐẠI HỌC PTIT</h1>
      <div class="hdr-sub" id="hdrMeta">Tổng quan theo từng khóa gốc và đối chiếu cơ sở Hà Nội – TP.HCM</div>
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
    <div style="font-size:12px;color:var(--muted);">Số liệu tính theo khóa gốc nhập học</div>
  </div>

  <div class="cohort-grid" id="cardsGrid"></div>

  <div class="grid-2">
    <div class="card">
      <div class="card-head">
        <div>
          <h3 id="ch1Title">1. Cơ cấu sĩ số từng khóa gốc</h3>
          <div class="note" id="ch1Note">Xanh đậm là học đúng khóa, xanh nhạt là học xuống khóa</div>
        </div>
      </div>
      <div class="chart-box"><canvas id="ch1"></canvas></div>
    </div>
    <div class="card">
      <div class="card-head">
        <div>
          <h3 id="ch2Title">2. So sánh Hà Nội và TP.HCM</h3>
          <div class="note" id="ch2Note">Đường nét đứt thể hiện mức chung của từng khóa</div>
        </div>
        <div class="seg seg-sm" id="segMetric">
          <button class="active" data-m="ret">Duy trì sĩ số</button>
          <button data-m="pass">Đạt môn</button>
          <button data-m="kg">Khá – Giỏi</button>
        </div>
      </div>
      <div class="chart-box"><canvas id="ch2"></canvas></div>
    </div>
  </div>

  <div class="card">
    <h3 id="tblTitle">3. Bảng đối chiếu theo Khóa gốc và Cơ sở</h3>
    <table>
      <thead id="tblHead"></thead>
      <tbody id="tblBody"></tbody>
    </table>
    <div class="summary-box">
      <h4 id="sumTitle">3 Điểm chính cần lưu ý</h4>
      <ul class="summary-list" id="sumList"></ul>
    </div>
  </div>
</div>

<script>
Chart.register(ChartDataLabels);
const DATA = {payload_js};
let activeCoh = 'ALL';
let activeMetric = 'ret';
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

function renderHeader() {{
  const h = DATA.headcount.ALL, hHN = DATA.headcount.HN, hHCM = DATA.headcount.HCM;
  document.getElementById('liveBadge').textContent = `${{DATA.weekCode}} · Chốt ${{DATA.snapshotDate}}`;
  document.getElementById('hdrMeta').innerHTML =
    `Tổng quan theo từng khóa gốc và đối chiếu cơ sở Hà Nội – TP.HCM<br/>Cập nhật lúc <b>${{DATA.generatedAt}}</b>`;

  document.getElementById('headcountBar').innerHTML = `
    <div class="hc"><div class="hc-lbl">Tổng đã nhập học</div><div class="hc-val">${{h.total.toLocaleString('vi-VN')}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Tổng đang theo học</div><div class="hc-val" style="color:var(--ok)">${{h.active.toLocaleString('vi-VN')}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Đang học tại Hà Nội</div><div class="hc-val">${{hHN.active.toLocaleString('vi-VN')}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Đang học tại TP.HCM</div><div class="hc-val" style="color:var(--crimson)">${{hHCM.active.toLocaleString('vi-VN')}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Đang bảo lưu</div><div class="hc-val" style="color:var(--warn)">${{h.bl}} SV</div></div>
    <div class="hc"><div class="hc-lbl">Đã thôi học</div><div class="hc-val" style="color:var(--bad)">${{h.bh}} SV</div></div>
  `;
}}

function renderCards() {{
  if (activeCoh === 'ALL') {{
    const order = ['KS26', 'KS25', 'KS24', 'KS23'];
    document.getElementById('cardsGrid').innerHTML = order.map(co => {{
      const c = DATA.cohorts[co];
      const r = c.ret.ALL, rHN = c.ret.HN, rHCM = c.ret.HCM;
      const a = c.acad.ALL;
      const col = r.retentionPct >= 90 ? 'var(--ok)' : (r.retentionPct >= 75 ? 'var(--navy)' : 'var(--warn)');
      const rows = [
        mRow('Học đúng khóa', `${{r.onTrackPct}}%`, 'var(--ok)'),
        mRow('Học xuống khóa', `${{r.downCohortPct}}%`, r.downCohortPct >= 15 ? 'var(--warn)' : ''),
        mRow('Hà Nội / TP.HCM', `${{rHN.retentionPct}}% / ${{rHCM.retentionPct}}%`),
        a ? mRow('Đạt môn lũy kế', `${{a.passPct}}%`) : mRow('Đang bảo lưu', `${{r.bl}} SV — ${{r.reservePct}}%`),
        a ? mRow('Nợ từ 3 môn trở lên', `${{a.d3p}} SV`, a.d3p >= 100 ? 'var(--crimson)' : '') : mRow('Đã thôi học', `${{r.bh}} SV — ${{r.pureDropoutPct}}%`, 'var(--crimson)'),
      ];
      return `
        <div class="c-card" onclick="selectCohort('${{co}}')">
          <div class="c-top"><div class="c-name">${{co}}</div><div class="c-stage">${{c.stage}}</div></div>
          <div class="c-big" style="color:${{col}}">${{r.retentionPct}}%</div>
          <div class="c-big-lbl">Duy trì sĩ số · ${{r.active}} / ${{r.total}} SV</div>
          <div class="c-lines">${{rows.join('')}}</div>
        </div>
      `;
    }}).join('');
  }} else {{
    const c = DATA.cohorts[activeCoh];
    const r = c.ret.ALL, rHN = c.ret.HN, rHCM = c.ret.HCM;
    const a = c.acad.ALL, t = c.tiers.ALL, f = c.fc.ALL;
    document.getElementById('cardsGrid').innerHTML = `
      <div class="c-card">
        <div class="c-top"><div class="c-name">Duy trì sĩ số</div><div class="c-stage">${{activeCoh}}</div></div>
        <div class="c-big" style="color:var(--navy)">${{r.retentionPct}}%</div>
        <div class="c-big-lbl">${{r.active}} / ${{r.total}} SV đang học</div>
        <div class="c-lines">
          ${{mRow('Học đúng khóa', `${{r.onTrack}} SV — ${{r.onTrackPct}}%`, 'var(--ok)')}}
          ${{mRow('Học xuống khóa', `${{r.downCohort}} SV — ${{r.downCohortPct}}%`, 'var(--warn)')}}
          ${{mRow('Hà Nội / TP.HCM', `${{rHN.retentionPct}}% / ${{rHCM.retentionPct}}%`)}}
        </div>
      </div>
      <div class="c-card">
        <div class="c-top"><div class="c-name">Thôi học &amp; Bảo lưu</div><div class="c-stage">${{activeCoh}}</div></div>
        <div class="c-big" style="color:var(--crimson)">${{r.pureDropoutPct}}%</div>
        <div class="c-big-lbl">Tỷ lệ thôi học thực tế</div>
        <div class="c-lines">
          ${{mRow('Đã thôi học', `${{r.bh}} SV`)}}
          ${{mRow('Thôi học HN / HCM', `${{rHN.bh}} / ${{rHCM.bh}} SV`)}}
          ${{mRow('Đang bảo lưu', `${{r.bl}} SV — ${{r.reservePct}}%`)}}
        </div>
      </div>
      <div class="c-card">
        <div class="c-top"><div class="c-name">Đạt môn lũy kế</div><div class="c-stage">${{activeCoh}}</div></div>
        <div class="c-big" style="color:var(--ok)">${{a ? a.passPct + '%' : '—'}}</div>
        <div class="c-big-lbl">Các học phần đã chốt điểm</div>
        <div class="c-lines">
          ${{a ? mRow('Hà Nội / TP.HCM', `${{c.acad.HN.passPct}}% / ${{c.acad.HCM.passPct}}%`) : mRow('Trạng thái', 'Năm cuối')}}
          ${{a ? mRow('Nợ từ 3 môn trở lên', `${{a.d3p}} SV — ${{a.d3pPct}}%`, 'var(--crimson)') : ''}}
          ${{f ? mRow('Ước tính kỳ này', `${{f.forecastPct}}%`) : ''}}
        </div>
      </div>
      <div class="c-card">
        <div class="c-top"><div class="c-name">Học lực Khá – Giỏi</div><div class="c-stage">${{activeCoh}}</div></div>
        <div class="c-big" style="color:var(--navy)">${{t ? t.khaGioiPct + '%' : '—'}}</div>
        <div class="c-big-lbl">Điểm thi và đồ án thực tế</div>
        <div class="c-lines">
          ${{t ? mRow('Hà Nội', `${{c.tiers.HN.khaGioiPct}}%`) : mRow('Trạng thái', 'Theo dõi tốt nghiệp')}}
          ${{t ? mRow('TP.HCM', `${{c.tiers.HCM.khaGioiPct}}%`, 'var(--crimson)') : ''}}
          ${{t ? mRow('Trung bình / Yếu', `${{t.tbPct}}% / ${{t.yeuPct}}%`) : ''}}
        </div>
      </div>
    `;
  }}
}}

function renderCharts() {{
  if (chart1) chart1.destroy();
  if (chart2) chart2.destroy();

  if (activeCoh === 'ALL') {{
    const labels = ['KS23', 'KS24', 'KS25', 'KS26'];
    document.getElementById('ch1Title').textContent = '1. Cơ cấu sĩ số từng khóa gốc';
    document.getElementById('ch1Note').textContent = 'Xanh đậm là học đúng khóa, xanh nhạt là học xuống khóa';
    chart1 = new Chart(document.getElementById('ch1'), {{
      type: 'bar',
      data: {{
        labels,
        datasets: [
          {{ label: 'Học đúng khóa', data: labels.map(c => DATA.cohorts[c].ret.ALL.onTrackPct), backgroundColor: '#1B365D', borderRadius: 4 }},
          {{ label: 'Học xuống khóa', data: labels.map(c => DATA.cohorts[c].ret.ALL.downCohortPct), backgroundColor: '#60A5FA', borderRadius: 4 }},
          {{ label: 'Bảo lưu', data: labels.map(c => DATA.cohorts[c].ret.ALL.reservePct), backgroundColor: '#F59E0B', borderRadius: 4 }},
          {{ label: 'Thôi học', data: labels.map(c => DATA.cohorts[c].ret.ALL.dropoutPct), backgroundColor: '#C8102E', borderRadius: 4 }},
        ]
      }},
      options: {{
        responsive: true, maintainAspectRatio: false,
        plugins: {{
          legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ size: 11.5, weight: '600' }} }} }},
          datalabels: {{ color: '#fff', font: {{ size: 10.5, weight: '700' }}, formatter: v => v >= 8 ? v.toFixed(0) + '%' : '' }}
        }},
        scales: {{ x: {{ stacked: true, grid: {{ display: false }} }}, y: {{ stacked: true, max: 100, ticks: {{ callback: v => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }} }}
      }}
    }});

    document.getElementById('segMetric').style.display = 'inline-flex';
    const mCfg = {{
      ret: {{ title: '2. Duy trì sĩ số: Hà Nội và TP.HCM', labels: ['KS23', 'KS24', 'KS25', 'KS26'], fn: (co, cp) => DATA.cohorts[co].ret[cp].retentionPct, max: 110 }},
      pass: {{ title: '2. Đạt môn lũy kế: Hà Nội và TP.HCM', labels: ['KS24', 'KS25', 'KS26'], fn: (co, cp) => DATA.cohorts[co].acad[cp].passPct, max: 105 }},
      kg: {{ title: '2. Học lực Khá – Giỏi: Hà Nội và TP.HCM', labels: ['KS24', 'KS25', 'KS26'], fn: (co, cp) => DATA.cohorts[co].tiers[cp].khaGioiPct, max: 70 }},
    }}[activeMetric];
    document.getElementById('ch2Title').textContent = mCfg.title;
    document.getElementById('ch2Note').textContent = 'Đường nét đứt thể hiện mức chung của từng khóa';
    chart2 = new Chart(document.getElementById('ch2'), {{
      type: 'bar',
      data: {{
        labels: mCfg.labels,
        datasets: [
          {{ type: 'bar', label: 'Hà Nội', data: mCfg.labels.map(c => mCfg.fn(c, 'HN')), backgroundColor: '#1B365D', borderRadius: 6, maxBarThickness: 34, order: 2 }},
          {{ type: 'bar', label: 'TP.HCM', data: mCfg.labels.map(c => mCfg.fn(c, 'HCM')), backgroundColor: '#C8102E', borderRadius: 6, maxBarThickness: 34, order: 2 }},
          {{ type: 'line', label: 'Mức chung từng khóa', data: mCfg.labels.map(c => mCfg.fn(c, 'ALL')), borderColor: '#0F172A', borderWidth: 2, borderDash: [6, 4], pointRadius: 4, pointBackgroundColor: '#fff', order: 1, datalabels: {{ display: false }} }},
        ]
      }},
      options: {{
        responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ top: 24 }} }},
        plugins: {{
          legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ size: 11.5, weight: '600' }} }} }},
          datalabels: {{ anchor: 'end', align: 'top', offset: 2, font: {{ size: 10.5, weight: '700' }}, formatter: v => v.toFixed(1) + '%' }}
        }},
        scales: {{ y: {{ beginAtZero: true, max: mCfg.max, ticks: {{ callback: v => v + '%' }}, grid: {{ color: '#EEF2F6' }} }}, x: {{ grid: {{ display: false }} }} }}
      }}
    }});
  }} else {{
    const c = DATA.cohorts[activeCoh];
    document.getElementById('segMetric').style.display = 'none';
    document.getElementById('ch1Title').textContent = `1. Cơ cấu sĩ số Khóa ${{activeCoh}}: Hà Nội và TP.HCM`;
    document.getElementById('ch1Note').textContent = 'Tỷ trọng theo từng trạng thái học vụ';
    chart1 = new Chart(document.getElementById('ch1'), {{
      type: 'bar',
      data: {{
        labels: ['Hà Nội', 'TP.HCM'],
        datasets: [
          {{ label: 'Học đúng khóa', data: [c.ret.HN.onTrackPct, c.ret.HCM.onTrackPct], backgroundColor: '#1B365D', borderRadius: 4 }},
          {{ label: 'Học xuống khóa', data: [c.ret.HN.downCohortPct, c.ret.HCM.downCohortPct], backgroundColor: '#60A5FA', borderRadius: 4 }},
          {{ label: 'Bảo lưu', data: [c.ret.HN.reservePct, c.ret.HCM.reservePct], backgroundColor: '#F59E0B', borderRadius: 4 }},
          {{ label: 'Thôi học', data: [c.ret.HN.dropoutPct, c.ret.HCM.dropoutPct], backgroundColor: '#C8102E', borderRadius: 4 }},
        ]
      }},
      options: {{
        responsive: true, maintainAspectRatio: false,
        plugins: {{
          legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 9, font: {{ size: 11.5, weight: '600' }} }} }},
          datalabels: {{ color: '#fff', font: {{ size: 11, weight: '700' }}, formatter: v => v >= 7 ? v.toFixed(0) + '%' : '' }}
        }},
        scales: {{ x: {{ stacked: true, grid: {{ display: false }} }}, y: {{ stacked: true, max: 100, ticks: {{ callback: v => v + '%', stepSize: 20 }}, grid: {{ color: '#EEF2F6' }} }} }}
      }}
    }});

    if (c.tiers.ALL) {{
      document.getElementById('ch2Title').textContent = `2. Phân bố học lực Khóa ${{activeCoh}}`;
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
      document.getElementById('ch2Title').textContent = `2. Số lượng sinh viên Khóa ${{activeCoh}}`;
      document.getElementById('ch2Note').textContent = 'Phân bổ theo hai cơ sở';
      chart2 = new Chart(document.getElementById('ch2'), {{
        type: 'bar',
        data: {{
          labels: ['Đúng khóa', 'Xuống khóa', 'Bảo lưu', 'Thôi học'],
          datasets: [
            {{ label: 'Hà Nội', data: [c.ret.HN.onTrack, c.ret.HN.downCohort, c.ret.HN.bl, c.ret.HN.bh], backgroundColor: '#1B365D', borderRadius: 6, maxBarThickness: 36 }},
            {{ label: 'TP.HCM', data: [c.ret.HCM.onTrack, c.ret.HCM.downCohort, c.ret.HCM.bl, c.ret.HCM.bh], backgroundColor: '#C8102E', borderRadius: 6, maxBarThickness: 36 }},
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
  }}
}}

function renderTableAndSummary() {{
  document.getElementById('tblHead').innerHTML = `
    <tr>
      <th>${{activeCoh === 'ALL' ? 'Khóa gốc và Cơ sở' : 'Ngành và Cơ sở'}}</th>
      <th class="r">Duy trì sĩ số</th>
      <th class="r">Đúng / Xuống khóa</th>
      <th class="r">Thôi học / Bảo lưu</th>
      <th class="r">Đạt môn lũy kế</th>
      <th class="r">Nợ từ 3 môn</th>
      <th class="r">Khá – Giỏi</th>
      <th class="r">Ước tính kỳ này</th>
    </tr>`;

  const rows = [];
  if (activeCoh === 'ALL') {{
    document.getElementById('tblTitle').textContent = '3. Bảng đối chiếu theo Khóa gốc và Cơ sở';
    for (const co of ['KS26', 'KS25', 'KS24', 'KS23']) {{
      const c = DATA.cohorts[co];
      for (const cp of ['HN', 'HCM']) {{
        const r = c.ret[cp], a = c.acad[cp], t = c.tiers[cp], f = c.fc[cp];
        rows.push(`
          <tr>
            <td><b>${{co}}</b> — ${{cp === 'HN' ? 'Hà Nội' : 'TP.HCM'}}</td>
            <td class="r">${{pillHtml(r.retentionPct, 85, 75)}}<br/><span style="font-size:11px;color:var(--muted)">${{r.active}} / ${{r.total}} SV</span></td>
            <td class="r">${{r.onTrackPct}}% / ${{r.downCohortPct}}%<br/><span style="font-size:11px;color:var(--muted)">${{r.onTrack}} / ${{r.downCohort}} SV</span></td>
            <td class="r">${{r.bh}} / ${{r.bl}} SV<br/><span style="font-size:11px;color:var(--muted)">${{r.pureDropoutPct}}% / ${{r.reservePct}}%</span></td>
            <td class="r">${{a ? a.passPct + '%' : '—'}}</td>
            <td class="r">${{a ? `${{a.d3p}} SV<br/><span style="font-size:11px;color:var(--muted)">${{a.d3pPct}}%</span>` : '—'}}</td>
            <td class="r">${{t ? t.khaGioiPct + '%' : '—'}}</td>
            <td class="r">${{f ? pillHtml(f.forecastPct, 80, 75) : '—'}}</td>
          </tr>
        `);
      }}
    }}
    const k26 = DATA.cohorts.KS26, k25 = DATA.cohorts.KS25, k24 = DATA.cohorts.KS24;
    document.getElementById('sumTitle').textContent = '3 Điểm chính cần lưu ý';
    document.getElementById('sumList').innerHTML = `
      <li><b>Khóa KS26 giữ chân và học tập rất tốt:</b><br/>Tỷ lệ duy trì đạt <b>${{k26.ret.ALL.retentionPct}}%</b> với <b>${{k26.ret.ALL.active}} / ${{k26.ret.ALL.total}} SV</b> học đúng khóa.<br/>Tỷ lệ đạt môn kỳ đầu đạt <b>${{k26.acad.ALL.passPct}}%</b>, nhóm nợ từ 3 môn chỉ có <b>${{k26.acad.ALL.d3p}} SV</b>.</li>
      <li><b>Khóa KS25 là tâm điểm chênh lệch giữa hai cơ sở:</b><br/>Học lực Khá – Giỏi tại TP.HCM đạt <b>${{k25.tiers.HCM.khaGioiPct}}%</b>, thấp hơn Hà Nội ở mức <b>${{k25.tiers.HN.khaGioiPct}}%</b>.<br/>Toàn khóa KS25 có <b>${{k25.ret.ALL.downCohort}} SV</b> đang học xuống khóa.</li>
      <li><b>Khóa KS24 cần phương án cho nhóm chậm tiến độ:</b><br/>Tỷ lệ học đúng khóa là <b>${{k24.ret.ALL.onTrackPct}}%</b>, có <b>${{k24.ret.ALL.downCohort}} SV</b> đã xuống khóa dưới và <b>${{k24.acad.ALL.d3p}} SV</b> đang nợ từ 3 môn trở lên.</li>
    `;
  }} else {{
    const c = DATA.cohorts[activeCoh];
    document.getElementById('tblTitle').textContent = `3. Chi tiết Khóa ${{activeCoh}} theo Ngành và Cơ sở`;
    for (const [lbl, key, isTot] of [
      ['Tổng Khóa ' + activeCoh, 'ALL', true],
      ['Ngành CNTT — Hà Nội', 'CNTT_HN', false],
      ['Ngành CNTT — TP.HCM', 'CNTT_HCM', false],
      ['Ngành QTKD — Hà Nội', 'QTKD_HN', false],
      ['Ngành QTKD — TP.HCM', 'QTKD_HCM', false],
    ]) {{
      const r = c.ret[key];
      if (!r || r.total === 0) continue;
      const a = c.acad[key], t = c.tiers[key], f = c.fc[key];
      rows.push(`
        <tr style="${{isTot ? 'background:#F8FAFC;font-weight:700;' : ''}}">
          <td>${{lbl}}</td>
          <td class="r">${{pillHtml(r.retentionPct, 85, 75)}}<br/><span style="font-size:11px;color:var(--muted)">${{r.active}} / ${{r.total}} SV</span></td>
          <td class="r">${{r.onTrackPct}}% / ${{r.downCohortPct}}%<br/><span style="font-size:11px;color:var(--muted)">${{r.onTrack}} / ${{r.downCohort}} SV</span></td>
          <td class="r">${{r.bh}} / ${{r.bl}} SV<br/><span style="font-size:11px;color:var(--muted)">${{r.pureDropoutPct}}% / ${{r.reservePct}}%</span></td>
          <td class="r">${{a ? a.passPct + '%' : '—'}}</td>
          <td class="r">${{a ? `${{a.d3p}} SV<br/><span style="font-size:11px;color:var(--muted)">${{a.d3pPct}}%</span>` : '—'}}</td>
          <td class="r">${{t ? t.khaGioiPct + '%' : '—'}}</td>
          <td class="r">${{f ? pillHtml(f.forecastPct, 80, 75) : '—'}}</td>
        </tr>
      `);
    }}
    const r = c.ret.ALL, a = c.acad.ALL, t = c.tiers.ALL;
    document.getElementById('sumTitle').textContent = `Tóm tắt Khóa ${{activeCoh}}`;
    document.getElementById('sumList').innerHTML = `
      <li><b>Sĩ số gốc:</b><br/>Tổng nhập học <b>${{r.total}} SV</b>, đang học đúng khóa <b>${{r.onTrack}} SV</b> và học xuống khóa <b>${{r.downCohort}} SV</b>.</li>
      ${{a ? `<li><b>Tiến độ học tập:</b><br/>Tỷ lệ đạt môn lũy kế đạt <b>${{a.passPct}}%</b>, hiện có <b>${{a.d3p}} SV</b> nợ từ 3 môn trở lên.</li>` : ''}}
      ${{t ? `<li><b>Học lực Khá – Giỏi:</b><br/>Hà Nội đạt <b>${{c.tiers.HN.khaGioiPct}}%</b> và TP.HCM đạt <b>${{c.tiers.HCM.khaGioiPct}}%</b>.</li>` : ''}}
    `;
  }}
  document.getElementById('tblBody').innerHTML = rows.join('');
}}

function selectCohort(co) {{
  activeCoh = co;
  document.querySelectorAll('#segCohort button').forEach(b => b.classList.toggle('active', b.getAttribute('data-coh') === co));
  renderCards();
  renderCharts();
  renderTableAndSummary();
}}

document.querySelectorAll('#segCohort button').forEach(btn => {{
  btn.addEventListener('click', () => selectCohort(btn.getAttribute('data-coh')));
}});
document.querySelectorAll('#segMetric button').forEach(btn => {{
  btn.addEventListener('click', () => {{
    activeMetric = btn.getAttribute('data-m');
    document.querySelectorAll('#segMetric button').forEach(b => b.classList.toggle('active', b === btn));
    renderCharts();
  }});
}});

renderHeader();
selectCohort('ALL');

async function syncLive() {{
  try {{
    const res = await fetch('ceo_ptit_payload.json?t=' + Date.now(), {{ cache: 'no-store' }});
    if (!res.ok) return;
    const fresh = await res.json();
    if (fresh && fresh.generatedAt && fresh.generatedAt !== DATA.generatedAt) {{
      Object.assign(DATA, fresh);
      renderHeader();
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
    """Gửi thẻ Báo cáo Tuần kết hợp tối ưu theo Khóa gốc vào nhóm Lark."""
    _load_dotenv()
    webhook = os.getenv("LARK_WEBHOOK_URL", "").strip()
    if not webhook:
        raise RuntimeError("Thiếu LARK_WEBHOOK_URL trong .env")

    k26, k25, k24, k23 = data["cohorts"]["KS26"], data["cohorts"]["KS25"], data["cohorts"]["KS24"], data["cohorts"]["KS23"]
    hc = data["headcount"]["ALL"]
    hc_hn = data["headcount"]["HN"]
    hc_hcm = data["headcount"]["HCM"]

    stack_vals = []
    for co in ("KS23", "KS24", "KS25", "KS26"):
        r = data["cohorts"][co]["ret"]["ALL"]
        stack_vals.append({"cohort": co, "status": "1. Học đúng khóa", "val": r["onTrackPct"]})
        stack_vals.append({"cohort": co, "status": "2. Học xuống khóa", "val": r["downCohortPct"]})
        stack_vals.append({"cohort": co, "status": "3. Bảo lưu", "val": r["reservePct"]})
        stack_vals.append({"cohort": co, "status": "4. Thôi học", "val": r["dropoutPct"]})

    kg_vals = []
    for co in ("KS24", "KS25", "KS26"):
        kg_vals.append({"cohort": co, "campus": "Hà Nội", "val": data["cohorts"][co]["tiers"]["HN"]["khaGioiPct"]})
        kg_vals.append({"cohort": co, "campus": "TP.HCM", "val": data["cohorts"][co]["tiers"]["HCM"]["khaGioiPct"]})

    def kpi_col(title: str, big: str, lines: list[str]) -> dict[str, Any]:
        return {
            "tag": "column",
            "width": "weighted",
            "weight": 1,
            "vertical_align": "top",
            "elements": [{"tag": "markdown", "content": f"<font color='grey'>{title}</font>\n**{big}**\n<font color='grey'>" + "\n".join(lines) + "</font>"}],
        }

    card = {
        "msg_type": "interactive",
        "card": {
            "schema": "2.0",
            "config": {"wide_screen_mode": True},
            "header": {
                "template": "blue",
                "title": {"tag": "plain_text", "content": f"📊 BÁO CÁO TUẦN HỆ ĐẠI HỌC PTIT — {data['weekCode']}"},
                "subtitle": {"tag": "plain_text", "content": f"Chốt {data['snapshotDate']} · Đang học: {hc['active']}/{hc['total']} SV · Hà Nội {hc_hn['active']} · TP.HCM {hc_hcm['active']}"},
            },
            "body": {
                "elements": [
                    {
                        "tag": "column_set",
                        "flex_mode": "bisect",
                        "background_style": "grey",
                        "horizontal_spacing": "default",
                        "columns": [
                            kpi_col("KHÓA KS26", f"{k26['ret']['ALL']['retentionPct']}%", [f"Đúng khóa: {k26['ret']['ALL']['onTrackPct']}%", f"HN / HCM: {k26['ret']['HN']['retentionPct']}% / {k26['ret']['HCM']['retentionPct']}%", f"Đạt môn: {k26['acad']['ALL']['passPct']}%"]),
                            kpi_col("KHÓA KS25", f"{k25['ret']['ALL']['retentionPct']}%", [f"Đúng / Xuống: {k25['ret']['ALL']['onTrackPct']}% / {k25['ret']['ALL']['downCohortPct']}%", f"HN / HCM: {k25['ret']['HN']['retentionPct']}% / {k25['ret']['HCM']['retentionPct']}%", f"Khá-Giỏi HCM: {k25['tiers']['HCM']['khaGioiPct']}%"]),
                            kpi_col("KHÓA KS24", f"{k24['ret']['ALL']['retentionPct']}%", [f"Đúng / Xuống: {k24['ret']['ALL']['onTrackPct']}% / {k24['ret']['ALL']['downCohortPct']}%", f"HN / HCM: {k24['ret']['HN']['retentionPct']}% / {k24['ret']['HCM']['retentionPct']}%", f"Nợ ≥3 môn: {k24['acad']['ALL']['d3p']} SV"]),
                            kpi_col("KHÓA KS23", f"{k23['ret']['ALL']['retentionPct']}%", [f"Đúng / Xuống: {k23['ret']['ALL']['onTrackPct']}% / {k23['ret']['ALL']['downCohortPct']}%", f"Bảo lưu: {k23['ret']['ALL']['bl']} SV", f"Thôi học: {k23['ret']['ALL']['bh']} SV"]),
                        ],
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "bar",
                            "title": {"text": "1. Cơ cấu sĩ số từng khóa gốc"},
                            "data": {"values": stack_vals},
                            "xField": "cohort",
                            "yField": "val",
                            "seriesField": "status",
                            "stack": True,
                            "color": ["#1B365D", "#60A5FA", "#F59E0B", "#C8102E"],
                            "legends": {"visible": True, "orient": "top"},
                            "label": {"visible": True},
                        },
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "bar",
                            "title": {"text": "2. Tỷ lệ học lực Khá – Giỏi: Hà Nội và TP.HCM"},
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
                            "**3 ĐIỂM CHÍNH CẦN LƯU Ý**\n\n"
                            f"**1. Khóa KS26**\n"
                            f"• Duy trì sĩ số đạt **{k26['ret']['ALL']['retentionPct']}%** với **{k26['ret']['ALL']['active']}/{k26['ret']['ALL']['total']} SV** học đúng khóa.\n"
                            f"• Tỷ lệ đạt môn kỳ đầu đạt **{k26['acad']['ALL']['passPct']}%**, nhóm nợ từ 3 môn chỉ có **{k26['acad']['ALL']['d3p']} SV**.\n\n"
                            f"**2. Khóa KS25**\n"
                            f"• Học lực Khá – Giỏi tại TP.HCM đạt **{k25['tiers']['HCM']['khaGioiPct']}%**, thấp hơn Hà Nội ở mức **{k25['tiers']['HN']['khaGioiPct']}%**.\n"
                            f"• Toàn khóa có **{k25['ret']['ALL']['downCohort']} SV** đang học xuống khóa.\n\n"
                            f"**3. Khóa KS24**\n"
                            f"• Học đúng khóa đạt **{k24['ret']['ALL']['onTrackPct']}%**, có **{k24['ret']['ALL']['downCohort']} SV** xuống khóa dưới và **{k24['acad']['ALL']['d3p']} SV** nợ từ 3 môn trở lên.\n\n"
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
