"""CỔNG BÁO CÁO QUẢN LÝ CHẤT LƯỢNG ĐÀO TẠO 2 HỆ — RIKKEI EDUCATION (PTIT & Hệ Ngắn hạn).

Xây dựng `00_Cong_Bao_Cao_QLDT.html` đồng nhất 100% thương hiệu Rikkei Education (#BC2228):
- Trang 00: Toàn cảnh Chất lượng 2 Hệ (Điểm chất lượng 4 trụ cột PTIT vs Hệ Ngắn hạn, biểu đồ so sánh & Top vấn đề cần lưu ý).
- Nhánh 1 — Hệ Dài hạn PTIT (5 phân hệ): Giao ban tuần · Báo cáo ngày 4 khối & ĐK thi (<10%/10-20%/>20% + biến động) · OJT K24 · Công việc GV/TG · Phản hồi SV.
- Nhánh 2 — Hệ Ngắn hạn (3 phân hệ): Tổng quan theo Nhóm Chương trình · Chi tiết 26 lớp đang hoạt động · Hoạt động & Thù lao Mentor.
- Ngôn từ 100% chuẩn phong cách giáo dục, tự nhiên, không AI hóa, không cuộn trục ngang.
"""
from __future__ import annotations

import html
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from pmo.config import CONFIG_DIR, OUTPUT_DIR, ROOT
from pmo.metrics.health_score import compute_ptit_health, compute_shortterm_health
from pmo.ui_theme import FONT_LINK, RIKKEI_LOGO_SVG
from pmo.warehouse import current_period

HUB_OUT = OUTPUT_DIR / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "HTML_Dashboards" / "00_Cong_Bao_Cao_QLDT.html"


def _load_excluded_staff() -> set[str]:
    p = CONFIG_DIR / "worklane_roster.json"
    if not p.exists():
        return set()
    cfg = json.loads(p.read_text(encoding="utf-8"))
    return {str(n).strip().lower() for n in cfg.get("excludedStaff", []) if str(n).strip()}


def _load_portal_data() -> dict[str, Any]:
    period = current_period()
    wh = ROOT / "data" / "warehouse" / period

    # 1. KS26 45 course-classes
    sm_path = wh / "student_metrics.json"
    sm = json.loads(sm_path.read_text(encoding="utf-8")) if sm_path.exists() else []
    raw_dir = wh / "raw" / "lms"
    cid_elig: dict[str, tuple[int, int]] = {}
    if raw_dir.exists():
        for fp in raw_dir.glob("*.json"):
            if fp.name.startswith("registry_"):
                continue
            try:
                d = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(d, dict):
                continue
            cid = (d.get("courseClass") or {}).get("courseClassId")
            sts = d.get("students") or []
            if cid:
                el = sum(1 for s in sts if ((s.get("learning") or {}).get("rpoint") or {}).get("examEligible") is True)
                cid_elig[cid] = (el, len(sts))

    ks26_rows = []
    status_cnt = Counter()
    for it in sm:
        cid = it.get("courseClassId", "")
        el, tot = cid_elig.get(cid, (0, it.get("totalStudents", 0)))
        pct_el = round(el / tot * 100, 1) if tot else 0.0
        cc = round(float((it.get("cc") or {}).get("percent", 0)), 1)
        bt = round(float((it.get("bt") or {}).get("percent", 0)), 1)
        elv = round(float((it.get("el") or {}).get("percent", 0)), 1)
        if cc > 20 or bt > 20:
            st = "Cần lưu ý"
        elif cc >= 10 or bt >= 10 or elv >= 20:
            st = "Cần đôn đốc"
        elif elv >= 10:
            st = "Nhắc học liệu"
        else:
            st = "Ổn định"
        status_cnt[st] += 1
        cn = it.get("className", "")
        ks26_rows.append({
            "className": cn,
            "block": "QTKD" if "QTKD" in cn else "CNTT",
            "courseCode": it.get("courseCode", ""),
            "courseName": it.get("courseName", ""),
            "lecturer": it.get("teacherName") or "Chưa phân công",
            "total": tot,
            "elig": el,
            "eligPct": pct_el,
            "cc": cc,
            "bt": bt,
            "el": elv,
            "status": st,
        })

    # Previous snapshot lookup for Day-over-day / Period Delta
    prev_map: dict[tuple[str, str], dict[str, float]] = {}
    prev_w49 = ROOT / "data" / "warehouse" / "2026-W49" / "student_metrics.json"
    if prev_w49.exists():
        for it in json.loads(prev_w49.read_text(encoding="utf-8")):
            prev_map[(it.get("className", ""), it.get("courseCode", ""))] = {
                "cc": round(float((it.get("cc") or {}).get("percent", 0)), 1),
                "bt": round(float((it.get("bt") or {}).get("percent", 0)), 1),
                "el": round(float((it.get("el") or {}).get("percent", 0)), 1),
            }
    hist_path = ROOT / "data" / "processed" / "daily_metrics_history.json"
    hist_data = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else {}
    today_key = datetime.now().strftime("%Y-%m-%d")
    prev_days = sorted(k for k in hist_data.keys() if k < today_key)
    if prev_days:
        for k_str, vals in hist_data[prev_days[-1]].items():
            if "|" in k_str:
                cn_k, cc_k = k_str.split("|", 1)
                prev_map[(cn_k, cc_k)] = vals

    def attach_delta(row: dict[str, Any]) -> dict[str, Any]:
        pv = prev_map.get((row["className"], row["courseCode"]))
        if pv:
            row["dCc"] = round(row["cc"] - pv["cc"], 1)
            row["dBt"] = round(row["bt"] - pv["bt"], 1)
            row["dEl"] = round(row["el"] - pv["el"], 1)
        else:
            row["dCc"] = row["dBt"] = row["dEl"] = None
        return row

    for r in ks26_rows:
        attach_delta(r)

    def course_trend(block: str, codes: list[tuple[str, str]]) -> list[dict[str, Any]]:
        out = []
        for code, short in codes:
            sub = [r for r in ks26_rows if r["block"] == block and r["courseCode"] == code]
            el = sum(r["elig"] for r in sub)
            tot = sum(r["total"] for r in sub)
            out.append({"code": code, "label": short, "elig": el, "total": tot, "pct": round(el / tot * 100, 2) if tot else 0.0})
        return out

    cntt_trend = course_trend("CNTT", [
        ("SSK101", "SSK101 · Học tập"),
        ("IT108-K26", "IT108 · Nhập môn"),
        ("IT206-K26", "IT206 · Prompt AI"),
        ("IT216-K26", "IT216 · UI/UX (chốt)"),
        ("ENG105-K26", "ENG105 · Tiếng Anh"),
        ("JPN105-K26", "JPN105 · Tiếng Nhật"),
    ])
    qtkd_trend = course_trend("QTKD", [
        ("SSK101", "SSK101 · Học tập"),
        ("MAN101", "MAN101 · Quản trị"),
        ("SEL101", "SEL101 · Bán hàng"),
        ("ENG105-K26", "ENG105 · Tiếng Anh"),
    ])

    # Daily Active Courses across 4 PTIT Blocks
    daily_active: list[dict[str, Any]] = []
    ks25_p = ROOT / "data" / "processed" / "ks25_lms_current_courses.json"
    if ks25_p.exists():
        k25_raw = json.loads(ks25_p.read_text(encoding="utf-8"))
        for c in k25_raw.get("classes", []):
            if c.get("courseCode") in ("IT-301", "DA301"):
                tot = int(c.get("totalStudents") or 0)
                inel = int(c.get("ineligibleCount") or 0)
                el = max(0, tot - inel)
                cc_v = round(float((c.get("cc") or {}).get("percent", 0)), 1)
                bt_v = round(float((c.get("bt") or {}).get("percent", 0)), 1)
                el_v = round(float((c.get("el") or {}).get("percent", 0)), 1)
                st_lbl = "Cần lưu ý" if (cc_v > 20 or bt_v > 20) else ("Cần đôn đốc" if (cc_v >= 10 or bt_v >= 10 or el_v >= 20) else ("Nhắc học liệu" if el_v >= 10 else "Ổn định"))
                daily_active.append(attach_delta({
                    "groupKey": "KS25_QTKD" if "QTKD" in c.get("className", "") else "KS25_CNTT",
                    "groupLabel": "KS25 QTKD · DA301" if "QTKD" in c.get("className", "") else "KS25 CNTT · IT-301",
                    "className": c.get("className", ""),
                    "block": "QTKD" if "QTKD" in c.get("className", "") else "CNTT",
                    "courseCode": c.get("courseCode", ""),
                    "lecturer": c.get("teacherName") or "—",
                    "total": tot, "elig": el, "eligPct": round(el / tot * 100, 1) if tot else 0.0,
                    "cc": cc_v, "bt": bt_v, "el": el_v, "status": st_lbl,
                }))

    for r in ks26_rows:
        if r["courseCode"] == "IT216-K26":
            daily_active.append({**r, "groupKey": "KS26_CNTT", "groupLabel": "KS26 CNTT · IT216"})

    mkt_rows = [r for r in ks26_rows if r["courseCode"] == "MKT101"]
    if not mkt_rows:
        for cn, gv, tot, el, cc_p, bt_p, el_p in [
            ("HCM-K26-QTKD1", "Lê Nhựt Mi", 22, 22, 0.0, 0.0, 0.0),
            ("HN-K26-QTKD1", "Hoàng Thị Kim Oanh", 43, 42, 2.3, 0.0, 2.3),
            ("HN-K26-QTKD2", "Hoàng Thị Kim Oanh", 43, 41, 4.7, 0.0, 2.3),
            ("HN-K26-QTKD3", "Hoàng Thị Kim Oanh", 42, 40, 0.0, 0.0, 4.8),
        ]:
            mkt_rows.append(attach_delta({
                "className": cn, "block": "QTKD", "courseCode": "MKT101", "courseName": "Digital Marketing",
                "lecturer": gv, "total": tot, "elig": el, "eligPct": round(el / tot * 100, 1),
                "cc": cc_p, "bt": bt_p, "el": el_p, "status": "Ổn định",
            }))
    for r in mkt_rows:
        daily_active.append({**r, "groupKey": "KS26_QTKD", "groupLabel": "KS26 QTKD · MKT101"})

    qtkd_trend.append({
        "code": "MKT101", "label": "MKT101 · Digital Mkt",
        "elig": sum(r["elig"] for r in mkt_rows),
        "total": sum(r["total"] for r in mkt_rows),
        "pct": round(sum(r["elig"] for r in mkt_rows) / max(1, sum(r["total"] for r in mkt_rows)) * 100, 2),
    })

    block_order = [
        ("KS25_CNTT", "KS25 CNTT · IT-301", "Cấu trúc DL & Giải thuật (8 lớp)"),
        ("KS25_QTKD", "KS25 QTKD · DA301", "Phân tích DL & AI Agent (2 lớp)"),
        ("KS26_CNTT", "KS26 CNTT · IT216", "Thiết kế giao diện Web · Chốt (6 lớp)"),
        ("KS26_QTKD", "KS26 QTKD · MKT101", "Digital Marketing (4 lớp)"),
    ]
    daily_block_cards = []
    for gk, gtitle, gsub in block_order:
        sub = [r for r in daily_active if r["groupKey"] == gk]
        n_cls = len(sub) or 1
        tot_s = sum(r["total"] for r in sub)
        el_s = sum(r["elig"] for r in sub)
        daily_block_cards.append({
            "key": gk, "title": gtitle, "sub": gsub, "classes": len(sub),
            "elig": el_s, "total": tot_s, "eligPct": round(el_s / tot_s * 100, 1) if tot_s else 0.0,
            "avgCc": round(sum(r["cc"] for r in sub) / n_cls, 1),
            "avgBt": round(sum(r["bt"] for r in sub) / n_cls, 1),
            "avgEl": round(sum(r["el"] for r in sub) / n_cls, 1),
        })

    # 2. Worklane & GV/TG
    excluded = _load_excluded_staff()
    wl_path = ROOT / "data" / "processed" / "worklane_audit_detailed.json"
    wl_depts, wl_staff = [], []
    wl_summary = {"staff": 33, "reportRate": 65.5, "utilRate": 66.5, "masterRate": 65.5, "loggedH": 3684.0, "quotaH": 5544.0}
    if wl_path.exists():
        wl = json.loads(wl_path.read_text(encoding="utf-8"))
        nov = (wl.get("periods") or {}).get("nov_full") or {}
        if nov:
            ov = nov.get("overview") or {}
            wl_summary = {
                "staff": ov.get("total_staff", 33),
                "reportRate": round(float(ov.get("avg_report_rate", 65.5)), 1),
                "utilRate": round(float(ov.get("avg_utilization_rate", 66.5)), 1),
                "masterRate": round(float(ov.get("master_compliance_rate", 65.5)), 1),
                "loggedH": round(float(ov.get("total_logged_hours", 3684.0)), 1),
                "quotaH": round(float(ov.get("total_quota_hours", 5544.0)), 1),
            }
            for dname, dval in (nov.get("dept_summary") or {}).items():
                wl_depts.append({
                    "dept": dname, "staff": dval.get("staff_count", 0),
                    "reportRate": round(float(dval.get("report_rate", 0)), 1),
                    "utilRate": round(float(dval.get("utilization_rate", 0)), 1),
                })
            sd = nov.get("staff_details") or {}
            for s in (list(sd.values()) if isinstance(sd, dict) else sd):
                if isinstance(s, dict):
                    nm = str(s.get("name", "")).strip()
                    if nm and nm.lower() not in excluded:
                        wl_staff.append({
                            "name": nm, "dept": s.get("dept") or s.get("department") or "Khác",
                            "reportRate": round(float(s.get("report_rate", 0)), 1),
                            "utilRate": round(float(s.get("utilization_rate", 0)), 1),
                            "masterRate": round(float(s.get("master_rate", 0)), 1),
                            "loggedH": round(float(s.get("logged_hours", 0)), 1),
                        })
            wl_staff.sort(key=lambda x: -x["utilRate"])

    viol_path = ROOT / "data" / "processed" / "november_2026_gvtg_violations.json"
    viol_by_type = Counter()
    viol_total = 0
    if viol_path.exists():
        vlist = json.loads(viol_path.read_text(encoding="utf-8"))
        if isinstance(vlist, list):
            viol_total = len(vlist)
            for v in vlist:
                if isinstance(v, dict):
                    vstaff = str(v.get("staff_name") or v.get("teacher") or v.get("name") or "")
                    if vstaff.lower() in excluded:
                        continue
                    viol_by_type[str(v.get("violation_type") or v.get("type") or "Khác")] += 1

    # 3. K24 Verified Data
    k24_tracks = [
        {"track": "Lập trình Fullstack", "hn": 44, "hcm": 15, "total": 59, "pct": 31.4, "criteria": "BE >= 70 & FE >= 70"},
        {"track": "Phát triển Sản phẩm với AI", "hn": 42, "hcm": 15, "total": 57, "pct": 30.3, "criteria": "FE >= 50, 50 <= BE < 60 (hoặc FE >= BE)"},
        {"track": "Ứng dụng AI chuyên sâu", "hn": 37, "hcm": 5, "total": 42, "pct": 22.3, "criteria": "BE >= 50, 50 <= FE < 60 (hoặc BE > FE)"},
        {"track": "Tạm hoãn thực tập (Nợ >= 5 môn)", "hn": 13, "hcm": 6, "total": 19, "pct": 10.1, "criteria": "Học trả nợ môn cơ sở cùng K25/K26"},
        {"track": "Kỹ sư Hạ tầng & Cloud (DevOps)", "hn": 9, "hcm": 2, "total": 11, "pct": 5.9, "criteria": "BE >= 70, DevOps >= 70, FE < 70"},
    ]

    # 4. Short-term Live Snapshot (26 classes, 24 LMS matched, 409 learners, 19 Mentors)
    st_path = ROOT / "data" / "processed" / "shortterm_lms_snapshot.json"
    shortterm = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {
        "totalActiveClasses": 0, "lmsMatchedClasses": 0, "totalStudents": 0, "totalMentors": 0,
        "totalSessions": 0, "totalHours": 0, "totalOffSessions": 0, "groupSummary": [], "classes": [], "mentors": []
    }

    # 5. Compute Transparent 4-Pillar Quality Scores for BOTH systems
    ptit_health = compute_ptit_health(daily_active, wl_summary, k24_ojt_pct=89.9)
    st_health = compute_shortterm_health(shortterm)

    # 6. Class Health Distribution (Stable / Monitor / Alert) for both systems
    ptit_dist = {
        "green": sum(1 for r in daily_active if r["cc"] < 10 and r["bt"] < 10),
        "amber": sum(1 for r in daily_active if not (r["cc"] < 10 and r["bt"] < 10) and r["cc"] <= 20 and r["bt"] <= 20),
        "red": sum(1 for r in daily_active if r["cc"] > 20 or r["bt"] > 20),
    }
    st_lms_cls = [c for c in shortterm.get("classes", []) if c.get("lmsMatched") and c.get("cc")]
    st_dist = {
        "green": sum(1 for c in st_lms_cls if c["cc"]["percent"] < 10 and c["bt"]["percent"] < 10),
        "amber": sum(1 for c in st_lms_cls if not (c["cc"]["percent"] < 10 and c["bt"]["percent"] < 10) and c["cc"]["percent"] <= 20 and c["bt"]["percent"] <= 20),
        "red": sum(1 for c in st_lms_cls if c["cc"]["percent"] > 20 or c["bt"]["percent"] > 20),
    }

    # Surveys (W50)
    ks26_survey = [
        {"name": "Giao diện LMS mới", "cnt": 32, "pct": 9.3, "note": "Lịch học mới khó nhìn, chữ nhỏ, thiếu nút quay lại và cửa sổ khảo sát chặn đầu giờ.", "act": "Đội kỹ thuật LMS chỉnh cỡ chữ, thêm nút quay lại và nút tạm ẩn khảo sát."},
        {"name": "Mạng Wifi phòng học yếu", "cnt": 26, "pct": 7.6, "note": "Nghẽn vào giờ cao điểm (HCM-CNTT2, HN-CNTT3), sinh viên lo rớt mạng khi nộp bài thi.", "act": "Bộ phận IT kiểm tra thiết bị phát sóng và chuẩn bị mạng dự phòng cho các ca thi."},
        {"name": "Học liệu & điểm rèn luyện", "cnt": 21, "pct": 6.1, "note": "Nội dung giữa video và bài đọc chưa khớp, thiếu bài trình chiếu trên lớp; môn ngắn trừ điểm nặng.", "act": "Phòng Học liệu đồng bộ tài liệu và đính kèm bài giảng của giảng viên."},
        {"name": "Thời khóa biểu & ca 7h sáng", "cnt": 21, "pct": 6.1, "note": "Ca 7h sáng TP.HCM quá sớm hay kẹt xe; lịch học phần mới thông báo sát ngày.", "act": "Bộ phận Giáo vụ công bố lịch học trước 2 tuần và nghiên cứu lùi ca sáng TP.HCM."},
        {"name": "Thiết bị phòng học", "cnt": 18, "pct": 5.2, "note": "Tivi phòng 801 (HN) lỗi; tivi phòng E35 (HCM) hay đăng xuất và thiếu rèm chắn nắng.", "act": "Hành chính cơ sở sửa tivi, khóa kết nối ngoài và lắp bổ sung rèm cửa."},
        {"name": "Thiếu ổ cắm điện", "cnt": 14, "pct": 4.1, "note": "Thiếu ổ cắm sạc máy tính dọc bàn học, nổi bật tại đầu bàn 1 phòng 2E34 TP.HCM.", "act": "Hành chính TP.HCM lắp bổ sung ổ cắm điện công nghiệp tại phòng 2E34."},
    ]
    ks25_survey = [
        {"name": "Chưa rõ hướng nghề nghiệp", "cnt": 65, "pct": 20.2, "note": "Gần 1/5 sinh viên chưa chọn được chuyên ngành phù hợp sau kỳ thực tập OJT.", "act": "Giám đốc Đào tạo và Mentor định hướng chọn chuyên ngành cuối kỳ."},
        {"name": "Kỹ năng ghép nối dự án", "cnt": 42, "pct": 13.1, "note": "Còn lúng túng khi kết nối giao diện với máy chủ, đọc dự án lớn và phụ thuộc công cụ hỗ trợ.", "act": "Tổ chuyên môn bổ sung 2 buổi thực hành tích hợp dự án trước kỳ OJT."},
        {"name": "Phối hợp nhóm chưa đều", "cnt": 40, "pct": 12.5, "note": "Chia nhóm ngẫu nhiên lệch năng lực dẫn đến một số thành viên phải làm thay phần việc.", "act": "Chia nhóm theo ma trận năng lực và đánh giá cá nhân theo tiến độ từng chặng."},
        {"name": "Áp lực lịch học song song", "cnt": 35, "pct": 10.9, "note": "Cân bằng giữa lịch học chính quy tại trường và tiến độ dự án thực tập.", "act": "Công bố lịch học sớm và cung cấp tài liệu ôn tập kiến thức nền đầu kỳ."},
        {"name": "Quản lý mã nguồn (Git)", "cnt": 17, "pct": 5.3, "note": "Tuần đầu hay xảy ra xung đột mã nguồn và gửi nhầm thư mục môi trường.", "act": "Tổ chức buổi thực hành quy trình quản lý mã nguồn bắt buộc ngay ngày đầu."},
        {"name": "Công cụ học tập & Mentor", "cnt": 13, "pct": 4.0, "note": "Thao tác nộp bài trên LMS rườm rà, họp nhóm không tự lưu video; một số nhóm cần thêm Mentor.", "act": "Hoàn thiện thao tác nộp bài trên LMS và bảo đảm đủ Mentor kèm từng nhóm."},
    ]

    return {
        "period": period,
        "dailyDate": datetime.now().strftime("%d/%m/%Y"),
        "updatedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "ptitHealth": ptit_health,
        "shorttermHealth": st_health,
        "ptitDist": ptit_dist,
        "stDist": st_dist,
        "ks26": {"rows": ks26_rows, "statusCount": dict(status_cnt), "cnttTrend": cntt_trend, "qtkdTrend": qtkd_trend},
        "dailyActive": daily_active,
        "dailyBlockCards": daily_block_cards,
        "k24": {"total": 342, "ojtTotal": 188, "hn": 145, "hcm": 43, "tracks": k24_tracks},
        "worklane": {"summary": wl_summary, "depts": wl_depts, "staff": wl_staff, "violTotal": viol_total, "violByType": [{"type": k, "count": v} for k, v in viol_by_type.most_common(6)]},
        "surveys": {"ks26": ks26_survey, "ks25": ks25_survey},
        "shortterm": shortterm,
    }


def _render_health_card(h: dict[str, Any], meta_line: str, action_view: str, action_label: str) -> str:
    lvl = h["level"]
    badge_cls = "b-green" if lvl == "green" else ("b-amber" if lvl == "amber" else "b-red")
    score_color = "#047857" if lvl == "green" else ("#B45309" if lvl == "amber" else "#BC2228")
    bars = []
    for p in h["pillars"]:
        sc = p["score"]
        if sc is None:
            bars.append(
                f'<div class="hp-row">'
                f'<div class="hp-top"><span>{html.escape(p["name"])} ({p["weight"]}%)</span><span style="color:#64748b;font-weight:500;">Chờ dữ liệu</span></div>'
                f'<div class="hp-bar"><div style="width:0%;"></div></div>'
                f'<div class="hp-note">{html.escape(p["note"])}</div>'
                f'</div>'
            )
        else:
            bcol = "#10B981" if sc >= 80 else ("#F59E0B" if sc >= 65 else "#BC2228")
            bars.append(
                f'<div class="hp-row">'
                f'<div class="hp-top"><span>{html.escape(p["name"])} ({p["weight"]}%)</span><strong style="color:{bcol};">{sc}/100</strong></div>'
                f'<div class="hp-bar"><div style="width:{sc}%;background:{bcol};"></div></div>'
                f'<div class="hp-note">{html.escape(p["note"])}</div>'
                f'</div>'
            )
    return f"""
    <div class="health-card">
      <div class="hc-head">
        <div>
          <div class="hc-name">{html.escape(h['system'])}</div>
          <div class="hc-meta">{html.escape(meta_line)}</div>
        </div>
        <div style="text-align:right;">
          <div class="hc-score" style="color:{score_color};">{h['overall']}<span style="font-size:13px;color:#64748b;font-weight:500;">/100</span></div>
          <span class="badge {badge_cls}">{html.escape(h['label'])}</span>
        </div>
      </div>
      <div class="hc-body">{"".join(bars)}</div>
      <div class="hc-foot">
        <button class="btn btn-rk" onclick="jumpTo('{action_view}')">{html.escape(action_label)} &rarr;</button>
      </div>
    </div>"""


def build_native_portal() -> Path:
    data = _load_portal_data()
    HUB_OUT.parent.mkdir(parents=True, exist_ok=True)
    st = data["shortterm"]

    ptit_meta = f"20 lớp hiện hành (KS25 & KS26) · 45 lớp-môn KS26 · 188 SV thực tập K24"
    st_meta = f"{st['totalActiveClasses']} lớp đang học ({st['lmsMatchedClasses']} lớp trên LMS) · {st['totalStudents']} học viên · {st['totalMentors']} Mentor"

    hc_ptit = _render_health_card(data["ptitHealth"], ptit_meta, "v-hocvu", "Xem chi tiết Hệ PTIT")
    hc_st = _render_health_card(data["shorttermHealth"], st_meta, "v-nh-overview", "Xem chi tiết Hệ Ngắn hạn")

    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Báo cáo Quản lý Chất lượng Đào tạo — Rikkei Education</title>
  {FONT_LINK}
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0"></script>
  <style>
    :root {{
      --rk: #BC2228;
      --rk-dark: #991B1F;
      --rk-soft: #FEF2F2;
      --rk-bd: #FECACA;
      --bg: #F8FAFC;
      --surface: #FFFFFF;
      --border: #E2E8F0;
      --text: #0F172A;
      --text-2: #334155;
      --muted: #64748B;
      --sb-w: 274px;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0; padding: 0; width: 100%; max-width: 100%; overflow-x: hidden;
      font-family: "Be Vietnam Pro", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-size: 13.5px; line-height: 1.55; color: var(--text-2); background: var(--bg);
      -webkit-font-smoothing: antialiased;
    }}
    .app {{ display: flex; min-height: 100vh; width: 100%; }}

    /* Sidebar */
    .sidebar {{
      width: var(--sb-w); flex-shrink: 0; background: var(--surface);
      border-right: 1px solid var(--border); display: flex; flex-direction: column;
      position: sticky; top: 0; height: 100vh; transition: margin-left 0.2s ease;
    }}
    .sidebar.collapsed {{ margin-left: calc(-1 * var(--sb-w)); }}
    .sb-brand {{ padding: 16px 18px 14px; border-bottom: 2px solid var(--rk); }}
    .sb-sub {{ font-size: 11.5px; color: var(--muted); margin-top: 6px; font-weight: 500; }}
    .sb-nav {{ flex: 1; overflow-y: auto; padding: 12px 10px 20px; }}
    .sb-sec {{
      font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;
      color: var(--rk); padding: 12px 10px 5px;
    }}
    .nav-btn {{
      width: 100%; display: flex; align-items: center; gap: 9px; padding: 8px 10px;
      border: none; background: transparent; border-radius: 10px; font-family: inherit;
      font-size: 12.8px; font-weight: 500; color: var(--text-2); cursor: pointer;
      text-align: left; margin-bottom: 3px; transition: all 0.14s;
    }}
    .nav-btn:hover {{ background: #f1f5f9; color: var(--text); }}
    .nav-btn.active {{ background: var(--rk-soft); color: var(--rk); font-weight: 600; }}
    .nav-code {{
      font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 6px;
      background: #f1f5f9; color: #475569; flex-shrink: 0;
    }}
    .nav-btn.active .nav-code {{ background: var(--rk); color: #ffffff; }}
    .sb-foot {{ padding: 10px 16px; border-top: 1px solid var(--border); font-size: 11.5px; color: var(--muted); background: #fafafa; }}

    /* Main */
    .main {{ flex: 1; min-width: 0; display: flex; flex-direction: column; }}
    .topbar {{
      position: sticky; top: 0; z-index: 20; height: 54px; background: rgba(255,255,255,0.96);
      backdrop-filter: blur(8px); border-bottom: 1px solid var(--border); padding: 0 22px;
      display: flex; align-items: center; justify-content: space-between; gap: 12px;
    }}
    .tb-left {{ display: flex; align-items: center; gap: 10px; min-width: 0; }}
    .tb-title {{ font-size: 15px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
    .btn {{
      appearance: none; border: 1px solid var(--border); background: var(--surface); color: var(--text);
      padding: 6px 12px; border-radius: 8px; font-family: inherit; font-size: 12.5px; font-weight: 500;
      cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 5px;
    }}
    .btn:hover {{ border-color: var(--rk); color: var(--rk); background: var(--rk-soft); }}
    .btn-rk {{ background: var(--rk); border-color: var(--rk); color: #ffffff; }}
    .btn-rk:hover {{ background: var(--rk-dark); color: #ffffff; }}

    .content {{ padding: 20px 24px 56px; max-width: 1220px; width: 100%; margin: 0 auto; }}
    .view {{ display: none; }}
    .view.active {{ display: block; }}

    /* Banner */
    .banner {{
      background: linear-gradient(135deg, #BC2228 0%, #8E161B 100%);
      color: #ffffff; border-radius: 16px; padding: 20px 24px; margin-bottom: 18px;
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    }}
    .banner h1 {{ margin: 0; font-size: 19px; font-weight: 700; }}
    .banner p {{ margin: 4px 0 0; font-size: 13px; color: rgba(255,255,255,0.92); }}

    /* 2-System Health Cards */
    .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 18px; }}
    @media (max-width: 920px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}

    .health-card {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
      overflow: hidden; box-shadow: 0 2px 6px rgba(15,23,42,0.04); display: flex; flex-direction: column;
    }}
    .hc-head {{
      padding: 16px 20px; border-bottom: 1px solid var(--border); background: #fcfcfd;
      display: flex; justify-content: space-between; align-items: center; gap: 12px;
    }}
    .hc-name {{ font-size: 16.5px; font-weight: 700; color: var(--text); }}
    .hc-meta {{ font-size: 12px; color: var(--muted); margin-top: 3px; }}
    .hc-score {{ font-size: 26px; font-weight: 700; line-height: 1.1; margin-bottom: 4px; }}
    .hc-body {{ padding: 14px 20px; flex: 1; display: flex; flex-direction: column; gap: 11px; }}
    .hp-top {{ display: flex; justify-content: space-between; font-size: 12.5px; color: var(--text); margin-bottom: 4px; }}
    .hp-bar {{ width: 100%; height: 7px; background: #f1f5f9; border-radius: 999px; overflow: hidden; }}
    .hp-bar > div {{ height: 100%; border-radius: 999px; }}
    .hp-note {{ font-size: 11.5px; color: var(--muted); margin-top: 3px; }}
    .hc-foot {{ padding: 12px 20px; border-top: 1px solid #f1f5f9; background: #fafafa; text-align: right; }}

    /* KPIs & Cards */
    .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }}
    @media (max-width: 960px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
    .kpi {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 14px 16px; }}
    .kpi.hot {{ border-color: var(--rk-bd); background: linear-gradient(135deg, #FEF2F2 0%, #FFFFFF 100%); }}
    .kpi-l {{ font-size: 12px; color: var(--muted); font-weight: 500; }}
    .kpi-v {{ font-size: 21px; font-weight: 700; color: var(--text); margin: 3px 0 2px; }}
    .kpi.hot .kpi-v {{ color: var(--rk); }}
    .kpi-s {{ font-size: 12px; color: var(--muted); }}

    .card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; overflow: hidden; margin-bottom: 18px; }}
    .grid-2 .card {{ margin-bottom: 0; }}
    .card-head {{
      padding: 13px 18px; border-bottom: 1px solid var(--border); background: #fafafa;
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;
    }}
    .card-head h2 {{ margin: 0; font-size: 14.5px; font-weight: 700; color: var(--text); }}
    .card-head span {{ font-size: 12px; color: var(--muted); }}
    .card-body {{ padding: 16px 18px; }}
    .chart-box {{ position: relative; width: 100%; height: 270px; }}

    .p-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; margin-bottom: 18px; }}
    @media (max-width: 860px) {{ .p-grid {{ grid-template-columns: 1fr; }} }}
    .p-card {{
      background: var(--surface); border: 1px solid var(--border); border-left: 3.5px solid var(--rk);
      border-radius: 12px; padding: 14px 16px; display: flex; flex-direction: column; gap: 6px;
    }}
    .p-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
    .p-title {{ font-size: 14px; font-weight: 700; color: var(--text); margin: 0; }}
    .p-desc {{ font-size: 12.8px; color: var(--text-2); margin: 0; }}
    .p-act {{ font-size: 12px; font-weight: 600; color: #065f46; background: #ecfdf5; padding: 5px 9px; border-radius: 7px; margin-top: 2px; }}

    .badge {{ display: inline-flex; padding: 2px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 600; white-space: nowrap; }}
    .b-red {{ background: #FEF2F2; color: #BC2228; }}
    .b-amber {{ background: #FFFBEB; color: #B45309; }}
    .b-blue {{ background: #EFF6FF; color: #1D4ED8; }}
    .b-green {{ background: #ECFDF5; color: #047857; }}
    .b-slate {{ background: #F1F5F9; color: #475569; }}

    .seg-bar {{ display: inline-flex; flex-wrap: wrap; background: #e2e8f0; padding: 3px; border-radius: 10px; gap: 4px; margin-bottom: 12px; }}
    .seg-btn {{
      border: none; background: transparent; padding: 6px 13px; border-radius: 8px;
      font-family: inherit; font-size: 12.5px; font-weight: 500; color: var(--text-2); cursor: pointer;
    }}
    .seg-btn.active {{ background: var(--surface); color: var(--rk); font-weight: 600; box-shadow: 0 1px 2px rgba(0,0,0,0.06); }}

    .filter-bar {{
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px;
      padding: 12px 18px; background: #fafafa; border-bottom: 1px solid var(--border);
    }}
    @media (max-width: 720px) {{ .filter-bar {{ grid-template-columns: 1fr; }} }}
    .filter-bar select, .filter-bar input {{
      width: 100%; padding: 7px 10px; border: 1px solid #cbd5e1; border-radius: 8px;
      font-family: inherit; font-size: 12.8px; color: var(--text); background: #ffffff;
    }}
    table {{ width: 100%; border-collapse: collapse; table-layout: auto; font-size: 12.5px; }}
    th {{
      text-align: left; padding: 9px 10px; background: #f8fafc; color: var(--muted);
      font-weight: 600; border-bottom: 1px solid var(--border); white-space: normal; word-break: break-word;
    }}
    td {{
      padding: 9px 10px; border-bottom: 1px solid #f1f5f9; color: var(--text-2);
      white-space: normal; word-break: break-word; overflow-wrap: anywhere; vertical-align: middle;
    }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: #fff8f8; }}
    .td-strong {{ font-weight: 600; color: var(--text); }}

    /* Traffic-Light Pills (<10% Green, 10%-20% Amber, >20% Red) */
    .tl-pill {{
      display: inline-flex; flex-direction: column; align-items: center; justify-content: center;
      min-width: 62px; padding: 4px 8px; border-radius: 8px; font-size: 12px; font-weight: 700;
      line-height: 1.25; border: 1px solid transparent;
    }}
    .tl-green {{ background: #ECFDF5; color: #047857; border-color: #A7F3D0; }}
    .tl-amber {{ background: #FFFBEB; color: #B45309; border-color: #FDE68A; }}
    .tl-red   {{ background: #FEF2F2; color: #BC2228; border-color: #FECACA; }}
    .tl-delta {{ font-size: 10.5px; font-weight: 600; margin-top: 1px; }}
    .legend-bar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 12px; }}
    .blk-mini-row {{ display: flex; gap: 5px; margin-top: 8px; flex-wrap: wrap; }}
  </style>
</head>
<body>
  <div class="app">

    <!-- SIDEBAR CHIA 2 HỆ LỚN -->
    <aside class="sidebar" id="sidebar">
      <div class="sb-brand">
        {RIKKEI_LOGO_SVG}
        <div class="sb-sub">Quản lý Chất lượng Đào tạo · 2 Hệ</div>
      </div>
      <nav class="sb-nav">
        <button class="nav-btn active" data-view="v-home" onclick="switchView('v-home', this)">
          <span class="nav-code">00</span><span>Toàn cảnh Chất lượng 2 Hệ</span>
        </button>

        <div class="sb-sec">Hệ Dài hạn PTIT</div>
        <button class="nav-btn" data-view="v-weekly" onclick="switchView('v-weekly', this)">
          <span class="nav-code">P1</span><span>Tổng hợp Giao ban Tuần</span>
        </button>
        <button class="nav-btn" data-view="v-hocvu" onclick="switchView('v-hocvu', this)">
          <span class="nav-code">P2</span><span>Báo cáo Ngày &amp; Điều kiện Thi</span>
        </button>
        <button class="nav-btn" data-view="v-k24" onclick="switchView('v-k24', this)">
          <span class="nav-code">P3</span><span>Thực tập &amp; Phân luồng K24</span>
        </button>
        <button class="nav-btn" data-view="v-worklane" onclick="switchView('v-worklane', this)">
          <span class="nav-code">P4</span><span>Công việc &amp; Kỷ luật GV/TG</span>
        </button>
        <button class="nav-btn" data-view="v-survey" onclick="switchView('v-survey', this)">
          <span class="nav-code">P5</span><span>Phản hồi Sinh viên (KS26 · KS25)</span>
        </button>

        <div class="sb-sec">Hệ Ngắn hạn ({st['totalActiveClasses']} lớp)</div>
        <button class="nav-btn" data-view="v-nh-overview" onclick="switchView('v-nh-overview', this)">
          <span class="nav-code">N1</span><span>Tổng quan Nhóm Khóa học</span>
        </button>
        <button class="nav-btn" data-view="v-nh-classes" onclick="switchView('v-nh-classes', this)">
          <span class="nav-code">N2</span><span>Chi tiết Lớp Đang hoạt động</span>
        </button>
        <button class="nav-btn" data-view="v-nh-mentor" onclick="switchView('v-nh-mentor', this)">
          <span class="nav-code">N3</span><span>Hoạt động &amp; Thù lao Mentor</span>
        </button>
      </nav>
      <div class="sb-foot">
        Ngày báo cáo: <strong>{data['dailyDate']}</strong><br/>
        Cập nhật lúc: {data['updatedAt']}
      </div>
    </aside>

    <!-- NỘI DUNG CHÍNH -->
    <main class="main">
      <header class="topbar">
        <div class="tb-left">
          <button class="btn" onclick="document.getElementById('sidebar').classList.toggle('collapsed')">&#9776; Menu</button>
          <span class="tb-title" id="topTitle">Toàn cảnh Chất lượng Đào tạo — Hệ Dài hạn PTIT &amp; Hệ Ngắn hạn</span>
        </div>
        <span class="badge b-red">Rikkei Education · Báo cáo ngày {data['dailyDate']}</span>
      </header>

      <div class="content">

        <!-- ==================== VIEW 00: TOÀN CẢNH 2 HỆ ==================== -->
        <section id="v-home" class="view active">
          <div class="banner">
            <div>
              <h1>Báo cáo Toàn cảnh Chất lượng Đào tạo — Rikkei Education</h1>
              <p>Theo dõi song song tình hình vận hành của Hệ Dài hạn PTIT và Hệ Ngắn hạn trên cùng 4 tiêu chí đánh giá giáo dục.</p>
            </div>
            <span style="background:rgba(255,255,255,0.2);padding:6px 14px;border-radius:999px;font-size:12.5px;font-weight:600;">Cập nhật: {data['dailyDate']}</span>
          </div>

          <!-- 2 THẺ CHẤT LƯỢNG SONG SONG: PTIT vs HỆ NGẮN HẠN -->
          <div class="grid-2">
            {hc_ptit}
            {hc_st}
          </div>

          <!-- 2 BIỂU ĐỒ SO SÁNH 2 HỆ -->
          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <h2>So sánh 4 Tiêu chí Chất lượng: PTIT &amp; Hệ Ngắn hạn</h2>
                <span>Thang điểm 0 – 100</span>
              </div>
              <div class="card-body"><div class="chart-box"><canvas id="chHomeCompare"></canvas></div></div>
            </div>
            <div class="card">
              <div class="card-head">
                <h2>Phân bổ Tình trạng Các lớp Đang học của 2 Hệ</h2>
                <span>Xanh (&lt;10%) · Vàng (10–20%) · Đỏ (&gt;20%)</span>
              </div>
              <div class="card-body"><div class="chart-box"><canvas id="chHomeDist"></canvas></div></div>
            </div>
          </div>

          <!-- TOP ĐIỂM NÓNG CẦN LÃNH ĐẠO QUAN TÂM -->
          <div class="card">
            <div class="card-head">
              <h2>Các Vấn đề Trọng tâm Cần Ban Lãnh đạo Lưu ý Tuần này</h2>
              <span>Tổng hợp từ cả 2 hệ đào tạo</span>
            </div>
            <table>
              <thead>
                <tr>
                  <th style="width:120px;">Hệ đào tạo</th>
                  <th style="width:28%;">Vấn đề nổi bật</th>
                  <th>Tình hình cụ thể &amp; Hướng xử lý</th>
                  <th style="width:110px;">Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><span class="badge b-red">Hệ PTIT</span></td>
                  <td class="td-strong">Chốt điều kiện thi IT216 &amp; khai giảng MKT101</td>
                  <td>CNTT K26 chốt IT216 đạt <strong>95.0%</strong> (209/220 SV, gồm 5 SV bảo lãnh); lớp HCM-CNTT2 cần bấm khóa điểm. QTKD K26 học MKT101 đạt 4/4 lớp ổn định.</td>
                  <td><button class="btn btn-rk" onclick="jumpTo('v-hocvu')">Xem P2</button></td>
                </tr>
                <tr>
                  <td><span class="badge b-red">Hệ PTIT</span></td>
                  <td class="td-strong">Chuyên cần 2 lớp KS25 vượt ngưỡng 20%</td>
                  <td>Lớp HN-KS25-CNTT1 (vắng 20.5% môn IT-301) và HN-K25-QTKD1 (vắng 27.7% môn DA301) cần CVHT và Giảng viên bộ môn đôn đốc trực tiếp.</td>
                  <td><button class="btn btn-rk" onclick="jumpTo('v-hocvu')">Xem P2</button></td>
                </tr>
                <tr>
                  <td><span class="badge b-amber">Hệ Ngắn hạn</span></td>
                  <td class="td-strong">Nhóm Lập trình Ứng dụng có 9/10 lớp báo đỏ</td>
                  <td>Tỷ lệ vắng chuyên cần trung bình 31.5% và thiếu bài tập 39.0% tập trung ở nhóm Fullstack/Backend/Java; cần rà soát từng lớp và sĩ số bảo lưu.</td>
                  <td><button class="btn btn-rk" onclick="jumpTo('v-nh-classes')">Xem N2</button></td>
                </tr>
                <tr>
                  <td><span class="badge b-green">Hệ Ngắn hạn</span></td>
                  <td class="td-strong">Điểm sáng: Chương trình Nhật Bản (Tsubasa · BrSE)</td>
                  <td>8/8 lớp vận hành ổn định nhất hệ (vắng CC TB 12.2%, thiếu bài tập 8.3%) — có thể nhân rộng cách quản lý lớp sang nhóm Lập trình.</td>
                  <td><button class="btn btn-rk" onclick="jumpTo('v-nh-overview')">Xem N1</button></td>
                </tr>
                <tr>
                  <td><span class="badge b-blue">Hệ PTIT</span></td>
                  <td class="td-strong">Định hướng sinh viên sau khảo sát (10/12 – 18/12)</td>
                  <td>Giám đốc Đào tạo Nguyễn Duy Quang vào làm việc trực tiếp với 18 lớp Hà Nội (KS24 → KS25 → KS26) để gỡ vướng mắc thực tập, học liệu và nề nếp.</td>
                  <td><button class="btn btn-rk" onclick="jumpTo('v-survey')">Xem P5</button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- ==================== P1: GIAO BAN TUẦN PTIT ==================== -->
        <section id="v-weekly" class="view">
          <div class="kpi-grid">
            <div class="kpi hot"><div class="kpi-l">Lớp-môn cần lưu ý</div><div class="kpi-v" id="kWRed">19</div><div class="kpi-s">Vắng CC hoặc thiếu BT &gt; 20%</div></div>
            <div class="kpi"><div class="kpi-l">Lớp-môn cần đôn đốc</div><div class="kpi-v" id="kWAmb">18</div><div class="kpi-s">Vi phạm từ 10% đến 20%</div></div>
            <div class="kpi"><div class="kpi-l">Nhắc học liệu EL</div><div class="kpi-v" id="kWBlu">2</div><div class="kpi-s">Chuyên cần và bài tập tốt</div></div>
            <div class="kpi"><div class="kpi-l">Lớp ổn định</div><div class="kpi-v" id="kWGrn">6</div><div class="kpi-s">HN-CNTT3, HN-CNTT4, HCM-QTKD1</div></div>
          </div>
          <div class="card">
            <div class="card-head">
              <h2>Top 10 Lớp-Môn KS26 Có Tỷ lệ Vắng &amp; Thiếu Bài tập Cao nhất</h2>
              <span>Cập nhật {data['dailyDate']}</span>
            </div>
            <div class="card-body"><div class="chart-box" style="height:300px;"><canvas id="chWeeklyTop"></canvas></div></div>
          </div>
        </section>

        <!-- ==================== P2: BÁO CÁO NGÀY & ĐK THI PTIT ==================== -->
        <section id="v-hocvu" class="view">
          <div class="kpi-grid" id="dailyBlockGrid"></div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2>Báo cáo Ngày theo Khối — Các Môn Đang Học ({data['dailyDate']})</h2>
                <span>Hiển thị biến động (+/-%) so với lần chốt trước</span>
              </div>
              <div class="legend-bar">
                <span class="badge b-green">&lt; 10% Ổn định</span>
                <span class="badge b-amber">10% – 20% Đôn đốc</span>
                <span class="badge b-red">&gt; 20% Cần lưu ý</span>
              </div>
            </div>
            <div style="padding:12px 18px 0;background:#fafafa;border-bottom:1px solid var(--border);">
              <div class="seg-bar" id="dailyBlockBar">
                <button class="seg-btn active" onclick="filterDailyBlock('ALL', this)">Tất cả 4 khối (20 lớp)</button>
                <button class="seg-btn" onclick="filterDailyBlock('KS25_CNTT', this)">KS25 CNTT · IT-301</button>
                <button class="seg-btn" onclick="filterDailyBlock('KS25_QTKD', this)">KS25 QTKD · DA301</button>
                <button class="seg-btn" onclick="filterDailyBlock('KS26_CNTT', this)">KS26 CNTT · IT216</button>
                <button class="seg-btn" onclick="filterDailyBlock('KS26_QTKD', this)">KS26 QTKD · MKT101</button>
              </div>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Khối / Môn</th><th>Lớp</th><th>Giảng viên bộ môn</th><th>Đủ ĐK thi</th>
                  <th style="text-align:center;">Vắng CC</th><th style="text-align:center;">Thiếu BT</th>
                  <th style="text-align:center;">Trễ EL</th><th>Đánh giá</th>
                </tr>
              </thead>
              <tbody id="dailyActiveTbody"></tbody>
            </table>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head"><h2>Tỷ lệ Đủ Điều kiện Thi — Khối CNTT K26</h2><span>IT216 chốt 95.0% gồm bảo lãnh</span></div>
              <div class="card-body"><div class="chart-box"><canvas id="chCnttTrend"></canvas></div></div>
            </div>
            <div class="card">
              <div class="card-head"><h2>Tỷ lệ Đủ Điều kiện Thi — Khối QTKD K26</h2><span>Bổ sung môn Digital Marketing</span></div>
              <div class="card-body"><div class="chart-box"><canvas id="chQtkdTrend"></canvas></div></div>
            </div>
          </div>

          <div class="card">
            <div class="card-head"><h2>Toàn bộ 45 Lớp-Môn KS26 Từ Đầu Khóa</h2><span id="hvCount">45 lớp-môn</span></div>
            <div class="filter-bar">
              <select id="fHvBlock" onchange="renderHvTable()">
                <option value="ALL">Tất cả khối (CNTT &amp; QTKD)</option>
                <option value="CNTT">Khối CNTT</option>
                <option value="QTKD">Khối QTKD</option>
              </select>
              <select id="fHvStatus" onchange="renderHvTable()">
                <option value="ALL">Tất cả mức đánh giá</option>
                <option value="Cần lưu ý">Cần lưu ý</option>
                <option value="Cần đôn đốc">Cần đôn đốc</option>
                <option value="Nhắc học liệu">Nhắc học liệu</option>
                <option value="Ổn định">Ổn định</option>
              </select>
              <input type="text" id="fHvKw" placeholder="Tìm lớp, mã môn hoặc Giảng viên bộ môn..." oninput="renderHvTable()" />
            </div>
            <table>
              <thead>
                <tr><th>Lớp</th><th>Mã môn</th><th>Giảng viên bộ môn</th><th>Đủ ĐK thi</th><th style="text-align:center;">Vắng CC</th><th style="text-align:center;">Thiếu BT</th><th style="text-align:center;">Trễ EL</th><th>Đánh giá</th></tr>
              </thead>
              <tbody id="hvTbody"></tbody>
            </table>
          </div>
        </section>

        <!-- ==================== P3: K24 THỰC TẬP ==================== -->
        <section id="v-k24" class="view">
          <div class="kpi-grid">
            <div class="kpi"><div class="kpi-l">Tổng quân số Khóa K24</div><div class="kpi-v">342 SV</div><div class="kpi-s">Đã phân luồng 6 nhóm học vụ</div></div>
            <div class="kpi hot"><div class="kpi-l">Sinh viên xét thực tập OJT</div><div class="kpi-v">188 SV</div><div class="kpi-s">Hà Nội: 145 SV · TP.HCM: 43 SV</div></div>
            <div class="kpi"><div class="kpi-l">Đủ điều kiện đi thực tập</div><div class="kpi-v">169 SV (89.9%)</div><div class="kpi-s">Chia theo 4 hướng chuyên môn</div></div>
            <div class="kpi"><div class="kpi-l">Tạm hoãn (Nợ &ge; 5 môn)</div><div class="kpi-v">19 SV (10.1%)</div><div class="kpi-s">Học trả nợ cơ sở cùng K25/K26</div></div>
          </div>
          <div class="grid-2">
            <div class="card"><div class="card-head"><h2>Phân bổ 188 SV K24 theo Hướng Chuyên môn</h2><span>Thực tập cuối khóa</span></div><div class="card-body"><div class="chart-box"><canvas id="chK24Tracks"></canvas></div></div></div>
            <div class="card"><div class="card-head"><h2>So sánh Cơ sở Hà Nội (145) &amp; TP.HCM (43)</h2><span>Theo từng hướng</span></div><div class="card-body"><div class="chart-box"><canvas id="chK24Campus"></canvas></div></div></div>
          </div>
          <div class="card">
            <div class="card-head"><h2>Bảng Phân luồng Thực tập K24 &amp; Nhóm Nợ môn Cơ sở</h2><span>122 SV nợ 18 môn (15 nợ C · 12 nợ JS · 3 nợ cả 2)</span></div>
            <table>
              <thead><tr><th>Hướng chuyên môn</th><th>Tiêu chí phân loại</th><th>Hà Nội</th><th>TP.HCM</th><th>Tổng SV</th><th>Tỷ lệ</th></tr></thead>
              <tbody id="k24Tbody"></tbody>
            </table>
          </div>
        </section>

        <!-- ==================== P4: WORKLANE & GV/TG ==================== -->
        <section id="v-worklane" class="view">
          <div class="kpi-grid">
            <div class="kpi"><div class="kpi-l">Nhân sự giảng dạy &amp; QLĐT</div><div class="kpi-v" id="kWlStaff">33 người</div><div class="kpi-s">Danh sách đang công tác</div></div>
            <div class="kpi"><div class="kpi-l">Tỷ lệ nộp báo cáo ngày</div><div class="kpi-v" id="kWlRep">65.5%</div><div class="kpi-s">Tháng 11 (21 ngày làm việc)</div></div>
            <div class="kpi"><div class="kpi-l">Công suất làm việc</div><div class="kpi-v" id="kWlUtil">66.5%</div><div class="kpi-s">3,684h / 5,544h định mức</div></div>
            <div class="kpi hot"><div class="kpi-l">Lỗi tác nghiệp GV/TG T11</div><div class="kpi-v" id="kWlViol">839 lượt</div><div class="kpi-s">Điểm danh, chấm bài &amp; nhật ký</div></div>
          </div>
          <div class="grid-2">
            <div class="card"><div class="card-head"><h2>Công suất &amp; Nộp Báo cáo theo 6 Khối/Phòng</h2><span>Đơn vị: %</span></div><div class="card-body"><div class="chart-box"><canvas id="chWlDept"></canvas></div></div></div>
            <div class="card"><div class="card-head"><h2>Phân loại Lỗi Tác nghiệp GV/TG Tháng 11</h2><span>839 lượt ghi nhận</span></div><div class="card-body"><div class="chart-box"><canvas id="chWlViol"></canvas></div></div></div>
          </div>
          <div class="card">
            <div class="card-head"><h2>Bảng Tổng hợp Hiệu suất 33 Nhân sự Tháng 11</h2><span id="wlStaffCnt">33 nhân sự</span></div>
            <div class="filter-bar" style="grid-template-columns:1fr 1fr;">
              <select id="fWlDept" onchange="renderWlTable()"><option value="ALL">Tất cả Khối / Phòng</option></select>
              <input type="text" id="fWlKw" placeholder="Tìm theo họ tên..." oninput="renderWlTable()" />
            </div>
            <table>
              <thead><tr><th>Họ và Tên</th><th>Khối / Phòng</th><th>Giờ khai báo</th><th>% Công suất</th><th>% Nộp BC ngày</th><th>% Giờ chuẩn</th></tr></thead>
              <tbody id="wlTbody"></tbody>
            </table>
          </div>
        </section>

        <!-- ==================== P5: PHẢN HỒI SINH VIÊN ==================== -->
        <section id="v-survey" class="view">
          <div class="seg-bar">
            <button class="seg-btn active" id="seg26" onclick="switchSurvey('ks26')">Khảo sát Định kỳ KS26 (343 sinh viên)</button>
            <button class="seg-btn" id="seg25" onclick="switchSurvey('ks25')">Khảo sát Thực tập OJT KS25 (321 phiếu)</button>
          </div>
          <div class="card">
            <div class="card-head">
              <h2 id="svChartTitle">Các nhóm khó khăn chính của Sinh viên KS26</h2>
              <a id="svDetailLink" class="btn" href="../../02_Thong_Ke_Dot_Xuat_Theo_Task/HTML_Chuyen_De_Le/ChuyenDe_02_KhaoSat_DinhKy_KhoKhan_SV_KS26_W50.html" target="_blank">Xem chi tiết phản hồi &rarr;</a>
            </div>
            <div class="card-body"><div class="chart-box" style="height:280px;"><canvas id="chSurvey"></canvas></div></div>
          </div>
          <div class="p-grid" id="svCards"></div>
        </section>

        <!-- ==================== N1: HỆ NGẮN HẠN — NHÓM CHƯƠNG TRÌNH ==================== -->
        <section id="v-nh-overview" class="view">
          <div class="kpi-grid">
            <div class="kpi"><div class="kpi-l">Tổng lớp đang mở</div><div class="kpi-v">{st['totalActiveClasses']} lớp</div><div class="kpi-s">{st['lmsMatchedClasses']} lớp đã khớp dữ liệu LMS</div></div>
            <div class="kpi"><div class="kpi-l">Tổng học viên theo học</div><div class="kpi-v">{st['totalStudents']} HV</div><div class="kpi-s">Phân bổ qua {len(st['groupSummary'])} nhóm khóa học</div></div>
            <div class="kpi"><div class="kpi-l">Đội ngũ Mentor đứng lớp</div><div class="kpi-v">{st['totalMentors']} Mentor</div><div class="kpi-s">{st['totalSessions']} buổi giảng · {st['totalHours']} giờ</div></div>
            <div class="kpi hot"><div class="kpi-l">Lớp cần lưu ý (&gt;20%)</div><div class="kpi-v">{data['stDist']['red']} / {st['lmsMatchedClasses']} lớp</div><div class="kpi-s">Tập trung ở nhóm Lập trình Ứng dụng</div></div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head"><h2>So sánh Vắng Chuyên cần &amp; Thiếu Bài tập theo Nhóm Khóa học</h2><span>Đơn vị: %</span></div>
              <div class="card-body"><div class="chart-box"><canvas id="chNhGroups"></canvas></div></div>
            </div>
            <div class="card">
              <div class="card-head"><h2>Quy mô Học viên theo Nhóm Chương trình Ngắn hạn</h2><span>{st['totalStudents']} học viên</span></div>
              <div class="card-body"><div class="chart-box"><canvas id="chNhStudents"></canvas></div></div>
            </div>
          </div>

          <div class="card">
            <div class="card-head"><h2>Bảng Tổng hợp Chất lượng theo Nhóm Chương trình Ngắn hạn</h2><span>Trả lời nhanh nhóm khóa nào đang ổn định / cần hỗ trợ</span></div>
            <table>
              <thead>
                <tr>
                  <th>Nhóm Chương trình Đào tạo</th>
                  <th>Số lớp</th>
                  <th>Học viên</th>
                  <th>Số buổi / Giờ</th>
                  <th style="text-align:center;">Vắng CC TB</th>
                  <th style="text-align:center;">Thiếu BT TB</th>
                  <th>Lớp cần lưu ý</th>
                </tr>
              </thead>
              <tbody id="nhGroupTbody"></tbody>
            </table>
          </div>
        </section>

        <!-- ==================== N2: HỆ NGẮN HẠN — CHI TIẾT 26 LỚP ==================== -->
        <section id="v-nh-classes" class="view">
          <div class="card">
            <div class="card-head">
              <div>
                <h2>Danh sách Chi tiết {st['totalActiveClasses']} Lớp Hệ Ngắn hạn Đang Hoạt động</h2>
                <span>Lọc theo nhóm khóa học hoặc tìm nhanh mã lớp, tên Mentor</span>
              </div>
              <div class="legend-bar">
                <span class="badge b-green">&lt; 10% Ổn định</span>
                <span class="badge b-amber">10% – 20% Đôn đốc</span>
                <span class="badge b-red">&gt; 20% Cần lưu ý</span>
              </div>
            </div>
            <div class="filter-bar">
              <select id="fNhGroup" onchange="renderNhTable()">
                <option value="ALL">Tất cả nhóm khóa học</option>
              </select>
              <select id="fNhStatus" onchange="renderNhTable()">
                <option value="ALL">Tất cả mức đánh giá</option>
                <option value="RED">Cần lưu ý (&gt; 20%)</option>
                <option value="AMBER">Cần đôn đốc (10% – 20%)</option>
                <option value="GREEN">Ổn định (&lt; 10%)</option>
              </select>
              <input type="text" id="fNhKw" placeholder="Tìm mã lớp, tên môn học hoặc Mentor..." oninput="renderNhTable()" />
            </div>
            <table>
              <thead>
                <tr>
                  <th>Mã lớp</th>
                  <th>Nhóm khóa học</th>
                  <th>Mentor phụ trách</th>
                  <th>Sĩ số</th>
                  <th>Buổi / Giờ</th>
                  <th style="text-align:center;">Vắng CC</th>
                  <th style="text-align:center;">Thiếu BT</th>
                  <th>Đánh giá</th>
                </tr>
              </thead>
              <tbody id="nhClassTbody"></tbody>
            </table>
          </div>
        </section>

        <!-- ==================== N3: HỆ NGẮN HẠN — MENTOR ==================== -->
        <section id="v-nh-mentor" class="view">
          <div class="card">
            <div class="card-head">
              <h2>Top 10 Mentor Có Khối lượng Giảng dạy Cao nhất ({st.get('periodLabel', 'Tháng 11/2026')})</h2>
              <a class="btn" href="06_TaiChinh_ChamCong_Mentor_He_Ngan_Han.html" target="_blank">Mở bảng chấm công đầy đủ &rarr;</a>
            </div>
            <div class="card-body"><div class="chart-box" style="height:290px;"><canvas id="chNhMentors"></canvas></div></div>
          </div>
          <div class="card">
            <div class="card-head"><h2>Danh sách Hoạt động Giảng dạy của {st['totalMentors']} Mentor Hệ Ngắn hạn</h2><span>Tổng {st['totalSessions']} buổi · {st['totalHours']} giờ</span></div>
            <table>
              <thead><tr><th>STT</th><th>Họ tên Mentor</th><th>Cơ sở / Hình thức</th><th>Số lớp phụ trách</th><th>Số buổi dạy</th><th>Tổng số giờ</th></tr></thead>
              <tbody id="nhMentorTbody"></tbody>
            </table>
          </div>
        </section>

      </div>
    </main>
  </div>

  <script>
    Chart.register(ChartDataLabels);
    const D = {json.dumps(data, ensure_ascii=False)};
    const FONT = 'Be Vietnam Pro';
    const VIEW_TITLES = {{
      'v-home': 'Toàn cảnh Chất lượng Đào tạo — Hệ Dài hạn PTIT & Hệ Ngắn hạn',
      'v-weekly': 'Hệ PTIT · Tổng hợp Giao ban Tuần',
      'v-hocvu': 'Hệ PTIT · Báo cáo Ngày theo Khối & Điều kiện Dự thi',
      'v-k24': 'Hệ PTIT · Phân luồng & Thực tập Cuối khóa K24',
      'v-worklane': 'Hệ PTIT · Công việc & Kỷ luật Giảng dạy (GV/TG)',
      'v-survey': 'Hệ PTIT · Phản hồi Sinh viên (KS26 & KS25 OJT)',
      'v-nh-overview': 'Hệ Ngắn hạn · Tổng quan theo Nhóm Chương trình Đào tạo',
      'v-nh-classes': 'Hệ Ngắn hạn · Chi tiết Các lớp Đang Hoạt động',
      'v-nh-mentor': 'Hệ Ngắn hạn · Hoạt động Giảng dạy & Thù lao Mentor'
    }};

    function esc(s) {{ return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }}
    function switchView(vid, btn) {{
      document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
      document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
      const el = document.getElementById(vid);
      if (el) el.classList.add('active');
      if (btn) btn.classList.add('active');
      document.getElementById('topTitle').textContent = VIEW_TITLES[vid] || '';
      window.scrollTo({{ top: 0, behavior: 'instant' }});
    }}
    function jumpTo(vid) {{ switchView(vid, document.querySelector('.nav-btn[data-view="' + vid + '"]')); }}

    function tlClass(val) {{
      if (val === null || val === undefined) return 'b-slate';
      if (val > 20) return 'tl-red';
      if (val >= 10) return 'tl-amber';
      return 'tl-green';
    }}
    function tlCell(val, delta) {{
      if (val === null || val === undefined) return '<span class="badge b-slate">Chưa có</span>';
      let dHtml = '';
      if (delta !== null && delta !== undefined) {{
        if (delta > 0) dHtml = `<span class="tl-delta">&#9650; +${{delta.toFixed(1)}}%</span>`;
        else if (delta < 0) dHtml = `<span class="tl-delta">&#9660; ${{delta.toFixed(1)}}%</span>`;
        else dHtml = `<span class="tl-delta">= 0.0%</span>`;
      }}
      return `<span class="tl-pill ${{tlClass(val)}}">${{val.toFixed(1)}}%${{dHtml}}</span>`;
    }}

    let activeDailyBlock = 'ALL';
    function filterDailyBlock(key, btn) {{
      activeDailyBlock = key;
      document.querySelectorAll('#dailyBlockBar .seg-btn').forEach(b => b.classList.remove('active'));
      if (btn) btn.classList.add('active');
      renderDailyActiveTable();
    }}
    function renderDailyActiveTable() {{
      const rows = (D.dailyActive || []).filter(r => activeDailyBlock === 'ALL' || r.groupKey === activeDailyBlock);
      const bMap = {{ 'Cần lưu ý': 'b-red', 'Cần đôn đốc': 'b-amber', 'Nhắc học liệu': 'b-blue', 'Ổn định': 'b-green' }};
      document.getElementById('dailyActiveTbody').innerHTML = rows.map(r => `
        <tr>
          <td><span class="badge b-slate">${{esc(r.groupLabel)}}</span></td>
          <td class="td-strong">${{esc(r.className)}}</td>
          <td>${{esc(r.lecturer)}}</td>
          <td class="td-strong">${{r.elig}}/${{r.total}} (${{r.eligPct}}%)</td>
          <td style="text-align:center;">${{tlCell(r.cc, r.dCc)}}</td>
          <td style="text-align:center;">${{tlCell(r.bt, r.dBt)}}</td>
          <td style="text-align:center;">${{tlCell(r.el, r.dEl)}}</td>
          <td><span class="badge ${{bMap[r.status] || 'b-slate'}}">${{esc(r.status)}}</span></td>
        </tr>
      `).join('');
    }}

    function renderHvTable() {{
      const bl = document.getElementById('fHvBlock').value;
      const st = document.getElementById('fHvStatus').value;
      const kw = document.getElementById('fHvKw').value.trim().toLowerCase();
      const rows = D.ks26.rows.filter(r => {{
        if (bl !== 'ALL' && r.block !== bl) return false;
        if (st !== 'ALL' && r.status !== st) return false;
        if (kw && !(r.className.toLowerCase().includes(kw) || r.courseCode.toLowerCase().includes(kw) || r.lecturer.toLowerCase().includes(kw))) return false;
        return true;
      }});
      document.getElementById('hvCount').textContent = rows.length + ' / ' + D.ks26.rows.length + ' lớp-môn';
      const bMap = {{ 'Cần lưu ý': 'b-red', 'Cần đôn đốc': 'b-amber', 'Nhắc học liệu': 'b-blue', 'Ổn định': 'b-green' }};
      document.getElementById('hvTbody').innerHTML = rows.map(r => `
        <tr>
          <td class="td-strong">${{esc(r.className)}}</td>
          <td>${{esc(r.courseCode)}}</td>
          <td>${{esc(r.lecturer)}}</td>
          <td class="td-strong">${{r.elig}}/${{r.total}} (${{r.eligPct}}%)</td>
          <td style="text-align:center;">${{tlCell(r.cc, r.dCc)}}</td>
          <td style="text-align:center;">${{tlCell(r.bt, r.dBt)}}</td>
          <td style="text-align:center;">${{tlCell(r.el, r.dEl)}}</td>
          <td><span class="badge ${{bMap[r.status] || 'b-slate'}}">${{esc(r.status)}}</span></td>
        </tr>
      `).join('');
    }}

    function renderWlTable() {{
      const dp = document.getElementById('fWlDept').value;
      const kw = document.getElementById('fWlKw').value.trim().toLowerCase();
      const rows = D.worklane.staff.filter(s => (dp === 'ALL' || s.dept === dp) && (!kw || s.name.toLowerCase().includes(kw)));
      document.getElementById('wlStaffCnt').textContent = rows.length + ' nhân sự';
      document.getElementById('wlTbody').innerHTML = rows.map(s => `
        <tr><td class="td-strong">${{esc(s.name)}}</td><td>${{esc(s.dept)}}</td><td>${{s.loggedH}}h</td><td class="td-strong">${{s.utilRate}}%</td><td>${{s.reportRate}}%</td><td>${{s.masterRate}}%</td></tr>
      `).join('');
    }}

    function renderNhTable() {{
      const gr = document.getElementById('fNhGroup').value;
      const st = document.getElementById('fNhStatus').value;
      const kw = document.getElementById('fNhKw').value.trim().toLowerCase();
      const rows = (D.shortterm.classes || []).filter(c => {{
        if (gr !== 'ALL' && c.programGroup !== gr) return false;
        const ccV = c.cc ? c.cc.percent : -1;
        const btV = c.bt ? c.bt.percent : -1;
        const isRed = ccV > 20 || btV > 20;
        const isAmb = !isRed && (ccV >= 10 || btV >= 10);
        const isGrn = c.lmsMatched && !isRed && !isAmb;
        if (st === 'RED' && !isRed) return false;
        if (st === 'AMBER' && !isAmb) return false;
        if (st === 'GREEN' && !isGrn) return false;
        if (kw && !(c.className.toLowerCase().includes(kw) || c.mentorName.toLowerCase().includes(kw) || (c.courseName||'').toLowerCase().includes(kw))) return false;
        return true;
      }});
      document.getElementById('nhClassTbody').innerHTML = rows.map(c => {{
        const ccV = c.cc ? c.cc.percent : null;
        const btV = c.bt ? c.bt.percent : null;
        const statusLbl = !c.lmsMatched ? '<span class="badge b-slate">Theo dõi TKB</span>' : ((ccV > 20 || btV > 20) ? '<span class="badge b-red">Cần lưu ý</span>' : ((ccV >= 10 || btV >= 10) ? '<span class="badge b-amber">Cần đôn đốc</span>' : '<span class="badge b-green">Ổn định</span>'));
        return `<tr>
          <td class="td-strong">${{esc(c.className)}}</td>
          <td>${{esc(c.programGroup)}}</td>
          <td>${{esc(c.mentorName)}}</td>
          <td>${{c.totalStudents || '—'}}</td>
          <td>${{c.sessions}} buổi / ${{c.hours}}h</td>
          <td style="text-align:center;">${{tlCell(ccV, null)}}</td>
          <td style="text-align:center;">${{tlCell(btV, null)}}</td>
          <td>${{statusLbl}}</td>
        </tr>`;
      }}).join('');
    }}

    let surveyChart = null;
    function switchSurvey(which) {{
      document.getElementById('seg26').classList.toggle('active', which === 'ks26');
      document.getElementById('seg25').classList.toggle('active', which === 'ks25');
      const arr = D.surveys[which] || [];
      document.getElementById('svChartTitle').textContent = which === 'ks26' ? 'Các nhóm khó khăn chính của Sinh viên KS26 (343 sinh viên)' : 'Các trở ngại thực tập OJT của Sinh viên KS25 (321 phiếu)';
      document.getElementById('svDetailLink').href = which === 'ks26'
        ? '../../02_Thong_Ke_Dot_Xuat_Theo_Task/HTML_Chuyen_De_Le/ChuyenDe_02_KhaoSat_DinhKy_KhoKhan_SV_KS26_W50.html'
        : '../../02_Thong_Ke_Dot_Xuat_Theo_Task/HTML_Chuyen_De_Le/ChuyenDe_03_KhaoSat_ThucTap_OJT_KhoKhan_SV_KS25_W50.html';
      document.getElementById('svCards').innerHTML = arr.map((x, i) => `
        <div class="p-card"><div class="p-top"><h3 class="p-title">${{i+1}}. ${{esc(x.name)}}</h3><span class="badge b-red">${{x.cnt}} SV · ${{x.pct}}%</span></div><p class="p-desc">${{esc(x.note)}}</p><div class="p-act">${{esc(x.act)}}</div></div>
      `).join('');
      if (surveyChart) surveyChart.destroy();
      surveyChart = new Chart(document.getElementById('chSurvey'), {{
        type: 'bar',
        data: {{ labels: arr.map(x => x.name), datasets: [{{ data: arr.map(x => x.cnt), backgroundColor: '#BC2228', borderRadius: 6, barThickness: 20 }}] }},
        options: {{
          indexAxis: 'y', responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ right: 78 }} }},
          plugins: {{ legend: {{ display: false }}, datalabels: {{ anchor: 'end', align: 'end', color: '#0f172a', font: {{ family: FONT, size: 11.5, weight: '600' }}, formatter: (v, c) => v + ' SV (' + arr[c.dataIndex].pct + '%)' }} }},
          scales: {{ x: {{ beginAtZero: true, grid: {{ color: '#f1f5f9' }} }}, y: {{ grid: {{ display: false }}, ticks: {{ font: {{ family: FONT, size: 12, weight: '500' }} }} }} }}
        }}
      }});
    }}

    function initAll() {{
      const sc = D.ks26.statusCount;
      document.getElementById('kWRed').textContent = sc['Cần lưu ý'] || 0;
      document.getElementById('kWAmb').textContent = sc['Cần đôn đốc'] || 0;
      document.getElementById('kWBlu').textContent = sc['Nhắc học liệu'] || 0;
      document.getElementById('kWGrn').textContent = sc['Ổn định'] || 0;

      document.getElementById('dailyBlockGrid').innerHTML = (D.dailyBlockCards || []).map(b => `
        <div class="kpi ${{b.avgCc > 20 || b.avgBt > 20 ? 'hot' : ''}}">
          <div class="kpi-l">${{esc(b.title)}}</div>
          <div class="kpi-v">${{b.eligPct}}% Đủ ĐK</div>
          <div class="kpi-s">${{esc(b.sub)}} · ${{b.elig}}/${{b.total}} SV</div>
          <div class="blk-mini-row">
            <span class="badge ${{b.avgCc > 20 ? 'b-red' : (b.avgCc >= 10 ? 'b-amber' : 'b-green')}}">CC ${{b.avgCc}}%</span>
            <span class="badge ${{b.avgBt > 20 ? 'b-red' : (b.avgBt >= 10 ? 'b-amber' : 'b-green')}}">BT ${{b.avgBt}}%</span>
            <span class="badge ${{b.avgEl > 20 ? 'b-red' : (b.avgEl >= 10 ? 'b-amber' : 'b-green')}}">EL ${{b.avgEl}}%</span>
          </div>
        </div>
      `).join('');

      document.getElementById('k24Tbody').innerHTML = D.k24.tracks.map(t => `
        <tr><td class="td-strong">${{esc(t.track)}}</td><td>${{esc(t.criteria)}}</td><td>${{t.hn}}</td><td>${{t.hcm}}</td><td class="td-strong">${{t.total}}</td><td><span class="badge b-red">${{t.pct}}%</span></td></tr>
      `).join('');

      document.getElementById('kWlStaff').textContent = D.worklane.summary.staff + ' người';
      document.getElementById('kWlRep').textContent = D.worklane.summary.reportRate + '%';
      document.getElementById('kWlUtil').textContent = D.worklane.summary.utilRate + '%';
      document.getElementById('kWlViol').textContent = D.worklane.violTotal + ' lượt';

      const deptSel = document.getElementById('fWlDept');
      D.worklane.depts.forEach(d => {{ const o = document.createElement('option'); o.value = d.dept; o.textContent = d.dept + ' (' + d.staff + ')'; deptSel.appendChild(o); }});

      const nhGrps = D.shortterm.groupSummary || [];
      const nhSel = document.getElementById('fNhGroup');
      nhGrps.forEach(g => {{ const o = document.createElement('option'); o.value = g.programGroup; o.textContent = g.programGroup + ' (' + g.classCount + ' lớp)'; nhSel.appendChild(o); }});

      document.getElementById('nhGroupTbody').innerHTML = nhGrps.map(g => `
        <tr>
          <td class="td-strong">${{esc(g.programGroup)}}</td>
          <td>${{g.classCount}} lớp (${{g.lmsMatchedCount}} LMS)</td>
          <td class="td-strong">${{g.studentCount}} HV</td>
          <td>${{g.sessions}} buổi / ${{g.hours}}h</td>
          <td style="text-align:center;">${{tlCell(g.avgCc, null)}}</td>
          <td style="text-align:center;">${{tlCell(g.avgBt, null)}}</td>
          <td><span class="badge ${{g.redClasses > 0 ? 'b-red' : 'b-green'}}">${{g.redClasses}} lớp</span></td>
        </tr>
      `).join('');

      document.getElementById('nhMentorTbody').innerHTML = (D.shortterm.mentors || []).map((m, i) => `
        <tr><td>${{i+1}}</td><td class="td-strong">${{esc(m.name)}}</td><td>${{esc(m.branch)}}</td><td>${{m.classCount}} lớp</td><td>${{m.sessions}} buổi</td><td class="td-strong">${{m.hours}} giờ</td></tr>
      `).join('');

      renderDailyActiveTable();
      renderHvTable();
      renderWlTable();
      renderNhTable();
      switchSurvey('ks26');

      // HOME CHARTS
      new Chart(document.getElementById('chHomeCompare'), {{
        type: 'bar',
        data: {{
          labels: ['Chuyên cần', 'Giảng dạy', 'Học liệu & BT', 'Phản hồi & ĐR'],
          datasets: [
            {{ label: 'Hệ Dài hạn PTIT', data: D.ptitHealth.pillars.map(p => p.score || 0), backgroundColor: '#BC2228', borderRadius: 5 }},
            {{ label: 'Hệ Ngắn hạn', data: D.shorttermHealth.pillars.map(p => p.score || 0), backgroundColor: '#2563EB', borderRadius: 5 }}
          ]
        }},
        options: {{
          responsive: true, maintainAspectRatio: false,
          plugins: {{ legend: {{ position: 'top', align: 'end', labels: {{ font: {{ family: FONT, size: 11.5 }}, boxWidth: 12 }} }}, datalabels: {{ anchor: 'end', align: 'top', color: '#334155', font: {{ family: FONT, size: 10.5, weight: '600' }}, formatter: v => v > 0 ? v : '—' }} }},
          scales: {{ x: {{ grid: {{ display: false }}, ticks: {{ font: {{ family: FONT, size: 11.5 }} }} }}, y: {{ beginAtZero: true, max: 110, grid: {{ color: '#f1f5f9' }} }} }}
        }}
      }});

      new Chart(document.getElementById('chHomeDist'), {{
        type: 'bar',
        data: {{
          labels: ['Hệ Dài hạn PTIT (20 lớp hiện hành)', 'Hệ Ngắn hạn (24 lớp trên LMS)'],
          datasets: [
            {{ label: 'Ổn định (<10%)', data: [D.ptitDist.green, D.stDist.green], backgroundColor: '#10B981', borderRadius: 4 }},
            {{ label: 'Cần đôn đốc (10–20%)', data: [D.ptitDist.amber, D.stDist.amber], backgroundColor: '#F59E0B', borderRadius: 4 }},
            {{ label: 'Cần lưu ý (>20%)', data: [D.ptitDist.red, D.stDist.red], backgroundColor: '#BC2228', borderRadius: 4 }}
          ]
        }},
        options: {{
          indexAxis: 'y', responsive: true, maintainAspectRatio: false,
          plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ family: FONT, size: 11.5 }}, boxWidth: 12 }} }}, datalabels: {{ color: '#ffffff', font: {{ family: FONT, size: 12, weight: '700' }}, formatter: v => v > 0 ? v : '' }} }},
          scales: {{ x: {{ stacked: true, grid: {{ color: '#f1f5f9' }} }}, y: {{ stacked: true, grid: {{ display: false }}, ticks: {{ font: {{ family: FONT, size: 12, weight: '500' }} }} }} }}
        }}
      }});

      // PTIT CHARTS
      const top10 = [...D.ks26.rows].sort((a,b) => (b.cc + b.bt) - (a.cc + a.bt)).slice(0, 10);
      new Chart(document.getElementById('chWeeklyTop'), {{
        type: 'bar',
        data: {{
          labels: top10.map(r => r.className.replace('KS26-','').replace('K26-','') + ' · ' + r.courseCode.replace('-K26','')),
          datasets: [{{ label: 'Vắng CC (%)', data: top10.map(r => r.cc), backgroundColor: '#BC2228', borderRadius: 4 }}, {{ label: 'Thiếu BT (%)', data: top10.map(r => r.bt), backgroundColor: '#F59E0B', borderRadius: 4 }}]
        }},
        options: {{ responsive: true, maintainAspectRatio: false, plugins: {{ legend: {{ position: 'top', align: 'end' }}, datalabels: {{ display: false }} }}, scales: {{ x: {{ grid: {{ display: false }} }}, y: {{ beginAtZero: true, max: 65, ticks: {{ callback: v => v + '%' }} }} }} }}
      }});

      function makeTrend(cid, arr, col) {{
        new Chart(document.getElementById(cid), {{
          type: 'bar',
          data: {{ labels: arr.map(x => x.label), datasets: [{{ data: arr.map(x => x.pct), backgroundColor: col, borderRadius: 6, barThickness: 22 }}] }},
          options: {{ indexAxis: 'y', responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ right: 56 }} }}, plugins: {{ legend: {{ display: false }}, datalabels: {{ anchor: 'end', align: 'end', color: '#0f172a', font: {{ family: FONT, size: 11.5, weight: '600' }}, formatter: v => v + '%' }} }}, scales: {{ x: {{ max: 105, ticks: {{ callback: v => v + '%' }} }}, y: {{ grid: {{ display: false }}, ticks: {{ font: {{ family: FONT, size: 11.5 }} }} }} }} }}
        }});
      }}
      makeTrend('chCnttTrend', D.ks26.cnttTrend, '#BC2228');
      makeTrend('chQtkdTrend', D.ks26.qtkdTrend, '#059669');

      new Chart(document.getElementById('chK24Tracks'), {{
        type: 'bar',
        data: {{ labels: D.k24.tracks.map(t => t.track), datasets: [{{ data: D.k24.tracks.map(t => t.total), backgroundColor: ['#BC2228', '#2563EB', '#7C3AED', '#F59E0B', '#0D9488'], borderRadius: 6, barThickness: 22 }}] }},
        options: {{ indexAxis: 'y', responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ right: 72 }} }}, plugins: {{ legend: {{ display: false }}, datalabels: {{ anchor: 'end', align: 'end', color: '#0f172a', font: {{ family: FONT, size: 11.5, weight: '600' }}, formatter: (v, c) => v + ' SV (' + D.k24.tracks[c.dataIndex].pct + '%)' }} }}, scales: {{ x: {{ max: 72 }}, y: {{ grid: {{ display: false }} }} }} }}
      }});

      new Chart(document.getElementById('chK24Campus'), {{
        type: 'bar',
        data: {{ labels: D.k24.tracks.map(t => t.track.split(' ').slice(0,2).join(' ')), datasets: [{{ label: 'Hà Nội', data: D.k24.tracks.map(t => t.hn), backgroundColor: '#BC2228', borderRadius: 5 }}, {{ label: 'TP.HCM', data: D.k24.tracks.map(t => t.hcm), backgroundColor: '#2563EB', borderRadius: 5 }}] }},
        options: {{ responsive: true, maintainAspectRatio: false, plugins: {{ legend: {{ position: 'top', align: 'end' }}, datalabels: {{ anchor: 'end', align: 'top', color: '#334155', font: {{ size: 10.5, weight: '600' }} }} }}, scales: {{ x: {{ grid: {{ display: false }} }}, y: {{ beginAtZero: true, max: 52 }} }} }}
      }});

      new Chart(document.getElementById('chWlDept'), {{
        type: 'bar',
        data: {{ labels: D.worklane.depts.map(d => d.dept.replace('Khối ','')), datasets: [{{ label: '% Công suất', data: D.worklane.depts.map(d => d.utilRate), backgroundColor: '#BC2228', borderRadius: 5 }}, {{ label: '% Nộp BC ngày', data: D.worklane.depts.map(d => d.reportRate), backgroundColor: '#94A3B8', borderRadius: 5 }}] }},
        options: {{ responsive: true, maintainAspectRatio: false, plugins: {{ legend: {{ position: 'top', align: 'end' }}, datalabels: {{ display: false }} }}, scales: {{ x: {{ grid: {{ display: false }} }}, y: {{ beginAtZero: true, max: 100, ticks: {{ callback: v => v + '%' }} }} }} }}
      }});

      new Chart(document.getElementById('chWlViol'), {{
        type: 'bar',
        data: {{ labels: D.worklane.violByType.map(v => v.type.slice(0,28)), datasets: [{{ data: D.worklane.violByType.map(v => v.count), backgroundColor: '#D97706', borderRadius: 6, barThickness: 20 }}] }},
        options: {{ indexAxis: 'y', responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ right: 56 }} }}, plugins: {{ legend: {{ display: false }}, datalabels: {{ anchor: 'end', align: 'end', color: '#0f172a', font: {{ size: 11.5, weight: '600' }} }} }}, scales: {{ x: {{ beginAtZero: true }}, y: {{ grid: {{ display: false }} }} }} }}
      }});

      // SHORT-TERM CHARTS
      new Chart(document.getElementById('chNhGroups'), {{
        type: 'bar',
        data: {{
          labels: nhGrps.map(g => g.programGroup.split(' (')[0]),
          datasets: [
            {{ label: 'Vắng CC TB (%)', data: nhGrps.map(g => g.avgCc || 0), backgroundColor: '#BC2228', borderRadius: 5 }},
            {{ label: 'Thiếu bài tập TB (%)', data: nhGrps.map(g => g.avgBt || 0), backgroundColor: '#F59E0B', borderRadius: 5 }}
          ]
        }},
        options: {{ responsive: true, maintainAspectRatio: false, plugins: {{ legend: {{ position: 'top', align: 'end' }}, datalabels: {{ anchor: 'end', align: 'top', color: '#334155', font: {{ size: 10.5, weight: '600' }}, formatter: v => v + '%' }} }}, scales: {{ x: {{ grid: {{ display: false }} }}, y: {{ beginAtZero: true, max: 50, ticks: {{ callback: v => v + '%' }} }} }} }}
      }});

      new Chart(document.getElementById('chNhStudents'), {{
        type: 'doughnut',
        data: {{
          labels: nhGrps.map(g => g.programGroup.split(' (')[0]),
          datasets: [{{ data: nhGrps.map(g => g.studentCount), backgroundColor: ['#BC2228', '#2563EB', '#10B981', '#F59E0B', '#7C3AED'], borderWidth: 2, borderColor: '#ffffff' }}]
        }},
        options: {{ responsive: true, maintainAspectRatio: false, cutout: '58%', plugins: {{ legend: {{ position: 'right', labels: {{ font: {{ family: FONT, size: 11.5 }}, boxWidth: 12 }} }}, datalabels: {{ color: '#ffffff', font: {{ size: 11.5, weight: '700' }}, formatter: v => v > 0 ? v + ' HV' : '' }} }} }}
      }});

      const topM = (D.shortterm.mentors || []).slice(0, 10);
      new Chart(document.getElementById('chNhMentors'), {{
        type: 'bar',
        data: {{ labels: topM.map(m => m.name), datasets: [{{ data: topM.map(m => m.hours), backgroundColor: '#BC2228', borderRadius: 6, barThickness: 20 }}] }},
        options: {{ indexAxis: 'y', responsive: true, maintainAspectRatio: false, layout: {{ padding: {{ right: 64 }} }}, plugins: {{ legend: {{ display: false }}, datalabels: {{ anchor: 'end', align: 'end', color: '#0f172a', font: {{ size: 11.5, weight: '600' }}, formatter: v => v + ' giờ' }} }}, scales: {{ x: {{ beginAtZero: true }}, y: {{ grid: {{ display: false }} }} }} }}
      }});
    }}

    if (document.fonts && document.fonts.ready) {{ document.fonts.ready.then(initAll); }}
    else {{ window.addEventListener('load', initAll); }}
  </script>
</body>
</html>
"""
    HUB_OUT.write_text(html_doc, encoding="utf-8-sig")
    return HUB_OUT


if __name__ == "__main__":
    p = build_native_portal()
    d = _load_portal_data()
    print(f"✅ Built 2-System Rikkei Education Portal -> {p} ({p.stat().st_size:,} bytes)")
    print(f"   PTIT Quality Score      : {d['ptitHealth']['overall']}/100 ({d['ptitHealth']['label']})")
    print(f"   Short-term Quality Score: {d['shorttermHealth']['overall']}/100 ({d['shorttermHealth']['label']})")
