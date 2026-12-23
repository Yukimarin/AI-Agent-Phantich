"""Báo cáo Tuần Hệ Đại học PTIT — Giao diện Tối giản 2 Màu Chuẩn Lãnh đạo.

Nguyên tắc thiết kế:
  - Phạm vi: 100% Hệ Đại học PTIT, tính theo Khóa gốc nhập học (MSSV), 3 trạng thái sạch (Đang học · Bảo lưu · Thôi học).
  - Bảng màu tiết chế tối đa: Nền trắng/xám trung tính + Đúng 2 màu dữ liệu (Hà Nội #1E293B · TP.HCM #B91C1C).
  - Đồng bộ 1 form biểu đồ duy nhất: Cột nhóm Hà Nội vs TP.HCM kèm đường mức chung từng khóa.
  - Bảng chi tiết gom tách rõ 2 cụm Cơ sở (Cụm Hà Nội · Cụm TP.HCM), xếp đúng thứ tự KS26 → KS25 → KS24 → KS23.
  - Có bộ lọc tách riêng từng khóa (Tổng quan 4 khóa · KS26 · KS25 · KS24 · KS23).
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
    """Tổng hợp số liệu sạch 100% Hệ PTIT theo Khóa gốc nhập học (MSSV) và 2 cơ sở Hà Nội – TP.HCM."""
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
        elif "bỏ học" in st_raw or "đình chỉ" in st_raw:
            st = "THOI_HOC"
        else:
            st = "DANG_HOC"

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
        act = d.get("DANG_HOC", 0)
        bl = d.get("BAO_LUU", 0)
        th = d.get("THOI_HOC", 0)
        return {
            "total": tot,
            "active": act,
            "bl": bl,
            "th": th,
            "retentionPct": _pct(act, tot),
            "reservePct": _pct(bl, tot),
            "dropoutPct": _pct(th, tot),
        }

    # Kết quả học tập & học lực theo Khóa gốc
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
            for k in (("ALL", "ALL", "ALL"), ("ALL", camp, "ALL"), (coh, "ALL", "ALL"), (coh, camp, "ALL"), (coh, camp, maj)):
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
            for k in (("ALL", "ALL", "ALL"), ("ALL", camp, "ALL"), (coh, "ALL", "ALL"), (coh, camp, "ALL"), (coh, camp, maj)):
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

    rf = json.loads(RISK_PATH.read_text(encoding="utf-8"))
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
        }

    now = datetime.now()
    iso_year, iso_week, _ = now.isocalendar()
    return {
        "weekCode": f"Tuần {iso_week:02d}/{iso_year}",
        "generatedAt": now.strftime("%d/%m/%Y %H:%M"),
        "snapshotDate": rf.get("snapshotDate", now.strftime("%Y-%m-%d")),
        "summary": {
            "ALL": {"ret": pack_ret(("ALL", "ALL", "ALL")), "acad": pack_acad(("ALL", "ALL", "ALL")), "tiers": pack_tier(("ALL", "ALL", "ALL"))},
            "HN": {"ret": pack_ret(("ALL", "HN", "ALL")), "acad": pack_acad(("ALL", "HN", "ALL")), "tiers": pack_tier(("ALL", "HN", "ALL"))},
            "HCM": {"ret": pack_ret(("ALL", "HCM", "ALL")), "acad": pack_acad(("ALL", "HCM", "ALL")), "tiers": pack_tier(("ALL", "HCM", "ALL"))},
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
      --bg: #F8FAFC; --card: #FFFFFF; --border: #E2E8F0; --border-strong: #CBD5E1;
      --text: #0F172A; --muted: #64748B; --hn: #1E293B; --hcm: #B91C1C;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: 'Be Vietnam Pro', system-ui, sans-serif; background: var(--bg); color: var(--text); overflow-x: hidden; }}
    .wrap {{ max-width: 1180px; margin: 0 auto; padding: 22px 18px 56px; }}
    .hdr {{ background: var(--card); border: 1px solid var(--border); border-top: 3px solid var(--hcm); border-radius: 12px; padding: 20px 24px; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px; }}
    .hdr h1 {{ margin: 0; font-size: 20px; font-weight: 800; color: var(--hn); letter-spacing: -0.2px; }}
    .hdr-sub {{ font-size: 13px; color: var(--muted); margin-top: 6px; line-height: 1.5; }}
    .badge-date {{ padding: 6px 12px; border-radius: 8px; background: #F1F5F9; color: var(--hn); font-size: 12px; font-weight: 700; white-space: nowrap; }}
    .filter-bar {{ display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 10px 14px; margin-bottom: 16px; position: sticky; top: 8px; z-index: 20; box-shadow: 0 2px 6px rgba(15,23,42,0.04); }}
    .seg {{ display: inline-flex; gap: 6px; flex-wrap: wrap; }}
    .seg button {{ border: 1px solid var(--border); background: #FFFFFF; color: var(--hn); font-family: inherit; font-size: 12.5px; font-weight: 600; padding: 7px 14px; border-radius: 8px; cursor: pointer; transition: all .15s; }}
    .seg button:hover {{ border-color: var(--hn); background: #F8FAFC; }}
    .seg button.active {{ background: var(--hn); color: #FFFFFF; border-color: var(--hn); }}
    .seg-sm button {{ font-size: 11.5px; padding: 5px 10px; }}
    .kpi-grid-4 {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }}
    .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; }}
    .kpi-top {{ display: flex; justify-content: space-between; align-items: baseline; }}
    .kpi-lbl {{ font-size: 11.5px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: 0.3px; }}
    .kpi-val {{ font-size: 28px; font-weight: 800; color: var(--hn); margin: 8px 0 2px; font-variant-numeric: tabular-nums; }}
    .kpi-val.accent {{ color: var(--hcm); }}
    .kpi-sub {{ font-size: 12px; color: var(--muted); margin-bottom: 10px; }}
    .c-lines {{ font-size: 12.5px; border-top: 1px solid #F1F5F9; padding-top: 10px; display: flex; flex-direction: column; gap: 6px; }}
    .m-row {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
    .m-row span {{ color: var(--muted); }}
    .m-row b {{ color: var(--text); font-variant-numeric: tabular-nums; text-align: right; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-bottom: 16px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; min-width: 0; margin-bottom: 16px; }}
    .card-head {{ display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }}
    .card h3 {{ margin: 0; font-size: 14.5px; font-weight: 800; color: var(--hn); }}
    .card .note {{ font-size: 12px; color: var(--muted); margin-top: 3px; }}
    .chart-box {{ position: relative; height: 280px; width: 100%; }}
    .campus-split {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin-top: 8px; }}
    .campus-panel {{ border: 1px solid var(--border); border-radius: 10px; overflow: hidden; background: #FFFFFF; }}
    .campus-hdr {{ padding: 10px 14px; font-size: 13px; font-weight: 800; color: #FFFFFF; display: flex; justify-content: space-between; align-items: center; }}
    .campus-hdr.hn {{ background: var(--hn); }}
    .campus-hdr.hcm {{ background: var(--hcm); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
    th {{ background: #F8FAFC; color: var(--muted); font-size: 11px; text-transform: uppercase; font-weight: 700; padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
    td {{ padding: 9px 10px; border-bottom: 1px solid #F1F5F9; vertical-align: middle; line-height: 1.45; }}
    tr.tot-row td {{ background: #F8FAFC; font-weight: 700; border-top: 1px solid var(--border-strong); border-bottom: none; }}
    .r {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .txt-alert {{ color: var(--hcm); font-weight: 700; }}
    .summary-box {{ background: #FFFFFF; border: 1px solid var(--border); border-left: 3px solid var(--hcm); border-radius: 10px; padding: 16px 20px; }}
    .summary-box h4 {{ margin: 0 0 10px; font-size: 13.5px; font-weight: 800; color: var(--hn); text-transform: uppercase; letter-spacing: 0.3px; }}
    .summary-list {{ margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.75; color: var(--text); }}
    .summary-list li {{ margin-bottom: 8px; }}
    @media (max-width: 1024px) {{ .kpi-grid-4 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .campus-split {{ grid-template-columns: 1fr; }} }}
    @media (max-width: 720px) {{ .kpi-grid-4, .grid-2 {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1>BÁO CÁO TUẦN HỆ ĐẠI HỌC PTIT</h1>
      <div class="hdr-sub" id="hdrMeta">Tổng quan sĩ số, duy trì và chất lượng đào tạo theo từng khóa gốc</div>
    </div>
    <div class="badge-date" id="liveBadge">Cập nhật định kỳ</div>
  </div>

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

  <div class="kpi-grid-4" id="kpiGrid"></div>

  <div class="grid-2">
    <div class="card" style="margin-bottom:0;">
      <div class="card-head">
        <div>
          <h3 id="ch1Title">1. Tỷ lệ duy trì sĩ số từng khóa</h3>
          <div class="note" id="ch1Note">Đối chiếu cơ sở Hà Nội và TP.HCM cùng mức chung từng khóa</div>
        </div>
      </div>
      <div class="chart-box"><canvas id="ch1"></canvas></div>
    </div>
    <div class="card" style="margin-bottom:0;">
      <div class="card-head">
        <div>
          <h3 id="ch2Title">2. Chất lượng học tập từng khóa</h3>
          <div class="note" id="ch2Note">Đối chiếu cơ sở Hà Nội và TP.HCM cùng mức chung từng khóa</div>
        </div>
        <div class="seg seg-sm" id="segMetric">
          <button class="active" data-m="pass">Đạt môn lũy kế</button>
          <button data-m="kg">Học lực Khá – Giỏi</button>
        </div>
      </div>
      <div class="chart-box"><canvas id="ch2"></canvas></div>
    </div>
  </div>

  <div class="card" style="margin-top:16px;">
    <div class="card-head">
      <div>
        <h3 id="tblTitle">3. Chi tiết theo từng Cơ sở</h3>
        <div class="note" id="tblNote">Tách riêng Cụm Hà Nội và Cụm TP.HCM theo thứ tự khóa KS26 đến KS23</div>
      </div>
    </div>
    <div class="campus-split" id="campusTables"></div>
  </div>

  <div class="summary-box">
    <h4 id="sumTitle">3 Điểm trọng tâm cần lưu ý</h4>
    <ul class="summary-list" id="sumList"></ul>
  </div>
</div>

<script>
Chart.register(ChartDataLabels);
const DATA = {payload_js};
let activeCoh = 'ALL';
let activeMetric = 'pass';
let ch1 = null, ch2 = null;

const COL_HN = '#1E293B';
const COL_HCM = '#B91C1C';
const COL_LINE = '#64748B';

function mRow(label, value, alert) {{
  const cls = alert ? ' class="txt-alert"' : '';
  return `<div class="m-row"><span>${{label}}</span><b${{cls}}>${{value}}</b></div>`;
}}

function renderHeader() {{
  document.getElementById('liveBadge').textContent = `${{DATA.weekCode}} · Chốt ${{DATA.snapshotDate}}`;
  document.getElementById('hdrMeta').innerHTML =
    `Hệ Đại học PTIT — So sánh cơ sở Hà Nội và TP.HCM · Cập nhật lúc <b>${{DATA.generatedAt}}</b>`;
}}

function renderKpis() {{
  if (activeCoh === 'ALL') {{
    const sAll = DATA.summary.ALL, sHN = DATA.summary.HN, sHCM = DATA.summary.HCM;
    document.getElementById('kpiGrid').innerHTML = `
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Quy mô Hệ PTIT</div></div>
        <div class="kpi-val">${{sAll.ret.active.toLocaleString('vi-VN')}}</div>
        <div class="kpi-sub">Sinh viên đang theo học</div>
        <div class="c-lines">
          ${{mRow('Tổng đã nhập học', `${{sAll.ret.total.toLocaleString('vi-VN')}} SV`)}}
          ${{mRow('Tỷ lệ duy trì chung', `${{sAll.ret.retentionPct}}%`)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Cơ sở Hà Nội</div></div>
        <div class="kpi-val">${{sHN.ret.retentionPct}}%</div>
        <div class="kpi-sub">${{sHN.ret.active}} / ${{sHN.ret.total}} SV đang học</div>
        <div class="c-lines">
          ${{mRow('Đạt môn lũy kế', `${{sHN.acad.passPct}}%`)}}
          ${{mRow('Học lực Khá – Giỏi', `${{sHN.tiers.khaGioiPct}}%`)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Cơ sở TP.HCM</div></div>
        <div class="kpi-val accent">${{sHCM.ret.retentionPct}}%</div>
        <div class="kpi-sub">${{sHCM.ret.active}} / ${{sHCM.ret.total}} SV đang học</div>
        <div class="c-lines">
          ${{mRow('Đạt môn lũy kế', `${{sHCM.acad.passPct}}%`)}}
          ${{mRow('Học lực Khá – Giỏi', `${{sHCM.tiers.khaGioiPct}}%`, sHCM.tiers.khaGioiPct < sHN.tiers.khaGioiPct - 5)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Bảo lưu và Thôi học</div></div>
        <div class="kpi-val accent">${{sAll.ret.th}}</div>
        <div class="kpi-sub">Sinh viên đã thôi học</div>
        <div class="c-lines">
          ${{mRow('Đang bảo lưu', `${{sAll.ret.bl}} SV — ${{sAll.ret.reservePct}}%`)}}
          ${{mRow('Tỷ lệ thôi học', `${{sAll.ret.dropoutPct}}%`, true)}}
        </div>
      </div>
    `;
  }} else {{
    const c = DATA.cohorts[activeCoh];
    const r = c.ret.ALL, rHN = c.ret.HN, rHCM = c.ret.HCM;
    const a = c.acad.ALL, t = c.tiers.ALL;
    document.getElementById('kpiGrid').innerHTML = `
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Duy trì sĩ số ${{activeCoh}}</div></div>
        <div class="kpi-val">${{r.retentionPct}}%</div>
        <div class="kpi-sub">${{r.active}} / ${{r.total}} SV đang học</div>
        <div class="c-lines">
          ${{mRow('Hà Nội', `${{rHN.retentionPct}}% — ${{rHN.active}}/${{rHN.total}}`)}}
          ${{mRow('TP.HCM', `${{rHCM.retentionPct}}% — ${{rHCM.active}}/${{rHCM.total}}`, rHCM.retentionPct < rHN.retentionPct - 5)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Bảo lưu và Thôi học</div></div>
        <div class="kpi-val accent">${{r.dropoutPct}}%</div>
        <div class="kpi-sub">${{r.th}} SV đã thôi học</div>
        <div class="c-lines">
          ${{mRow('Đang bảo lưu', `${{r.bl}} SV — ${{r.reservePct}}%`)}}
          ${{mRow('Thôi học HN / HCM', `${{rHN.th}} / ${{rHCM.th}} SV`)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Đạt môn lũy kế</div></div>
        <div class="kpi-val">${{a ? a.passPct + '%' : '—'}}</div>
        <div class="kpi-sub">Các học phần đã chốt điểm</div>
        <div class="c-lines">
          ${{a ? mRow('Hà Nội / TP.HCM', `${{c.acad.HN.passPct}}% / ${{c.acad.HCM.passPct}}%`) : mRow('Giai đoạn', 'Năm cuối')}}
          ${{a ? mRow('Nợ từ 3 môn trở lên', `${{a.d3p}} SV — ${{a.d3pPct}}%`, a.d3pPct >= 30) : ''}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Học lực Khá – Giỏi</div></div>
        <div class="kpi-val">${{t ? t.khaGioiPct + '%' : '—'}}</div>
        <div class="kpi-sub">Từ điểm thi và đồ án thực tế</div>
        <div class="c-lines">
          ${{t ? mRow('Hà Nội', `${{c.tiers.HN.khaGioiPct}}%`) : mRow('Giai đoạn', 'Hoàn tất tốt nghiệp')}}
          ${{t ? mRow('TP.HCM', `${{c.tiers.HCM.khaGioiPct}}%`, c.tiers.HCM.khaGioiPct < c.tiers.HN.khaGioiPct - 8) : ''}}
        </div>
      </div>
    `;
  }}
}}

function makeUnifiedBarChart(canvasId, labels, hnData, hcmData, allData, yMax) {{
  const datasets = [
    {{ type: 'bar', label: 'Hà Nội', data: hnData, backgroundColor: COL_HN, borderRadius: 5, maxBarThickness: 32, order: 2 }},
    {{ type: 'bar', label: 'TP.HCM', data: hcmData, backgroundColor: COL_HCM, borderRadius: 5, maxBarThickness: 32, order: 2 }},
  ];
  if (allData) {{
    datasets.push({{
      type: 'line', label: 'Mức chung', data: allData,
      borderColor: COL_LINE, borderWidth: 2, borderDash: [5, 4],
      pointRadius: 3.5, pointBackgroundColor: '#FFFFFF', pointBorderColor: COL_LINE,
      order: 1, datalabels: {{ display: false }}
    }});
  }}
  return new Chart(document.getElementById(canvasId), {{
    type: 'bar',
    data: {{ labels, datasets }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      layout: {{ padding: {{ top: 24 }} }},
      plugins: {{
        legend: {{ position: 'top', align: 'start', labels: {{ usePointStyle: true, boxWidth: 8, padding: 14, font: {{ size: 11.5, weight: '600' }} }} }},
        datalabels: {{ anchor: 'end', align: 'top', offset: 2, color: '#334155', font: {{ size: 10.5, weight: '700' }}, formatter: v => v.toFixed(1) + '%' }}
      }},
      scales: {{
        y: {{ beginAtZero: true, max: yMax, ticks: {{ callback: v => v + '%', stepSize: 20, color: '#64748B' }}, grid: {{ color: '#F1F5F9' }} }},
        x: {{ grid: {{ display: false }}, ticks: {{ color: '#334155', font: {{ weight: '600' }} }} }}
      }}
    }}
  }});
}}

function renderCharts() {{
  if (ch1) ch1.destroy();
  if (ch2) ch2.destroy();

  if (activeCoh === 'ALL') {{
    document.getElementById('segMetric').style.display = 'inline-flex';
    const cAll = ['KS26', 'KS25', 'KS24', 'KS23'];
    document.getElementById('ch1Title').textContent = '1. Tỷ lệ duy trì sĩ số từng khóa';
    document.getElementById('ch1Note').textContent = 'Đối chiếu Hà Nội và TP.HCM theo thứ tự khóa KS26 đến KS23';
    ch1 = makeUnifiedBarChart(
      'ch1', cAll,
      cAll.map(c => DATA.cohorts[c].ret.HN.retentionPct),
      cAll.map(c => DATA.cohorts[c].ret.HCM.retentionPct),
      cAll.map(c => DATA.cohorts[c].ret.ALL.retentionPct),
      110
    );

    const cAcad = ['KS26', 'KS25', 'KS24'];
    if (activeMetric === 'pass') {{
      document.getElementById('ch2Title').textContent = '2. Tỷ lệ đạt môn lũy kế từng khóa';
      document.getElementById('ch2Note').textContent = 'Tính trên các học phần đã chốt điểm chính thức';
      ch2 = makeUnifiedBarChart(
        'ch2', cAcad,
        cAcad.map(c => DATA.cohorts[c].acad.HN.passPct),
        cAcad.map(c => DATA.cohorts[c].acad.HCM.passPct),
        cAcad.map(c => DATA.cohorts[c].acad.ALL.passPct),
        110
      );
    }} else {{
      document.getElementById('ch2Title').textContent = '2. Tỷ lệ học lực Khá – Giỏi từng khóa';
      document.getElementById('ch2Note').textContent = 'Tổng hợp từ điểm thi và đồ án các học phần đã hoàn thành';
      ch2 = makeUnifiedBarChart(
        'ch2', cAcad,
        cAcad.map(c => DATA.cohorts[c].tiers.HN.khaGioiPct),
        cAcad.map(c => DATA.cohorts[c].tiers.HCM.khaGioiPct),
        cAcad.map(c => DATA.cohorts[c].tiers.ALL.khaGioiPct),
        80
      );
    }}
  }} else {{
    const c = DATA.cohorts[activeCoh];
    document.getElementById('segMetric').style.display = 'none';
    document.getElementById('ch1Title').textContent = `1. So sánh chỉ số Khóa ${{activeCoh}}`;
    document.getElementById('ch1Note').textContent = `Đối chiếu Hà Nội và TP.HCM trên mức chung Khóa ${{activeCoh}}`;
    const lbl1 = ['Duy trì sĩ số'];
    const hn1 = [c.ret.HN.retentionPct], hcm1 = [c.ret.HCM.retentionPct], all1 = [c.ret.ALL.retentionPct];
    if (c.acad.ALL) {{
      lbl1.push('Đạt môn lũy kế');
      hn1.push(c.acad.HN.passPct); hcm1.push(c.acad.HCM.passPct); all1.push(c.acad.ALL.passPct);
    }}
    if (c.tiers.ALL) {{
      lbl1.push('Học lực Khá – Giỏi');
      hn1.push(c.tiers.HN.khaGioiPct); hcm1.push(c.tiers.HCM.khaGioiPct); all1.push(c.tiers.ALL.khaGioiPct);
    }}
    ch1 = makeUnifiedBarChart('ch1', lbl1, hn1, hcm1, all1, 110);

    if (c.tiers.ALL) {{
      document.getElementById('ch2Title').textContent = `2. Phân bố học lực Khóa ${{activeCoh}}`;
      document.getElementById('ch2Note').textContent = 'Đối chiếu tỷ trọng 4 mức học lực giữa hai cơ sở';
      ch2 = makeUnifiedBarChart(
        'ch2', ['Giỏi', 'Khá', 'Trung bình', 'Yếu'],
        [c.tiers.HN.gioiPct, c.tiers.HN.khaPct, c.tiers.HN.tbPct, c.tiers.HN.yeuPct],
        [c.tiers.HCM.gioiPct, c.tiers.HCM.khaPct, c.tiers.HCM.tbPct, c.tiers.HCM.yeuPct],
        null, 80
      );
    }} else {{
      document.getElementById('ch2Title').textContent = `2. Tỷ trọng trạng thái Khóa ${{activeCoh}}`;
      document.getElementById('ch2Note').textContent = 'Tỷ trọng sinh viên theo từng trạng thái học vụ';
      ch2 = makeUnifiedBarChart(
        'ch2', ['Đang học', 'Bảo lưu', 'Thôi học'],
        [c.ret.HN.retentionPct, c.ret.HN.reservePct, c.ret.HN.dropoutPct],
        [c.ret.HCM.retentionPct, c.ret.HCM.reservePct, c.ret.HCM.dropoutPct],
        null, 100
      );
    }}
  }}
}}

function buildCampusPanel(campusKey, title, hdrClass) {{
  const rows = [];
  if (activeCoh === 'ALL') {{
    for (const co of ['KS26', 'KS25', 'KS24', 'KS23']) {{
      const c = DATA.cohorts[co];
      const r = c.ret[campusKey], a = c.acad[campusKey], t = c.tiers[campusKey];
      const retCls = r.retentionPct < 75 ? ' txt-alert' : '';
      const kgCls = (t && campusKey === 'HCM' && c.tiers.HN && t.khaGioiPct < c.tiers.HN.khaGioiPct - 8) ? ' txt-alert' : '';
      rows.push(`
        <tr>
          <td><b>${{co}}</b></td>
          <td class="r">${{r.active}} / ${{r.total}}</td>
          <td class="r${{retCls}}"><b>${{r.retentionPct}}%</b></td>
          <td class="r">${{r.bl}} / ${{r.th}}</td>
          <td class="r">${{a ? a.passPct + '%' : '—'}}</td>
          <td class="r${{kgCls}}">${{t ? t.khaGioiPct + '%' : '—'}}</td>
        </tr>
      `);
    }}
    const s = DATA.summary[campusKey];
    rows.push(`
      <tr class="tot-row">
        <td>Tổng ${{title}}</td>
        <td class="r">${{s.ret.active}} / ${{s.ret.total}}</td>
        <td class="r">${{s.ret.retentionPct}}%</td>
        <td class="r">${{s.ret.bl}} / ${{s.ret.th}}</td>
        <td class="r">${{s.acad.passPct}}%</td>
        <td class="r">${{s.tiers.khaGioiPct}}%</td>
      </tr>
    `);
  }} else {{
    const c = DATA.cohorts[activeCoh];
    for (const maj of ['CNTT', 'QTKD']) {{
      const key = `${{maj}}_${{campusKey}}`;
      const r = c.ret[key];
      if (!r || r.total === 0) continue;
      const a = c.acad[key], t = c.tiers[key];
      rows.push(`
        <tr>
          <td><b>Ngành ${{maj}}</b></td>
          <td class="r">${{r.active}} / ${{r.total}}</td>
          <td class="r"><b>${{r.retentionPct}}%</b></td>
          <td class="r">${{r.bl}} / ${{r.th}}</td>
          <td class="r">${{a ? a.passPct + '%' : '—'}}</td>
          <td class="r">${{t ? t.khaGioiPct + '%' : '—'}}</td>
        </tr>
      `);
    }}
    const rt = c.ret[campusKey], at = c.acad[campusKey], tt = c.tiers[campusKey];
    rows.push(`
      <tr class="tot-row">
        <td>Tổng ${{activeCoh}} ${{title}}</td>
        <td class="r">${{rt.active}} / ${{rt.total}}</td>
        <td class="r">${{rt.retentionPct}}%</td>
        <td class="r">${{rt.bl}} / ${{rt.th}}</td>
        <td class="r">${{at ? at.passPct + '%' : '—'}}</td>
        <td class="r">${{tt ? tt.khaGioiPct + '%' : '—'}}</td>
      </tr>
    `);
  }}
  const col1 = activeCoh === 'ALL' ? 'Khóa' : 'Ngành';
  return `
    <div class="campus-panel">
      <div class="campus-hdr ${{hdrClass}}">
        <span>Cơ sở ${{title}}</span>
        <span style="font-weight:500;font-size:11.5px;opacity:0.9;">${{activeCoh === 'ALL' ? 'KS26 → KS23' : activeCoh}}</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>${{col1}}</th>
            <th class="r">Đang học / Nhập</th>
            <th class="r">Duy trì</th>
            <th class="r">BL / TH</th>
            <th class="r">Đạt môn</th>
            <th class="r">Khá – Giỏi</th>
          </tr>
        </thead>
        <tbody>${{rows.join('')}}</tbody>
      </table>
    </div>
  `;
}}

function renderTablesAndSummary() {{
  document.getElementById('tblTitle').textContent =
    activeCoh === 'ALL' ? '3. Chi tiết theo từng Cơ sở' : `3. Chi tiết Khóa ${{activeCoh}} theo Cơ sở và Ngành`;
  document.getElementById('tblNote').textContent =
    activeCoh === 'ALL'
      ? 'Tách riêng Cụm Hà Nội và Cụm TP.HCM theo thứ tự khóa KS26 đến KS23'
      : 'Tách riêng Cụm Hà Nội và Cụm TP.HCM theo hai ngành CNTT và QTKD';

  document.getElementById('campusTables').innerHTML =
    buildCampusPanel('HN', 'Hà Nội', 'hn') + buildCampusPanel('HCM', 'TP.HCM', 'hcm');

  const k26 = DATA.cohorts.KS26, k25 = DATA.cohorts.KS25, k24 = DATA.cohorts.KS24;
  if (activeCoh === 'ALL') {{
    document.getElementById('sumTitle').textContent = '3 Điểm trọng tâm cần lưu ý';
    document.getElementById('sumList').innerHTML = `
      <li><b>Khóa KS26 duy trì và học tập rất tốt:</b><br/>Tỷ lệ duy trì đạt <b>${{k26.ret.ALL.retentionPct}}%</b>, đạt môn lũy kế đạt <b>${{k26.acad.ALL.passPct}}%</b> và cân bằng ở cả hai cơ sở.</li>
      <li><b>Chênh lệch chất lượng TP.HCM tập trung tại Khóa KS25:</b><br/>Học lực Khá – Giỏi của KS25 TP.HCM đạt <b>${{k25.tiers.HCM.khaGioiPct}}%</b>, thấp hơn Hà Nội ở mức <b>${{k25.tiers.HN.khaGioiPct}}%</b>.<br/>Cần tăng cường phụ đạo chuyên môn cho khối lập trình của KS25 TP.HCM.</li>
      <li><b>Khóa KS24 cần phương án cho nhóm nợ môn:</b><br/>Hiện có <b>${{k24.acad.ALL.d3p}} SV</b> nợ từ 3 môn trở lên, gồm <b>${{k24.acad.HN.d3p}} SV</b> tại Hà Nội và <b>${{k24.acad.HCM.d3p}} SV</b> tại TP.HCM, cần sớm chốt kế hoạch học lại và thi lại.</li>
    `;
  }} else {{
    const c = DATA.cohorts[activeCoh];
    document.getElementById('sumTitle').textContent = `Nhận định Khóa ${{activeCoh}}`;
    document.getElementById('sumList').innerHTML = `
      <li><b>Tỷ lệ duy trì sĩ số:</b><br/>Toàn khóa đạt <b>${{c.ret.ALL.retentionPct}}%</b> — Hà Nội <b>${{c.ret.HN.retentionPct}}%</b> và TP.HCM <b>${{c.ret.HCM.retentionPct}}%</b>.</li>
      ${{c.acad.ALL ? `<li><b>Kết quả đạt môn:</b><br/>Đạt môn lũy kế <b>${{c.acad.ALL.passPct}}%</b>; hiện có <b>${{c.acad.ALL.d3p}} SV</b> nợ từ 3 môn trở lên.</li>` : ''}}
      ${{c.tiers.ALL ? `<li><b>Chất lượng học lực Khá – Giỏi:</b><br/>Hà Nội đạt <b>${{c.tiers.HN.khaGioiPct}}%</b> và TP.HCM đạt <b>${{c.tiers.HCM.khaGioiPct}}%</b>.</li>` : ''}}
    `;
  }}
}}

function selectCohort(co) {{
  activeCoh = co;
  document.querySelectorAll('#segCohort button').forEach(b => b.classList.toggle('active', b.getAttribute('data-coh') === co));
  renderKpis();
  renderCharts();
  renderTablesAndSummary();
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
    """Gửi thẻ Báo cáo Tuần Hệ PTIT đồng bộ 2 màu (Hà Nội #1E293B · TP.HCM #B91C1C) và 2 biểu đồ cùng form."""
    _load_dotenv()
    webhook = os.getenv("LARK_WEBHOOK_URL", "").strip()
    if not webhook:
        raise RuntimeError("Thiếu LARK_WEBHOOK_URL trong .env")

    s_all = data["summary"]["ALL"]["ret"]
    s_hn = data["summary"]["HN"]["ret"]
    s_hcm = data["summary"]["HCM"]["ret"]
    k26, k25, k24 = data["cohorts"]["KS26"], data["cohorts"]["KS25"], data["cohorts"]["KS24"]

    ret_vals = []
    for co in ("KS26", "KS25", "KS24", "KS23"):
        ret_vals.append({"cohort": co, "campus": "Hà Nội", "val": data["cohorts"][co]["ret"]["HN"]["retentionPct"]})
        ret_vals.append({"cohort": co, "campus": "TP.HCM", "val": data["cohorts"][co]["ret"]["HCM"]["retentionPct"]})

    kg_vals = []
    for co in ("KS26", "KS25", "KS24"):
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
                "template": "wathet",
                "title": {"tag": "plain_text", "content": f"📊 BÁO CÁO TUẦN HỆ ĐẠI HỌC PTIT — {data['weekCode']}"},
                "subtitle": {"tag": "plain_text", "content": f"Chốt số liệu {data['snapshotDate']} · So sánh cơ sở Hà Nội và TP.HCM"},
            },
            "body": {
                "elements": [
                    {
                        "tag": "column_set",
                        "flex_mode": "bisect",
                        "background_style": "grey",
                        "horizontal_spacing": "default",
                        "columns": [
                            kpi_col("QUY MÔ PTIT", f"{s_all['active']:,} SV", [f"Nhập học: {s_all['total']:,} SV", f"Duy trì: {s_all['retentionPct']}%"]),
                            kpi_col("CƠ SỞ HÀ NỘI", f"{s_hn['retentionPct']}%", [f"Đang học: {s_hn['active']}/{s_hn['total']}", f"Khá-Giỏi: {data['summary']['HN']['tiers']['khaGioiPct']}%"]),
                            kpi_col("CƠ SỞ TP.HCM", f"{s_hcm['retentionPct']}%", [f"Đang học: {s_hcm['active']}/{s_hcm['total']}", f"Khá-Giỏi: {data['summary']['HCM']['tiers']['khaGioiPct']}%"]),
                            kpi_col("BẢO LƯU & THÔI HỌC", f"{s_all['th']} SV", [f"Thôi học: {s_all['dropoutPct']}%", f"Bảo lưu: {s_all['bl']} SV"]),
                        ],
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "bar",
                            "title": {"text": "1. Tỷ lệ duy trì sĩ số từng khóa: Hà Nội và TP.HCM"},
                            "data": {"values": ret_vals},
                            "xField": ["cohort", "campus"],
                            "yField": "val",
                            "seriesField": "campus",
                            "color": ["#1E293B", "#B91C1C"],
                            "legends": {"visible": True, "orient": "top"},
                            "label": {"visible": True},
                        },
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "bar",
                            "title": {"text": "2. Tỷ lệ học lực Khá – Giỏi từng khóa: Hà Nội và TP.HCM"},
                            "data": {"values": kg_vals},
                            "xField": ["cohort", "campus"],
                            "yField": "val",
                            "seriesField": "campus",
                            "color": ["#1E293B", "#B91C1C"],
                            "legends": {"visible": True, "orient": "top"},
                            "label": {"visible": True},
                        },
                    },
                    {
                        "tag": "markdown",
                        "content": (
                            "**3 ĐIỂM TRỌNG TÂM CẦN LƯU Ý**\n\n"
                            f"**1. Khóa KS26**\n"
                            f"• Duy trì sĩ số đạt **{k26['ret']['ALL']['retentionPct']}%**, đạt môn lũy kế **{k26['acad']['ALL']['passPct']}%** và ổn định ở cả hai cơ sở.\n\n"
                            f"**2. Khóa KS25**\n"
                            f"• Học lực Khá – Giỏi tại TP.HCM đạt **{k25['tiers']['HCM']['khaGioiPct']}%**, thấp hơn Hà Nội ở mức **{k25['tiers']['HN']['khaGioiPct']}%**.\n"
                            f"• Cần tập trung phụ đạo chuyên môn cho khối lập trình của KS25 TP.HCM.\n\n"
                            f"**3. Khóa KS24**\n"
                            f"• Hiện có **{k24['acad']['ALL']['d3p']} SV** nợ từ 3 môn trở lên — Hà Nội **{k24['acad']['HN']['d3p']} SV**, TP.HCM **{k24['acad']['HCM']['d3p']} SV**.\n"
                            f"• Cần sớm chốt phương án học lại và thi lại để đảm bảo tiến độ tốt nghiệp.\n\n"
                            "🔗 [Mở báo cáo chi tiết Hệ Đại học PTIT](https://yukimarin.github.io/AI-Agent-Phantich/bi/06_Bao_Cao_Dieu_Hanh_PTIT_Executive.html)"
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
