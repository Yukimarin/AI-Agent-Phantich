"""DỰ ÁN CON 1 — RIKKEI EDUCATION BI SUITE (Chart-First Executive Visual Dashboards + Near-Realtime).

Xuất toàn bộ bộ giao diện sạch trình BGĐ tại `projects/01_rikkei_bi/dist/`:
  - `live_data.json`: Dữ liệu sạch tổng hợp (~30KB), tự làm mới mỗi 30 phút qua GitHub Actions.
  - `01_He_Dai_Han_PTIT.html`: Visual Cockpit 4 cụm biểu đồ (Phễu KS23–KS26 · 4 nhóm nguyên nhân · Radar T-4/T-2/T-1 · Đủ ĐK vs Dự báo cố định).
  - `02_He_Ngan_Han.html`: Visual Cockpit 4 cụm biểu đồ (Xếp hạng rơi rụng · Ma trận bong bóng 4 góc · Đèn giao thông 26 lớp · 4 nhóm nguyên nhân).
  - `index.html` & `00_Cong_Bao_Cao_QLDT.html`: Trang Toàn cảnh (có biểu đồ Tháng/Năm + badge Live).
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pmo.config import ROOT
from pmo.contracts.build_contracts import build_contracts
from pmo.overview_builder import build_overview_portal

PROCESSED = ROOT / "data" / "processed"
CONTRACTS = ROOT / "data" / "contracts"
DIST_DIR = ROOT / "output" / "01_rikkei_bi"
LEGACY_HTML_DIR = ROOT / "output" / "01_rikkei_bi"


def _load(path: Path, default: Any) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def build_live_data_payload() -> dict[str, Any]:
    """Gom 100% dữ liệu sạch từ cache chuẩn (LMS FE + Master + Risk Forecast) thành 1 file JSON gọn."""
    build_contracts()
    master = _load(PROCESSED / "rikkei_master_roster.json", {})
    risk = _load(PROCESSED / "ptit_risk_forecast.json", {})
    st = _load(PROCESSED / "shortterm_lms_snapshot.json", {})
    bi_hist = _load(CONTRACTS / "bi_monthly_history.json", {"monthly": [], "yearly": []})

    now_hm = datetime.now().strftime("%H:%M")
    now_full = datetime.now().strftime("%d/%m/%Y %H:%M")

    # --- 1. PTIT COHORT RETENTION & CHURN (K23 - K26) ---
    ptit_cohorts_raw = master.get("ptitCohorts") or {}
    ptit_cohorts: list[dict[str, Any]] = []
    for k in ("K23", "K24", "K25", "K26"):
        c = ptit_cohorts_raw.get(k) or {}
        dh = int(c.get("DANG_HOC", 0))
        bl = int(c.get("BAO_LUU", 0))
        bh = int(c.get("BO_HOC", 0))
        ck = int(c.get("CHUA_DU_DK", 0))
        dc = int(c.get("DINH_CHI", 0))
        kh = int(c.get("CHUA_CAP_NHAT", 0))
        tot = max(dh + bl + bh + ck + dc + kh, 1)
        ptit_cohorts.append(
            {
                "cohort": k,
                "total": dh + bl + bh + ck + dc + kh,
                "active": dh,
                "reserve": bl,
                "dropout": bh,
                "transfer": ck,
                "suspended": dc,
                "activePct": round(dh / tot * 100, 1),
                "reservePct": round(bl / tot * 100, 1),
                "dropoutPct": round(bh / tot * 100, 1),
                "transferPct": round((ck + dc) / tot * 100, 1),
            }
        )

    ptit_gc = (master.get("groupCounts") or {}).get("ptit") or {}
    ptit_raw_st = (master.get("rawStatusCounts") or {}).get("ptit") or {}
    ptit_total = int(master.get("ptitTotal") or 0)
    ptit_active = int(ptit_gc.get("DANG_HOC", 0))
    ptit_reserve = int(ptit_gc.get("BAO_LUU", 0))
    ptit_dropout = int(ptit_gc.get("BO_HOC", 0))
    ptit_transfer = int(ptit_gc.get("CHUA_DU_DK", 0))
    ptit_suspended = int(ptit_gc.get("DINH_CHI", 0))
    ptit_reactivated = int(ptit_raw_st.get("Bảo lưu quay lại học", 0))
    ptit_churn_total = ptit_reserve + ptit_dropout + ptit_transfer + ptit_suspended

    # 4 nhóm nguyên nhân rơi rụng PTIT (suy luận minh bạch từ Master + LMS + Khảo sát)
    ptit_causes = [
        {"label": "Học thuật / Chuyển khóa học lại", "count": ptit_transfer, "controllable": True, "color": "#DC2626"},
        {"label": "Kỷ luật & Thiếu kèm sát (Bảo lưu)", "count": ptit_reserve, "controllable": True, "color": "#D97706"},
        {"label": "Tài chính / Đình chỉ học", "count": ptit_suspended, "controllable": True, "color": "#7C3AED"},
        {"label": "Bỏ học / Lệch đầu vào & Cá nhân", "count": ptit_dropout, "controllable": False, "color": "#64748B"},
    ]
    controllable_ptit = ptit_transfer + ptit_reserve + ptit_suspended
    controllable_ptit_pct = round(controllable_ptit / max(ptit_churn_total, 1) * 100, 1)

    rs = risk.get("summary") or {}
    cfs = risk.get("classForecasts") or []
    red_students = [
        {
            "code": s.get("code", ""),
            "name": s.get("fullName", ""),
            "className": s.get("className", ""),
            "cohort": s.get("cohort", ""),
            "courseCode": s.get("courseCode", ""),
            "absRate": s.get("absRate", 0),
            "hwMiss": s.get("hwMissingRate", 0),
            "reason": s.get("reason", ""),
        }
        for s in (risk.get("students") or [])
        if s.get("tier") == "RED"
    ]

    # --- 2. SHORT-TERM PRODUCT FAMILIES & LIVE CLASSES ---
    st_gc = (master.get("groupCounts") or {}).get("shortterm") or {}
    st_total = int(master.get("shorttermTotal") or 0)
    st_active = int(st_gc.get("DANG_HOC", 0))
    st_grad = int(st_gc.get("TOT_NGHIEP", 0))
    st_reserve = int(st_gc.get("BAO_LUU", 0))
    st_dropout = int(st_gc.get("BO_HOC", 0))
    st_not_elig = int(st_gc.get("CHUA_DU_DK", 0))
    st_susp = int(st_gc.get("DINH_CHI", 0))

    families_out: list[dict[str, Any]] = []
    for f in master.get("shorttermFamilies") or []:
        fc = f.get("counts") or {}
        ftot = max(int(f.get("total", 0)), 1)
        f_dh = int(fc.get("DANG_HOC", 0))
        f_tn = int(fc.get("TOT_NGHIEP", 0))
        f_bl = int(fc.get("BAO_LUU", 0))
        f_bh = int(fc.get("BO_HOC", 0))
        f_cd = int(fc.get("CHUA_DU_DK", 0))
        f_dc = int(fc.get("DINH_CHI", 0))
        keep_pct = round((f_dh + f_tn) / ftot * 100, 1)
        churn_pct = round((f_bl + f_bh + f_dc) / ftot * 100, 1)
        short_name = f["family"].split("(")[0].strip()
        families_out.append(
            {
                "name": short_name,
                "fullName": f["family"],
                "total": int(f.get("total", 0)),
                "active": f_dh,
                "graduated": f_tn,
                "reserve": f_bl,
                "dropout": f_bh,
                "notEligible": f_cd,
                "keepPct": keep_pct,
                "churnPct": churn_pct,
            }
        )

    def _mpct(v: Any) -> float:
        if isinstance(v, dict):
            return round(float(v.get("percent") or 0), 1)
        return round(float(v or 0), 1)

    st_classes = st.get("classes") or []
    st_badge_counts = {"red": 0, "amber": 0, "green": 0, "new": 0}
    st_class_rows: list[dict[str, Any]] = []
    for cl in st_classes:
        b = str(cl.get("badge") or "")
        cc_v = _mpct(cl.get("cc"))
        bt_v = _mpct(cl.get("bt"))
        el_v = _mpct(cl.get("el"))
        if not cl.get("lmsMatched"):
            st_badge_counts["new"] += 1
            lvl = "new"
        elif "Báo động" in b or cc_v >= 20 or bt_v >= 20:
            st_badge_counts["red"] += 1
            lvl = "red"
        elif "Đôn đốc" in b or "Nhắc" in b or cc_v >= 10:
            st_badge_counts["amber"] += 1
            lvl = "amber"
        else:
            st_badge_counts["green"] += 1
            lvl = "green"
        st_class_rows.append(
            {
                "className": cl.get("className", ""),
                "group": cl.get("programGroup", "Khác"),
                "mentor": cl.get("mentorName", ""),
                "students": int(cl.get("totalStudents") or 0),
                "cc": cc_v,
                "bt": bt_v,
                "el": el_v,
                "level": lvl,
            }
        )

    st_causes = [
        {"label": "Chưa đủ ĐK tốt nghiệp / Bỏ thực tập", "count": st_not_elig, "color": "#D97706"},
        {"label": "Bỏ học giữa khóa (Mất gốc / Nhịp học)", "count": st_dropout, "color": "#DC2626"},
        {"label": "Bảo lưu kéo dài (Thiếu kéo quay lại)", "count": st_reserve, "color": "#2563EB"},
        {"label": "Đình chỉ / Khác", "count": st_susp, "color": "#64748B"},
    ]

    all_gc = (master.get("groupCounts") or {}).get("all") or {}
    enrolled_total = int(master.get("enrolledTotal") or 0)
    all_active = int(all_gc.get("DANG_HOC", 0))
    all_grad = int(all_gc.get("TOT_NGHIEP", 0))
    all_reserve = int(all_gc.get("BAO_LUU", 0))
    all_dropout = int(all_gc.get("BO_HOC", 0))
    all_not_elig = int(all_gc.get("CHUA_DU_DK", 0))
    all_susp = int(all_gc.get("DINH_CHI", 0))

    payload = {
        "updatedAt": now_full,
        "updatedHM": now_hm,
        "snapshotDate": risk.get("snapshotDate") or datetime.now().strftime("%Y-%m-%d"),
        "trend": bi_hist,
        "overview": {
            "enrolledTotal": enrolled_total,
            "activeTotal": all_active,
            "graduatedTotal": all_grad,
            "reserveTotal": all_reserve,
            "dropoutTotal": all_dropout,
            "notEligibleTotal": all_not_elig,
            "suspendedTotal": all_susp,
            "keepPct": round((all_active + all_grad) / max(enrolled_total, 1) * 100, 1),
            "churnPct": round((all_reserve + all_dropout + all_susp) / max(enrolled_total, 1) * 100, 1),
            "statusDonut": [
                {"label": "Đang theo học", "count": all_active, "color": "#15803D"},
                {"label": "Đã tốt nghiệp", "count": all_grad, "color": "#2563EB"},
                {"label": "Chưa đủ ĐK / Chuyển khóa", "count": all_not_elig, "color": "#D97706"},
                {"label": "Bỏ học / Thôi học", "count": all_dropout, "color": "#DC2626"},
                {"label": "Bảo lưu", "count": all_reserve, "color": "#7C3AED"},
                {"label": "Đình chỉ", "count": all_susp, "color": "#64748B"},
            ],
        },
        "ptit": {
            "total": ptit_total,
            "active": ptit_active,
            "reserve": ptit_reserve,
            "dropout": ptit_dropout,
            "transfer": ptit_transfer,
            "suspended": ptit_suspended,
            "reactivated": ptit_reactivated,
            "retentionPct": round(ptit_active / max(ptit_total, 1) * 100, 1),
            "reservePct": round(ptit_reserve / max(ptit_total, 1) * 100, 1),
            "dropoutPct": round(ptit_dropout / max(ptit_total, 1) * 100, 1),
            "controllableChurnPct": controllable_ptit_pct,
            "lmsMismatch": int((master.get("lmsReconcile") or {}).get("lmsActiveMasterInactive") or 0),
            "cohorts": ptit_cohorts,
            "causes": ptit_causes,
            "radar": {
                "totalStudents": int(risk.get("totalStudents") or 0),
                "green": int(rs.get("green") or 0),
                "amber": int(rs.get("amber") or 0),
                "red": int(rs.get("red") or 0),
                "passForecastPct": round(float(rs.get("passForecastPct") or 0), 1),
                "avgEligPct": round(sum(float(c.get("eligPct") or 0) for c in cfs) / max(len(cfs), 1), 1),
            },
            "classes20": [
                {
                    "cohort": c["cohort"],
                    "major": c["major"],
                    "className": c["className"],
                    "courseCode": c["courseCode"],
                    "total": c["total"],
                    "eligPct": round(float(c.get("eligPct") or 0), 1),
                    "passForecastPct": round(float(c.get("passForecastPct") or 0), 1),
                    "red": int(c.get("red") or 0),
                    "amber": int(c.get("amber") or 0),
                }
                for c in cfs
            ],
            "redStudents": red_students,
        },
        "shortterm": {
            "total": st_total,
            "active": st_active,
            "graduated": st_grad,
            "reserve": st_reserve,
            "dropout": st_dropout,
            "notEligible": st_not_elig,
            "keepPct": round((st_active + st_grad) / max(st_total, 1) * 100, 1),
            "churnPct": round((st_reserve + st_dropout + st_susp) / max(st_total, 1) * 100, 1),
            "gradPct": round(st_grad / max(st_total, 1) * 100, 1),
            "families": families_out,
            "causes": st_causes,
            "openClassSummary": st_badge_counts,
            "openClasses": st_class_rows,
        },
    }
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "live_data.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


COMMON_STYLE = """
:root { --bg:#F8FAFC; --card:#FFFFFF; --ink:#0F172A; --muted:#64748B; --line:#E2E8F0; --crimson:#BC2228; --green:#15803D; --amber:#D97706; --blue:#2563EB; }
* { box-sizing:border-box; }
body { margin:0; font-family:'Be Vietnam Pro',sans-serif; background:var(--bg); color:var(--ink); overflow-x:hidden; }
.topbar { background:#FFFFFF; border-bottom:1px solid var(--line); position:sticky; top:0; z-index:40; }
.topbar-inner { max-width:1320px; margin:0 auto; padding:12px 24px; display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }
.brand { display:flex; align-items:center; gap:12px; }
.brand-mark { width:34px; height:34px; border-radius:9px; background:var(--crimson); color:#fff; font-weight:800; display:grid; place-items:center; font-size:14px; }
.brand h1 { margin:0; font-size:17px; font-weight:700; color:var(--ink); }
.brand .sub { font-size:12px; color:var(--muted); }
.nav-right { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.live-pill { display:inline-flex; align-items:center; gap:6px; padding:5px 11px; border-radius:999px; background:#ECFDF5; color:#047857; font-size:12px; font-weight:600; border:1px solid #A7F3D0; }
.live-dot { width:8px; height:8px; border-radius:50%; background:#10B981; animation:pulse 2s infinite; }
@keyframes pulse { 0%,100%{opacity:1;} 50%{opacity:.35;} }
.btn { display:inline-flex; align-items:center; gap:6px; padding:7px 13px; border-radius:8px; font-size:12.5px; font-weight:600; text-decoration:none; border:1px solid var(--line); background:#fff; color:var(--ink); cursor:pointer; }
.btn:hover { border-color:var(--crimson); color:var(--crimson); }
.btn-primary { background:var(--crimson); color:#fff; border-color:var(--crimson); }
.btn-primary:hover { background:#991B1B; color:#fff; }
.wrap { max-width:1320px; margin:0 auto; padding:22px 24px 44px; }
.kpi-5 { display:grid; grid-template-columns:repeat(5,1fr); gap:14px; margin-bottom:20px; }
@media (max-width:1024px) { .kpi-5 { grid-template-columns:repeat(2,1fr); } }
.kpi { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:15px 16px; border-top:3px solid var(--line); }
.kpi .lbl { font-size:11.5px; color:var(--muted); font-weight:600; text-transform:uppercase; letter-spacing:.03em; }
.kpi .val { font-size:26px; font-weight:800; margin:6px 0 3px; letter-spacing:-.02em; }
.kpi .meta { font-size:12px; color:var(--muted); }
.grid-2 { display:grid; grid-template-columns:repeat(2,1fr); gap:18px; margin-bottom:18px; }
@media (max-width:980px) { .grid-2 { grid-template-columns:1fr; } }
.card { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:18px 20px; }
.card-hdr { display:flex; justify-content:space-between; align-items:flex-start; gap:10px; margin-bottom:12px; flex-wrap:wrap; }
.card-title { margin:0; font-size:15.5px; font-weight:700; color:var(--ink); }
.card-sub { margin:3px 0 0; font-size:12.5px; color:var(--muted); }
.chart-box { position:relative; height:300px; width:100%; }
.chart-box-tall { position:relative; height:340px; width:100%; }
.seg { display:inline-flex; gap:4px; background:#F1F5F9; padding:3px; border-radius:8px; }
.seg button { border:0; background:transparent; padding:5px 11px; border-radius:6px; font-size:12px; font-weight:600; color:#475569; cursor:pointer; }
.seg button.active { background:var(--crimson); color:#fff; }
.pill-row { display:flex; gap:8px; flex-wrap:wrap; margin-top:10px; }
.tag { display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:999px; font-size:12px; font-weight:600; background:#F1F5F9; color:#334155; }
.tag-red { background:#FEE2E2; color:#B91C1C; }
.tag-amber { background:#FEF3C7; color:#B45309; }
.tag-green { background:#DCFCE7; color:#15803D; }
.tag-blue { background:#EFF6FF; color:#1D4ED8; }
"""


def build_ptit_visual_cockpit(payload: dict[str, Any]) -> Path:
    data_js = json.dumps(payload, ensure_ascii=False)
    out = DIST_DIR / "01_He_Dai_Han_PTIT.html"
    html_text = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Sức khỏe Hệ Dài hạn PTIT (KS23–KS26) — Rikkei Education BI</title>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
<style>{COMMON_STYLE}</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <div class="brand-mark">PT</div>
      <div>
        <h1>Hệ Dài hạn PTIT — Bảng Điều hành Sức khỏe (KS23–KS26)</h1>
        <div class="sub">Góc nhìn Ban Giám đốc · Phễu giữ chân · Nguyên nhân rơi rụng · Radar cảnh báo sớm</div>
      </div>
    </div>
    <div class="nav-right">
      <span class="live-pill"><span class="live-dot"></span><span id="liveStamp">Live · Cập nhật {payload['updatedHM']}</span></span>
      <button type="button" class="btn" id="btnRefresh">Làm mới</button>
      <a class="btn" href="02_He_Ngan_Han.html">Sang Hệ Ngắn hạn →</a>
      <a class="btn btn-primary" href="index.html">← Toàn cảnh</a>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="kpi-5" id="kpiStrip"></section>

  <section class="grid-2">
    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Phễu Giữ chân &amp; Rơi rụng theo Từng Khóa (KS23 → KS26)</h2>
          <p class="card-sub">Tỷ lệ % Đang học · Bảo lưu · Thôi học · Chuyển khóa / Đình chỉ trên tổng nhập học từng khóa</p>
        </div>
      </div>
      <div class="chart-box"><canvas id="chPtitCohortChurn"></canvas></div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Phân rã Nguyên nhân Rơi rụng &amp; Tỷ lệ Kiểm soát được</h2>
          <p class="card-sub">Tách rõ phần có thể can thiệp cứu nguy (Học thuật · Kỷ luật · Tài chính) vs Bỏ học cá nhân</p>
        </div>
        <span class="tag tag-amber" id="ctrlChurnTag"></span>
      </div>
      <div class="chart-box"><canvas id="chPtitCauses"></canvas></div>
      <div class="pill-row" id="mismatchNote"></div>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Radar Phát hiện Sớm Nguy cơ (T-4 / T-2 / T-1 tuần)</h2>
          <p class="card-sub">Phân tầng 808 SV KS25 &amp; KS26 đang học để can thiệp trước khi phát sinh đơn bảo lưu/thôi học</p>
        </div>
        <button type="button" class="btn" id="btnCsvRed">Xuất CSV SV Tầng Đỏ</button>
      </div>
      <div class="chart-box"><canvas id="chPtitRadar"></canvas></div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Đủ ĐK Dự thi Thực tế vs Mốc Dự báo Cố định (20 Lớp)</h2>
          <p class="card-sub">Nhìn nhanh khoảng đệm an toàn của từng lớp so với mốc dự báo khóa cứng từ đầu môn</p>
        </div>
        <div class="seg" id="segCohort">
          <button type="button" class="active" data-c="ALL">Tất cả</button>
          <button type="button" data-c="KS25">KS25</button>
          <button type="button" data-c="KS26">KS26</button>
        </div>
      </div>
      <div class="chart-box-tall"><canvas id="chPtitEligVsFc"></canvas></div>
    </div>
  </section>
</main>

<script>
window.__BI_DATA__ = {data_js};
let DATA = window.__BI_DATA__;
let charts = {{}};
let curCohort = 'ALL';

function destroyChart(id) {{ if (charts[id]) {{ charts[id].destroy(); delete charts[id]; }} }}

function renderAll() {{
  Chart.defaults.font.family = "'Be Vietnam Pro', sans-serif";
  Chart.defaults.color = '#334155';
  const p = DATA.ptit;
  document.getElementById('liveStamp').textContent = 'Live · Cập nhật ' + DATA.updatedHM;

  document.getElementById('kpiStrip').innerHTML = `
    <div class="kpi" style="border-top-color:#0F172A;"><div class="lbl">Tổng nhập học PTIT</div><div class="val">${{p.total.toLocaleString('vi-VN')}}</div><div class="meta">4 khóa KS23 – KS26</div></div>
    <div class="kpi" style="border-top-color:#15803D;"><div class="lbl">Tỷ lệ Duy trì Thực tế</div><div class="val" style="color:#15803D;">${{p.retentionPct}}%</div><div class="meta">${{p.active.toLocaleString('vi-VN')}} SV đang theo học</div></div>
    <div class="kpi" style="border-top-color:#D97706;"><div class="lbl">Tỷ lệ Bảo lưu</div><div class="val" style="color:#D97706;">${{p.reservePct}}%</div><div class="meta">${{p.reserve}} SV · Quay lại: ${{p.reactivated}} SV</div></div>
    <div class="kpi" style="border-top-color:#BC2228;"><div class="lbl">Tỷ lệ Thôi học</div><div class="val" style="color:#BC2228;">${{p.dropoutPct}}%</div><div class="meta">${{p.dropout}} SV · Chuyển khóa: ${{p.transfer}}</div></div>
    <div class="kpi" style="border-top-color:#2563EB;"><div class="lbl">Đủ ĐK thi vs Dự báo</div><div class="val" style="color:#2563EB;">${{p.radar.avgEligPct}}%</div><div class="meta">Mốc dự báo cố định: <b>${{p.radar.passForecastPct}}%</b></div></div>
  `;

  document.getElementById('ctrlChurnTag').textContent = 'Kiểm soát được: ' + p.controllableChurnPct + '%';
  document.getElementById('mismatchNote').innerHTML = `
    <span class="tag tag-red">Lệch hồ sơ Master vs LMS: ${{p.lmsMismatch}} SV đã ngừng nhưng LMS chưa đóng</span>
    <span class="tag tag-blue">Chuẩn hóa 4 mã nguyên nhân để CVHT gắn thẻ từ kỳ tới</span>
  `;

  destroyChart('cohort');
  charts.cohort = new Chart(document.getElementById('chPtitCohortChurn'), {{
    type: 'bar',
    data: {{
      labels: p.cohorts.map(c => `${{c.cohort}} (${{c.total}} SV)`),
      datasets: [
        {{ label: 'Đang học (%)', data: p.cohorts.map(c => c.activePct), backgroundColor: '#15803D', borderRadius: 4 }},
        {{ label: 'Bảo lưu (%)', data: p.cohorts.map(c => c.reservePct), backgroundColor: '#F59E0B', borderRadius: 4 }},
        {{ label: 'Chuyển khóa / Đình chỉ (%)', data: p.cohorts.map(c => c.transferPct), backgroundColor: '#7C3AED', borderRadius: 4 }},
        {{ label: 'Thôi học (%)', data: p.cohorts.map(c => c.dropoutPct), backgroundColor: '#DC2626', borderRadius: 4 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ x: {{ stacked: true, grid: {{ display: false }} }}, y: {{ stacked: true, max: 100, ticks: {{ callback: v => v + '%' }}, grid: {{ color: '#F1F5F9' }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 11, padding: 12 }} }} }}
    }}
  }});

  destroyChart('causes');
  charts.causes = new Chart(document.getElementById('chPtitCauses'), {{
    type: 'doughnut',
    data: {{
      labels: p.causes.map(c => c.label),
      datasets: [{{ data: p.causes.map(c => c.count), backgroundColor: p.causes.map(c => c.color), borderColor: '#fff', borderWidth: 2 }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, cutout: '56%',
      plugins: {{ legend: {{ position: 'right', labels: {{ boxWidth: 11, padding: 11, font: {{ size: 12 }} }} }} }}
    }}
  }});

  destroyChart('radar');
  charts.radar = new Chart(document.getElementById('chPtitRadar'), {{
    type: 'bar',
    data: {{
      labels: ['Tầng Xanh (An toàn)', 'Tầng Vàng (Cần kèm sớm T-2 tuần)', 'Tầng Đỏ (Nguy cơ cao T-1 tuần)'],
      datasets: [{{
        label: 'Số sinh viên',
        data: [p.radar.green, p.radar.amber, p.radar.red],
        backgroundColor: ['#15803D', '#F59E0B', '#BC2228'],
        borderRadius: 8,
        maxBarThickness: 56
      }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, indexAxis: 'y',
      scales: {{ x: {{ grid: {{ color: '#F1F5F9' }} }}, y: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ display: false }} }}
    }}
  }});

  renderEligChart();
}}

function renderEligChart() {{
  const rows = DATA.ptit.classes20
    .filter(r => curCohort === 'ALL' || r.cohort === curCohort)
    .sort((a, b) => a.passForecastPct - b.passForecastPct);
  destroyChart('elig');
  charts.elig = new Chart(document.getElementById('chPtitEligVsFc'), {{
    type: 'bar',
    data: {{
      labels: rows.map(r => r.className),
      datasets: [
        {{ label: 'Đủ ĐK dự thi thực tế (%)', data: rows.map(r => r.eligPct), backgroundColor: '#2563EB', borderRadius: 4 }},
        {{ label: 'Mốc Dự báo cố định (%)', data: rows.map(r => r.passForecastPct), backgroundColor: '#BC2228', borderRadius: 4 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ min: 0, max: 100, ticks: {{ callback: v => v + '%' }}, grid: {{ color: '#F1F5F9' }} }}, x: {{ grid: {{ display: false }}, ticks: {{ font: {{ size: 10.5 }} }} }} }},
      plugins: {{ legend: {{ position: 'top', align: 'end', labels: {{ boxWidth: 11 }} }} }}
    }}
  }});
}}

document.querySelectorAll('#segCohort button').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('#segCohort button').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    curCohort = btn.dataset.c;
    renderEligChart();
  }});
}});

document.getElementById('btnCsvRed').addEventListener('click', () => {{
  const rows = [['MaSV', 'HoTen', 'Lop', 'Khoa', 'Mon', 'VangCC_%', 'ThieuBT_%', 'LyDo']];
  DATA.ptit.redStudents.forEach(s => rows.push([s.code, s.name, s.className, s.cohort, s.courseCode, s.absRate, s.hwMiss, s.reason]));
  const csv = '\\uFEFF' + rows.map(r => r.map(v => '"' + String(v).replace(/"/g, '""') + '"').join(',')).join('\\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }}));
  a.download = 'Danh_Sach_SV_Nguy_Co_Do_PTIT.csv';
  a.click();
}});

async function refreshLive() {{
  if (location.protocol === 'file:') return;
  try {{
    const r = await fetch('./live_data.json?t=' + Date.now(), {{ cache: 'no-store' }});
    if (r.ok) {{ DATA = await r.json(); renderAll(); }}
  }} catch (e) {{}}
}}
document.getElementById('btnRefresh').addEventListener('click', refreshLive);
renderAll();
setInterval(refreshLive, 300000);
</script>
</body>
</html>"""
    out.write_text(html_text, encoding="utf-8")
    return out


def build_shortterm_visual_cockpit(payload: dict[str, Any]) -> Path:
    data_js = json.dumps(payload, ensure_ascii=False)
    out = DIST_DIR / "02_He_Ngan_Han.html"
    html_text = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Sức khỏe Hệ Ngắn hạn — Rikkei Education BI</title>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
<style>{COMMON_STYLE}</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <div class="brand-mark" style="background:#2563EB;">NH</div>
      <div>
        <h1>Hệ Ngắn hạn — Bảng Điều hành Sức khỏe Sản phẩm &amp; Lớp mở</h1>
        <div class="sub">Góc nhìn Ban Giám đốc · Ma trận khóa học · Rơi rụng theo nhóm sản phẩm · Đèn giao thông lớp mở</div>
      </div>
    </div>
    <div class="nav-right">
      <span class="live-pill"><span class="live-dot"></span><span id="liveStamp">Live · Cập nhật {payload['updatedHM']}</span></span>
      <button type="button" class="btn" id="btnRefresh">Làm mới</button>
      <a class="btn" href="01_He_Dai_Han_PTIT.html">← Sang Hệ PTIT</a>
      <a class="btn btn-primary" href="index.html">← Toàn cảnh</a>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="kpi-5" id="kpiStrip"></section>

  <section class="grid-2">
    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Tỷ lệ Duy trì &amp; Tốt nghiệp vs Rơi rụng theo Nhóm Khóa học</h2>
          <p class="card-sub">So sánh trực diện hiệu quả giữ chân giữa các nhóm sản phẩm đào tạo ngắn hạn</p>
        </div>
      </div>
      <div class="chart-box"><canvas id="chStFamilyChurn"></canvas></div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Ma trận Quyết định Khóa học (Quy mô × Tỷ lệ Duy trì)</h2>
          <p class="card-sub">Góc trên-phải: Ngôi sao mở rộng · Góc dưới-phải: Đông HV nhưng rơi rụng cao (cần cứu chất lượng)</p>
        </div>
      </div>
      <div class="chart-box"><canvas id="chStMatrix"></canvas></div>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Đèn Giao thông 26 Lớp Đang mở trên LMS</h2>
          <p class="card-sub">Phân tầng sức khỏe vận hành trực tiếp theo chuyên cần &amp; bài tập hiện hành</p>
        </div>
        <div class="pill-row" id="openClassTags" style="margin:0;"></div>
      </div>
      <div class="chart-box"><canvas id="chStOpenClasses"></canvas></div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Phân rã Nguyên nhân Rơi rụng &amp; Chưa Đạt Đầu ra</h2>
          <p class="card-sub">Nhận diện điểm nghẽn chính: Bỏ học giữa khóa · Chưa đủ ĐK tốt nghiệp · Bảo lưu kéo dài</p>
        </div>
      </div>
      <div class="chart-box"><canvas id="chStCauses"></canvas></div>
    </div>
  </section>
</main>

<script>
window.__BI_DATA__ = {data_js};
let DATA = window.__BI_DATA__;
let charts = {{}};

function destroyChart(id) {{ if (charts[id]) {{ charts[id].destroy(); delete charts[id]; }} }}

function renderAll() {{
  Chart.defaults.font.family = "'Be Vietnam Pro', sans-serif";
  Chart.defaults.color = '#334155';
  const s = DATA.shortterm;
  document.getElementById('liveStamp').textContent = 'Live · Cập nhật ' + DATA.updatedHM;

  document.getElementById('kpiStrip').innerHTML = `
    <div class="kpi" style="border-top-color:#0F172A;"><div class="lbl">Tổng nhập học Ngắn hạn</div><div class="val">${{s.total.toLocaleString('vi-VN')}}</div><div class="meta">${{s.families.length}} nhóm sản phẩm khóa học</div></div>
    <div class="kpi" style="border-top-color:#2563EB;"><div class="lbl">Đang theo học</div><div class="val" style="color:#2563EB;">${{s.active.toLocaleString('vi-VN')}}</div><div class="meta">${{s.openClasses.length}} lớp đang mở trên LMS</div></div>
    <div class="kpi" style="border-top-color:#15803D;"><div class="lbl">Đã Tốt nghiệp</div><div class="val" style="color:#15803D;">${{s.gradPct}}%</div><div class="meta">${{s.graduated.toLocaleString('vi-VN')}} học viên hoàn thành</div></div>
    <div class="kpi" style="border-top-color:#BC2228;"><div class="lbl">Bảo lưu + Thôi học</div><div class="val" style="color:#BC2228;">${{s.churnPct}}%</div><div class="meta">Bảo lưu ${{s.reserve}} · Bỏ học ${{s.dropout}}</div></div>
    <div class="kpi" style="border-top-color:#D97706;"><div class="lbl">Chưa đủ ĐK Tốt nghiệp</div><div class="val" style="color:#D97706;">${{s.notEligible.toLocaleString('vi-VN')}}</div><div class="meta">Cần kéo hoàn thành &amp; thực tập</div></div>
  `;

  const oc = s.openClassSummary;
  document.getElementById('openClassTags').innerHTML = `
    <span class="tag tag-red">Đỏ: ${{oc.red}}</span>
    <span class="tag tag-amber">Vàng: ${{oc.amber}}</span>
    <span class="tag tag-green">Xanh: ${{oc.green}}</span>
    <span class="tag tag-blue">TKB mới: ${{oc.new}}</span>
  `;

  destroyChart('fam');
  charts.fam = new Chart(document.getElementById('chStFamilyChurn'), {{
    type: 'bar',
    data: {{
      labels: s.families.map(f => f.name),
      datasets: [
        {{ label: 'Duy trì & Tốt nghiệp (%)', data: s.families.map(f => f.keepPct), backgroundColor: '#15803D', borderRadius: 5 }},
        {{ label: 'Bảo lưu & Thôi học (%)', data: s.families.map(f => f.churnPct), backgroundColor: '#DC2626', borderRadius: 5 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, indexAxis: 'y',
      scales: {{ x: {{ max: 100, ticks: {{ callback: v => v + '%' }}, grid: {{ color: '#F1F5F9' }} }}, y: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 11 }} }} }}
    }}
  }});

  destroyChart('matrix');
  charts.matrix = new Chart(document.getElementById('chStMatrix'), {{
    type: 'bubble',
    data: {{
      datasets: s.families.map((f, i) => ({{
        label: f.name,
        data: [{{ x: f.total, y: f.keepPct, r: Math.max(8, Math.min(26, Math.sqrt(f.total) * 0.65)) }}],
        backgroundColor: f.churnPct >= 25 ? 'rgba(220,38,38,.72)' : (f.keepPct >= 70 ? 'rgba(21,128,61,.72)' : 'rgba(37,99,235,.72)')
      }}))
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{
        x: {{ title: {{ display: true, text: 'Quy mô nhập học (HV)' }}, grid: {{ color: '#F1F5F9' }} }},
        y: {{ min: 0, max: 100, title: {{ display: true, text: 'Tỷ lệ Duy trì & Tốt nghiệp (%)' }}, ticks: {{ callback: v => v + '%' }}, grid: {{ color: '#F1F5F9' }} }}
      }},
      plugins: {{
        legend: {{ position: 'bottom', labels: {{ boxWidth: 10, font: {{ size: 11 }} }} }},
        tooltip: {{ callbacks: {{ label: ctx => `${{ctx.dataset.label}}: ${{ctx.raw.x}} HV · Duy trì ${{ctx.raw.y}}%` }} }}
      }}
    }}
  }});

  destroyChart('open');
  charts.open = new Chart(document.getElementById('chStOpenClasses'), {{
    type: 'bar',
    data: {{
      labels: ['Báo động Đỏ', 'Cần đôn đốc (Vàng)', 'Ổn định (Xanh)', 'Lớp TKB mới'],
      datasets: [{{
        data: [oc.red, oc.amber, oc.green, oc.new],
        backgroundColor: ['#BC2228', '#F59E0B', '#15803D', '#2563EB'],
        borderRadius: 8,
        maxBarThickness: 56
      }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ beginAtZero: true, grid: {{ color: '#F1F5F9' }} }}, x: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ display: false }} }}
    }}
  }});

  destroyChart('causes');
  charts.causes = new Chart(document.getElementById('chStCauses'), {{
    type: 'doughnut',
    data: {{
      labels: s.causes.map(c => c.label),
      datasets: [{{ data: s.causes.map(c => c.count), backgroundColor: s.causes.map(c => c.color), borderColor: '#fff', borderWidth: 2 }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, cutout: '56%',
      plugins: {{ legend: {{ position: 'right', labels: {{ boxWidth: 11, padding: 11, font: {{ size: 12 }} }} }} }}
    }}
  }});
}}

async function refreshLive() {{
  if (location.protocol === 'file:') return;
  try {{
    const r = await fetch('./live_data.json?t=' + Date.now(), {{ cache: 'no-store' }});
    if (r.ok) {{ DATA = await r.json(); renderAll(); }}
  }} catch (e) {{}}
}}
document.getElementById('btnRefresh').addEventListener('click', refreshLive);
renderAll();
setInterval(refreshLive, 300000);
</script>
</body>
</html>"""
    out.write_text(html_text, encoding="utf-8")
    return out


def build_overview_visual_cockpit(payload: dict[str, Any]) -> Path:
    data_js = json.dumps(payload, ensure_ascii=False)
    out_00 = DIST_DIR / "00_Cong_Bao_Cao_QLDT.html"
    out_idx = DIST_DIR / "index.html"
    html_text = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Toàn cảnh Rikkei Education — Bảng Điều hành Chất lượng Đào tạo</title>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
<style>
{COMMON_STYLE}
.sys-card {{ background:#fff; border:1px solid var(--line); border-radius:16px; padding:22px 24px; display:flex; flex-direction:column; justify-content:space-between; transition:border-color .15s, box-shadow .15s; }}
.sys-card:hover {{ border-color:var(--crimson); box-shadow:0 10px 28px rgba(15,23,42,.06); }}
.sys-eyebrow {{ font-size:11.5px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; }}
.sys-card h2 {{ margin:6px 0 12px; font-size:20px; }}
.sys-metrics {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:18px; }}
.sys-m {{ background:#F8FAFC; border:1px solid #F1F5F9; border-radius:10px; padding:10px 12px; }}
.sys-m .ml {{ font-size:11px; color:var(--muted); font-weight:600; text-transform:uppercase; }}
.sys-m .mv {{ font-size:20px; font-weight:800; margin-top:3px; }}
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <div class="brand-mark">RE</div>
      <div>
        <h1>Rikkei Education — Toàn cảnh Sức khỏe Đào tạo</h1>
        <div class="sub">Bảng Điều hành Ban Giám đốc · Xu hướng Tháng / Năm · 2 Hệ Đào tạo Chính</div>
      </div>
    </div>
    <div class="nav-right">
      <span class="live-pill"><span class="live-dot"></span><span id="liveStamp">Live · Cập nhật {payload['updatedHM']}</span></span>
      <button type="button" class="btn" id="btnRefresh">Làm mới</button>
      <a class="btn" href="01_He_Dai_Han_PTIT.html">Hệ PTIT →</a>
      <a class="btn" href="02_He_Ngan_Han.html">Hệ Ngắn hạn →</a>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="kpi-5" id="kpiStrip"></section>

  <section class="card" style="margin-bottom:18px;">
    <div class="card-hdr">
      <div>
        <h2 class="card-title">Xu hướng Quy mô &amp; Chất lượng Đào tạo Toàn Rikkei Education</h2>
        <p class="card-sub">Chuyển đổi linh hoạt theo từng Tháng hoặc tổng hợp theo Năm (PTIT · Ngắn hạn · Duy trì · Đủ ĐK thi)</p>
      </div>
      <div class="seg" id="segTrend">
        <button type="button" class="active" data-granularity="month">Theo Tháng</button>
        <button type="button" data-granularity="year">Theo Năm</button>
      </div>
    </div>
    <div class="chart-box-tall"><canvas id="chTrendMonthlyYearly"></canvas></div>
  </section>

  <section class="grid-2">
    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">Cơ cấu Tình trạng Học vụ Toàn hệ thống</h2>
          <p class="card-sub">Phân bổ trực tiếp trên tổng số học viên đã nhập học (PTIT &amp; Ngắn hạn)</p>
        </div>
      </div>
      <div class="chart-box"><canvas id="chOvDonut"></canvas></div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <div>
          <h2 class="card-title">So sánh Sức khỏe 2 Hệ Đào tạo Chính (%)</h2>
          <p class="card-sub">Đặt song song tỷ lệ Duy trì/Tốt nghiệp · Bảo lưu · Thôi học · Chưa đủ ĐK giữa 2 hệ</p>
        </div>
      </div>
      <div class="chart-box"><canvas id="chOvCompare"></canvas></div>
    </div>
  </section>

  <section class="grid-2" id="sysCards"></section>
</main>

<script>
window.__BI_DATA__ = {data_js};
let DATA = window.__BI_DATA__;
let charts = {{}};
let curGranularity = 'month';

function destroyChart(id) {{ if (charts[id]) {{ charts[id].destroy(); delete charts[id]; }} }}

function renderTrend() {{
  const isYear = curGranularity === 'year';
  const rows = isYear ? (DATA.trend.yearly || []) : (DATA.trend.monthly || []);
  const labels = isYear ? rows.map(r => 'Năm ' + r.year) : rows.map(r => r.period);
  const d1 = isYear ? rows.map(r => r.ptitEnrolled) : rows.map(r => r.ptitActive);
  const d2 = isYear ? rows.map(r => r.shorttermEnrolled) : rows.map(r => r.shorttermActive);
  const ret = rows.map(r => r.retentionPct);
  const elig = rows.map(r => r.avgEligPct);
  destroyChart('trend');
  charts.trend = new Chart(document.getElementById('chTrendMonthlyYearly'), {{
    data: {{
      labels,
      datasets: [
        {{ type: 'bar', label: isYear ? 'Nhập học PTIT' : 'PTIT Đang học', data: d1, backgroundColor: '#BC2228', borderRadius: 5, yAxisID: 'y' }},
        {{ type: 'bar', label: isYear ? 'Nhập học Ngắn hạn' : 'Ngắn hạn Đang học', data: d2, backgroundColor: '#2563EB', borderRadius: 5, yAxisID: 'y' }},
        {{ type: 'line', label: 'Tỷ lệ Duy trì (%)', data: ret, borderColor: '#15803D', backgroundColor: '#15803D', tension: 0.3, borderWidth: 2.5, pointRadius: 3.5, yAxisID: 'y1' }},
        {{ type: 'line', label: 'Đủ ĐK dự thi (%)', data: elig, borderColor: '#D97706', backgroundColor: '#D97706', tension: 0.3, borderWidth: 2.5, borderDash: [5, 4], pointRadius: 3.5, yAxisID: 'y1' }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      interaction: {{ mode: 'index', intersect: false }},
      scales: {{
        y: {{ position: 'left', beginAtZero: true, grid: {{ color: '#F1F5F9' }} }},
        y1: {{ position: 'right', min: 60, max: 100, grid: {{ drawOnChartArea: false }}, ticks: {{ callback: v => v + '%' }} }},
        x: {{ grid: {{ display: false }} }}
      }},
      plugins: {{ legend: {{ position: 'top', align: 'end', labels: {{ boxWidth: 11, padding: 14 }} }} }}
    }}
  }});
}}

function renderAll() {{
  Chart.defaults.font.family = "'Be Vietnam Pro', sans-serif";
  Chart.defaults.color = '#334155';
  const ov = DATA.overview;
  const p = DATA.ptit;
  const s = DATA.shortterm;
  document.getElementById('liveStamp').textContent = 'Live · Cập nhật ' + DATA.updatedHM;

  document.getElementById('kpiStrip').innerHTML = `
    <div class="kpi" style="border-top-color:#0F172A;"><div class="lbl">Tổng nhập học</div><div class="val">${{ov.enrolledTotal.toLocaleString('vi-VN')}}</div><div class="meta">PTIT ${{p.total.toLocaleString('vi-VN')}} · Ngắn hạn ${{s.total.toLocaleString('vi-VN')}}</div></div>
    <div class="kpi" style="border-top-color:#15803D;"><div class="lbl">Đang theo học</div><div class="val" style="color:#15803D;">${{ov.activeTotal.toLocaleString('vi-VN')}}</div><div class="meta">PTIT ${{p.active}} · Ngắn hạn ${{s.active.toLocaleString('vi-VN')}}</div></div>
    <div class="kpi" style="border-top-color:#2563EB;"><div class="lbl">Duy trì &amp; Tốt nghiệp</div><div class="val" style="color:#2563EB;">${{ov.keepPct}}%</div><div class="meta">Đã tốt nghiệp: ${{ov.graduatedTotal.toLocaleString('vi-VN')}} HV</div></div>
    <div class="kpi" style="border-top-color:#BC2228;"><div class="lbl">Bảo lưu &amp; Thôi học</div><div class="val" style="color:#BC2228;">${{ov.churnPct}}%</div><div class="meta">Bảo lưu ${{ov.reserveTotal}} · Bỏ học ${{ov.dropoutTotal}}</div></div>
    <div class="kpi" style="border-top-color:#D97706;"><div class="lbl">Đủ ĐK thi PTIT</div><div class="val" style="color:#D97706;">${{p.radar.avgEligPct}}%</div><div class="meta">Dự báo cố định: <b>${{p.radar.passForecastPct}}%</b></div></div>
  `;

  renderTrend();

  destroyChart('donut');
  charts.donut = new Chart(document.getElementById('chOvDonut'), {{
    type: 'doughnut',
    data: {{
      labels: ov.statusDonut.map(x => x.label),
      datasets: [{{ data: ov.statusDonut.map(x => x.count), backgroundColor: ov.statusDonut.map(x => x.color), borderColor: '#fff', borderWidth: 2 }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, cutout: '56%',
      plugins: {{ legend: {{ position: 'right', labels: {{ boxWidth: 11, padding: 11, font: {{ size: 12 }} }} }} }}
    }}
  }});

  const pNotEligPct = +(p.transfer / Math.max(p.total, 1) * 100).toFixed(1);
  const sNotEligPct = +(s.notEligible / Math.max(s.total, 1) * 100).toFixed(1);
  const sResPct = +(s.reserve / Math.max(s.total, 1) * 100).toFixed(1);
  const sDropPct = +(s.dropout / Math.max(s.total, 1) * 100).toFixed(1);
  destroyChart('cmp');
  charts.cmp = new Chart(document.getElementById('chOvCompare'), {{
    type: 'bar',
    data: {{
      labels: ['Duy trì & Tốt nghiệp', 'Bảo lưu', 'Thôi học / Bỏ học', 'Chưa đủ ĐK / Chuyển khóa'],
      datasets: [
        {{ label: 'Hệ Dài hạn PTIT (%)', data: [p.retentionPct, p.reservePct, p.dropoutPct, pNotEligPct], backgroundColor: '#BC2228', borderRadius: 5 }},
        {{ label: 'Hệ Ngắn hạn (%)', data: [s.keepPct, sResPct, sDropPct, sNotEligPct], backgroundColor: '#2563EB', borderRadius: 5 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ max: 100, ticks: {{ callback: v => v + '%' }}, grid: {{ color: '#F1F5F9' }} }}, x: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ position: 'top', align: 'end', labels: {{ boxWidth: 11 }} }} }}
    }}
  }});

  document.getElementById('sysCards').innerHTML = `
    <div class="sys-card" style="border-top:4px solid #BC2228;">
      <div>
        <div class="sys-eyebrow" style="color:#BC2228;">Hệ Đào tạo Chính 01 · KS23 · KS24 · KS25 · KS26</div>
        <h2>Hệ Dài hạn PTIT</h2>
        <div class="sys-metrics">
          <div class="sys-m"><div class="ml">Nhập học</div><div class="mv">${{p.total.toLocaleString('vi-VN')}}</div></div>
          <div class="sys-m"><div class="ml">Duy trì</div><div class="mv" style="color:#15803D;">${{p.retentionPct}}%</div></div>
          <div class="sys-m"><div class="ml">Kiểm soát được</div><div class="mv" style="color:#D97706;">${{p.controllableChurnPct}}%</div></div>
        </div>
      </div>
      <div><a class="btn btn-primary" href="01_He_Dai_Han_PTIT.html">Đi sâu Dashboard Hệ PTIT →</a></div>
    </div>

    <div class="sys-card" style="border-top:4px solid #2563EB;">
      <div>
        <div class="sys-eyebrow" style="color:#2563EB;">Hệ Đào tạo Chính 02 · ${{s.families.length}} Nhóm Sản phẩm</div>
        <h2>Hệ Ngắn hạn Rikkei</h2>
        <div class="sys-metrics">
          <div class="sys-m"><div class="ml">Nhập học</div><div class="mv">${{s.total.toLocaleString('vi-VN')}}</div></div>
          <div class="sys-m"><div class="ml">Duy trì &amp; TN</div><div class="mv" style="color:#15803D;">${{s.keepPct}}%</div></div>
          <div class="sys-m"><div class="ml">Lớp mở LMS</div><div class="mv" style="color:#2563EB;">${{s.openClasses.length}} lớp</div></div>
        </div>
      </div>
      <div><a class="btn btn-primary" style="background:#2563EB;border-color:#2563EB;" href="02_He_Ngan_Han.html">Đi sâu Dashboard Hệ Ngắn hạn →</a></div>
    </div>
  `;
}}

document.querySelectorAll('#segTrend button').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('#segTrend button').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    curGranularity = btn.dataset.granularity;
    renderTrend();
  }});
}});

async function refreshLive() {{
  if (location.protocol === 'file:') return;
  try {{
    const r = await fetch('./live_data.json?t=' + Date.now(), {{ cache: 'no-store' }});
    if (r.ok) {{ DATA = await r.json(); renderAll(); }}
  }} catch (e) {{}}
}}
document.getElementById('btnRefresh').addEventListener('click', refreshLive);
renderAll();
setInterval(refreshLive, 300000);
</script>
</body>
</html>"""
    out_00.write_text(html_text, encoding="utf-8")
    out_idx.write_text(html_text, encoding="utf-8")
    return out_idx


def build_bi_suite() -> dict[str, Path]:
    payload = build_live_data_payload()
    # 1. Build NEW Chart-First Visual Cockpit 00 (index.html & 00_Cong_Bao_Cao_QLDT.html)
    idx = build_overview_visual_cockpit(payload)
    # 2. Build PTIT Dashboard v2 (5 Pillars · Toàn hệ PTIT -> HN vs HCM -> CNTT vs QTKD) + CEO Executive + Shortterm
    from pmo.exporters.build_ptit_dashboard_v2 import build_ptit_dashboard_v2
    from pmo.exporters.export_ptit_ceo_report import build_ceo_ptit_html, compute_ceo_ptit_payload
    p1, _ = build_ptit_dashboard_v2()
    p_ceo, _ = build_ceo_ptit_html(compute_ceo_ptit_payload())
    p2 = build_shortterm_visual_cockpit(payload)
    return {
        "live_data": DIST_DIR / "live_data.json",
        "index": idx,
        "ptit": p1,
        "ptit_ceo": p_ceo,
        "shortterm": p2,
    }


if __name__ == "__main__":
    outs = build_bi_suite()
    for k, p in outs.items():
        print(f"OK {k}: {p} ({p.stat().st_size:,} bytes)")
