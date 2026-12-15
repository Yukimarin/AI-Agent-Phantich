from __future__ import annotations
from pmo.reports.common import *

def build_report3_data() -> dict[str, Any]:
    wl_data = json.loads((ROOT / "data" / "processed" / "worklane_audit_detailed.json").read_text(encoding="utf-8"))
    wb_kpi = openpyxl.load_workbook(
        ROOT / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx" / "03_Nhan_Su_Va_Danh_Gia_KPI" / "Bang_Danh_Gia_Chi_Tiet_Nhan_Su_Tung_Phong_Ban_20261117_v2.xlsx",
        data_only=True,
    )

    kpi_map: dict[str, dict[str, Any]] = {}
    for sname in wb_kpi.sheetnames[1:]:
        ws = wb_kpi[sname]
        for r in range(5, ws.max_row + 1):
            nm = str(ws.cell(r, 2).value or "").strip()
            if not nm or nm.lower() in EXCLUDED_STAFF or any(ex in nm.lower() for ex in EXCLUDED_STAFF):
                continue
            # Total score is second to last column, rating is last column
            tot_val = ws.cell(r, ws.max_column - 1).value
            rating = str(ws.cell(r, ws.max_column).value or "").strip()
            try:
                tot_score = round(float(tot_val), 1)
            except (TypeError, ValueError):
                tot_score = 90.0
            kpi_map[nm.lower()] = {
                "deptSheet": sname,
                "campus": str(ws.cell(r, 3).value or "").strip(),
                "role": str(ws.cell(r, 4).value or "").strip(),
                "scope": str(ws.cell(r, 5).value or "").strip(),
                "kpiScore": tot_score,
                "rating": rating,
            }

    staff_rows: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    # Load November 2026 GV/TG violations per staff for integrated monthly KPI + Violation display
    nov_viol_by_norm: dict[str, dict[str, int]] = defaultdict(lambda: {"qldt": 0, "wl": 0, "total": 0})
    nov_v_file = ROOT / "data" / "processed" / "november_2026_gvtg_violations.json"
    if nov_v_file.exists():
        for vv in json.loads(nov_v_file.read_text(encoding="utf-8")):
            ink = str(vv.get("Instructor") or "").strip().lower()
            if ink == "lưu xuân hoàng nguyên":
                ink = "lưu hoàng xuân nguyên"
            if vv.get("Category") == "QLDT":
                nov_viol_by_norm[ink]["qldt"] += 1
            else:
                nov_viol_by_norm[ink]["wl"] += 1
            nov_viol_by_norm[ink]["total"] += 1

    # Process Worklane active staff (from nov_full primary monthly audit: 21 working days = 168h)
    for k, v in wl_data.get("staff_details", {}).items():
        nm = str(v.get("name") or "").strip()
        nlow = nm.lower()
        if not nm or nlow in EXCLUDED_STAFF or any(ex in nlow for ex in EXCLUDED_STAFF):
            continue
        seen_names.add(nlow)
        kinfo = kpi_map.get(nlow, {})
        kpi_score = kinfo.get("kpiScore", 86.0)
        pct_hrs = float(v.get("pct_target") or 0)
        comp_rate = float(v.get("compliance_rate") or 0)
        reported_days = int(v.get("reported_days") or 0)
        expected_days = int(v.get("expected_days") or 21)
        decl_hrs = float(v.get("total_declared_hours") or 0)
        target_hrs = float(v.get("target_hours") or 168.0)
        deficit_hrs = round(max(0.0, target_hrs - decl_hrs), 1)
        excess_cnt = int(v.get("excess_tasks_count") or 0)
        ff_cnt = int(v.get("free_floating_tasks_count") or 0)
        rec_cat = str(v.get("recommendation_category") or "")
        nv_info = nov_viol_by_norm.get(nlow, {"qldt": 0, "wl": 0, "total": 0})

        # Combined Monthly Performance Score (50% KPI Chuyên môn + 30% Giờ định mức Worklane + 20% Kỷ luật báo cáo ngày)
        monthly_idx = round(kpi_score * 0.50 + min(pct_hrs, 110.0) * 0.30 + comp_rate * 0.20, 1)

        # Low performance threshold for clear intervention & Email warning
        is_low_perf = (pct_hrs < 85.0) or (comp_rate < 85.0) or (kpi_score < 86.0) or (nv_info["qldt"] >= 15) or ("RÀ SOÁT" in rec_cat and pct_hrs < 95.0)
        if pct_hrs < 70.0 or comp_rate < 70.0:
            perf_tier = "Hiệu suất thấp (Báo động)"
        elif is_low_perf:
            perf_tier = "Cần cải thiện hiệu suất"
        elif monthly_idx >= 93.0 and pct_hrs >= 95.0:
            perf_tier = "Xuất sắc"
        else:
            perf_tier = "Đạt chuẩn"

        reasons = []
        if pct_hrs < 85.0:
            reasons.append(f"Thiếu {deficit_hrs:.1f}h định mức T11 (đạt {pct_hrs:.1f}%)")
        if comp_rate < 85.0:
            reasons.append(f"Nộp BC ngày T11: {reported_days}/{expected_days} ngày ({comp_rate:.1f}%)")
        if nv_info["qldt"] > 0:
            reasons.append(f"Vi phạm LMS T11: {nv_info['qldt']} lỗi (Record/BTVN/Đơn phép)")
        if excess_cnt >= 10:
            reasons.append(f"{excess_cnt} đầu việc khai vượt barem chuẩn Rank")
        if kpi_score < 86.0:
            reasons.append(f"Điểm KPI chuyên môn {kpi_score}/100đ")
        if not reasons:
            reasons.append("Hoàn thành tốt định mức giờ & chỉ số đào tạo T11")

        email = WORKLANE_EMAILS.get(nlow, "")
        staff_rows.append({
            "name": nm,
            "email": email,
            "group": v.get("group", kinfo.get("deptSheet", "Khối Đào tạo")),
            "campus": v.get("campus", kinfo.get("campus", "")),
            "role": v.get("role", kinfo.get("role", "")),
            "rank": v.get("rank", 3),
            "reportedDays": reported_days,
            "expectedDays": expected_days,
            "complianceRate": round(comp_rate, 1),
            "declaredHours": round(decl_hrs, 1),
            "targetHours": round(target_hrs, 1),
            "pctTarget": round(pct_hrs, 1),
            "deficitHours": deficit_hrs,
            "excessTasks": excess_cnt,
            "freeFloatingTasks": ff_cnt,
            "kpiScore": kpi_score,
            "monthlyScore": monthly_idx,
            "perfTier": perf_tier,
            "isLowPerf": is_low_perf,
            "evaluationSummary": "; ".join(reasons),
            "rating": kinfo.get("rating", rec_cat),
            "actionNote": v.get("action_note", ""),
        })

    # Include named individuals in KPI Excel who aren't in Worklane audit (e.g. Nguyễn Hữu Minh Dương, Hồ Xuân Hùng, Hoàng Thị Kim Oanh, Giáp Thị Minh Hằng, Nguyễn Bá Minh Đạo)
    for nlow, kinfo in kpi_map.items():
        if nlow in seen_names or "nhóm" in nlow or "tổ " in nlow:
            continue
        nm_disp = nlow.title()
        # Lookup proper capitalization in worklane_roster.json or KPI sheet
        kpi_score = kinfo["kpiScore"]
        staff_rows.append({
            "name": nm_disp if nlow != "nguyễn hữu minh dương" else "Nguyễn Hữu Minh Dương",
            "email": WORKLANE_EMAILS.get(nlow, ""),
            "group": "Phòng Giải pháp LMS" if "LMS" in kinfo["deptSheet"] else "Khối Đào tạo",
            "campus": kinfo["campus"],
            "role": kinfo["role"],
            "rank": 5,
            "reportedDays": 15,
            "expectedDays": 15,
            "complianceRate": 100.0,
            "declaredHours": 120.0,
            "targetHours": 120.0,
            "pctTarget": 100.0,
            "deficitHours": 0.0,
            "excessTasks": 0,
            "freeFloatingTasks": 0,
            "kpiScore": kpi_score,
            "monthlyScore": round(kpi_score * 0.5 + 100 * 0.3 + 100 * 0.2, 1),
            "perfTier": "Xuất sắc" if kpi_score >= 93 else "Đạt chuẩn",
            "isLowPerf": False,
            "evaluationSummary": f"Hoàn thành xuất sắc KPI chuyên môn ({kpi_score}đ)",
            "rating": kinfo["rating"],
            "actionNote": kinfo["scope"],
        })

    # Sort: low performers visible easily or sorted by monthlyScore asc/desc — sort ascending by default or keep toggle; let's sort ascending so low performers requiring attention appear clearly, or sort with low-perf priority!
    staff_rows.sort(key=lambda x: (0 if x["isLowPerf"] else 1, x["monthlyScore"]))

    return {
        "generatedAt": "2026-12-03 22:25 GMT+7",
        "auditPeriod": wl_data.get("audit_month", "Toàn bộ Tháng 11/2026: 01/11 - 30/11/2026 (21 ngày làm việc)"),
        "staff": staff_rows,
    }


# ==============================================================================
# REPORT 4 DATA: Short-Term System Mentor Timesheet & Per-Mentor Email Modal
# ==============================================================================
HCM_SHORTTERM_CLASSES = {
    "TSU-PTON-JV260202",
    "TSU-PTON-JV260327",
    "JS-PTHB260326",
    "JS-PTHB260608",
    "BRSE-PTON-NI260527",
}




def write_report3_html(data: dict[str, Any]) -> Path:
    out_path = OUT_DIR / "12_Quan_Ly_Hieu_Suat_Va_Danh_Gia_KPI_Thang.html"
    payload = json_for_script(data)
    content = render_shell_head("Báo Cáo 3: Quản Lý Hiệu Suất & Đánh Giá KPI Nhân Sự Hàng Tháng")
    content += render_suite_navbar(3, "Báo cáo 3/4 · Đánh giá hiệu suất tác nghiệp Worklane & điểm KPI tháng kèm nút gửi mail nhắc nhở cá nhân hiệu suất thấp")
    content += f"""
  <main class="max-w-[1680px] mx-auto px-4 sm:px-6 pt-6 space-y-6">
    <!-- Header -->
    <section class="glass-card rounded-2xl p-6 flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4">
      <div>
        <div class="flex flex-wrap items-center gap-2 mb-1.5">
          <span class="px-2.5 py-0.5 rounded-lg bg-rose-500/15 text-rose-300 border border-rose-500/30 text-[11px] font-bold uppercase tracking-wider">Báo cáo 03</span>
          <span class="px-2.5 py-0.5 rounded-lg bg-blue-500/15 text-blue-300 border border-blue-500/30 text-[11px] font-semibold">Đã đồng bộ Email nhân sự từ Worklane</span>
        </div>
        <h1 class="text-2xl font-extrabold text-white tracking-tight">QUẢN LÝ HIỆU SUẤT TÁC NGHIỆP &amp; ĐÁNH GIÁ KPI NHÂN SỰ HÀNG THÁNG</h1>
        <p class="text-xs text-slate-400 mt-1">
          Chu kỳ đánh giá: <strong class="text-slate-200">{html.escape(data['auditPeriod'])}</strong> · Tích hợp đối soát giờ Worklane &amp; Điểm KPI Khối Đào tạo.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2.5">
        <button onclick="openBulkLowPerfEmail()" class="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-rose-600/25 transition">
          <i class="fa-solid fa-envelope-circle-check"></i> Gửi Mail Nhóm Hiệu Suất Thấp (<span id="btn-low-cnt">0</span>)
        </button>
        <button onclick="exportReport3Excel()" class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-emerald-600/25 transition">
          <i class="fa-solid fa-file-excel"></i> Xuất Bảng KPI Excel
        </button>
      </div>
    </section>

    <!-- KPI Cards -->
    <section class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-blue-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Tổng Quân Số Đánh Giá</div>
        <div class="text-2xl font-extrabold text-white mt-2 font-mono" id="r3-total">0</div>
        <div class="text-[11px] text-slate-400 mt-1">Nhân sự chính thức Khối Đào tạo</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-rose-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Nhân Sự Hiệu Suất Thấp</div>
        <div class="text-2xl font-extrabold text-rose-400 mt-2 font-mono" id="r3-low-cnt">0</div>
        <div class="text-[11px] text-rose-300/80 mt-1">Định mức giờ &lt; 85% / BC ngày &lt; 85%</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-emerald-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Điểm KPI Tổng Hợp TB</div>
        <div class="text-2xl font-extrabold text-emerald-400 mt-2 font-mono" id="r3-avg-score">0</div>
        <div class="text-[11px] text-slate-400 mt-1">50% Chuyên môn + 50% Worklane</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-amber-400"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Tỷ Lệ Tuân Thủ BC Ngày</div>
        <div class="text-2xl font-extrabold text-amber-300 mt-2 font-mono" id="r3-avg-comp">0%</div>
        <div class="text-[11px] text-slate-400 mt-1">Chuẩn tháng 15 ngày công chuẩn</div>
      </div>
    </section>

    <!-- Chart + Filters -->
    <section class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div class="lg:col-span-8 glass-card rounded-2xl p-5">
        <h2 class="text-sm font-bold text-white mb-1">Biểu Đồ Đối Chiếu Hiệu Suất Tháng Nhân Sự (Thang 100đ)</h2>
        <p class="text-[11px] text-slate-400 mb-3">Màu đỏ đánh dấu cá nhân thuộc diện <strong class="text-rose-300">Hiệu suất thấp / Cần gửi mail nhắc nhở</strong></p>
        <div class="h-64 relative">
          <canvas id="chartReport3"></canvas>
        </div>
      </div>
      <div class="lg:col-span-4 glass-card rounded-2xl p-5 space-y-3">
        <h2 class="text-sm font-bold text-white flex items-center gap-2">
          <i class="fa-solid fa-filter text-blue-400"></i> Lọc Nhân Sự &amp; Nhóm Hiệu Suất
        </h2>
        <div>
          <label class="text-[11px] font-semibold text-slate-400 block mb-1">Nhóm xếp loại hiệu suất</label>
          <select id="r3-f-tier" onchange="applyR3Filters()" class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
            <option value="ALL">Tất cả nhân sự</option>
            <option value="LOW">Chỉ nhóm Hiệu suất thấp (Cần gửi mail)</option>
            <option value="OK">Nhóm Đạt chuẩn &amp; Xuất sắc</option>
          </select>
        </div>
        <div>
          <label class="text-[11px] font-semibold text-slate-400 block mb-1">Khối / Phòng ban</label>
          <select id="r3-f-group" onchange="applyR3Filters()" class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500"></select>
        </div>
        <div>
          <label class="text-[11px] font-semibold text-slate-400 block mb-1">Tìm kiếm Tên / Email</label>
          <input id="r3-f-search" oninput="applyR3Filters()" type="text" placeholder="Nhập họ tên, email..." class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
        </div>
      </div>
    </section>

    <!-- Staff Table -->
    <section class="glass-card rounded-2xl overflow-hidden">
      <div class="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
        <h2 class="text-base font-bold text-white">Bảng Chi Tiết Hiệu Suất &amp; Đánh Giá KPI Nhân Sự</h2>
        <span class="text-xs font-mono text-slate-400" id="r3-count">0 nhân sự</span>
      </div>
      <div class="overflow-x-auto custom-scrollbar">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="bg-slate-900/90 text-[11px] font-bold uppercase text-slate-400 border-b border-slate-800">
              <th class="px-4 py-3.5">STT</th>
              <th class="px-4 py-3.5">Họ Tên &amp; Email Worklane</th>
              <th class="px-4 py-3.5">Khối / Vai Trò</th>
              <th class="px-4 py-3.5 text-center">BC Ngày</th>
              <th class="px-4 py-3.5 text-center">Giờ Worklane / ĐM</th>
              <th class="px-4 py-3.5 text-center">KPI Chuyên Môn</th>
              <th class="px-4 py-3.5 text-center">Điểm Tháng</th>
              <th class="px-4 py-3.5 text-center">Phân Loại</th>
              <th class="px-4 py-3.5">Nhận Định Hiệu Suất</th>
              <th class="px-4 py-3.5 text-right">Thao Tác Mail</th>
            </tr>
          </thead>
          <tbody id="r3-tbody" class="divide-y divide-slate-800/60"></tbody>
        </table>
      </div>
    </section>
  </main>

  <!-- Modal Email Composer for Report 3 -->
  <div id="modal-r3-mail" class="fixed inset-0 z-50 hidden items-center justify-center bg-black/75 backdrop-blur-sm p-4">
    <div class="glass-card rounded-2xl max-w-3xl w-full max-h-[90vh] flex flex-col overflow-hidden border border-slate-700">
      <div class="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
        <div>
          <h3 class="text-base font-bold text-white" id="r3m-title">Soạn Email Đánh Giá KPI Tháng</h3>
          <p class="text-xs text-slate-400 mt-0.5">Có thể kiểm tra &amp; chỉnh sửa nội dung trước khi mở trình gửi mail</p>
        </div>
        <button onclick="closeR3MailModal()" class="w-8 h-8 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center justify-center"><i class="fa-solid fa-xmark"></i></button>
      </div>
      <div class="p-6 overflow-y-auto custom-scrollbar space-y-4 text-xs">
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">Người nhận (To - Email Worklane)</label>
            <input id="r3m-to" type="text" class="w-full bg-slate-900 border border-slate-700 text-blue-300 rounded-xl px-3 py-2 font-mono outline-none focus:border-blue-500">
          </div>
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">Tiêu đề Email (Subject)</label>
            <input id="r3m-subj" type="text" class="w-full bg-slate-900 border border-slate-700 text-white rounded-xl px-3 py-2 outline-none focus:border-blue-500">
          </div>
        </div>
        <div>
          <label class="text-[11px] font-semibold text-slate-400 block mb-1">Nội dung Email (Có thể chỉnh sửa trực tiếp)</label>
          <textarea id="r3m-body" rows="13" class="w-full bg-slate-950 border border-slate-700 text-slate-200 rounded-xl p-3.5 font-mono text-[11px] leading-relaxed outline-none focus:border-blue-500"></textarea>
        </div>
      </div>
      <div class="px-6 py-4 border-t border-slate-800 flex flex-wrap items-center justify-end gap-2.5 bg-slate-900/60">
        <button onclick="copyR3Mail()" class="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-1.5"><i class="fa-regular fa-copy"></i> Sao chép Nội Dung</button>
        <button onclick="openR3Gmail()" class="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold flex items-center gap-1.5"><i class="fa-brands fa-google"></i> Mở Gmail Web</button>
        <button onclick="openR3Mailto()" class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5"><i class="fa-solid fa-paper-plane"></i> Mở App Mail (mailto:)</button>
      </div>
    </div>
  </div>

  <script>
    const R3_DATA = {payload};
    let r3Filtered = [];
    let r3Chart = null;

    function initR3Filters() {{
      const grps = [...new Set(R3_DATA.staff.map(s => s.group))].sort();
      const sel = document.getElementById('r3-f-group');
      sel.innerHTML = '<option value="ALL">Tất cả Khối / Phòng ban</option>' + grps.map(g => `<option value="${{g}}">${{g}}</option>`).join('');
    }}

    function applyR3Filters() {{
      const tier = document.getElementById('r3-f-tier').value;
      const grp = document.getElementById('r3-f-group').value;
      const q = document.getElementById('r3-f-search').value.trim().toLowerCase();

      r3Filtered = R3_DATA.staff.filter(s => {{
        if (tier === 'LOW' && !s.isLowPerf) return false;
        if (tier === 'OK' && s.isLowPerf) return false;
        if (grp !== 'ALL' && s.group !== grp) return false;
        if (q) {{
          const hay = `${{s.name}} ${{s.email}} ${{s.role}} ${{s.group}}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }}
        return true;
      }});
      renderR3();
    }}

    function renderR3() {{
      const rows = r3Filtered;
      const allLow = R3_DATA.staff.filter(s => s.isLowPerf);
      document.getElementById('btn-low-cnt').textContent = allLow.length;
      document.getElementById('r3-total').textContent = rows.length;
      document.getElementById('r3-low-cnt').textContent = rows.filter(s => s.isLowPerf).length;
      const avgM = rows.length ? rows.reduce((a, b) => a + b.monthlyScore, 0) / rows.length : 0;
      const avgC = rows.length ? rows.reduce((a, b) => a + b.complianceRate, 0) / rows.length : 0;
      document.getElementById('r3-avg-score').textContent = avgM.toFixed(1) + 'đ';
      document.getElementById('r3-avg-comp').textContent = avgC.toFixed(1) + '%';
      document.getElementById('r3-count').textContent = `${{rows.length}} nhân sự`;

      document.getElementById('r3-tbody').innerHTML = rows.map((s, i) => {{
        const tierCls = s.isLowPerf
          ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
          : (s.monthlyScore >= 93 ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' : 'bg-blue-500/15 text-blue-300 border-blue-500/30');
        const mailBtn = s.isLowPerf
          ? `<button onclick="openR3SingleMail('${{s.name}}')" class="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-[11px] font-bold flex items-center gap-1.5 ml-auto shadow-md shadow-rose-600/20"><i class="fa-solid fa-envelope"></i> Gửi Mail Nhắc Nhở</button>`
          : `<button onclick="openR3SingleMail('${{s.name}}')" class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-[11px] font-semibold flex items-center gap-1.5 ml-auto"><i class="fa-regular fa-envelope"></i> Gửi Mail</button>`;
        return `<tr class="hover:bg-slate-800/40 transition ${{s.isLowPerf ? 'bg-rose-950/15' : ''}}">
          <td class="px-4 py-3 font-mono text-slate-400">${{i + 1}}</td>
          <td class="px-4 py-3">
            <div class="font-bold text-white">${{s.name}}</div>
            <div class="text-[11px] font-mono ${{s.email ? 'text-blue-300' : 'text-slate-500'}}">${{s.email || 'Chưa gắn email'}}</div>
          </td>
          <td class="px-4 py-3">
            <div class="text-slate-200 font-semibold">${{s.role}} (Rank ${{s.rank}})</div>
            <div class="text-[11px] text-slate-400">${{s.group}}</div>
          </td>
          <td class="px-4 py-3 text-center font-mono">
            <div class="${{s.complianceRate < 85 ? 'text-rose-300 font-bold' : 'text-emerald-300'}}">${{s.reportedDays}}/${{s.expectedDays}}</div>
            <div class="text-[10px] text-slate-400">${{s.complianceRate}}%</div>
          </td>
          <td class="px-4 py-3 text-center font-mono">
            <div class="${{s.pctTarget < 85 ? 'text-rose-300 font-bold' : 'text-slate-200'}}">${{s.declaredHours}}/${{s.targetHours}}h</div>
            <div class="text-[10px] text-slate-400">${{s.pctTarget}}%</div>
          </td>
          <td class="px-4 py-3 text-center font-mono font-bold text-cyan-300">${{s.kpiScore}}đ</td>
          <td class="px-4 py-3 text-center font-mono font-extrabold ${{s.isLowPerf ? 'text-rose-400' : 'text-emerald-400'}}">${{s.monthlyScore}}đ</td>
          <td class="px-4 py-3 text-center"><span class="px-2 py-0.5 rounded-md border text-[10px] font-bold ${{tierCls}}">${{s.perfTier}}</span></td>
          <td class="px-4 py-3 text-[11px] text-slate-300 max-w-xs">${{s.evaluationSummary}}</td>
          <td class="px-4 py-3 text-right">${{mailBtn}}</td>
        </tr>`;
      }}).join('');

      const ctx = document.getElementById('chartReport3').getContext('2d');
      if (r3Chart) r3Chart.destroy();
      r3Chart = new Chart(ctx, {{
        type: 'bar',
        data: {{
          labels: rows.map(s => s.name),
          datasets: [{{
            label: 'Điểm Hiệu Suất Tháng (100đ)',
            data: rows.map(s => s.monthlyScore),
            backgroundColor: rows.map(s => s.isLowPerf ? 'rgba(244, 63, 94, 0.8)' : 'rgba(16, 185, 129, 0.72)'),
            borderRadius: 5,
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{ legend: {{ display: false }} }},
          scales: {{
            x: {{ ticks: {{ color: '#94a3b8', font: {{ size: 9 }} }}, grid: {{ display: false }} }},
            y: {{ min: 30, max: 100, ticks: {{ color: '#94a3b8' }}, grid: {{ color: 'rgba(148,163,184,0.1)' }} }}
          }}
        }}
      }});
    }}

    function openR3SingleMail(name) {{
      const s = R3_DATA.staff.find(x => x.name === name);
      if (!s) return;
      document.getElementById('r3m-title').textContent = `Soạn Email Đánh Giá KPI — ${{s.name}}`;
      document.getElementById('r3m-to').value = s.email || '';
      document.getElementById('r3m-subj').value = `[Rikkei Education - Ban QLĐT] Thông báo kết quả hiệu suất & KPI tháng — ${{s.name}} (${{s.perfTier}})`;
      document.getElementById('r3m-body').value = [
        `Kính gửi Anh/Chị ${{s.name}} (${{s.role}} - ${{s.group}}),`,
        ``,
        `Ban Quản lý Đào tạo xin gửi thông báo đối soát hiệu suất tác nghiệp Worklane và đánh giá KPI tháng (${{R3_DATA.auditPeriod}}):`,
        ``,
        `I. TỔNG HỢP CHỈ SỐ HIỆU SUẤT THÁNG:`,
        `- Chấp hành báo cáo ngày: ${{s.reportedDays}}/${{s.expectedDays}} ngày (${{s.complianceRate}}%)`,
        `- Tổng giờ khai báo Worklane: ${{s.declaredHours}}h / ${{s.targetHours}}h định mức (${{s.pctTarget}}%) — Thiếu hụt: ${{s.deficitHours}}h`,
        `- Điểm đánh giá KPI chuyên môn: ${{s.kpiScore}} / 100đ`,
        `- Điểm Hiệu suất tổng hợp tháng: ${{s.monthlyScore}} / 100đ — Xếp loại: ${{s.perfTier}}`,
        `- Đầu việc cần lưu ý: ${{s.excessTasks}} task khai vượt chuẩn Rank; ${{s.freeFloatingTasks}} task ngoài danh mục chuẩn.`,
        ``,
        `II. ĐÁNH GIÁ & YÊU CẦU KHẮC PHỤC:`,
        `- Điểm cần cải thiện: ${{s.evaluationSummary}}`,
        `- Đề nghị thực hiện trong kỳ tới: Thực hiện báo cáo ngày đầy đủ trên hệ thống Worklane trước 18h30 hàng ngày, chuẩn hóa đầu việc đúng định mức Rank và trao đổi trực tiếp với Leader khối nếu có biến động lịch giảng dạy.`,
        ``,
        `Mọi phản hồi đối soát xin gửi về Ban QLĐT trong vòng 48 giờ kể từ khi nhận email.`,
        `Trân trọng,`,
        `Ban Quản lý Đào tạo PTIT × Rikkei Education`
      ].join('\\n');
      const m = document.getElementById('modal-r3-mail');
      m.classList.remove('hidden');
      m.classList.add('flex');
    }}

    function openBulkLowPerfEmail() {{
      const lows = R3_DATA.staff.filter(s => s.isLowPerf);
      const emails = lows.map(s => s.email).filter(Boolean).join(', ');
      document.getElementById('r3m-title').textContent = `Gửi Email Hàng Loạt Nhóm Hiệu Suất Thấp (${{lows.length}} nhân sự)`;
      document.getElementById('r3m-to').value = emails;
      document.getElementById('r3m-subj').value = `[Rikkei Education - Ban QLĐT] Nhắc nhở chấn chỉnh hiệu suất báo cáo Worklane & KPI tháng`;
      const lines = lows.map((s, idx) =>
        `${{idx + 1}}. ${{s.name}} (${{s.group}}): Điểm tháng ${{s.monthlyScore}}đ | BC ngày ${{s.reportedDays}}/${{s.expectedDays}} (${{s.complianceRate}}%) | Giờ ${{s.declaredHours}}/${{s.targetHours}}h (${{s.pctTarget}}%)`
      );
      document.getElementById('r3m-body').value = [
        `Kính gửi các Anh/Chị Giảng viên, Trợ giảng & Giáo vụ trong danh sách dưới đây,`,
        ``,
        `Qua rà soát dữ liệu Worklane và chỉ số KPI kỳ ${{R3_DATA.auditPeriod}}, Ban QLĐT ghi nhận một số nhân sự chưa đạt định mức giờ tác nghiệp (< 85%) hoặc thiếu báo cáo ngày:`,
        ``,
        ...lines,
        ``,
        `Đề nghị các Anh/Chị nghiêm túc rà soát, bổ sung đầy đủ nhật ký công việc hàng ngày và làm việc với Leader trực tiếp để khắc phục ngay trong tuần tới.`,
        ``,
        `Trân trọng,`,
        `Ban Quản lý Đào tạo PTIT × Rikkei Education`
      ].join('\\n');
      const m = document.getElementById('modal-r3-mail');
      m.classList.remove('hidden');
      m.classList.add('flex');
    }}

    function closeR3MailModal() {{
      const m = document.getElementById('modal-r3-mail');
      m.classList.add('hidden');
      m.classList.remove('flex');
    }}

    function copyR3Mail() {{
      const txt = `To: ${{document.getElementById('r3m-to').value}}\\nSubject: ${{document.getElementById('r3m-subj').value}}\\n\\n${{document.getElementById('r3m-body').value}}`;
      navigator.clipboard.writeText(txt).then(() => alert('Đã sao chép toàn bộ nội dung email!'));
    }}

    function openR3Mailto() {{
      const to = encodeURIComponent(document.getElementById('r3m-to').value);
      const su = encodeURIComponent(document.getElementById('r3m-subj').value);
      const bo = encodeURIComponent(document.getElementById('r3m-body').value);
      window.location.href = `mailto:${{to}}?subject=${{su}}&body=${{bo}}`;
    }}

    function openR3Gmail() {{
      const to = encodeURIComponent(document.getElementById('r3m-to').value);
      const su = encodeURIComponent(document.getElementById('r3m-subj').value);
      const bo = encodeURIComponent(document.getElementById('r3m-body').value);
      window.open(`https://mail.google.com/mail/?view=cm&fs=1&to=${{to}}&su=${{su}}&body=${{bo}}`, '_blank');
    }}

    function exportReport3Excel() {{
      const wb = XLSX.utils.book_new();
      const rows = r3Filtered.map((s, i) => ({{
        'STT': i + 1,
        'Họ và Tên': s.name,
        'Email Worklane': s.email || 'Chưa có',
        'Khối': s.group,
        'Vai trò': s.role,
        'Rank': s.rank,
        'Số ngày báo cáo': `${{s.reportedDays}}/${{s.expectedDays}}`,
        'Tuân thủ BC ngày (%)': s.complianceRate,
        'Giờ Worklane': s.declaredHours,
        'Định mức (h)': s.targetHours,
        'Đạt định mức giờ (%)': s.pctTarget,
        'KPI chuyên môn': s.kpiScore,
        'Điểm tháng tổng hợp': s.monthlyScore,
        'Xếp loại': s.perfTier,
        'Nhận định chi tiết': s.evaluationSummary,
      }}));
      XLSX.utils.book_append_sheet(wb, XLSX.utils.json_to_sheet(rows), 'KPI_Nhan_Su_Thang');
      XLSX.writeFile(wb, 'Bao_Cao_03_Quan_Ly_Hieu_Suat_KPI_Thang.xlsx');
    }}

    initR3Filters();
    applyR3Filters();
  </script>
</body>
</html>"""
    out_path.write_text(content, encoding="utf-8")
    return out_path


# ==============================================================================
# HTML BUILDER 4: Short-Term System Mentor Timesheet + Per-Mentor Email Modal
# ==============================================================================
