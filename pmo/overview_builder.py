"""BÁO CÁO TOÀN CẢNH CHẤT LƯỢNG ĐÀO TẠO — RIKKEI EDUCATION (TRANG TỔNG QUAN).

Nguồn chuẩn đối soát:
- Quy mô & Tình trạng Học vụ toàn trường: File gốc `data/inputs/Quan_ly_hoc_vien_Rikkei_Education.xlsx`
  (lọc chuẩn theo `Tình trạng nhập học = Đã nhập học`, cache tại `data/processed/rikkei_master_roster.json`).
- Chỉ số chất lượng vận hành 2 hệ: Dữ liệu LMS kỳ hiện hành (Hệ Dài hạn PTIT & 26 lớp Hệ Ngắn hạn đang mở).

Cấu trúc 2 phần gọn gàng, trực diện cho Ban Giám đốc (tạm ẩn các báo cáo chi tiết từng hệ để mở rộng dần):
- Phần 1: Toàn cảnh Rikkei Education (Tổng số học viên đã nhập học, số lượng & tỷ lệ theo tình trạng học vụ).
- Phần 2: Toàn cảnh 2 Hệ Đào tạo Chính — Hệ Dài hạn PTIT & Hệ Ngắn hạn (các nhóm chương trình đang triển khai).
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

from pmo.config import OUTPUT_DIR, ROOT
from pmo.ui_theme import FONT_LINK, RIKKEI_LOGO_SVG

HUB_OUT = OUTPUT_DIR / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "HTML_Dashboards" / "00_Cong_Bao_Cao_QLDT.html"
MASTER_XLSX = ROOT / "data" / "inputs" / "Quan_ly_hoc_vien_Rikkei_Education.xlsx"
MASTER_CACHE = ROOT / "data" / "processed" / "rikkei_master_roster.json"
LMS_CUTOFF = datetime(2024, 7, 1)

# 6 nhóm tình trạng học vụ chuẩn quản trị giáo dục (+ 1 nhóm chưa cập nhật)
GROUP_META = [
    ("DANG_HOC", "Đang theo học & Thực tập", "#15803D", "#DCFCE7", "#86EFAC"),
    ("TOT_NGHIEP", "Đã tốt nghiệp / Hoàn thành", "#0369A1", "#E0F2FE", "#BAE6FD"),
    ("CHUA_DU_DK", "Chưa đủ ĐK tốt nghiệp / Chuyển khóa sau", "#B45309", "#FEF3C7", "#FDE68A"),
    ("BO_HOC", "Thôi học / Bỏ thực tập", "#BC2228", "#FEE2E2", "#FECACA"),
    ("BAO_LUU", "Bảo lưu / Nghỉ có thời hạn", "#7C3AED", "#EDE9FE", "#DDD6FE"),
    ("DINH_CHI", "Đình chỉ học tập", "#475569", "#F1F5F9", "#CBD5E1"),
    ("CHUA_CAP_NHAT", "Chưa cập nhật trạng thái", "#64748B", "#F8FAFC", "#E2E8F0"),
]


def _map_status_group(raw_status: str) -> str:
    s = raw_status.strip()
    if not s:
        return "CHUA_CAP_NHAT"
    sl = s.lower()
    if sl in (
        "đang theo học",
        "bảo lưu quay lại học",
        "chuyển lớp",
        "học lại mất phí",
        "học lại không mất phí",
        "đang thực tập",
        "chuyển hệ",
        "chuyển ngành",
    ):
        return "DANG_HOC"
    if sl in ("đã tốt nghiệp", "tốt nghiệp sớm", "đã hoàn thành md đăng ký"):
        return "TOT_NGHIEP"
    if sl in ("chưa đủ điều kiện tốt nghiệp", "không đủ điều kiện tốt nghiệp", "chuyển học lại khóa sau"):
        return "CHUA_DU_DK"
    if sl in ("bỏ học", "bỏ thực tập"):
        return "BO_HOC"
    if sl in ("bảo lưu", "nghỉ học có thời hạn"):
        return "BAO_LUU"
    if "đình chỉ" in sl:
        return "DINH_CHI"
    return "CHUA_CAP_NHAT"


def _classify_shortterm_family(loai: str) -> str:
    u = loai.upper()
    if any(k in u for k in ("DATA", "BA", "POWER BI", "PTDL", "BUSINESS INTELLIGENCE")):
        return "Dữ liệu & Phân tích Nghiệp vụ (Data · BI · BA)"
    if any(k in u for k in ("FULL TIME", "PART TIME", "JAVA", "FULLSTACK", "FRESHER")):
        return "Lập trình Ứng dụng (Full-Time · Part-Time · Java · JS)"
    if any(k in u for k in ("TSUBASA", "BRSE", "FUKUOKA", "DU HỌC", "TOKUTEI")):
        return "Chương trình Nhật Bản (Tsubasa · BrSE · Fukuoka)"
    if "EMBEDDED" in u:
        return "Hệ thống Nhúng (Embedded System)"
    if any(k in u for k in ("AI", "TESTER", "SECURITY")):
        return "Trí tuệ Nhân tạo, Kiểm thử & An toàn Thông tin"
    return "Ngoại ngữ & Liên kết Khác (XUEBA · IOC)"


def _norm_name(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or "").strip().lower()))


def _parse_dt(val: Any) -> datetime | None:
    if isinstance(val, datetime):
        return val
    s = str(val or "").strip()
    if not s:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:19], fmt)
        except Exception:
            pass
    m = re.search(r"(\d{1,2})/(\d{4})", s)
    if m:
        try:
            return datetime(int(m.group(2)), int(m.group(1)), 1)
        except Exception:
            pass
    return None


def _infer_ptit_cohort(get_col) -> str:
    for field in (
        "Khóa (Theo mã lớp học)",
        "Khóa (Theo MSSV)",
        "Mã lớp hiện tại",
        "Lớp học hiện tại",
        "Mã học viên/ sinh viên",
        "Văn bản 16",
        "Mã lớp ngoại ngữ hiện tại",
    ):
        val = get_col(field).upper()
        m = re.search(r"(?:KS|K|RK)(2[3-7])", val)
        if m:
            return f"K{m.group(1)}"
    return "Chưa rõ khóa"


def load_master_roster(force_rebuild: bool = False) -> dict[str, Any]:
    if (
        not force_rebuild
        and MASTER_CACHE.exists()
        and MASTER_XLSX.exists()
        and MASTER_CACHE.stat().st_mtime >= MASTER_XLSX.stat().st_mtime
    ):
        return json.loads(MASTER_CACHE.read_text(encoding="utf-8"))

    wb = openpyxl.load_workbook(MASTER_XLSX, read_only=True, data_only=True)
    ws = wb["Student"]
    ws.reset_dimensions()
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h is not None else "" for h in rows[0]]
    idx = {h: i for i, h in enumerate(headers)}
    data = [r for r in rows[1:] if any(x is not None and str(x).strip() != "" for x in r)]

    def _get(r, name: str) -> str:
        i = idx.get(name, -1)
        if i < 0 or i >= len(r) or r[i] is None:
            return ""
        return str(r[i]).strip()

    enrolled = [r for r in data if _get(r, "Tình trạng nhập học") == "Đã nhập học"]
    not_enrolled_cnt = sum(1 for r in data if _get(r, "Tình trạng nhập học") == "Chưa nhập học")

    # Kiểm tra trùng mã học viên
    code_cnt = Counter(_get(r, "Mã học viên/ sinh viên").upper() for r in enrolled if _get(r, "Mã học viên/ sinh viên"))
    dup_code_count = sum(1 for v in code_cnt.values() if v > 1)

    ptit_grp: Counter[str] = Counter()
    st_grp: Counter[str] = Counter()
    comb_grp: Counter[str] = Counter()

    ptit_raw: Counter[str] = Counter()
    st_raw: Counter[str] = Counter()
    comb_raw: Counter[str] = Counter()

    ptit_cohorts: dict[str, Counter[str]] = defaultdict(Counter)
    st_families: dict[str, Counter[str]] = defaultdict(Counter)
    st_programs_set: set[str] = set()

    # Phân tách theo mốc triển khai LMS: 01/07/2024
    era_split = {
        "beforeJul2024": {"ptit": 0, "shortterm": 0},
        "fromJul2024": {"ptit": 0, "shortterm": 0},
    }

    for r in enrolled:
        loai = _get(r, "Loại hình khóa học")
        raw_st = _get(r, "Tình trạng học viên") or "(Chưa cập nhật)"
        grp = _map_status_group(_get(r, "Tình trạng học viên"))
        is_ptit = "PTIT" in loai.upper()

        dt = (
            _parse_dt(r[idx["Ngày khai giảng"]] if "Ngày khai giảng" in idx and idx["Ngày khai giảng"] < len(r) else None)
            or _parse_dt(r[idx["Tháng khai giảng"]] if "Tháng khai giảng" in idx and idx["Tháng khai giảng"] < len(r) else None)
            or _parse_dt(r[idx["Ngày ký hợp đồng"]] if "Ngày ký hợp đồng" in idx and idx["Ngày ký hợp đồng"] < len(r) else None)
        )
        era_key = "beforeJul2024" if (dt is not None and dt < LMS_CUTOFF) else "fromJul2024"
        era_split[era_key]["ptit" if is_ptit else "shortterm"] += 1

        comb_grp[grp] += 1
        comb_raw[raw_st] += 1

        if is_ptit:
            ptit_grp[grp] += 1
            ptit_raw[raw_st] += 1
            coh = _infer_ptit_cohort(lambda f: _get(r, f))
            ptit_cohorts[coh][grp] += 1
        else:
            st_grp[grp] += 1
            st_raw[raw_st] += 1
            if loai:
                st_programs_set.add(loai)
            fam = _classify_shortterm_family(loai)
            st_families[fam][grp] += 1

    # Đối soát 1-1 Hệ Dài hạn PTIT giữa Hồ sơ Master và hệ thống LMS (students_360.json)
    lms_reconcile: dict[str, Any] = {
        "lmsTotal": 0,
        "matched": 0,
        "lmsActiveMasterInactive": 0,
        "mismatchBreakdown": {},
        "lmsMarkedNotEnrolled": 0,
        "lmsMissingInMaster": 0,
    }
    p360 = ROOT / "data" / "crm" / "students_360.json"
    if p360.exists():
        lms_raw = json.loads(p360.read_text(encoding="utf-8"))
        lms_students = lms_raw if isinstance(lms_raw, list) else lms_raw.get("students", [])
        lms_by_code = {str(s.get("studentCode") or "").strip().upper(): s for s in lms_students if s.get("studentCode")}
        lms_by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for s in lms_students:
            lms_by_name[_norm_name(s.get("fullName", ""))].append(s)

        matched_lms_ids: set[str] = set()
        mismatch_cnt: Counter[str] = Counter()
        for r in enrolled:
            if "PTIT" not in _get(r, "Loại hình khóa học").upper():
                continue
            code = _get(r, "Mã học viên/ sinh viên").upper()
            nm = _norm_name(_get(r, "Họ và tên học viên"))
            s = lms_by_code.get(code) or (lms_by_name[nm][0] if nm in lms_by_name else None)
            if s:
                matched_lms_ids.add(str(s.get("studentCode") or s.get("uid")))
                m_st = _get(r, "Tình trạng học viên")
                l_st = str(s.get("status") or "").strip().upper()
                if l_st == "ĐANG HỌC" and _map_status_group(m_st) in ("CHUA_DU_DK", "BAO_LUU", "BO_HOC", "DINH_CHI"):
                    mismatch_cnt[m_st] += 1

        all_master_codes = {_get(r, "Mã học viên/ sinh viên").upper(): _get(r, "Tình trạng nhập học") for r in data if _get(r, "Mã học viên/ sinh viên")}
        all_master_names = {_norm_name(_get(r, "Họ và tên học viên")): _get(r, "Tình trạng nhập học") for r in data if _get(r, "Họ và tên học viên")}
        not_enr_on_lms = 0
        missing_in_master = 0
        for s in lms_students:
            uid = str(s.get("studentCode") or s.get("uid"))
            if uid in matched_lms_ids:
                continue
            c = str(s.get("studentCode") or "").strip().upper()
            n = _norm_name(s.get("fullName", ""))
            enr_st = all_master_codes.get(c) or all_master_names.get(n)
            if enr_st == "Chưa nhập học":
                not_enr_on_lms += 1
            elif enr_st is None:
                missing_in_master += 1

        lms_reconcile = {
            "lmsTotal": len(lms_students),
            "matched": len(matched_lms_ids),
            "lmsActiveMasterInactive": sum(mismatch_cnt.values()),
            "mismatchBreakdown": dict(mismatch_cnt.most_common()),
            "lmsMarkedNotEnrolled": not_enr_on_lms,
            "lmsMissingInMaster": missing_in_master,
        }

    payload = {
        "sourceFile": MASTER_XLSX.name,
        "builtAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "totalRecords": len(data),
        "enrolledTotal": len(enrolled),
        "notEnrolledTotal": not_enrolled_cnt,
        "duplicateCodeCount": dup_code_count,
        "ptitTotal": sum(ptit_grp.values()),
        "shorttermTotal": sum(st_grp.values()),
        "shorttermProgramCount": len(st_programs_set),
        "eraSplit": era_split,
        "lmsReconcile": lms_reconcile,
        "groupCounts": {
            "all": dict(comb_grp),
            "ptit": dict(ptit_grp),
            "shortterm": dict(st_grp),
        },
        "rawStatusCounts": {
            "all": dict(comb_raw.most_common()),
            "ptit": dict(ptit_raw),
            "shortterm": dict(st_raw),
        },
        "ptitCohorts": {k: dict(v) for k, v in sorted(ptit_cohorts.items())},
        "shorttermFamilies": [
            {
                "family": fam,
                "total": sum(cnt.values()),
                "counts": dict(cnt),
            }
            for fam, cnt in sorted(st_families.items(), key=lambda kv: -sum(kv[1].values()))
        ],
    }
    MASTER_CACHE.parent.mkdir(parents=True, exist_ok=True)
    MASTER_CACHE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def _pct(num: int, den: int) -> float:
    return round(num * 100.0 / den, 1) if den > 0 else 0.0


def _score_color(score: float | None) -> tuple[str, str, str]:
    if score is None:
        return ("#64748B", "#F1F5F9", "Chờ bổ sung số liệu")
    if score >= 80:
        return ("#15803D", "#DCFCE7", "Tốt · Ổn định")
    if score >= 65:
        return ("#B45309", "#FEF3C7", "Cần theo dõi")
    return ("#BC2228", "#FEE2E2", "Cần ưu tiên chấn chỉnh")


def _rate_badge_html(val: float | None) -> str:
    if val is None:
        return '<span class="pill pill-muted">—</span>'
    if val < 10:
        return f'<span class="pill pill-green">{val:.1f}%</span>'
    if val <= 20:
        return f'<span class="pill pill-amber">{val:.1f}%</span>'
    return f'<span class="pill pill-red">{val:.1f}%</span>'


def _render_pillars_html(health: dict[str, Any]) -> str:
    rows = []
    for p in health.get("pillars", []):
        sc = p.get("score")
        fg, _, _ = _score_color(sc)
        width = f"{min(100, max(0, sc)):.0f}%" if sc is not None else "0%"
        sc_txt = f"{sc:.1f}/100" if sc is not None else "Chờ số liệu"
        rows.append(
            f"""<div class="pillar-row">
              <div class="pillar-head">
                <span class="pillar-name">{html.escape(p['name'])} <span class="pillar-wt">({p['weight']}%)</span></span>
                <span class="pillar-val" style="color:{fg};">{sc_txt}</span>
              </div>
              <div class="bar-track"><div class="bar-fill" style="width:{width};background:{fg};"></div></div>
              <div class="pillar-note">{html.escape(p.get('detail') or '')}</div>
            </div>"""
        )
    return "\n".join(rows)


def build_overview_portal() -> Path:
    from pmo.portal_builder import _load_portal_data

    pdata = _load_portal_data()
    master = load_master_roster()
    st_lms = pdata.get("shortterm") or {}

    ptit_health = pdata["ptitHealth"]
    st_health = pdata["shorttermHealth"]

    total_all = master["enrolledTotal"]
    total_ptit = master["ptitTotal"]
    total_st = master["shorttermTotal"]

    g_all = master["groupCounts"]["all"]
    g_ptit = master["groupCounts"]["ptit"]
    g_st = master["groupCounts"]["shortterm"]

    # 1. Thẻ chỉ số 6 nhóm Tình trạng Học vụ chuẩn (Phần 1)
    kpi_cards = []
    for key, lbl, fg, bg, bd in GROUP_META[:6]:
        cnt = g_all.get(key, 0)
        p_c = g_ptit.get(key, 0)
        s_c = g_st.get(key, 0)
        kpi_cards.append(
            f"""<div class="kpi-card" style="border-top:3px solid {fg};">
              <div class="kpi-label">{html.escape(lbl)}</div>
              <div class="kpi-main">
                <span class="kpi-num" style="color:{fg};">{cnt:,}</span>
                <span class="kpi-pct" style="background:{bg};color:{fg};border-color:{bd};">{_pct(cnt, total_all):.1f}%</span>
              </div>
              <div class="kpi-sub">PTIT: <b>{p_c:,}</b> · Ngắn hạn: <b>{s_c:,}</b></div>
            </div>"""
        )

    # 2. Bảng đối chiếu 6 nhóm + Chưa cập nhật (Phần 1)
    grp_table_rows = []
    for key, lbl, fg, bg, bd in GROUP_META:
        cnt = g_all.get(key, 0)
        if cnt == 0:
            continue
        p_c = g_ptit.get(key, 0)
        s_c = g_st.get(key, 0)
        grp_table_rows.append(
            f"""<tr>
              <td><span class="dot" style="background:{fg};"></span><strong>{html.escape(lbl)}</strong></td>
              <td class="num">{p_c:,}</td>
              <td class="num muted">{_pct(p_c, total_ptit):.1f}%</td>
              <td class="num">{s_c:,}</td>
              <td class="num muted">{_pct(s_c, total_st):.1f}%</td>
              <td class="num"><strong>{cnt:,}</strong></td>
              <td class="num"><span class="pill" style="background:{bg};color:{fg};border:1px solid {bd};">{_pct(cnt, total_all):.1f}%</span></td>
            </tr>"""
        )

    # 3. Bảng chi tiết 19 trạng thái gốc (mở rộng khi cần đối soát sâu)
    raw_all = master["rawStatusCounts"]["all"]
    raw_ptit = master["rawStatusCounts"]["ptit"]
    raw_st = master["rawStatusCounts"]["shortterm"]
    raw_detail_rows = []
    for st_name, cnt in raw_all.items():
        p_c = raw_ptit.get(st_name, 0)
        s_c = raw_st.get(st_name, 0)
        raw_detail_rows.append(
            f"""<tr>
              <td>{html.escape(st_name)}</td>
              <td class="num">{p_c:,}</td>
              <td class="num">{s_c:,}</td>
              <td class="num"><strong>{cnt:,}</strong></td>
              <td class="num muted">{_pct(cnt, total_all):.1f}%</td>
            </tr>"""
        )

    # 4. Bảng 4 khóa PTIT trong thẻ PTIT (Phần 2)
    cohort_desc = {
        "K23": "Khóa 2023 · Thực tập & Hoàn thiện tốt nghiệp",
        "K24": "Khóa 2024 · Thực tập Doanh nghiệp (OJT)",
        "K25": "Khóa 2025 · Chuyên ngành (IT-301 · DA301)",
        "K26": "Khóa 2026 · Nền tảng (IT216 · MKT101)",
    }
    ptit_cohort_rows = []
    for coh in ("K23", "K24", "K25", "K26"):
        cd = master["ptitCohorts"].get(coh, {})
        tot_c = sum(cd.values())
        active_c = cd.get("DANG_HOC", 0)
        bl_c = cd.get("BAO_LUU", 0)
        chuyen_c = cd.get("CHUA_DU_DK", 0)
        off_c = cd.get("BO_HOC", 0) + cd.get("DINH_CHI", 0)
        ptit_cohort_rows.append(
            f"""<tr>
              <td><strong>{coh}</strong><div class="cell-sub">{cohort_desc.get(coh, '')}</div></td>
              <td class="num"><strong>{tot_c:,}</strong></td>
              <td class="num" style="color:#15803D;font-weight:600;">{active_c:,} <span class="muted">({_pct(active_c, tot_c):.1f}%)</span></td>
              <td class="num">{bl_c}</td>
              <td class="num">{chuyen_c}</td>
              <td class="num">{off_c}</td>
            </tr>"""
        )

    # 5. Bảng các nhóm chương trình Hệ Ngắn hạn trong thẻ Hệ Ngắn hạn (Phần 2)
    st_fam_rows = []
    for fam in master["shorttermFamilies"]:
        c = fam["counts"]
        tot_f = fam["total"]
        act_f = c.get("DANG_HOC", 0)
        grad_f = c.get("TOT_NGHIEP", 0)
        drop_f = c.get("BO_HOC", 0) + c.get("DINH_CHI", 0)
        st_fam_rows.append(
            f"""<tr>
              <td><strong>{html.escape(fam['family'])}</strong></td>
              <td class="num"><strong>{tot_f:,}</strong></td>
              <td class="num" style="color:#15803D;font-weight:600;">{act_f:,}</td>
              <td class="num" style="color:#0369A1;">{grad_f:,}</td>
              <td class="num">{_rate_badge_html(_pct(drop_f, tot_f))}</td>
            </tr>"""
        )

    # 6. Dữ liệu biểu đồ
    donut_labels, donut_vals, donut_colors = [], [], []
    for key, lbl, fg, _, _ in GROUP_META:
        cnt = g_all.get(key, 0)
        if cnt <= 0:
            continue
        donut_labels.append(lbl)
        donut_vals.append(cnt)
        donut_colors.append(fg)

    cohort_labels = ["PTIT · K23", "PTIT · K24", "PTIT · K25", "PTIT · K26", "Hệ Ngắn hạn"]
    cohort_sources = [
        master["ptitCohorts"].get("K23", {}),
        master["ptitCohorts"].get("K24", {}),
        master["ptitCohorts"].get("K25", {}),
        master["ptitCohorts"].get("K26", {}),
        g_st,
    ]
    stacked_datasets = []
    for key, lbl, fg, _, _ in GROUP_META:
        vals = [src.get(key, 0) for src in cohort_sources]
        if sum(vals) > 0:
            stacked_datasets.append({"label": lbl, "data": vals, "backgroundColor": fg, "borderRadius": 3})

    pillar_labels = [p["name"] for p in ptit_health["pillars"]]
    pillar_ptit = [p["score"] for p in ptit_health["pillars"]]
    pillar_st = [p["score"] if p["score"] is not None else 0 for p in st_health["pillars"]]

    # Đọc chuỗi lịch sử Tháng / Năm từ tầng hợp đồng data/03_contracts/bi_monthly_history.json
    bi_hist_path = ROOT / "data" / "03_contracts" / "bi_monthly_history.json"
    if not bi_hist_path.exists():
        try:
            from pmo.contracts.build_contracts import build_contracts
            build_contracts()
        except Exception:
            pass
    bi_hist = json.loads(bi_hist_path.read_text(encoding="utf-8")) if bi_hist_path.exists() else {"monthly": [], "yearly": []}

    chart_payload = json.dumps(
        {
            "donut": {"labels": donut_labels, "values": donut_vals, "colors": donut_colors},
            "stacked": {"labels": cohort_labels, "datasets": stacked_datasets},
            "pillars": {"labels": pillar_labels, "ptit": pillar_ptit, "shortterm": pillar_st},
            "trendMonthly": {
                "labels": [m["period"] for m in bi_hist.get("monthly", [])],
                "ptit": [m["ptitActive"] for m in bi_hist.get("monthly", [])],
                "shortterm": [m["shorttermActive"] for m in bi_hist.get("monthly", [])],
                "retention": [m["retentionPct"] for m in bi_hist.get("monthly", [])],
                "elig": [m["avgEligPct"] for m in bi_hist.get("monthly", [])],
            },
            "trendYearly": {
                "labels": [f"Năm {y['year']}" for y in bi_hist.get("yearly", [])],
                "ptit": [y["ptitEnrolled"] for y in bi_hist.get("yearly", [])],
                "shortterm": [y["shorttermEnrolled"] for y in bi_hist.get("yearly", [])],
                "retention": [y["retentionPct"] for y in bi_hist.get("yearly", [])],
                "elig": [y["avgEligPct"] for y in bi_hist.get("yearly", [])],
            },
        },
        ensure_ascii=False,
    )

    era = master.get("eraSplit") or {"beforeJul2024": {"ptit": 0, "shortterm": 0}, "fromJul2024": {"ptit": 0, "shortterm": 0}}
    rec = master.get("lmsReconcile") or {}
    before_tot = era["beforeJul2024"]["ptit"] + era["beforeJul2024"]["shortterm"]
    from_tot = era["fromJul2024"]["ptit"] + era["fromJul2024"]["shortterm"]
    mismatch_str = " · ".join(f"{k}: {v}" for k, v in (rec.get("mismatchBreakdown") or {}).items())

    p_fg, p_bg, p_txt = _score_color(ptit_health["overall"])
    s_fg, s_bg, s_txt = _score_color(st_health["overall"])
    updated_str = datetime.now().strftime("%d/%m/%Y")

    html_out = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Báo cáo Toàn cảnh Chất lượng Đào tạo — Rikkei Education</title>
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
  margin: 0; padding: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: 'Be Vietnam Pro', -apple-system, BlinkMacSystemFont, sans-serif;
  overflow-x: hidden;
  -webkit-font-smoothing: antialiased;
}}
.topbar {{
  background: var(--card);
  border-bottom: 1px solid var(--line);
  position: sticky; top: 0; z-index: 20;
}}
.topbar-inner {{
  max-width: 1320px; margin: 0 auto; padding: 14px 24px;
  display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
}}
.brand-wrap {{ display: flex; align-items: center; gap: 16px; }}
.brand-divider {{ width: 1px; height: 28px; background: var(--line); }}
.page-title {{ font-size: 16px; font-weight: 700; color: var(--ink); margin: 0; }}
.page-sub {{ font-size: 12.5px; color: var(--muted); margin: 2px 0 0; }}
.meta-badges {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
.meta-pill {{
  font-size: 12px; font-weight: 600; padding: 6px 12px; border-radius: 999px;
  background: #F1F5F9; color: var(--ink-2); border: 1px solid var(--line);
}}
.meta-pill.accent {{ background: var(--brand-soft); color: var(--brand); border-color: #FECACA; }}

.container {{ max-width: 1320px; margin: 0 auto; padding: 24px 24px 48px; }}

.section-header {{ margin: 8px 0 16px; }}
.section-eyebrow {{
  font-size: 11.5px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
  color: var(--brand); margin-bottom: 4px;
}}
.section-title {{ font-size: 20px; font-weight: 700; color: var(--ink); margin: 0; }}
.section-desc {{ font-size: 13.5px; color: var(--muted); margin: 4px 0 0; }}
.divider {{ height: 1px; background: var(--line); margin: 32px 0 24px; }}

/* Hero Banner + 6 KPI Cards */
.hero-banner {{
  background: linear-gradient(135deg, #BC2228 0%, #991B1B 100%);
  color: #FFFFFF;
  border-radius: 16px;
  padding: 20px 26px;
  margin-bottom: 14px;
  box-shadow: 0 6px 20px rgba(188, 34, 40, 0.16);
  display: flex; align-items: center; justify-content: space-between; gap: 20px; flex-wrap: wrap;
}}
.hero-left .lbl {{ font-size: 12.5px; font-weight: 600; opacity: 0.92; text-transform: uppercase; letter-spacing: 0.05em; }}
.hero-left .big {{ font-size: 38px; font-weight: 700; letter-spacing: -0.02em; margin: 4px 0; line-height: 1.1; }}
.hero-left .sub {{ font-size: 13px; opacity: 0.92; }}
.hero-split {{ display: flex; gap: 14px; flex-wrap: wrap; }}
.split-pill {{
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.24);
  border-radius: 12px;
  padding: 12px 18px;
  min-width: 190px;
}}
.split-pill .sp-lbl {{ font-size: 12px; opacity: 0.9; }}
.split-pill .sp-val {{ font-size: 22px; font-weight: 700; margin-top: 2px; }}
.split-pill .sp-sub {{ font-size: 11.5px; opacity: 0.88; margin-top: 2px; }}

.kpi-grid {{
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
  margin-bottom: 18px;
}}
@media (max-width: 960px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
@media (max-width: 600px) {{ .kpi-grid {{ grid-template-columns: 1fr; }} }}

.kpi-card {{
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 15px 18px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}}
.kpi-label {{ font-size: 12.5px; font-weight: 600; color: var(--ink-2); }}
.kpi-main {{ display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin: 8px 0 6px; }}
.kpi-num {{ font-size: 27px; font-weight: 700; letter-spacing: -0.02em; line-height: 1; }}
.kpi-pct {{ font-size: 12px; font-weight: 700; padding: 3px 9px; border-radius: 999px; border: 1px solid transparent; }}
.kpi-sub {{ font-size: 12px; color: var(--muted); }}
.kpi-sub b {{ color: var(--ink-2); font-weight: 600; }}

/* Grids & Cards */
.grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-bottom: 18px; }}
@media (max-width: 960px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
.card {{
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 20px 22px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}}
.card-title {{ font-size: 15px; font-weight: 700; color: var(--ink); margin: 0 0 4px; }}
.card-sub {{ font-size: 12.5px; color: var(--muted); margin: 0 0 16px; }}
.chart-box {{ position: relative; height: 270px; width: 100%; }}
.chart-box-tall {{ position: relative; height: 280px; width: 100%; }}

/* Tables */
table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
th {{
  text-align: left; font-size: 11.5px; font-weight: 700; color: var(--muted);
  text-transform: uppercase; letter-spacing: 0.04em;
  padding: 10px 10px; border-bottom: 1px solid var(--line); background: #F8FAFC;
}}
td {{ padding: 10px 10px; border-bottom: 1px solid #F1F5F9; vertical-align: middle; }}
tr:last-child td {{ border-bottom: none; }}
.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.muted {{ color: var(--muted); }}
.cell-sub {{ font-size: 11.5px; color: var(--muted); margin-top: 2px; }}
.dot {{ display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 8px; vertical-align: middle; }}

details.raw-box {{
  margin-top: 14px; border: 1px solid var(--line); border-radius: 12px; background: #F8FAFC; padding: 10px 14px;
}}
details.raw-box summary {{
  cursor: pointer; font-size: 13px; font-weight: 600; color: var(--ink-2); user-select: none;
}}
details.raw-box table {{ margin-top: 12px; background: #FFFFFF; border-radius: 8px; overflow: hidden; }}

.audit-note {{
  margin-top: 14px; padding: 11px 14px; border-radius: 10px;
  background: #FFFBEB; border: 1px solid #FDE68A; color: #92400E;
  font-size: 12.5px; line-height: 1.5;
}}

/* System Cards (Phần 2) */
.sys-card {{
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 22px 24px;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
  display: flex; flex-direction: column; gap: 18px;
}}
.sys-top {{
  display: flex; align-items: flex-start; justify-content: space-between; gap: 14px;
  padding-bottom: 14px; border-bottom: 1px solid var(--line);
}}
.sys-tag {{
  display: inline-block; font-size: 11px; font-weight: 700; letter-spacing: 0.06em;
  text-transform: uppercase; padding: 3px 9px; border-radius: 6px;
  background: var(--brand-soft); color: var(--brand); margin-bottom: 6px;
}}
.sys-tag.alt {{ background: #EFF6FF; color: #1D4ED8; }}
.sys-name {{ font-size: 18px; font-weight: 700; color: var(--ink); margin: 0 0 4px; }}
.sys-desc {{ font-size: 12.5px; color: var(--muted); margin: 0; line-height: 1.45; }}

.score-box {{ text-align: right; flex-shrink: 0; }}
.score-val {{ font-size: 30px; font-weight: 700; line-height: 1; letter-spacing: -0.02em; }}
.score-den {{ font-size: 13px; color: var(--muted); font-weight: 500; }}
.score-badge {{
  display: inline-block; margin-top: 6px; font-size: 11.5px; font-weight: 700;
  padding: 3px 10px; border-radius: 999px;
}}

.mini-stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }}
.mini-stat {{ background: #F8FAFC; border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; }}
.mini-stat .ms-lbl {{ font-size: 11.5px; color: var(--muted); font-weight: 500; }}
.mini-stat .ms-val {{ font-size: 16px; font-weight: 700; color: var(--ink); margin-top: 3px; }}

.pillar-list {{ display: flex; flex-direction: column; gap: 12px; }}
.pillar-head {{ display: flex; justify-content: space-between; align-items: baseline; font-size: 13px; margin-bottom: 5px; }}
.pillar-name {{ font-weight: 600; color: var(--ink); }}
.pillar-wt {{ color: var(--muted); font-weight: 500; font-size: 12px; }}
.pillar-val {{ font-weight: 700; font-size: 13px; }}
.bar-track {{ height: 7px; background: #E2E8F0; border-radius: 999px; overflow: hidden; }}
.bar-fill {{ height: 100%; border-radius: 999px; }}
.pillar-note {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}

.subtable-title {{
  font-size: 12px; font-weight: 700; color: var(--ink-2); margin: 4px 0 8px;
  text-transform: uppercase; letter-spacing: 0.04em;
}}

.pill {{ display: inline-block; font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 999px; }}
.pill-green {{ background: #DCFCE7; color: #15803D; }}
.pill-amber {{ background: #FEF3C7; color: #B45309; }}
.pill-red {{ background: #FEE2E2; color: #BC2228; }}
.pill-muted {{ background: #F1F5F9; color: #64748B; }}

.sys-action {{
  margin-top: auto; padding-top: 12px; border-top: 1px solid var(--line);
  display: flex; justify-content: flex-end;
}}
.btn-open {{
  display: inline-flex; align-items: center; gap: 6px; text-decoration: none;
  background: var(--brand); color: #FFFFFF; font-size: 13px; font-weight: 600;
  padding: 9px 16px; border-radius: 10px; transition: background 0.15s;
}}
.btn-open:hover {{ background: #991B1B; }}
.btn-open.disabled {{ background: #F1F5F9; color: var(--muted); cursor: default; pointer-events: none; }}

.footer {{
  margin-top: 28px; padding-top: 16px; border-top: 1px solid var(--line);
  display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px;
  font-size: 12px; color: var(--muted);
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <div class="brand-wrap">
      {RIKKEI_LOGO_SVG}
      <div class="brand-divider"></div>
      <div>
        <h1 class="page-title">Báo cáo Toàn cảnh Chất lượng Đào tạo</h1>
        <p class="page-sub">Tổng hợp quy mô học viên, tình trạng học vụ toàn trường và sức khỏe vận hành hai hệ đào tạo chính</p>
      </div>
    </div>
    <div class="meta-badges">
      <span class="meta-pill">Nguồn chuẩn: Hồ sơ Học viên Rikkei Education</span>
      <span class="meta-pill accent">Cập nhật: {updated_str}</span>
    </div>
  </div>
</header>

<main class="container">

  <!-- PHẦN 1: TOÀN CẢNH RIKKEI EDUCATION -->
  <section aria-label="Toàn cảnh Rikkei Education">
    <div class="section-header">
      <div class="section-eyebrow">Phần 01 · Toàn cảnh Rikkei Education</div>
      <h2 class="section-title">Quy mô Học viên &amp; Cơ cấu Tình trạng Học vụ Toàn hệ thống</h2>
      <p class="section-desc">Đối soát trực tiếp trên tổng số <strong>{total_all:,} học viên đã nhập học</strong> (lọc từ {master['totalRecords']:,} hồ sơ quản lý học viên Rikkei Education; loại trừ {master['notEnrolledTotal']:,} hồ sơ chưa nhập học).</p>
    </div>

    <div class="hero-banner">
      <div class="hero-left">
        <div class="lbl">Tổng Học viên Đã nhập học Toàn Rikkei Education</div>
        <div class="big">{total_all:,} học viên</div>
        <div class="sub">Trong đó đang theo học &amp; thực tập hiện hành: <strong>{g_all.get('DANG_HOC', 0):,} học viên ({_pct(g_all.get('DANG_HOC', 0), total_all):.1f}%)</strong></div>
      </div>
      <div class="hero-split">
        <div class="split-pill">
          <div class="sp-lbl">Hệ Dài hạn PTIT (K23 – K26)</div>
          <div class="sp-val">{total_ptit:,} SV</div>
          <div class="sp-sub">Chiếm {_pct(total_ptit, total_all):.1f}% quy mô · {g_ptit.get('DANG_HOC', 0):,} đang học</div>
        </div>
        <div class="split-pill">
          <div class="sp-lbl">Hệ Ngắn hạn ({master['shorttermProgramCount']} chương trình)</div>
          <div class="sp-val">{total_st:,} HV</div>
          <div class="sp-sub">Chiếm {_pct(total_st, total_all):.1f}% quy mô · {g_st.get('DANG_HOC', 0):,} đang học</div>
        </div>
      </div>
    </div>

    <div class="kpi-grid">
      {''.join(kpi_cards)}
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 class="card-title">Tỷ lệ Tình trạng Học vụ Toàn Rikkei Education</h3>
        <p class="card-sub">Phân bổ phần trăm trên tổng số {total_all:,} học viên đã nhập học</p>
        <div class="chart-box"><canvas id="chStatusDonut"></canvas></div>
      </div>
      <div class="card">
        <h3 class="card-title">Phân bổ Tình trạng Học vụ theo Hệ &amp; Khóa đào tạo</h3>
        <p class="card-sub">Đối chiếu trực tiếp giữa 4 khóa Hệ Dài hạn PTIT (K23–K26) và Hệ Ngắn hạn</p>
        <div class="chart-box"><canvas id="chStatusByCohort"></canvas></div>
      </div>
    </div>

    <div class="card" style="margin-bottom:18px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:10px;">
        <div>
          <h3 class="card-title" style="margin:0;">Xu hướng Quy mô &amp; Chất lượng Đào tạo Rikkei Education</h3>
          <p class="card-sub" style="margin:4px 0 0;">Chuyển đổi linh hoạt giữa góc nhìn từng Tháng và tổng hợp theo Năm (PTIT · Ngắn hạn · Duy trì · Đủ ĐK thi)</p>
        </div>
        <div style="display:inline-flex;gap:6px;background:#F1F5F9;padding:4px;border-radius:10px;">
          <button type="button" class="trend-btn active" data-granularity="month" style="border:0;background:#BC2228;color:#fff;padding:6px 14px;border-radius:7px;font-weight:600;font-size:12.5px;cursor:pointer;">Theo Tháng</button>
          <button type="button" class="trend-btn" data-granularity="year" style="border:0;background:transparent;color:#334155;padding:6px 14px;border-radius:7px;font-weight:600;font-size:12.5px;cursor:pointer;">Theo Năm</button>
        </div>
      </div>
      <div class="chart-box-tall"><canvas id="chTrendMonthlyYearly"></canvas></div>
    </div>

    <div class="card">
      <h3 class="card-title">Bảng Đối chiếu Tình trạng Học vụ theo Từng Hệ</h3>
      <p class="card-sub">Gom nhóm chuẩn quản trị giáo dục giữa Hệ Dài hạn PTIT ({total_ptit:,} SV) và Hệ Ngắn hạn ({total_st:,} HV)</p>
      <table>
        <thead>
          <tr>
            <th>Nhóm tình trạng học vụ</th>
            <th class="num">Hệ Dài hạn PTIT (SL)</th>
            <th class="num">Tỷ lệ PTIT</th>
            <th class="num">Hệ Ngắn hạn (SL)</th>
            <th class="num">Tỷ lệ Ngắn hạn</th>
            <th class="num">Toàn trường (SL)</th>
            <th class="num">Tỷ lệ chung</th>
          </tr>
        </thead>
        <tbody>
          {''.join(grp_table_rows)}
          <tr style="background:#F8FAFC;font-weight:700;">
            <td>Tổng cộng toàn Rikkei Education (Đã nhập học)</td>
            <td class="num">{total_ptit:,}</td>
            <td class="num">100.0%</td>
            <td class="num">{total_st:,}</td>
            <td class="num">100.0%</td>
            <td class="num">{total_all:,}</td>
            <td class="num">100.0%</td>
          </tr>
        </tbody>
      </table>

      <details class="raw-box">
        <summary>Xem chi tiết đầy đủ {len(raw_all)} nhãn tình trạng học vụ gốc trong hồ sơ quản lý học viên</summary>
        <table>
          <thead>
            <tr>
              <th>Tình trạng học vụ chi tiết (gốc)</th>
              <th class="num">PTIT</th>
              <th class="num">Hệ Ngắn hạn</th>
              <th class="num">Tổng cộng</th>
              <th class="num">Tỷ lệ</th>
            </tr>
          </thead>
          <tbody>
            {''.join(raw_detail_rows)}
          </tbody>
        </table>
      </details>

      <div class="audit-note">
        <strong>Đối soát Mốc Triển khai Hệ thống (01/07/2024) &amp; Độ khớp Dữ liệu:</strong><br/>
        &bull; <strong>Phân tách giai đoạn:</strong> Trước 01/07/2024 có <strong>{before_tot:,} học viên</strong> (Hệ Ngắn hạn cũ {era['beforeJul2024']['shortterm']:,} · PTIT K23 {era['beforeJul2024']['ptit']:,}) <em>không nằm trên hệ thống LMS hiện tại</em>; Từ 01/07/2024 đến nay có <strong>{from_tot:,} học viên</strong> (PTIT {era['fromJul2024']['ptit']:,} · Hệ Ngắn hạn {era['fromJul2024']['shortterm']:,}).<br/>
        &bull; <strong>Lệch trạng thái PTIT (Hồ sơ học viên vs LMS):</strong> Có <strong>{rec.get('lmsActiveMasterInactive', 0)} sinh viên</strong> trên LMS vẫn đang để <em>Đang học</em> nhưng hồ sơ quản lý đã ghi nhận ngừng/chuyển ({html.escape(mismatch_str)}) &mdash; cần đồng bộ trạng thái trên LMS để tránh đội ảo tỷ lệ vắng chuyên cần.<br/>
        &bull; <strong>Hồ sơ cần rà soát chuẩn hóa:</strong> <strong>{rec.get('lmsMarkedNotEnrolled', 0)} sinh viên PTIT</strong> đang học trên LMS nhưng file hồ sơ còn ghi <em>Chưa nhập học</em> · <strong>{g_all.get('CHUA_CAP_NHAT', 0)} hồ sơ</strong> còn trống cột trạng thái · <strong>{master['duplicateCodeCount']} mã học viên</strong> xuất hiện 2 dòng.
      </div>
    </div>
  </section>

  <div class="divider"></div>

  <!-- PHẦN 2: TOÀN CẢNH 2 HỆ ĐÀO TẠO CHÍNH -->
  <section aria-label="Toàn cảnh 2 Hệ Đào tạo Chính">
    <div class="section-header">
      <div class="section-eyebrow">Phần 02 · Hai Hệ Đào tạo Chính</div>
      <h2 class="section-title">Toàn cảnh Hệ Dài hạn PTIT &amp; Hệ Ngắn hạn</h2>
      <p class="section-desc">Đặt song song quy mô học viên, cơ cấu chương trình và điểm đánh giá chất lượng vận hành hiện hành của hai hệ đào tạo trọng điểm.</p>
    </div>

    <div class="grid-2">
      <!-- Thẻ Hệ Dài hạn PTIT -->
      <article class="sys-card">
        <div class="sys-top">
          <div>
            <span class="sys-tag">Hệ Đào tạo Liên kết Đại học</span>
            <h3 class="sys-name">Hệ Dài hạn PTIT</h3>
            <p class="sys-desc">Chương trình Kỹ sư CNTT &amp; Cử nhân QTKD (Khóa K23, K24, K25, K26) tại cơ sở Hà Nội và TP. Hồ Chí Minh.</p>
          </div>
          <div class="score-box">
            <div class="score-val" style="color:{p_fg};">{ptit_health['overall']:.1f}<span class="score-den">/100</span></div>
            <span class="score-badge" style="background:{p_bg};color:{p_fg};">{p_txt}</span>
          </div>
        </div>

        <div class="mini-stats">
          <div class="mini-stat">
            <div class="ms-lbl">Tổng SV đã nhập học</div>
            <div class="ms-val">{total_ptit:,} SV</div>
          </div>
          <div class="mini-stat">
            <div class="ms-lbl">Đang học &amp; Thực tập</div>
            <div class="ms-val" style="color:#15803D;">{g_ptit.get('DANG_HOC', 0):,} ({_pct(g_ptit.get('DANG_HOC', 0), total_ptit):.1f}%)</div>
          </div>
          <div class="mini-stat">
            <div class="ms-lbl">Bảo lưu / Thôi học</div>
            <div class="ms-val">{g_ptit.get('BAO_LUU', 0)} BL · {g_ptit.get('BO_HOC', 0)} BH</div>
          </div>
        </div>

        <div class="pillar-list">
          {_render_pillars_html(ptit_health)}
        </div>

        <div>
          <div class="subtable-title">Phân bổ Quy mô &amp; Tình trạng Học vụ theo Khóa PTIT</div>
          <table>
            <thead>
              <tr>
                <th>Khóa</th>
                <th class="num">Tổng</th>
                <th class="num">Đang học / TT</th>
                <th class="num">Bảo lưu</th>
                <th class="num">Chuyển khóa</th>
                <th class="num">Nghỉ / ĐC</th>
              </tr>
            </thead>
            <tbody>
              {''.join(ptit_cohort_rows)}
            </tbody>
          </table>
        </div>
        <div class="sys-action">
          <a class="btn-open" href="01_He_Dai_Han_PTIT.html">Mở Dashboard &amp; Báo cáo Hệ PTIT &rarr;</a>
        </div>
      </article>

      <!-- Thẻ Hệ Ngắn hạn -->
      <article class="sys-card">
        <div class="sys-top">
          <div>
            <span class="sys-tag alt">Các Khóa học Ngắn hạn Đang Triển khai</span>
            <h3 class="sys-name">Hệ Ngắn hạn</h3>
            <p class="sys-desc">Toàn bộ {master['shorttermProgramCount']} chương trình ngắn hạn Rikkei triển khai (Dữ liệu, Lập trình, Nhật Bản, Nhúng, AI/Kiểm thử, Ngoại ngữ).</p>
          </div>
          <div class="score-box">
            <div class="score-val" style="color:{s_fg};">{st_health['overall']:.1f}<span class="score-den">/100</span></div>
            <span class="score-badge" style="background:{s_bg};color:{s_fg};">{s_txt}</span>
          </div>
        </div>

        <div class="mini-stats">
          <div class="mini-stat">
            <div class="ms-lbl">Tổng HV đã nhập học</div>
            <div class="ms-val">{total_st:,} HV</div>
          </div>
          <div class="mini-stat">
            <div class="ms-lbl">Đang học / Tốt nghiệp</div>
            <div class="ms-val" style="color:#15803D;">{g_st.get('DANG_HOC', 0):,} · {g_st.get('TOT_NGHIEP', 0):,} TN</div>
          </div>
          <div class="mini-stat">
            <div class="ms-lbl">Lớp đang mở T11–T12</div>
            <div class="ms-val">{st_lms.get('totalActiveClasses', 0)} lớp · {st_lms.get('totalMentors', 0)} Mentor</div>
          </div>
        </div>

        <div class="pillar-list">
          {_render_pillars_html(st_health)}
        </div>

        <div>
          <div class="subtable-title">Phân bổ Quy mô theo Nhóm Chương trình Ngắn hạn</div>
          <table>
            <thead>
              <tr>
                <th>Nhóm chương trình</th>
                <th class="num">Tổng HV</th>
                <th class="num">Đang học</th>
                <th class="num">Tốt nghiệp</th>
                <th class="num">Tỷ lệ nghỉ</th>
              </tr>
            </thead>
            <tbody>
              {''.join(st_fam_rows)}
            </tbody>
          </table>
        </div>
        <div class="sys-action">
          <a class="btn-open" style="background:#1D4ED8;" href="02_He_Ngan_Han.html">Mở Dashboard &amp; Báo cáo Hệ Ngắn hạn &rarr;</a>
        </div>
      </article>
    </div>

    <div class="card" style="margin-bottom:18px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:10px;">
        <div>
          <h3 class="card-title" style="margin:0;">Xu hướng Quy mô &amp; Chất lượng Đào tạo Rikkei Education</h3>
          <p class="card-sub" style="margin:4px 0 0;">Chuyển đổi linh hoạt giữa góc nhìn từng Tháng và tổng hợp theo Năm (PTIT · Ngắn hạn · Duy trì · Đủ ĐK thi)</p>
        </div>
        <div style="display:inline-flex;gap:6px;background:#F1F5F9;padding:4px;border-radius:10px;">
          <button type="button" class="trend-btn active" data-granularity="month" style="border:0;background:#BC2228;color:#fff;padding:6px 14px;border-radius:7px;font-weight:600;font-size:12.5px;cursor:pointer;">Theo Tháng</button>
          <button type="button" class="trend-btn" data-granularity="year" style="border:0;background:transparent;color:#334155;padding:6px 14px;border-radius:7px;font-weight:600;font-size:12.5px;cursor:pointer;">Theo Năm</button>
        </div>
      </div>
      <div class="chart-box-tall"><canvas id="chTrendMonthlyYearly"></canvas></div>
    </div>

    <div class="card">
      <h3 class="card-title">So sánh 4 Tiêu chí Chất lượng Vận hành: Hệ Dài hạn PTIT &amp; Hệ Ngắn hạn</h3>
      <p class="card-sub">Thang điểm 0–100 dựa trên dữ liệu lớp đang giảng dạy hiện hành (Tiêu chí Phản hồi &amp; Đầu ra Hệ Ngắn hạn sẽ tự động mở khi bổ sung khảo sát cuối khóa)</p>
      <div class="chart-box-tall"><canvas id="chPillarCompare"></canvas></div>
    </div>
  </section>

  <footer class="footer">
    <div><strong>Rikkei Education</strong> · Phòng Quản lý Chất lượng Đào tạo</div>
    <div>Đối soát từ hồ sơ học viên chuẩn ({total_all:,} học viên đã nhập học) · Cập nhật ngày {updated_str}</div>
  </footer>
</main>

<script>
const CHART_DATA = {chart_payload};

function initCharts() {{
  Chart.defaults.font.family = "'Be Vietnam Pro', sans-serif";
  Chart.defaults.color = '#334155';

  new Chart(document.getElementById('chStatusDonut'), {{
    type: 'doughnut',
    data: {{
      labels: CHART_DATA.donut.labels,
      datasets: [{{
        data: CHART_DATA.donut.values,
        backgroundColor: CHART_DATA.donut.colors,
        borderWidth: 2,
        borderColor: '#FFFFFF',
        hoverOffset: 6
      }}]
    }},
    options: {{
      responsive: true,
      maintainAspectRatio: false,
      cutout: '58%',
      plugins: {{
        legend: {{ position: 'right', labels: {{ boxWidth: 11, padding: 11, font: {{ size: 12, weight: '600' }} }} }},
        tooltip: {{
          callbacks: {{
            label: (ctx) => {{
              const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
              const pct = total ? ((ctx.raw * 100) / total).toFixed(1) : '0.0';
              return ` ${{ctx.label}}: ${{ctx.raw.toLocaleString('vi-VN')}} học viên (${{pct}}%)`;
            }}
          }}
        }}
      }}
    }}
  }});

  new Chart(document.getElementById('chStatusByCohort'), {{
    type: 'bar',
    data: {{
      labels: CHART_DATA.stacked.labels,
      datasets: CHART_DATA.stacked.datasets
    }},
    options: {{
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: 'y',
      scales: {{
        x: {{ stacked: true, grid: {{ color: '#F1F5F9' }} }},
        y: {{ stacked: true, grid: {{ display: false }} }}
      }},
      plugins: {{
        legend: {{ position: 'bottom', labels: {{ boxWidth: 10, padding: 10, font: {{ size: 11.5 }} }} }}
      }}
    }}
  }});

  new Chart(document.getElementById('chPillarCompare'), {{
    type: 'bar',
    data: {{
      labels: CHART_DATA.pillars.labels,
      datasets: [
        {{
          label: 'Hệ Dài hạn PTIT',
          data: CHART_DATA.pillars.ptit,
          backgroundColor: '#BC2228',
          borderRadius: 6,
          maxBarThickness: 44
        }},
        {{
          label: 'Hệ Ngắn hạn',
          data: CHART_DATA.pillars.shortterm,
          backgroundColor: '#2563EB',
          borderRadius: 6,
          maxBarThickness: 44
        }}
      ]
    }},
    options: {{
      responsive: true,
      maintainAspectRatio: false,
      scales: {{
        y: {{ min: 0, max: 100, grid: {{ color: '#F1F5F9' }}, ticks: {{ callback: (v) => v + ' đ' }} }},
        x: {{ grid: {{ display: false }} }}
      }},
      plugins: {{
        legend: {{ position: 'top', align: 'end', labels: {{ boxWidth: 12, padding: 16, font: {{ size: 12.5, weight: '600' }} }} }}
      }}
    }}
  }});

  let trendChart = null;
  function renderTrendChart(mode) {{
    const src = mode === 'year' ? CHART_DATA.trendYearly : CHART_DATA.trendMonthly;
    const barLbl1 = mode === 'year' ? 'Nhập học PTIT' : 'PTIT Đang học';
    const barLbl2 = mode === 'year' ? 'Nhập học Ngắn hạn' : 'Ngắn hạn Đang học';
    const ctx = document.getElementById('chTrendMonthlyYearly');
    if (!ctx) return;
    if (trendChart) trendChart.destroy();
    trendChart = new Chart(ctx, {{
      data: {{
        labels: src.labels,
        datasets: [
          {{ type: 'bar', label: barLbl1, data: src.ptit, backgroundColor: '#BC2228', borderRadius: 5, yAxisID: 'y' }},
          {{ type: 'bar', label: barLbl2, data: src.shortterm, backgroundColor: '#2563EB', borderRadius: 5, yAxisID: 'y' }},
          {{ type: 'line', label: 'Tỷ lệ Duy trì (%)', data: src.retention, borderColor: '#15803D', backgroundColor: '#15803D', tension: 0.3, borderWidth: 2.5, pointRadius: 3.5, yAxisID: 'y1' }},
          {{ type: 'line', label: 'Đủ ĐK dự thi (%)', data: src.elig, borderColor: '#D97706', backgroundColor: '#D97706', tension: 0.3, borderWidth: 2.5, borderDash: [5, 4], pointRadius: 3.5, yAxisID: 'y1' }}
        ]
      }},
      options: {{
        responsive: true,
        maintainAspectRatio: false,
        interaction: {{ mode: 'index', intersect: false }},
        scales: {{
          y: {{ position: 'left', beginAtZero: true, grid: {{ color: '#F1F5F9' }}, title: {{ display: true, text: 'Học viên', font: {{ size: 11 }} }} }},
          y1: {{ position: 'right', min: 60, max: 100, grid: {{ drawOnChartArea: false }}, ticks: {{ callback: (v) => v + '%' }}, title: {{ display: true, text: 'Tỷ lệ (%)', font: {{ size: 11 }} }} }},
          x: {{ grid: {{ display: false }} }}
        }},
        plugins: {{
          legend: {{ position: 'top', align: 'end', labels: {{ boxWidth: 11, padding: 14, font: {{ size: 12, weight: '600' }} }} }}
        }}
      }}
    }});
  }}
  renderTrendChart('month');
  document.querySelectorAll('.trend-btn').forEach((btn) => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('.trend-btn').forEach((b) => {{
        b.style.background = 'transparent';
        b.style.color = '#334155';
        b.classList.remove('active');
      }});
      btn.style.background = '#BC2228';
      btn.style.color = '#FFFFFF';
      btn.classList.add('active');
      renderTrendChart(btn.dataset.granularity);
    }});
  }});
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
    HUB_OUT.parent.mkdir(parents=True, exist_ok=True)
    HUB_OUT.write_text(html_out, encoding="utf-8-sig")
    print(f"✅ Đã cập nhật Báo cáo Toàn cảnh Rikkei Education -> {HUB_OUT} ({HUB_OUT.stat().st_size:,} bytes)")
    print(f"   Tổng HV Đã nhập học : {total_all:,} (PTIT: {total_ptit:,} | Ngắn hạn: {total_st:,})")
    print(f"   6 Nhóm tình trạng   : {g_all}")
    print(f"   Điểm Chất lượng     : PTIT {ptit_health['overall']:.1f}/100 | Hệ Ngắn hạn {st_health['overall']:.1f}/100")
    return HUB_OUT


if __name__ == "__main__":
    build_overview_portal()
