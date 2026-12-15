"""BÁO CÁO RIÊNG HỆ DÀI HẠN PTIT — DASHBOARD & 3 PHÂN HỆ CHUYÊN SÂU.

Xuất file rời `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/01_He_Dai_Han_PTIT.html`
liên kết 2 chiều với Trang Toàn cảnh `00_Cong_Bao_Cao_QLDT.html`:
- 01 · Dashboard Hệ PTIT (3 khóa KS24–KS26 + K23, tình trạng học vụ, đối soát LMS vs Master)
- 02 · Phân loại Năng lực & OJT (KS24 — 169 SV · 5 lớp HN & HCM, dữ liệu ĐGNL chuẩn)
- 03 · Báo cáo Ngày & Điều kiện Dự thi (KS25 · KS26, ngưỡng <10% / 10–20% / >20% + biến động ngày)
- 04 · Cảnh báo Sớm Học vụ & Dự báo Qua môn (KS25 · KS26 đến từng lớp & từng sinh viên + xuất Excel CSV)
"""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from pmo.config import OUTPUT_DIR, ROOT
from pmo.metrics.ptit_risk import build_ptit_risk_forecast
from pmo.overview_builder import GROUP_META, load_master_roster
from pmo.ui_theme import FONT_LINK, RIKKEI_LOGO_SVG

PTIT_OUT = OUTPUT_DIR / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "HTML_Dashboards" / "01_He_Dai_Han_PTIT.html"

# Dữ liệu chính thức từ Bao_cao_GĐ_DGNL_K24_HN_HCM.pdf (25/11 – 04/12/2026 · 169 SV · 5 lớp)
K24_DGNL = {
    "period": "25/11 – 04/12/2026",
    "totalStudents": 169,
    "hnStudents": 132,
    "hcmStudents": 37,
    "totalAttempts": 676,
    "gradedPct": 78.8,
    "gradedCount": 533,
    "passPct": 74.7,
    "passCount": 505,
    "avgScore": 87.6,
    "passAll4Pct": 42.6,
    "passAll4Count": 72,
    "hnDowngradePct": 67.9,
    "hcmJuniorLostPct": 100.0,
    "classes": [
        {"name": "CNTT 1 (HN)", "campus": "HN", "n": 32, "avg": 89.6, "fe": 65.6, "be": 81.2, "do": 65.6, "ai": 65.6, "passAvg": 69.5, "downgrade": 53.5, "junior": 7, "fresher": 11, "intern": 7, "internM": 2, "ungraded": 5},
        {"name": "CNTT 2 (HN)", "campus": "HN", "n": 30, "avg": 88.4, "fe": 86.7, "be": 86.7, "do": 76.7, "ai": 60.0, "passAvg": 77.5, "downgrade": 68.8, "junior": 4, "fresher": 18, "intern": 7, "internM": 1, "ungraded": 0},
        {"name": "CNTT 3 (HN)", "campus": "HN", "n": 39, "avg": 85.0, "fe": 66.7, "be": 79.5, "do": 2.6, "ai": 76.9, "passAvg": 56.4, "downgrade": 70.8, "junior": 7, "fresher": 14, "intern": 10, "internM": 3, "ungraded": 5},
        {"name": "CNTT 4 (HN)", "campus": "HN", "n": 31, "avg": 85.8, "fe": 93.5, "be": 93.5, "do": 74.2, "ai": 74.2, "passAvg": 83.9, "downgrade": 76.4, "junior": 4, "fresher": 11, "intern": 16, "internM": 0, "ungraded": 0},
        {"name": "CNTT 1 (HCM)", "campus": "HCM", "n": 37, "avg": 89.0, "fe": 94.6, "be": 86.5, "do": 89.2, "ai": 83.8, "passAvg": 88.5, "downgrade": 71.4, "junior": 0, "fresher": 36, "intern": 1, "internM": 0, "ungraded": 0},
    ],
    "beforeAfter": {
        "labels": ["Junior", "Fresher", "Intern", "Intern-"],
        "beforePct": [63.0, 18.4, 18.7, 0.0],
        "afterPct": [21.0, 45.9, 21.6, 11.5],
    },
    "tracks": {
        "junior": 22,
        "fresher": 90,
        "intern": 41,
        "internM": 6,
        "ungraded": 10,
    },
    "rootCauses": [
        ("87.3%", "103/118 SV", "Hổng kiến thức nền tảng", "Quên HTML/CSS, SQL, quan hệ CSDL, Java Core, Git/Docker và triển khai cơ bản."),
        ("65.3%", "77/118 SV", "Yếu xử lý tình huống thực chiến", "Lúng túng khi gặp bài toán gỡ lỗi thực tế (dữ liệu lớn, lỗi 502, mất dữ liệu, kết nối CSDL)."),
        ("47.5%", "56/118 SV", "Kỹ năng phỏng vấn & tác phong", "Tâm lý hồi hộp, trả lời lan man, thiếu phản xạ giải thích giải pháp kỹ thuật rõ ràng."),
        ("42.4%", "50/118 SV", "Phụ thuộc công cụ hỗ trợ tự động", "Chưa làm chủ mã nguồn đã nộp; khi tắt công cụ hỗ trợ không tự viết lại được chức năng cơ bản."),
    ],
}


def _pct(num: int, den: int) -> float:
    return round(num * 100.0 / den, 1) if den > 0 else 0.0


def _traffic_pill(val: float | None, delta: float | None = None) -> str:
    if val is None:
        return '<span class="pill pill-muted">—</span>'
    cls = "pill-green" if val < 10 else ("pill-amber" if val <= 20 else "pill-red")
    d_html = ""
    if delta is not None and abs(delta) >= 0.05:
        arrow = "▲" if delta > 0 else "▼"
        d_cls = "delta-up" if delta > 0 else "delta-down"
        d_html = f' <span class="delta {d_cls}">{arrow}{abs(delta):.1f}%</span>'
    return f'<span class="pill {cls}">{val:.1f}%</span>{d_html}'


def _load_live_daily_from_history() -> tuple[str, list[dict], list[dict]]:
    """Đọc trực tiếp Báo cáo Ngày từ `daily_metrics_history.json` (snapshot mới nhất vs liền trước)
    + nối thêm Ngoại ngữ KS26 (`ks26_lang_live_2026_12_14.json`) — 100% số liệu live từ LMS."""
    hist_path = ROOT / "data" / "processed" / "daily_metrics_history.json"
    if not hist_path.exists():
        return "", [], []
    hist = json.loads(hist_path.read_text(encoding="utf-8"))
    dates = sorted(hist.keys())
    if not dates:
        return "", [], []
    cur_date = dates[-1]
    prev_date = dates[-2] if len(dates) >= 2 else None
    cur_map = hist[cur_date] if isinstance(hist[cur_date], dict) else {}
    prev_map = hist[prev_date] if prev_date and isinstance(hist[prev_date], dict) else {}

    rows: list[dict] = []
    for key, r in cur_map.items():
        # Tìm bản ghi liền trước theo cùng lớp + cùng môn (không so sánh chéo khi đã đổi sang môn mới!)
        prev = prev_map.get(key)
        d_cc = round(float(r.get("cc") or 0) - float(prev.get("cc") or 0), 1) if prev else None
        d_bt = round(float(r.get("bt") or 0) - float(prev.get("bt") or 0), 1) if prev else None
        d_el = round(float(r.get("el") or 0) - float(prev.get("el") or 0), 1) if prev else None
        rows.append({
            "groupKey": f"{r.get('cohort','')}_{r.get('block','')}",
            "cohort": r.get("cohort", ""),
            "block": r.get("block", ""),
            "className": r.get("className", ""),
            "courseCode": r.get("courseCode", ""),
            "courseName": r.get("courseName", ""),
            "lecturer": r.get("lecturer", ""),
            "total": int(r.get("total") or 0),
            "elig": int(r.get("elig") or 0),
            "eligPct": float(r.get("eligPct") or 0.0),
            "cc": float(r.get("cc") or 0.0),
            "bt": float(r.get("bt") or 0.0),
            "el": float(r.get("el") or 0.0),
            "dCc": d_cc,
            "dBt": d_bt,
            "dEl": d_el,
            "status": r.get("badge") or "",
        })

    # Tạo 4 thẻ khối chuyên ngành (KS25 CNTT, KS25 QTKD, KS26 CNTT, KS26 QTKD)
    block_defs = [
        ("KS25", "CNTT", "KS25 · CNTT (IT-301)"),
        ("KS25", "QTKD", "KS25 · QTKD (DA301)"),
        ("KS26", "CNTT", "KS26 · CNTT (Phát triển GD Web)"),
        ("KS26", "QTKD", "KS26 · QTKD (MKT101)"),
    ]
    blocks: list[dict] = []
    for coh, blk, title in block_defs:
        sub = [x for x in rows if x["cohort"] == coh and x["block"] == blk]
        tot = sum(x["total"] for x in sub)
        el = sum(x["elig"] for x in sub)
        avg_cc = round(sum(x["cc"] for x in sub) / len(sub), 1) if sub else 0.0
        avg_bt = round(sum(x["bt"] for x in sub) / len(sub), 1) if sub else 0.0
        blocks.append({
            "title": title,
            "classes": len(sub),
            "total": tot,
            "eligPct": round(el * 100.0 / tot, 1) if tot else 0.0,
            "avgCc": avg_cc,
            "avgBt": avg_bt,
        })

    # Nối thêm các lớp Ngoại ngữ KS26 (ENG205-K26 & JPN105-K26) vào bảng Tab 03
    lang_path = ROOT / "data" / "processed" / "ks26_lang_live_2026_12_14.json"
    if lang_path.exists():
        try:
            ldata = json.loads(lang_path.read_text(encoding="utf-8"))
            for r in ldata.get("classes") or []:
                rows.append({
                    "groupKey": "KS26_NGOAI_NGU",
                    "cohort": "KS26",
                    "block": "NGOAI_NGU",
                    "className": r.get("className", ""),
                    "courseCode": f"{r.get('courseCode','')} ({r.get('courseName','')})",
                    "courseName": r.get("courseName", ""),
                    "lecturer": r.get("lecturer", ""),
                    "total": int(r.get("total") or 0),
                    "elig": int(r.get("elig") or 0),
                    "eligPct": float(r.get("eligPct") or 0.0),
                    "cc": float(r.get("cc") or 0.0),
                    "bt": float(r.get("bt") or 0.0),
                    "el": float(r.get("el") or 0.0),
                    "dCc": None,
                    "dBt": None,
                    "dEl": None,
                    "status": r.get("badge") or "",
                })
        except Exception:
            pass

    rows.sort(key=lambda x: (x["cohort"], {"CNTT": 0, "QTKD": 1, "NGOAI_NGU": 2}.get(x["block"], 9), -x["cc"], x["className"]))
    return cur_date, rows, blocks


def build_ptit_portal() -> Path:
    from pmo.portal_builder import _load_portal_data

    pdata = _load_portal_data()
    master = load_master_roster()

    risk_cache = ROOT / "data" / "processed" / "ptit_risk_forecast.json"
    risk = json.loads(risk_cache.read_text(encoding="utf-8")) if risk_cache.exists() else build_ptit_risk_forecast()

    ptit_health = pdata["ptitHealth"]
    snap_date_live, live_daily_rows, live_daily_blocks = _load_live_daily_from_history()
    daily_rows = live_daily_rows if live_daily_rows else pdata["dailyActive"]
    daily_blocks = live_daily_blocks if live_daily_blocks else pdata["dailyBlockCards"]
    ks26_trend = pdata["ks26"]

    total_ptit = master["ptitTotal"]
    g_ptit = master["groupCounts"]["ptit"]
    rec = master.get("lmsReconcile") or {}
    mismatch_str = " · ".join(f"{k}: {v}" for k, v in (rec.get("mismatchBreakdown") or {}).items())

    # 1. Bảng 4 khóa PTIT (Tab 01 Dashboard)
    cohort_desc = {
        "K23": "Khóa 2023 · Thực tập & Hoàn thiện tốt nghiệp",
        "K24": "Khóa 2024 · Thực tập Doanh nghiệp (OJT · 169 SV ĐGNL)",
        "K25": "Khóa 2025 · Chuyên ngành (IT-301 · DA301)",
        "K26": "Khóa 2026 · Nền tảng (IT103A-K26 · MKT101 · ENG205-K26)",
    }
    ptit_cohort_rows = []
    for coh in ("K23", "K24", "K25", "K26"):
        cd = master["ptitCohorts"].get(coh, {})
        tot_c = sum(cd.values())
        act_c = cd.get("DANG_HOC", 0)
        bl_c = cd.get("BAO_LUU", 0)
        ch_c = cd.get("CHUA_DU_DK", 0)
        off_c = cd.get("BO_HOC", 0) + cd.get("DINH_CHI", 0)
        ptit_cohort_rows.append(
            f"""<tr>
              <td><strong>{coh}</strong><div class="cell-sub">{cohort_desc.get(coh, '')}</div></td>
              <td class="num"><strong>{tot_c:,}</strong></td>
              <td class="num" style="color:#15803D;font-weight:600;">{act_c:,} <span class="muted">({_pct(act_c, tot_c):.1f}%)</span></td>
              <td class="num">{bl_c}</td>
              <td class="num">{ch_c}</td>
              <td class="num">{off_c}</td>
            </tr>"""
        )

    # 2. Bảng 5 lớp KS24 ĐGNL (Tab 02)
    k24_class_rows = []
    for c in K24_DGNL["classes"]:
        k24_class_rows.append(
            f"""<tr>
              <td><strong>{html.escape(c['name'])}</strong></td>
              <td class="num">{c['n']}</td>
              <td class="num"><strong>{c['passAvg']:.1f}%</strong></td>
              <td class="num">{c['avg']:.1f}đ</td>
              <td class="num"><span class="pill pill-red">{c['downgrade']:.1f}%</span></td>
              <td class="num" style="color:#15803D;font-weight:700;">{c['junior']}</td>
              <td class="num" style="color:#1D4ED8;font-weight:700;">{c['fresher']}</td>
              <td class="num" style="color:#B45309;font-weight:700;">{c['intern'] + c['internM']}</td>
              <td class="num muted">{c['ungraded']}</td>
            </tr>"""
        )

    k24_cause_cards = []
    for pct_s, cnt_s, title_s, desc_s in K24_DGNL["rootCauses"]:
        k24_cause_cards.append(
            f"""<div class="cause-card">
              <div class="cause-top"><span class="cause-pct">{pct_s}</span><span class="cause-cnt">{cnt_s}</span></div>
              <div class="cause-title">{html.escape(title_s)}</div>
              <div class="cause-desc">{html.escape(desc_s)}</div>
            </div>"""
        )

    # 3. Thẻ 4 khối Báo cáo ngày (Tab 03)
    daily_block_html = []
    for blk in daily_blocks:
        elig_pct = blk.get("eligPct") or 0.0
        elig_color = "#15803D" if elig_pct >= 90 else ("#B45309" if elig_pct >= 80 else "#BC2228")
        daily_block_html.append(
            f"""<div class="kpi-card" style="border-top:3px solid {elig_color};">
              <div class="kpi-label">{html.escape(blk['title'])}</div>
              <div class="kpi-main">
                <span class="kpi-num" style="color:{elig_color};">{elig_pct:.1f}%</span>
                <span class="kpi-pct" style="background:#F1F5F9;color:#334155;">{blk['classes']} lớp · {blk['total']} SV</span>
              </div>
              <div class="kpi-sub">Vắng CC TB: <b>{blk['avgCc']:.1f}%</b> · Thiếu BT TB: <b>{blk['avgBt']:.1f}%</b></div>
            </div>"""
        )

    # Map mốc Dự báo cố định từ risk["classForecasts"] để hiển thị song song trong Tab 03
    fc_map_exact = {
        (c["className"], c["courseCode"]): c for c in risk.get("classForecasts", [])
    }
    fc_map_cls = {c["className"]: c for c in risk.get("classForecasts", [])}

    # 4. Bảng chi tiết Báo cáo Ngày (Tab 03)
    daily_table_rows = []
    for r in daily_rows:
        gkey = str(r.get("groupKey") or "")
        coh = "KS25" if "KS25" in gkey else ("KS26" if "KS26" in gkey else "")
        maj = str(r.get("block") or "").upper()
        elig_pct = r.get("eligPct")
        elig_txt = f"{elig_pct:.1f}% ({r['elig']}/{r['total']})" if elig_pct is not None else "—"
        e_cls = "pill-green" if (elig_pct or 0) >= 90 else ("pill-amber" if (elig_pct or 0) >= 80 else "pill-red")
        fc_obj = fc_map_exact.get((r["className"], r["courseCode"])) or (
            fc_map_cls.get(r["className"]) if maj in ("CNTT", "QTKD") else None
        )
        if fc_obj is not None:
            fc_val = float(fc_obj["passForecastPct"])
            fc_cls_t3 = "pill-green" if fc_val >= 80 else ("pill-amber" if fc_val >= 70 else "pill-red")
            gap_note = ""
            if elig_pct is not None and elig_pct < fc_val:
                gap_note = f"<div class='cell-sub' style='color:#BC2228;font-weight:700;'>ĐK thấp hơn mốc {elig_pct - fc_val:+.1f}%</div>"
            fc_cell = f"<span class='pill {fc_cls_t3}'>{fc_val:.1f}%</span>{gap_note}"
        else:
            fc_cell = "<span style='color:#94A3B8;'>—</span>"
        lec_txt = f" · GV bộ môn: {r['lecturer']}" if r.get("lecturer") else ""
        daily_table_rows.append(
            f"""<tr data-cohort="{coh}" data-major="{maj}">
              <td><span class="tag-sm">{coh}</span></td>
              <td><strong>{html.escape(r['className'])}</strong><div class="cell-sub">{html.escape(r['courseCode'])}{html.escape(lec_txt)}</div></td>
              <td class="num">{r['total']}</td>
              <td class="num">{_traffic_pill(r.get('cc'), r.get('dCc'))}</td>
              <td class="num">{_traffic_pill(r.get('bt'), r.get('dBt'))}</td>
              <td class="num">{_traffic_pill(r.get('el'), r.get('dEl'))}</td>
              <td class="num"><span class="pill {e_cls}">{elig_txt}</span></td>
              <td class="num">{fc_cell}</td>
              <td>{html.escape(r.get('status') or '')}</td>
            </tr>"""
        )

    # 5. Bảng Dự báo Qua môn theo từng lớp (Tab 04 — Mốc Dự báo Cố định từ đầu môn vs Đủ ĐK dự thi thực tế)
    cls_fc_rows = []
    for c in risk["classForecasts"]:
        fc_pct = c["passForecastPct"]
        cdc = c.get("cdc", 1.2)
        fc_cls = "pill-green" if fc_pct >= 80 else ("pill-amber" if fc_pct >= 70 else "pill-red")
        el_pct = c.get("eligPct", 0.0)
        el_cls = "pill-green" if el_pct >= 90 else ("pill-amber" if el_pct >= 80 else "pill-red")
        el_txt = f"{el_pct:.1f}% ({c.get('elig', 0)}/{c['total']})"
        gap_pct = round(el_pct - fc_pct, 1)
        gap_cls = "pill-red" if gap_pct < 0 else ("pill-amber" if gap_pct < 5 else "pill-green")
        gap_txt = f"{gap_pct:+.1f}%"
        cls_fc_rows.append(
            f"""<tr data-cohort="{c['cohort']}" data-major="{c['major']}">
              <td><span class="tag-sm">{c['cohort']}</span></td>
              <td><strong>{html.escape(c['className'])}</strong><div class="cell-sub">{html.escape(c['major'])} · {html.escape(c['campus'])} · {html.escape(c['courseCode'])} (CDC {cdc:.2f})</div></td>
              <td class="num">{c['total']}</td>
              <td class="num"><span class="pill {el_cls}">{el_txt}</span></td>
              <td class="num" style="color:#15803D;font-weight:600;">{c['green']}</td>
              <td class="num" style="color:#B45309;font-weight:600;">{c['amber']}</td>
              <td class="num" style="color:#BC2228;font-weight:700;">{c['red']}</td>
              <td class="num"><span class="pill {fc_cls}">{fc_pct:.1f}%</span></td>
              <td class="num"><span class="pill {gap_cls}">{gap_txt}</span></td>
            </tr>"""
        )

    # 6. Dữ liệu biểu đồ & danh sách SV cho JS (lọc tức thì + xuất CSV)
    cohort_labels = ["K23", "K24", "K25", "K26"]
    cohort_datasets = []
    for key, lbl, fg, _, _ in GROUP_META[:6]:
        vals = [master["ptitCohorts"].get(c, {}).get(key, 0) for c in cohort_labels]
        if sum(vals) > 0:
            cohort_datasets.append({"label": lbl, "data": vals, "backgroundColor": fg, "borderRadius": 4})

    # Chuẩn bị chuỗi xu hướng tỷ lệ Đủ ĐK thi CNTT & QTKD K26
    cntt_courses = ks26_trend.get("cnttCourseTrend") or [
        {"code": "IT206", "eligPct": 95.98},
        {"code": "IT108", "eligPct": 79.75},
        {"code": "SSK101", "eligPct": 89.45},
        {"code": "IT216-K26 (Chốt)", "eligPct": 95.00},
    ]
    qtkd_courses = ks26_trend.get("qtkdCourseTrend") or [
        {"code": "SSK101", "eligPct": 92.0},
        {"code": "SAL101", "eligPct": 94.1},
        {"code": "MKT101", "eligPct": 96.67},
    ]

    all_classes_opt = sorted({s["className"] for s in risk["students"]})
    class_options_html = "\n".join(f'<option value="{html.escape(c)}">{html.escape(c)}</option>' for c in all_classes_opt)

    chart_payload = json.dumps(
        {
            "cohortStatus": {"labels": cohort_labels, "datasets": cohort_datasets},
            "riskByCohort": {
                "labels": ["KS25", "KS26"],
                "green": [risk["byCohort"]["KS25"]["green"], risk["byCohort"]["KS26"]["green"]],
                "amber": [risk["byCohort"]["KS25"]["amber"], risk["byCohort"]["KS26"]["amber"]],
                "red": [risk["byCohort"]["KS25"]["red"], risk["byCohort"]["KS26"]["red"]],
            },
            "k24Skills": {
                "labels": [c["name"] for c in K24_DGNL["classes"]],
                "fe": [c["fe"] for c in K24_DGNL["classes"]],
                "be": [c["be"] for c in K24_DGNL["classes"]],
                "do": [c["do"] for c in K24_DGNL["classes"]],
                "ai": [c["ai"] for c in K24_DGNL["classes"]],
                "passAvg": [c["passAvg"] for c in K24_DGNL["classes"]],
            },
            "k24BeforeAfter": K24_DGNL["beforeAfter"],
            "k24Tracks": {
                "labels": [c["name"] for c in K24_DGNL["classes"]],
                "junior": [c["junior"] for c in K24_DGNL["classes"]],
                "fresher": [c["fresher"] for c in K24_DGNL["classes"]],
                "intern": [c["intern"] for c in K24_DGNL["classes"]],
                "internM": [c["internM"] for c in K24_DGNL["classes"]],
                "ungraded": [c["ungraded"] for c in K24_DGNL["classes"]],
            },
            "dailyCntt": {"labels": [x["code"] for x in cntt_courses], "values": [x["eligPct"] for x in cntt_courses]},
            "dailyQtkd": {"labels": [x["code"] for x in qtkd_courses], "values": [x["eligPct"] for x in qtkd_courses]},
            "classForecast": {
                "labels": [f"{c['className']} ({c['courseCode']} · {c['passForecastPct']:.1f}%)" for c in risk["classForecasts"]],
                "green": [c["green"] for c in risk["classForecasts"]],
                "amber": [c["amber"] for c in risk["classForecasts"]],
                "red": [c["red"] for c in risk["classForecasts"]],
            },
        },
        ensure_ascii=False,
    )

    students_json = json.dumps(risk["students"], ensure_ascii=False)
    rs = risk["summary"]
    updated_str = datetime.now().strftime("%d/%m/%Y")

    # Đọc Kế hoạch Hành động từ config/action_plan.json (Tầng 3 — Họp BGĐ)
    ap_path = ROOT / "config" / "action_plan.json"
    ap_items = json.loads(ap_path.read_text(encoding="utf-8")).get("ptit", []) if ap_path.exists() else []
    ap_rows_html = []
    for item in ap_items:
        pr = item.get("priority", "MEDIUM")
        p_cls = "pill-red" if pr == "HIGH" else "pill-amber"
        p_lbl = "Ưu tiên cao" if pr == "HIGH" else "Cần theo dõi"
        ap_rows_html.append(
            f"""<tr>
              <td><strong>{html.escape(item['scope'])}</strong><div class="cell-sub"><span class="pill {p_cls}">{p_lbl}</span></div></td>
              <td>{html.escape(item['issue'])}</td>
              <td><strong>{html.escape(item['action'])}</strong><div class="cell-sub">Đầu mối: {html.escape(item['owner'])}</div></td>
              <td><strong style="color:#15803D;">{html.escape(item['kpi'])}</strong><div class="cell-sub">Hạn: {html.escape(item['deadline'])}</div></td>
            </tr>"""
        )

    # Tính nhanh số lớp Đỏ / Vàng / Xanh từ Báo cáo ngày hiện hành (chỉ tính 20 lớp chuyên ngành chính)
    core_daily = [r for r in daily_rows if r.get("block") in ("CNTT", "QTKD")]
    red_daily = [r for r in core_daily if (r.get("cc") or 0) > 20 or (r.get("bt") or 0) > 20]
    amb_daily = [r for r in core_daily if r not in red_daily and ((r.get("cc") or 0) >= 10 or (r.get("bt") or 0) >= 10 or (r.get("el") or 0) >= 10)]
    grn_daily = [r for r in core_daily if r not in red_daily and r not in amb_daily]
    red_top_txt = ", ".join(f"{r['className']} ({r['cc']:.1f}%)" for r in sorted(red_daily, key=lambda x: -x['cc'])[:5]) or "Không có lớp vượt 20%"

    html_out = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Hệ Dài hạn PTIT — Dashboard &amp; Báo cáo Chất lượng Đào tạo | Rikkei Education</title>
{FONT_LINK}
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
<style>
:root {{
  --brand: #BC2228;
  --brand-soft: #FEF2F2;
  --ink: #0F172A;
  --ink-2: #334155;
  --muted: #64748B;
  --bg: #F8FAFC;
  --card: #FFFFFF;
  --line: #E2E8F0;
}}
* {{ box-sizing: border-box; }}
html, body {{
  margin: 0; padding: 0; background: var(--bg); color: var(--ink);
  font-family: 'Be Vietnam Pro', -apple-system, BlinkMacSystemFont, sans-serif;
  overflow-x: hidden; -webkit-font-smoothing: antialiased;
}}
.topbar {{ background: var(--card); border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 30; }}
.topbar-inner {{
  max-width: 1340px; margin: 0 auto; padding: 12px 24px;
  display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
}}
.brand-wrap {{ display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }}
.back-btn {{
  display: inline-flex; align-items: center; gap: 6px;
  text-decoration: none; font-size: 12.5px; font-weight: 600;
  color: var(--ink-2); background: #F1F5F9; border: 1px solid var(--line);
  padding: 6px 12px; border-radius: 999px; transition: all 0.15s;
}}
.back-btn:hover {{ background: var(--brand-soft); color: var(--brand); border-color: #FECACA; }}
.page-title {{ font-size: 15.5px; font-weight: 700; margin: 0; color: var(--ink); }}
.page-sub {{ font-size: 12px; color: var(--muted); margin: 2px 0 0; }}
.meta-pill {{
  font-size: 12px; font-weight: 600; padding: 5px 12px; border-radius: 999px;
  background: var(--brand-soft); color: var(--brand); border: 1px solid #FECACA;
}}

.tabbar {{ background: #FFFFFF; border-bottom: 1px solid var(--line); }}
.tabbar-inner {{
  max-width: 1340px; margin: 0 auto; padding: 0 24px;
  display: flex; gap: 6px; flex-wrap: wrap;
}}
.tab-btn {{
  appearance: none; background: transparent; border: none; border-bottom: 3px solid transparent;
  padding: 13px 16px; font-family: inherit; font-size: 13.5px; font-weight: 600;
  color: var(--muted); cursor: pointer; transition: all 0.15s;
}}
.tab-btn:hover {{ color: var(--ink); }}
.tab-btn.active {{ color: var(--brand); border-bottom-color: var(--brand); background: #FFF8F8; }}

.container {{ max-width: 1340px; margin: 0 auto; padding: 24px 24px 48px; }}
.view {{ display: none; }}
.view.active {{ display: block; }}

.section-header {{ margin: 0 0 16px; }}
.section-eyebrow {{ font-size: 11.5px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--brand); margin-bottom: 4px; }}
.section-title {{ font-size: 20px; font-weight: 700; color: var(--ink); margin: 0; }}
.section-desc {{ font-size: 13.5px; color: var(--muted); margin: 4px 0 0; }}

.hero-banner {{
  background: linear-gradient(135deg, #BC2228 0%, #991B1B 100%);
  color: #FFFFFF; border-radius: 16px; padding: 20px 26px; margin-bottom: 16px;
  display: flex; align-items: center; justify-content: space-between; gap: 20px; flex-wrap: wrap;
  box-shadow: 0 6px 20px rgba(188, 34, 40, 0.16);
}}
.hero-left .lbl {{ font-size: 12px; font-weight: 600; opacity: 0.9; text-transform: uppercase; letter-spacing: 0.05em; }}
.hero-left .big {{ font-size: 34px; font-weight: 700; margin: 4px 0; line-height: 1.1; }}
.hero-left .sub {{ font-size: 13px; opacity: 0.92; }}
.hero-split {{ display: flex; gap: 12px; flex-wrap: wrap; }}
.split-pill {{
  background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.24);
  border-radius: 12px; padding: 11px 16px; min-width: 175px;
}}
.split-pill .sp-lbl {{ font-size: 11.5px; opacity: 0.9; }}
.split-pill .sp-val {{ font-size: 21px; font-weight: 700; margin-top: 2px; }}

.kpi-grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }}
@media (max-width: 1020px) {{ .kpi-grid-4 {{ grid-template-columns: repeat(2, 1fr); }} }}
@media (max-width: 600px) {{ .kpi-grid-4 {{ grid-template-columns: 1fr; }} }}

.kpi-card {{
  background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px 18px;
  box-shadow: 0 1px 3px rgba(15,23,42,0.04);
}}
.kpi-label {{ font-size: 12.5px; font-weight: 600; color: var(--ink-2); }}
.kpi-main {{ display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin: 8px 0 6px; }}
.kpi-num {{ font-size: 26px; font-weight: 700; line-height: 1; }}
.kpi-pct {{ font-size: 11.5px; font-weight: 700; padding: 3px 9px; border-radius: 999px; }}
.kpi-sub {{ font-size: 12px; color: var(--muted); }}
.kpi-sub b {{ color: var(--ink-2); }}

.grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-bottom: 18px; }}
@media (max-width: 960px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}

.card {{
  background: var(--card); border: 1px solid var(--line); border-radius: 16px;
  padding: 20px 22px; margin-bottom: 18px; box-shadow: 0 1px 3px rgba(15,23,42,0.04);
}}
.card-title {{ font-size: 15px; font-weight: 700; margin: 0 0 4px; color: var(--ink); }}
.card-sub {{ font-size: 12.5px; color: var(--muted); margin: 0 0 14px; }}
.chart-box {{ position: relative; height: 270px; width: 100%; }}
.chart-box-tall {{ position: relative; height: 380px; width: 100%; }}

table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
th {{
  text-align: left; font-size: 11.5px; font-weight: 700; color: var(--muted);
  text-transform: uppercase; letter-spacing: 0.04em;
  padding: 10px 9px; border-bottom: 1px solid var(--line); background: #F8FAFC;
}}
td {{ padding: 10px 9px; border-bottom: 1px solid #F1F5F9; vertical-align: middle; }}
tr:last-child td {{ border-bottom: none; }}
.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.muted {{ color: var(--muted); }}
.cell-sub {{ font-size: 11.5px; color: var(--muted); margin-top: 2px; }}

.tag-sm {{
  display: inline-block; font-size: 11px; font-weight: 700; padding: 2px 7px;
  border-radius: 6px; background: #F1F5F9; color: var(--ink-2);
}}
.pill {{ display: inline-block; font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }}
.pill-green {{ background: #DCFCE7; color: #15803D; }}
.pill-amber {{ background: #FEF3C7; color: #B45309; }}
.pill-red {{ background: #FEE2E2; color: #BC2228; }}
.pill-muted {{ background: #F1F5F9; color: #64748B; }}

.delta {{ font-size: 11px; font-weight: 700; margin-left: 3px; }}
.delta-up {{ color: #BC2228; }}
.delta-down {{ color: #15803D; }}

.cause-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }}
@media (max-width: 1020px) {{ .cause-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
@media (max-width: 600px) {{ .cause-grid {{ grid-template-columns: 1fr; }} }}
.cause-card {{ background: #FFFFFF; border: 1px solid var(--line); border-top: 3px solid var(--brand); border-radius: 12px; padding: 14px 16px; }}
.cause-top {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 6px; }}
.cause-pct {{ font-size: 22px; font-weight: 700; color: var(--brand); }}
.cause-cnt {{ font-size: 11.5px; font-weight: 600; color: var(--muted); }}
.cause-title {{ font-size: 13.5px; font-weight: 700; color: var(--ink); margin-bottom: 4px; }}
.cause-desc {{ font-size: 12px; color: var(--muted); line-height: 1.45; }}

.audit-note {{
  margin-top: 14px; padding: 12px 16px; border-radius: 10px;
  background: #FFFBEB; border: 1px solid #FDE68A; color: #92400E; font-size: 12.5px; line-height: 1.55;
}}
.goal-box {{
  background: #0F172A; color: #FFFFFF; border-radius: 14px; padding: 18px 22px;
  display: grid; grid-template-columns: 1.5fr 1fr 1fr; gap: 16px; align-items: center;
}}
@media (max-width: 820px) {{ .goal-box {{ grid-template-columns: 1fr; }} }}
.goal-stat {{ background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.16); border-radius: 10px; padding: 12px 16px; text-align: center; }}
.goal-stat .gv {{ font-size: 26px; font-weight: 700; color: #4ADE80; }}
.goal-stat .gl {{ font-size: 12px; opacity: 0.88; margin-top: 4px; }}

.filter-bar {{
  display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 14px;
}}
.f-btn {{
  padding: 6px 12px; border-radius: 999px; border: 1px solid var(--line);
  background: #FFFFFF; color: var(--ink-2); font-family: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer;
}}
.f-btn.active {{ background: var(--brand); color: #FFFFFF; border-color: var(--brand); }}
.f-select, .f-input {{
  padding: 7px 11px; border-radius: 9px; border: 1px solid var(--line);
  font-family: inherit; font-size: 13px; color: var(--ink); background: #FFFFFF;
}}
.f-input {{ min-width: 220px; flex: 1; }}
.export-btn {{
  padding: 7px 14px; border-radius: 9px; border: 1px solid #15803D;
  background: #15803D; color: #FFFFFF; font-family: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer;
}}
.export-btn:hover {{ background: #166534; }}

.footer {{
  margin-top: 24px; padding-top: 14px; border-top: 1px solid var(--line);
  display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; font-size: 12px; color: var(--muted);
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <div class="brand-wrap">
      {RIKKEI_LOGO_SVG}
      <a class="back-btn" href="00_Cong_Bao_Cao_QLDT.html">&larr; Toàn cảnh Rikkei Education</a>
      <div>
        <h1 class="page-title">Hệ Dài hạn PTIT — Quản lý Chất lượng Đào tạo</h1>
        <p class="page-sub">Báo cáo riêng dành cho Ban Giám đốc &amp; Trưởng hệ PTIT (Khóa KS24 · KS25 · KS26)</p>
      </div>
    </div>
    <span class="meta-pill">Cập nhật: {updated_str}</span>
  </div>
</header>

<nav class="tabbar" aria-label="Phân hệ báo cáo PTIT">
  <div class="tabbar-inner">
    <button class="tab-btn active" data-tab="tab-dash">01 · Dashboard Hệ PTIT</button>
    <button class="tab-btn" data-tab="tab-k24">02 · Phân loại Năng lực &amp; OJT (KS24)</button>
    <button class="tab-btn" data-tab="tab-daily">03 · Báo cáo Ngày &amp; ĐK Dự thi (KS25 · KS26)</button>
    <button class="tab-btn" data-tab="tab-risk">04 · Cảnh báo Sớm &amp; Dự báo Qua môn (KS25 · KS26)</button>
  </div>
</nav>

<main class="container">

  <!-- TAB 01: DASHBOARD HỆ PTIT -->
  <section id="tab-dash" class="view active">
    <div class="hero-banner">
      <div class="hero-left">
        <div class="lbl">Tổng quan Hệ Dài hạn PTIT (K23 – K26)</div>
        <div class="big">{total_ptit:,} sinh viên đã nhập học</div>
        <div class="sub">Đang theo học &amp; thực tập: <strong>{g_ptit.get('DANG_HOC', 0):,} SV ({_pct(g_ptit.get('DANG_HOC', 0), total_ptit):.1f}%)</strong> · Điểm chất lượng vận hành: <strong>{ptit_health['overall']:.1f}/100</strong></div>
      </div>
      <div class="hero-split">
        <div class="split-pill">
          <div class="sp-lbl">KS24 ĐGNL &amp; OJT</div>
          <div class="sp-val">169 SV · 5 lớp</div>
        </div>
        <div class="split-pill">
          <div class="sp-lbl">KS25 &amp; KS26 Theo dõi LMS</div>
          <div class="sp-val">{risk['totalStudents']:,} SV</div>
        </div>
      </div>
    </div>

    <div class="kpi-grid-4">
      <div class="kpi-card" style="border-top:3px solid #15803D;">
        <div class="kpi-label">An toàn học tập (KS25 · KS26)</div>
        <div class="kpi-main">
          <span class="kpi-num" style="color:#15803D;">{rs['green']:,}</span>
          <span class="kpi-pct pill-green">{rs['greenPct']:.1f}%</span>
        </div>
        <div class="kpi-sub">KS25: <b>{risk['byCohort']['KS25']['green']}</b> · KS26: <b>{risk['byCohort']['KS26']['green']}</b></div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #B45309;">
        <div class="kpi-label">Cần kèm sát (KS25 · KS26)</div>
        <div class="kpi-main">
          <span class="kpi-num" style="color:#B45309;">{rs['amber']:,}</span>
          <span class="kpi-pct pill-amber">{rs['amberPct']:.1f}%</span>
        </div>
        <div class="kpi-sub">KS25: <b>{risk['byCohort']['KS25']['amber']}</b> · KS26: <b>{risk['byCohort']['KS26']['amber']}</b></div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #BC2228;">
        <div class="kpi-label">Nguy cơ rất cao (KS25 · KS26)</div>
        <div class="kpi-main">
          <span class="kpi-num" style="color:#BC2228;">{rs['red']:,}</span>
          <span class="kpi-pct pill-red">{rs['redPct']:.1f}%</span>
        </div>
        <div class="kpi-sub">KS25: <b>{risk['byCohort']['KS25']['red']}</b> · KS26: <b>{risk['byCohort']['KS26']['red']}</b></div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #1D4ED8;">
        <div class="kpi-label">KS24 Đạt Junior &amp; Fresher thực chất</div>
        <div class="kpi-main">
          <span class="kpi-num" style="color:#1D4ED8;">112/169</span>
          <span class="kpi-pct" style="background:#EFF6FF;color:#1D4ED8;">66.3%</span>
        </div>
        <div class="kpi-sub">Junior: <b>22 SV</b> · Fresher: <b>90 SV</b></div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 class="card-title">Cơ cấu Tình trạng Học vụ theo 4 Khóa PTIT</h3>
        <p class="card-sub">Đối soát chuẩn từ Hồ sơ Học viên Rikkei Education ({total_ptit:,} SV đã nhập học)</p>
        <div class="chart-box"><canvas id="chPtitCohortStatus"></canvas></div>
      </div>
      <div class="card">
        <h3 class="card-title">Phân tầng Cảnh báo Sớm Học tập (KS25 &amp; KS26)</h3>
        <p class="card-sub">So sánh số lượng sinh viên An toàn · Cần kèm sát · Nguy cơ rất cao</p>
        <div class="chart-box"><canvas id="chPtitRiskOverview"></canvas></div>
      </div>
    </div>

    <div class="card">
      <h3 class="card-title">Bảng Tổng hợp Quy mô &amp; Tình trạng Học vụ 4 Khóa PTIT</h3>
      <p class="card-sub">Số liệu đối soát trực tiếp từ Hồ sơ Học viên Rikkei Education</p>
      <table>
        <thead>
          <tr>
            <th>Khóa đào tạo</th>
            <th class="num">Tổng SV</th>
            <th class="num">Đang học / Thực tập</th>
            <th class="num">Bảo lưu</th>
            <th class="num">Chuyển khóa sau</th>
            <th class="num">Thôi học / Đình chỉ</th>
          </tr>
        </thead>
        <tbody>
          {''.join(ptit_cohort_rows)}
        </tbody>
      </table>
      <div class="audit-note">
        <strong>Cảnh báo đồng bộ dữ liệu PTIT (Hồ sơ học viên vs LMS):</strong> Hiện có <strong>{rec.get('lmsActiveMasterInactive', 0)} sinh viên</strong> trên LMS vẫn đang để trạng thái <em>Đang học</em> nhưng hồ sơ học vụ đã ngừng/chuyển ({html.escape(mismatch_str)}), và <strong>{rec.get('lmsMarkedNotEnrolled', 0)} sinh viên</strong> đang học trên LMS nhưng file hồ sơ còn ghi <em>Chưa nhập học</em>. Đề nghị bộ phận giáo vụ cập nhật đồng bộ để tỷ lệ chuyên cần phản ánh đúng thực tế.
      </div>
    </div>

    <!-- TẦNG 2: CHẨN ĐOÁN VẤN ĐỀ ĐANG NẰM Ở ĐÂU -->
    <div class="section-header" style="margin-top:22px;">
      <div class="section-eyebrow">Tầng 02 · Chẩn đoán Trọng tâm</div>
      <h2 class="section-title">Vấn đề của Hệ Dài hạn PTIT Đang Nằm ở Đâu?</h2>
      <p class="section-desc">4 điểm nghẽn có bằng chứng số liệu trực tiếp từ ĐGNL KS24, Báo cáo ngày ({len(red_daily)} lớp Đỏ · {len(amb_daily)} lớp Vàng · {len(grn_daily)} lớp Xanh) và đối soát học vụ.</p>
    </div>
    <div class="cause-grid">
      <div class="cause-card">
        <div class="cause-top"><span class="cause-pct">67.9%</span><span class="cause-cnt">KS24 · ĐGNL</span></div>
        <div class="cause-title">Tụt bậc mạnh sau phỏng vấn trực tiếp</div>
        <div class="cause-desc">Hà Nội hạ bậc 67.9% bài (Junior còn 21.0%); TP.HCM 100% bài Junior hạ xuống Fresher do hổng nền (87.3%) và phụ thuộc công cụ tự động (42.4%).</div>
      </div>
      <div class="cause-card">
        <div class="cause-top"><span class="cause-pct">{len(red_daily)}/{len(core_daily)} lớp</span><span class="cause-cnt">KS25 &amp; KS26</span></div>
        <div class="cause-title">Vắng chuyên cần vượt ngưỡng 20%</div>
        <div class="cause-desc">Tập trung tại {html.escape(red_top_txt)}.</div>
      </div>
      <div class="cause-card">
        <div class="cause-top"><span class="cause-pct">{rs['red']:,} SV</span><span class="cause-cnt">{rs['redPct']:.1f}% KS25–26</span></div>
        <div class="cause-title">Nhóm sinh viên nguy cơ rất cao</div>
        <div class="cause-desc">KS25 có {risk['byCohort']['KS25']['red']} SV tầng Đỏ (gồm nhóm chuyển khóa/bảo lưu và chưa đủ ĐK thi) và {risk['byCohort']['KS25']['amber']} SV tầng Vàng cần kèm sát trước kỳ thi.</div>
      </div>
      <div class="cause-card">
        <div class="cause-top"><span class="cause-pct">{rec.get('lmsActiveMasterInactive', 0)} SV</span><span class="cause-cnt">Độ sạch dữ liệu</span></div>
        <div class="cause-title">Lệch trạng thái giữa LMS &amp; Hồ sơ</div>
        <div class="cause-desc">{rec.get('lmsActiveMasterInactive', 0)} SV đã chuyển khóa/bảo lưu/bỏ học trên Hồ sơ Master nhưng chưa khóa trên LMS, gây đội ảo tỷ lệ vắng chuyên cần.</div>
      </div>
    </div>

    <!-- TẦNG 3: KẾ HOẠCH HÀNH ĐỘNG CẢI THIỆN CHẤT LƯỢNG -->
    <div class="card">
      <div class="section-eyebrow">Tầng 03 · Kế hoạch Hành động trình Ban Giám đốc</div>
      <h3 class="card-title">Giải pháp Cải thiện Chất lượng theo Từng Khóa PTIT</h3>
      <p class="card-sub">Phân công rõ đầu mối chịu trách nhiệm, chỉ tiêu kiểm soát và thời hạn hoàn thành (cập nhật hằng tuần)</p>
      <table>
        <thead>
          <tr>
            <th style="width:17%;">Khóa / Phạm vi</th>
            <th style="width:28%;">Vấn đề trọng tâm</th>
            <th style="width:33%;">Hành động cụ thể &amp; Đầu mối</th>
            <th style="width:22%;">Chỉ tiêu mục tiêu &amp; Hạn</th>
          </tr>
        </thead>
        <tbody>
          {''.join(ap_rows_html)}
        </tbody>
      </table>
    </div>
  </section>

  <!-- TAB 02: PHÂN LOẠI NĂNG LỰC & OJT KS24 -->
  <section id="tab-k24" class="view">
    <div class="section-header">
      <div class="section-eyebrow">Khóa KS24 · Thực tập Doanh nghiệp (OJT)</div>
      <h2 class="section-title">Báo cáo Phân loại Năng lực ĐGNL — Hà Nội &amp; TP. Hồ Chí Minh</h2>
      <p class="section-desc">Kỳ đánh giá Giai đoạn 1 ({K24_DGNL['period']}) trên quy mô thực học <strong>169 sinh viên · 5 lớp</strong> (132 SV Hà Nội · 37 SV TP.HCM) ở 5 kỹ năng cốt lõi: Frontend, Database, Backend, DevOps, Applied AI.</p>
    </div>

    <div class="kpi-grid-4">
      <div class="kpi-card" style="border-top:3px solid #1D4ED8;">
        <div class="kpi-label">Quy mô thực học ĐGNL</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#1D4ED8;">169 SV</span><span class="kpi-pct" style="background:#EFF6FF;color:#1D4ED8;">5 lớp</span></div>
        <div class="kpi-sub">Hà Nội: <b>132 SV</b> (4 lớp) · TP.HCM: <b>37 SV</b> (1 lớp)</div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #15803D;">
        <div class="kpi-label">Tỷ lệ Đạt toàn khối (676 lượt)</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#15803D;">74.7%</span><span class="kpi-pct pill-green">505/676</span></div>
        <div class="kpi-sub">Điểm TB chung: <b>87.6/100</b> · Đã chấm <b>78.8%</b></div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #7C3AED;">
        <div class="kpi-label">SV Đạt đủ 4/4 nhóm kỹ năng</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#7C3AED;">42.6%</span><span class="kpi-pct" style="background:#EDE9FE;color:#7C3AED;">72/169 SV</span></div>
        <div class="kpi-sub">Cao nhất: <b>CNTT 1 (HCM) đạt 75.7%</b></div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #BC2228;">
        <div class="kpi-label">Tỷ lệ hạ bậc sau Phỏng vấn trực tiếp</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#BC2228;">67.9%</span><span class="kpi-pct pill-red">HN · 100% HCM</span></div>
        <div class="kpi-sub">HN Junior tụt còn <b>21.0%</b> · HCM 100% xuống Fresher</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 class="card-title">Tỷ lệ Đạt (%) theo 4 Nhóm Kỹ năng &amp; Trung bình 5 Lớp</h3>
        <p class="card-sub">DB+BE đạt cao nhất (85.2%); DevOps thấp nhất (59.8%, riêng CNTT 3 lỗi mạng chuyển phỏng vấn trực tiếp)</p>
        <div class="chart-box"><canvas id="chK24Skills"></canvas></div>
      </div>
      <div class="card">
        <h3 class="card-title">Đối chiếu Tầng Năng lực: Trước Phỏng vấn vs Sau Phỏng vấn</h3>
        <p class="card-sub">305 bài cốt lõi (FE · BE · DevOps): Tầng Junior giảm mạnh 42.0 điểm % sau kiểm tra trực tiếp</p>
        <div class="chart-box"><canvas id="chK24BeforeAfter"></canvas></div>
      </div>
    </div>

    <div class="section-header" style="margin-top:8px;">
      <h3 class="card-title" style="font-size:16px;">4 Nguyên nhân Cốt lõi Giảng viên Ghi nhận khi Phỏng vấn (118 SV)</h3>
    </div>
    <div class="cause-grid">
      {''.join(k24_cause_cards)}
    </div>

    <div class="card">
      <h3 class="card-title">Phân luồng Năng lực Thực tế Sau Phỏng vấn theo Từng Lớp (169 SV)</h3>
      <p class="card-sub">Junior thực chất: 22 SV (13.0%) · Fresher chủ lực: 90 SV (53.3%) · Intern &amp; Intern-: 47 SV (27.8%) · Chưa đánh giá: 10 SV (5.9%)</p>
      <div class="chart-box" style="height:240px;margin-bottom:18px;"><canvas id="chK24Tracks"></canvas></div>
      <table>
        <thead>
          <tr>
            <th>Lớp KS24</th>
            <th class="num">Sĩ số</th>
            <th class="num">Tỷ lệ Đạt TB</th>
            <th class="num">Điểm TB</th>
            <th class="num">Hạ bậc sau PV</th>
            <th class="num">Junior</th>
            <th class="num">Fresher</th>
            <th class="num">Intern / I-</th>
            <th class="num">Chưa ĐG</th>
          </tr>
        </thead>
        <tbody>
          {''.join(k24_class_rows)}
          <tr style="background:#F8FAFC;font-weight:700;">
            <td>Toàn khối KS24 (5 lớp)</td>
            <td class="num">169</td>
            <td class="num">74.7%</td>
            <td class="num">87.6đ</td>
            <td class="num">67.9% HN</td>
            <td class="num" style="color:#15803D;">22 (13.0%)</td>
            <td class="num" style="color:#1D4ED8;">90 (53.3%)</td>
            <td class="num" style="color:#B45309;">47 (27.8%)</td>
            <td class="num muted">10 (5.9%)</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="goal-box">
      <div>
        <div style="font-size:11.5px;text-transform:uppercase;letter-spacing:0.08em;color:#F87171;font-weight:700;">Kế hoạch Hành động Giai đoạn 2</div>
        <div style="font-size:16px;font-weight:700;margin:4px 0 6px;">Kiểm soát chất lượng thực chất &amp; Phụ đạo phân luồng</div>
        <div style="font-size:12.5px;opacity:0.9;line-height:1.5;">
          • <strong>Nhóm Junior (22 SV):</strong> Giao vai trò trưởng nhóm kỹ thuật &amp; ưu tiên giới thiệu doanh nghiệp sớm.<br/>
          • <strong>Nhóm Fresher (90 SV):</strong> Bồi dưỡng chiều sâu kiểm chứng &amp; luyện phỏng vấn 1–1 hằng tuần.<br/>
          • <strong>Nhóm Intern/Chưa ĐG (57 SV):</strong> Bắt buộc phụ đạo nền tảng (DevOps, SQL/BE) không dùng công cụ tự động &amp; kiểm tra lại tại buổi 10 (18/12).
        </div>
      </div>
      <div class="goal-stat">
        <div class="gv">&gt; 65%</div>
        <div class="gl">Đạt kiểm tra nền tảng độc lập<br/>(Buổi 10 · 18/12/2026)</div>
      </div>
      <div class="goal-stat">
        <div class="gv" style="color:#FBBF24;">&lt; 25%</div>
        <div class="gl">Giảm tỷ lệ hạ bậc sau phỏng vấn<br/>(từ mức 67.9% hiện tại)</div>
      </div>
    </div>
  </section>

  <!-- TAB 03: BÁO CÁO NGÀY & ĐK DỰ THI KS25 · KS26 -->
  <section id="tab-daily" class="view">
    <div class="section-header">
      <div class="section-eyebrow">Theo dõi Vận hành Hằng ngày · KS25 &amp; KS26</div>
      <h2 class="section-title">Báo cáo Ngày &amp; Điều kiện Dự thi theo Khối / Lớp</h2>
      <p class="section-desc">Ngưỡng cảnh báo trực quan: <strong>Xanh &lt; 10%</strong> (Ổn định) · <strong>Vàng 10%–20%</strong> (Cần đôn đốc) · <strong>Đỏ &gt; 20%</strong> (Cần lưu ý khẩn), kèm biến động <strong>▲/▼ %</strong> so với kỳ đối chiếu trước.</p>
    </div>

    <div class="kpi-grid-4">
      {''.join(daily_block_html)}
    </div>

    <div class="card">
      <h3 class="card-title">Bảng Chi tiết Báo cáo Ngày từng Lớp Hiện hành</h3>
      <p class="card-sub">Bấm bộ lọc bên dưới để xem nhanh từng khóa hoặc từng khối ngành</p>
      <div class="filter-bar">
        <button class="f-btn active" data-daily-cohort="ALL">Tất cả khóa</button>
        <button class="f-btn" data-daily-cohort="KS25">Chỉ KS25</button>
        <button class="f-btn" data-daily-cohort="KS26">Chỉ KS26</button>
        <span style="width:1px;height:20px;background:#E2E8F0;margin:0 4px;"></span>
        <button class="f-btn active" data-daily-major="ALL">Tất cả ngành</button>
        <button class="f-btn" data-daily-major="CNTT">Khối CNTT</button>
        <button class="f-btn" data-daily-major="QTKD">Khối QTKD</button>
        <button class="f-btn" data-daily-major="NGOAI_NGU">Ngoại ngữ KS26</button>
      </div>
      <table id="tblDaily">
        <thead>
          <tr>
            <th>Khóa</th>
            <th>Lớp &amp; Môn hiện hành</th>
            <th class="num">Sĩ số</th>
            <th class="num">Vắng CC</th>
            <th class="num">Thiếu BTVN</th>
            <th class="num">Trễ EL</th>
            <th class="num">Đủ ĐK dự thi</th>
            <th class="num">Dự báo (Cố định)</th>
            <th>Trạng thái lớp</th>
          </tr>
        </thead>
        <tbody>
          {''.join(daily_table_rows)}
        </tbody>
      </table>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 class="card-title">Tỷ lệ Sinh viên Đủ ĐK Dự thi — Khối CNTT KS26 qua Các môn</h3>
        <p class="card-sub">Môn Thiết kế Giao diện Web (IT216-K26) đã chốt R-Point đạt 95.00% (209/220 SV, gồm 5 SV bảo lãnh)</p>
        <div class="chart-box"><canvas id="chDailyCntt"></canvas></div>
      </div>
      <div class="card">
        <h3 class="card-title">Tỷ lệ Sinh viên Đủ ĐK Dự thi — Khối QTKD KS26 qua Các môn</h3>
        <p class="card-sub">Môn Digital Marketing (MKT101) đạt 96.67% (145/150 SV), 4/4 lớp duy trì chuẩn mực</p>
        <div class="chart-box"><canvas id="chDailyQtkd"></canvas></div>
      </div>
    </div>
  </section>

  <!-- TAB 04: CẢNH BÁO SỚM & DỰ BÁO QUA MÔN KS25 · KS26 -->
  <section id="tab-risk" class="view">
    <div class="section-header">
      <div class="section-eyebrow">Cảnh báo Sớm Học vụ &amp; Dự báo Kết quả · KS25 &amp; KS26</div>
      <h2 class="section-title">Tỷ lệ Dự báo Qua môn &amp; Phân loại Sinh viên Nguy cơ (3 Tầng)</h2>
      <p class="section-desc">Kết hợp trực tiếp Tình trạng học vụ (Hồ sơ Master) và Chỉ số học tập hiện hành trên LMS để nhận diện sớm sinh viên nguy cơ bảo lưu, bỏ học hoặc trượt môn.</p>
    </div>

    <div class="kpi-grid-4">
      <div class="kpi-card" style="border-top:3px solid #15803D;">
        <div class="kpi-label">Tầng Xanh · An toàn qua môn</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#15803D;">{rs['green']:,} SV</span><span class="kpi-pct pill-green">{rs['greenPct']:.1f}%</span></div>
        <div class="kpi-sub">Đủ ĐK thi · Vắng CC &lt;10% · Học vụ ổn định</div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #B45309;">
        <div class="kpi-label">Tầng Vàng · Cần kèm sát</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#B45309;">{rs['amber']:,} SV</span><span class="kpi-pct pill-amber">{rs['amberPct']:.1f}%</span></div>
        <div class="kpi-sub">Vắng 10–20% · Thiếu BT &gt;20% · R-Point sát ngưỡng</div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #BC2228;">
        <div class="kpi-label">Tầng Đỏ · Nguy cơ rất cao</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#BC2228;">{rs['red']:,} SV</span><span class="kpi-pct pill-red">{rs['redPct']:.1f}%</span></div>
        <div class="kpi-sub">Chưa đủ ĐK thi · Vắng &gt;20% · Nguy cơ BL/BH</div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #1D4ED8;">
        <div class="kpi-label">Dự báo Qua môn Chung (Ước tính)</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#1D4ED8;">{rs['passForecastPct']:.1f}%</span><span class="kpi-pct" style="background:#EFF6FF;color:#1D4ED8;">KS25 &amp; KS26</span></div>
        <div class="kpi-sub">KS25: <b>{risk['byCohort']['KS25']['passForecastPct']:.1f}%</b> · KS26: <b>{risk['byCohort']['KS26']['passForecastPct']:.1f}%</b></div>
      </div>
    </div>

    <div class="card">
      <h3 class="card-title">Biểu đồ Phân tầng Nguy cơ &amp; Dự báo Qua môn của {len(risk['classForecasts'])} Lớp Đang học (KS25 &amp; KS26)</h3>
      <p class="card-sub">Chỉ tính đúng {len(risk['classForecasts'])} lớp hiện đang có môn học trên hệ thống ({risk['totalStudents']} SV · KS25: IT-301, DA301 · KS26: IT216-K26, MKT101), sắp xếp từ lớp có dự báo qua môn thấp nhất</p>
      <div class="chart-box-tall"><canvas id="chClassForecast"></canvas></div>
    </div>

    <div class="card">
      <h3 class="card-title">Bảng Tỷ lệ Dự báo Qua môn theo Từng Lớp Đang có Môn học ({len(risk['classForecasts'])} Lớp · KS25 &amp; KS26)</h3>
      <p class="card-sub">Mốc Dự báo qua môn được <b>khóa cố định từ đầu môn</b> (lưu tại <code>pass_forecast_baseline_lock.json</code>) để đo sai số thực tế sau thi, không dao động theo từng buổi điểm danh. Cột Chênh lệch (ĐK thi − Dự báo) giúp phát hiện ngay lớp có tỷ lệ Đủ ĐK thi rơi xuống dưới mốc dự báo.</p>
      <div class="filter-bar">
        <button class="f-btn active" data-fc-cohort="ALL">Tất cả ({len(risk['classForecasts'])} lớp)</button>
        <button class="f-btn" data-fc-cohort="KS25">Chỉ KS25 ({risk['byCohort']['KS25'].get('classes', 10)} lớp)</button>
        <button class="f-btn" data-fc-cohort="KS26">Chỉ KS26 ({risk['byCohort']['KS26'].get('classes', 10)} lớp)</button>
        <span style="width:1px;height:20px;background:#E2E8F0;margin:0 4px;"></span>
        <button class="f-btn active" data-fc-major="ALL">Tất cả ngành</button>
        <button class="f-btn" data-fc-major="CNTT">Khối CNTT</button>
        <button class="f-btn" data-fc-major="QTKD">Khối QTKD</button>
      </div>
      <table id="tblForecast">
        <thead>
          <tr>
            <th>Khóa</th>
            <th>Lớp &amp; Môn hiện hành</th>
            <th class="num">Sĩ số</th>
            <th class="num">Đủ ĐK thi (LMS)</th>
            <th class="num">An toàn</th>
            <th class="num">Cần kèm</th>
            <th class="num">Nguy cơ cao</th>
            <th class="num">Dự báo (Cố định)</th>
            <th class="num">ĐK thi vs Dự báo</th>
          </tr>
        </thead>
        <tbody>
          {''.join(cls_fc_rows)}
        </tbody>
      </table>
    </div>

    <div class="card">
      <h3 class="card-title">Danh sách Phân loại Từng Sinh viên theo 3 Tầng Nguy cơ</h3>
      <p class="card-sub">Dùng bộ lọc để tra cứu nhanh từng lớp hoặc xuất danh sách sinh viên Đỏ / Vàng gửi CVHT và Giảng viên bộ môn</p>
      <div class="filter-bar">
        <select id="fRiskCohort" class="f-select">
          <option value="ALL">Tất cả khóa (KS25 &amp; KS26)</option>
          <option value="KS25">Khóa KS25</option>
          <option value="KS26">Khóa KS26</option>
        </select>
        <select id="fRiskCampus" class="f-select">
          <option value="ALL">Tất cả cơ sở</option>
          <option value="HN">Hà Nội</option>
          <option value="HCM">TP. Hồ Chí Minh</option>
        </select>
        <select id="fRiskClass" class="f-select">
          <option value="ALL">Tất cả lớp</option>
          {class_options_html}
        </select>
        <select id="fRiskTier" class="f-select">
          <option value="RED_AMBER" selected>Ưu tiên: Nguy cơ cao (Đỏ) &amp; Cần kèm (Vàng)</option>
          <option value="RED">Chỉ Nguy cơ rất cao (Đỏ)</option>
          <option value="AMBER">Chỉ Cần kèm sát (Vàng)</option>
          <option value="GREEN">Chỉ An toàn (Xanh)</option>
          <option value="ALL">Tất cả sinh viên ({risk['totalStudents']:,})</option>
        </select>
        <input id="fRiskSearch" class="f-input" type="text" placeholder="Tìm theo họ tên hoặc mã sinh viên..." />
        <button id="btnExportCsv" class="export-btn" type="button">Xuất Excel (CSV)</button>
      </div>
      <div id="riskCountNote" class="card-sub" style="margin-bottom:10px;font-weight:600;color:#334155;"></div>
      <table>
        <thead>
          <tr>
            <th>Mã SV</th>
            <th>Họ và tên</th>
            <th>Lớp / Khóa</th>
            <th>Mức nguy cơ</th>
            <th class="num">Vắng CC</th>
            <th>Tình trạng hồ sơ</th>
            <th>Nguyên nhân cảnh báo</th>
          </tr>
        </thead>
        <tbody id="riskTableBody"></tbody>
      </table>
    </div>
  </section>

  <footer class="footer">
    <div><strong>Rikkei Education</strong> · Phòng Quản lý Chất lượng Đào tạo — Nhánh Hệ Dài hạn PTIT</div>
    <div>Ngưỡng cảnh báo: Xanh &lt; 10% · Vàng 10%–20% · Đỏ &gt; 20% · Cập nhật ngày {updated_str}</div>
  </footer>
</main>

<script>
const CH = {chart_payload};
const STUDENTS = {students_json};

const CHARTS = [];

// Chuyển tab mượt mà & tự động resize biểu đồ trong tab vừa mở
document.querySelectorAll('.tab-btn').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.tab).classList.add('active');
    requestAnimationFrame(() => {{
      CHARTS.forEach(c => {{ try {{ c.resize(); }} catch (e) {{}} }});
    }});
  }});
}});

// Lọc bảng Báo cáo ngày (Tab 03)
let dailyCohort = 'ALL', dailyMajor = 'ALL';
function filterDaily() {{
  document.querySelectorAll('#tblDaily tbody tr').forEach(tr => {{
    const okC = dailyCohort === 'ALL' || tr.dataset.cohort === dailyCohort;
    const okM = dailyMajor === 'ALL' || tr.dataset.major === dailyMajor;
    tr.style.display = (okC && okM) ? '' : 'none';
  }});
}}
document.querySelectorAll('[data-daily-cohort]').forEach(b => {{
  b.addEventListener('click', () => {{
    document.querySelectorAll('[data-daily-cohort]').forEach(x => x.classList.remove('active'));
    b.classList.add('active'); dailyCohort = b.dataset.dailyCohort; filterDaily();
  }});
}});
document.querySelectorAll('[data-daily-major]').forEach(b => {{
  b.addEventListener('click', () => {{
    document.querySelectorAll('[data-daily-major]').forEach(x => x.classList.remove('active'));
    b.classList.add('active'); dailyMajor = b.dataset.dailyMajor; filterDaily();
  }});
}});

// Lọc bảng Dự báo qua môn 20 lớp (Tab 04)
let fcCohort = 'ALL', fcMajor = 'ALL';
function filterForecast() {{
  document.querySelectorAll('#tblForecast tbody tr').forEach(tr => {{
    const okC = fcCohort === 'ALL' || tr.dataset.cohort === fcCohort;
    const okM = fcMajor === 'ALL' || tr.dataset.major === fcMajor;
    tr.style.display = (okC && okM) ? '' : 'none';
  }});
}}
document.querySelectorAll('[data-fc-cohort]').forEach(b => {{
  b.addEventListener('click', () => {{
    document.querySelectorAll('[data-fc-cohort]').forEach(x => x.classList.remove('active'));
    b.classList.add('active'); fcCohort = b.dataset.fcCohort; filterForecast();
  }});
}});
document.querySelectorAll('[data-fc-major]').forEach(b => {{
  b.addEventListener('click', () => {{
    document.querySelectorAll('[data-fc-major]').forEach(x => x.classList.remove('active'));
    b.classList.add('active'); fcMajor = b.dataset.fcMajor; filterForecast();
  }});
}});

// Lọc & Xuất CSV Danh sách từng sinh viên (Tab 04)
let currentFiltered = [];
function esc(s) {{
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}}
function renderRiskTable() {{
  const coh = document.getElementById('fRiskCohort').value;
  const cmp = document.getElementById('fRiskCampus').value;
  const cls = document.getElementById('fRiskClass').value;
  const tier = document.getElementById('fRiskTier').value;
  const q = document.getElementById('fRiskSearch').value.trim().toLowerCase();

  currentFiltered = STUDENTS.filter(s => {{
    if (coh !== 'ALL' && s.cohort !== coh) return false;
    if (cmp !== 'ALL' && s.campus !== cmp) return false;
    if (cls !== 'ALL' && s.className !== cls) return false;
    if (tier === 'RED_AMBER' && s.riskTier === 'GREEN') return false;
    if (tier !== 'ALL' && tier !== 'RED_AMBER' && s.riskTier !== tier) return false;
    if (q && !(s.fullName.toLowerCase().includes(q) || s.code.toLowerCase().includes(q) || s.className.toLowerCase().includes(q))) return false;
    return true;
  }});

  const shown = currentFiltered.slice(0, 150);
  document.getElementById('riskCountNote').textContent =
    `Hiển thị ${{shown.length}} / ${{currentFiltered.length.toLocaleString('vi-VN')}} sinh viên khớp bộ lọc` +
    (currentFiltered.length > 150 ? ' (bấm Xuất Excel để tải đủ toàn bộ danh sách)' : '');

  const tbody = document.getElementById('riskTableBody');
  tbody.innerHTML = shown.map(s => {{
    const pCls = s.riskTier === 'RED' ? 'pill-red' : (s.riskTier === 'AMBER' ? 'pill-amber' : 'pill-green');
    return `<tr>
      <td><strong>${{esc(s.code)}}</strong></td>
      <td><strong>${{esc(s.fullName)}}</strong></td>
      <td>${{esc(s.className)}}<div class="cell-sub">${{esc(s.cohort)}} · ${{esc(s.campus)}} · ${{esc(s.courseCode)}}</div></td>
      <td><span class="pill ${{pCls}}">${{esc(s.riskLabel)}}</span></td>
      <td class="num">${{s.currAbs.toFixed(1)}}%</td>
      <td>${{esc(s.masterStatus)}}</td>
      <td>${{esc(s.reasons)}}</td>
    </tr>`;
  }}).join('');
}}

['fRiskCohort','fRiskCampus','fRiskClass','fRiskTier'].forEach(id => {{
  document.getElementById(id).addEventListener('change', renderRiskTable);
}});
document.getElementById('fRiskSearch').addEventListener('input', renderRiskTable);

document.getElementById('btnExportCsv').addEventListener('click', () => {{
  const headers = ['Mã SV','Họ và tên','Khóa','Cơ sở','Lớp','Môn hiện hành','Mức nguy cơ','Vắng CC (%)','Tình trạng hồ sơ','Nguyên nhân cảnh báo'];
  const rows = currentFiltered.map(s => [
    s.code, s.fullName, s.cohort, s.campus, s.className, s.courseCode,
    s.riskLabel, s.currAbs.toFixed(1), s.masterStatus, s.reasons
  ].map(v => '"' + String(v || '').replace(/"/g, '""') + '"').join(','));
  const csv = '\\uFEFF' + headers.join(',') + '\\r\\n' + rows.join('\\r\\n');
  const blob = new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'Danh_Sach_Sinh_Vien_Nguy_Co_PTIT.csv';
  a.click();
}});

function initCharts() {{
  renderRiskTable();
  if (typeof Chart === 'undefined') return;
  Chart.defaults.font.family = "'Be Vietnam Pro', sans-serif";
  Chart.defaults.color = '#334155';

  CHARTS.push(new Chart(document.getElementById('chPtitCohortStatus'), {{
    type: 'bar',
    data: {{ labels: CH.cohortStatus.labels, datasets: CH.cohortStatus.datasets }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ x: {{ stacked: true, grid: {{ display: false }} }}, y: {{ stacked: true, grid: {{ color: '#F1F5F9' }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 10, padding: 10, font: {{ size: 11.5 }} }} }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chPtitRiskOverview'), {{
    type: 'bar',
    data: {{
      labels: CH.riskByCohort.labels,
      datasets: [
        {{ label: 'An toàn (Xanh)', data: CH.riskByCohort.green, backgroundColor: '#15803D', borderRadius: 5 }},
        {{ label: 'Cần kèm sát (Vàng)', data: CH.riskByCohort.amber, backgroundColor: '#D97706', borderRadius: 5 }},
        {{ label: 'Nguy cơ rất cao (Đỏ)', data: CH.riskByCohort.red, backgroundColor: '#BC2228', borderRadius: 5 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ grid: {{ color: '#F1F5F9' }} }}, x: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 11, padding: 12 }} }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chK24Skills'), {{
    type: 'bar',
    data: {{
      labels: CH.k24Skills.labels,
      datasets: [
        {{ label: 'Frontend', data: CH.k24Skills.fe, backgroundColor: '#10B981', borderRadius: 4 }},
        {{ label: 'DB + BE', data: CH.k24Skills.be, backgroundColor: '#2563EB', borderRadius: 4 }},
        {{ label: 'DevOps', data: CH.k24Skills.do, backgroundColor: '#F59E0B', borderRadius: 4 }},
        {{ label: 'Applied AI', data: CH.k24Skills.ai, backgroundColor: '#8B5CF6', borderRadius: 4 }},
        {{ type: 'line', label: 'TB Đạt lớp (%)', data: CH.k24Skills.passAvg, borderColor: '#BC2228', backgroundColor: '#BC2228', borderWidth: 2.5, tension: 0.25, pointRadius: 4 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ min: 0, max: 100, grid: {{ color: '#F1F5F9' }}, ticks: {{ callback: v => v + '%' }} }}, x: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 10, padding: 10, font: {{ size: 11.5 }} }} }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chK24BeforeAfter'), {{
    type: 'bar',
    data: {{
      labels: CH.k24BeforeAfter.labels,
      datasets: [
        {{ label: 'Trước PV (Chấm tự động)', data: CH.k24BeforeAfter.beforePct, backgroundColor: '#93C5FD', borderRadius: 5 }},
        {{ label: 'Sau PV trực tiếp (Giảng viên)', data: CH.k24BeforeAfter.afterPct, backgroundColor: '#BC2228', borderRadius: 5 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ min: 0, max: 80, grid: {{ color: '#F1F5F9' }}, ticks: {{ callback: v => v + '%' }} }}, x: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 11, padding: 12 }} }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chK24Tracks'), {{
    type: 'bar',
    data: {{
      labels: CH.k24Tracks.labels,
      datasets: [
        {{ label: 'Junior thực chất', data: CH.k24Tracks.junior, backgroundColor: '#15803D' }},
        {{ label: 'Fresher chủ lực', data: CH.k24Tracks.fresher, backgroundColor: '#2563EB' }},
        {{ label: 'Intern', data: CH.k24Tracks.intern, backgroundColor: '#F59E0B' }},
        {{ label: 'Intern-', data: CH.k24Tracks.internM, backgroundColor: '#BC2228' }},
        {{ label: 'Chưa đánh giá', data: CH.k24Tracks.ungraded, backgroundColor: '#94A3B8' }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, indexAxis: 'y',
      scales: {{ x: {{ stacked: true, grid: {{ color: '#F1F5F9' }} }}, y: {{ stacked: true, grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 10, padding: 10, font: {{ size: 11.5 }} }} }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chDailyCntt'), {{
    type: 'bar',
    data: {{
      labels: CH.dailyCntt.labels,
      datasets: [{{ label: 'Tỷ lệ Đủ ĐK thi (%)', data: CH.dailyCntt.values, backgroundColor: ['#64748B','#F59E0B','#2563EB','#15803D'], borderRadius: 6, maxBarThickness: 52 }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ min: 60, max: 100, grid: {{ color: '#F1F5F9' }}, ticks: {{ callback: v => v + '%' }} }}, x: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ display: false }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chDailyQtkd'), {{
    type: 'bar',
    data: {{
      labels: CH.dailyQtkd.labels,
      datasets: [{{ label: 'Tỷ lệ Đủ ĐK thi (%)', data: CH.dailyQtkd.values, backgroundColor: ['#64748B','#2563EB','#15803D'], borderRadius: 6, maxBarThickness: 52 }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ min: 60, max: 100, grid: {{ color: '#F1F5F9' }}, ticks: {{ callback: v => v + '%' }} }}, x: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ display: false }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chClassForecast'), {{
    type: 'bar',
    data: {{
      labels: CH.classForecast.labels,
      datasets: [
        {{ label: 'An toàn (Xanh)', data: CH.classForecast.green, backgroundColor: '#15803D' }},
        {{ label: 'Cần kèm sát (Vàng)', data: CH.classForecast.amber, backgroundColor: '#D97706' }},
        {{ label: 'Nguy cơ rất cao (Đỏ)', data: CH.classForecast.red, backgroundColor: '#BC2228' }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, indexAxis: 'y',
      scales: {{ x: {{ stacked: true, grid: {{ color: '#F1F5F9' }} }}, y: {{ stacked: true, grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 11, padding: 12 }} }} }}
    }}
  }}));
}}

if (document.fonts && document.fonts.ready) {{
  document.fonts.ready.then(initCharts);
}} else {{
  window.addEventListener('DOMContentLoaded', initCharts);
}}
</script>
</body>
</html>
"""
    PTIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    PTIT_OUT.write_text(html_out, encoding="utf-8-sig")
    print(f"✅ Đã dựng Báo cáo Hệ Dài hạn PTIT -> {PTIT_OUT} ({PTIT_OUT.stat().st_size:,} bytes)")
    print(f"   KS25 & KS26 ({risk['totalStudents']} SV): An toàn {rs['green']} ({rs['greenPct']}%) | Cần kèm {rs['amber']} ({rs['amberPct']}%) | Nguy cơ cao {rs['red']} ({rs['redPct']}%) | Dự báo qua môn {rs['passForecastPct']}%")
    return PTIT_OUT


if __name__ == "__main__":
    build_ptit_portal()
