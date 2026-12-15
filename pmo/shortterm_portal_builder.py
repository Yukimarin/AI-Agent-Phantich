"""BÁO CÁO RIÊNG HỆ NGẮN HẠN — DASHBOARD PHỄU 3 TẦNG & TÁCH RÕ TỪNG KHÓA HỌC.

Xuất file rời `output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/02_He_Ngan_Han.html`
liên kết 2 chiều với Trang Toàn cảnh `00_Cong_Bao_Cao_QLDT.html`:
- 01 · Dashboard Hệ Ngắn hạn (Phễu 3 tầng: Sức khỏe & Ma trận tách riêng từng khóa · Chẩn đoán Vấn đề · Kế hoạch Hành động)
- 02 · Hồ sơ Chi tiết Từng Khóa học (chọn từng khóa độc lập xem sức khỏe, quy mô Master & danh sách lớp)
- 03 · Theo dõi 26 Lớp Đang mở (lọc theo Khóa · Cơ sở · Mức cảnh báo Đỏ/Vàng/Xanh + xuất Excel CSV)
- 04 · Hoạt động & Tải Giảng dạy 19 Mentor
"""
from __future__ import annotations

import html
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

from pmo.config import OUTPUT_DIR, ROOT
from pmo.overview_builder import GROUP_META, MASTER_XLSX, _map_status_group, load_master_roster
from pmo.ui_theme import FONT_LINK, RIKKEI_LOGO_SVG

ST_OUT = OUTPUT_DIR / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "HTML_Dashboards" / "02_He_Ngan_Han.html"


def _classify_lms_course(class_name: str, course_code: str = "") -> str:
    """Phân loại tách rõ từng khóa học độc lập từ mã lớp LMS Hệ Ngắn hạn."""
    u = f"{class_name} {course_code}".upper()
    if u.startswith("JB-IOC") or "JB-IOC" in u:
        return "IT Java Backend"
    if u.startswith("BRSE-PTON-NI") or "NI2" in u:
        return "BrSE Non-IT"
    if u.startswith("BRSE"):
        return "BrSE"
    if u.startswith("TSU-"):
        return "IT Tsubasa"
    if u.startswith("BA-"):
        return "Business Analyst (BA)"
    if u.startswith("JS-"):
        return "Fullstack JavaScript"
    if u.startswith("TES-"):
        return "Software Testing (Tester)"
    if u.startswith("AI-SDLC"):
        return "AI-Driven SDLC"
    if u.startswith("FE-"):
        return "Frontend (FE)"
    return "Khóa ngắn hạn khác"


def _normalize_master_course(loai: str) -> str:
    """Chuẩn hóa tên khóa trong File Master để khớp 1-1 với các khóa đang mở trên LMS."""
    s = loai.strip()
    mapping = {
        "BA": "Business Analyst (BA)",
        "BrSE NonIT": "BrSE Non-IT",
        "BrSE": "BrSE",
        "IT Java Backend": "IT Java Backend",
        "IT Fullstack JavaScript": "Fullstack JavaScript",
        "IT Tsubasa": "IT Tsubasa",
        "IT Tsubasa Plus": "IT Tsubasa Plus",
        "Tester": "Software Testing (Tester)",
        "AI Driven": "AI-Driven SDLC",
        "Data Analyst": "Data Analyst",
        "Data Engineer": "Data Engineer",
        "Embedded": "Embedded System",
        "AI Engineer": "AI Engineer",
        "PTDL - Power BI": "Power BI",
        "Power BI": "Power BI",
        "Network Security": "An toàn Thông tin (Network Security)",
        "Full Time": "Lập trình Full-Time (Khóa cũ)",
        "Part Time": "Lập trình Part-Time (Khóa cũ)",
        "Fukuoka": "Chương trình Fukuoka (Khóa cũ)",
        "IT Fresher": "IT Fresher (Khóa cũ)",
    }
    if s in mapping:
        return mapping[s]
    if s.upper().startswith("XUEBA"):
        return "Tiếng Trung XUEBA"
    if s.upper().startswith("IOC"):
        return "Chương trình IOC"
    return s or "Khác"


def _load_master_per_course() -> dict[str, Counter[str]]:
    """Đọc số liệu Đã nhập học tách riêng từng khóa ngắn hạn từ File Master."""
    by_course: dict[str, Counter[str]] = defaultdict(Counter)
    if not MASTER_XLSX.exists():
        return by_course
    wb = openpyxl.load_workbook(MASTER_XLSX, read_only=True, data_only=True)
    ws = wb["Student"]
    ws.reset_dimensions()
    rows = list(ws.iter_rows(values_only=True))
    hdrs = [str(x or "").strip() for x in rows[0]]
    idx = {h: i for i, h in enumerate(hdrs)}

    def _g(r, k: str) -> str:
        i = idx.get(k, -1)
        return str(r[i]).strip() if 0 <= i < len(r) and r[i] is not None else ""

    for r in rows[1:]:
        if _g(r, "Tình trạng nhập học") != "Đã nhập học":
            continue
        loai = _g(r, "Loại hình khóa học")
        if "PTIT" in loai.upper():
            continue
        cname = _normalize_master_course(loai)
        grp = _map_status_group(_g(r, "Tình trạng học viên"))
        by_course[cname][grp] += 1
    wb.close()
    return by_course


def _pct(num: int, den: int) -> float:
    return round(num * 100.0 / den, 1) if den > 0 else 0.0


def _traffic_pill(val: float | None) -> str:
    if val is None:
        return '<span class="pill pill-muted">—</span>'
    cls = "pill-green" if val < 10 else ("pill-amber" if val <= 20 else "pill-red")
    return f'<span class="pill {cls}">{val:.1f}%</span>'


def build_shortterm_portal() -> Path:
    from pmo.portal_builder import _load_portal_data

    pdata = _load_portal_data()
    master = load_master_roster()
    st_lms = pdata.get("shortterm") or {}
    st_health = pdata["shorttermHealth"]

    master_by_course = _load_master_per_course()

    # Gắn nhãn từng khóa độc lập cho 26 lớp đang mở
    classes_enriched = []
    lms_by_course: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in st_lms.get("classes", []):
        cname = _classify_lms_course(c["className"], c.get("courseCode", ""))
        cc_p = round(float(c["cc"]["percent"]), 1) if c.get("cc") else None
        bt_p = round(float(c["bt"]["percent"]), 1) if c.get("bt") else None
        el_p = round(float(c["el"]["percent"]), 1) if c.get("el") else None
        if not c.get("lmsMatched"):
            tier, tier_lbl = "MUTED", "Theo dõi TKB"
        elif (cc_p or 0) > 20 or (bt_p or 0) > 20:
            tier, tier_lbl = "RED", "Cần lưu ý khẩn"
        elif (cc_p or 0) >= 10 or (bt_p or 0) >= 10:
            tier, tier_lbl = "AMBER", "Cần đôn đốc"
        else:
            tier, tier_lbl = "GREEN", "Ổn định"
        item = {
            "course": cname,
            "className": c["className"],
            "branch": c.get("branch") or "Hà Nội",
            "mentor": c.get("mentorName") or c.get("allMentors") or "—",
            "sessions": int(c.get("sessions") or 0),
            "hours": round(float(c.get("hours") or 0), 1),
            "lmsMatched": bool(c.get("lmsMatched")),
            "moduleCode": c.get("courseCode") or "",
            "moduleName": c.get("courseName") or "",
            "students": int(c.get("totalStudents") or 0),
            "cc": cc_p,
            "bt": bt_p,
            "el": el_p,
            "tier": tier,
            "tierLabel": tier_lbl,
        }
        classes_enriched.append(item)
        lms_by_course[cname].append(item)

    # Xây Ma trận Sức khỏe tách riêng TỪNG KHÓA HỌC (gồm toàn bộ khóa đang mở LMS + các khóa quy mô lớn >=15 HV trên Master)
    all_course_names = sorted(
        set(lms_by_course.keys()) | {k for k, cnt in master_by_course.items() if sum(cnt.values()) >= 15}
    )

    course_matrix: list[dict[str, Any]] = []
    for cname in all_course_names:
        m_cnt = master_by_course.get(cname, Counter())
        m_tot = sum(m_cnt.values())
        m_active = m_cnt.get("DANG_HOC", 0)
        m_grad = m_cnt.get("TOT_NGHIEP", 0)
        m_drop = m_cnt.get("BO_HOC", 0) + m_cnt.get("DINH_CHI", 0)
        m_res = m_cnt.get("BAO_LUU", 0)
        m_unfin = m_cnt.get("CHUA_DU_DK", 0)

        cls_arr = lms_by_course.get(cname, [])
        lms_arr = [x for x in cls_arr if x["lmsMatched"]]
        avg_cc = round(sum(x["cc"] for x in lms_arr) / len(lms_arr), 1) if lms_arr else None
        avg_bt = round(sum(x["bt"] for x in lms_arr) / len(lms_arr), 1) if lms_arr else None
        red_cls = sum(1 for x in lms_arr if x["tier"] == "RED")

        # Xếp mức sức khỏe cho từng khóa độc lập
        if lms_arr:
            if (avg_cc or 0) > 20 or (avg_bt or 0) > 20:
                status_tier, status_lbl, sort_p = "RED", "Báo động", 0
            elif (avg_cc or 0) >= 10 or (avg_bt or 0) >= 10:
                status_tier, status_lbl, sort_p = "AMBER", "Cần đôn đốc", 1
            else:
                status_tier, status_lbl, sort_p = "GREEN", "Ổn định", 2
        elif cls_arr:
            status_tier, status_lbl, sort_p = "MUTED", "Theo dõi TKB", 3
        else:
            drop_pct = _pct(m_drop, m_tot)
            if m_active > 0:
                status_tier, status_lbl, sort_p = ("AMBER" if drop_pct > 15 else "GREEN"), ("Đang triển khai" if drop_pct <= 15 else "Lưu ý nghỉ học"), 4
            else:
                status_tier, status_lbl, sort_p = "MUTED", "Khóa lịch sử", 5

        course_matrix.append({
            "course": cname,
            "activeClasses": len(cls_arr),
            "lmsClasses": len(lms_arr),
            "activeLmsStudents": sum(x["students"] for x in cls_arr),
            "sessions": sum(x["sessions"] for x in cls_arr),
            "avgCc": avg_cc,
            "avgBt": avg_bt,
            "redClasses": red_cls,
            "masterTotal": m_tot,
            "masterActive": m_active,
            "masterGrad": m_grad,
            "masterDrop": m_drop,
            "masterDropPct": _pct(m_drop, m_tot),
            "masterReserve": m_res,
            "masterUnfin": m_unfin,
            "tier": status_tier,
            "tierLabel": status_lbl,
            "sortP": sort_p,
        })

    course_matrix.sort(key=lambda x: (x["sortP"], -(x["avgCc"] or 0), -x["activeClasses"], -x["masterTotal"]))

    # Thống kê nhanh 26 lớp đang mở
    cnt_red = sum(1 for x in classes_enriched if x["tier"] == "RED")
    cnt_amb = sum(1 for x in classes_enriched if x["tier"] == "AMBER")
    cnt_grn = sum(1 for x in classes_enriched if x["tier"] == "GREEN")
    cnt_mut = sum(1 for x in classes_enriched if x["tier"] == "MUTED")

    total_st_master = master["shorttermTotal"]
    g_st = master["groupCounts"]["shortterm"]

    # Bảng Ma trận Từng Khóa trên Tab 01 (tách 2 nhóm trực quan: Khóa đang mở lớp TKB/LMS lên trước, khóa khác phía dưới)
    course_rows_html = []
    for cm in course_matrix:
        t_cls = {"RED": "pill-red", "AMBER": "pill-amber", "GREEN": "pill-green"}.get(cm["tier"], "pill-muted")
        cls_badge = f"<strong>{cm['activeClasses']} lớp</strong> ({cm['activeLmsStudents']} HV)" if cm["activeClasses"] else '<span class="muted">—</span>'
        course_rows_html.append(
            f"""<tr>
              <td><strong>{html.escape(cm['course'])}</strong></td>
              <td class="num">{cls_badge}</td>
              <td class="num">{_traffic_pill(cm['avgCc'])}</td>
              <td class="num">{_traffic_pill(cm['avgBt'])}</td>
              <td class="num"><strong>{cm['masterTotal']:,}</strong></td>
              <td class="num" style="color:#15803D;font-weight:600;">{cm['masterActive']:,}</td>
              <td class="num" style="color:#0369A1;">{cm['masterGrad']:,}</td>
              <td class="num">{_traffic_pill(cm['masterDropPct']) if cm['masterTotal'] else '<span class="muted">—</span>'}</td>
              <td><span class="pill {t_cls}">{cm['tierLabel']}</span></td>
              <td class="num"><button class="mini-btn" type="button" onclick="openCourseDetail({json.dumps(cm['course'], ensure_ascii=False)})">Chi tiết &rarr;</button></td>
            </tr>"""
        )

    # Đọc Kế hoạch Hành động từ config/action_plan.json (Tầng 3)
    ap_path = ROOT / "config" / "action_plan.json"
    ap_items = json.loads(ap_path.read_text(encoding="utf-8")).get("shortterm", []) if ap_path.exists() else []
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

    # Bảng 19 Mentor (Tab 04)
    mentors = st_lms.get("mentors") or []
    mentor_rows_html = []
    for idx_m, m in enumerate(mentors, 1):
        hrs = float(m.get("hours") or 0)
        load_cls = "pill-red" if hrs >= 35 else ("pill-amber" if hrs >= 20 else "pill-green")
        load_lbl = "Tải cao" if hrs >= 35 else ("Trung bình" if hrs >= 20 else "Ổn định")
        mentor_rows_html.append(
            f"""<tr>
              <td class="num muted">{idx_m}</td>
              <td><strong>{html.escape(str(m.get('name') or ''))}</strong></td>
              <td>{html.escape(str(m.get('branch') or 'Hà Nội'))}</td>
              <td class="num">{m.get('classCount', 0)}</td>
              <td class="num">{m.get('sessions', 0)}</td>
              <td class="num"><strong>{hrs:.1f} giờ</strong></td>
              <td><span class="pill {load_cls}">{load_lbl}</span></td>
            </tr>"""
        )

    # Dữ liệu biểu đồ
    lms_courses_chart = [x for x in course_matrix if x["lmsClasses"] > 0]
    donut_labels, donut_vals, donut_colors = [], [], []
    for key, lbl, fg, _, _ in GROUP_META:
        v = g_st.get(key, 0)
        if v > 0:
            donut_labels.append(lbl); donut_vals.append(v); donut_colors.append(fg)

    top_mentors = mentors[:12]
    chart_payload = json.dumps(
        {
            "courseCcBt": {
                "labels": [x["course"] for x in lms_courses_chart],
                "cc": [x["avgCc"] or 0 for x in lms_courses_chart],
                "bt": [x["avgBt"] or 0 for x in lms_courses_chart],
            },
            "masterStatus": {"labels": donut_labels, "values": donut_vals, "colors": donut_colors},
            "mentors": {
                "labels": [str(m.get("name") or "") for m in top_mentors],
                "hours": [float(m.get("hours") or 0) for m in top_mentors],
                "sessions": [int(m.get("sessions") or 0) for m in top_mentors],
            },
        },
        ensure_ascii=False,
    )

    course_opts_html = "\n".join(
        f'<option value="{html.escape(c["course"])}">{html.escape(c["course"])} ({c["activeClasses"]} lớp mở · {c["masterTotal"]:,} HV)</option>'
        for c in course_matrix
    )
    active_course_opts_html = "\n".join(
        f'<option value="{html.escape(c["course"])}">{html.escape(c["course"])}</option>'
        for c in course_matrix if c["activeClasses"] > 0
    )

    courses_json = json.dumps(course_matrix, ensure_ascii=False)
    classes_json = json.dumps(classes_enriched, ensure_ascii=False)
    updated_str = datetime.now().strftime("%d/%m/%Y")

    html_out = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Hệ Ngắn hạn — Dashboard &amp; Báo cáo Chất lượng từng Khóa học | Rikkei Education</title>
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
  background: #EFF6FF; color: #1D4ED8; border: 1px solid #BFDBFE;
}}

.tabbar {{ background: #FFFFFF; border-bottom: 1px solid var(--line); }}
.tabbar-inner {{ max-width: 1340px; margin: 0 auto; padding: 0 24px; display: flex; gap: 6px; flex-wrap: wrap; }}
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
  background: linear-gradient(135deg, #1E3A8A 0%, #1D4ED8 100%);
  color: #FFFFFF; border-radius: 16px; padding: 20px 26px; margin-bottom: 16px;
  display: flex; align-items: center; justify-content: space-between; gap: 20px; flex-wrap: wrap;
  box-shadow: 0 6px 20px rgba(29, 78, 216, 0.18);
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
.chart-box {{ position: relative; height: 280px; width: 100%; }}
.chart-box-tall {{ position: relative; height: 340px; width: 100%; }}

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

.pill {{ display: inline-block; font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }}
.pill-green {{ background: #DCFCE7; color: #15803D; }}
.pill-amber {{ background: #FEF3C7; color: #B45309; }}
.pill-red {{ background: #FEE2E2; color: #BC2228; }}
.pill-muted {{ background: #F1F5F9; color: #64748B; }}

.mini-btn {{
  padding: 4px 10px; border-radius: 8px; border: 1px solid var(--line);
  background: #F8FAFC; color: var(--ink-2); font-family: inherit; font-size: 12px; font-weight: 600; cursor: pointer;
}}
.mini-btn:hover {{ background: var(--brand-soft); color: var(--brand); border-color: #FECACA; }}

.cause-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }}
@media (max-width: 1020px) {{ .cause-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
@media (max-width: 600px) {{ .cause-grid {{ grid-template-columns: 1fr; }} }}
.cause-card {{ background: #FFFFFF; border: 1px solid var(--line); border-top: 3px solid var(--brand); border-radius: 12px; padding: 14px 16px; }}
.cause-top {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 6px; }}
.cause-pct {{ font-size: 22px; font-weight: 700; color: var(--brand); }}
.cause-cnt {{ font-size: 11.5px; font-weight: 600; color: var(--muted); }}
.cause-title {{ font-size: 13.5px; font-weight: 700; color: var(--ink); margin-bottom: 4px; }}
.cause-desc {{ font-size: 12px; color: var(--muted); line-height: 1.45; }}

.filter-bar {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 14px; }}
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
        <h1 class="page-title">Hệ Ngắn hạn — Quản lý Chất lượng theo Từng Khóa học</h1>
        <p class="page-sub">Báo cáo riêng dành cho Ban Giám đốc &amp; Trưởng hệ Ngắn hạn (tách rõ từng khóa đào tạo)</p>
      </div>
    </div>
    <span class="meta-pill">Cập nhật: {updated_str}</span>
  </div>
</header>

<nav class="tabbar" aria-label="Phân hệ báo cáo Hệ Ngắn hạn">
  <div class="tabbar-inner">
    <button class="tab-btn active" data-tab="tab-dash">01 · Dashboard Hệ Ngắn hạn (3 Tầng)</button>
    <button class="tab-btn" data-tab="tab-course">02 · Hồ sơ Chi tiết Từng Khóa học</button>
    <button class="tab-btn" data-tab="tab-classes">03 · Theo dõi 26 Lớp Đang mở</button>
    <button class="tab-btn" data-tab="tab-mentors">04 · Hoạt động 19 Mentor</button>
  </div>
</nav>

<main class="container">

  <!-- TAB 01: DASHBOARD 3 TẦNG HỌP BAN GIÁM ĐỐC -->
  <section id="tab-dash" class="view active">
    <div class="hero-banner">
      <div class="hero-left">
        <div class="lbl">Tầng 01 · Sức khỏe Toàn Hệ Ngắn hạn ({master['shorttermProgramCount']} chương trình)</div>
        <div class="big">{total_st_master:,} học viên đã nhập học</div>
        <div class="sub">Đang theo học: <strong>{g_st.get('DANG_HOC', 0):,} HV ({_pct(g_st.get('DANG_HOC', 0), total_st_master):.1f}%)</strong> · Đã tốt nghiệp: <strong>{g_st.get('TOT_NGHIEP', 0):,} HV ({_pct(g_st.get('TOT_NGHIEP', 0), total_st_master):.1f}%)</strong> · Điểm vận hành: <strong>{st_health['overall']:.1f}/100</strong></div>
      </div>
      <div class="hero-split">
        <div class="split-pill">
          <div class="sp-lbl">Lớp đang mở (T11–T12)</div>
          <div class="sp-val">{st_lms.get('totalActiveClasses', 0)} lớp · {st_lms.get('lmsMatchedClasses', 0)} LMS</div>
        </div>
        <div class="split-pill">
          <div class="sp-lbl">Đội ngũ Mentor</div>
          <div class="sp-val">{st_lms.get('totalMentors', 0)} Mentor · {st_lms.get('totalSessions', 0)} buổi</div>
        </div>
      </div>
    </div>

    <div class="kpi-grid-4">
      <div class="kpi-card" style="border-top:3px solid #BC2228;">
        <div class="kpi-label">Lớp Báo động (Đỏ &gt;20%)</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#BC2228;">{cnt_red} lớp</span><span class="kpi-pct pill-red">{_pct(cnt_red, len(classes_enriched)):.1f}%</span></div>
        <div class="kpi-sub">Vắng CC hoặc thiếu bài tập vượt 20%</div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #B45309;">
        <div class="kpi-label">Lớp Cần đôn đốc (Vàng 10–20%)</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#B45309;">{cnt_amb} lớp</span><span class="kpi-pct pill-amber">{_pct(cnt_amb, len(classes_enriched)):.1f}%</span></div>
        <div class="kpi-sub">Cần nhắc chuyên cần &amp; tiến độ bài tập</div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #15803D;">
        <div class="kpi-label">Lớp Ổn định (Xanh &lt;10%)</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#15803D;">{cnt_grn} lớp</span><span class="kpi-pct pill-green">{_pct(cnt_grn, len(classes_enriched)):.1f}%</span></div>
        <div class="kpi-sub">Tập trung ở BrSE, BA mới &amp; Fullstack JS</div>
      </div>
      <div class="kpi-card" style="border-top:3px solid #64748B;">
        <div class="kpi-label">Chưa đối khớp LMS</div>
        <div class="kpi-main"><span class="kpi-num" style="color:#475569;">{cnt_mut} lớp</span><span class="kpi-pct pill-muted">FE-K5 · FE-K6</span></div>
        <div class="kpi-sub">Có trong TKB nhưng chưa có mã lớp LMS</div>
      </div>
    </div>

    <div class="card">
      <h3 class="card-title">Ma trận Sức khỏe Tách riêng Từng Khóa học Hệ Ngắn hạn</h3>
      <p class="card-sub">Xếp hạng ưu tiên từ các khóa đang cảnh báo cao nhất lên đầu · Bấm <strong>Chi tiết &rarr;</strong> để xem trọn hồ sơ và danh sách lớp của riêng khóa đó</p>
      <table>
        <thead>
          <tr>
            <th>Khóa học (Tách riêng)</th>
            <th class="num">Lớp đang mở</th>
            <th class="num">Vắng CC TB</th>
            <th class="num">Thiếu BT TB</th>
            <th class="num">Tổng HV (Master)</th>
            <th class="num">Đang học</th>
            <th class="num">Đã TN</th>
            <th class="num">Tỷ lệ nghỉ</th>
            <th>Sức khỏe</th>
            <th class="num">Xem sâu</th>
          </tr>
        </thead>
        <tbody>
          {''.join(course_rows_html)}
        </tbody>
      </table>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 class="card-title">So sánh Vắng Chuyên cần &amp; Thiếu Bài tập theo Từng Khóa đang mở</h3>
        <p class="card-sub">Tỷ lệ phần trăm trung bình trên các lớp đối khớp LMS của từng khóa học</p>
        <div class="chart-box"><canvas id="chStCourseCcBt"></canvas></div>
      </div>
      <div class="card">
        <h3 class="card-title">Cơ cấu Tình trạng Học vụ Toàn Hệ Ngắn hạn ({total_st_master:,} HV)</h3>
        <p class="card-sub">Đối soát chuẩn từ Hồ sơ Học viên Rikkei Education</p>
        <div class="chart-box"><canvas id="chStMasterStatus"></canvas></div>
      </div>
    </div>

    <!-- TẦNG 2: CHẨN ĐOÁN VẤN ĐỀ -->
    <div class="section-header" style="margin-top:18px;">
      <div class="section-eyebrow">Tầng 02 · Chẩn đoán Trọng tâm</div>
      <h2 class="section-title">Vấn đề của Hệ Ngắn hạn Đang Nằm ở Khóa Nào?</h2>
      <p class="section-desc">4 điểm nghẽn cụ thể cần Ban Giám đốc và Trưởng hệ Ngắn hạn ưu tiên xử lý ngay trong tuần.</p>
    </div>
    <div class="cause-grid">
      <div class="cause-card">
        <div class="cause-top"><span class="cause-pct">6/6 lớp</span><span class="cause-cnt">IT Java Backend</span></div>
        <div class="cause-title">Toàn bộ lớp Java Backend báo đỏ</div>
        <div class="cause-desc">Vắng CC TB 38.8%, thiếu BT 38.2%; 3 lớp JB-IOC (251229, 260316, 260310) thiếu bài tập từ 68% đến 86%.</div>
      </div>
      <div class="cause-card">
        <div class="cause-top"><span class="cause-pct">80.4%</span><span class="cause-cnt">IT Tsubasa</span></div>
        <div class="cause-title">Thiếu bài tập trên LMS rất cao</div>
        <div class="cause-desc">Cả 2 lớp TSU-PTON-JV260428 (79.0%) và JV260327 (81.8%) có tỷ lệ thiếu bài tập cao dù chuyên cần lớp HCM tốt (9.1%).</div>
      </div>
      <div class="cause-card">
        <div class="cause-top"><span class="cause-pct">42–70%</span><span class="cause-cnt">BA &amp; Tester</span></div>
        <div class="cause-title">Vắng chuyên cần cục bộ tăng mạnh</div>
        <div class="cause-desc">BA-PTON260727 vắng 69.6%, TES-PTHB260514 vắng 42.1%, BA-PTON260928 vắng 30.0% — cần rà soát sĩ số thực học.</div>
      </div>
      <div class="cause-card">
        <div class="cause-top"><span class="cause-pct">86 hồ sơ</span><span class="cause-cnt">Độ sạch dữ liệu</span></div>
        <div class="cause-title">Thiếu trạng thái &amp; khảo sát cuối khóa</div>
        <div class="cause-desc">86 hồ sơ Đã nhập học còn trống trạng thái (Embedded 45, XUEBA 18, IOC 17), 2 lớp FE-K5/K6 chưa lên LMS và chưa có khảo sát cuối khóa.</div>
      </div>
    </div>

    <!-- TẦNG 3: KẾ HOẠCH HÀNH ĐỘNG -->
    <div class="card">
      <div class="section-eyebrow">Tầng 03 · Kế hoạch Hành động trình Ban Giám đốc</div>
      <h3 class="card-title">Giải pháp Cải thiện Chất lượng theo Từng Khóa Ngắn hạn</h3>
      <p class="card-sub">Phân công rõ đầu mối chịu trách nhiệm, chỉ tiêu kiểm soát và thời hạn hoàn thành</p>
      <table>
        <thead>
          <tr>
            <th style="width:18%;">Khóa / Phạm vi</th>
            <th style="width:28%;">Vấn đề trọng tâm</th>
            <th style="width:32%;">Hành động cụ thể &amp; Đầu mối</th>
            <th style="width:22%;">Chỉ tiêu mục tiêu &amp; Hạn</th>
          </tr>
        </thead>
        <tbody>
          {''.join(ap_rows_html)}
        </tbody>
      </table>
    </div>
  </section>

  <!-- TAB 02: HỒ SƠ CHI TIẾT TỪNG KHÓA HỌC -->
  <section id="tab-course" class="view">
    <div class="section-header">
      <div class="section-eyebrow">Phân tích Độc lập Từng Khóa học</div>
      <h2 class="section-title">Hồ sơ Sức khỏe &amp; Danh sách Lớp của Riêng Từng Khóa</h2>
      <p class="section-desc">Chọn 1 khóa học bất kỳ để trả lời ngay câu hỏi của Ban Giám đốc về quy mô, tỷ lệ tốt nghiệp/bỏ học và từng lớp đang chạy của khóa đó.</p>
    </div>

    <div class="card">
      <div class="filter-bar">
        <label for="selCourseDetail" style="font-size:13px;font-weight:700;color:#334155;">Chọn khóa học:</label>
        <select id="selCourseDetail" class="f-select" style="min-width:340px;">
          {course_opts_html}
        </select>
      </div>
      <div id="courseDetailStats" class="kpi-grid-4" style="margin-top:12px;"></div>
      <h3 class="card-title" style="margin-top:8px;">Các Lớp đang Mở của Khóa này</h3>
      <p id="courseClassNote" class="card-sub"></p>
      <table>
        <thead>
          <tr>
            <th>Mã lớp</th>
            <th>Cơ sở</th>
            <th>Học phần hiện hành</th>
            <th>Mentor</th>
            <th class="num">Sĩ số</th>
            <th class="num">Số buổi</th>
            <th class="num">Vắng CC</th>
            <th class="num">Thiếu BT</th>
            <th>Đánh giá</th>
          </tr>
        </thead>
        <tbody id="courseClassBody"></tbody>
      </table>
    </div>
  </section>

  <!-- TAB 03: THEO DÕI 26 LỚP ĐANG MỞ -->
  <section id="tab-classes" class="view">
    <div class="section-header">
      <div class="section-eyebrow">Giám sát Chi tiết · 26 Lớp Đang Hoạt động</div>
      <h2 class="section-title">Danh sách 26 Lớp Hệ Ngắn hạn Theo Khóa &amp; Mức Cảnh báo</h2>
      <p class="section-desc">Ngưỡng cảnh báo: <strong>Xanh &lt; 10%</strong> · <strong>Vàng 10%–20%</strong> · <strong>Đỏ &gt; 20%</strong>. Hỗ trợ lọc nhanh và xuất Excel gửi điều phối viên.</p>
    </div>

    <div class="card">
      <div class="filter-bar">
        <select id="fStCourse" class="f-select">
          <option value="ALL">Tất cả khóa đang mở</option>
          {active_course_opts_html}
        </select>
        <select id="fStBranch" class="f-select">
          <option value="ALL">Tất cả cơ sở</option>
          <option value="Hà Nội">Hà Nội</option>
          <option value="HCM">TP. Hồ Chí Minh</option>
        </select>
        <select id="fStTier" class="f-select">
          <option value="ALL">Tất cả mức cảnh báo (26 lớp)</option>
          <option value="RED">Chỉ lớp Báo động (Đỏ)</option>
          <option value="AMBER">Chỉ lớp Cần đôn đốc (Vàng)</option>
          <option value="GREEN">Chỉ lớp Ổn định (Xanh)</option>
          <option value="MUTED">Chưa đối khớp LMS</option>
        </select>
        <input id="fStSearch" class="f-input" type="text" placeholder="Tìm theo mã lớp hoặc tên Mentor..." />
        <button id="btnExportStCsv" class="export-btn" type="button">Xuất Excel (CSV)</button>
      </div>
      <div id="stCountNote" class="card-sub" style="font-weight:600;color:#334155;"></div>
      <table>
        <thead>
          <tr>
            <th>Khóa học</th>
            <th>Mã lớp</th>
            <th>Cơ sở</th>
            <th>Mentor</th>
            <th class="num">Sĩ số</th>
            <th class="num">Buổi / Giờ</th>
            <th class="num">Vắng CC</th>
            <th class="num">Thiếu BT</th>
            <th>Trạng thái</th>
          </tr>
        </thead>
        <tbody id="stClassBody"></tbody>
      </table>
    </div>
  </section>

  <!-- TAB 04: HOẠT ĐỘNG 19 MENTOR -->
  <section id="tab-mentors" class="view">
    <div class="section-header">
      <div class="section-eyebrow">Đội ngũ Giảng dạy · Hệ Ngắn hạn</div>
      <h2 class="section-title">Hoạt động &amp; Khối lượng Giảng dạy của 19 Mentor</h2>
      <p class="section-desc">Kỳ đối chiếu: {html.escape(str(st_lms.get('periodLabel') or 'Tháng 11/2026'))} · Tổng {st_lms.get('totalSessions', 0)} buổi giảng ({st_lms.get('totalHours', 0)} giờ).</p>
    </div>

    <div class="card">
      <h3 class="card-title">Top 12 Mentor có Khối lượng Giờ giảng Cao nhất</h3>
      <p class="card-sub">Theo dõi phân bổ tải giảng dạy để tránh quá tải làm giảm chất lượng chấm bài và kèm học viên</p>
      <div class="chart-box-tall"><canvas id="chStMentors"></canvas></div>
    </div>

    <div class="card">
      <h3 class="card-title">Bảng Chi tiết 19 Mentor Đang Giảng dạy</h3>
      <table>
        <thead>
          <tr>
            <th class="num">STT</th>
            <th>Họ và tên Mentor</th>
            <th>Cơ sở</th>
            <th class="num">Số lớp</th>
            <th class="num">Số buổi</th>
            <th class="num">Tổng giờ</th>
            <th>Mức tải</th>
          </tr>
        </thead>
        <tbody>
          {''.join(mentor_rows_html)}
        </tbody>
      </table>
    </div>
  </section>

  <footer class="footer">
    <div><strong>Rikkei Education</strong> · Phòng Quản lý Chất lượng Đào tạo — Nhánh Hệ Ngắn hạn</div>
    <div>Ngưỡng cảnh báo: Xanh &lt; 10% · Vàng 10%–20% · Đỏ &gt; 20% · Cập nhật ngày {updated_str}</div>
  </footer>
</main>

<script>
const CH = {chart_payload};
const COURSES = {courses_json};
const CLASSES = {classes_json};
const CHARTS = [];

function esc(s) {{
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}}
function ratePill(v) {{
  if (v === null || v === undefined) return '<span class="pill pill-muted">—</span>';
  const cls = v < 10 ? 'pill-green' : (v <= 20 ? 'pill-amber' : 'pill-red');
  return `<span class="pill ${{cls}}">${{Number(v).toFixed(1)}}%</span>`;
}}
function tierPill(tier, lbl) {{
  const cls = tier === 'RED' ? 'pill-red' : (tier === 'AMBER' ? 'pill-amber' : (tier === 'GREEN' ? 'pill-green' : 'pill-muted'));
  return `<span class="pill ${{cls}}">${{esc(lbl)}}</span>`;
}}

function switchTab(tabId) {{
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tabId));
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === tabId));
  requestAnimationFrame(() => {{
    CHARTS.forEach(c => {{ try {{ c.resize(); }} catch (e) {{}} }});
  }});
}}
document.querySelectorAll('.tab-btn').forEach(btn => {{
  btn.addEventListener('click', () => switchTab(btn.dataset.tab));
}});

function openCourseDetail(courseName) {{
  const sel = document.getElementById('selCourseDetail');
  sel.value = courseName;
  renderCourseDetail();
  switchTab('tab-course');
}}

function renderCourseDetail() {{
  const cname = document.getElementById('selCourseDetail').value;
  const cm = COURSES.find(x => x.course === cname) || COURSES[0];
  if (!cm) return;
  const subCls = CLASSES.filter(x => x.course === cm.course);

  document.getElementById('courseDetailStats').innerHTML = `
    <div class="kpi-card" style="border-top:3px solid #1D4ED8;">
      <div class="kpi-label">Tổng HV Đã nhập học (Master)</div>
      <div class="kpi-main"><span class="kpi-num" style="color:#1D4ED8;">${{cm.masterTotal.toLocaleString('vi-VN')}}</span><span class="kpi-pct" style="background:#EFF6FF;color:#1D4ED8;">${{cm.activeClasses}} lớp mở</span></div>
      <div class="kpi-sub">Đang học: <b>${{cm.masterActive.toLocaleString('vi-VN')}}</b> · Bảo lưu: <b>${{cm.masterReserve}}</b></div>
    </div>
    <div class="kpi-card" style="border-top:3px solid #15803D;">
      <div class="kpi-label">Đã Tốt nghiệp / Chưa đủ ĐK TN</div>
      <div class="kpi-main"><span class="kpi-num" style="color:#15803D;">${{cm.masterGrad.toLocaleString('vi-VN')}}</span><span class="kpi-pct pill-amber">${{cm.masterUnfin}} chưa đủ ĐK</span></div>
      <div class="kpi-sub">Tỷ lệ thôi học/đình chỉ: <b>${{cm.masterDropPct.toFixed(1)}}%</b> (${{cm.masterDrop}} HV)</div>
    </div>
    <div class="kpi-card" style="border-top:3px solid #B45309;">
      <div class="kpi-label">Vắng Chuyên cần TB (LMS)</div>
      <div class="kpi-main"><span class="kpi-num" style="color:#B45309;">${{cm.avgCc !== null ? cm.avgCc.toFixed(1) + '%' : '—'}}</span>${{tierPill(cm.tier, cm.tierLabel)}}</div>
      <div class="kpi-sub">Tính trên ${{cm.lmsClasses}} lớp đối khớp LMS</div>
    </div>
    <div class="kpi-card" style="border-top:3px solid #BC2228;">
      <div class="kpi-label">Thiếu Bài tập TB (LMS)</div>
      <div class="kpi-main"><span class="kpi-num" style="color:#BC2228;">${{cm.avgBt !== null ? cm.avgBt.toFixed(1) + '%' : '—'}}</span><span class="kpi-pct pill-red">${{cm.redClasses}} lớp đỏ</span></div>
      <div class="kpi-sub">Tổng số buổi T11–T12: <b>${{cm.sessions}} buổi</b></div>
    </div>
  `;

  document.getElementById('courseClassNote').textContent = subCls.length
    ? `Hiện có ${{subCls.length}} lớp đang hoạt động thuộc khóa ${{cm.course}} (${{cm.activeLmsStudents}} học viên trên LMS).`
    : `Khóa ${{cm.course}} hiện không có lớp mới trong TKB tháng 11–12 (số liệu thể hiện quy mô tích lũy từ Hồ sơ Master).`;

  document.getElementById('courseClassBody').innerHTML = subCls.length
    ? subCls.map(c => `<tr>
        <td><strong>${{esc(c.className)}}</strong></td>
        <td>${{esc(c.branch)}}</td>
        <td>${{esc(c.moduleCode)}} <span class="muted">${{esc(c.moduleName)}}</span></td>
        <td>${{esc(c.mentor)}}</td>
        <td class="num"><strong>${{c.students}}</strong></td>
        <td class="num">${{c.sessions}}</td>
        <td class="num">${{ratePill(c.cc)}}</td>
        <td class="num">${{ratePill(c.bt)}}</td>
        <td>${{tierPill(c.tier, c.tierLabel)}}</td>
      </tr>`).join('')
    : '<tr><td colspan="9" class="muted" style="text-align:center;padding:18px;">Không có lớp đang mở trong kỳ TKB tháng 11–12.</td></tr>';
}}
document.getElementById('selCourseDetail').addEventListener('change', renderCourseDetail);

let filteredClasses = [];
function renderClassTable() {{
  const co = document.getElementById('fStCourse').value;
  const br = document.getElementById('fStBranch').value;
  const tr = document.getElementById('fStTier').value;
  const q = document.getElementById('fStSearch').value.trim().toLowerCase();

  filteredClasses = CLASSES.filter(c => {{
    if (co !== 'ALL' && c.course !== co) return false;
    if (br !== 'ALL' && c.branch !== br) return false;
    if (tr !== 'ALL' && c.tier !== tr) return false;
    if (q && !(c.className.toLowerCase().includes(q) || c.mentor.toLowerCase().includes(q) || c.course.toLowerCase().includes(q))) return false;
    return true;
  }});

  document.getElementById('stCountNote').textContent = `Hiển thị ${{filteredClasses.length}} / ${{CLASSES.length}} lớp đang hoạt động`;
  document.getElementById('stClassBody').innerHTML = filteredClasses.map(c => `<tr>
    <td><strong>${{esc(c.course)}}</strong></td>
    <td><strong>${{esc(c.className)}}</strong><div class="cell-sub">${{esc(c.moduleCode)}} ${{esc(c.moduleName)}}</div></td>
    <td>${{esc(c.branch)}}</td>
    <td>${{esc(c.mentor)}}</td>
    <td class="num"><strong>${{c.students}}</strong></td>
    <td class="num">${{c.sessions}} buổi · ${{c.hours}}h</td>
    <td class="num">${{ratePill(c.cc)}}</td>
    <td class="num">${{ratePill(c.bt)}}</td>
    <td>${{tierPill(c.tier, c.tierLabel)}}</td>
  </tr>`).join('');
}}
['fStCourse','fStBranch','fStTier'].forEach(id => document.getElementById(id).addEventListener('change', renderClassTable));
document.getElementById('fStSearch').addEventListener('input', renderClassTable);

document.getElementById('btnExportStCsv').addEventListener('click', () => {{
  const headers = ['Khóa học','Mã lớp','Cơ sở','Mentor','Sĩ số','Số buổi','Số giờ','Vắng CC (%)','Thiếu BT (%)','Trạng thái'];
  const rows = filteredClasses.map(c => [
    c.course, c.className, c.branch, c.mentor, c.students, c.sessions, c.hours,
    c.cc !== null ? c.cc.toFixed(1) : '', c.bt !== null ? c.bt.toFixed(1) : '', c.tierLabel
  ].map(v => '"' + String(v || '').replace(/"/g, '""') + '"').join(','));
  const csv = '\\uFEFF' + headers.join(',') + '\\r\\n' + rows.join('\\r\\n');
  const blob = new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'Danh_Sach_Lop_He_Ngan_Han.csv';
  a.click();
}});

function initCharts() {{
  renderCourseDetail();
  renderClassTable();
  if (typeof Chart === 'undefined') return;
  Chart.defaults.font.family = "'Be Vietnam Pro', sans-serif";
  Chart.defaults.color = '#334155';

  CHARTS.push(new Chart(document.getElementById('chStCourseCcBt'), {{
    type: 'bar',
    data: {{
      labels: CH.courseCcBt.labels,
      datasets: [
        {{ label: 'Vắng Chuyên cần TB (%)', data: CH.courseCcBt.cc, backgroundColor: '#BC2228', borderRadius: 5 }},
        {{ label: 'Thiếu Bài tập TB (%)', data: CH.courseCcBt.bt, backgroundColor: '#F59E0B', borderRadius: 5 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{ y: {{ min: 0, max: 100, grid: {{ color: '#F1F5F9' }}, ticks: {{ callback: v => v + '%' }} }}, x: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 11, padding: 12 }} }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chStMasterStatus'), {{
    type: 'doughnut',
    data: {{
      labels: CH.masterStatus.labels,
      datasets: [{{ data: CH.masterStatus.values, backgroundColor: CH.masterStatus.colors, borderWidth: 2, borderColor: '#FFFFFF' }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, cutout: '58%',
      plugins: {{ legend: {{ position: 'right', labels: {{ boxWidth: 11, padding: 10, font: {{ size: 11.5 }} }} }} }}
    }}
  }}));

  CHARTS.push(new Chart(document.getElementById('chStMentors'), {{
    type: 'bar',
    data: {{
      labels: CH.mentors.labels,
      datasets: [{{ label: 'Tổng giờ giảng (giờ)', data: CH.mentors.hours, backgroundColor: '#2563EB', borderRadius: 5 }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, indexAxis: 'y',
      scales: {{ x: {{ grid: {{ color: '#F1F5F9' }} }}, y: {{ grid: {{ display: false }} }} }},
      plugins: {{ legend: {{ display: false }} }}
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
    ST_OUT.parent.mkdir(parents=True, exist_ok=True)
    ST_OUT.write_text(html_out, encoding="utf-8-sig")
    print(f"✅ Đã dựng Báo cáo Hệ Ngắn hạn -> {ST_OUT} ({ST_OUT.stat().st_size:,} bytes)")
    print(f"   Tách rõ {len(course_matrix)} khóa học độc lập | 26 lớp đang mở (Đỏ: {cnt_red} · Vàng: {cnt_amb} · Xanh: {cnt_grn} · TKB: {cnt_mut})")
    return ST_OUT


if __name__ == "__main__":
    build_shortterm_portal()
