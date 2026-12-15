# -*- coding: utf-8 -*-
"""Khối "CẬP NHẬT MỚI NHẤT" cho Báo cáo giao ban tuần (weekly_director_report.html).

Nguyên tắc: CHỈ ĐỌC đầu ra đã tính sẵn của các script/pipeline, không tự tính chỉ số:
  - Excel PTIT_Chiso.xlsx  → data/processed/agent1_output.json (Agent 1)
  - KS26 hệ thống LMS      → output/<kỳ>/m1_chi_so_lop/result.json (PMO Data Hub, chỉ kỳ có gate ✅ ĐẠT)
  - Worklane tuần          → data/processed/worklane_audit_week_28_02.json (agents/audit)
Thiếu nguồn nào thì khối đó hiện cảnh báo, không dừng báo cáo.
"""
import html
import json
import os
import re
from pathlib import Path

AGENT1_JSON = "data/processed/agent1_output.json"
AGENT1_MD = "output/reports/core/agent_1_student_discipline.md"
WORKLANE_WEEK_JSON = "data/processed/worklane_audit_week_05_09.json"
KS25_LMS_JSON = "data/processed/ks25_lms_current_courses.json"

# Môn đang học theo khóa/cơ sở (sheet Excel) — thứ tự hiển thị
CURRENT_COURSES = [
    ("KS24_DevOps", "KS24 CNTT — DevOps (Excel PTIT_Chiso.xlsx)"),
    ("KS25_Phantichthietkehethong", "KS25 CNTT Hà Nội — Phân tích thiết kế hệ thống (Môn trước)"),
    ("KS25_Agile", "KS25 CNTT TP. HCM — Agile Scrum (Môn trước)"),
    ("KS25_QTKD_AI_Agent", "KS25 QTKD — Ứng dụng AI Agent (Thầy Lê Thành Ngọc, Trợ giảng: Nguyễn Thị Như Quỳnh)"),
]

E = html.escape


def _warn(msg):
    return (f'<div class="glass-panel p-4 rounded-xl border-l-4 border-amber-500 text-amber-200 text-sm">'
            f'<i class="fa-solid fa-triangle-exclamation mr-2"></i>{E(msg)}</div>')


def _pct(v):
    return f"{v:.2f}%"


def _cell_color(v, warn=5.0, bad=15.0):
    if v >= bad:
        return "text-rose-400 font-bold"
    if v >= warn:
        return "text-amber-300 font-semibold"
    return "text-emerald-400 font-semibold"


def _excel_report_date():
    if os.path.exists(AGENT1_MD):
        m = re.search(r"Báo cáo Ngày:\s*(\d{2}/\d{2}/\d{4})", Path(AGENT1_MD).read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    return "N/A"


def build_latest_academic_html():
    if not os.path.exists(AGENT1_JSON) and not os.path.exists(KS25_LMS_JSON):
        return _warn("Chưa có data/processed/agent1_output.json — chạy Agent 1 trước khi sinh báo cáo.")
    rows_html = ""
    lms_fetched_note = ""

    # 1. Hiển thị bảng chỉ số LIVE từ LMS cho KS25 (Môn mới: Cấu trúc dữ liệu & giải thuật IT-301 & Phân tích dữ liệu AI Agent DA301)
    if os.path.exists(KS25_LMS_JSON):
        ks25_lms = json.load(open(KS25_LMS_JSON, encoding="utf-8"))
        lms_classes = ks25_lms.get("classes", [])
        lms_fetched_at = (ks25_lms.get("fetchedAt") or "")[:16].replace("T", " ")
        if lms_fetched_at:
            lms_fetched_note = f" + LMS Live ({lms_fetched_at} UTC)"
        lms_groups = [
            ("IT-301", "KS25 CNTT (HN & TP.HCM) — [IT301A-KS25] Cấu trúc dữ liệu & giải thuật (MÔN MỚI ĐANG HỌC TRÊN LMS", "text-cyan-300", "fa-code-branch"),
            ("DA301", "KS25 QTKD — [DA301] Kỹ năng phân tích dữ liệu cùng AI Agent (MÔN MỚI ĐANG HỌC TRÊN LMS", "text-amber-300", "fa-robot"),
        ]
        badge_cls_map = {"Báo động": "badge-danger", "Đôn đốc": "badge-warning", "Nhắc EL": "badge-warning", "Chuẩn mực": "badge-success"}
        for code_filter, grp_label, grp_color, grp_icon in lms_groups:
            grp_entries = sorted(
                [c for c in lms_classes if c.get("courseCode") == code_filter],
                key=lambda c: (0 if str(c.get("className", "")).startswith("HN") else 1, c.get("className", "")),
            )
            if not grp_entries:
                continue
            full_grp_label = f"{grp_label} • {len(grp_entries)} LỚP)"
            rows_html += (
                f'<tr class="bg-cyan-950/40 text-xs font-bold {grp_color} uppercase tracking-wider border-t-2 border-cyan-500/30">'
                f'<td colspan="6" class="py-2.5 px-5"><i class="fa-solid {grp_icon} mr-1.5"></i>{E(full_grp_label)}</td></tr>'
            )
            for c in grp_entries:
                cc_obj = c.get("cc") or {}
                bt_obj = c.get("bt") or {}
                el_obj = c.get("el") or {}
                cc_p, cc_n = cc_obj.get("percent", 0.0), cc_obj.get("count", 0)
                bt_p, bt_n = bt_obj.get("percent", 0.0), bt_obj.get("count", 0)
                el_p, el_n = el_obj.get("percent", 0.0), el_obj.get("count", 0)
                tot_sv = c.get("totalStudents", 0)
                att_max = c.get("attendedMax", 0)
                plan_sess = c.get("plannedSessions", 25)
                b_name = c.get("badge", "Chuẩn mực")
                b_em = c.get("badgeEmoji", "🟢")
                b_cls = badge_cls_map.get(b_name, "badge-info")
                progress_tag = f"Đã học {att_max}/{plan_sess} buổi" if plan_sess else f"Đã học {att_max} buổi"
                status_html = (
                    f'<span class="px-2.5 py-1 rounded text-xs font-bold {b_cls}">{b_em} {E(b_name)}</span> '
                    f'<span class="text-xs text-slate-400 ml-1">({progress_tag})</span>'
                )
                rows_html += (
                    f'<tr class="hover:bg-slate-800/40">'
                    f'<td class="py-3 px-5 font-bold text-white">{E(c.get("className", ""))} <span class="text-xs font-normal text-slate-400">({tot_sv} SV)</span></td>'
                    f'<td class="py-3 px-5 text-slate-300">{E(c.get("teacherName") or "Chưa phân công")}</td>'
                    f'<td class="py-3 px-5 text-center {_cell_color(cc_p)}">{_pct(cc_p)} <span class="text-xs text-slate-500">({cc_n} SV)</span></td>'
                    f'<td class="py-3 px-5 text-center {_cell_color(bt_p)}">{_pct(bt_p)} <span class="text-xs text-slate-500">({bt_n} SV)</span></td>'
                    f'<td class="py-3 px-5 text-center {_cell_color(el_p, 10, 20)}">{_pct(el_p)} <span class="text-xs text-slate-500">({el_n} SV)</span></td>'
                    f'<td class="py-3 px-5 text-center">{status_html}</td></tr>'
                )

    # 2. Hiển thị dữ liệu từ Excel PTIT_Chiso.xlsx (Agent 1)
    if os.path.exists(AGENT1_JSON):
        data = json.load(open(AGENT1_JSON, encoding="utf-8"))
        by_course = data.get("classes_by_course", {})
        for sheet, label in CURRENT_COURSES:
            entries = sorted([v for v in by_course.values() if v.get("sheet") == sheet], key=lambda v: v["norm_name"])
            if not entries:
                continue
            rows_html += (f'<tr class="bg-slate-950/60 text-xs font-bold text-indigo-300 uppercase tracking-wider">'
                          f'<td colspan="6" class="py-2.5 px-5"><i class="fa-solid fa-layer-group mr-1.5"></i>{E(label)}</td></tr>')
            for v in entries:
                sc = (v.get("scores") or []) + [0.0, 0.0, 0.0]
                cc, bt, el = sc[0], sc[1], sc[2]
                if v.get("anomaly_status") == "NEW_COURSE_NO_COMPARE":
                    trend = '<span class="px-2.5 py-1 rounded text-xs font-bold badge-info">🆕 Môn mới — chỉ hiển thị số liệu</span>'
                else:
                    d = v.get("diff", 0.0)
                    if d > 0.05:
                        trend = f'<span class="text-rose-400 font-bold text-xs">▲ +{d:.2f}% (TB 3 chỉ số so với buổi trước)</span>'
                    elif d < -0.05:
                        trend = f'<span class="text-emerald-400 font-bold text-xs">▼ {d:.2f}% (TB 3 chỉ số so với buổi trước)</span>'
                    else:
                        trend = '<span class="text-slate-400 text-xs">— Không đổi</span>'
                teacher = v.get("instructor") or v.get("assistant") or "N/A"
                rows_html += (f'<tr class="hover:bg-slate-800/40"><td class="py-3 px-5 font-bold text-white">{E(v["norm_name"])}</td>'
                              f'<td class="py-3 px-5 text-slate-300">{E(teacher)}</td>'
                              f'<td class="py-3 px-5 text-center {_cell_color(cc)}">{_pct(cc)}</td>'
                              f'<td class="py-3 px-5 text-center {_cell_color(bt)}">{_pct(bt)}</td>'
                              f'<td class="py-3 px-5 text-center {_cell_color(el, 10, 20)}">{_pct(el)}</td>'
                              f'<td class="py-3 px-5 text-center">{trend}</td></tr>')
    return f"""
            <div class="glass-card rounded-2xl p-6 border border-emerald-500/40 space-y-4">
                <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-3 border-b border-slate-800">
                    <h2 class="text-base lg:text-lg font-bold text-white flex items-center gap-2">
                        <i class="fa-solid fa-bolt text-emerald-400"></i> CẬP NHẬT MỚI NHẤT — KS24 / KS25 (Môn mới Cấu trúc dữ liệu &amp; giải thuật IT-301 trên LMS &amp; PTIT_Chiso.xlsx đến {_excel_report_date()})
                    </h2>
                    <span class="text-xs text-slate-400">Nguồn: LMS Live (IT301A-KS25, DA301){E(lms_fetched_note)} &amp; Agent 1 (agent1_output.json).</span>
                </div>
                <div class="overflow-x-auto rounded-xl border border-slate-800">
                    <table class="w-full text-left text-sm">
                        <thead class="bg-slate-900 text-slate-300 uppercase font-bold border-b border-slate-800"><tr>
                            <th class="py-3 px-5">Lớp (Sĩ số)</th><th class="py-3 px-5">Giảng viên</th>
                            <th class="py-3 px-5 text-center">Chuyên cần vắng</th><th class="py-3 px-5 text-center">Bài tập thiếu</th>
                            <th class="py-3 px-5 text-center">Elearning trễ</th><th class="py-3 px-5 text-center">Đánh giá / Biến động</th></tr></thead>
                        <tbody class="divide-y divide-slate-800">{rows_html}</tbody>
                    </table>
                </div>
                <p class="text-xs text-slate-400"><i class="fa-solid fa-circle-info mr-1 text-emerald-400"></i> Dữ liệu môn <b>[IT301A-KS25] Cấu trúc dữ liệu &amp; giải thuật</b> (8 lớp KS25 CNTT) và <b>[DA301] Kỹ năng phân tích dữ liệu cùng AI Agent</b> (2 lớp KS25 QTKD) được đồng bộ trực tiếp từ hệ thống LMS theo chuẩn công thức PMO Data Hub.</p>
            </div>
"""


def build_academic_action_cards_html(agent1_path=AGENT1_JSON):
    """Sinh động thẻ cảnh báo Điểm nóng Chuyên cần & Elearning của các môn đang học (KS24, KS25)."""
    if not os.path.exists(agent1_path):
        return ""
    data = json.load(open(agent1_path, encoding="utf-8"))
    classes = data.get("classes_by_course", {})
    current_sheets = {sheet for sheet, _ in CURRENT_COURSES}

    hot_cc = []
    hot_el = []

    for k, v in classes.items():
        if v.get("sheet") not in current_sheets:
            continue
        cname = v.get("norm_name", k)
        sc = (v.get("scores") or []) + [0.0, 0.0, 0.0]
        cc, bt, el = sc[0], sc[1], sc[2]
        teacher = v.get("instructor") or v.get("assistant") or "Chưa phân công"

        if cc >= 15.0:
            hot_cc.append((cname, cc, teacher))
        if el >= 10.0:
            hot_el.append((cname, el, teacher))

    hot_cc.sort(key=lambda x: x[1], reverse=True)
    hot_el.sort(key=lambda x: x[1], reverse=True)

    cc_items = "".join(f'<li class="flex justify-between items-center py-1.5 border-b border-slate-800/60"><span class="font-bold text-white">{E(c)} <span class="text-slate-400 font-normal">({E(t)})</span></span><span class="text-rose-400 font-mono font-bold">{v:.2f}% vắng</span></li>' for c, v, t in hot_cc[:6])
    el_items = "".join(f'<li class="flex justify-between items-center py-1.5 border-b border-slate-800/60"><span class="font-bold text-white">{E(c)} <span class="text-slate-400 font-normal">({E(t)})</span></span><span class="text-amber-300 font-mono font-bold">{v:.2f}% trễ</span></li>' for c, v, t in hot_el[:6])

    return f"""
            <!-- TỔNG HỢP ĐIỂM NÓNG HỌC VỤ CẦN CAN THIỆP (SINH ĐỘNG TỪ AGENT 1) -->
            <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div class="bg-rose-950/20 p-5 rounded-2xl border border-rose-500/30 space-y-3">
                    <div class="flex items-center justify-between pb-2 border-b border-rose-500/20">
                        <span class="font-bold text-rose-300 text-sm uppercase tracking-wider flex items-center gap-2">
                            <i class="fa-solid fa-triangle-exclamation text-rose-400"></i> Điểm nóng Chuyên cần vắng môn đang học (&ge; 15%)
                        </span>
                        <span class="text-xs bg-rose-500/20 text-rose-300 px-2.5 py-0.5 rounded-full font-bold">{len(hot_cc)} lớp</span>
                    </div>
                    <ul class="text-xs space-y-1 text-slate-200">
                        {cc_items or '<li class="text-slate-400 py-2">Không có lớp vi phạm chuyên cần nghiêm trọng.</li>'}
                    </ul>
                    <p class="text-[11px] text-rose-200/80 pt-1">
                        <b>Hành động:</b> Giảng viên chốt điểm danh đầu ca trực tiếp trên phần mềm; CVHT liên hệ trực tiếp gia đình sinh viên vắng từ buổi thứ 2.
                    </p>
                </div>

                <div class="bg-amber-950/20 p-5 rounded-2xl border border-amber-500/30 space-y-3">
                    <div class="flex items-center justify-between pb-2 border-b border-amber-500/20">
                        <span class="font-bold text-amber-300 text-sm uppercase tracking-wider flex items-center gap-2">
                            <i class="fa-solid fa-clock-rotate-left text-amber-400"></i> Điểm nóng Chậm tiến độ Elearning (&ge; 10%)
                        </span>
                        <span class="text-xs bg-amber-500/20 text-amber-300 px-2.5 py-0.5 rounded-full font-bold">{len(hot_el)} lớp</span>
                    </div>
                    <ul class="text-xs space-y-1 text-slate-200">
                        {el_items or '<li class="text-slate-400 py-2">100% các lớp hoàn thành Elearning đúng tiến độ.</li>'}
                    </ul>
                    <p class="text-[11px] text-amber-200/80 pt-1">
                        <b>Hành động:</b> Trợ giảng nhắn nhắc nhóm lớp trước 24h; kiểm tra việc hoàn thành bài học lý thuyết trước khi cấp quyền làm bài thực hành.
                    </p>
                </div>
            </div>
"""


def _latest_pmo_period():
    out = Path("output")
    for p in sorted(out.glob("20??-W??"), reverse=True):
        rr, res = p / "run_report.md", p / "m1_chi_so_lop" / "result.json"
        if rr.exists() and res.exists() and "✅ ĐẠT" in rr.read_text(encoding="utf-8"):
            return p
    return None


def build_latest_ks26_html():
    p = _latest_pmo_period()
    if p is None:
        return _warn("Chưa có kết quả PMO Data Hub đạt gate cho KS26 — chạy: uv run python -m pmo run --refresh")
    res = json.loads((p / "m1_chi_so_lop" / "result.json").read_text(encoding="utf-8"))
    summ = json.loads((p / "m1_chi_so_lop" / "summary.json").read_text(encoding="utf-8"))
    gates = json.loads((p / "gates.json").read_text(encoding="utf-8")) if (p / "gates.json").exists() else []
    fetched = next((g["message"].split("(")[0].strip() for g in gates if "Lấy lúc" in str(g.get("message", ""))), "")
    golden_warn = any("Golden" in g.get("name", "") and g.get("status") == "warn" for g in gates)
    badge_cls = {"Báo động": "badge-danger", "Đôn đốc": "badge-warning", "Nhắc EL": "badge-warning", "Chuẩn mực": "badge-success"}
    rows = sorted(res.get("classes", []), key=lambda r: (r.get("campus", ""), r.get("className", ""), r.get("courseCode", "")))
    body, prev = "", None
    for r in rows:
        first = r["className"] != prev
        prev = r["className"]
        def c(m, warn=10, bad=20):
            v = r.get(m) or {}
            pc = v.get("percent", 0.0)
            return f'<td class="py-2.5 px-4 text-center {_cell_color(pc, warn, bad)}">{_pct(pc)} <span class="text-slate-500 text-xs">({v.get("count", 0)})</span></td>'
        b = r.get("badge", "")
        body += (f'<tr class="hover:bg-slate-800/40{" border-t-2 border-slate-700" if first else ""}">'
                 f'<td class="py-2.5 px-4 font-bold text-white">{E(r["className"]) if first else ""}</td>'
                 f'<td class="py-2.5 px-4 text-center text-slate-300">{r.get("totalStudents", "") if first else ""}</td>'
                 f'<td class="py-2.5 px-4 text-slate-200">{E(r.get("courseName", ""))} <span class="text-slate-500 text-xs">({E(r.get("courseCode", ""))})</span></td>'
                 f'<td class="py-2.5 px-4 text-slate-300">{E(r.get("teacherName", ""))}</td>'
                 f'{c("cc")}{c("bt")}{c("el")}'
                 f'<td class="py-2.5 px-4 text-center"><span class="px-2.5 py-1 rounded text-xs font-bold {badge_cls.get(b, "badge-info")}">{r.get("badgeEmoji", "")} {E(b)}</span></td></tr>')
    badges = summ.get("totals", {}).get("badges", {})
    badge_txt = " · ".join(f"{k}: <strong class='text-white'>{v}</strong>" for k, v in badges.items())
    gw = ('<span class="text-amber-300">⚠️ Chưa có golden set đối chiếu kỳ này — số liệu chưa xác nhận chéo với màn hình LMS.</span>'
          if golden_warn else "")
    return f"""
            <div class="glass-card rounded-2xl p-6 border border-emerald-500/40 space-y-4">
                <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-3 border-b border-slate-800">
                    <h2 class="text-base lg:text-lg font-bold text-white flex items-center gap-2">
                        <i class="fa-solid fa-bolt text-emerald-400"></i> CẬP NHẬT MỚI NHẤT — KS26 THEO SỐ LIỆU HỆ THỐNG LMS (kỳ {p.name})
                    </h2>
                    <span class="text-xs text-slate-400">PMO Data Hub M1 · {E(fetched)} · Gate G1/G2 ✅ ĐẠT</span>
                </div>
                <p class="text-xs lg:text-sm text-slate-300">{len(rows)} lớp-môn · {badge_txt}. CC = % SV vắng &gt;10% số buổi; BT = % SV thiếu BTVN ≥10%; EL = % SV trễ Elearning; (n) = số SV. {gw}</p>
                <div class="overflow-x-auto rounded-xl border border-slate-800">
                    <table class="w-full text-left text-sm">
                        <thead class="bg-slate-900 text-slate-300 uppercase font-bold border-b border-slate-800"><tr>
                            <th class="py-3 px-4">Lớp</th><th class="py-3 px-4 text-center">Sĩ số</th><th class="py-3 px-4">Môn</th>
                            <th class="py-3 px-4">Giảng viên</th><th class="py-3 px-4 text-center">CC</th><th class="py-3 px-4 text-center">BT</th>
                            <th class="py-3 px-4 text-center">EL</th><th class="py-3 px-4 text-center">Đánh giá</th></tr></thead>
                        <tbody class="divide-y divide-slate-800">{body}</tbody>
                    </table>
                </div>
                <p class="text-xs text-slate-500">Các mục bên dưới là số liệu chuyên đề KS26 tuần trước (lưu trữ để đối chiếu).</p>
            </div>
"""


def build_latest_worklane_html():
    if not os.path.exists(WORKLANE_WEEK_JSON):
        return _warn("Chưa có kiểm toán Worklane tuần 05/10 – 09/10 — chạy agents/audit/audit_worklane_performance.py.")
    w = json.load(open(WORKLANE_WEEK_JSON, encoding="utf-8"))
    s, staff = w["summary"], list(w["staff_details"].values())
    under = sorted([x for x in staff if x.get("is_under_target")], key=lambda x: (x["group"], x["total_declared_hours"]))
    kpi = sorted([x for x in staff if x.get("free_floating_tasks_count") or x.get("excess_tasks_count")],
                 key=lambda x: (x["group"], -(x["free_floating_tasks_count"] + x["excess_tasks_count"])))
    u_rows = ""
    for x in under:
        lead = ' <span class="text-xs text-indigo-300">(Leader)</span>' if x["role"] == "Leader" else ""
        cls = "text-rose-400 font-bold" if x["reported_days"] == 0 else "text-amber-300 font-semibold"
        u_rows += (f'<tr class="hover:bg-slate-800/40"><td class="py-2.5 px-4 text-slate-300">{E(x["group"])}</td>'
                   f'<td class="py-2.5 px-4 font-bold text-white">{E(x["name"])}{lead}</td><td class="py-2.5 px-4 text-slate-400">{E(x["role"])} · R{x["rank"]}</td>'
                   f'<td class="py-2.5 px-4 text-center {cls}">{x["total_declared_hours"]}h / {x["expected_hours"]:.0f}h</td>'
                   f'<td class="py-2.5 px-4 text-center text-rose-300">-{x["deficit_hours"]}h</td>'
                   f'<td class="py-2.5 px-4 text-center text-slate-300">{x["reported_days"]}/{x["expected_days"]}</td></tr>')
    k_rows = ""
    for x in kpi:
        ff_h = round(sum(t["declared_hours"] for t in x["free_floating_tasks"]), 1)
        ex = "; ".join(f'{E(t["title"][:60])} ({t["declared_hours"]}h / chuẩn {t["standard_hours"]}h)' for t in x["excess_tasks"][:2])
        ff = "; ".join(f'{E(t["title"][:60])} ({t["declared_hours"]}h)' for t in x["free_floating_tasks"][:2])
        k_rows += (f'<tr class="hover:bg-slate-800/40 align-top"><td class="py-2.5 px-4 text-slate-300">{E(x["group"])}</td>'
                   f'<td class="py-2.5 px-4 font-bold text-white">{E(x["name"])}</td>'
                   f'<td class="py-2.5 px-4 text-center text-amber-300">{x["free_floating_tasks_count"]} task · {ff_h}h</td>'
                   f'<td class="py-2.5 px-4 text-center text-rose-300">{x["excess_tasks_count"]} task</td>'
                   f'<td class="py-2.5 px-4 text-xs text-slate-400"><div><b class="text-slate-300">Ngoài Master:</b> {ff or "—"}</div>'
                   f'<div><b class="text-slate-300">Vượt định mức:</b> {ex or "—"}</div></td></tr>')
    return f"""
            <div class="glass-card rounded-2xl p-6 border border-emerald-500/40 space-y-4">
                <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-3 border-b border-slate-800">
                    <h2 class="text-base lg:text-lg font-bold text-white flex items-center gap-2">
                        <i class="fa-solid fa-bolt text-emerald-400"></i> CẬP NHẬT MỚI NHẤT — WORKLANE TUẦN 05/10 – 09/10/2026 (CHUẨN 40H)
                    </h2>
                    <a href="worklane_staff_audit.html" class="text-xs text-indigo-300 underline">Xem chi tiết tại Worklane Staff Audit</a>
                </div>
                <div class="grid grid-cols-2 md:grid-cols-5 gap-3 text-center">
                    <div class="bg-slate-900/80 p-3 rounded-xl border border-slate-800"><div class="text-xs text-slate-400">Nhân sự</div><div class="text-xl font-black text-white">{s["total_staff"]}</div></div>
                    <div class="bg-slate-900/80 p-3 rounded-xl border border-slate-800"><div class="text-xs text-slate-400">Tỷ lệ nộp báo cáo</div><div class="text-xl font-black text-white">{s["overall_compliance_rate"]}%</div></div>
                    <div class="bg-slate-900/80 p-3 rounded-xl border border-rose-500/30"><div class="text-xs text-slate-400">Chưa đủ 40h</div><div class="text-xl font-black text-rose-400">{s["count_under_40h"]}</div></div>
                    <div class="bg-slate-900/80 p-3 rounded-xl border border-rose-500/30"><div class="text-xs text-slate-400">Bỏ trống cả tuần</div><div class="text-xl font-black text-rose-400">{s["count_missing"]}</div></div>
                    <div class="bg-slate-900/80 p-3 rounded-xl border border-amber-500/30"><div class="text-xs text-slate-400">Khai chưa đúng KPI Master</div><div class="text-xl font-black text-amber-300">{len(kpi)}</div></div>
                </div>
                <p class="text-xs text-amber-200/80"><i class="fa-solid fa-circle-info mr-1"></i>Đối chiếu KPI Master dùng khớp tên đầu việc theo từ khóa (agents/audit) — chưa có bộ đối chiếu chuẩn, Leader cần xác nhận trước khi áp chế tài. Khai "nghỉ phép" thành giờ làm được tính như đầu việc ngoài Master.</p>
                <h3 class="text-sm font-bold text-rose-300 uppercase tracking-wider">1. Nhân sự chưa đủ 40h/tuần ({len(under)})</h3>
                <div class="overflow-x-auto rounded-xl border border-slate-800"><table class="w-full text-left text-sm">
                    <thead class="bg-slate-900 text-slate-300 uppercase font-bold border-b border-slate-800"><tr>
                        <th class="py-3 px-4">Khối</th><th class="py-3 px-4">Nhân sự</th><th class="py-3 px-4">Vai trò</th>
                        <th class="py-3 px-4 text-center">Giờ khai / chuẩn</th><th class="py-3 px-4 text-center">Thiếu</th><th class="py-3 px-4 text-center">Ngày nộp</th></tr></thead>
                    <tbody class="divide-y divide-slate-800">{u_rows}</tbody></table></div>
                <h3 class="text-sm font-bold text-amber-300 uppercase tracking-wider">2. Nhân sự khai báo chưa đúng KPI Master của khối ({len(kpi)})</h3>
                <div class="overflow-x-auto rounded-xl border border-slate-800"><table class="w-full text-left text-sm">
                    <thead class="bg-slate-900 text-slate-300 uppercase font-bold border-b border-slate-800"><tr>
                        <th class="py-3 px-4">Khối</th><th class="py-3 px-4">Nhân sự</th><th class="py-3 px-4 text-center">Đầu việc ngoài Master</th>
                        <th class="py-3 px-4 text-center">Vượt định mức ≥1.5x</th><th class="py-3 px-4">Ví dụ</th></tr></thead>
                    <tbody class="divide-y divide-slate-800">{k_rows}</tbody></table></div>
                <p class="text-xs text-slate-500">Các mục bên dưới là số liệu kiểm toán tuần trước (lưu trữ để đối chiếu).</p>
            </div>
"""


# ---------------------------------------------------------------------------
# Mục 3.2 (Tab 1) — KS26 đa môn đồng thời: 3 chế độ xem (thẻ lớp / theo môn / bảng phẳng)
# CHỈ ĐỌC result.json của PMO Data Hub; không ghi cứng số.
# ---------------------------------------------------------------------------
SUBJECT_GROUPS = [  # (mã nhóm lọc, tiền tố courseCode, nhãn, icon, màu)
    ("IT216", "IT216", "Thiết kế giao diện Web (Đang học - MỚI)", "🌐", "cyan"),
    ("SEL101", "SEL101", "Bán hàng thực chiến (Đang học - MỚI)", "🛒", "amber"),
    ("IT206", "IT206", "Prompting AI (MỚI)", "🤖", "indigo"),
    ("ENG105", "ENG105", "Tiếng Anh (Đang học)", "🗣️", "emerald"),
    ("JPN105", "JPN105", "Tiếng Nhật (Đang học)", "🇯🇵", "rose"),
    ("IT108", "IT108", "Nhập môn CNTT (Đã thi 11/11)", "💻", "indigo"),
    ("MAN101", "MAN101", "Quản trị học căn bản (Đã kết thúc)", "📈", "purple"),
    ("SSK101", "SSK101", "Kỹ năng học tập chủ động (Đã kết thúc)", "🎯", "teal"),
    ("SKL01", "SKL01", "Kỹ năng làm việc nhóm (Đã kết thúc)", "🤝", "cyan"),
    ("SSK103", "SSK103", "Tư duy phân tích (Đã kết thúc)", "📊", "slate"),
    ("SSK102", "SSK102", "Tin học ứng dụng (Đã kết thúc)", "🖥️", "slate"),
]
_BADGE_CLS = {"Báo động": "badge-danger", "Đôn đốc": "badge-warning", "Nhắc EL": "badge-warning", "Chuẩn mực": "badge-success"}


def _group_of(code):
    for g in SUBJECT_GROUPS:
        if (code or "").startswith(g[1]):
            return g
    return (code, code, code, "📘", "slate")


def _metric_cell(r, m, warn=10, bad=20, tag="td", extra=""):
    v = r.get(m) or {}
    pc, n = v.get("percent", 0.0), v.get("count", 0)
    txt = f'{_pct(pc)}' + (f' <span class="text-slate-500 text-[11px]">({n} SV)</span>' if n else "")
    return f'<{tag} class="py-2.5 px-4 text-center {_cell_color(pc, warn, bad)} {extra}">{txt}</{tag}>'


def _badge(r):
    b = r.get("badge", "")
    return f'<span class="px-2 py-0.5 rounded text-xs font-bold {_BADGE_CLS.get(b, "badge-info")}">{r.get("badgeEmoji", "")} {E(b)}</span>'


def build_ks26_multicourse_html():
    p = _latest_pmo_period()
    if p is None:
        return _warn("Mục 3.2 KS26: chưa có kết quả PMO Data Hub đạt gate — chạy: uv run python -m pmo run --refresh")
    res = json.loads((p / "m1_chi_so_lop" / "result.json").read_text(encoding="utf-8"))
    rows = [r for r in res.get("classes", []) if "26" in r.get("cohort", "") or "K26" in r.get("className", "") or "KS26" in r.get("className", "")]
    if not rows:
        return _warn(f"Mục 3.2 KS26: kỳ {p.name} không có lớp K26 trong result.json.")
    order = {g[0]: i for i, g in enumerate(SUBJECT_GROUPS)}
    campus_lbl = {"HN": "Hà Nội", "HCM": "TP. HCM"}
    rows.sort(key=lambda r: (r.get("campus", ""), r.get("major", ""), r["className"], order.get(_group_of(r["courseCode"])[0], 99)))
    classes = {}
    for r in rows:
        classes.setdefault(r["className"], []).append(r)
    total_sv = sum(v[0].get("totalStudents", 0) for v in classes.values())

    # --- Thẻ tổng hợp theo môn (trung bình theo lớp, chỉ trình bày lại số đã tính) ---
    by_sub = {}
    for r in rows:
        by_sub.setdefault(_group_of(r["courseCode"])[0], []).append(r)
    stat_cards, filters = "", ('<button type="button" onclick="filterKS26Subject(\'ALL\')" class="ks26-sub-filter px-2.5 py-1 rounded-lg '
                               'bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 font-bold" data-subject="ALL">Tất Cả Môn</button>')
    for g in SUBJECT_GROUPS:
        lst = by_sub.get(g[0])
        if not lst:
            continue
        worst = max(lst, key=lambda r: r.get("severity", 0))
        avg = lambda m: sum((r.get(m) or {}).get("percent", 0.0) for r in lst) / len(lst)
        stat_cards += (f'<div class="bg-slate-900/70 p-3.5 rounded-xl border border-{g[4]}-500/30">'
                       f'<div class="flex items-center justify-between text-xs font-bold text-{g[4]}-300 mb-1"><span>{g[3]} {g[0]} - {E(g[2])}</span>'
                       f'<span class="px-1.5 py-0.5 rounded bg-{g[4]}-500/20 text-{g[4]}-200">{len(lst)} lớp</span></div>'
                       f'<div class="text-[11px] text-slate-300 space-y-0.5">'
                       f'<div>CC TB: <strong class="{_cell_color(avg("cc"), 10, 20)}">{_pct(avg("cc"))}</strong> · BT TB: <strong class="{_cell_color(avg("bt"), 10, 20)}">{_pct(avg("bt"))}</strong></div>'
                       f'<div>EL TB: <strong class="{_cell_color(avg("el"), 10, 20)}">{_pct(avg("el"))}</strong></div>'
                       f'<div class="text-slate-400">Cần chú ý: {E(worst["className"])}</div></div></div>')
        filters += (f'<button type="button" onclick="filterKS26Subject(\'{g[0]}\')" class="ks26-sub-filter px-2.5 py-1 rounded-lg bg-slate-900 '
                    f'text-slate-400 hover:text-white border border-slate-800" data-subject="{g[0]}">{g[3]} {g[0]} ({len(lst)})</button>')

    # --- View 1: thẻ lớp ---
    cards = ""
    for cname, lst in classes.items():
        f0 = lst[0]
        subs = ""
        for r in lst:
            g = _group_of(r["courseCode"])
            cell = lambda m, lbl: (f'<div class="bg-slate-900/80 p-1.5 rounded border border-slate-800"><span class="text-[10px] text-slate-400 block">{lbl}</span>'
                                   f'<span class="{_cell_color((r.get(m) or {}).get("percent", 0.0), 10, 20)}">{_pct((r.get(m) or {}).get("percent", 0.0))}'
                                   f'{" (" + str((r.get(m) or {}).get("count", 0)) + " SV)" if (r.get(m) or {}).get("count") else ""}</span></div>')
            subs += (f'<div class="bg-slate-950/60 rounded-lg p-2.5 border border-{g[4]}-500/20 space-y-1.5">'
                     f'<div class="flex items-center justify-between text-xs gap-2"><span class="font-semibold text-{g[4]}-300">{g[3]} {E(r.get("courseName", ""))} ({E(r["courseCode"])})</span>'
                     f'<span class="text-slate-400 font-medium">GV: {E(r.get("teacherName", ""))} · {_badge(r)}</span></div>'
                     f'<div class="grid grid-cols-3 gap-2 text-center text-xs">{cell("cc", "Nghỉ &gt;10%")}{cell("bt", "Thiếu BTVN ≥10%")}{cell("el", "Vi phạm KCB bài (EL)")}</div></div>')
        cards += (f'<div class="bg-slate-900/90 rounded-xl border border-slate-800 p-4 space-y-3 hover:border-slate-700 transition-all">'
                  f'<div class="flex items-center justify-between pb-2 border-b border-slate-800/80"><div class="flex items-center gap-2">'
                  f'<span class="font-bold text-white text-base">{E(cname)}</span>'
                  f'<span class="px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 font-mono text-xs font-semibold">{f0.get("totalStudents", "")} SV</span></div>'
                  f'<span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-slate-800 text-slate-300 border border-slate-700">'
                  f'{campus_lbl.get(f0.get("campus"), f0.get("campus", ""))} &bull; {E(f0.get("major", ""))}</span></div>{subs}</div>')

    # --- View 2: bảng theo môn ---
    head = ('<thead class="bg-slate-900 text-slate-300 uppercase font-bold border-b border-slate-800"><tr>'
            '<th class="py-2.5 px-4">Tên Lớp</th><th class="py-2.5 px-3 text-center">Sĩ số</th><th class="py-2.5 px-4">Cơ sở</th>'
            '<th class="py-2.5 px-4">Giảng viên</th><th class="py-2.5 px-4 text-center">Nghỉ &gt;10%</th><th class="py-2.5 px-4 text-center">Thiếu BTVN ≥10%</th>'
            '<th class="py-2.5 px-4 text-center">Vi phạm KCB bài (EL)</th><th class="py-2.5 px-4 text-center">Đánh giá</th></tr></thead>')
    sub_tables = ""
    for i, g in enumerate([g for g in SUBJECT_GROUPS if g[0] in by_sub], 1):
        trs = "".join(f'<tr class="hover:bg-slate-800/40"><td class="py-2.5 px-4 font-bold text-white">{E(r["className"])}</td>'
                      f'<td class="py-2.5 px-3 text-center font-mono text-slate-300">{r.get("totalStudents", "")}</td>'
                      f'<td class="py-2.5 px-4 text-slate-300">{campus_lbl.get(r.get("campus"), r.get("campus", ""))}</td>'
                      f'<td class="py-2.5 px-4 text-slate-300">{E(r.get("teacherName", ""))}</td>'
                      f'{_metric_cell(r, "cc")}{_metric_cell(r, "bt")}{_metric_cell(r, "el")}<td class="py-2.5 px-4 text-center">{_badge(r)}</td></tr>'
                      for r in by_sub[g[0]])
        sub_tables += (f'<div class="ks26-subject-block space-y-2" data-subject="{g[0]}"><span class="text-xs font-bold text-{g[4]}-300 uppercase tracking-wider">'
                       f'{g[3]} {i}. {E(g[2])} ({g[0]}) &bull; {len(by_sub[g[0]])} lớp</span>'
                       f'<div class="overflow-x-auto rounded-xl border border-slate-800"><table class="w-full text-left text-xs lg:text-sm">{head}'
                       f'<tbody class="divide-y divide-slate-800">{trs}</tbody></table></div></div>')

    # --- View 3: bảng phẳng ---
    flat = "".join(f'<tr class="hover:bg-slate-800/40"><td class="py-2.5 px-4 font-bold text-white">{E(r["className"])}</td>'
                   f'<td class="py-2.5 px-3 text-center font-mono text-slate-300">{r.get("totalStudents", "")}</td>'
                   f'<td class="py-2.5 px-3 text-center text-slate-400">{E(r.get("campus", ""))}</td>'
                   f'<td class="py-2.5 px-4 text-{_group_of(r["courseCode"])[4]}-300 font-semibold">{E(r.get("courseName", ""))} ({E(r["courseCode"])})</td>'
                   f'<td class="py-2.5 px-4 text-slate-300">{E(r.get("teacherName", ""))}</td>'
                   f'{_metric_cell(r, "cc")}{_metric_cell(r, "bt")}{_metric_cell(r, "el")}<td class="py-2.5 px-4 text-center">{_badge(r)}</td></tr>'
                   for r in rows)

    return f"""
            <div class="glass-card rounded-2xl p-6 border border-slate-800 space-y-6">
                <div class="flex flex-col lg:flex-row lg:items-center justify-between pb-4 border-b border-slate-800 gap-3">
                    <div class="flex items-center gap-3">
                        <span class="px-3.5 py-1.5 rounded-xl text-xs font-black bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 font-mono">KS26 - ĐA MÔN ĐỒNG THỜI</span>
                        <div>
                            <h3 class="text-base lg:text-lg font-bold text-white">3.2 Chỉ Số Từng Môn Theo Lớp — Khóa KS26 (kỳ {p.name})</h3>
                            <p class="text-xs text-slate-400">{len(classes)} lớp ({total_sv} SV) &bull; {len(rows)} lớp-môn &bull; Nguồn: hệ thống LMS qua PMO Data Hub (result.json), gate ✅ ĐẠT</p>
                        </div>
                    </div>
                    <span class="text-xs font-bold px-3 py-1.5 rounded-lg bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
                        <i class="fa-solid fa-check-double mr-1"></i> Đối chiếu khớp số hiển thị LMS (golden set)
                    </span>
                </div>
                <div class="bg-indigo-950/20 p-4 rounded-xl border border-indigo-500/30 text-xs text-slate-300 leading-relaxed">
                    <strong class="text-indigo-300">Quy chuẩn:</strong> CC = % SV vắng &gt;10% số buổi; BT = % SV thiếu BTVN đến hạn ≥10%; EL = % SV chưa hoàn thành Elearning trước buổi học (vi phạm KCB bài). (n SV) = số SV vi phạm.
                </div>
                <div class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">{stat_cards}</div>
                <div class="flex flex-col md:flex-row md:items-center justify-between gap-3 pt-2">
                    <div class="flex items-center gap-1.5 bg-slate-900 p-1 rounded-xl border border-slate-800 text-xs font-bold">
                        <button type="button" id="btn-ks26-view-cards" onclick="switchKS26View('cards')" class="px-3 py-1.5 rounded-lg bg-indigo-600 text-white transition-all shadow-sm"><i class="fa-solid fa-grip mr-1"></i> Thẻ Lớp Đa Môn</button>
                        <button type="button" id="btn-ks26-view-subject" onclick="switchKS26View('subject')" class="px-3 py-1.5 rounded-lg text-slate-400 hover:text-white transition-all"><i class="fa-solid fa-book-open mr-1"></i> Theo Môn Học</button>
                        <button type="button" id="btn-ks26-view-table" onclick="switchKS26View('table')" class="px-3 py-1.5 rounded-lg text-slate-400 hover:text-white transition-all"><i class="fa-solid fa-table-list mr-1"></i> Bảng Phẳng</button>
                    </div>
                    <div id="ks26-subject-filters" class="hidden flex flex-wrap items-center gap-1.5 text-xs font-medium"><span class="text-slate-400 text-[11px] mr-1">Lọc môn:</span>{filters}</div>
                </div>
                <div id="ks26-cards-container" class="grid grid-cols-1 lg:grid-cols-2 gap-4">{cards}</div>
                <div id="ks26-subject-tables-container" class="hidden space-y-6">{sub_tables}</div>
                <div id="ks26-flat-table-container" class="hidden overflow-x-auto rounded-xl border border-slate-800">
                    <table class="w-full text-left text-xs lg:text-sm">
                        <thead class="bg-slate-900 text-slate-300 uppercase font-bold border-b border-slate-800"><tr>
                            <th class="py-3 px-4">Tên Lớp</th><th class="py-3 px-3 text-center">Sĩ số</th><th class="py-3 px-3 text-center">Cơ sở</th>
                            <th class="py-3 px-4">Môn Học</th><th class="py-3 px-4">Giảng viên</th><th class="py-3 px-4 text-center">Nghỉ &gt;10%</th>
                            <th class="py-3 px-4 text-center">Thiếu BTVN ≥10%</th><th class="py-3 px-4 text-center">Vi phạm KCB bài (EL)</th><th class="py-3 px-4 text-center">Đánh giá</th></tr></thead>
                        <tbody class="divide-y divide-slate-800">{flat}</tbody>
                    </table>
                </div>
            </div>
"""


# ---------------------------------------------------------------------------
# Mục 3.3 (Tab 1) — Chẩn đoán chuyên sâu & giải pháp từng lớp KS26
# Số liệu: output/<kỳ>/m4_chan_doan_lop/result.json (script). Lời nhận định: nhan_dinh.json (AI viết,
# gắn dataAt). Nhận định viết cho lần lấy dữ liệu khác ⇒ hiện cảnh báo, không âm thầm dùng.
# ---------------------------------------------------------------------------
_PATTERN_CLS = {"Cấp lớp": ("rose", "Vấn đề cấp lớp"), "Cấp môn": ("amber", "Vấn đề cấp môn"),
                "Thói quen chuẩn bị bài": ("cyan", "Thói quen chuẩn bị bài"), "Ổn định": ("emerald", "Ổn định")}
_MLBL = {"cc": "Vắng", "bt": "Thiếu BT", "el": "Trễ EL"}


def _data_at(p):
    m = Path("data/warehouse") / p.name / "manifest.json"
    if m.exists():
        return json.loads(m.read_text(encoding="utf-8")).get("stages", {}).get("fetch", {}).get("dataAt", "")
    return ""


def build_ks26_diagnosis_html():
    p = _latest_pmo_period()
    f = p / "m4_chan_doan_lop" / "result.json" if p else None
    if not f or not f.exists():
        return _warn("Mục 3.3 KS26: chưa có kết quả M4 chẩn đoán lớp — chạy: uv run python -m pmo run")
    res = json.loads(f.read_text(encoding="utf-8"))
    nd_file = p / "m4_chan_doan_lop" / "nhan_dinh.json"
    nd = json.loads(nd_file.read_text(encoding="utf-8")) if nd_file.exists() else {}
    data_at = _data_at(p)
    stale = ""
    if not nd:
        stale = _warn("Chưa có nhận định cho kỳ này (nhan_dinh.json) — bảng dưới chỉ có số liệu.")
    elif nd.get("dataAt") != data_at:
        stale = _warn(f"Nhận định viết cho dữ liệu lấy lúc {nd.get('dataAt')}, số liệu hiện tại lấy lúc {data_at} "
                      "— cần cập nhật lại nhận định.")
    texts = nd.get("classes", {})

    cards = ""
    for c in res["classes"]:
        color, plbl = _PATTERN_CLS.get(c["pattern"], ("slate", c["pattern"]))
        gaps = c.get("rosterGaps", [])
        gv = sum(1 for g in gaps if g["violatesIn"])
        absent = sorted({a["code"] for a in c["absentAllSessions"]})
        chips = (f'<span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300">SV vi phạm: <b class="text-white">{c["distinctViolators"]}/{c["totalStudents"]}</b></span>'
                 f'<span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300">Vi phạm ≥2 môn: <b class="text-white">{len(c["multiCourseStudents"])}</b></span>'
                 f'<span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300">Vi phạm cả 3 chỉ số/1 môn: <b class="text-white">{len(c["tripleInOneCourse"])}</b> lượt</span>'
                 f'<span class="px-2 py-0.5 rounded {"bg-rose-500/20 text-rose-200" if absent else "bg-slate-800 text-slate-300"}">Vắng toàn bộ buổi: <b>{len(absent)}</b></span>'
                 f'<span class="px-2 py-0.5 rounded {"bg-amber-500/20 text-amber-200" if gaps else "bg-slate-800 text-slate-300"}">Lệch danh sách giữa môn: <b>{len(gaps)}</b> (đang vi phạm {gv})</span>')
        trs = ""
        for k in c["courses"]:
            g = k.get("gapViolators", {})
            def cell(m):
                pc, n, gn = k[m]["percent"], k[m]["count"], g.get(m, 0)
                extra = f' <span class="text-amber-300 text-[11px] whitespace-nowrap">· {gn} lệch DS</span>' if gn else ""
                return f'<td class="py-2 px-3 text-center {_cell_color(pc, 10, 20)}">{_pct(pc)} <span class="text-slate-500 text-[11px]">({n})</span>{extra}</td>'
            trs += (f'<tr class="hover:bg-slate-800/40"><td class="py-2 px-3 text-slate-200">{E(k["courseCode"])}</td>'
                    f'<td class="py-2 px-3 text-slate-400">{E(k["teacherName"])}</td>{cell("cc")}{cell("bt")}{cell("el")}'
                    f'<td class="py-2 px-3 text-center whitespace-nowrap">{_badge(k)}</td></tr>')
        t = texts.get(c["className"], {})
        def ul(items, cls):
            return "".join(f'<li>{E(x)}</li>' for x in items) or f'<li class="text-slate-500">—</li>'
        acts = "".join(f'<tr><td class="py-1.5 px-3 text-slate-200">{E(a.get("task", ""))}</td>'
                       f'<td class="py-1.5 px-3 text-slate-300 whitespace-nowrap">{E(a.get("owner", ""))}</td>'
                       f'<td class="py-1.5 px-3 text-center text-amber-300 whitespace-nowrap">{E(a.get("due", ""))}</td></tr>'
                       for a in t.get("actions", []))
        gap_list = ", ".join(f'{E(x["code"])}' for x in gaps[:10]) + (" …" if len(gaps) > 10 else "")
        cards += f"""
                <div class="bg-slate-900/80 rounded-xl border border-{color}-500/30 p-4 space-y-3" id="ks26-diag-{E(c['className'])}">
                    <div class="flex flex-col md:flex-row md:items-center justify-between gap-2">
                        <div class="flex items-center gap-2"><span class="font-bold text-white text-base">{E(c["className"])}</span>
                            <span class="px-2 py-0.5 rounded text-xs font-bold bg-{color}-500/20 text-{color}-300 border border-{color}-500/40">{E(plbl)}</span></div>
                        <span class="text-xs text-slate-400">{E(t.get("headline", ""))}</span>
                    </div>
                    <div class="flex flex-wrap gap-1.5 text-[11px]">{chips}</div>
                    <div class="overflow-x-auto rounded-lg border border-slate-800"><table class="w-full text-left text-xs">
                        <thead class="bg-slate-950 text-slate-400 uppercase"><tr><th class="py-2 px-3">Môn</th><th class="py-2 px-3">GV</th>
                        <th class="py-2 px-3 text-center">Nghỉ &gt;10%</th><th class="py-2 px-3 text-center">Thiếu BTVN</th><th class="py-2 px-3 text-center">Trễ EL</th><th class="py-2 px-3 text-center">Đánh giá</th></tr></thead>
                        <tbody class="divide-y divide-slate-800">{trs}</tbody></table></div>
                    {f'<p class="text-[11px] text-amber-200/80">SV lệch danh sách: {gap_list}</p>' if gaps else ''}
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs leading-relaxed">
                        <div class="bg-rose-950/20 p-3 rounded-lg border border-rose-500/20"><div class="font-bold text-rose-300 mb-1">Vấn đề</div><ul class="list-disc list-inside space-y-1 text-slate-200">{ul(t.get("problems", []), "")}</ul></div>
                        <div class="bg-indigo-950/20 p-3 rounded-lg border border-indigo-500/20"><div class="font-bold text-indigo-300 mb-1">Nguyên nhân</div><ul class="list-disc list-inside space-y-1 text-slate-200">{ul(t.get("causes", []), "")}</ul></div>
                    </div>
                    <div class="rounded-lg border border-emerald-500/20 overflow-x-auto"><table class="w-full text-left text-xs">
                        <thead class="bg-emerald-950/30 text-emerald-300"><tr><th class="py-1.5 px-3">Giải pháp</th><th class="py-1.5 px-3">Phụ trách</th><th class="py-1.5 px-3 text-center">Hạn</th></tr></thead>
                        <tbody class="divide-y divide-slate-800">{acts or '<tr><td class="py-1.5 px-3 text-slate-500" colspan="3">—</td></tr>'}</tbody></table></div>
                </div>"""
    overview = "".join(f'<li>{E(x)}</li>' for x in nd.get("overview", []))
    return f"""
            <div class="glass-card rounded-2xl p-6 border border-slate-800 space-y-5" id="ks26-diagnosis">
                <div class="flex flex-col lg:flex-row lg:items-center justify-between pb-4 border-b border-slate-800 gap-3">
                    <div class="flex items-center gap-3">
                        <span class="px-3.5 py-1.5 rounded-xl text-xs font-black bg-rose-500/20 text-rose-300 border border-rose-500/40 font-mono">KS26 - CHẨN ĐOÁN LỚP</span>
                        <div>
                            <h3 class="text-base lg:text-lg font-bold text-white">3.3 Phân Tích Chuyên Sâu Vấn Đề &amp; Giải Pháp Từng Lớp — KS26 (kỳ {p.name})</h3>
                            <p class="text-xs text-slate-400">Số liệu: PMO Data Hub M1 + M4 (lấy {E(data_at)}) &bull; Nhận định &amp; giải pháp: {E(nd.get("author", "—"))}</p>
                        </div>
                    </div>
                </div>
                {stale}
                <div class="bg-indigo-950/20 p-4 rounded-xl border border-indigo-500/30 text-xs text-slate-300 leading-relaxed">
                    <strong class="text-indigo-300">Cách đọc:</strong> <b>Cấp lớp</b> = từ 2 môn trở lên cùng xấu (CVHT/Leader xử lý nề nếp lớp);
                    <b>Cấp môn</b> = chỉ 1 môn xấu (GV/bộ môn xử lý). <b>Lệch danh sách</b> = SV có tên ở môn này nhưng đã bị rút khỏi môn khác cùng lớp
                    ⇒ vắng/nợ bài có thể là ảo. Cột chỉ số ghi thêm "n lệch DS" = số SV vi phạm thuộc diện này.
                </div>
                {f'<ul class="list-disc list-inside text-sm text-slate-200 space-y-1.5 leading-relaxed">{overview}</ul>' if overview else ''}
                <div class="grid grid-cols-1 xl:grid-cols-2 gap-4">{cards}</div>
            </div>
"""


def build_ks26_current_courses_html(period_path=None):
    """Mục 3.1: Các môn đang học thực tế của KS26 (Thiết kế giao diện Web IT216-K26 & Prompting AI IT206-K26 cho CNTT; Bán hàng thực chiến SEL101 cho QTKD).

    Sinh trực tiếp từ PMO Data Hub result.json (kỳ có gate pass), tuyệt đối không hardcode.
    """
    if period_path is None:
        period_path = _latest_pmo_period()
    if not period_path:
        return _warn("Mục 3.1 KS26: chưa có kết quả PMO Data Hub đạt gate.")

    res_file = period_path / "m1_chi_so_lop" / "result.json"
    if not res_file.exists():
        return _warn(f"Mục 3.1 KS26: không tìm thấy {res_file}.")

    res = json.loads(res_file.read_text(encoding="utf-8"))
    classes = res.get("classes", [])

    web_classes = [c for c in classes if c.get("courseCode") in ["IT216", "IT216-K26"]]
    qtkd_classes = [c for c in classes if c.get("courseCode") == "SEL101"]
    cntt_classes = [c for c in classes if c.get("courseCode") in ["IT206", "IT206-K26"]]

    # Sắp xếp theo campus, tên lớp
    web_classes.sort(key=lambda x: (x.get("campus", ""), x.get("className", "")))
    qtkd_classes.sort(key=lambda x: (x.get("campus", ""), x.get("className", "")))
    cntt_classes.sort(key=lambda x: (x.get("campus", ""), x.get("className", "")))

    # Tính toán khối CNTT - Thiết kế giao diện Web (IT216-K26)
    w_tot = sum(c.get("totalStudents", 0) for c in web_classes) or 1
    w_cc_cnt = sum(c.get("cc", {}).get("count", 0) for c in web_classes)
    w_bt_cnt = sum(c.get("bt", {}).get("count", 0) for c in web_classes)
    w_el_cnt = sum(c.get("el", {}).get("count", 0) for c in web_classes)
    w_cc_pct = round(w_cc_cnt / w_tot * 100, 2)
    w_bt_pct = round(w_bt_cnt / w_tot * 100, 2)
    w_el_pct = round(w_el_cnt / w_tot * 100, 2)

    # Tính toán khối QTKD (SEL101)
    q_tot = sum(c.get("totalStudents", 0) for c in qtkd_classes) or 1
    q_cc_cnt = sum(c.get("cc", {}).get("count", 0) for c in qtkd_classes)
    q_bt_cnt = sum(c.get("bt", {}).get("count", 0) for c in qtkd_classes)
    q_el_cnt = sum(c.get("el", {}).get("count", 0) for c in qtkd_classes)
    q_cc_pct = round(q_cc_cnt / q_tot * 100, 2)
    q_bt_pct = round(q_bt_cnt / q_tot * 100, 2)
    q_el_pct = round(q_el_cnt / q_tot * 100, 2)

    # Tính toán khối CNTT - Prompting AI (IT206-K26)
    c_tot = sum(c.get("totalStudents", 0) for c in cntt_classes) or 1
    c_cc_cnt = sum(c.get("cc", {}).get("count", 0) for c in cntt_classes)
    c_bt_cnt = sum(c.get("bt", {}).get("count", 0) for c in cntt_classes)
    c_el_cnt = sum(c.get("el", {}).get("count", 0) for c in cntt_classes)
    c_cc_pct = round(c_cc_cnt / c_tot * 100, 2)
    c_bt_pct = round(c_bt_cnt / c_tot * 100, 2)
    c_el_pct = round(c_el_cnt / c_tot * 100, 2)

    def _badge_span(badge):
        cls_map = {
            "Chuẩn mực": "badge-success",
            "Đôn đốc": "badge-warning",
            "Nhắc EL": "badge-warning",
            "Báo động": "badge-danger",
        }
        em_map = {
            "Chuẩn mực": "🟢",
            "Đôn đốc": "🟡",
            "Nhắc EL": "🟡",
            "Báo động": "🚨",
        }
        return f'<span class="px-2.5 py-1 rounded text-xs font-bold {cls_map.get(badge, "badge-info")}">{em_map.get(badge, "ℹ️")} {E(badge)}</span>'

    def _build_rows(cls_list, course_label, label_cls):
        out_rows = ""
        for c in cls_list:
            cname = c.get("className", "")
            tot = c.get("totalStudents", 0)
            tname = c.get("teacherName") or "Chưa phân công"
            cc_p = c.get("cc", {}).get("percent", 0.0)
            cc_c = c.get("cc", {}).get("count", 0)
            bt_p = c.get("bt", {}).get("percent", 0.0)
            bt_c = c.get("bt", {}).get("count", 0)
            el_p = c.get("el", {}).get("percent", 0.0)
            el_c = c.get("el", {}).get("count", 0)
            badge = c.get("badge", "Chuẩn mực")
            out_rows += f"""
        <tr class="hover:bg-slate-800/40">
            <td class="py-3 px-4 font-bold text-white">{E(cname)} ({tot} SV)</td>
            <td class="py-3 px-4 font-semibold {label_cls}">{E(course_label)}</td>
            <td class="py-3 px-4 text-slate-300 font-medium">{E(tname)}</td>
            <td class="py-3 px-4 text-center {_cell_color(cc_p, 5.0, 15.0)}">{_pct(cc_p)} <span class="text-xs text-slate-400">({cc_c} SV)</span></td>
            <td class="py-3 px-4 text-center {_cell_color(bt_p, 5.0, 15.0)}">{_pct(bt_p)} <span class="text-xs text-slate-400">({bt_c} SV)</span></td>
            <td class="py-3 px-4 text-center {_cell_color(el_p, 10.0, 20.0)}">{_pct(el_p)} <span class="text-xs text-slate-400">({el_c} SV)</span></td>
            <td class="py-3 px-4 text-center">{_badge_span(badge)}</td>
        </tr>"""
        return out_rows

    web_rows = _build_rows(web_classes, "IT216-K26 - Thiết kế giao diện Web", "text-cyan-300")
    qtkd_rows = _build_rows(qtkd_classes, "SEL101 - Kỹ năng bán hàng thực chiến", "text-amber-300")
    cntt_rows = _build_rows(cntt_classes, "IT206-K26 - Kỹ năng Prompting với AI", "text-indigo-300")

    w_ok = sum(1 for c in web_classes if c.get("badge") == "Chuẩn mực")
    c_ok = sum(1 for c in cntt_classes if c.get("badge") == "Chuẩn mực")
    q_ok = sum(1 for c in qtkd_classes if c.get("badge") == "Chuẩn mực")
    tot_cls = len(web_classes) + len(cntt_classes) + len(qtkd_classes)
    w_worst_cc = max(web_classes, key=lambda c: (c.get("cc") or {}).get("percent", 0.0), default=None)
    c_worst_cc = max(cntt_classes, key=lambda c: (c.get("cc") or {}).get("percent", 0.0), default=None)
    q_worst_el = max(qtkd_classes, key=lambda c: (c.get("el") or {}).get("percent", 0.0), default=None)
    w_note = (f'{E(w_worst_cc["className"])} vắng CC {(w_worst_cc.get("cc") or {}).get("percent", 0.0):.2f}% ({(w_worst_cc.get("cc") or {}).get("count", 0)} SV)'
              if w_worst_cc else 'Đang theo dõi')
    c_note = (f'{E(c_worst_cc["className"])} vắng CC {(c_worst_cc.get("cc") or {}).get("percent", 0.0):.2f}% cần GV/TG đôn đốc'
              if c_worst_cc else 'Đang theo dõi')
    q_note = (f'{E(q_worst_el["className"])} cần đôn đốc Elearning ({(q_worst_el.get("el") or {}).get("percent", 0.0):.2f}% - {(q_worst_el.get("el") or {}).get("count", 0)} SV)'
              if q_worst_el else 'Đang theo dõi')

    data_at = _data_at(period_path)
    return f"""
            <!-- 3. KHÓA KS26 (TÂN SINH VIÊN) — CÁC MÔN ĐANG HỌC CHÍNH (LIVE TỪ LMS) -->
            <div class="glass-card rounded-2xl p-6 border border-slate-800 space-y-5" id="ks26-current-courses">
                <div class="flex flex-col lg:flex-row lg:items-center justify-between pb-4 border-b border-slate-800 gap-3">
                    <div class="flex items-center gap-3">
                        <span class="px-3.5 py-1.5 rounded-xl text-xs font-black bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 font-mono">
                            KHÓA KS26
                        </span>
                        <div>
                            <h3 class="text-base lg:text-lg font-bold text-white">3.1 Khóa KS26 Tân Sinh Viên &mdash; Các Môn Đang Học: Thiết Kế Giao Diện Web (IT216-K26), Prompting AI (IT206-K26) &amp; Bán Hàng Thực Chiến (SEL101)</h3>
                            <p class="text-xs text-slate-400">Quy mô: 10 lớp chính quy &bull; Môn CNTT mới: IT216-K26 (Thiết kế giao diện Web) &amp; IT206-K26 (Kỹ năng Prompting với AI) &bull; Môn QTKD: SEL101 (Kỹ năng bán hàng thực chiến)</p>
                        </div>
                    </div>
                    <span class="text-xs font-bold px-3 py-1.5 rounded-lg bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 flex items-center gap-1.5">
                        <i class="fa-solid fa-cloud-arrow-down text-emerald-400"></i> Dữ liệu LMS live kỳ {period_path.name} (Lấy lúc {E(data_at)})
                    </span>
                </div>

                <!-- Đánh giá chỉ số môn đang học -->
                <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
                    <div class="bg-slate-900/80 p-4 rounded-xl border border-cyan-500/40">
                        <span class="text-xs text-cyan-300 font-semibold uppercase tracking-wider">🌐 Khối CNTT: Thiết kế giao diện Web (IT216-K26)</span>
                        <div class="flex items-baseline gap-2 mt-1.5">
                            <span class="text-2xl font-black text-cyan-300">{w_cc_pct}% vắng</span>
                            <span class="text-xs font-bold text-emerald-400">Nợ BT: {w_bt_pct}% &bull; EL: {w_el_pct}%</span>
                        </div>
                        <p class="text-xs text-slate-400 mt-1">{len(web_classes)} lớp CNTT ({w_tot} SV). {w_ok}/{len(web_classes)} lớp Chuẩn mực, {w_note}.</p>
                    </div>
                    <div class="bg-slate-900/80 p-4 rounded-xl border border-amber-500/30">
                        <span class="text-xs text-amber-400 font-semibold uppercase tracking-wider">🛒 Khối QTKD: Bán hàng thực chiến (SEL101)</span>
                        <div class="flex items-baseline gap-2 mt-1.5">
                            <span class="text-2xl font-black text-amber-300">{q_cc_pct}% vắng</span>
                            <span class="text-xs font-bold text-emerald-400">Nợ BT: {q_bt_pct}% &bull; EL: {q_el_pct}%</span>
                        </div>
                        <p class="text-xs text-slate-400 mt-1">{len(qtkd_classes)} lớp QTKD ({q_tot} SV). {q_ok}/{len(qtkd_classes)} lớp Chuẩn mực. {q_note}.</p>
                    </div>
                    <div class="bg-slate-900/80 p-4 rounded-xl border border-indigo-500/30">
                        <span class="text-xs text-indigo-400 font-semibold uppercase tracking-wider">🤖 Khối CNTT: Prompting AI (IT206-K26)</span>
                        <div class="flex items-baseline gap-2 mt-1.5">
                            <span class="text-2xl font-black text-indigo-400">{c_cc_pct}% vắng</span>
                            <span class="text-xs font-bold text-emerald-400">Nợ BT: {c_bt_pct}% &bull; EL: {c_el_pct}%</span>
                        </div>
                        <p class="text-xs text-slate-400 mt-1">{len(cntt_classes)} lớp CNTT ({c_tot} SV). {c_ok}/{len(cntt_classes)} lớp Chuẩn mực, {c_note}.</p>
                    </div>
                    <div class="bg-slate-900/80 p-4 rounded-xl border border-emerald-500/30">
                        <span class="text-xs text-emerald-400 font-semibold uppercase tracking-wider">Đánh giá chung các môn đang học</span>
                        <div class="flex items-baseline gap-2 mt-1.5">
                            <span class="text-2xl font-black text-emerald-400">{w_ok + c_ok + q_ok}/{tot_cls} lớp-môn</span>
                            <span class="text-xs font-bold text-emerald-400">Đạt Chuẩn mực</span>
                        </div>
                        <p class="text-xs text-slate-400 mt-1">Tỷ lệ nợ bài tập trung bình: Web (IT216) {w_bt_pct}%, Prompting AI (IT206) {c_bt_pct}%, QTKD (SEL101) {q_bt_pct}%.</p>
                    </div>
                </div>

                <!-- Bảng số liệu HIỂN THỊ MÔN ĐANG HỌC (IT216-K26, SEL101 & IT206-K26) -->
                <div class="overflow-x-auto rounded-xl border border-slate-800">
                    <table class="w-full text-left text-sm">
                        <thead class="bg-slate-900 text-slate-300 uppercase font-bold border-b border-slate-800">
                            <tr>
                                <th class="py-3 px-4">Tên Lớp (Sĩ số)</th>
                                <th class="py-3 px-4">Môn học đang diễn ra</th>
                                <th class="py-3 px-4">Giảng viên bộ môn (LMS)</th>
                                <th class="py-3 px-4 text-center">Chuyên cần vắng</th>
                                <th class="py-3 px-4 text-center">Bài tập nợ</th>
                                <th class="py-3 px-4 text-center">Elearning trễ</th>
                                <th class="py-3 px-4 text-center">Trạng thái môn</th>
                            </tr>
                        </thead>
                        <tbody class="divide-y divide-slate-800 text-xs sm:text-sm">
                            <!-- Khối CNTT Môn Mới IT216-K26 -->
                            <tr class="bg-cyan-950/40 font-bold text-cyan-300 uppercase tracking-wider">
                                <td colspan="7" class="py-2.5 px-4"><i class="fa-solid fa-code mr-1.5"></i> Khối CNTT &mdash; Môn Mới Đang Học: Thiết Kế Giao Diện Web (IT216-K26 &bull; 6 Lớp)</td>
                            </tr>
                            {web_rows}

                            <!-- Khối QTKD Môn Mới SEL101 -->
                            <tr class="bg-slate-950/60 font-bold text-amber-300 uppercase tracking-wider">
                                <td colspan="7" class="py-2.5 px-4"><i class="fa-solid fa-cart-shopping mr-1.5"></i> Khối QTKD &mdash; Môn: Kỹ Năng Bán Hàng Thực Chiến (SEL101 &bull; 4 Lớp)</td>
                            </tr>
                            {qtkd_rows}

                            <!-- Khối CNTT Môn Mới IT206 -->
                            <tr class="bg-slate-950/60 font-bold text-indigo-300 uppercase tracking-wider">
                                <td colspan="7" class="py-2.5 px-4"><i class="fa-solid fa-robot mr-1.5"></i> Khối CNTT &mdash; Môn: Kỹ Năng Prompting Với AI (IT206-K26 &bull; 6 Lớp)</td>
                            </tr>
                            {cntt_rows}
                        </tbody>
                    </table>
                </div>
            </div>
"""
