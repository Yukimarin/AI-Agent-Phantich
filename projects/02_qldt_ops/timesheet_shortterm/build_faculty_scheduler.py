r"""Dự án con 2 (Ops Nội bộ) — Bảng Điều phối Lịch dạy & Gợi ý Phân công Giảng viên Hệ Ngắn hạn.

Quy tắc nghiệp vụ chuẩn Ban QLĐT:
- Nhóm Java (MD3+): Phạm Tuấn Bình, Nguyễn Công Hưởng, Hồ Xuân Hùng, Bùi Thanh Hải, Trần Văn Cao, Nguyễn Thanh Bình Phước.
- Nhóm MD1–MD2 (Nền tảng): Mọi thầy đều dạy được; ưu tiên san tải sang nhóm JS (Ngọ Văn Quý, Nguyễn Xuân Bách, Nguyễn Thanh Bình Phước, Nguyễn Đức Minh, Lê Đình Đức) khi các thầy Java đang full tải.
- Tự động đối chiếu tải PTIT ban ngày (cho 3 thầy dạy 2 hệ) và lịch lớp sắp Bảo vệ / Kết thúc Module cuối tháng 12.

Đầu ra: `projects/02_qldt_ops/outputs/dieu_phoi_lich_day_ngan_han.html`
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import openpyxl

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pmo.config import ROOT

SHORTTERM_XLSX = Path(r"C:\Users\DELL\Downloads\1. Thời khóa biểu tổng _1.4. TKB hệ ngắn hạn_RA (2).xlsx")
PTIT_WEEK_XLSX = ROOT / "output" / "02_qldt_ops" / "lich_day_va_cham_cong" / "Thong_Ke_Lich_Day_GV_NganHan_Va_PTIT_T12_2026.xlsx"
OUT_HTML = ROOT / "output" / "02_qldt_ops" / "dieu_phoi_lich_day_ngan_han.html"

WEEK_FROM = "2026-12-14"
WEEK_TO = "2026-12-20"
DAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]

# Danh sách Giảng viên / Trợ giảng TRONG BIÊN CHẾ Rikkei Education (đọc từ config/worklane_roster.json + bổ sung GV nội bộ)
ROSTER_JSON = ROOT / "config" / "worklane_roster.json"
EXTRA_INHOUSE = {
    "Nguyễn Thanh Bình Phước",
    "Trần Văn Cao",
}

# Nhóm chuyên môn theo đúng định hướng điều phối của Ban QLĐT (100% biên chế Rikkei Education)
JAVA_GROUP = {
    "Phạm Tuấn Bình",
    "Nguyễn Công Hưởng",
    "Hồ Xuân Hùng",
    "Bùi Thanh Hải",
    "Trần Văn Cao",
    "Nguyễn Thanh Bình Phước",
}
JS_MD12_PRIORITY = {
    "Ngọ Văn Quý",
    "Nguyễn Xuân Bách",
    "Nguyễn Thanh Bình Phước",
    "Nguyễn Đức Minh",
    "Lương Quốc Tuấn",
    "Trịnh Quốc Hai",
    "Nguyễn Quảng An",
    "Lâm Tùng Dương",
    "Nguyễn Bá Minh Đạo",
    "Lê Hà Thanh Sang",
}
BRSE_GROUP = {
    "Ngọ Văn Quý",
    "Phạm Tuấn Bình",
    "Hồ Xuân Hùng",
    "Nguyễn Thanh Bình Phước",
    "Nguyễn Xuân Bách",
    "Mai Xuân Chinh",
}
AI_GROUP = {"Trần Minh Cường", "Lê Thành Ngọc"}


def _load_inhouse_set() -> set[str]:
    names = set(EXTRA_INHOUSE) | JAVA_GROUP | JS_MD12_PRIORITY | BRSE_GROUP | AI_GROUP
    if ROSTER_JSON.exists():
        roster = json.loads(ROSTER_JSON.read_text(encoding="utf-8")).get("staffRoster") or {}
        for v in roster.values():
            nm = _norm(v.get("name"))
            if nm:
                names.add(nm)
    return names


def _norm(v: Any) -> str:
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", str(v or "").strip()))


def _split_names(raw: Any) -> list[str]:
    s = _norm(raw)
    if not s or s.lower() in ("none", "nan", "-", "chưa có", "trống"):
        return []
    return [p.strip() for p in re.split(r"[,;/\n]+", s) if p.strip()]


def _parse_hours(slot: str) -> float:
    m = re.findall(r"(\d{1,2})[:h](\d{2})", _norm(slot))
    if len(m) >= 2:
        diff = (int(m[1][0]) * 60 + int(m[1][1]) - (int(m[0][0]) * 60 + int(m[0][1]))) / 60.0
        if 0.5 <= diff <= 12.0:
            return round(diff, 2)
    return 3.0


def _fmt_vn_date(iso: str) -> str:
    if len(iso) >= 10 and iso[4] == "-":
        return f"{iso[8:10]}/{iso[5:7]}/{iso[0:4]}"
    return iso


def _skill_tags(name: str) -> list[str]:
    tags: list[str] = []
    if name in JAVA_GROUP:
        tags.append("JAVA")
    if name in JS_MD12_PRIORITY:
        tags.append("JS_MD12")
    if name in BRSE_GROUP:
        tags.append("BRSE")
    if name in AI_GROUP:
        tags.append("AI")
    if not tags:
        tags.append("CNTT_NOIBO")
    return tags


def collect_scheduler_data() -> dict[str, Any]:
    inhouse_names = _load_inhouse_set()
    inhouse_low = {n.lower(): n for n in inhouse_names}

    wb = openpyxl.load_workbook(SHORTTERM_XLSX, data_only=True)
    ws = wb.active
    raw_rows = list(ws.iter_rows(values_only=True))
    hdr = [_norm(h) for h in raw_rows[0]]
    idx = {h: i for i, h in enumerate(hdr)}

    # 0. Quét toàn bộ lịch từ 2026-12-01 trở đi (cả T1–T8/2027) để biết chính xác NGÀY KẾT THÚC từng Module & từng Lớp
    mod_end_map: dict[tuple[str, str], str] = {}
    mod_rem_map: dict[tuple[str, str], int] = defaultdict(int)
    class_end_map: dict[str, str] = {}
    today_iso = "2026-12-16"

    for r in raw_rows[1:]:
        dt_val = r[idx["Từ ngày"]]
        dt_iso = dt_val.strftime("%Y-%m-%d") if isinstance(dt_val, datetime) else (dt_val.isoformat() if isinstance(dt_val, date) else _norm(dt_val)[:10])
        if not dt_iso or dt_iso < "2026-12-01":
            continue
        cls = _norm(r[idx["Mã lớp"]])
        if not cls:
            continue
        mod = _norm(r[idx["Môn học/ Module"]]) or "Chung"
        if dt_iso > class_end_map.get(cls, ""):
            class_end_map[cls] = dt_iso
        if dt_iso > mod_end_map.get((cls, mod), ""):
            mod_end_map[(cls, mod)] = dt_iso
        if dt_iso >= today_iso:
            mod_rem_map[(cls, mod)] += 1

    # 1. Đọc lịch PTIT tuần 14-20/12 để cộng chính xác tải cho các thầy dạy song song 2 hệ
    ptit_by_teacher: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    ptit_hours_w: dict[str, float] = defaultdict(float)
    ptit_sessions_w: dict[str, int] = defaultdict(int)
    if PTIT_WEEK_XLSX.exists():
        wb_p = openpyxl.load_workbook(PTIT_WEEK_XLSX, data_only=True)
        if "04_Chi_Tiet_Tuan_14_20_T12" in wb_p.sheetnames:
            for r in list(wb_p["04_Chi_Tiet_Tuan_14_20_T12"].iter_rows(values_only=True))[1:]:
                if r[3] == "Hệ PTIT" and r[6]:
                    gv = _norm(r[6])
                    dow = _norm(r[1])
                    hrs = float(r[9] or 2.0)
                    ptit_by_teacher[gv][dow].append({"class": _norm(r[4]), "slot": _norm(r[2]), "room": _norm(r[8])})
                    ptit_hours_w[gv] = round(ptit_hours_w[gv] + hrs, 1)
                    ptit_sessions_w[gv] += 1

    # 2. Đọc TKB Ngắn hạn tháng 12/2026 — CHỈ LẤY GIẢNG VIÊN TRONG BIÊN CHẾ RIKKEI EDUCATION
    teachers: dict[str, dict[str, Any]] = {}
    class_dec: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def _ensure_t(name: str) -> dict[str, Any]:
        return teachers.setdefault(
            name,
            {
                "name": name,
                "skills": _skill_tags(name),
                "roles": set(),
                "days": {d: [] for d in DAYS},
                "ptitDays": {d: ptit_by_teacher.get(name, {}).get(d, []) for d in DAYS},
                "nhSessionsM": 0,
                "nhHoursM": 0.0,
                "nhSessionsW": 0,
                "nhHoursW": 0.0,
                "ptitSessionsW": ptit_sessions_w.get(name, 0),
                "ptitHoursW": ptit_hours_w.get(name, 0.0),
                "classes": set(),
                "activeModules": {},  # (cls, mod) -> info
                "endingSoon": [],
            },
        )

    # Đảm bảo các thầy biên chế chủ chốt (Java + JS/MD1-2) luôn hiện trong bảng kể cả khi tuần này đang trống lịch Ngắn hạn!
    for core_t in sorted(JAVA_GROUP | JS_MD12_PRIORITY):
        _ensure_t(core_t)

    for r in raw_rows[1:]:
        month_lbl = _norm(r[idx["Tháng học"]])
        dt_val = r[idx["Từ ngày"]]
        dt_iso = dt_val.strftime("%Y-%m-%d") if isinstance(dt_val, datetime) else (dt_val.isoformat() if isinstance(dt_val, date) else _norm(dt_val)[:10])
        if month_lbl != "Tháng 12/2026" and not dt_iso.startswith("2026-12"):
            continue
        cls = _norm(r[idx["Mã lớp"]])
        if not cls:
            continue

        dow = _norm(r[idx["Thứ"]])
        slot = _norm(r[idx["Ca học"]])
        mod = _norm(r[idx["Môn học/ Module"]]) or "Chung"
        prog = _norm(r[idx["Tiến độ đào tạo"]])
        room = _norm(r[idx["Giảng đường"]])
        hrs = _parse_hours(slot)
        in_week = WEEK_FROM <= dt_iso <= WEEK_TO

        gvs = _split_names(r[idx["Giảng viên"]]) or _split_names(r[idx["Giảng viên của lớp"]])
        mts = _split_names(r[idx["Mentor hỗ trợ"]])

        class_dec[cls].append(
            {"date": dt_iso, "dow": dow, "slot": slot, "mod": mod, "prog": prog, "room": room, "gvs": gvs, "mts": mts}
        )

        pairs = [(g, "GV chính") for g in gvs] + [(m, "Mentor") for m in mts if m not in gvs]
        for person_raw, role in pairs:
            canon = inhouse_low.get(person_raw.lower())
            if not canon:
                continue  # LOẠI SẠCH MENTOR NGOÀI!
            rec = _ensure_t(canon)
            rec["roles"].add(role)
            rec["classes"].add(cls)
            rec["nhSessionsM"] += 1
            rec["nhHoursM"] = round(rec["nhHoursM"] + hrs, 1)
            if in_week:
                rec["nhSessionsW"] += 1
                rec["nhHoursW"] = round(rec["nhHoursW"] + hrs, 1)

            mod_end = mod_end_map.get((cls, mod), dt_iso)
            cls_end = class_end_map.get(cls, mod_end)
            rem_cnt = mod_rem_map.get((cls, mod), 0)
            rec["activeModules"][(cls, mod)] = {
                "class": cls,
                "mod": mod,
                "modEnd": mod_end,
                "modEndVn": _fmt_vn_date(mod_end),
                "classEndVn": _fmt_vn_date(cls_end),
                "remaining": rem_cnt,
                "endingInDec": mod_end <= "2026-12-31",
            }
            if dow in rec["days"]:
                key_label = f"{cls}|{mod}|{slot}|{role}"
                if not any(x["key"] == key_label for x in rec["days"][dow]):
                    rec["days"][dow].append(
                        {
                            "key": key_label,
                            "class": cls,
                            "mod": mod,
                            "slot": slot,
                            "role": role,
                            "modEnd": mod_end,
                            "modEndVn": _fmt_vn_date(mod_end),
                            "endingInDec": mod_end <= "2026-12-31",
                        }
                    )

    # 3. Xác định 5 lớp thiếu GV & các lớp biên chế sắp kết thúc Module
    missing_gv_classes: list[dict[str, Any]] = []
    ending_classes: list[dict[str, Any]] = []
    for cls, slist in sorted(class_dec.items()):
        slist.sort(key=lambda x: x["date"])
        gvs_all = sorted({g for s in slist for g in s["gvs"]})
        gvs_inhouse = [inhouse_low[g.lower()] for g in gvs_all if g.lower() in inhouse_low]
        mods = sorted({s["mod"] for s in slist if s["mod"]})
        dows = sorted({s["dow"] for s in slist if s["dow"]}, key=lambda d: DAYS.index(d) if d in DAYS else 9)
        slot_main = next((s["slot"] for s in slist if s["slot"]), "19:00 - 22:00")
        progs = [s["prog"] for s in slist if s["prog"]]
        last_dt = slist[-1]["date"]
        last_prog = (progs[-1] if progs else "").lower()

        if not gvs_all:
            missing_gv_classes.append(
                {
                    "class": cls,
                    "mods": ", ".join(mods) or "—",
                    "days": dows,
                    "slot": slot_main,
                    "startDate": _fmt_vn_date(slist[0]["date"]),
                    "sessionsDec": len(slist),
                }
            )
        # Lớp của thầy biên chế có Module kết thúc trong tháng 12 hoặc đầu tháng 1/2027
        if gvs_inhouse:
            cur_mod = slist[-1]["mod"]
            m_end = mod_end_map.get((cls, cur_mod), last_dt)
            if m_end <= "2027-01-15" or any(k in last_prog for k in ("thi", "bảo vệ", "final", "ojt", "cuối")):
                ending_classes.append(
                    {
                        "class": cls,
                        "gv": ", ".join(gvs_inhouse),
                        "mods": cur_mod,
                        "days": dows,
                        "slot": slot_main,
                        "endDate": _fmt_vn_date(m_end),
                        "endIso": m_end,
                        "endLabel": progs[-1] if progs else "Kết thúc MD",
                    }
                )
                for g in gvs_inhouse:
                    if g in teachers:
                        teachers[g]["endingSoon"].append(f"{cls} ({cur_mod} · xong {_fmt_vn_date(m_end)[:5]})")

    ending_classes.sort(key=lambda x: x["endIso"])

    teacher_list: list[dict[str, Any]] = []
    for rec in teachers.values():
        tot_w_h = round(rec["nhHoursW"] + rec["ptitHoursW"], 1)
        tot_w_s = rec["nhSessionsW"] + rec["ptitSessionsW"]
        busy_days = [d for d in DAYS if rec["days"][d]]
        free_evenings = [d for d in DAYS[:5] if not rec["days"][d]]
        mods_list = sorted(rec["activeModules"].values(), key=lambda m: (m["modEnd"], m["class"]))
        teacher_list.append(
            {
                "name": rec["name"],
                "skills": rec["skills"],
                "roles": sorted(rec["roles"]) or ["GV biên chế (chưa xếp lớp NH)"],
                "days": rec["days"],
                "ptitDays": rec["ptitDays"],
                "nhSessionsM": rec["nhSessionsM"],
                "nhHoursM": rec["nhHoursM"],
                "nhSessionsW": rec["nhSessionsW"],
                "nhHoursW": rec["nhHoursW"],
                "ptitSessionsW": rec["ptitSessionsW"],
                "ptitHoursW": rec["ptitHoursW"],
                "totalWeekSessions": tot_w_s,
                "totalWeekHours": tot_w_h,
                "busyDays": busy_days,
                "freeEvenings": free_evenings,
                "classes": sorted(rec["classes"]),
                "activeModules": mods_list,
                "endingSoon": sorted(set(rec["endingSoon"])),
            }
        )
    teacher_list.sort(key=lambda x: (-x["nhSessionsM"], -x["totalWeekHours"], x["name"]))

    return {
        "updatedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "weekLabel": "14/12 – 20/12/2026",
        "days": DAYS,
        "teachers": teacher_list,
        "missingGvClasses": missing_gv_classes,
        "endingClasses": ending_classes,
    }


def build_html() -> Path:
    data = collect_scheduler_data()
    data_js = json.dumps(data, ensure_ascii=False)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)

    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Điều phối Lịch dạy &amp; Phân công GV Hệ Ngắn hạn — QLĐT Ops Studio</title>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<style>
:root {{ --bg:#F8FAFC; --card:#fff; --ink:#0F172A; --muted:#64748B; --line:#E2E8F0; --crimson:#BC2228; --green:#15803D; --amber:#D97706; --blue:#2563EB; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family:'Be Vietnam Pro',sans-serif; background:var(--bg); color:var(--ink); }}
.topbar {{ background:#fff; border-bottom:2px solid var(--crimson); position:sticky; top:0; z-index:40; }}
.topbar-in {{ max-width:1380px; margin:0 auto; padding:12px 22px; display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }}
.topbar h1 {{ margin:0; font-size:18px; color:var(--crimson); }}
.topbar .sub {{ font-size:12px; color:var(--muted); margin-top:2px; }}
.btn {{ display:inline-flex; align-items:center; gap:6px; padding:7px 13px; border-radius:8px; font-size:12.5px; font-weight:600; text-decoration:none; border:1px solid var(--line); background:#fff; color:var(--ink); cursor:pointer; }}
.btn:hover {{ border-color:var(--crimson); color:var(--crimson); }}
.wrap {{ max-width:1380px; margin:0 auto; padding:20px 22px 48px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:18px 20px; margin-bottom:18px; }}
.card h2 {{ margin:0 0 4px; font-size:16px; }}
.card .desc {{ margin:0 0 14px; font-size:12.5px; color:var(--muted); }}
.finder-bar {{ display:flex; gap:12px; flex-wrap:wrap; align-items:flex-end; background:#F8FAFC; border:1px solid var(--line); padding:14px; border-radius:12px; margin-bottom:14px; }}
.fld label {{ display:block; font-size:11.5px; font-weight:700; color:#475569; text-transform:uppercase; margin-bottom:5px; }}
select {{ padding:8px 12px; border:1px solid #CBD5E1; border-radius:8px; font-family:inherit; font-size:13px; background:#fff; }}
.day-checks {{ display:flex; gap:6px; flex-wrap:wrap; }}
.day-chip {{ display:inline-flex; align-items:center; gap:5px; padding:6px 10px; border-radius:8px; border:1px solid #CBD5E1; background:#fff; font-size:12.5px; font-weight:600; cursor:pointer; user-select:none; }}
.day-chip.on {{ background:var(--crimson); color:#fff; border-color:var(--crimson); }}
.rec-grid {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }}
@media (max-width:980px) {{ .rec-grid {{ grid-template-columns:1fr; }} }}
.rec-card {{ border:1px solid var(--line); border-radius:12px; padding:13px 15px; background:#fff; border-left:4px solid #15803D; }}
.rec-card.fallback {{ border-left-color:#2563EB; }}
.rec-card.soon {{ border-left-color:#D97706; }}
.rec-card.busy {{ border-left-color:#DC2626; opacity:.75; }}
.rec-top {{ display:flex; justify-content:space-between; align-items:center; gap:8px; }}
.rec-name {{ font-weight:700; font-size:14.5px; }}
.pill {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:700; }}
.p-green {{ background:#DCFCE7; color:#15803D; }}
.p-blue {{ background:#EFF6FF; color:#1D4ED8; }}
.p-amber {{ background:#FEF3C7; color:#B45309; }}
.p-red {{ background:#FEE2E2; color:#B91C1C; }}
.p-gray {{ background:#F1F5F9; color:#475569; }}
.rec-meta {{ font-size:12px; color:#475569; margin-top:6px; line-height:1.5; }}
.tabs {{ display:flex; gap:6px; flex-wrap:wrap; margin-bottom:12px; }}
.tab-btn {{ border:1px solid var(--line); background:#fff; padding:6px 12px; border-radius:8px; font-size:12.5px; font-weight:600; color:#334155; cursor:pointer; }}
.tab-btn.active {{ background:var(--crimson); color:#fff; border-color:var(--crimson); }}
.tbl-wrap {{ overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; font-size:12.5px; }}
th, td {{ padding:8px 9px; border:1px solid #E2E8F0; vertical-align:top; }}
th {{ background:#F8FAFC; color:#334155; font-size:11.5px; text-transform:uppercase; text-align:center; }}
.slot-gv {{ background:#DCFCE7; color:#14532D; border-radius:6px; padding:4px 6px; margin-bottom:4px; font-size:11.5px; font-weight:600; }}
.slot-mt {{ background:#FEF3C7; color:#78350F; border-radius:6px; padding:4px 6px; margin-bottom:4px; font-size:11.5px; font-weight:600; }}
.slot-pt {{ background:#DBEAFE; color:#1E3A8A; border-radius:6px; padding:3px 6px; margin-bottom:4px; font-size:11px; }}
.slot-free {{ color:#94A3B8; font-size:11.5px; text-align:center; padding:8px 0; }}
.grid-2 {{ display:grid; grid-template-columns:repeat(2,1fr); gap:16px; }}
@media (max-width:980px) {{ .grid-2 {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-in">
    <div>
      <h1>Điều phối Lịch dạy &amp; Phân công GV Biên chế Rikkei Education (Hệ Ngắn hạn)</h1>
      <div class="sub">Chỉ tính Giảng viên trong biên chế Rikkei Education (đã loại sạch Mentor ngoài) · Hiện rõ Module đang dạy &amp; Dự kiến ngày kết thúc · Tuần {data['weekLabel']}</div>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <a class="btn" href="../index.html">← Về QLĐT Ops Studio</a>
      <a class="btn" href="timesheet_shortterm_dashboard.html">Sang Chấm công Ngắn hạn</a>
    </div>
  </div>
</header>

<main class="wrap">
  <!-- KHỐI 1: BỘ LỌC GỢI Ý PHÂN CÔNG 3 GIÂY -->
  <section class="card">
    <h2>1. Gợi ý Phân công Nhanh (Khi có Lớp mới hoặc Chuyển Module)</h2>
    <p class="desc">Chọn loại lớp &amp; các thứ dự kiến dạy buổi tối — hệ thống tự loại trùng ca, kiểm tra tải 2 hệ (gồm cả PTIT ban ngày) và áp dụng quy tắc ưu tiên san tải MD1–MD2 sang nhóm JS (Quý · Bách · Phước · Minh · Đức).</p>
    <div class="finder-bar">
      <div class="fld">
        <label>Loại lớp / Module cần xếp</label>
        <select id="selTrack">
          <option value="MD12">Module nền tảng MD1 – MD2 (Ưu tiên JS khi Java full)</option>
          <option value="JAVA">Java chuyên sâu MD3+ (Bình · Hưởng · Hùng · Hải · Cao · Phước)</option>
          <option value="JS_MD12">JS / Frontend (Quý · Bách · Phước · Minh · Tuấn · Hai · An · Dương)</option>
          <option value="BRSE">BRSE (Quý · Bình · Hùng · Phước · Bách · Chinh)</option>
          <option value="AI">AI / LMS (Cường · Ngọc)</option>
        </select>
      </div>
      <div class="fld">
        <label>Các thứ dự kiến dạy (bấm để chọn/bỏ)</label>
        <div class="day-checks" id="dayChecks"></div>
      </div>
    </div>
    <div class="rec-grid" id="recGrid"></div>
  </section>

  <!-- KHỐI 2: MA TRẬN TOÀN CẢNH LỊCH DẠY TUẦN -->
  <section class="card">
    <h2>2. Ma trận Toàn cảnh Lịch dạy trong Tuần ({data['weekLabel']})</h2>
    <p class="desc">Màu sắc: <span class="pill p-green">GV chính Ngắn hạn (Tối)</span> · <span class="pill p-amber">Mentor hỗ trợ (Tối)</span> · <span class="pill p-blue">Ca PTIT ban ngày (để tránh quá tải)</span> · Ô trống = Sẵn sàng xếp lớp.</p>
    <div class="tabs" id="groupTabs">
      <button type="button" class="tab-btn active" data-g="ALL">Tất cả GV Biên chế</button>
      <button type="button" class="tab-btn" data-g="JAVA">Nhóm Java (6 thầy)</button>
      <button type="button" class="tab-btn" data-g="JS_MD12">Nhóm JS / Dự phòng MD1–2</button>
      <button type="button" class="tab-btn" data-g="BRSE">Nhóm BRSE</button>
      <button type="button" class="tab-btn" data-g="AI">Nhóm AI</button>
    </div>
    <div class="tbl-wrap">
      <table>
        <thead>
          <tr>
            <th style="width:175px;">GV Biên chế Rikkei</th>
            <th>Thứ 2</th><th>Thứ 3</th><th>Thứ 4</th><th>Thứ 5</th><th>Thứ 6</th><th>Thứ 7</th><th>CN</th>
            <th style="width:235px;">Module đang triển khai &amp; Dự kiến kết thúc</th>
          </tr>
        </thead>
        <tbody id="matrixBody"></tbody>
      </table>
    </div>
  </section>

  <!-- KHỐI 3: 5 LỚP TRỐNG GV & 9 LỚP SẮP BẢO VỆ / KẾT THÚC MODULE -->
  <section class="grid-2">
    <div class="card">
      <h2>3a. 5 Lớp Ngắn hạn Đang Trống GV (Tháng 12)</h2>
      <p class="desc">Cần gán giảng viên ngay trước khi chạy buổi tiếp theo / khai giảng.</p>
      <table>
        <thead><tr><th>Mã lớp</th><th>Module</th><th>Lịch (Thứ)</th><th>Bắt đầu</th><th>Gợi ý nhanh</th></tr></thead>
        <tbody id="missingBody"></tbody>
      </table>
    </div>

    <div class="card">
      <h2>3b. 9 Lớp Sắp Bảo vệ / Kết thúc Module (Sắp trống lịch)</h2>
      <p class="desc">Nguồn công suất sắp giải phóng cuối tháng 12 để đặt lịch lớp mới đầu tháng 1/2027.</p>
      <table>
        <thead><tr><th>Mã lớp</th><th>GV hiện tại</th><th>Lịch sắp trống</th><th>Ngày xong</th><th>Mốc</th></tr></thead>
        <tbody id="endingBody"></tbody>
      </table>
    </div>
  </section>
</main>

<script>
const DATA = {data_js};
let selectedDays = ['Thứ 2', 'Thứ 4'];
let curGroup = 'ALL';

function initDayChips() {{
  const box = document.getElementById('dayChecks');
  box.innerHTML = DATA.days.map(d =>
    `<span class="day-chip ${{selectedDays.includes(d) ? 'on' : ''}}" data-d="${{d}}">${{d}}</span>`
  ).join('');
  box.querySelectorAll('.day-chip').forEach(el => {{
    el.addEventListener('click', () => {{
      const d = el.dataset.d;
      if (selectedDays.includes(d)) selectedDays = selectedDays.filter(x => x !== d);
      else selectedDays.push(d);
      el.classList.toggle('on');
      renderRecommendations();
    }});
  }});
}}

function suggestForClass(clsName, mods, daysArr) {{
  const up = (clsName + ' ' + mods).toUpperCase();
  const track = (up.includes('MD01') || up.includes('MD02') || up.includes('MODULE 01') || up.includes('MODULE 1')) ? 'MD12'
    : (up.includes('EMB') || up.includes('AIE') ? 'AI_EMB' : (up.includes('BRSE') ? 'BRSE' : 'JAVA'));
  const cands = scoreTeachers(track, daysArr).filter(c => c.conflicts.length === 0 && c.t.totalWeekHours < 30);
  return cands.slice(0, 2).map(c => c.t.name).join(', ') || 'Cần điều phối thêm';
}}

function scoreTeachers(track, daysArr) {{
  return DATA.teachers.map(t => {{
    const conflicts = daysArr.filter(d => (t.days[d] || []).length > 0);
    const isJava = t.skills.includes('JAVA');
    const isJs = t.skills.includes('JS_MD12');
    const isMatch = track === 'MD12' ? true : t.skills.includes(track);
    let tier = 9, badge = 'Khác', cls = 'rec-card', pCls = 'p-gray';
    if (!isMatch) return null;

    if (conflicts.length > 0) {{
      tier = 4; badge = 'Trùng lịch (' + conflicts.join(', ') + ')'; cls = 'rec-card busy'; pCls = 'p-red';
    }} else if (t.totalWeekHours >= 30) {{
      tier = 3; badge = 'Quá tải (' + t.totalWeekHours + 'h/tuần)'; cls = 'rec-card busy'; pCls = 'p-red';
    }} else if (track === 'MD12' && isJs) {{
      tier = 0; badge = 'Ưu tiên san tải MD1–2 (Nhóm JS)'; cls = 'rec-card fallback'; pCls = 'p-blue';
    }} else if (t.endingSoon.length > 0) {{
      tier = 1; badge = 'Khả dụng + Sắp trống thêm lịch'; cls = 'rec-card soon'; pCls = 'p-amber';
    }} else {{
      tier = 1; badge = 'Phù hợp nhất (Trống 100%)'; cls = 'rec-card'; pCls = 'p-green';
    }}
    return {{ t, tier, badge, cls, pCls, conflicts }};
  }}).filter(Boolean).sort((a, b) => a.tier - b.tier || a.t.totalWeekHours - b.t.totalWeekHours || a.t.nhSessionsM - b.t.nhSessionsM);
}}

function renderRecommendations() {{
  const track = document.getElementById('selTrack').value;
  const ranked = scoreTeachers(track, selectedDays).slice(0, 9);
  document.getElementById('recGrid').innerHTML = ranked.map(item => {{
    const t = item.t;
    const ptitNote = t.ptitHoursW > 0 ? ` · PTIT ban ngày: <b>${{t.ptitHoursW}}h</b>` : '';
    const endNote = t.endingSoon.length ? `<br><span style="color:#B45309;">⏳ Sắp xong: ${{t.endingSoon.join('; ')}}</span>` : '';
    return `<div class="${{item.cls}}">
      <div class="rec-top">
        <span class="rec-name">${{t.name}}</span>
        <span class="pill ${{item.pCls}}">${{item.badge}}</span>
      </div>
      <div class="rec-meta">
        Tải tuần này: <b>${{t.totalWeekSessions}} buổi (${{t.totalWeekHours}}h)</b>${{ptitNote}} · T12 NH: <b>${{t.nhSessionsM}} buổi</b><br>
        Tối còn trống (T2–T6): <b>${{t.freeEvenings.join(', ') || 'Kín T2–T6'}}</b>${{endNote}}
      </div>
    </div>`;
  }}).join('');
}}

function renderMatrix() {{
  const rows = DATA.teachers.filter(t => curGroup === 'ALL' || t.skills.includes(curGroup));
  document.getElementById('matrixBody').innerHTML = rows.map(t => {{
    const skillBadges = t.skills.map(s => `<span class="pill p-gray" style="margin-right:3px;">${{s === 'JS_MD12' ? 'JS/MD1-2' : s}}</span>`).join('');
    const tds = DATA.days.map(d => {{
      const nh = (t.days[d] || []).map(x => {{
        const endStyle = x.endingInDec ? 'color:#B45309;font-weight:700;' : 'color:#475569;';
        return `<div class="${{x.role === 'Mentor' ? 'slot-mt' : 'slot-gv'}}">${{x.role === 'Mentor' ? '[MT] ' : ''}}${{x.class}} · <b>${{x.mod}}</b><br><span style="font-weight:400;">${{x.slot}}</span><br><span style="font-size:10.5px;${{endStyle}}">Xong MD: ${{x.modEndVn.slice(0,5)}}</span></div>`;
      }}).join('');
      const pt = (t.ptitDays[d] || []).length ? `<div class="slot-pt">PTIT: ${{t.ptitDays[d].length}} ca ngày</div>` : '';
      return `<td>${{(nh || pt) ? (pt + nh) : '<div class="slot-free">Trống</div>'}}</td>`;
    }}).join('');
    const loadCls = t.totalWeekHours >= 30 ? 'p-red' : (t.totalWeekHours >= 20 ? 'p-amber' : 'p-green');
    const modRows = (t.activeModules || []).length
      ? t.activeModules.map(m => {{
          const tagCls = m.endingInDec ? 'p-amber' : 'p-gray';
          return `<div style="margin-bottom:5px;padding-bottom:4px;border-bottom:1px dashed #E2E8F0;font-size:11.5px;line-height:1.35;">
            <b>${{m.class}}</b> · <span class="pill ${{tagCls}}">${{m.mod}}</span><br>
            Dự kiến xong: <b>${{m.modEndVn}}</b> <span style="color:#64748B;">(còn ${{m.remaining}}b)</span>
          </div>`;
        }}).join('')
      : '<div style="font-size:11.5px;color:#15803D;font-weight:600;">Đang trống lớp Ngắn hạn — Sẵn sàng nhận lớp mới</div>';
    return `<tr>
      <td><strong>${{t.name}}</strong><div style="margin-top:4px;">${{skillBadges}}</div><div style="margin-top:5px;"><span class="pill ${{loadCls}}">${{t.totalWeekSessions}}b / ${{t.totalWeekHours}}h tuần</span></div></td>
      ${{tds}}
      <td>${{modRows}}</td>
    </tr>`;
  }}).join('');
}}

function renderActionTables() {{
  document.getElementById('missingBody').innerHTML = DATA.missingGvClasses.map(c =>
    `<tr><td><strong>${{c.class}}</strong></td><td>${{c.mods}}</td><td>${{c.days.join(', ')}} (${{c.slot}})</td><td>${{c.startDate}}</td><td><span class="pill p-blue">${{suggestForClass(c.class, c.mods, c.days)}}</span></td></tr>`
  ).join('');
  document.getElementById('endingBody').innerHTML = DATA.endingClasses.map(c =>
    `<tr><td><strong>${{c.class}}</strong></td><td>${{c.gv}}</td><td>${{c.days.join(', ')}} (${{c.slot}})</td><td>${{c.endDate}}</td><td><span class="pill p-amber">${{c.endLabel}}</span></td></tr>`
  ).join('');
}}

document.getElementById('selTrack').addEventListener('change', renderRecommendations);
document.querySelectorAll('#groupTabs .tab-btn').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('#groupTabs .tab-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    curGroup = btn.dataset.g;
    renderMatrix();
  }});
}});

initDayChips();
renderRecommendations();
renderMatrix();
renderActionTables();
</script>
</body>
</html>"""
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    return OUT_HTML


if __name__ == "__main__":
    p = build_html()
    print(f"OK SCHEDULER: {p} ({p.stat().st_size:,} bytes)")
