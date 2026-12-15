from __future__ import annotations
from pmo.reports.common import *
from pmo.reports.bc05_kpi_worklane import HCM_SHORTTERM_CLASSES

def _normalize_shortterm_mentor(raw_name: str) -> str:
    s = raw_name.strip()
    if s.lower() in ("dan pham", "phạm dân"):
        return "Phạm Dân"
    if s.lower() == "quốc bảo bùi":
        return "Bùi Quốc Bảo"
    return s


def _summarize_sessions(
    sessions: list[dict[str, Any]],
    off_sessions: list[dict[str, Any]],
    label: str,
) -> dict[str, Any]:
    sessions_sorted = sorted(sessions, key=lambda x: (x["isoDate"], x["classCode"], x["shift"]))
    by_mentor: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in sessions_sorted:
        by_mentor[s["mentor"]].append(s)

    mentors_summary: list[dict[str, Any]] = []
    for mentor_name, msessions in sorted(by_mentor.items(), key=lambda x: (-len(x[1]), x[0])):
        by_cls: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for s in msessions:
            by_cls[s["classCode"]].append(s)
        class_breakdown = []
        for cl_code, csess in sorted(by_cls.items(), key=lambda x: (-len(x[1]), x[0])):
            notes_set = {x.get("classNote", "").strip() for x in csess if x.get("classNote", "").strip()}
            class_breakdown.append({
                "classCode": cl_code,
                "role": f"Giảng viên / Mentor lớp {cl_code}",
                "branch": csess[0]["branch"],
                "sessions": len(csess),
                "hours": round(sum(x["hours"] for x in csess), 1),
                "note": "; ".join(sorted(notes_set)),
            })

        branches = sorted({x["branch"] for x in msessions})
        email = WORKLANE_EMAILS.get(mentor_name.lower(), "")
        mentors_summary.append({
            "mentor": mentor_name,
            "email": email,
            "hasWorklaneEmail": bool(email),
            "branches": ", ".join(branches),
            "primaryBranch": branches[0] if branches else "Hà Nội",
            "classCount": len(class_breakdown),
            "totalSessions": len(msessions),
            "totalHours": round(sum(x["hours"] for x in msessions), 1),
            "classBreakdown": class_breakdown,
            "dailyLogs": msessions,
        })

    return {
        "label": label,
        "totalMentors": len(mentors_summary),
        "totalSessions": len(sessions_sorted),
        "totalHours": round(sum(x["hours"] for x in sessions_sorted), 1),
        "totalOff": len(off_sessions),
        "mentors": mentors_summary,
        "sessions": sessions_sorted,
        "offSessions": off_sessions,
    }


def _read_retake_sessions() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Read the 3 earlier retake classes (IT102-RL-2601, IT103B-RL-2601A, IT103B-RL-2601B)
    and the K26 retake class (SSK101-RL-KS26 in Nov 2026).

    Returns (live_sessions, portal_sessions, retake_audit_rows).
    """
    tkb_dir = ROOT / "data" / "inputs" / "tkb_ngan_han_va_rl"
    dl_dir = Path(r"C:\Users\DELL\Downloads")

    def _pick(fname: str) -> Path | None:
        for base in (dl_dir, tkb_dir):
            p = base / fname
            if p.exists():
                return p
        return None

    live_sessions: list[dict[str, Any]] = []
    portal_sessions: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []

    rl_hn_specs = [
        ("IT102-RL-2601", "1. Thời khóa biểu tổng _1.1. TKB Hà Nội tổng_IT102-RL-2601.xlsx", "Học lại Đợt trước (15/09–16/10/2026) — LMS ghi nhận 10 buổi"),
        ("IT103B-RL-2601A", "1. Thời khóa biểu tổng _1.1. TKB Hà Nội tổng_IT103B-RL-2601A.xlsx", "Học lại Đợt trước (18/09–16/10/2026) — LMS ghi nhận 8 buổi"),
        ("IT103B-RL-2601B", "1. Thời khóa biểu tổng _1.1. TKB Hà Nội tổng_IT103B-RL-2601B.xlsx", "Học lại Đợt trước (14/09–17/10/2026) — LMS ghi nhận 9 buổi"),
    ]
    for cl_code, fname, base_note in rl_hn_specs:
        fp = _pick(fname)
        if not fp:
            continue
        wb = openpyxl.load_workbook(fp, data_only=True)
        ws = wb.active
        dates_all = []
        per_gv_live: Counter[str] = Counter()
        per_gv_portal: Counter[str] = Counter()

        for r in range(2, ws.max_row + 1):
            dt = ws.cell(r, 1).value
            if not isinstance(dt, datetime):
                continue
            ca_hoc = str(ws.cell(r, 7).value or "").strip()
            mon_hoc = str(ws.cell(r, 8).value or "").strip()
            giang_duong = str(ws.cell(r, 10).value or "").strip()
            tien_do = str(ws.cell(r, 11).value or "").strip()
            ghi_chu = str(ws.cell(r, 12).value or "").strip()
            gv_lt = _normalize_shortterm_mentor(str(ws.cell(r, 13).value or ""))
            gv_th = _normalize_shortterm_mentor(str(ws.cell(r, 14).value or ""))
            gv_raw = gv_lt or gv_th
            if not gv_raw or not ca_hoc:
                continue
            if tien_do.lower() in ("nghỉ", "thi kết thúc học phần", "hỗ trợ học tập"):
                continue

            hours = 2.0
            m_time = re.match(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", ca_hoc)
            if m_time:
                h1, m1, h2, m2 = map(int, m_time.groups())
                hours = round((h2 * 60 + m2 - h1 * 60 - m1) / 60.0, 2)

            is_portal = "portal" in giang_duong.lower()
            dates_all.append(dt.strftime("%d/%m"))
            rec = {
                "date": dt.strftime("%d/%m/%Y"),
                "isoDate": dt.strftime("%Y-%m-%d"),
                "weekday": str(ws.cell(r, 6).value or "").strip(),
                "classCode": cl_code,
                "mentor": gv_raw,
                "shift": ca_hoc,
                "room": giang_duong or "Online qua Larksuite",
                "module": mon_hoc,
                "progress": tien_do,
                "topic": f"Lớp học lại bổ sung ({cl_code})",
                "note": ("Buổi SV tự học Hệ thống Portal" if is_portal else "Buổi thực dạy Online Larksuite") + (f" · {ghi_chu}" if ghi_chu else ""),
                "classNote": base_note if not is_portal else f"{base_note} (Gồm buổi Portal)",
                "branch": "Hà Nội",
                "hours": hours,
            }
            if is_portal:
                per_gv_portal[gv_raw] += 1
                portal_sessions.append(rec)
            else:
                per_gv_live[gv_raw] += 1
                live_sessions.append(rec)

        all_gvs = sorted(set(per_gv_live.keys()) | set(per_gv_portal.keys()), key=lambda g: -(per_gv_live[g] + per_gv_portal[g]))
        for gv in all_gvs:
            audit_rows.append({
                "classCode": cl_code,
                "mentor": gv,
                "periodText": f"{dates_all[0]}–{dates_all[-1]}/2026" if dates_all else "09–10/2026",
                "liveSessions": per_gv_live[gv],
                "portalSessions": per_gv_portal[gv],
                "shift": "19:00 - 21:00 (2h)",
                "note": base_note,
            })

    # SSK101-RL-KS26: strictly filter 01/11/2026 - 30/11/2026
    fp_ssk = _pick("1. Thời khóa biểu tổng _TKB K26_SSK101-RL-KS26.xlsx")
    if fp_ssk:
        wb = openpyxl.load_workbook(fp_ssk, data_only=True)
        ws = wb.active
        ssk_cnt: Counter[str] = Counter()
        for r in range(2, ws.max_row + 1):
            dt = ws.cell(r, 1).value
            if not isinstance(dt, datetime) or not (dt.year == 2026 and dt.month == 11):
                continue
            start_t = str(ws.cell(r, 10).value or "").strip()
            end_t = str(ws.cell(r, 11).value or "").strip()
            ca_hoc = f"{start_t} - {end_t}" if start_t and end_t else ""
            tien_do = str(ws.cell(r, 12).value or "").strip()
            ghi_chu = str(ws.cell(r, 14).value or "").strip()
            gv_raw = _normalize_shortterm_mentor(str(ws.cell(r, 15).value or ""))
            cl_code = str(ws.cell(r, 17).value or "SSK101-RL-KS26").strip()
            if not gv_raw or not ca_hoc or tien_do.lower() in ("nghỉ", "hỗ trợ học tập"):
                continue
            hours = 2.0
            m_time = re.match(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", ca_hoc)
            if m_time:
                h1, m1, h2, m2 = map(int, m_time.groups())
                hours = round((h2 * 60 + m2 - h1 * 60 - m1) / 60.0, 2)
            ssk_cnt[gv_raw] += 1
            live_sessions.append({
                "date": dt.strftime("%d/%m/%Y"),
                "isoDate": dt.strftime("%Y-%m-%d"),
                "weekday": str(ws.cell(r, 6).value or "").strip(),
                "classCode": cl_code,
                "mentor": gv_raw,
                "shift": ca_hoc,
                "room": str(ws.cell(r, 8).value or "").strip() or "Cơ sở Hà Nội",
                "module": str(ws.cell(r, 9).value or "SSK101").strip(),
                "progress": tien_do,
                "topic": "Lớp học lại KS26 (SSK101-RL-KS26 · Tháng 11/2026)",
                "note": ghi_chu or "3 buổi trong tháng 11 (14, 21, 28/11); bỏ 2 buổi T12",
                "classNote": "Lớp học lại K26 (chỉ tính 3 buổi T11/2026)",
                "branch": "Hà Nội",
                "hours": hours,
            })
        for gv, cnt in ssk_cnt.items():
            audit_rows.append({
                "classCode": "SSK101-RL-KS26",
                "mentor": gv,
                "periodText": "14/11–28/11/2026",
                "liveSessions": cnt,
                "portalSessions": 0,
                "shift": "08:00 - 10:00 (2h)",
                "note": "Kỳ 01/11–30/11/2026 có 3 buổi (đã bỏ 05/12 & 12/12)",
            })

    return live_sessions, portal_sessions, audit_rows


def build_report4_data() -> dict[str, Any]:
    candidates = [
        Path(r"C:\Users\DELL\Downloads\1. Thời khóa biểu tổng _1.4. TKB hệ ngắn hạn_RA (1).xlsx"),
        ROOT / "data" / "inputs" / "tkb_ngan_han_va_rl" / "1. Thời khóa biểu tổng _1.4. TKB hệ ngắn hạn_RA (1).xlsx",
        Path(r"C:\Users\DELL\Downloads\1. Thời khóa biểu tổng _1.4. TKB hệ ngắn hạn_RA.xlsx"),
        ROOT / "data" / "inputs" / "1. Thời khóa biểu tổng _1.4. TKB hệ ngắn hạn_RA.xlsx",
    ]
    tkb_path = next((p for p in candidates if p.exists()), candidates[0])
    wb = openpyxl.load_workbook(tkb_path, data_only=True)
    ws = wb.active

    def parse_month(year: int, month: int, exclude_prefixes: tuple[str, ...] = ()) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        sessions: list[dict[str, Any]] = []
        off_sessions: list[dict[str, Any]] = []

        for r in range(2, ws.max_row + 1):
            dt = ws.cell(r, 1).value
            if not isinstance(dt, datetime):
                continue
            if dt.year != year or dt.month != month:
                continue

            thu = str(ws.cell(r, 5).value or "").strip()
            ma_lop = str(ws.cell(r, 6).value or "").strip()
            if not ma_lop:
                continue
            if exclude_prefixes and any(pref in ma_lop.upper() for pref in exclude_prefixes):
                continue

            giang_duong = str(ws.cell(r, 8).value or "").strip()
            module = str(ws.cell(r, 9).value or "").strip()
            ca_hoc = str(ws.cell(r, 10).value or "").strip()
            tien_do = str(ws.cell(r, 11).value or "").strip()
            ghi_chu = str(ws.cell(r, 12).value or "").strip()
            gv_col13 = str(ws.cell(r, 13).value or "").strip()
            gv_col22 = str(ws.cell(r, 22).value or "").strip()
            gv_raw = _normalize_shortterm_mentor(gv_col13 if gv_col13 else gv_col22)
            noi_dung = str(ws.cell(r, 16).value or "").replace("\t", " ").replace("\n", " ").strip()

            if any(ex in gv_raw.lower() for ex in EXCLUDED_STAFF):
                continue

            branch = "HCM" if ma_lop in HCM_SHORTTERM_CLASSES else "Hà Nội"
            dt_str = dt.strftime("%d/%m/%Y")
            iso_str = dt.strftime("%Y-%m-%d")

            if tien_do.lower() == "nghỉ":
                off_sessions.append({
                    "date": dt_str,
                    "isoDate": iso_str,
                    "weekday": thu,
                    "classCode": ma_lop,
                    "mentor": gv_raw or "Theo lịch nghỉ chung",
                    "status": tien_do,
                    "note": ghi_chu or "Nghỉ theo lịch lớp/công tác",
                    "branch": branch,
                })
                continue

            if tien_do.lower() == "hỗ trợ học tập":
                continue
            if "khai giảng" in module.lower():
                continue
            if not gv_raw or not ca_hoc:
                continue

            hours = 0.0
            m_time = re.match(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", ca_hoc)
            if m_time:
                h1, m1, h2, m2 = map(int, m_time.groups())
                hours = round((h2 * 60 + m2 - h1 * 60 - m1) / 60.0, 2)
            if hours < 1.0:
                continue

            sessions.append({
                "date": dt_str,
                "isoDate": iso_str,
                "weekday": thu,
                "classCode": ma_lop,
                "mentor": gv_raw,
                "shift": ca_hoc,
                "room": giang_duong,
                "module": module,
                "progress": tien_do,
                "topic": noi_dung,
                "note": ghi_chu,
                "classNote": "",
                "branch": branch,
                "hours": hours,
            })

        return sessions, off_sessions

    oct_sess, oct_off = parse_month(2026, 10)
    nov_short_sess, nov_short_off = parse_month(2026, 11, exclude_prefixes=("EMB", "BK-AIE"))
    rl_live, rl_portal, rl_audit = _read_retake_sessions()

    return {
        "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M GMT+7"),
        "retakeAudit": rl_audit,
        "periods": {
            "oct_2026": _summarize_sessions(
                oct_sess,
                oct_off,
                "Tháng 10/2026 (Chốt công chính thức 01/10 – 31/10/2026)",
            ),
            "nov_2026": _summarize_sessions(
                nov_short_sess + rl_live,
                nov_short_off,
                "Tháng 11/2026 (Hệ Ngắn Hạn [loại EMB, BK-AIE] + 4 Lớp Học Lại bổ sung · 163 buổi)",
            ),
            "nov_2026_shortterm_only": _summarize_sessions(
                nov_short_sess,
                nov_short_off,
                "Tháng 11/2026 — Riêng Hệ Ngắn Hạn (01/11 – 30/11, đã loại EMB & BK-AIE · 135 buổi)",
            ),
            "nov_2026_with_portal": _summarize_sessions(
                nov_short_sess + rl_live + rl_portal,
                nov_short_off,
                "Tháng 11/2026 + 4 Lớp Học Lại (Gồm cả 12 buổi Hệ thống Portal · 175 buổi)",
            ),
        },
    }


# ==============================================================================
# SHARED UNIFIED SHELL (Dark Glassmorphism UI + Suite Navigation)
# ==============================================================================


def write_report4_html(data: dict[str, Any]) -> Path:
    out_path = OUT_DIR / "13_Bao_Cao_Cham_Cong_Mentor_He_Ngan_Han.html"
    payload = json_for_script(data)
    content = render_shell_head("Báo Cáo 4: Chấm Công Giảng Dạy Mentor Hệ Ngắn Hạn")
    content += render_suite_navbar(4, "Báo cáo 4/4 · Chấm công giảng dạy Mentor/GV hệ ngắn hạn kèm nút gửi mail từng mentor (gồm Bảng tổng công & Chi tiết theo ngày)")
    content += f"""
  <main class="max-w-[1680px] mx-auto px-4 sm:px-6 pt-6 space-y-6">
    <!-- Header -->
    <section class="glass-card rounded-2xl p-6 flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4">
      <div>
        <div class="flex flex-wrap items-center gap-2 mb-1.5">
          <span class="px-2.5 py-0.5 rounded-lg bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[11px] font-bold uppercase tracking-wider">Báo cáo 04</span>
          <span class="px-2.5 py-0.5 rounded-lg bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 text-[11px] font-semibold">Đối chiếu 1:1 TKB Hệ Ngắn Hạn &amp; Email Worklane</span>
        </div>
        <h1 class="text-2xl font-extrabold text-white tracking-tight">BÁO CÁO CHẤM CÔNG &amp; ĐỐI SOÁT BUỔI DẠY MENTOR HỆ NGẮN HẠN</h1>
        <p class="text-xs text-slate-400 mt-1" id="r4-period-label">Kỳ chấm công: Tháng 10/2026</p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <div class="flex flex-wrap bg-slate-900 p-1 rounded-xl border border-slate-700 gap-1">
          <button id="btn-p-nov" onclick="switchR4Period('nov_2026')" class="px-3 py-1.5 rounded-lg text-xs font-bold bg-blue-600 text-white transition">T11 + Học lại ({data['periods']['nov_2026']['totalSessions']} buổi)</button>
          <button id="btn-p-nov_short" onclick="switchR4Period('nov_2026_shortterm_only')" class="px-3 py-1.5 rounded-lg text-xs font-bold text-slate-300 hover:text-white transition">Riêng Ngắn hạn T11 ({data['periods']['nov_2026_shortterm_only']['totalSessions']}b)</button>
          <button id="btn-p-nov_portal" onclick="switchR4Period('nov_2026_with_portal')" class="px-3 py-1.5 rounded-lg text-xs font-bold text-slate-300 hover:text-white transition">PA2 Gồm Portal ({data['periods']['nov_2026_with_portal']['totalSessions']}b)</button>
          <button id="btn-p-oct" onclick="switchR4Period('oct_2026')" class="px-3 py-1.5 rounded-lg text-xs font-bold text-slate-300 hover:text-white transition">T10/2026 ({data['periods']['oct_2026']['totalSessions']}b)</button>
        </div>
        <button onclick="exportReport4Timesheet6Col()" class="px-3.5 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-lg shadow-cyan-600/25 transition">
          <i class="fa-solid fa-table"></i> Xuất Bảng Công 6 Cột (Form Mẫu)
        </button>
        <button onclick="exportReport4Excel(true)" class="px-3.5 py-2 rounded-xl bg-amber-600 hover:bg-amber-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-lg shadow-amber-600/25 transition">
          <i class="fa-solid fa-user-tie"></i> Xuất Mentor Ngoài (9 Cột)
        </button>
        <button onclick="exportReport4Excel(false)" class="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-lg shadow-emerald-600/25 transition">
          <i class="fa-solid fa-file-excel"></i> Xuất Chi Phí Toàn Bộ (9 Cột)
        </button>
      </div>
    </section>

    <!-- KPI Row -->
    <section class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-blue-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Tổng Mentor / GV</div>
        <div class="text-2xl font-extrabold text-white mt-2 font-mono" id="r4-kpi-mentors">0</div>
        <div class="text-[11px] text-slate-400 mt-1" id="r4-kpi-emails">0 có email Worklane</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-emerald-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Tổng Số Buổi Tính Công</div>
        <div class="text-2xl font-extrabold text-emerald-400 mt-2 font-mono" id="r4-kpi-sessions">0</div>
        <div class="text-[11px] text-slate-400 mt-1" id="r4-kpi-hours">Tổng quy đổi 0 giờ</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-cyan-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Số Lớp Ngắn Hạn Hoạt Động</div>
        <div class="text-2xl font-extrabold text-cyan-400 mt-2 font-mono" id="r4-kpi-classes">0</div>
        <div class="text-[11px] text-slate-400 mt-1">Hà Nội &amp; TP.HCM</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-amber-400"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Buổi Nghỉ Đối Soát</div>
        <div class="text-2xl font-extrabold text-amber-300 mt-2 font-mono" id="r4-kpi-off">0</div>
        <div class="text-[11px] text-slate-400 mt-1">Đã trừ khỏi tổng công</div>
      </div>
    </section>

    <!-- Chart + Filters -->
    <section class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div class="lg:col-span-8 glass-card rounded-2xl p-5">
        <h2 class="text-sm font-bold text-white mb-1">Biểu Đồ Phân Bổ Số Buổi Dạy Theo Mentor / Giảng Viên</h2>
        <p class="text-[11px] text-slate-400 mb-3">Tất cả Mentor đều có nút Gửi Mail đối soát; Mentor chưa gắn email trên Worklane vẫn mở sẵn khung soạn thảo email</p>
        <div class="h-64 relative">
          <canvas id="chartReport4"></canvas>
        </div>
      </div>
      <div class="lg:col-span-4 glass-card rounded-2xl p-5 space-y-3">
        <h2 class="text-sm font-bold text-white flex items-center gap-2"><i class="fa-solid fa-filter text-amber-400"></i> Bộ Lọc Đối Soát Chấm Công</h2>
        <div>
          <label class="text-[11px] font-semibold text-slate-400 block mb-1">Chi nhánh</label>
          <select id="r4-f-branch" onchange="applyR4Filters()" class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
            <option value="ALL">Tất cả chi nhánh (Hà Nội &amp; HCM)</option>
            <option value="Hà Nội">Hà Nội</option>
            <option value="HCM">TP.HCM</option>
          </select>
        </div>
        <div>
          <label class="text-[11px] font-semibold text-slate-400 block mb-1">Trạng thái Email Worklane</label>
          <select id="r4-f-email" onchange="applyR4Filters()" class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
            <option value="ALL">Tất cả Mentor</option>
            <option value="YES">Đã có Email trên Worklane</option>
            <option value="NO">Chưa cập nhật Email Worklane (GV thỉnh giảng)</option>
          </select>
        </div>
        <div>
          <label class="text-[11px] font-semibold text-slate-400 block mb-1">Tìm kiếm Mentor / Mã lớp</label>
          <input id="r4-f-search" oninput="applyR4Filters()" type="text" placeholder="Nhập tên Mentor hoặc mã lớp..." class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
        </div>
      </div>
    </section>

      <!-- Mentor Summary Table -->
    <section class="glass-card rounded-2xl overflow-hidden">
      <div class="px-6 py-4 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-base font-bold text-white">I. Bảng Tổng Hợp Công Giảng Dạy Theo Từng Mentor / Giảng Viên (Không Tính Mentor Trợ Giảng)</h2>
          <p class="text-xs text-slate-400">Nhấn <strong class="text-blue-300">"✉️ Gửi Mail"</strong> để mở email đã soạn sẵn gồm <strong class="text-white">Bảng tổng công</strong> và <strong class="text-white">Chi tiết công theo ngày bên dưới bảng</strong>.</p>
        </div>
        <div class="flex items-center gap-3">
          <span class="text-xs font-mono text-slate-400" id="r4-m-count">0 Mentor</span>
          <button onclick="exportReport4Excel()" class="px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-md shadow-emerald-600/20 transition">
            <i class="fa-solid fa-file-excel"></i> Xuất Excel (3 Sheets)
          </button>
        </div>
      </div>
      <div class="overflow-x-auto custom-scrollbar">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-slate-900/90 text-[11px] font-bold uppercase text-slate-400 border-b border-slate-800">
              <th class="px-4 py-3.5">STT</th>
              <th class="px-4 py-3.5">Mentor / Giảng Viên</th>
              <th class="px-4 py-3.5">Email Hệ Thống Worklane</th>
              <th class="px-4 py-3.5 text-center">Chi Nhánh</th>
              <th class="px-4 py-3.5">Chi Tiết Theo Lớp Phụ Trách</th>
              <th class="px-4 py-3.5 text-center">Tổng Công (Buổi)</th>
              <th class="px-4 py-3.5 text-center">Tổng Giờ</th>
              <th class="px-4 py-3.5 text-right">Thao Tác</th>
            </tr>
          </thead>
          <tbody id="r4-mentor-tbody" class="divide-y divide-slate-800/60"></tbody>
        </table>
      </div>
    </section>

    <!-- Daily Breakdown Table (On Page) -->
    <section class="glass-card rounded-2xl overflow-hidden">
      <div class="px-6 py-4 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 class="text-base font-bold text-white">II. Bảng Chi Tiết Công Theo Ngày (Nhật Ký Từng Buổi Giảng Dạy)</h2>
          <p class="text-xs text-slate-400">Lọc nhanh theo từng Mentor hoặc xem toàn bộ nhật ký buổi dạy trong tháng.</p>
        </div>
        <div class="flex items-center gap-2">
          <select id="r4-f-mentor-log" onchange="renderDailyLogs()" class="bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-1.5 outline-none focus:border-blue-500"></select>
          <span class="text-xs font-mono text-slate-400" id="r4-log-count">0 buổi</span>
        </div>
      </div>
      <div class="overflow-x-auto max-h-[460px] custom-scrollbar">
        <table class="w-full text-left border-collapse text-xs">
          <thead class="sticky top-0 bg-slate-900 z-10">
            <tr class="text-[11px] font-bold uppercase text-slate-400 border-b border-slate-800">
              <th class="px-4 py-3">STT</th>
              <th class="px-4 py-3">Ngày</th>
              <th class="px-4 py-3">Thứ</th>
              <th class="px-4 py-3">Mentor / Giảng Viên</th>
              <th class="px-4 py-3">Mã Lớp</th>
              <th class="px-4 py-3 text-center">Ca Học</th>
              <th class="px-4 py-3">Giảng Đường</th>
              <th class="px-4 py-3">Tiến Độ</th>
              <th class="px-4 py-3">Nội Dung / Ghi Chú</th>
            </tr>
          </thead>
          <tbody id="r4-logs-tbody" class="divide-y divide-slate-800/60"></tbody>
        </table>
      </div>
    </section>
  </main>

  <!-- Modal Email Đối Soát Công Mentor (Có Bảng Tổng Công + Bảng Chi Tiết Theo Ngày bên dưới) -->
  <div id="modal-r4-mail" class="fixed inset-0 z-50 hidden items-center justify-center bg-black/80 backdrop-blur-sm p-4">
    <div class="glass-card rounded-2xl max-w-4xl w-full max-h-[92vh] flex flex-col overflow-hidden border border-slate-700">
      <div class="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
        <div>
          <h3 class="text-base font-bold text-white" id="r4m-title">Soạn Email Đối Soát Chấm Công Mentor</h3>
          <p class="text-xs text-slate-400 mt-0.5" id="r4m-sub"></p>
        </div>
        <button onclick="closeR4MailModal()" class="w-8 h-8 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center justify-center"><i class="fa-solid fa-xmark"></i></button>
      </div>

      <div class="p-6 overflow-y-auto custom-scrollbar space-y-4 text-xs">
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">Email Người Nhận (To)</label>
            <input id="r4m-to" type="text" placeholder="Chưa có trên Worklane — Nhập email người nhận hoặc để trống..." class="w-full bg-slate-900 border border-slate-700 text-blue-300 rounded-xl px-3 py-2 font-mono outline-none focus:border-blue-500">
          </div>
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">Tiêu Đề Email (Subject)</label>
            <input id="r4m-subj" type="text" class="w-full bg-slate-900 border border-slate-700 text-white rounded-xl px-3 py-2 outline-none focus:border-blue-500">
          </div>
        </div>

        <!-- Mode Switcher: Visual HTML Table Preview vs Editable Text -->
        <div class="flex items-center justify-between border-b border-slate-800 pb-2">
          <div class="flex gap-2">
            <button id="r4m-tab-html" onclick="switchR4MailTab('html')" class="px-3 py-1.5 rounded-lg text-xs font-bold bg-blue-600 text-white">Xem Trước Bảng Chuẩn (Copy dán Gmail/Outlook)</button>
            <button id="r4m-tab-text" onclick="switchR4MailTab('text')" class="px-3 py-1.5 rounded-lg text-xs font-bold bg-slate-800 text-slate-300 hover:text-white">Chỉnh Sửa Nội Dung Văn Bản (Gửi mailto:/Gmail)</button>
          </div>
        </div>

        <!-- HTML Visual Preview Container -->
        <div id="r4m-preview-html" class="bg-white text-slate-900 rounded-xl p-5 space-y-4 text-xs leading-relaxed border border-slate-300 shadow-inner"></div>

        <!-- Editable Textarea -->
        <div id="r4m-edit-text" class="hidden">
          <textarea id="r4m-body" rows="16" class="w-full bg-slate-950 border border-slate-700 text-slate-200 rounded-xl p-3.5 font-mono text-[11px] leading-relaxed outline-none focus:border-blue-500"></textarea>
        </div>
      </div>

      <div class="px-6 py-4 border-t border-slate-800 flex flex-wrap items-center justify-between gap-2.5 bg-slate-900/60">
        <span class="text-[11px] text-slate-400"><i class="fa-solid fa-lightbulb text-amber-400 mr-1"></i> Mẹo: Nút <strong>Sao chép Bảng HTML</strong> giữ nguyên khung kẻ bảng khi dán (Ctrl+V) vào Gmail/Outlook.</span>
        <div class="flex flex-wrap items-center gap-2">
          <button onclick="copyR4RichHtml()" class="px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold flex items-center gap-1.5"><i class="fa-regular fa-copy"></i> Sao chép Bảng HTML</button>
          <button onclick="openR4Gmail()" class="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold flex items-center gap-1.5"><i class="fa-brands fa-google"></i> Mở Gmail Web</button>
          <button onclick="openR4Mailto()" class="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5"><i class="fa-solid fa-paper-plane"></i> Mở App Mail (mailto:)</button>
        </div>
      </div>
    </div>
  </div>

  <script>
    const R4_DATA = {payload};
    let currentPeriodKey = 'nov_2026';
    let r4FilteredMentors = [];
    let r4Chart = null;
    let currentMailHtmlRaw = '';

    function switchR4Period(pkey) {{
      currentPeriodKey = pkey;
      const btnMap = {{
        'nov_2026': 'btn-p-nov',
        'nov_2026_shortterm_only': 'btn-p-nov_short',
        'nov_2026_with_portal': 'btn-p-nov_portal',
        'oct_2026': 'btn-p-oct'
      }};
      Object.entries(btnMap).forEach(([k, bid]) => {{
        const el = document.getElementById(bid);
        if (!el) return;
        el.className = (k === pkey)
          ? 'px-3 py-1.5 rounded-lg text-xs font-bold bg-blue-600 text-white transition'
          : 'px-3 py-1.5 rounded-lg text-xs font-bold text-slate-300 hover:text-white transition';
      }});
      populateMentorDropdown();
      applyR4Filters();
    }}

    function populateMentorDropdown() {{
      const pdata = R4_DATA.periods[currentPeriodKey];
      const sel = document.getElementById('r4-f-mentor-log');
      sel.innerHTML = '<option value="ALL">Tất cả Mentor (' + pdata.totalSessions + ' buổi)</option>' +
        pdata.mentors.map(m => `<option value="${{m.mentor}}">${{m.mentor}} (${{m.totalSessions}} buổi)</option>`).join('');
    }}

    function applyR4Filters() {{
      const pdata = R4_DATA.periods[currentPeriodKey];
      document.getElementById('r4-period-label').textContent = `Kỳ chấm công: ${{pdata.label}}`;

      const br = document.getElementById('r4-f-branch').value;
      const em = document.getElementById('r4-f-email').value;
      const q = document.getElementById('r4-f-search').value.trim().toLowerCase();

      r4FilteredMentors = pdata.mentors.filter(m => {{
        if (br !== 'ALL' && !m.branches.includes(br)) return false;
        if (em === 'YES' && !m.hasWorklaneEmail) return false;
        if (em === 'NO' && m.hasWorklaneEmail) return false;
        if (q) {{
          const hay = `${{m.mentor}} ${{m.email}} ${{m.classBreakdown.map(c => c.classCode).join(' ')}}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }}
        return true;
      }});

      renderR4();
    }}

    function renderR4() {{
      const pdata = R4_DATA.periods[currentPeriodKey];
      const rows = r4FilteredMentors;
      const totSess = rows.reduce((a, b) => a + b.totalSessions, 0);
      const totHrs = rows.reduce((a, b) => a + b.totalHours, 0);
      const emailYes = rows.filter(m => m.hasWorklaneEmail).length;
      const uniqCls = new Set();
      rows.forEach(m => m.classBreakdown.forEach(c => uniqCls.add(c.classCode)));

      document.getElementById('r4-kpi-mentors').textContent = rows.length;
      document.getElementById('r4-kpi-emails').textContent = `${{emailYes}} có email Worklane / ${{rows.length - emailYes}} bổ sung ngoài`;
      document.getElementById('r4-kpi-sessions').textContent = totSess;
      document.getElementById('r4-kpi-hours').textContent = `Tổng quy đổi ${{totHrs.toFixed(1)}} giờ`;
      document.getElementById('r4-kpi-classes').textContent = uniqCls.size;
      document.getElementById('r4-kpi-off').textContent = pdata.totalOff;
      document.getElementById('r4-m-count').textContent = `${{rows.length}} Mentor · ${{totSess}} buổi`;

      document.getElementById('r4-mentor-tbody').innerHTML = rows.map((m, i) => {{
        const emailBadge = m.hasWorklaneEmail
          ? `<span class="font-mono text-blue-300">${{m.email}}</span>`
          : `<span class="px-2 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700 text-[10px]">Chưa có trên Worklane</span>`;
        const clsSummary = m.classBreakdown.map(c =>
          `<div class="text-[11px] text-slate-300"><span class="font-mono text-cyan-300">${{c.classCode}}</span> (${{c.branch}}): <strong>${{c.sessions}} buổi</strong></div>`
        ).join('');

        return `<tr class="hover:bg-slate-800/40 transition">
          <td class="px-4 py-3 font-mono text-slate-400">${{i + 1}}</td>
          <td class="px-4 py-3 font-bold text-white">${{m.mentor}}</td>
          <td class="px-4 py-3">${{emailBadge}}</td>
          <td class="px-4 py-3 text-center"><span class="px-2 py-0.5 rounded bg-slate-800 text-slate-200 text-[11px] font-semibold">${{m.branches}}</span></td>
          <td class="px-4 py-3">${{clsSummary}}</td>
          <td class="px-4 py-3 text-center font-mono font-extrabold text-emerald-400 text-sm">${{m.totalSessions}}</td>
          <td class="px-4 py-3 text-center font-mono text-amber-300">${{m.totalHours.toFixed(1)}}h</td>
          <td class="px-4 py-3 text-right">
            <div class="flex items-center justify-end gap-1.5">
              <button onclick="focusMentorLogs('${{m.mentor}}')" class="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-[11px] font-semibold" title="Xem nhật ký ngày">
                <i class="fa-solid fa-calendar-days"></i>
              </button>
              <button onclick="openR4MailModal('${{m.mentor}}')" class="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-[11px] font-bold flex items-center gap-1.5 shadow-md shadow-blue-600/20">
                <i class="fa-solid fa-envelope"></i> Gửi Mail
              </button>
            </div>
          </td>
        </tr>`;
      }}).join('');

      renderDailyLogs();

      const ctx = document.getElementById('chartReport4').getContext('2d');
      if (r4Chart) r4Chart.destroy();
      r4Chart = new Chart(ctx, {{
        type: 'bar',
        data: {{
          labels: rows.map(m => m.mentor),
          datasets: [{{
            label: 'Số buổi dạy tính công',
            data: rows.map(m => m.totalSessions),
            backgroundColor: rows.map(m => m.hasWorklaneEmail ? 'rgba(56, 189, 248, 0.78)' : 'rgba(245, 158, 11, 0.78)'),
            borderRadius: 5,
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{ legend: {{ display: false }} }},
          scales: {{
            x: {{ ticks: {{ color: '#94a3b8', font: {{ size: 9 }} }}, grid: {{ display: false }} }},
            y: {{ ticks: {{ color: '#94a3b8' }}, grid: {{ color: 'rgba(148,163,184,0.1)' }} }}
          }}
        }}
      }});
    }}

    function focusMentorLogs(mentorName) {{
      document.getElementById('r4-f-mentor-log').value = mentorName;
      renderDailyLogs();
      document.getElementById('r4-f-mentor-log').scrollIntoView({{ behavior: 'smooth', block: 'center' }});
    }}

    function renderDailyLogs() {{
      const pdata = R4_DATA.periods[currentPeriodKey];
      const mSel = document.getElementById('r4-f-mentor-log').value;
      const br = document.getElementById('r4-f-branch').value;
      const logs = pdata.sessions.filter(s => (mSel === 'ALL' || s.mentor === mSel) && (br === 'ALL' || s.branch === br));
      document.getElementById('r4-log-count').textContent = `${{logs.length}} buổi dạy`;
      document.getElementById('r4-logs-tbody').innerHTML = logs.map((s, i) => `
        <tr class="hover:bg-slate-800/40 transition">
          <td class="px-4 py-2.5 font-mono text-slate-400">${{i + 1}}</td>
          <td class="px-4 py-2.5 font-mono text-white">${{s.date}}</td>
          <td class="px-4 py-2.5 text-slate-300">${{s.weekday}}</td>
          <td class="px-4 py-2.5 font-bold text-blue-300">${{s.mentor}}</td>
          <td class="px-4 py-2.5 font-mono text-cyan-300">${{s.classCode}}</td>
          <td class="px-4 py-2.5 text-center font-mono text-slate-300">${{s.shift}}</td>
          <td class="px-4 py-2.5 text-slate-300">${{s.room}}</td>
          <td class="px-4 py-2.5 text-emerald-300 font-semibold">${{s.progress}}</td>
          <td class="px-4 py-2.5 text-slate-300">${{s.topic}} ${{s.note ? '· ' + s.note : ''}}</td>
        </tr>
      `).join('');
    }}

    function switchR4MailTab(mode) {{
      const pHtml = document.getElementById('r4m-preview-html');
      const eText = document.getElementById('r4m-edit-text');
      const bHtml = document.getElementById('r4m-tab-html');
      const bText = document.getElementById('r4m-tab-text');
      if (mode === 'html') {{
        pHtml.classList.remove('hidden');
        eText.classList.add('hidden');
        bHtml.className = 'px-3 py-1.5 rounded-lg text-xs font-bold bg-blue-600 text-white';
        bText.className = 'px-3 py-1.5 rounded-lg text-xs font-bold bg-slate-800 text-slate-300 hover:text-white';
      }} else {{
        pHtml.classList.add('hidden');
        eText.classList.remove('hidden');
        bText.className = 'px-3 py-1.5 rounded-lg text-xs font-bold bg-blue-600 text-white';
        bHtml.className = 'px-3 py-1.5 rounded-lg text-xs font-bold bg-slate-800 text-slate-300 hover:text-white';
      }}
    }}

    function openR4MailModal(mentorName) {{
      const pdata = R4_DATA.periods[currentPeriodKey];
      const m = pdata.mentors.find(x => x.mentor === mentorName);
      if (!m) return;

      const periodName = currentPeriodKey === 'oct_2026' ? 'Tháng 10/2026' : 'Tháng 11/2026';
      document.getElementById('r4m-title').textContent = `Đối Soát Chấm Công & Soạn Email — ${{m.mentor}}`;
      document.getElementById('r4m-sub').textContent = m.hasWorklaneEmail
        ? `Email Worklane: ${{m.email}} · Tổng ${{m.totalSessions}} buổi (${{m.totalHours.toFixed(1)}}h)`
        : `Chưa có email trên Worklane (Có thể nhập bổ sung bên dưới) · Tổng ${{m.totalSessions}} buổi (${{m.totalHours.toFixed(1)}}h)`;

      document.getElementById('r4m-to').value = m.email || '';
      document.getElementById('r4m-subj').value = `[Rikkei Education - Ban QLĐT] Đối soát chấm công giảng dạy hệ ngắn hạn ${{periodName}} — ${{m.mentor}} (${{m.totalSessions}} buổi)`;

      // Build Visual Rich HTML Email (Table 1: Bảng tổng công + Table 2: Bảng chi tiết công theo ngày bên dưới)
      const summaryRowsHtml = m.classBreakdown.map((c, idx) => `
        <tr>
          <td style="border:1px solid #cbd5e1;padding:6px 10px;text-align:center;">${{idx + 1}}</td>
          <td style="border:1px solid #cbd5e1;padding:6px 10px;font-weight:600;">${{c.classCode}}</td>
          <td style="border:1px solid #cbd5e1;padding:6px 10px;">${{c.role}}</td>
          <td style="border:1px solid #cbd5e1;padding:6px 10px;text-align:center;">${{c.branch}}</td>
          <td style="border:1px solid #cbd5e1;padding:6px 10px;text-align:center;font-weight:700;color:#0f766e;">${{c.sessions}} buổi</td>
          <td style="border:1px solid #cbd5e1;padding:6px 10px;text-align:center;">${{c.hours.toFixed(1)}}h</td>
          <td style="border:1px solid #cbd5e1;padding:6px 10px;">${{c.note || ''}}</td>
        </tr>
      `).join('');

      const dailyRowsHtml = m.dailyLogs.map((s, idx) => `
        <tr>
          <td style="border:1px solid #cbd5e1;padding:5px 8px;text-align:center;">${{idx + 1}}</td>
          <td style="border:1px solid #cbd5e1;padding:5px 8px;text-align:center;font-weight:600;">${{s.date}}</td>
          <td style="border:1px solid #cbd5e1;padding:5px 8px;text-align:center;">${{s.weekday}}</td>
          <td style="border:1px solid #cbd5e1;padding:5px 8px;font-weight:600;">${{s.classCode}}</td>
          <td style="border:1px solid #cbd5e1;padding:5px 8px;text-align:center;">${{s.shift}}</td>
          <td style="border:1px solid #cbd5e1;padding:5px 8px;">${{s.room}}</td>
          <td style="border:1px solid #cbd5e1;padding:5px 8px;">${{s.progress}}</td>
          <td style="border:1px solid #cbd5e1;padding:5px 8px;">${{s.topic}} ${{s.note ? '(' + s.note + ')' : ''}}</td>
        </tr>
      `).join('');

      const htmlBody = `
        <div style="font-family:Arial,sans-serif;font-size:13px;color:#0f172a;line-height:1.55;">
          <p>Kính gửi Anh/Chị <strong>${{m.mentor}}</strong>,</p>
          <p>Ban Quản lý Đào tạo (Rikkei Education) xin gửi bảng đối soát chấm công giảng dạy hệ ngắn hạn <strong>${{periodName}}</strong> của Anh/Chị như sau:</p>

          <h4 style="margin:14px 0 6px 0;color:#1e3a8a;">I. BẢNG TỔNG HỢP CÔNG GIẢNG DẠY (BẢNG TỔNG CÔNG)</h4>
          <table style="border-collapse:collapse;width:100%;font-size:12px;margin-bottom:16px;">
            <thead>
              <tr style="background-color:#1e3a8a;color:#ffffff;">
                <th style="border:1px solid #1e3a8a;padding:7px 10px;">STT</th>
                <th style="border:1px solid #1e3a8a;padding:7px 10px;text-align:left;">Lớp đào tạo</th>
                <th style="border:1px solid #1e3a8a;padding:7px 10px;text-align:left;">Diễn giải</th>
                <th style="border:1px solid #1e3a8a;padding:7px 10px;">Chi nhánh</th>
                <th style="border:1px solid #1e3a8a;padding:7px 10px;">Số buổi công</th>
                <th style="border:1px solid #1e3a8a;padding:7px 10px;">Giờ quy đổi</th>
                <th style="border:1px solid #1e3a8a;padding:7px 10px;text-align:left;">Ghi chú</th>
              </tr>
            </thead>
            <tbody>
              ${{summaryRowsHtml}}
              <tr style="background-color:#f1f5f9;font-weight:700;">
                <td colspan="4" style="border:1px solid #cbd5e1;padding:7px 10px;text-align:right;">TỔNG CỘNG CÔNG TRONG THÁNG:</td>
                <td style="border:1px solid #cbd5e1;padding:7px 10px;text-align:center;color:#0f766e;">${{m.totalSessions}} buổi</td>
                <td style="border:1px solid #cbd5e1;padding:7px 10px;text-align:center;">${{m.totalHours.toFixed(1)}} giờ</td>
                <td style="border:1px solid #cbd5e1;padding:7px 10px;"></td>
              </tr>
            </tbody>
          </table>

          <h4 style="margin:16px 0 6px 0;color:#1e3a8a;">II. BẢNG CHI TIẾT CÔNG THEO NGÀY (CHI TIẾT TỪNG BUỔI DẠY)</h4>
          <table style="border-collapse:collapse;width:100%;font-size:12px;">
            <thead>
              <tr style="background-color:#0f172a;color:#ffffff;">
                <th style="border:1px solid #0f172a;padding:6px 8px;">STT</th>
                <th style="border:1px solid #0f172a;padding:6px 8px;">Ngày</th>
                <th style="border:1px solid #0f172a;padding:6px 8px;">Thứ</th>
                <th style="border:1px solid #0f172a;padding:6px 8px;text-align:left;">Mã lớp</th>
                <th style="border:1px solid #0f172a;padding:6px 8px;">Ca học</th>
                <th style="border:1px solid #0f172a;padding:6px 8px;text-align:left;">Giảng đường</th>
                <th style="border:1px solid #0f172a;padding:6px 8px;text-align:left;">Tiến độ</th>
                <th style="border:1px solid #0f172a;padding:6px 8px;text-align:left;">Nội dung Module / Ghi chú</th>
              </tr>
            </thead>
            <tbody>${{dailyRowsHtml}}</tbody>
          </table>

          <p style="margin-top:14px;">Anh/Chị vui lòng kiểm tra lại số liệu và phản hồi xác nhận cho Ban QLĐT trước <strong>17h00 ngày 22 hàng tháng</strong> để kịp tổng hợp quyết toán.</p>
          <p>Trân trọng,<br><strong>Ban Quản lý Đào tạo — Rikkei Education</strong></p>
        </div>
      `;

      currentMailHtmlRaw = htmlBody;
      document.getElementById('r4m-preview-html').innerHTML = htmlBody;

      // Also build clean aligned plaintext version containing BOTH summary table and daily breakdown below
      const sumPlain = m.classBreakdown.map((c, idx) =>
        `${{idx + 1}}. ${{c.classCode}} (${{c.branch}}): ${{c.sessions}} buổi (${{c.hours.toFixed(1)}}h)${{c.note ? ' — ' + c.note : ''}}`
      );
      const dayPlain = m.dailyLogs.map((s, idx) =>
        `${{String(idx + 1).padStart(2, '0')}}. ${{s.date}} (${{s.weekday}}) | ${{s.classCode}} | ${{s.shift}} | ${{s.progress}} | ${{s.topic}}${{s.note ? ' (' + s.note + ')' : ''}}`
      );
      document.getElementById('r4m-body').value = [
        `Kính gửi Anh/Chị ${{m.mentor}},`,
        ``,
        `Ban Quản lý Đào tạo (Rikkei Education) xin gửi bảng đối soát chấm công giảng dạy hệ ngắn hạn ${{periodName}} của Anh/Chị:`,
        ``,
        `I. BẢNG TỔNG CÔNG THEO LỚP (TỔNG CỘNG: ${{m.totalSessions}} BUỔI · ${{m.totalHours.toFixed(1)}} GIỜ):`,
        ...sumPlain,
        `=> TỔNG CÔNG: ${{m.totalSessions}} buổi (${{m.totalHours.toFixed(1)}} giờ)`,
        ``,
        `II. CHI TIẾT CÔNG THEO NGÀY:`,
        ...dayPlain,
        ``,
        `Anh/Chị vui lòng kiểm tra lại số liệu và phản hồi xác nhận cho Ban QLĐT để kịp tổng hợp quyết toán.`,
        `Trân trọng,`,
        `Ban Quản lý Đào tạo — Rikkei Education`
      ].join('\\n');

      switchR4MailTab('html');
      const modal = document.getElementById('modal-r4-mail');
      modal.classList.remove('hidden');
      modal.classList.add('flex');
    }}

    function closeR4MailModal() {{
      const modal = document.getElementById('modal-r4-mail');
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    }}

    async function copyR4RichHtml() {{
      const plain = document.getElementById('r4m-body').value;
      try {{
        if (window.ClipboardItem) {{
          const blobHtml = new Blob([currentMailHtmlRaw], {{ type: 'text/html' }});
          const blobText = new Blob([plain], {{ type: 'text/plain' }});
          await navigator.clipboard.write([new ClipboardItem({{ 'text/html': blobHtml, 'text/plain': blobText }})]);
          alert('Đã sao chép Email kèm cả 2 Bảng định dạng HTML! Hãy mở Gmail/Outlook và nhấn Ctrl+V.');
          return;
        }}
      }} catch (e) {{}}
      await navigator.clipboard.writeText(plain);
      alert('Đã sao chép nội dung văn bản Email vào Clipboard!');
    }}

    function openR4Mailto() {{
      const to = encodeURIComponent(document.getElementById('r4m-to').value.trim());
      const su = encodeURIComponent(document.getElementById('r4m-subj').value);
      const bo = encodeURIComponent(document.getElementById('r4m-body').value);
      window.location.href = `mailto:${{to}}?subject=${{su}}&body=${{bo}}`;
    }}

    function openR4Gmail() {{
      const to = encodeURIComponent(document.getElementById('r4m-to').value.trim());
      const su = encodeURIComponent(document.getElementById('r4m-subj').value);
      const bo = encodeURIComponent(document.getElementById('r4m-body').value);
      window.open(`https://mail.google.com/mail/?view=cm&fs=1&to=${{to}}&su=${{su}}&body=${{bo}}`, '_blank');
    }}

    const INTERNAL_MENTORS_SET = new Set([
      'nguyễn bá minh đạo', 'nguyễn thanh bình phước', 'nguyễn công hưởng',
      'hồ xuân hùng', 'trần văn cao', 'bùi thanh hải', 'phạm tuấn bình',
      'nguyễn văn luận', 'nguyễn đức minh', 'nguyễn xuân bách',
      'ngọ văn quý', 'lương quốc tuấn', 'trần minh cường',
      'lê hà thanh sang', 'hoàng thị hậu', 'hoàng thị kim oanh',
      'đặng quỳnh trang', 'nguyễn ngọc vân khanh', 'lê nhựt mi'
    ]);
    const EXT_RATES_MAP = {{
      'lê đình đức': [500000, 1000000, 'Lê Đình Đức'],
      'hoàng mạnh toàn': [500000, 1000000, 'Hoàng Mạnh Toàn'],
      'nguyễn viết cường': [350000, 700000, 'Nguyễn Viết Cường'],
      'nguyễn thế phong': [350000, 700000, 'Nguyễn Thế Phong'],
      'hồ tất long': [350000, 700000, 'Hồ Tất Long'],
      'dan pham': [500000, 1000000, 'Phạm Dân'],
      'phạm dân': [500000, 1000000, 'Phạm Dân'],
      'đỗ quỳnh anh': [335000, 1005000, 'Đỗ Quỳnh Anh'],
      'đặng đức vương': [350000, 700000, 'Đặng Đức Vương'],
      'vũ lê minh': [335000, 1005000, 'Vũ Lê Minh']
    }};
    const HCM_COST_CLASSES = new Set([
      'TSU-PTON-JV260202', 'TSU-PTON-JV260327',
      'JS-PTHB260326', 'JS-PTHB260608', 'BRSE-PTON-NI260527'
    ]);
    function isRetakeCls(cc) {{
      const u = (cc || '').toUpperCase();
      return u.includes('-RL-') || u.endsWith('-RL');
    }}

    function buildCostRowsFromPeriod(pdata, externalOnly) {{
      const internalRows = [];
      const externalRows = [];
      const rawItems = [];
      pdata.mentors.forEach(m => {{
        m.classBreakdown.forEach(cb => {{
          rawItems.push({{
            rawMentor: m.mentor,
            classCode: cb.classCode,
            sessions: Number(cb.sessions || 0),
            hours: Number(cb.hours || 0),
            note: cb.note || ''
          }});
        }});
      }});
      const prefixes = ['TSU-', 'JB-IOC-', 'JS-', 'BRSE-PTON-NI', 'AI-SDLC-', 'IT102-RL-', 'IT103B-RL-', 'SSK101-RL-', 'FE-', 'BRSE-PTON26', 'BA-', 'TES-'];
      rawItems.sort((a, b) => {{
        let pa = prefixes.findIndex(p => a.classCode.startsWith(p));
        let pb = prefixes.findIndex(p => b.classCode.startsWith(p));
        if (pa < 0) pa = 99;
        if (pb < 0) pb = 99;
        return pa - pb || a.classCode.localeCompare(b.classCode) || a.rawMentor.localeCompare(b.rawMentor);
      }});

      rawItems.forEach(it => {{
        const nlow = it.rawMentor.trim().toLowerCase();
        const isInternal = INTERNAL_MENTORS_SET.has(nlow);
        const retake = isRetakeCls(it.classCode);
        let hourly = 250000, perSess = retake ? 500000 : 750000, dispName = it.rawMentor.trim();
        if (!isInternal) {{
          if (EXT_RATES_MAP[nlow]) {{
            hourly = EXT_RATES_MAP[nlow][0];
            perSess = EXT_RATES_MAP[nlow][1];
            dispName = EXT_RATES_MAP[nlow][2];
          }} else if (it.classCode.startsWith('BA-')) {{
            hourly = 350000; perSess = 700000;
          }} else if (it.classCode.startsWith('TES-')) {{
            hourly = 335000; perSess = 1005000;
          }} else {{
            hourly = 500000; perSess = 1000000;
          }}
        }}
        const rec = {{
          mentor: dispName,
          sessions: it.sessions,
          hourlyRate: hourly,
          sessionRate: perSess,
          totalCost: it.sessions * perSess,
          description: `Giảng viên lớp ${{it.classCode}}`,
          branch: HCM_COST_CLASSES.has(it.classCode) ? 'HCM' : 'Hà Nội',
          note: it.note,
          isExternal: !isInternal,
          isRetake: retake
        }};
        if (rec.isExternal) externalRows.push(rec);
        else internalRows.push(rec);
      }});
      return externalOnly ? externalRows : internalRows.concat(externalRows);
    }}

    function buildMentorCostFormSheet(monthLabel, rows, subtitleExtra) {{
      const ncols = 14;
      const thinBlack = {{
        top: {{ style: 'thin', color: {{ rgb: '000000' }} }},
        bottom: {{ style: 'thin', color: {{ rgb: '000000' }} }},
        left: {{ style: 'thin', color: {{ rgb: '000000' }} }},
        right: {{ style: 'thin', color: {{ rgb: '000000' }} }}
      }};
      const thinGray = {{
        top: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }},
        bottom: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }},
        left: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }},
        right: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }}
      }};
      const pivTotBdr = {{
        top: {{ style: 'medium', color: {{ rgb: '1D4ED8' }} }},
        bottom: {{ style: 'medium', color: {{ rgb: '1D4ED8' }} }},
        left: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }},
        right: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }}
      }};

      // Aggregate right-hand pivot summary table
      const aggMap = {{}};
      rows.forEach(r => {{
        if (!aggMap[r.mentor]) aggMap[r.mentor] = {{ sessions: 0, cost: 0 }};
        aggMap[r.mentor].sessions += r.sessions;
        aggMap[r.mentor].cost += r.totalCost;
      }});
      const pivMentors = Object.keys(aggMap).sort((a, b) =>
        aggMap[b].sessions - aggMap[a].sessions || aggMap[b].cost - aggMap[a].cost || a.localeCompare(b)
      );

      const maxRow = Math.max(4 + rows.length + 1, 4 + pivMentors.length + 2);
      const aoa = [];
      const rowHeights = [];
      for (let r = 0; r < maxRow; r++) {{
        aoa.push(new Array(ncols).fill(''));
        rowHeights.push({{ hpt: r < 2 ? 20 : (r === 2 ? 32 : 24) }});
      }}

      aoa[0][0] = `CHI PHÍ GIẢNG DẠY HỆ NGẮN HẠN${{subtitleExtra || ''}}\\n(${{monthLabel}})`;
      const leftHdrs = [
        'STT', 'Giảng viên/Trợ giảng', 'Số\\nbuổi', 'Đơn giá\\n(Theo giờ)',
        'Đơn giá\\n(Theo buổi)', 'Tổng tiền', 'Diễn giải', 'Chi Nhánh', 'Ghi chú'
      ];
      leftHdrs.forEach((h, idx) => {{ aoa[2][idx] = h; }});

      let grandCost = 0;
      rows.forEach((r, idx) => {{
        const rr = 3 + idx;
        grandCost += r.totalCost;
        aoa[rr][0] = idx + 1;
        aoa[rr][1] = r.mentor;
        aoa[rr][2] = r.sessions;
        aoa[rr][3] = r.hourlyRate;
        aoa[rr][4] = r.sessionRate;
        aoa[rr][5] = r.totalCost;
        aoa[rr][6] = r.description;
        aoa[rr][7] = r.branch;
        aoa[rr][8] = r.note || '';
      }});
      const leftTotRow = 3 + rows.length;
      aoa[leftTotRow][4] = 'Tổng';
      aoa[leftTotRow][5] = grandCost;

      // Pivot table at Cols L (11), M (12), N (13), starting at Row 4 (index 3)
      aoa[3][11] = 'Giảng viên/Trợ\\ngiảng';
      aoa[3][12] = 'Tổng:Số buổi';
      aoa[3][13] = 'Tổng:Tổng\\ntiền';

      let pivSumSess = 0, pivSumCost = 0;
      pivMentors.forEach((mName, idx) => {{
        const pr = 4 + idx;
        const info = aggMap[mName];
        pivSumSess += info.sessions;
        pivSumCost += info.cost;
        aoa[pr][11] = mName;
        aoa[pr][12] = info.sessions;
        aoa[pr][13] = info.cost;
      }});
      const pivTotRow = 4 + pivMentors.length;
      aoa[pivTotRow][11] = 'Total';
      aoa[pivTotRow][12] = pivSumSess;
      aoa[pivTotRow][13] = pivSumCost;

      const ws = XLSX.utils.aoa_to_sheet(aoa);
      ws['!merges'] = [{{ s: {{ r: 0, c: 0 }}, e: {{ r: 1, c: 8 }} }}];
      ws['!cols'] = [
        {{ wch: 6 }}, {{ wch: 26 }}, {{ wch: 9 }}, {{ wch: 14 }}, {{ wch: 14 }},
        {{ wch: 15 }}, {{ wch: 34 }}, {{ wch: 12 }}, {{ wch: 22 }},
        {{ wch: 4 }}, {{ wch: 4 }},
        {{ wch: 25 }}, {{ wch: 13 }}, {{ wch: 18 }}
      ];
      ws['!rows'] = rowHeights;

      // Style cells
      for (let r = 0; r < maxRow; r++) {{
        for (let c = 0; c < ncols; c++) {{
          const addr = XLSX.utils.encode_cell({{ r, c }});
          if (!ws[addr]) continue;
          const cell = ws[addr];

          // Title A1:I2
          if (r <= 1 && c <= 8) {{
            cell.s = {{
              font: {{ name: 'Tahoma', sz: 11, bold: true, color: {{ rgb: '000000' }} }},
              alignment: {{ horizontal: 'center', vertical: 'center', wrapText: true }},
              border: {{
                top: r === 0 ? {{ style: 'thin', color: {{ rgb: '000000' }} }} : undefined,
                bottom: r === 1 ? {{ style: 'thin', color: {{ rgb: '000000' }} }} : undefined,
                left: c === 0 ? {{ style: 'thin', color: {{ rgb: '000000' }} }} : undefined,
                right: c === 8 ? {{ style: 'thin', color: {{ rgb: '000000' }} }} : undefined
              }}
            }};
          }}
          // Left headers Row 3 (r=2, c=0..8)
          else if (r === 2 && c <= 8) {{
            cell.s = {{
              fill: {{ fgColor: {{ rgb: 'FFFFFF' }} }},
              font: {{ name: 'Tahoma', sz: 10, bold: true, color: {{ rgb: '000000' }} }},
              alignment: {{ horizontal: 'center', vertical: 'center', wrapText: true }},
              border: thinBlack
            }};
          }}
          // Left data rows (r=3..3+rows.length-1, c=0..8)
          else if (r >= 3 && r < 3 + rows.length && c <= 8) {{
            const rObj = rows[r - 3];
            const fg = rObj.isExternal ? 'FFF2CC' : 'FFFFFF';
            if (c >= 3 && c <= 5) cell.z = '#,##0';
            cell.s = {{
              fill: {{ fgColor: {{ rgb: fg }} }},
              font: {{ name: 'Tahoma', sz: 10, bold: false, color: {{ rgb: '000000' }} }},
              alignment: {{ horizontal: 'center', vertical: 'center', wrapText: true }},
              border: thinBlack
            }};
          }}
          // Left total row (r=leftTotRow, c=4..5)
          else if (r === leftTotRow && c === 4) {{
            cell.s = {{
              font: {{ name: 'Tahoma', sz: 10, bold: true, color: {{ rgb: '000000' }} }},
              alignment: {{ horizontal: 'right', vertical: 'center' }}
            }};
          }}
          else if (r === leftTotRow && c === 5) {{
            cell.z = '#,##0';
            cell.s = {{
              fill: {{ fgColor: {{ rgb: 'FFFF00' }} }},
              font: {{ name: 'Tahoma', sz: 10, bold: true, color: {{ rgb: '000000' }} }},
              alignment: {{ horizontal: 'center', vertical: 'center' }},
              border: thinBlack
            }};
          }}

          // Right Pivot Table (c=11..13)
          if (r === 3 && c >= 11 && c <= 13) {{
            const isBlue = c >= 12;
            cell.s = {{
              fill: {{ fgColor: {{ rgb: isBlue ? '1D4ED8' : 'FFFFFF' }} }},
              font: {{ name: 'Tahoma', sz: 10, bold: true, color: {{ rgb: isBlue ? 'FFFFFF' : '000000' }} }},
              alignment: {{ horizontal: 'left', vertical: 'center', wrapText: true }},
              border: thinGray
            }};
          }} else if (r >= 4 && r < 4 + pivMentors.length && c >= 11 && c <= 13) {{
            const isEven = (r - 4) % 2 === 1;
            if (c === 12) cell.z = '#,##0';
            if (c === 13) cell.z = '#,##0" ₫"';
            cell.s = {{
              fill: {{ fgColor: {{ rgb: isEven ? 'F8FAFC' : 'FFFFFF' }} }},
              font: {{ name: 'Tahoma', sz: 10, bold: false, color: {{ rgb: '1E293B' }} }},
              alignment: {{ horizontal: c === 11 ? 'left' : 'right', vertical: 'center' }},
              border: thinGray
            }};
          }} else if (r === pivTotRow && c >= 11 && c <= 13) {{
            if (c === 12) cell.z = '#,##0';
            if (c === 13) cell.z = '#,##0" ₫"';
            cell.s = {{
              fill: {{ fgColor: {{ rgb: 'DBEAFE' }} }},
              font: {{ name: 'Tahoma', sz: 10, bold: true, color: {{ rgb: '000000' }} }},
              alignment: {{ horizontal: c === 11 ? 'left' : 'right', vertical: 'center' }},
              border: pivTotBdr
            }};
          }}
        }}
      }}
      return ws;
    }}

    function buildMentorTimesheet6ColSheet(monthLabel, rows) {{
      const ncols = 9;
      const thinBlack = {{
        top: {{ style: 'thin', color: {{ rgb: '000000' }} }},
        bottom: {{ style: 'thin', color: {{ rgb: '000000' }} }},
        left: {{ style: 'thin', color: {{ rgb: '000000' }} }},
        right: {{ style: 'thin', color: {{ rgb: '000000' }} }}
      }};
      const thinGray = {{
        top: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }},
        bottom: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }},
        left: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }},
        right: {{ style: 'thin', color: {{ rgb: 'D1D5DB' }} }}
      }};
      const aggMap = {{}};
      rows.forEach(r => {{ aggMap[r.mentor] = (aggMap[r.mentor] || 0) + r.sessions; }});
      const pivMentors = Object.keys(aggMap).sort((a, b) => aggMap[b] - aggMap[a] || a.localeCompare(b));
      const maxRow = Math.max(4 + rows.length + 1, 4 + pivMentors.length + 2);
      const aoa = [];
      const rowHeights = [];
      for (let r = 0; r < maxRow; r++) {{
        aoa.push(new Array(ncols).fill(''));
        rowHeights.push({{ hpt: r < 2 ? 20 : (r === 2 ? 30 : 24) }});
      }}
      aoa[0][0] = `CHI PHÍ GIẢNG DẠY HỆ NGẮN HẠN\\n(${{monthLabel}})`;
      ['STT', 'Giảng viên/Trợ giảng', 'Số\\nbuổi', 'Diễn giải', 'Chi Nhánh', 'Ghi chú'].forEach((h, i) => {{ aoa[2][i] = h; }});
      let totSess = 0;
      rows.forEach((r, idx) => {{
        const rr = 3 + idx;
        totSess += r.sessions;
        aoa[rr][0] = idx + 1;
        aoa[rr][1] = r.mentor;
        aoa[rr][2] = r.sessions;
        aoa[rr][3] = r.description;
        aoa[rr][4] = r.branch;
        aoa[rr][5] = r.note || '';
      }});
      const leftTotRow = 3 + rows.length;
      aoa[leftTotRow][1] = 'Tổng';
      aoa[leftTotRow][2] = totSess;
      aoa[3][7] = 'Giảng viên/Trợ\\ngiảng';
      aoa[3][8] = 'Tổng:Số buổi';
      pivMentors.forEach((mName, idx) => {{
        aoa[4 + idx][7] = mName;
        aoa[4 + idx][8] = aggMap[mName];
      }});
      const pivTotRow = 4 + pivMentors.length;
      aoa[pivTotRow][7] = 'Tổng';
      aoa[pivTotRow][8] = totSess;

      const ws = XLSX.utils.aoa_to_sheet(aoa);
      ws['!merges'] = [
        {{ s: {{ r: 0, c: 0 }}, e: {{ r: 1, c: 4 }} }},
        {{ s: {{ r: 0, c: 5 }}, e: {{ r: 1, c: 5 }} }}
      ];
      ws['!cols'] = [{{ wch: 6 }}, {{ wch: 26 }}, {{ wch: 9 }}, {{ wch: 34 }}, {{ wch: 13 }}, {{ wch: 34 }}, {{ wch: 5 }}, {{ wch: 26 }}, {{ wch: 15 }}];
      ws['!rows'] = rowHeights;
      for (let r = 0; r < maxRow; r++) {{
        for (let c = 0; c < ncols; c++) {{
          const addr = XLSX.utils.encode_cell({{ r, c }});
          if (!ws[addr]) continue;
          const cell = ws[addr];
          if (r <= 1 && c <= 5) {{
            cell.s = {{ font: {{ name: 'Tahoma', sz: 11, bold: true }}, alignment: {{ horizontal: 'center', vertical: 'center', wrapText: true }}, border: thinBlack }};
          }} else if (r === 2 && c <= 5) {{
            cell.s = {{ fill: {{ fgColor: {{ rgb: 'FFFFFF' }} }}, font: {{ name: 'Tahoma', sz: 10, bold: true }}, alignment: {{ horizontal: c === 1 ? 'left' : 'center', vertical: 'center', wrapText: true }}, border: thinBlack }};
          }} else if (r >= 3 && r < 3 + rows.length && c <= 5) {{
            cell.s = {{ fill: {{ fgColor: {{ rgb: 'FFFFFF' }} }}, font: {{ name: 'Tahoma', sz: 10 }}, alignment: {{ horizontal: (c === 1 || c === 3 || c === 5) ? 'left' : 'center', vertical: 'center', wrapText: true }}, border: thinBlack }};
          }} else if (r === leftTotRow && c <= 5) {{
            cell.s = {{ fill: {{ fgColor: {{ rgb: c === 2 ? 'FFFF00' : 'FFFFFF' }} }}, font: {{ name: 'Tahoma', sz: 10, bold: true }}, alignment: {{ horizontal: c === 1 ? 'right' : 'center', vertical: 'center' }}, border: thinBlack }};
          }} else if (r === 3 && (c === 7 || c === 8)) {{
            cell.s = {{ fill: {{ fgColor: {{ rgb: c === 8 ? '1D4ED8' : 'F1F5F9' }} }}, font: {{ name: 'Tahoma', sz: 10, bold: true, color: {{ rgb: c === 8 ? 'FFFFFF' : '000000' }} }}, alignment: {{ horizontal: 'left', vertical: 'center', wrapText: true }}, border: thinGray }};
          }} else if (r >= 4 && r < 4 + pivMentors.length && (c === 7 || c === 8)) {{
            const isEven = (r - 4) % 2 === 1;
            cell.s = {{ fill: {{ fgColor: {{ rgb: isEven ? 'F8FAFC' : 'FFFFFF' }} }}, font: {{ name: 'Tahoma', sz: 10 }}, alignment: {{ horizontal: c === 7 ? 'left' : 'right', vertical: 'center' }}, border: thinGray }};
          }} else if (r === pivTotRow && (c === 7 || c === 8)) {{
            cell.s = {{ fill: {{ fgColor: {{ rgb: 'DBEAFE' }} }}, font: {{ name: 'Tahoma', sz: 10, bold: true }}, alignment: {{ horizontal: c === 7 ? 'left' : 'right', vertical: 'center' }}, border: thinGray }};
          }}
        }}
      }}
      return ws;
    }}

    function exportReport4Timesheet6Col() {{
      const wb = XLSX.utils.book_new();
      const monthLabel = currentPeriodKey === 'oct_2026' ? 'Tháng 10/2026' : 'Tháng 11/2026 & Học lại bổ sung';
      const rowsCurr = buildCostRowsFromPeriod(R4_DATA.periods[currentPeriodKey], false);
      XLSX.utils.book_append_sheet(wb, buildMentorTimesheet6ColSheet(monthLabel, rowsCurr), '01_Bang_Cong_6Cot_Chuan');
      if (R4_DATA.periods.nov_2026_shortterm_only) {{
        const rowsShort = buildCostRowsFromPeriod(R4_DATA.periods.nov_2026_shortterm_only, false);
        XLSX.utils.book_append_sheet(wb, buildMentorTimesheet6ColSheet('Tháng 11/2026 — Riêng Ngắn Hạn', rowsShort), '02_Rieng_Ngan_Han_T11');
      }}
      XLSX.writeFile(wb, 'Bang_Cong_Giang_Day_He_Ngan_Han_Va_Hoc_Lai_T11_2026.xlsx');
    }}

    function exportReport4Excel(externalOnly) {{
      if (typeof externalOnly === 'undefined') {{
        exportReport4Timesheet6Col();
        return;
      }}
      const pdata = R4_DATA.periods[currentPeriodKey];
      const monthLabel = currentPeriodKey === 'oct_2026' ? 'Tháng 10/2026' : 'Tháng 11/2026 & Học lại bổ sung';
      const wb = XLSX.utils.book_new();

      if (externalOnly) {{
        const extRows = buildCostRowsFromPeriod(pdata, true);
        XLSX.utils.book_append_sheet(
          wb,
          buildMentorCostFormSheet(monthLabel, extRows, ' — MENTOR NGOÀI'),
          '1_Chi_Phi_Mentor_Ngoai'
        );
        const allRows = buildCostRowsFromPeriod(pdata, false);
        XLSX.utils.book_append_sheet(
          wb,
          buildMentorCostFormSheet(monthLabel, allRows, ''),
          '2_Chi_Phi_Toan_Bo'
        );
      }} else {{
        const allRows = buildCostRowsFromPeriod(pdata, false);
        XLSX.utils.book_append_sheet(
          wb,
          buildMentorCostFormSheet(monthLabel, allRows, ''),
          '1_Chi_Phi_Toan_Bo_Form_Chuan'
        );
        const extRows = buildCostRowsFromPeriod(pdata, true);
        XLSX.utils.book_append_sheet(
          wb,
          buildMentorCostFormSheet(monthLabel, extRows, ' — MENTOR NGOÀI'),
          '2_Chi_Phi_Mentor_Ngoai'
        );
      }}

      const fLabel = currentPeriodKey === 'nov_2026' ? 'Thang_11_2026' : 'Thang_10_2026';
      const prefix = externalOnly ? 'Chi_Phi_Mentor_Ngoai_He_Ngan_Han_' : 'Chi_Phi_Giang_Day_He_Ngan_Han_';
      XLSX.writeFile(wb, `${{prefix}}${{fLabel}}_Form_Chuan.xlsx`);
    }}

    populateMentorDropdown();
    applyR4Filters();
  </script>
</body>
</html>"""
    out_path.write_text(content, encoding="utf-8")
    return out_path


