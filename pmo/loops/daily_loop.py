"""DAILY BOUNDED LOOP — BÁO CÁO CHỈ SỐ VẬN HÀNH & ĐIỀU PHỐI CÔNG VIỆC (CHUẨN FORM NHÓM AI-REPORT).

Chu trình tự động (chạy lúc 12:10 & 16:15 T2–T6 qua Windows Task Scheduler, 0 Token AI):
1. Quét dữ liệu LMS trực tiếp (READ-ONLY) cho 20 lớp KS25–KS26 hiện hành -> cập nhật `daily_metrics_history.json`.
2. Tính lại Cảnh báo sớm & Dự báo qua môn v2 (`ptit_risk`) và dựng lại 3 Cổng Báo cáo + Bảng AI-Report HTML.
3. Chạy Harness Gate (`pytest tests/regression/test_portals_and_forecast_v2.py`).
4. Chỉ gửi Lark Interactive Card vào nhóm AI-Report khi CÓ DỮ LIỆU MỚI (Change-Detection, hoặc truyền `--force`),
   theo đúng bố cục chuẩn ảnh mẫu:
   BÁO CÁO CHỈ SỐ VẬN HÀNH & ĐIỀU PHỐI CÔNG VIỆC (dd/MM)
   1. Chỉ số học tập
      a. KS25 (CNTT · QTKD — cảnh báo ngắn + bảng chỉ số)
      b. KS26 (CNTT · QTKD — cảnh báo ngắn + bảng chỉ số)
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import subprocess
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pmo.config import ROOT
from pmo.connectors import lms
from pmo.executive_brief import build_executive_brief
from pmo.metrics.lms_fe import assign_badge, calc_all_metrics
from pmo.metrics.ptit_risk import build_ptit_risk_forecast
from pmo.overview_builder import build_overview_portal
from pmo.ptit_portal_builder import build_ptit_portal
from pmo.shortterm_portal_builder import build_shortterm_portal

DAILY_HIST = ROOT / "data" / "processed" / "daily_metrics_history.json"
BASELINE_LOCK_FILE = ROOT / "config" / "pass_forecast_baseline_lock.json"
ACTIVE_MAP_CACHE = ROOT / "data" / "processed" / "active_20_course_classes.json"
ACTIVE_KS26_LANG_CACHE = ROOT / "data" / "processed" / "active_ks26_lang_course_classes.json"
LAST_HASH_FILE = ROOT / "data" / "processed" / "last_lark_report_hash.json"
SUBMISSION_HOURS_FILE = ROOT / "data" / "processed" / "khung_gio_nop_bai_ks25_ks26.json"
AI_REPORT_HTML = ROOT / "output" / "01_rikkei_bi" / "05_Bang_Chi_So_Sau_Diem_Danh_AI_Report.html"


def _load_dotenv() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def _resolve_active_20_course_classes() -> list[dict[str, Any]]:
    """Ánh xạ 20 lớp KS25–KS26 hiện hành sang courseClassId (cache 1 lần để các lần quét sau chỉ mất ~6s)."""
    hist = json.loads(DAILY_HIST.read_text(encoding="utf-8")) if DAILY_HIST.exists() else {}
    dates = sorted(hist.keys())
    latest = hist.get(dates[-1], {}) if dates else {}

    cached: dict[str, dict[str, Any]] = {}
    if ACTIVE_MAP_CACHE.exists():
        try:
            for item in json.loads(ACTIVE_MAP_CACHE.read_text(encoding="utf-8")):
                cached[f"{item['className']}|{item['courseCode']}"] = item
        except Exception:
            cached = {}

    resolved: list[dict[str, Any]] = []
    dirty = False
    for key, r in sorted(latest.items()):
        if not isinstance(r, dict):
            continue
        if key in cached and cached[key].get("courseClassId"):
            resolved.append(cached[key])
            continue
        cls_name = r["className"]
        ccode = r["courseCode"]
        found = lms.call_tool("lms_find_classes", {"search": cls_name, "limit": 10}).get("items", [])
        exact = next((c for c in found if c.get("name") == cls_name), None)
        if not exact:
            continue
        ccs = lms.call_tool("lms_list_course_classes", {"classId": exact["id"]})
        cc_list = ccs.get("items", []) if isinstance(ccs, dict) else ccs
        chosen = next((c for c in cc_list if c.get("courseCode") == ccode), None)
        if not chosen:
            continue
        entry = {
            "cohort": r["cohort"],
            "block": r["block"],
            "className": cls_name,
            "classId": exact["id"],
            "courseCode": ccode,
            "courseName": chosen.get("courseName") or r.get("courseName", ""),
            "courseClassId": chosen["courseClassId"],
            "lecturer": chosen.get("teacherName") or r.get("lecturer", ""),
        }
        resolved.append(entry)
        dirty = True

    if dirty or not ACTIVE_MAP_CACHE.exists():
        ACTIVE_MAP_CACHE.parent.mkdir(parents=True, exist_ok=True)
        ACTIVE_MAP_CACHE.write_text(json.dumps(resolved, ensure_ascii=False, indent=2), encoding="utf-8")
    return resolved


def _resolve_ks26_lang_course_classes(active_20: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ánh xạ các lớp Ngoại ngữ KS26 đang học song song (Tiếng Nhật JPN105-K26 & Basic Listening ENG205-K26, loại Jaxtina)."""
    if ACTIVE_KS26_LANG_CACHE.exists():
        try:
            cached = json.loads(ACTIVE_KS26_LANG_CACHE.read_text(encoding="utf-8"))
            if isinstance(cached, list) and len(cached) >= 8:
                return cached
        except Exception:
            pass

    resolved: list[dict[str, Any]] = []
    ks26_classes = [x for x in active_20 if x.get("cohort") == "KS26" and x.get("classId")]
    for item in sorted(ks26_classes, key=lambda r: r["className"]):
        ccs = lms.call_tool("lms_list_course_classes", {"classId": item["classId"]})
        cc_list = ccs.get("items", []) if isinstance(ccs, dict) else ccs
        for c in cc_list:
            ccode = str(c.get("courseCode") or "").upper()
            cname_c = str(c.get("courseName") or "")
            if "JAXTINA" in cname_c.upper():
                continue
            if ccode.startswith("JPN105") or ccode.startswith("ENG205") or "LISTENING" in cname_c.upper() or "TIẾNG NHẬT" in cname_c.upper():
                resolved.append({
                    "cohort": "KS26",
                    "block": "NGOAI_NGU",
                    "className": item["className"],
                    "classId": item["classId"],
                    "courseCode": c.get("courseCode") or ccode,
                    "courseName": cname_c,
                    "courseClassId": c["courseClassId"],
                    "lecturer": c.get("teacherName") or "",
                })
    if resolved:
        ACTIVE_KS26_LANG_CACHE.parent.mkdir(parents=True, exist_ok=True)
        ACTIVE_KS26_LANG_CACHE.write_text(json.dumps(resolved, ensure_ascii=False, indent=2), encoding="utf-8")
    return resolved


def fetch_live_lms_daily_metrics(target_date: str | None = None) -> tuple[str, int]:
    """Quét trực tiếp (READ-ONLY) chỉ số 20 lớp chuyên môn KS25–KS26 + 9 lớp Ngoại ngữ KS26 từ LMS."""
    today_iso = target_date or date.today().isoformat()
    active_20 = _resolve_active_20_course_classes()
    lang_ks26 = _resolve_ks26_lang_course_classes(active_20)
    hist = json.loads(DAILY_HIST.read_text(encoding="utf-8")) if DAILY_HIST.exists() else {}

    snap: dict[str, dict[str, Any]] = {}
    ks26_cntt_live: dict[str, dict[str, Any]] = {}
    ks25_live: dict[str, dict[str, Any]] = {}
    for item in active_20 + lang_ks26:
        st = lms.call_tool("lms_course_class_statistics", {"courseClassId": item["courseClassId"]})
        students = st.get("students") or []
        total = len(students)
        if total == 0:
            continue
        if item["cohort"] == "KS26" and item["block"] == "CNTT":
            ks26_cntt_live[item["className"]] = {
                "className": item["className"],
                "classId": item["classId"],
                "courseClassId": item["courseClassId"],
                "courseCode": item["courseCode"],
                "courseName": item["courseName"],
                "studentCount": total,
                "students": students,
            }
        elif item["cohort"] == "KS25" and item["block"] in ("CNTT", "QTKD"):
            ks25_live[item["className"]] = {
                "className": item["className"],
                "classId": item["classId"],
                "courseClassId": item["courseClassId"],
                "courseCode": item["courseCode"],
                "courseName": item["courseName"],
                "studentCount": total,
                "students": students,
            }
        metrics = calc_all_metrics(students)
        elig = sum(
            1
            for s in students
            if ((s.get("learning") or {}).get("rpoint") or {}).get("examEligible") is True
        )
        cc_pct = round(float(metrics["cc"]["percent"]), 1)
        bt_pct = round(float(metrics["bt"]["percent"]), 1)
        el_pct = round(float(metrics["el"]["percent"]), 1)
        elig_pct = round((elig / total) * 100.0, 1)
        badge = assign_badge(metrics)["badge"]

        key = f"{item['className']}|{item['courseCode']}"
        snap[key] = {
            "cohort": item["cohort"],
            "block": item["block"],
            "className": item["className"],
            "courseCode": item["courseCode"],
            "courseName": item["courseName"],
            "lecturer": item["lecturer"],
            "total": total,
            "elig": elig,
            "eligPct": elig_pct,
            "cc": cc_pct,
            "bt": bt_pct,
            "el": el_pct,
            "badge": badge,
        }

    hist[today_iso] = snap
    DAILY_HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
    if ks26_cntt_live:
        ks26_out = ROOT / "data" / "processed" / "ks26_cntt_live_students.json"
        ks26_out.write_text(
            json.dumps(
                {"fetchedAt": datetime.now().isoformat(), "classes": ks26_cntt_live},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    if ks25_live:
        ks25_out = ROOT / "data" / "processed" / "ks25_live_students.json"
        ks25_out.write_text(
            json.dumps(
                {"fetchedAt": datetime.now().isoformat(), "classes": ks25_live},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    return today_iso, len(snap)


def _compute_snapshot_hash(snap_cur: str, groups: dict[str, list[dict[str, Any]]]) -> str:
    compact = {
        "date": snap_cur,
        "rows": [
            (r["className"], r["courseCode"], r["total"], r["elig"], r["cc"], r["bt"], r["el"])
            for gk in ("KS25_CNTT", "KS25_QTKD", "KS26_CNTT", "KS26_QTKD", "KS26_NGOAI_NGU")
            for r in groups.get(gk, [])
        ],
    }
    return hashlib.sha256(json.dumps(compact, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _has_new_data(cur_hash: str) -> bool:
    if not LAST_HASH_FILE.exists():
        return True
    try:
        prev = json.loads(LAST_HASH_FILE.read_text(encoding="utf-8"))
        return prev.get("hash") != cur_hash
    except Exception:
        return True


def _save_sent_hash(cur_hash: str, snap_cur: str) -> None:
    LAST_HASH_FILE.parent.mkdir(parents=True, exist_ok=True)
    LAST_HASH_FILE.write_text(
        json.dumps({"hash": cur_hash, "date": snap_cur, "sentAt": datetime.now().isoformat()}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _load_grouped_rows() -> tuple[str, str | None, dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    hist = json.loads(DAILY_HIST.read_text(encoding="utf-8")) if DAILY_HIST.exists() else {}
    lock_map = json.loads(BASELINE_LOCK_FILE.read_text(encoding="utf-8")) if BASELINE_LOCK_FILE.exists() else {}
    dates = sorted(hist.keys())
    snap_cur = dates[-1] if dates else "N/A"
    snap_prev = dates[-2] if len(dates) >= 2 else None

    cur_map = hist.get(snap_cur, {}) if isinstance(hist.get(snap_cur), dict) else {}
    prev_map = hist.get(snap_prev, {}) if snap_prev and isinstance(hist.get(snap_prev), dict) else {}

    groups: dict[str, list[dict[str, Any]]] = {
        "KS25_CNTT": [],
        "KS25_QTKD": [],
        "KS26_CNTT": [],
        "KS26_QTKD": [],
        "KS26_NGOAI_NGU": [],
    }
    raises: list[dict[str, Any]] = []

    for key, r in cur_map.items():
        if not isinstance(r, dict):
            continue
        prev = prev_map.get(key)
        cc = float(r.get("cc") or 0.0)
        bt = float(r.get("bt") or 0.0)
        el = float(r.get("el") or 0.0)
        elig_pct = float(r.get("eligPct") or 0.0)
        total = int(r.get("total") or 0)
        elig = int(r.get("elig") or 0)

        lock_rec = lock_map.get(key) if isinstance(lock_map.get(key), dict) else None
        locked_fc = float(lock_rec["lockedPassForecastPct"]) if lock_rec and lock_rec.get("lockedPassForecastPct") is not None else None
        fc_gap = round(elig_pct - locked_fc, 1) if locked_fc is not None else None

        d_cc = round(cc - float(prev["cc"]), 1) if prev and prev.get("cc") is not None else None
        d_bt = round(bt - float(prev["bt"]), 1) if prev and prev.get("bt") is not None else None
        d_el = round(el - float(prev["el"]), 1) if prev and prev.get("el") is not None else None

        mx = max(cc, bt)
        if mx > 20.0 or (fc_gap is not None and fc_gap < 0):
            status, sev = "Báo động", "red"
        elif mx >= 10.0 or el >= 15.0:
            status, sev = "Đôn đốc", "amber"
        else:
            status, sev = "Chuẩn mực", "green"

        reasons = []
        if fc_gap is not None and fc_gap < 0:
            reasons.append(f"Đủ ĐK ({elig_pct:.1f}%) tụt dưới Mốc Dự báo ({locked_fc:.1f}%)")
        if cc > 20.0:
            reasons.append(f"Vắng CC {cc:.1f}%" + (f" (▲+{d_cc:.1f}%)" if d_cc and d_cc > 0 else ""))
        elif d_cc is not None and d_cc >= 5.0:
            reasons.append(f"Vắng CC ▲+{d_cc:.1f}% ({cc:.1f}%)")
        if bt > 20.0:
            reasons.append(f"Thiếu BT {bt:.1f}%")
        elif d_bt is not None and d_bt >= 5.0:
            reasons.append(f"Thiếu BT ▲+{d_bt:.1f}% ({bt:.1f}%)")
        if el > 20.0:
            reasons.append(f"Trễ EL {el:.1f}%" + (f" (▲+{d_el:.1f}%)" if d_el and d_el > 0 else ""))
        elif d_el is not None and d_el >= 5.0:
            reasons.append(f"Trễ EL ▲+{d_el:.1f}% ({el:.1f}%)")

        row = {
            "cohort": r.get("cohort", ""),
            "block": r.get("block", ""),
            "className": r.get("className", ""),
            "courseCode": r.get("courseCode", ""),
            "courseName": r.get("courseName", ""),
            "lecturer": r.get("lecturer", ""),
            "total": total,
            "elig": elig,
            "eligPct": elig_pct,
            "lockedFc": locked_fc,
            "fcGap": fc_gap,
            "cc": cc,
            "bt": bt,
            "el": el,
            "d_cc": d_cc,
            "d_bt": d_bt,
            "d_el": d_el,
            "status": status,
            "sev": sev,
            "reasons": " · ".join(reasons),
        }

        gkey = f"{row['cohort']}_{row['block']}"
        if gkey in groups:
            groups[gkey].append(row)
        if reasons:
            raises.append(row)

    for gk in groups:
        groups[gk].sort(key=lambda x: (-x["cc"], -x["el"], x["className"]))
    raises.sort(key=lambda x: (-x["cc"], -x["el"], x["className"]))
    return snap_cur, snap_prev, groups, raises


def _fmt_metric_md(val: float, delta: float | None, warn_hi: float = 20.0, warn_mid: float = 10.0) -> str:
    d_str = ""
    if delta is not None and delta != 0:
        d_str = f" ▲+{delta:.1f}%" if delta > 0 else f" ▼{delta:.1f}%"
    txt = f"{val:.1f}%{d_str}"
    if val > warn_hi:
        return f"<font color='red'>**{txt}**</font>"
    if val >= warn_mid:
        return f"<font color='orange'>**{txt}**</font>"
    return f"<font color='green'>{txt}</font>"


def _col_cell(md: str, weight: int, align: str = "left") -> dict:
    return {
        "tag": "column",
        "width": "weighted",
        "weight": weight,
        "vertical_align": "center",
        "elements": [{"tag": "markdown", "content": md, "text_align": align}],
    }


def _build_block_section(block_label: str, rows: list[dict[str, Any]]) -> list[dict]:
    """Dựng 1 khối đúng form ảnh AI-Report: tên khối + dòng raise ngắn (nếu có) + bảng chỉ số."""
    if not rows:
        return []
    alerts = [r for r in rows if r["reasons"]]
    if alerts:
        bullets = "\n".join(
            f"• 🚨 **{r['className']}** (GV: {r['lecturer'] or '—'}): {r['reasons']} · Đủ ĐK **{r['eligPct']:.1f}%**"
            for r in alerts
        )
    else:
        bullets = "• 🟢 Các lớp trong khối đang duy trì ổn định, chưa phát sinh cảnh báo tăng cao."

    elems: list[dict] = [
        {"tag": "markdown", "content": f"**• {block_label}**\n{bullets}"},
        {
            "tag": "column_set",
            "flex_mode": "none",
            "background_style": "grey",
            "columns": [
                _col_cell("**Lớp & Môn hiện hành**", 3, "left"),
                _col_cell("**Sĩ số**", 1, "center"),
                _col_cell("**Vắng CC**", 2, "center"),
                _col_cell("**Thiếu BT**", 2, "center"),
                _col_cell("**Trễ EL**", 2, "center"),
                _col_cell("**Dự báo (Cố định)**", 2, "center"),
                _col_cell("**Đủ ĐK dự thi**", 2, "center"),
                _col_cell("**Trạng thái**", 2, "center"),
            ],
        },
    ]
    for r in rows:
        st_md = (
            "<font color='red'>**Báo động**</font>"
            if r["sev"] == "red"
            else ("<font color='orange'>**Đôn đốc**</font>" if r["sev"] == "amber" else "<font color='green'>Chuẩn mực</font>")
        )
        fc_val = r.get("lockedFc")
        fc_md = (
            f"<font color='red'>**{fc_val:.1f}%**</font>"
            if (fc_val is not None and fc_val < 70)
            else (f"<font color='orange'>**{fc_val:.1f}%**</font>" if (fc_val is not None and fc_val < 80) else (f"<font color='green'>**{fc_val:.1f}%**</font>" if fc_val is not None else "—"))
        )
        elig_md = (
            f"<font color='red'>**{r['eligPct']:.1f}%** ({r['elig']}/{r['total']})</font>"
            if (r["eligPct"] < 80 or (r.get("fcGap") is not None and r["fcGap"] < 0))
            else (f"<font color='orange'>**{r['eligPct']:.1f}%** ({r['elig']}/{r['total']})</font>" if r["eligPct"] < 90 else f"<font color='green'>**{r['eligPct']:.1f}%** ({r['elig']}/{r['total']})</font>")
        )
        elems.append(
            {
                "tag": "column_set",
                "flex_mode": "none",
                "columns": [
                    _col_cell(f"**{r['className']}**\n`{r['courseCode']}` · {r['lecturer']}", 3, "left"),
                    _col_cell(f"{r['total']}", 1, "center"),
                    _col_cell(_fmt_metric_md(r["cc"], r["d_cc"]), 2, "center"),
                    _col_cell(_fmt_metric_md(r["bt"], r["d_bt"]), 2, "center"),
                    _col_cell(_fmt_metric_md(r["el"], r["d_el"]), 2, "center"),
                    _col_cell(fc_md, 2, "center"),
                    _col_cell(elig_md, 2, "center"),
                    _col_cell(st_md, 2, "center"),
                ],
            }
        )
    return elems


def _build_lark_card() -> tuple[dict, str, str]:
    """Lark Interactive Card khớp 100% form ảnh nhóm AI-Report."""
    now_str = datetime.now().strftime("%d/%m/%Y · %H:%M")
    snap_cur, snap_prev, groups, raises = _load_grouped_rows()
    cur_hash = _compute_snapshot_hash(snap_cur, groups)

    ddmm = datetime.strptime(snap_cur, "%Y-%m-%d").strftime("%d/%m") if len(snap_cur) == 10 else snap_cur

    elements: list[dict] = [
        {"tag": "markdown", "content": "**1. Chỉ số học tập**\n**a. KS25**"},
    ]
    elements.extend(_build_block_section("CNTT (IT-301)", groups["KS25_CNTT"]))
    elements.extend(_build_block_section("QTKD (DA301)", groups["KS25_QTKD"]))
    elements.append({"tag": "hr"})
    elements.append({"tag": "markdown", "content": "**b. KS26**"})
    elements.extend(_build_block_section("CNTT (IT103A-K26)", groups["KS26_CNTT"]))
    elements.extend(_build_block_section("QTKD (MKT101)", groups["KS26_QTKD"]))
    if groups.get("KS26_NGOAI_NGU"):
        elements.extend(_build_block_section("Ngoại ngữ KS26 (Tiếng Nhật JPN105-K26 · Basic Listening ENG205-K26)", groups["KS26_NGOAI_NGU"]))
    elements.append(
        {
            "tag": "note",
            "elements": [
                {
                    "tag": "plain_text",
                    "content": f"Cập nhật tự động từ LMS lúc {now_str} · So sánh vs {snap_prev or 'kỳ trước'} · Xanh <10% | Vàng 10–20% | Đỏ >20%",
                }
            ],
        }
    )

    card = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": f"📊 BÁO CÁO CHỈ SỐ VẬN HÀNH & ĐIỀU PHỐI CÔNG VIỆC ({ddmm})"},
                "template": "red" if raises else "green",
            },
            "elements": elements,
        },
    }
    return card, cur_hash, snap_cur


def build_ai_report_tables_html() -> Path:
    """Trang HTML sạch khớp đúng form ảnh nhóm AI-Report."""
    snap_cur, snap_prev, groups, raises = _load_grouped_rows()
    ddmm = datetime.strptime(snap_cur, "%Y-%m-%d").strftime("%d/%m") if len(snap_cur) == 10 else snap_cur

    def pill(val: float, delta: float | None) -> str:
        cls = "p-red" if val > 20.0 else ("p-amb" if val >= 10.0 else "p-grn")
        d_html = ""
        if delta is not None and delta != 0:
            arrow = f"▲+{delta:.1f}%" if delta > 0 else f"▼{delta:.1f}%"
            d_cls = "d-up" if delta > 0 else "d-dn"
            d_html = f' <span class="{d_cls}">{arrow}</span>'
        return f'<span class="pill {cls}">{val:.1f}%</span>{d_html}'

    def render_block(title: str, rows: list[dict[str, Any]]) -> str:
        alerts = [r for r in rows if r["reasons"]]
        alert_html = (
            "<ul class='alert-ul'>"
            + "".join(
                f"<li><b>{html.escape(r['className'])}</b> (GV: {html.escape(r['lecturer'])}): "
                f"<span class='d-up'>{html.escape(r['reasons'])}</span> · Đủ ĐK <b>{r['eligPct']:.1f}%</b></li>"
                for r in alerts
            )
            + "</ul>"
            if alerts
            else "<div class='ok-line'>• Các lớp ổn định, chưa phát sinh cảnh báo tăng cao.</div>"
        )
        trs = []
        for r in rows:
            st_cls = "p-red" if r["sev"] == "red" else ("p-amb" if r["sev"] == "amber" else "p-grn")
            el_cls = "p-red" if (r["eligPct"] < 80 or (r.get("fcGap") is not None and r["fcGap"] < 0)) else ("p-amb" if r["eligPct"] < 90 else "p-grn")
            fc_val = r.get("lockedFc")
            fc_cls = "p-red" if (fc_val is not None and fc_val < 70) else ("p-amb" if (fc_val is not None and fc_val < 80) else "p-grn")
            fc_html = f'<span class="pill {fc_cls}">{fc_val:.1f}%</span>' if fc_val is not None else "—"
            sub_course = f"{r['courseCode']} ({r['courseName']})" if r.get("block") == "NGOAI_NGU" and r.get("courseName") else r["courseCode"]
            trs.append(
                f"""<tr>
                  <td><b>{html.escape(r['cohort'])}</b></td>
                  <td><b>{html.escape(r['className'])}</b><div class="sub">{html.escape(sub_course)} · GV: {html.escape(r['lecturer'])}</div></td>
                  <td class="c">{r['total']}</td>
                  <td class="c">{pill(r['cc'], r['d_cc'])}</td>
                  <td class="c">{pill(r['bt'], r['d_bt'])}</td>
                  <td class="c">{pill(r['el'], r['d_el'])}</td>
                  <td class="c">{fc_html}</td>
                  <td class="c"><span class="pill {el_cls}">{r['eligPct']:.1f}% ({r['elig']}/{r['total']})</span></td>
                  <td class="c"><span class="pill {st_cls}">{html.escape(r['status'])}</span></td>
                </tr>"""
            )
        return f"""<div class="blk">
          <div class="blk-title">• {html.escape(title)}</div>
          {alert_html}
          <table>
            <thead>
              <tr>
                <th style="width:6%">Khóa</th>
                <th style="width:24%">Lớp &amp; Môn hiện hành</th>
                <th style="width:6%" class="c">Sĩ số</th>
                <th style="width:11%" class="c">Vắng CC</th>
                <th style="width:11%" class="c">Thiếu BTVN</th>
                <th style="width:11%" class="c">Trễ EL</th>
                <th style="width:10%" class="c">Dự báo (Cố định)</th>
                <th style="width:12%" class="c">Đủ ĐK dự thi</th>
                <th style="width:9%" class="c">Trạng thái</th>
              </tr>
            </thead>
            <tbody>{''.join(trs)}</tbody>
          </table>
        </div>"""

    def render_submission_hours_section() -> str:
        if not SUBMISSION_HOURS_FILE.exists():
            return ""
        try:
            kg = json.loads(SUBMISSION_HOURS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return ""
        by_cls = kg.get("byClass") or []
        if not by_cls:
            return ""
        band_keys = [
            ("05:00 – 07:59 (Sáng sớm)", "05–08h"),
            ("08:00 – 11:59 (Buổi sáng)", "08–12h"),
            ("12:00 – 17:59 (Trưa – Chiều)", "12–18h"),
            ("18:00 – 21:59 (Buổi tối)", "18–22h"),
            ("22:00 – 23:59 (Khuya sát hạn)", "22–24h"),
            ("00:00 – 04:59 (Rạng sáng)", "00–05h"),
        ]
        by_cls_sorted = sorted(by_cls, key=lambda x: (str(x.get("cohort", "")), str(x.get("block", "")), str(x.get("className", ""))))
        rows_html = []
        tot_sub_all = 0
        tot_bands = {k: 0 for k, _ in band_keys}
        for c in by_cls_sorted:
            tot = int(c.get("totalSubmissions") or 0)
            if tot <= 0:
                continue
            tot_sub_all += tot
            bands = c.get("bands") or {}
            cells = []
            for bk, _ in band_keys:
                cnt = int(bands.get(bk) or 0)
                tot_bands[bk] += cnt
                pct_b = cnt * 100.0 / tot
                cells.append(f'<td class="c">{pct_b:.1f}%</td>')
            late_cnt = int(bands.get("22:00 – 23:59 (Khuya sát hạn)") or 0) + int(bands.get("00:00 – 04:59 (Rạng sáng)") or 0)
            late_pct = late_cnt * 100.0 / tot
            late_cls = "p-red" if late_pct >= 40.0 else ("p-amb" if late_pct >= 25.0 else "p-grn")
            rows_html.append(
                f"""<tr>
                  <td><b>{html.escape(str(c.get('cohort', '')))}</b></td>
                  <td><b>{html.escape(str(c.get('className', '')))}</b><div class="sub">{html.escape(str(c.get('courseCode', '')))} · {html.escape(str(c.get('block', '')))}</div></td>
                  <td class="c">{tot:,}</td>
                  {''.join(cells)}
                  <td class="c"><span class="pill {late_cls}">{late_pct:.1f}%</span></td>
                </tr>"""
            )
        if tot_sub_all > 0:
            tot_cells = "".join(f'<td class="c"><b>{tot_bands[bk] * 100.0 / tot_sub_all:.1f}%</b></td>' for bk, _ in band_keys)
            tot_late = (tot_bands["22:00 – 23:59 (Khuya sát hạn)"] + tot_bands["00:00 – 04:59 (Rạng sáng)"]) * 100.0 / tot_sub_all
            rows_html.append(
                f"""<tr style="background:#F8FAFC;font-weight:700;border-top:2px solid #CBD5E1;">
                  <td colspan="2"><b>Tổng 20 lớp ({tot_sub_all:,} lượt nộp)</b></td>
                  <td class="c"><b>{tot_sub_all:,}</b></td>
                  {tot_cells}
                  <td class="c"><b>{tot_late:.1f}%</b></td>
                </tr>"""
            )
        rng_txt = html.escape(str(kg.get("range") or ""))
        return f"""
        <div class="coh">2. Tỷ lệ sinh viên từng lớp nộp BTVN theo khung giờ hàng ngày</div>
        <div class="blk">
          <div class="blk-title">• Phân bổ khung giờ nộp bài (UTC+7 · Chuỗi ghi nhận: {rng_txt})</div>
          <table>
            <thead>
              <tr>
                <th style="width:6%">Khóa</th>
                <th style="width:20%">Lớp &amp; Môn</th>
                <th style="width:8%" class="c">Lượt nộp</th>
                <th style="width:9%" class="c">05–08h<div class="sub">Sáng sớm</div></th>
                <th style="width:9%" class="c">08–12h<div class="sub">Buổi sáng</div></th>
                <th style="width:9%" class="c">12–18h<div class="sub">Trưa-Chiều</div></th>
                <th style="width:9%" class="c">18–22h<div class="sub">Buổi tối</div></th>
                <th style="width:10%" class="c">22–24h<div class="sub">Sát hạn</div></th>
                <th style="width:9%" class="c">00–05h<div class="sub">Rạng sáng</div></th>
                <th style="width:11%" class="c">Nộp khuya<div class="sub">22h–05h</div></th>
              </tr>
            </thead>
            <tbody>{''.join(rows_html)}</tbody>
          </table>
        </div>"""

    doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Báo Cáo Chỉ Số Vận Hành ({html.escape(ddmm)})</title>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: 'Be Vietnam Pro', system-ui, sans-serif; background: #F8FAFC; color: #0F172A; overflow-x: hidden; }}
  .wrap {{ max-width: 1220px; margin: 0 auto; padding: 20px 16px 40px; }}
  .hdr {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; background:#fff; border:1px solid #E2E8F0; border-top:4px solid #C8102E; border-radius:12px; padding:14px 20px; margin-bottom:14px; }}
  .hdr h1 {{ margin:0; font-size:18px; font-weight:800; }}
  .hdr-meta {{ font-size:12px; color:#64748B; font-weight:600; }}
  .coh {{ font-size:15px; font-weight:800; color:#991B1B; margin:14px 0 8px; }}
  .blk {{ background:#fff; border:1px solid #E2E8F0; border-radius:12px; padding:14px 16px; margin-bottom:12px; }}
  .blk-title {{ font-size:13.5px; font-weight:800; color:#0F172A; margin-bottom:6px; }}
  .alert-ul {{ margin:0 0 10px; padding-left:18px; font-size:12.5px; color:#1E293B; }}
  .alert-ul li {{ margin-bottom:3px; }}
  .ok-line {{ font-size:12.5px; color:#059669; font-weight:600; margin-bottom:10px; }}
  table {{ width:100%; border-collapse:collapse; table-layout:fixed; font-size:12.5px; }}
  th {{ text-align:left; font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase; padding:8px 6px; border-bottom:2px solid #E2E8F0; background:#F8FAFC; }}
  td {{ padding:8px 6px; border-bottom:1px solid #F1F5F9; vertical-align:middle; }}
  .c {{ text-align:center; }}
  .sub {{ font-size:11px; color:#64748B; margin-top:2px; }}
  .pill {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11.5px; font-weight:700; }}
  .p-red {{ background:#FEE2E2; color:#B91C1C; }}
  .p-amb {{ background:#FEF3C7; color:#B45309; }}
  .p-grn {{ background:#DCFCE7; color:#15803D; }}
  .d-up {{ font-size:11px; font-weight:700; color:#DC2626; }}
  .d-dn {{ font-size:11px; font-weight:700; color:#059669; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <h1>BÁO CÁO CHỈ SỐ VẬN HÀNH &amp; ĐIỀU PHỐI CÔNG VIỆC ({html.escape(ddmm)})</h1>
    <div class="hdr-meta">Dữ liệu LMS {html.escape(snap_cur)} (so sánh vs {html.escape(snap_prev or 'kỳ trước')})</div>
  </div>
  <div class="coh">1. Chỉ số học tập — a. KS25</div>
  {render_block('CNTT (IT-301)', groups['KS25_CNTT'])}
  {render_block('QTKD (DA301)', groups['KS25_QTKD'])}
  <div class="coh">b. KS26</div>
  {render_block('CNTT (IT103A-K26)', groups['KS26_CNTT'])}
  {render_block('QTKD (MKT101)', groups['KS26_QTKD'])}
  {render_block('Ngoại ngữ KS26 (Tiếng Nhật JPN105-K26 · Basic Listening ENG205-K26)', groups['KS26_NGOAI_NGU']) if groups.get('KS26_NGOAI_NGU') else ''}
  {render_submission_hours_section()}
</div>
</body>
</html>"""
    AI_REPORT_HTML.parent.mkdir(parents=True, exist_ok=True)
    AI_REPORT_HTML.write_text(doc, encoding="utf-8")
    return AI_REPORT_HTML


def send_lark_card(force: bool = False) -> tuple[bool, str]:
    _load_dotenv()
    url = os.environ.get("LARK_WEBHOOK_URL", "").strip()
    if not url:
        return False, "Chưa cấu hình LARK_WEBHOOK_URL trong .env"
    card, cur_hash, snap_cur = _build_lark_card()
    if not force and not _has_new_data(cur_hash):
        return True, f"NO_NEW_DATA_SKIP_LARK (hash={cur_hash})"
    payload = json.dumps(card, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            data = json.loads(body) if body.startswith("{") else {}
            ok = resp.status == 200 and (data.get("code") == 0 or data.get("StatusCode") == 0)
            if ok:
                _save_sent_hash(cur_hash, snap_cur)
            return ok, body
    except Exception as exc:
        return False, str(exc)


def run_daily_loop(skip_fetch: bool = False, force_lark: bool = False) -> int:
    _load_dotenv()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(f"=== RIKKEI AI-REPORT AUTO LOOP ({datetime.now().strftime('%d/%m/%Y %H:%M')}) ===")

    if not skip_fetch:
        print("[0/5] Quét dữ liệu LMS trực tiếp (READ-ONLY) cho 20 lớp KS25–KS26...")
        snap_date, count = fetch_live_lms_daily_metrics()
        print(f"      -> Đã đồng bộ {count} lớp ngày {snap_date}.")

    print("[1/5] Tính lại Cảnh báo Sớm & Dự báo Qua môn v2 + Hợp đồng dữ liệu 03_contracts/...")
    build_ptit_risk_forecast()
    from pmo.contracts.build_contracts import build_contracts
    build_contracts()

    print("[2/5] Dựng lại 3 Cổng Báo cáo QLCL + Bảng AI-Report HTML + Đồng bộ dist/...")
    p0 = build_overview_portal()
    p1 = build_ptit_portal()
    p2 = build_shortterm_portal()
    p_ai = build_ai_report_tables_html()
    try:
        import importlib.util as _ilu
        _sp = _ilu.spec_from_file_location("sync_dist", ROOT / "projects" / "01_rikkei_bi" / "sync_dist.py")
        if _sp and _sp.loader:
            _sm = _ilu.module_from_spec(_sp)
            _sp.loader.exec_module(_sm)
            _sm.sync_bi_dist()
    except Exception as _exc:
        print(f"WARN sync_bi_dist: {_exc}")

    print("[3/5] Sinh bản tóm tắt điều hành (executive_brief.md)...")
    brief_path = build_executive_brief()

    print("[4/5] Chạy Harness Gate (JS syntax + Dự báo v2 + Ngôn ngữ sạch)...")
    gate = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/regression/test_portals_and_forecast_v2.py"],
        cwd=str(ROOT),
    )
    if gate.returncode != 0:
        print("FAIL: Harness Gate phát hiện lỗi — KHÔNG đẩy thông báo Lark.")
        return gate.returncode

    print("[5/5] Kiểm tra dữ liệu mới & gửi Lark AI-Report (đúng form mẫu)...")
    ok, detail = send_lark_card(force=force_lark)
    print(f"OK 00: {p0}")
    print(f"OK 01: {p1}")
    print(f"OK 02: {p2}")
    print(f"OK AI-Report HTML: {p_ai}")
    print(f"OK Brief: {brief_path}")
    print(f"Lark AI-Report: {'OK' if ok else 'FAILED'} | {detail}")
    return 0 if ok else 1


if __name__ == "__main__":
    force = "--force" in sys.argv
    if "--test-lark" in sys.argv:
        p_ai = build_ai_report_tables_html()
        ok, detail = send_lark_card(force=True)
        print(f"OK_HTML={p_ai} ({p_ai.stat().st_size:,} bytes)")
        print(f"TEST_LARK_OK={ok} | {detail}")
        raise SystemExit(0 if ok else 1)
    raise SystemExit(run_daily_loop(skip_fetch="--offline" in sys.argv, force_lark=force))
