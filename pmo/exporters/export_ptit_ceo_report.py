"""Báo cáo Điều hành Hệ Đại học PTIT — Chuẩn Tổng Giám Đốc (2 Tầng Tuần/Tháng · Trục thời gian KS23 → KS26).

Quy chuẩn thiết kế:
  - Phạm vi: 100% Hệ Đại học PTIT, tính theo Khóa gốc nhập học (MSSV), 3 trạng thái sạch (Đang học · Bảo lưu · Thôi học).
  - Zero-Click 2 Tầng:
      * Tầng I — Nhịp vận hành tuần (4 KPI tuần + 2 Biểu đồ Đường diễn biến thực tế).
      * Tầng II — Chất lượng đào tạo và đầu ra chốt theo tháng (4 KPI tháng + Đường Duy trì KS23 → KS26 + Cột Qua môn KS24 → KS26 + Thanh ngang 100% Cơ cấu học lực + 2 Bảng Cơ sở).
  - Thứ tự khóa chuẩn thời gian: KS23 → KS24 → KS25 → KS26 (cũ đến mới) trên toàn bộ biểu đồ, bảng và bộ lọc.
  - Ngôn ngữ điều hành thuần túy: Định nghĩa chỉ số ngắn gọn và dữ kiện thực tế; không dùng văn phong AI, không viết câu gợi ý chung chung.
  - Bảng màu tiết chế tối đa: Nền trắng/xám trung tính + 2 màu chủ đạo (Hà Nội #1E293B · TP.HCM #B91C1C).
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

from pmo.config import OUTPUT_DIR, ROOT, _load_dotenv

MASTER_XLSX = ROOT / "data" / "inputs" / "Quan_ly_hoc_vien_Rikkei_Education.xlsx"
S360_PATH = ROOT / "data" / "crm" / "students_360.json"
RISK_PATH = ROOT / "data" / "processed" / "ptit_risk_forecast.json"
LIVE_KS26_PATH = ROOT / "data" / "processed" / "ks26_cntt_live_students.json"
LIVE_KS25_PATH = ROOT / "data" / "processed" / "ks25_live_students.json"
DAILY_HIST_PATH = ROOT / "data" / "processed" / "daily_metrics_history.json"
SNAPSHOT_HIST_PATH = ROOT / "data" / "history" / "ptit_ceo_snapshots.json"
OUT_HTML = OUTPUT_DIR / "01_rikkei_bi" / "CEO_Tuan_Bao_Cao_Dieu_Hanh_PTIT.html"
OUT_JSON = OUTPUT_DIR / "01_rikkei_bi" / "ceo_ptit_payload.json"
MASTER_CACHE_PATH = ROOT / "data" / "processed" / "ceo_ptit_master_cache.json"

# 3 khóa đang vận hành theo đúng trình tự thời gian từ cũ đến mới (KS23 đã hoàn tất)
COHORTS = ("KS24", "KS25", "KS26")


def _pct(a: float, b: float) -> float:
    return round(a * 100.0 / b, 1) if b > 0 else 0.0


def _norm_name(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or "").strip().lower()))


def _parse_cohort(s: str) -> str:
    u = str(s or "").upper().strip()
    if re.search(r"(KS26|K26|B26|N26|RK26|PTIT-K4\b|^K4$)", u):
        return "KS26"
    if re.search(r"(KS25|K25|B25|N25|PTIT-K3\b|^K3$)", u):
        return "KS25"
    if re.search(r"(KS24|K24|B24|N24|PTIT-K2\b|^K2$)", u):
        return "KS24"
    if re.search(r"(KS23|K23|B23|N23|PTIT-K1\b|^K1$)", u):
        return "KS23"
    return ""


def _is_clean_settled_course(cc: str, coh: str) -> bool:
    u = str(cc or "").strip().upper()
    if not u or u.startswith(("ENG", "JPN")) or "RETAKE" in u or "RL" in u:
        return False
    if coh == "KS25" and ("K24" in u or "K23" in u):
        return False
    if coh == "KS26" and ("K25" in u or "K24" in u or "K23" in u):
        return False
    return True


def _file_date(p: Path) -> str:
    if not p.exists():
        return "—"
    return datetime.fromtimestamp(p.stat().st_mtime).strftime("%d/%m/%Y")


def _build_academic_status_risk(
    rf: dict[str, Any],
    s360: list[dict[str, Any]],
    master_coh_by_code: dict[str, str],
    master_coh_by_name: dict[str, str],
    master_st_by_code: dict[str, str],
    master_st_by_name: dict[str, str],
) -> dict[str, Any]:
    """Dự báo sinh viên đang học có nguy cơ chuyển trạng thái học vụ (Bảo lưu / Thôi học) cho đủ cả 3 khóa KS24, KS25, KS26:
      1. Nghỉ học vượt ngưỡng nặng (>= 30% số buổi môn hiện tại/gần nhất).
      2. Thường xuyên làm đơn xin phép (>= 4 buổi phép, hoặc >= 3 buổi phép kèm vắng >= 20%).
      3. Vắng kéo dài qua nhiều môn liên tiếp (>= 20% môn hiện tại/gần nhất và >= 20% trung bình các môn).
    """
    live_map: dict[str, dict[str, int]] = {}
    for p in (LIVE_KS26_PATH, LIVE_KS25_PATH):
        if not p.exists():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for cdata in (d.get("classes") or {}).values():
            for st in cdata.get("students") or []:
                code = str(st.get("studentCode") or "").strip().upper()
                if code:
                    ab = st.get("absence") or {}
                    live_map[code] = {
                        "absent": int(ab.get("absentSessions") or 0),
                        "excused": int(ab.get("excusedSessions") or 0),
                        "attended": int(ab.get("attendedSessions") or 0),
                    }

    buckets: dict[tuple[str, str], dict[str, int]] = defaultdict(
        lambda: {"total": 0, "risk": 0, "heavyAbs": 0, "freqLeave": 0, "chronic": 0}
    )

    # 1. KS25 & KS26 từ dữ liệu lớp đang chạy live (ptit_risk_forecast + live caches)
    for s in rf.get("students", []):
        code = str(s.get("code") or "").strip().upper()
        coh = str(s.get("cohort") or "").upper()
        if coh not in ("KS25", "KS26"):
            continue
        camp = "HCM" if str(s.get("campus") or "").upper() == "HCM" else "HN"
        lv = live_map.get(code, {})
        ex_n = lv.get("excused", 0)
        curr_abs = float(s.get("currAbs") or 0)
        avg_abs = float(s.get("avgAbs") or 0)

        is_heavy = curr_abs >= 30.0
        is_leave = (ex_n >= 4) or (ex_n >= 3 and curr_abs >= 20.0)
        is_chronic = curr_abs >= 20.0 and avg_abs >= 20.0
        is_risk = is_heavy or is_leave or is_chronic

        for k in (("ALL", "ALL"), ("ALL", camp), (coh, "ALL"), (coh, camp)):
            buckets[k]["total"] += 1
            if is_heavy:
                buckets[k]["heavyAbs"] += 1
            if is_leave:
                buckets[k]["freqLeave"] += 1
            if is_chronic:
                buckets[k]["chronic"] += 1
            if is_risk:
                buckets[k]["risk"] += 1

    # 2. KS24 từ hồ sơ chuyên cần các môn gần nhất trong students_360 (chỉ tính SV đang học theo Master)
    seen_k24: set[str] = set()
    for s in s360:
        sc = str(s.get("studentCode") or "").strip().upper()
        nm = _norm_name(str(s.get("fullName") or ""))
        coh = master_coh_by_code.get(sc) or master_coh_by_name.get(nm) or _parse_cohort(sc) or str(s.get("cohort") or "").upper()
        if coh != "KS24":
            continue
        m_st = master_st_by_code.get(sc) or master_st_by_name.get(nm)
        if m_st and m_st != "DANG_HOC":
            continue
        if not m_st and str(s.get("status") or "").upper() != "ĐANG HỌC":
            continue
        uid = sc or nm
        if uid in seen_k24:
            continue
        seen_k24.add(uid)
        camp = "HCM" if "HCM" in str(s.get("campus") or s.get("mainClass") or "").upper() else "HN"
        cs = s.get("courses") or []
        abs_rates = [float(c["absenceRate"]) for c in cs if isinstance(c.get("absenceRate"), (int, float))]
        if not abs_rates:
            continue
        last_abs = abs_rates[-1]
        avg_abs = sum(abs_rates) / len(abs_rates)
        is_heavy = last_abs >= 30.0
        is_chronic = last_abs >= 20.0 and avg_abs >= 20.0
        is_risk = is_heavy or is_chronic

        for k in (("ALL", "ALL"), ("ALL", camp), ("KS24", "ALL"), ("KS24", camp)):
            buckets[k]["total"] += 1
            if is_heavy:
                buckets[k]["heavyAbs"] += 1
            if is_chronic:
                buckets[k]["chronic"] += 1
            if is_risk:
                buckets[k]["risk"] += 1

    def pack(coh: str, camp: str) -> dict[str, Any] | None:
        b = buckets.get((coh, camp))
        if not b or b["total"] <= 0:
            return None
        return {
            "total": b["total"],
            "risk": b["risk"],
            "riskPct": _pct(b["risk"], b["total"]),
            "heavyAbs": b["heavyAbs"],
            "freqLeave": b["freqLeave"],
            "chronic": b["chronic"],
        }

    out: dict[str, Any] = {}
    for coh in ("ALL", "KS24", "KS25", "KS26"):
        out[coh] = {"ALL": pack(coh, "ALL"), "HN": pack(coh, "HN"), "HCM": pack(coh, "HCM")}
    return out


def _build_weekly_ops(
    rf: dict[str, Any],
    s360: list[dict[str, Any]],
    master_coh_by_code: dict[str, str],
    master_coh_by_name: dict[str, str],
    master_st_by_code: dict[str, str],
    master_st_by_name: dict[str, str],
) -> dict[str, Any]:
    """Tổng hợp chỉ số vận hành cho đủ cả 3 khóa (KS24, KS25, KS26) và tổng hệ."""
    buckets: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"total": 0.0, "elig": 0.0, "red": 0.0, "cc_ok_weighted": 0.0}
    )
    for c in rf.get("classForecasts", []):
        coh = str(c.get("cohort") or "").upper()
        camp = "HCM" if str(c.get("campus") or "").upper() == "HCM" else "HN"
        tot = float(c.get("total") or 0)
        elig = float(c.get("elig") or 0)
        red = float(c.get("red") or 0)
        cc_ok = max(0.0, 100.0 - float(c.get("cc") or 0))
        if tot <= 0:
            continue
        for k in (("ALL", "ALL"), ("ALL", camp), (coh, "ALL"), (coh, camp)):
            buckets[k]["total"] += tot
            buckets[k]["elig"] += elig
            buckets[k]["red"] += red
            buckets[k]["cc_ok_weighted"] += cc_ok * tot

    # Bổ sung KS24 từ môn học gần nhất trong students_360 (chỉ tính SV đang học) để giao diện đồng nhất 100%
    seen_k24: set[str] = set()
    for s in s360:
        sc = str(s.get("studentCode") or "").strip().upper()
        nm = _norm_name(str(s.get("fullName") or ""))
        coh = master_coh_by_code.get(sc) or master_coh_by_name.get(nm) or _parse_cohort(sc) or str(s.get("cohort") or "").upper()
        if coh != "KS24":
            continue
        m_st = master_st_by_code.get(sc) or master_st_by_name.get(nm)
        if m_st and m_st != "DANG_HOC":
            continue
        if not m_st and str(s.get("status") or "").upper() != "ĐANG HỌC":
            continue
        uid = sc or nm
        if uid in seen_k24:
            continue
        seen_k24.add(uid)
        camp = "HCM" if "HCM" in str(s.get("campus") or s.get("mainClass") or "").upper() else "HN"
        cs = s.get("courses") or []
        abs_rates = [float(c["absenceRate"]) for c in cs if isinstance(c.get("absenceRate"), (int, float))]
        if not abs_rates:
            continue
        last_abs = abs_rates[-1]
        is_elig = 1.0 if last_abs <= 20.0 else 0.0
        cc_ok = max(0.0, 100.0 - last_abs)
        for k in (("KS24", "ALL"), ("KS24", camp)):
            buckets[k]["total"] += 1.0
            buckets[k]["elig"] += is_elig
            buckets[k]["cc_ok_weighted"] += cc_ok

    def pack(coh: str, camp: str) -> dict[str, Any] | None:
        b = buckets.get((coh, camp))
        if not b or b["total"] <= 0:
            return None
        tot = int(round(b["total"]))
        elig = int(round(b["elig"]))
        red = int(round(b["red"]))
        return {
            "total": tot,
            "elig": elig,
            "eligPct": _pct(elig, tot),
            "ccOkPct": round(b["cc_ok_weighted"] / b["total"], 1),
            "red": red,
            "redPct": _pct(red, tot),
        }

    out: dict[str, Any] = {}
    for coh in ("ALL", "KS24", "KS25", "KS26"):
        out[coh] = {
            "ALL": pack(coh, "ALL"),
            "HN": pack(coh, "HN"),
            "HCM": pack(coh, "HCM"),
        }
    return out


def _build_weekly_trend() -> dict[str, list[dict[str, Any]]]:
    """Gom chuỗi thực tế theo từng TUẦN (lấy mốc chốt mới nhất của mỗi tuần ISO) trên cùng 20 lớp môn chuyên ngành."""
    if not DAILY_HIST_PATH.exists():
        return {"ALL": [], "KS25": [], "KS26": []}
    raw = json.loads(DAILY_HIST_PATH.read_text(encoding="utf-8"))

    # Gom theo (iso_year, iso_week) -> chọn ngày mới nhất của tuần đó để so sánh giữa các tuần
    latest_by_week: dict[tuple[int, int], str] = {}
    for dt in sorted(raw.keys()):
        try:
            d_obj = datetime.strptime(dt, "%Y-%m-%d")
        except ValueError:
            continue
        iy, iw, _ = d_obj.isocalendar()
        latest_by_week[(iy, iw)] = dt

    out: dict[str, list[dict[str, Any]]] = {"ALL": [], "KS25": [], "KS26": []}
    for (iy, iw), dt in sorted(latest_by_week.items()):
        core = {k: v for k, v in raw[dt].items() if not ("|ENG" in k.upper() or "|JPN" in k.upper())}
        d_short = datetime.strptime(dt, "%Y-%m-%d").strftime("%d/%m")
        label = f"Tuần {iw:02d} ({d_short})"
        for coh in ("ALL", "KS25", "KS26"):
            sub = {
                k: v
                for k, v in core.items()
                if coh == "ALL" or coh in k.upper() or (coh == "KS25" and "K25" in k.upper())
            }
            hn = [v for k, v in sub.items() if k.startswith("HN-")]
            hcm = [v for k, v in sub.items() if k.startswith("HCM-")]
            if not hn or not hcm:
                continue
            hn_el = round(sum(100.0 - float(x.get("el", 0)) for x in hn) / len(hn), 1)
            hcm_el = round(sum(100.0 - float(x.get("el", 0)) for x in hcm) / len(hcm), 1)
            hn_cc = round(sum(100.0 - float(x.get("cc", 0)) for x in hn) / len(hn), 1)
            hcm_cc = round(sum(100.0 - float(x.get("cc", 0)) for x in hcm) / len(hcm), 1)
            out[coh].append(
                {
                    "week": f"Tuần {iw:02d}/{iy}",
                    "date": dt,
                    "label": label,
                    "hnElig": hn_el,
                    "hcmElig": hcm_el,
                    "hnCc": hn_cc,
                    "hcmCc": hcm_cc,
                }
            )
    return out


def _record_weekly_snapshot(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Lưu lịch sử Snapshot thật theo từng tuần để phục vụ theo dõi dài hạn (không bịa số quá khứ)."""
    SNAPSHOT_HIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    hist: list[dict[str, Any]] = []
    if SNAPSHOT_HIST_PATH.exists():
        try:
            loaded = json.loads(SNAPSHOT_HIST_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                hist = loaded
        except Exception:
            hist = []

    wk = payload["weekCode"]
    w_all = payload["weeklyOps"]["ALL"]
    snap = {
        "weekCode": wk,
        "snapshotDate": payload["snapshotDate"],
        "retAll": payload["summary"]["ALL"]["ret"]["retentionPct"],
        "retHN": payload["summary"]["HN"]["ret"]["retentionPct"],
        "retHCM": payload["summary"]["HCM"]["ret"]["retentionPct"],
        "passAll": payload["summary"]["ALL"]["acad"]["passPct"],
        "kgHN": payload["summary"]["HN"]["tiers"]["khaGioiPct"],
        "kgHCM": payload["summary"]["HCM"]["tiers"]["khaGioiPct"],
        "eligHN": w_all["HN"]["eligPct"] if w_all.get("HN") else None,
        "eligHCM": w_all["HCM"]["eligPct"] if w_all.get("HCM") else None,
        "ccHN": w_all["HN"]["ccOkPct"] if w_all.get("HN") else None,
        "ccHCM": w_all["HCM"]["ccOkPct"] if w_all.get("HCM") else None,
    }
    replaced = False
    for i, item in enumerate(hist):
        if item.get("weekCode") == wk:
            hist[i] = snap
            replaced = True
            break
    if not replaced:
        hist.append(snap)
    SNAPSHOT_HIST_PATH.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
    return hist


def _build_academic_status_risk_fast(rf: dict[str, Any], k24_active_abs: list[dict[str, Any]]) -> dict[str, Any]:
    """Phiên bản nhanh dùng k24_active_abs đã cache theo mtime (khớp 100% logic gốc)."""
    live_map: dict[str, dict[str, int]] = {}
    for p in (LIVE_KS26_PATH, LIVE_KS25_PATH):
        if not p.exists():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for cdata in (d.get("classes") or {}).values():
            for st in cdata.get("students") or []:
                code = str(st.get("studentCode") or "").strip().upper()
                if code:
                    ab = st.get("absence") or {}
                    live_map[code] = {"excused": int(ab.get("excusedSessions") or 0)}

    buckets: dict[tuple[str, str], dict[str, int]] = defaultdict(
        lambda: {"total": 0, "risk": 0, "heavyAbs": 0, "freqLeave": 0, "chronic": 0}
    )
    for s in rf.get("students", []):
        code = str(s.get("code") or "").strip().upper()
        coh = str(s.get("cohort") or "").upper()
        if coh not in ("KS25", "KS26"):
            continue
        camp = "HCM" if str(s.get("campus") or "").upper() == "HCM" else "HN"
        ex_n = live_map.get(code, {}).get("excused", 0)
        curr_abs = float(s.get("currAbs") or 0)
        avg_abs = float(s.get("avgAbs") or 0)
        is_heavy = curr_abs >= 30.0
        is_leave = (ex_n >= 4) or (ex_n >= 3 and curr_abs >= 20.0)
        is_chronic = curr_abs >= 20.0 and avg_abs >= 20.0
        is_risk = is_heavy or is_leave or is_chronic
        for k in (("ALL", "ALL"), ("ALL", camp), (coh, "ALL"), (coh, camp)):
            buckets[k]["total"] += 1
            if is_heavy: buckets[k]["heavyAbs"] += 1
            if is_leave: buckets[k]["freqLeave"] += 1
            if is_chronic: buckets[k]["chronic"] += 1
            if is_risk: buckets[k]["risk"] += 1

    for item in k24_active_abs:
        camp = item["camp"]
        last_abs = float(item["lastAbs"])
        avg_abs = float(item["avgAbs"])
        is_heavy = last_abs >= 30.0
        is_chronic = last_abs >= 20.0 and avg_abs >= 20.0
        is_risk = is_heavy or is_chronic
        for k in (("ALL", "ALL"), ("ALL", camp), ("KS24", "ALL"), ("KS24", camp)):
            buckets[k]["total"] += 1
            if is_heavy: buckets[k]["heavyAbs"] += 1
            if is_chronic: buckets[k]["chronic"] += 1
            if is_risk: buckets[k]["risk"] += 1

    def pack(coh: str, camp: str) -> dict[str, Any] | None:
        b = buckets.get((coh, camp))
        if not b or b["total"] <= 0:
            return None
        return {
            "total": b["total"], "risk": b["risk"], "riskPct": _pct(b["risk"], b["total"]),
            "heavyAbs": b["heavyAbs"], "freqLeave": b["freqLeave"], "chronic": b["chronic"],
        }

    return {coh: {"ALL": pack(coh, "ALL"), "HN": pack(coh, "HN"), "HCM": pack(coh, "HCM")} for coh in ("ALL", "KS24", "KS25", "KS26")}


def _build_weekly_ops_fast(rf: dict[str, Any], k24_active_abs: list[dict[str, Any]]) -> dict[str, Any]:
    """Phiên bản nhanh dùng k24_active_abs đã cache theo mtime."""
    buckets: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"total": 0.0, "elig": 0.0, "red": 0.0, "cc_ok_weighted": 0.0}
    )
    for c in rf.get("classForecasts", []):
        coh = str(c.get("cohort") or "").upper()
        camp = "HCM" if str(c.get("campus") or "").upper() == "HCM" else "HN"
        tot = float(c.get("total") or 0)
        if tot <= 0:
            continue
        elig = float(c.get("elig") or 0)
        red = float(c.get("red") or 0)
        cc_ok = max(0.0, 100.0 - float(c.get("cc") or 0))
        for k in (("ALL", "ALL"), ("ALL", camp), (coh, "ALL"), (coh, camp)):
            buckets[k]["total"] += tot
            buckets[k]["elig"] += elig
            buckets[k]["red"] += red
            buckets[k]["cc_ok_weighted"] += cc_ok * tot

    for item in k24_active_abs:
        camp = item["camp"]
        last_abs = float(item["lastAbs"])
        is_elig = 1.0 if last_abs <= 20.0 else 0.0
        cc_ok = max(0.0, 100.0 - last_abs)
        for k in (("KS24", "ALL"), ("KS24", camp)):
            buckets[k]["total"] += 1.0
            buckets[k]["elig"] += is_elig
            buckets[k]["cc_ok_weighted"] += cc_ok

    def pack(coh: str, camp: str) -> dict[str, Any] | None:
        b = buckets.get((coh, camp))
        if not b or b["total"] <= 0:
            return None
        tot = int(round(b["total"]))
        elig = int(round(b["elig"]))
        red = int(round(b["red"]))
        return {
            "total": tot, "elig": elig, "eligPct": _pct(elig, tot),
            "ccOkPct": round(b["cc_ok_weighted"] / b["total"], 1), "red": red, "redPct": _pct(red, tot),
        }

    return {coh: {"ALL": pack(coh, "ALL"), "HN": pack(coh, "HN"), "HCM": pack(coh, "HCM")} for coh in ("ALL", "KS24", "KS25", "KS26")}


def _load_or_build_master_and_s360_cache() -> dict[str, Any]:
    """Cache kết quả đọc Master Excel (5.2MB) & students_360 (19.5MB) theo mtime -> build HTML chỉ mất <0.5s."""
    m_sig = f"{MASTER_XLSX.stat().st_mtime_ns}:{MASTER_XLSX.stat().st_size}" if MASTER_XLSX.exists() else "0"
    s_sig = f"{S360_PATH.stat().st_mtime_ns}:{S360_PATH.stat().st_size}" if S360_PATH.exists() else "0"
    sig = f"{m_sig}|{s_sig}|v2"
    if MASTER_CACHE_PATH.exists():
        try:
            cached = json.loads(MASTER_CACHE_PATH.read_text(encoding="utf-8"))
            if cached.get("sig") == sig:
                return cached
        except Exception:
            pass

    wb = openpyxl.load_workbook(MASTER_XLSX, read_only=True, data_only=True)
    ws = wb["Student"]
    ws.reset_dimensions()
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(h or "").strip() for h in rows[0]]
    idx = {h: i for i, h in enumerate(hdr)}

    def g(r, col: str) -> str:
        i = idx.get(col, -1)
        return str(r[i]).strip() if 0 <= i < len(r) and r[i] is not None else ""

    master_coh_by_code: dict[str, str] = {}
    master_coh_by_name: dict[str, str] = {}
    master_st_by_code: dict[str, str] = {}
    master_st_by_name: dict[str, str] = {}
    ret_b: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for r in rows[1:]:
        loai = g(r, "Loại hình khóa học")
        if "PTIT" not in loai.upper() or g(r, "Tình trạng nhập học") != "Đã nhập học":
            continue
        maj = "QTKD" if "QTKD" in loai.upper() else "CNTT"
        cs = g(r, "Cơ sở đào tạo").upper()
        lop = g(r, "Mã lớp hiện tại") or g(r, "Lớp học hiện tại") or ""
        ma = g(r, "Mã học viên/ sinh viên").upper()
        ten_n = _norm_name(g(r, "Họ và tên học viên"))
        camp = "HCM" if ("HCM" in cs or "HỒ CHÍ MINH" in cs or lop.upper().startswith("HCM") or ma.startswith("N2")) else "HN"

        k_orig = _parse_cohort(g(r, "Khóa (Theo MSSV)")) or _parse_cohort(ma)
        k_lop = _parse_cohort(g(r, "Khóa (Theo mã lớp học)")) or _parse_cohort(lop)
        if not k_orig:
            k_orig = k_lop
        if k_orig not in COHORTS:
            continue

        if ma:
            master_coh_by_code[ma] = k_orig
        if ten_n:
            master_coh_by_name[ten_n] = k_orig

        st_raw = g(r, "Tình trạng học viên").lower()
        if "bảo lưu" in st_raw or "nghỉ học có thời hạn" in st_raw:
            st = "BAO_LUU"
        elif "bỏ học" in st_raw or "đình chỉ" in st_raw:
            st = "THOI_HOC"
        else:
            st = "DANG_HOC"

        if ma:
            master_st_by_code[ma] = st
        if ten_n:
            master_st_by_name[ten_n] = st

        for k in (
            "ALL|ALL|ALL",
            f"ALL|{camp}|ALL",
            f"{k_orig}|ALL|ALL",
            f"{k_orig}|{camp}|ALL",
            f"{k_orig}|{camp}|{maj}",
        ):
            ret_b[k][st] += 1
            ret_b[k]["TOTAL"] += 1

    s360_raw = json.loads(S360_PATH.read_text(encoding="utf-8"))
    s360 = s360_raw if isinstance(s360_raw, list) else s360_raw.get("students", [])
    acad_b: dict[str, dict[str, int]] = defaultdict(lambda: {"pass": 0, "tot": 0, "sv": 0, "d3p": 0})
    tier_b: dict[str, dict[str, int]] = defaultdict(lambda: {"G": 0, "K": 0, "TB": 0, "Y": 0, "N": 0})
    k24_active_abs: list[dict[str, Any]] = []
    seen_k24: set[str] = set()

    for s in s360:
        sc = str(s.get("studentCode") or "").strip().upper()
        nm = _norm_name(str(s.get("fullName") or ""))
        coh = master_coh_by_code.get(sc) or master_coh_by_name.get(nm) or _parse_cohort(sc) or str(s.get("cohort") or "").upper()
        camp = "HCM" if "HCM" in str(s.get("campus") or s.get("mainClass") or "").upper() else "HN"
        maj = "QTKD" if "QTKD" in str(s.get("major") or s.get("mainClass") or "").upper() else "CNTT"
        cs = s.get("courses") or []

        # Thu thập tín hiệu chuyên cần KS24 đang học cho statusRisk & weeklyOps
        if coh == "KS24":
            m_st = master_st_by_code.get(sc) or master_st_by_name.get(nm)
            is_act = (m_st == "DANG_HOC") if m_st else (str(s.get("status") or "").upper() == "ĐANG HỌC")
            uid = sc or nm
            if is_act and uid not in seen_k24:
                seen_k24.add(uid)
                abs_rates = [float(c["absenceRate"]) for c in cs if isinstance(c.get("absenceRate"), (int, float))]
                if abs_rates:
                    k24_active_abs.append({"camp": camp, "lastAbs": abs_rates[-1], "avgAbs": sum(abs_rates) / len(abs_rates)})

        if str(s.get("status") or "").upper() != "ĐANG HỌC" or coh not in ("KS24", "KS25", "KS26"):
            continue
        dec = [int(c["pass"]) for c in cs if _is_clean_settled_course(c.get("courseCode"), coh) and c.get("pass") in (0, 1)]
        if dec:
            p = sum(dec)
            f = len(dec) - p
            for k in ("ALL|ALL|ALL", f"ALL|{camp}|ALL", f"{coh}|ALL|ALL", f"{coh}|{camp}|ALL", f"{coh}|{camp}|{maj}"):
                acad_b[k]["pass"] += p
                acad_b[k]["tot"] += len(dec)
                acad_b[k]["sv"] += 1
                if f >= 3:
                    acad_b[k]["d3p"] += 1

        vals = []
        for c in cs:
            vs = [c.get(k) for k in ("hackathon1", "hackathon2", "project") if isinstance(c.get(k), (int, float)) and c.get(k) > 0]
            if vs:
                vals.append(sum(vs) / len(vs))
        if vals:
            score = sum(vals) / len(vals)
            t = "G" if score >= 80 else ("K" if score >= 70 else ("TB" if score >= 50 else "Y"))
            for k in ("ALL|ALL|ALL", f"ALL|{camp}|ALL", f"{coh}|ALL|ALL", f"{coh}|{camp}|ALL", f"{coh}|{camp}|{maj}"):
                tier_b[k][t] += 1
                tier_b[k]["N"] += 1

    cached_out = {
        "sig": sig,
        "ret_b": {k: dict(v) for k, v in ret_b.items()},
        "acad_b": {k: dict(v) for k, v in acad_b.items()},
        "tier_b": {k: dict(v) for k, v in tier_b.items()},
        "k24_active_abs": k24_active_abs,
    }
    MASTER_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    MASTER_CACHE_PATH.write_text(json.dumps(cached_out, ensure_ascii=False), encoding="utf-8")
    return cached_out


def compute_ceo_ptit_payload() -> dict[str, Any]:
    """Tổng hợp số liệu sạch 100% Hệ PTIT theo Khóa gốc nhập học (MSSV) và 2 cơ sở Hà Nội – TP.HCM."""
    mc = _load_or_build_master_and_s360_cache()
    ret_b = mc["ret_b"]
    acad_b = mc["acad_b"]
    tier_b = mc["tier_b"]
    k24_active_abs = mc["k24_active_abs"]

    def pack_ret(k: tuple[str, str, str]) -> dict[str, Any]:
        d = ret_b.get("|".join(k), {})
        tot = d.get("TOTAL", 0)
        act = d.get("DANG_HOC", 0)
        bl = d.get("BAO_LUU", 0)
        th = d.get("THOI_HOC", 0)
        return {
            "total": tot,
            "active": act,
            "bl": bl,
            "th": th,
            "retentionPct": _pct(act, tot),
            "reservePct": _pct(bl, tot),
            "dropoutPct": _pct(th, tot),
        }

    def pack_acad(k: tuple[str, str, str]) -> dict[str, Any] | None:
        a = acad_b.get("|".join(k))
        if not a or a["sv"] == 0:
            return None
        return {"sv": a["sv"], "passPct": _pct(a["pass"], a["tot"]), "d3p": a["d3p"], "d3pPct": _pct(a["d3p"], a["sv"])}

    def pack_tier(k: tuple[str, str, str]) -> dict[str, Any] | None:
        d = tier_b.get("|".join(k))
        if not d or d["N"] == 0:
            return None
        n = d["N"]
        return {
            "n": n,
            "gioiPct": _pct(d["G"], n),
            "khaPct": _pct(d["K"], n),
            "khaGioiPct": _pct(d["G"] + d["K"], n),
            "tbPct": _pct(d["TB"], n),
            "yeuPct": _pct(d["Y"], n),
        }

    rf = json.loads(RISK_PATH.read_text(encoding="utf-8"))
    by_cohort: dict[str, Any] = {}
    stage_labels = {"KS23": "Năm cuối", "KS24": "Năm 3", "KS25": "Năm 2", "KS26": "Năm 1"}
    for coh in COHORTS:
        by_cohort[coh] = {
            "stage": stage_labels[coh],
            "ret": {
                "ALL": pack_ret((coh, "ALL", "ALL")),
                "HN": pack_ret((coh, "HN", "ALL")),
                "HCM": pack_ret((coh, "HCM", "ALL")),
                "CNTT_HN": pack_ret((coh, "HN", "CNTT")),
                "CNTT_HCM": pack_ret((coh, "HCM", "CNTT")),
                "QTKD_HN": pack_ret((coh, "HN", "QTKD")),
                "QTKD_HCM": pack_ret((coh, "HCM", "QTKD")),
            },
            "acad": {
                "ALL": pack_acad((coh, "ALL", "ALL")),
                "HN": pack_acad((coh, "HN", "ALL")),
                "HCM": pack_acad((coh, "HCM", "ALL")),
                "CNTT_HN": pack_acad((coh, "HN", "CNTT")),
                "CNTT_HCM": pack_acad((coh, "HCM", "CNTT")),
                "QTKD_HN": pack_acad((coh, "HN", "QTKD")),
                "QTKD_HCM": pack_acad((coh, "HCM", "QTKD")),
            },
            "tiers": {
                "ALL": pack_tier((coh, "ALL", "ALL")),
                "HN": pack_tier((coh, "HN", "ALL")),
                "HCM": pack_tier((coh, "HCM", "ALL")),
                "CNTT_HN": pack_tier((coh, "HN", "CNTT")),
                "CNTT_HCM": pack_tier((coh, "HCM", "CNTT")),
                "QTKD_HN": pack_tier((coh, "HN", "QTKD")),
                "QTKD_HCM": pack_tier((coh, "HCM", "QTKD")),
            },
        }

    now = datetime.now()
    iso_year, iso_week, _ = now.isocalendar()
    payload: dict[str, Any] = {
        "weekCode": f"Tuần {iso_week:02d}/{iso_year}",
        "monthCode": f"Tháng {now.month:02d}/{now.year}",
        "generatedAt": now.strftime("%d/%m/%Y %H:%M"),
        "snapshotDate": rf.get("snapshotDate", now.strftime("%Y-%m-%d")),
        "sourceDates": {
            "master": _file_date(MASTER_XLSX),
            "grades": _file_date(S360_PATH),
            "weekly": _file_date(RISK_PATH),
        },
        "summary": {
            "ALL": {"ret": pack_ret(("ALL", "ALL", "ALL")), "acad": pack_acad(("ALL", "ALL", "ALL")), "tiers": pack_tier(("ALL", "ALL", "ALL"))},
            "HN": {"ret": pack_ret(("ALL", "HN", "ALL")), "acad": pack_acad(("ALL", "HN", "ALL")), "tiers": pack_tier(("ALL", "HN", "ALL"))},
            "HCM": {"ret": pack_ret(("ALL", "HCM", "ALL")), "acad": pack_acad(("ALL", "HCM", "ALL")), "tiers": pack_tier(("ALL", "HCM", "ALL"))},
        },
        "weeklyOps": _build_weekly_ops_fast(rf, k24_active_abs),
        "statusRisk": _build_academic_status_risk_fast(rf, k24_active_abs),
        "weeklyTrend": _build_weekly_trend(),
        "cohorts": by_cohort,
    }
    payload["snapshots"] = _record_weekly_snapshot(payload)
    return payload


def build_ceo_ptit_html(data: dict[str, Any]) -> tuple[Path, Path]:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    payload_js = json.dumps(data, ensure_ascii=False)
    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Báo Cáo Điều Hành Hệ Đại Học PTIT</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0/dist/chartjs-plugin-datalabels.min.js"></script>
  <style>
    :root {{
      --bg: #F8FAFC; --card: #FFFFFF; --border: #E2E8F0; --border-strong: #CBD5E1;
      --text: #0F172A; --muted: #64748B; --hn: #1E293B; --hcm: #B91C1C;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: 'Be Vietnam Pro', system-ui, sans-serif; background: var(--bg); color: var(--text); overflow-x: hidden; }}
    .wrap {{ max-width: 1340px; margin: 0 auto; padding: 22px 20px 56px; }}
    .hdr {{ background: var(--card); border: 1px solid var(--border); border-top: 3px solid var(--hcm); border-radius: 12px; padding: 20px 24px; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px; }}
    .hdr h1 {{ margin: 0; font-size: 20px; font-weight: 800; color: var(--hn); letter-spacing: -0.2px; }}
    .hdr-sub {{ font-size: 13px; color: var(--muted); margin-top: 6px; line-height: 1.5; }}
    .badge-date {{ padding: 6px 12px; border-radius: 8px; background: #F1F5F9; color: var(--hn); font-size: 12px; font-weight: 700; white-space: nowrap; }}
    .filter-bar {{ display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 10px 14px; margin-bottom: 18px; position: sticky; top: 8px; z-index: 20; box-shadow: 0 2px 6px rgba(15,23,42,0.04); }}
    .seg {{ display: inline-flex; gap: 6px; flex-wrap: wrap; }}
    .seg button {{ border: 1px solid var(--border); background: #FFFFFF; color: var(--hn); font-family: inherit; font-size: 12.5px; font-weight: 600; padding: 7px 14px; border-radius: 8px; cursor: pointer; transition: all .15s; }}
    .seg button:hover {{ border-color: var(--hn); background: #F8FAFC; }}
    .seg button.active {{ background: var(--hn); color: #FFFFFF; border-color: var(--hn); }}
    .sec-head {{ display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; margin: 22px 0 12px; padding-bottom: 8px; border-bottom: 1px solid var(--border); }}
    .sec-head:first-of-type {{ margin-top: 6px; }}
    .sec-title {{ font-size: 13px; font-weight: 800; color: var(--hn); text-transform: uppercase; letter-spacing: 0.4px; }}
    .sec-tag {{ font-size: 11px; font-weight: 700; color: var(--muted); background: #F1F5F9; padding: 4px 10px; border-radius: 6px; white-space: nowrap; }}
    .kpi-grid-4 {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }}
    .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; }}
    .kpi-top {{ display: flex; justify-content: space-between; align-items: baseline; }}
    .kpi-lbl {{ font-size: 11.5px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: 0.3px; white-space: nowrap; }}
    .kpi-val {{ font-size: 28px; font-weight: 800; color: var(--hn); margin: 8px 0 2px; font-variant-numeric: tabular-nums; }}
    .kpi-val.accent {{ color: var(--hcm); }}
    .kpi-sub {{ font-size: 12px; color: var(--muted); margin-bottom: 10px; }}
    .c-lines {{ font-size: 12.5px; border-top: 1px solid #F1F5F9; padding-top: 10px; display: flex; flex-direction: column; gap: 6px; }}
    .m-row {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
    .m-row span {{ color: var(--muted); white-space: nowrap; }}
    .m-row b {{ color: var(--text); font-variant-numeric: tabular-nums; text-align: right; white-space: nowrap; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-bottom: 16px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; min-width: 0; margin-bottom: 16px; }}
    .card-head {{ display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }}
    .card h3 {{ margin: 0; font-size: 14.5px; font-weight: 800; color: var(--hn); }}
    .card .note {{ font-size: 12px; color: var(--muted); margin-top: 3px; }}
    .chart-box {{ position: relative; height: 270px; width: 100%; }}
    .chart-box-tall {{ position: relative; height: 290px; width: 100%; }}
    .chart-box-sm {{ position: relative; height: 150px; width: 100%; }}
    .campus-split {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin-top: 8px; }}
    .campus-panel {{ border: 1px solid var(--border); border-radius: 10px; overflow: hidden; background: #FFFFFF; min-width: 0; }}
    .campus-hdr {{ padding: 10px 14px; font-size: 13px; font-weight: 800; color: #FFFFFF; display: flex; justify-content: space-between; align-items: center; }}
    .campus-hdr.hn {{ background: var(--hn); }}
    .campus-hdr.hcm {{ background: var(--hcm); }}
    .tbl-wrap {{ width: 100%; overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
    th {{ background: #F8FAFC; color: var(--muted); font-size: 10px; text-transform: uppercase; letter-spacing: 0.2px; font-weight: 700; padding: 9px 7px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }}
    td {{ padding: 9px 7px; border-bottom: 1px solid #F1F5F9; vertical-align: middle; line-height: 1.4; white-space: nowrap; }}
    th:first-child, td:first-child {{ padding-left: 12px; }}
    th:last-child, td:last-child {{ padding-right: 12px; }}
    tr.tot-row td {{ background: #F8FAFC; font-weight: 700; border-top: 1px solid var(--border-strong); border-bottom: none; }}
    .r {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .txt-alert {{ color: var(--hcm); font-weight: 700; }}
    .summary-box {{ background: #FFFFFF; border: 1px solid var(--border); border-left: 3px solid var(--hn); border-radius: 10px; padding: 16px 20px; }}
    .summary-box h4 {{ margin: 0 0 10px; font-size: 13.5px; font-weight: 800; color: var(--hn); text-transform: uppercase; letter-spacing: 0.3px; }}
    .summary-list {{ margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.75; color: var(--text); }}
    .summary-list li {{ margin-bottom: 8px; }}
    @media (max-width: 1120px) {{ .campus-split {{ grid-template-columns: 1fr; }} }}
    @media (max-width: 1024px) {{ .kpi-grid-4 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
    @media (max-width: 720px) {{ .kpi-grid-4, .grid-2 {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1>BÁO CÁO ĐIỀU HÀNH HỆ ĐẠI HỌC PTIT</h1>
      <div class="hdr-sub" id="hdrMeta">Tổng hợp chỉ số vận hành theo tuần và chất lượng đào tạo chốt theo tháng giữa Hà Nội và TP.HCM</div>
    </div>
    <div class="badge-date" id="liveBadge">Cập nhật định kỳ</div>
  </div>

  <div class="filter-bar">
    <div class="seg" id="segCohort">
      <button class="active" data-coh="ALL">Tổng quan 3 khóa</button>
      <button data-coh="KS24">Khóa KS24</button>
      <button data-coh="KS25">Khóa KS25</button>
      <button data-coh="KS26">Khóa KS26</button>
    </div>
    <div style="font-size:12px;color:var(--muted);">Phân bổ theo khóa gốc nhập học · Trình tự KS24 đến KS26</div>
  </div>

  <div class="sec-head" id="secWeeklyHead">
    <div class="sec-title">I. Chỉ số vận hành tuần</div>
    <div class="sec-tag" id="tagWeekly">Cập nhật hàng tuần</div>
  </div>

  <div class="kpi-grid-4" id="kpiWeekly"></div>

  <div class="grid-2" id="weeklyChartsRow">
    <div class="card" style="margin-bottom:0;">
      <div class="card-head">
        <div>
          <h3 id="chW1Title">1. Tỷ lệ đủ điều kiện dự thi theo tuần</h3>
          <div class="note" id="chW1Note">Tỷ lệ sinh viên đạt ngưỡng chuyên cần và bài tập để dự thi qua các tuần</div>
        </div>
      </div>
      <div class="chart-box"><canvas id="chW1"></canvas></div>
    </div>
    <div class="card" style="margin-bottom:0;">
      <div class="card-head">
        <div>
          <h3 id="chW2Title">2. Tỷ lệ chuyên cần đạt chuẩn theo tuần</h3>
          <div class="note" id="chW2Note">Tỷ lệ sinh viên đảm bảo số buổi đi học theo quy định qua các tuần</div>
        </div>
      </div>
      <div class="chart-box"><canvas id="chW2"></canvas></div>
    </div>
  </div>

  <div class="sec-head">
    <div class="sec-title">II. Chỉ số chất lượng đào tạo và đầu ra</div>
    <div class="sec-tag" id="tagMonthly">Chốt theo tháng và hết môn</div>
  </div>

  <div class="kpi-grid-4" id="kpiMonthly"></div>

  <div class="grid-2" id="monthlyChartsRow">
    <div class="card" style="margin-bottom:0;">
      <div class="card-head">
        <div>
          <h3 id="chM1Title">3. Tỷ lệ duy trì sĩ số (KS24 → KS26)</h3>
          <div class="note" id="chM1Note">Tỷ lệ sinh viên đang học trên tổng sinh viên đã nhập học theo khóa gốc</div>
        </div>
      </div>
      <div class="chart-box"><canvas id="chM1"></canvas></div>
    </div>
    <div class="card" style="margin-bottom:0;">
      <div class="card-head">
        <div>
          <h3 id="chM2Title">4. Tỷ lệ qua môn chính thức (KS24 → KS26)</h3>
          <div class="note" id="chM2Note">Tỷ lệ lượt môn đạt trên tổng lượt môn đã chốt điểm giữa Hà Nội và TP.HCM</div>
        </div>
      </div>
      <div class="chart-box"><canvas id="chM2"></canvas></div>
    </div>
  </div>

  <div class="card">
    <div class="card-head">
      <div>
        <h3 id="chM4Title">5. Số lượng Bảo lưu, Thôi học và Dự báo nguy cơ học vụ</h3>
        <div class="note" id="chM4Note">Tổng hợp số sinh viên bảo lưu, thôi học thực tế và dự báo nguy cơ học vụ theo từng khóa và toàn hệ (KS24 → KS26)</div>
      </div>
    </div>
    <div class="chart-box"><canvas id="chM4"></canvas></div>
  </div>

  <div class="card">
    <div class="card-head">
      <div>
        <h3 id="chM3Title">6. Cơ cấu học lực theo cơ sở</h3>
        <div class="note" id="chM3Note">Tỷ trọng 4 mức Giỏi, Khá, Trung bình và Yếu trên thang 100% tính từ điểm thi và đồ án</div>
      </div>
    </div>
    <div class="chart-box-tall" id="chM3Wrap"><canvas id="chM3"></canvas></div>
  </div>

  <div class="card">
    <div class="card-head">
      <div>
        <h3 id="tblTitle">7. Chi tiết theo từng Cơ sở</h3>
        <div class="note" id="tblNote">Tách riêng Cụm Hà Nội và Cụm TP.HCM theo trình tự khóa KS24 đến KS26</div>
      </div>
    </div>
    <div class="campus-split" id="campusTables"></div>
  </div>

  <div class="summary-box">
    <h4 id="sumTitle">Tóm tắt thực trạng số liệu</h4>
    <ul class="summary-list" id="sumList"></ul>
  </div>
</div>

<script>
Chart.register(ChartDataLabels);
const DATA = {payload_js};
let activeCoh = 'ALL';
let charts = {{}};

const COL_HN = '#1E293B';
const COL_HCM = '#B91C1C';

function pct(v) {{
  return v == null ? '—' : Number(v).toFixed(1) + '%';
}}

function mRow(label, value, alert) {{
  const cls = alert ? ' class="txt-alert"' : '';
  return `<div class="m-row"><span>${{label}}</span><b${{cls}}>${{value}}</b></div>`;
}}

function destroyChart(id) {{
  if (charts[id]) {{
    charts[id].destroy();
    delete charts[id];
  }}
}}

function renderHeader() {{
  document.getElementById('liveBadge').textContent = `${{DATA.weekCode}} · Chốt ${{DATA.snapshotDate}}`;
  document.getElementById('tagWeekly').textContent = `Chu kỳ tuần · Cập nhật ${{DATA.sourceDates.weekly}}`;
  document.getElementById('tagMonthly').textContent = `Chu kỳ tháng · Sĩ số ${{DATA.sourceDates.master}} · Điểm môn ${{DATA.sourceDates.grades}}`;
  document.getElementById('hdrMeta').innerHTML =
    `Hệ Đại học PTIT — So sánh cơ sở Hà Nội và TP.HCM · Xuất bản lúc <b>${{DATA.generatedAt}}</b>`;
}}

function deltaTxt(curr, prev) {{
  if (curr == null || prev == null) return '';
  const d = Number((curr - prev).toFixed(1));
  const sign = d > 0 ? '+' : '';
  return ` · So tuần trước: ${{sign}}${{d.toFixed(1)}}%`;
}}

function renderKpis() {{
  const wHead = document.getElementById('secWeeklyHead');
  const wGrid = document.getElementById('kpiWeekly');
  const mGrid = document.getElementById('kpiMonthly');

  const hasWeekly = DATA.weeklyOps[activeCoh] && DATA.weeklyOps[activeCoh].ALL;

  if (hasWeekly) {{
    wHead.style.display = 'flex';
    wGrid.style.display = 'grid';
    const w = DATA.weeklyOps[activeCoh];
    const rAll = activeCoh === 'ALL' ? DATA.summary.ALL.ret : DATA.cohorts[activeCoh].ret.ALL;
    const rHN = activeCoh === 'ALL' ? DATA.summary.HN.ret : DATA.cohorts[activeCoh].ret.HN;
    const rHCM = activeCoh === 'ALL' ? DATA.summary.HCM.ret : DATA.cohorts[activeCoh].ret.HCM;
    const wAll = w.ALL, wHN = w.HN, wHCM = w.HCM;
    const sr = DATA.statusRisk[activeCoh];
    const srAll = sr.ALL, srHN = sr.HN, srHCM = sr.HCM;
    const tr = DATA.weeklyTrend[activeCoh] || [];
    const curTr = tr.length >= 2 ? tr[tr.length - 1] : null;
    const prevTr = tr.length >= 2 ? tr[tr.length - 2] : null;
    const elSub = curTr ? `${{wAll.elig}}/${{wAll.total}} SV${{deltaTxt((curTr.hnElig + curTr.hcmElig)/2, (prevTr.hnElig + prevTr.hcmElig)/2)}}` : `${{wAll.elig}} / ${{wAll.total}} SV môn đang học`;
    const ccSub = curTr ? `SV đi học đúng quy định${{deltaTxt((curTr.hnCc + curTr.hcmCc)/2, (prevTr.hnCc + prevTr.hcmCc)/2)}}` : 'SV đi học đúng quy định tuần này';

    wGrid.innerHTML = `
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Sĩ số đang học</div></div>
        <div class="kpi-val">${{rAll.active.toLocaleString('vi-VN')}}</div>
        <div class="kpi-sub">Tổng đã nhập học: ${{rAll.total.toLocaleString('vi-VN')}} SV</div>
        <div class="c-lines">
          ${{mRow('Hà Nội', `${{rHN.active}} / ${{rHN.total}} SV`)}}
          ${{mRow('TP.HCM', `${{rHCM.active}} / ${{rHCM.total}} SV`)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Đủ điều kiện dự thi</div></div>
        <div class="kpi-val">${{pct(wAll.eligPct)}}</div>
        <div class="kpi-sub">${{elSub}}</div>
        <div class="c-lines">
          ${{mRow('Hà Nội', `${{pct(wHN.eligPct)}} · ${{wHN.elig}}/${{wHN.total}}`)}}
          ${{mRow('TP.HCM', `${{pct(wHCM.eligPct)}} · ${{wHCM.elig}}/${{wHCM.total}}`, wHCM.eligPct < wHN.eligPct - 2)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Chuyên cần đạt chuẩn</div></div>
        <div class="kpi-val">${{pct(wAll.ccOkPct)}}</div>
        <div class="kpi-sub">${{ccSub}}</div>
        <div class="c-lines">
          ${{mRow('Hà Nội', pct(wHN.ccOkPct))}}
          ${{mRow('TP.HCM', pct(wHCM.ccOkPct), wHCM.ccOkPct < wHN.ccOkPct - 3)}}
        </div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><div class="kpi-lbl">Dự báo nguy cơ học vụ</div></div>
        <div class="kpi-val accent">${{srAll.risk}} SV</div>
        <div class="kpi-sub">Chiếm ${{pct(srAll.riskPct)}} · Nghỉ nặng, đơn phép, vắng kéo dài</div>
        <div class="c-lines">
          ${{mRow('Hà Nội', `${{srHN.risk}} SV · ${{pct(srHN.riskPct)}}`)}}
          ${{mRow('TP.HCM', `${{srHCM.risk}} SV · ${{pct(srHCM.riskPct)}}`, srHCM.riskPct > srHN.riskPct + 3)}}
        </div>
      </div>
    `;
  }} else {{
    wHead.style.display = 'none';
    wGrid.style.display = 'none';
    wGrid.innerHTML = '';
  }}

  // TẦNG II: 4 KPI CHẤT LƯỢNG CHỐT THEO THÁNG
  const rA = activeCoh === 'ALL' ? DATA.summary.ALL.ret : DATA.cohorts[activeCoh].ret.ALL;
  const rH = activeCoh === 'ALL' ? DATA.summary.HN.ret : DATA.cohorts[activeCoh].ret.HN;
  const rM = activeCoh === 'ALL' ? DATA.summary.HCM.ret : DATA.cohorts[activeCoh].ret.HCM;
  const aA = activeCoh === 'ALL' ? DATA.summary.ALL.acad : DATA.cohorts[activeCoh].acad.ALL;
  const aH = activeCoh === 'ALL' ? DATA.summary.HN.acad : DATA.cohorts[activeCoh].acad.HN;
  const aM = activeCoh === 'ALL' ? DATA.summary.HCM.acad : DATA.cohorts[activeCoh].acad.HCM;
  const tA = activeCoh === 'ALL' ? DATA.summary.ALL.tiers : DATA.cohorts[activeCoh].tiers.ALL;
  const tH = activeCoh === 'ALL' ? DATA.summary.HN.tiers : DATA.cohorts[activeCoh].tiers.HN;
  const tM = activeCoh === 'ALL' ? DATA.summary.HCM.tiers : DATA.cohorts[activeCoh].tiers.HCM;

  mGrid.innerHTML = `
    <div class="kpi">
      <div class="kpi-top"><div class="kpi-lbl">Duy trì sĩ số lũy kế</div></div>
      <div class="kpi-val">${{pct(rA.retentionPct)}}</div>
      <div class="kpi-sub">Bảo lưu: ${{rA.bl}} SV · Thôi học: ${{rA.th}} SV</div>
      <div class="c-lines">
        ${{mRow('Hà Nội', `${{pct(rH.retentionPct)}} · ${{rH.active}}/${{rH.total}}`)}}
        ${{mRow('TP.HCM', `${{pct(rM.retentionPct)}} · ${{rM.active}}/${{rM.total}}`, rM.retentionPct < rH.retentionPct - 5)}}
      </div>
    </div>
    <div class="kpi">
      <div class="kpi-top"><div class="kpi-lbl">Tỷ lệ qua môn chính thức</div></div>
      <div class="kpi-val">${{aA ? pct(aA.passPct) : '—'}}</div>
      <div class="kpi-sub">Tính trên các môn đã chốt điểm</div>
      <div class="c-lines">
        ${{aH ? mRow('Hà Nội', pct(aH.passPct)) : mRow('Giai đoạn', 'Năm cuối')}}
        ${{aM ? mRow('TP.HCM', pct(aM.passPct), aH && aM.passPct < aH.passPct - 5) : mRow('Trạng thái', 'Chờ tốt nghiệp')}}
      </div>
    </div>
    <div class="kpi">
      <div class="kpi-top"><div class="kpi-lbl">Học lực Khá – Giỏi</div></div>
      <div class="kpi-val">${{tA ? pct(tA.khaGioiPct) : '—'}}</div>
      <div class="kpi-sub">Tính từ điểm thi và đồ án thực tế</div>
      <div class="c-lines">
        ${{tH ? mRow('Hà Nội', pct(tH.khaGioiPct)) : mRow('Giai đoạn', 'Năm cuối')}}
        ${{tM ? mRow('TP.HCM', pct(tM.khaGioiPct), tH && tM.khaGioiPct < tH.khaGioiPct - 8) : ''}}
      </div>
    </div>
    <div class="kpi">
      <div class="kpi-top"><div class="kpi-lbl">Bảo lưu và Thôi học</div></div>
      <div class="kpi-val accent">${{rA.bl + rA.th}} SV</div>
      <div class="kpi-sub">Bảo lưu: ${{rA.bl}} SV · Thôi học: ${{rA.th}} SV</div>
      <div class="c-lines">
        ${{mRow('Hà Nội', `${{rH.bl + rH.th}} SV · ${{pct(rH.reservePct + rH.dropoutPct)}}`)}}
        ${{mRow('TP.HCM', `${{rM.bl + rM.th}} SV · ${{pct(rM.reservePct + rM.dropoutPct)}}`, (rM.reservePct + rM.dropoutPct) > (rH.reservePct + rH.dropoutPct) + 5)}}
      </div>
    </div>
  `;
}}

function makeLineChart(canvasId, labels, hnData, hcmData, yMin, yMax) {{
  destroyChart(canvasId);
  const safeMax = Math.max(yMax, 108);
  charts[canvasId] = new Chart(document.getElementById(canvasId), {{
    type: 'line',
    data: {{
      labels,
      datasets: [
        {{
          label: 'Hà Nội',
          data: hnData,
          borderColor: COL_HN,
          backgroundColor: COL_HN,
          borderWidth: 2.5,
          pointRadius: 4.5,
          pointHoverRadius: 6,
          tension: 0.2,
          fill: false
        }},
        {{
          label: 'TP.HCM',
          data: hcmData,
          borderColor: COL_HCM,
          backgroundColor: COL_HCM,
          borderWidth: 2.5,
          pointRadius: 4.5,
          pointHoverRadius: 6,
          tension: 0.2,
          fill: false
        }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      layout: {{ padding: {{ top: 26, bottom: 10, left: 18, right: 24 }} }},
      plugins: {{
        legend: {{
          position: 'top', align: 'start',
          labels: {{
            usePointStyle: false, boxWidth: 12, boxHeight: 3, padding: 14,
            color: '#334155', font: {{ size: 11.5, weight: '600' }}
          }}
        }},
        datalabels: {{
          align: (ctx) => {{
            const i = ctx.dataIndex;
            const v0 = ctx.chart.data.datasets[0].data[i];
            const v1 = ctx.chart.data.datasets[1].data[i];
            if (ctx.datasetIndex === 0) return v0 >= v1 ? 'top' : 'bottom';
            return v1 > v0 ? 'top' : 'bottom';
          }},
          offset: 7,
          clamp: true,
          color: (ctx) => ctx.datasetIndex === 0 ? COL_HN : COL_HCM,
          font: {{ size: 10.5, weight: '700' }},
          formatter: (v) => v.toFixed(1) + '%'
        }}
      }},
      scales: {{
        y: {{
          min: yMin,
          max: safeMax,
          ticks: {{
            callback: v => v <= 100 ? v + '%' : '',
            color: '#64748B',
            font: {{ size: 11 }}
          }},
          grid: {{ color: '#F1F5F9' }}
        }},
        x: {{ grid: {{ display: false }}, ticks: {{ color: '#334155', font: {{ size: 11.5, weight: '600' }} }} }}
      }}
    }}
  }});
}}

function makeGroupedBarChart(canvasId, labels, hnData, hcmData, yMax) {{
  destroyChart(canvasId);
  charts[canvasId] = new Chart(document.getElementById(canvasId), {{
    type: 'bar',
    data: {{
      labels,
      datasets: [
        {{ label: 'Hà Nội', data: hnData, backgroundColor: COL_HN, borderRadius: 4, maxBarThickness: 32 }},
        {{ label: 'TP.HCM', data: hcmData, backgroundColor: COL_HCM, borderRadius: 4, maxBarThickness: 32 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      layout: {{ padding: {{ top: 22 }} }},
      plugins: {{
        legend: {{
          position: 'top', align: 'start',
          labels: {{
            usePointStyle: false, boxWidth: 10, boxHeight: 10, padding: 14,
            color: '#334155', font: {{ size: 11.5, weight: '600' }}
          }}
        }},
        datalabels: {{
          anchor: 'end', align: 'top', offset: 2,
          color: '#334155', font: {{ size: 10.5, weight: '700' }},
          formatter: v => v.toFixed(1) + '%'
        }}
      }},
      scales: {{
        y: {{ beginAtZero: true, max: yMax, ticks: {{ callback: v => v + '%', stepSize: 20, color: '#64748B', font: {{ size: 11 }} }}, grid: {{ color: '#F1F5F9' }} }},
        x: {{ grid: {{ display: false }}, ticks: {{ color: '#334155', font: {{ size: 11.5, weight: '600' }} }} }}
      }}
    }}
  }});
}}

function makeCountBarChart(canvasId, labels, datasets) {{
  destroyChart(canvasId);
  charts[canvasId] = new Chart(document.getElementById(canvasId), {{
    type: 'bar',
    data: {{ labels, datasets }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      layout: {{ padding: {{ top: 24 }} }},
      plugins: {{
        legend: {{
          position: 'top', align: 'start',
          labels: {{
            usePointStyle: false, boxWidth: 10, boxHeight: 10, padding: 14,
            color: '#334155', font: {{ size: 11.5, weight: '600' }}
          }}
        }},
        datalabels: {{
          anchor: 'end', align: 'top', offset: 2,
          color: '#334155', font: {{ size: 10.5, weight: '700' }},
          formatter: v => v > 0 ? v + ' SV' : '0'
        }}
      }},
      scales: {{
        y: {{ beginAtZero: true, grace: '15%', ticks: {{ color: '#64748B', font: {{ size: 11 }} }}, grid: {{ color: '#F1F5F9' }} }},
        x: {{ grid: {{ display: false }}, ticks: {{ color: '#0F172A', font: {{ size: 12, weight: '600' }} }} }}
      }}
    }}
  }});
}}

function makeStackedHorizontalBar(canvasId, labels, datasets) {{
  destroyChart(canvasId);
  charts[canvasId] = new Chart(document.getElementById(canvasId), {{
    type: 'bar',
    data: {{ labels, datasets }},
    options: {{
      indexAxis: 'y',
      responsive: true, maintainAspectRatio: false,
      plugins: {{
        legend: {{
          position: 'top', align: 'start',
          labels: {{
            usePointStyle: false, boxWidth: 10, boxHeight: 10, padding: 14,
            color: '#334155', font: {{ size: 11.5, weight: '600' }}
          }}
        }},
        datalabels: {{
          color: (ctx) => ctx.dataset.labelColor || '#FFFFFF',
          font: {{ size: 10.5, weight: '700' }},
          formatter: v => v >= 8.0 ? v.toFixed(1) + '%' : ''
        }}
      }},
      scales: {{
        x: {{ stacked: true, min: 0, max: 100, ticks: {{ callback: v => v + '%', stepSize: 20, color: '#64748B', font: {{ size: 11 }} }}, grid: {{ color: '#F1F5F9' }} }},
        y: {{ stacked: true, grid: {{ display: false }}, ticks: {{ color: '#0F172A', font: {{ size: 12, weight: '600' }} }} }}
      }}
    }}
  }});
}}

function renderCharts() {{
  // TẦNG I: BIỂU ĐỒ ĐƯỜNG VẬN HÀNH THEO TUẦN
  const wRow = document.getElementById('weeklyChartsRow');
  const trend = DATA.weeklyTrend[activeCoh] || [];
  if (trend.length >= 2) {{
    wRow.style.display = 'grid';
    const scopeTxt = activeCoh === 'ALL' ? '20 lớp môn chuyên ngành KS25 và KS26' : `Khóa ${{activeCoh}}`;
    document.getElementById('chW1Title').textContent = '1. Tỷ lệ đủ điều kiện dự thi theo tuần';
    document.getElementById('chW1Note').textContent = `So sánh qua các tuần trên ${{scopeTxt}} giữa Hà Nội và TP.HCM`;
    document.getElementById('chW2Title').textContent = '2. Tỷ lệ chuyên cần đạt chuẩn theo tuần';
    document.getElementById('chW2Note').textContent = `So sánh qua các tuần trên ${{scopeTxt}} giữa Hà Nội và TP.HCM`;

    const lbls = trend.map(x => x.label);
    const allEl = trend.flatMap(x => [x.hnElig, x.hcmElig]);
    const elMin = Math.max(40, Math.floor((Math.min(...allEl) - 10) / 5) * 5);
    makeLineChart('chW1', lbls, trend.map(x => x.hnElig), trend.map(x => x.hcmElig), elMin, 108);

    const allCc = trend.flatMap(x => [x.hnCc, x.hcmCc]);
    const ccMin = Math.max(40, Math.floor((Math.min(...allCc) - 10) / 5) * 5);
    makeLineChart('chW2', lbls, trend.map(x => x.hnCc), trend.map(x => x.hcmCc), ccMin, 108);
  }} else {{
    wRow.style.display = 'none';
    destroyChart('chW1');
    destroyChart('chW2');
  }}

  const hasWCharts = trend.length >= 2;
  const nOff = hasWCharts ? 2 : 0;
  // TẦNG II: CHẤT LƯỢNG ĐÀO TẠO & ĐẦU RA (3 khóa đang vận hành: KS24 → KS26)
  const mRow = document.getElementById('monthlyChartsRow');
  const m3Wrap = document.getElementById('chM3Wrap');

  if (activeCoh === 'ALL') {{
    mRow.style.display = 'grid';
    const cAll = ['KS24', 'KS25', 'KS26'];
    document.getElementById('chM1Title').textContent = `${{nOff + 1}}. Tỷ lệ duy trì sĩ số (KS24 → KS26)`;
    document.getElementById('chM1Note').textContent = 'Tỷ lệ sinh viên đang học trên tổng sinh viên đã nhập học theo khóa gốc';
    makeLineChart(
      'chM1', cAll,
      cAll.map(c => DATA.cohorts[c].ret.HN.retentionPct),
      cAll.map(c => DATA.cohorts[c].ret.HCM.retentionPct),
      60, 108
    );

    document.getElementById('chM2Title').textContent = `${{nOff + 2}}. Tỷ lệ qua môn chính thức (KS24 → KS26)`;
    document.getElementById('chM2Note').textContent = 'Tỷ lệ lượt môn đạt trên tổng lượt môn đã chốt điểm giữa Hà Nội và TP.HCM';
    makeGroupedBarChart(
      'chM2', cAll,
      cAll.map(c => DATA.cohorts[c].acad.HN.passPct),
      cAll.map(c => DATA.cohorts[c].acad.HCM.passPct),
      110
    );

    document.getElementById('chM4Title').textContent = `${{nOff + 3}}. Số lượng Bảo lưu, Thôi học và Dự báo nguy cơ học vụ`;
    document.getElementById('chM4Note').textContent = 'Tổng hợp số sinh viên bảo lưu, thôi học thực tế và dự báo nguy cơ học vụ theo từng khóa và toàn hệ';
    const cList = ['KS24', 'KS25', 'KS26'];
    const srFor = (co) => (DATA.statusRisk[co] && DATA.statusRisk[co].ALL) ? DATA.statusRisk[co].ALL.risk : 0;
    makeCountBarChart('chM4', ['KS24', 'KS25', 'KS26', 'Tổng hệ'], [
      {{ label: 'Đang bảo lưu', data: [...cList.map(c => DATA.cohorts[c].ret.ALL.bl), DATA.summary.ALL.ret.bl], backgroundColor: '#94A3B8', borderRadius: 4, maxBarThickness: 30 }},
      {{ label: 'Đã thôi học', data: [...cList.map(c => DATA.cohorts[c].ret.ALL.th), DATA.summary.ALL.ret.th], backgroundColor: COL_HN, borderRadius: 4, maxBarThickness: 30 }},
      {{ label: 'Dự báo nguy cơ học vụ', data: [...cList.map(c => srFor(c)), DATA.statusRisk.ALL.ALL.risk], backgroundColor: COL_HCM, borderRadius: 4, maxBarThickness: 30 }}
    ]);

    m3Wrap.className = 'chart-box-tall';
    document.getElementById('chM3Title').textContent = `${{nOff + 4}}. Cơ cấu học lực từng khóa theo cơ sở (KS24 → KS26)`;
    document.getElementById('chM3Note').textContent = 'Tỷ trọng 4 mức Giỏi, Khá, Trung bình và Yếu trên thang 100% tính từ điểm thi và đồ án';
    const rowSpecs = [
      ['KS24 · Hà Nội', DATA.cohorts.KS24.tiers.HN],
      ['KS24 · TP.HCM', DATA.cohorts.KS24.tiers.HCM],
      ['KS25 · Hà Nội', DATA.cohorts.KS25.tiers.HN],
      ['KS25 · TP.HCM', DATA.cohorts.KS25.tiers.HCM],
      ['KS26 · Hà Nội', DATA.cohorts.KS26.tiers.HN],
      ['KS26 · TP.HCM', DATA.cohorts.KS26.tiers.HCM]
    ];
    makeStackedHorizontalBar('chM3', rowSpecs.map(x => x[0]), [
      {{ label: 'Giỏi', data: rowSpecs.map(x => x[1].gioiPct), backgroundColor: '#0F172A', labelColor: '#FFFFFF', barThickness: 22 }},
      {{ label: 'Khá', data: rowSpecs.map(x => x[1].khaPct), backgroundColor: '#475569', labelColor: '#FFFFFF', barThickness: 22 }},
      {{ label: 'Trung bình', data: rowSpecs.map(x => x[1].tbPct), backgroundColor: '#CBD5E1', labelColor: '#0F172A', barThickness: 22 }},
      {{ label: 'Yếu', data: rowSpecs.map(x => x[1].yeuPct), backgroundColor: '#B91C1C', labelColor: '#FFFFFF', barThickness: 22 }}
    ]);
  }} else {{
    const c = DATA.cohorts[activeCoh];
    if (c.acad.ALL && c.tiers.ALL) {{
      mRow.style.display = 'grid';
      document.getElementById('chM1Title').textContent = `${{nOff + 1}}. Đối chiếu 3 chỉ số đầu ra Khóa ${{activeCoh}}`;
      document.getElementById('chM1Note').textContent = 'So sánh trực diện Hà Nội và TP.HCM về duy trì sĩ số, qua môn và học lực Khá – Giỏi';
      makeGroupedBarChart(
        'chM1', ['Duy trì sĩ số', 'Tỷ lệ qua môn', 'Học lực Khá – Giỏi'],
        [c.ret.HN.retentionPct, c.acad.HN.passPct, c.tiers.HN.khaGioiPct],
        [c.ret.HCM.retentionPct, c.acad.HCM.passPct, c.tiers.HCM.khaGioiPct],
        110
      );

      document.getElementById('chM2Title').textContent = `${{nOff + 2}}. Tỷ lệ qua môn theo ngành Khóa ${{activeCoh}}`;
      document.getElementById('chM2Note').textContent = 'Đối chiếu ngành CNTT và ngành QTKD giữa hai cơ sở';
      const mLbls = [], mHN = [], mHCM = [];
      for (const mj of ['CNTT', 'QTKD']) {{
        const ah = c.acad[`${{mj}}_HN`], am = c.acad[`${{mj}}_HCM`];
        if (ah || am) {{
          mLbls.push(mj);
          mHN.push(ah ? ah.passPct : 0);
          mHCM.push(am ? am.passPct : 0);
        }}
      }}
      makeGroupedBarChart('chM2', mLbls, mHN, mHCM, 110);

      const srC = DATA.statusRisk[activeCoh];
      document.getElementById('chM4Title').textContent = `${{nOff + 3}}. Bảo lưu, Thôi học và Dự báo nguy cơ Khóa ${{activeCoh}}`;
      document.getElementById('chM4Note').textContent = 'Đối chiếu số lượng giữa cơ sở Hà Nội, TP.HCM và tổng khóa';
      makeCountBarChart('chM4', ['Hà Nội', 'TP.HCM', `Tổng ${{activeCoh}}`], [
        {{ label: 'Đang bảo lưu', data: [c.ret.HN.bl, c.ret.HCM.bl, c.ret.ALL.bl], backgroundColor: '#94A3B8', borderRadius: 4, maxBarThickness: 32 }},
        {{ label: 'Đã thôi học', data: [c.ret.HN.th, c.ret.HCM.th, c.ret.ALL.th], backgroundColor: COL_HN, borderRadius: 4, maxBarThickness: 32 }},
        {{ label: 'Dự báo nguy cơ học vụ', data: [srC && srC.HN ? srC.HN.risk : 0, srC && srC.HCM ? srC.HCM.risk : 0, srC && srC.ALL ? srC.ALL.risk : 0], backgroundColor: COL_HCM, borderRadius: 4, maxBarThickness: 32 }}
      ]);

      m3Wrap.className = 'chart-box-sm';
      document.getElementById('chM3Title').textContent = `${{nOff + 4}}. Cơ cấu học lực Khóa ${{activeCoh}}`;
      document.getElementById('chM3Note').textContent = 'Tỷ trọng 4 mức học lực trên thang 100% giữa hai cơ sở';
      makeStackedHorizontalBar('chM3', ['Cơ sở Hà Nội', 'Cơ sở TP.HCM'], [
        {{ label: 'Giỏi', data: [c.tiers.HN.gioiPct, c.tiers.HCM.gioiPct], backgroundColor: '#0F172A', labelColor: '#FFFFFF', barThickness: 26 }},
        {{ label: 'Khá', data: [c.tiers.HN.khaPct, c.tiers.HCM.khaPct], backgroundColor: '#475569', labelColor: '#FFFFFF', barThickness: 26 }},
        {{ label: 'Trung bình', data: [c.tiers.HN.tbPct, c.tiers.HCM.tbPct], backgroundColor: '#CBD5E1', labelColor: '#0F172A', barThickness: 26 }},
        {{ label: 'Yếu', data: [c.tiers.HN.yeuPct, c.tiers.HCM.yeuPct], backgroundColor: '#B91C1C', labelColor: '#FFFFFF', barThickness: 26 }}
      ]);
    }} else {{
      mRow.style.display = 'none';
      destroyChart('chM1');
      destroyChart('chM2');
      m3Wrap.className = 'chart-box-sm';
      document.getElementById('chM3Title').textContent = `Cơ cấu trạng thái học vụ Khóa ${{activeCoh}}`;
      document.getElementById('chM3Note').textContent = 'Tỷ trọng Đang học, Bảo lưu và Thôi học trên thang 100%';
      makeStackedHorizontalBar('chM3', ['Cơ sở Hà Nội', 'Cơ sở TP.HCM'], [
        {{ label: 'Đang học', data: [c.ret.HN.retentionPct, c.ret.HCM.retentionPct], backgroundColor: '#1E293B', labelColor: '#FFFFFF', barThickness: 26 }},
        {{ label: 'Bảo lưu', data: [c.ret.HN.reservePct, c.ret.HCM.reservePct], backgroundColor: '#CBD5E1', labelColor: '#0F172A', barThickness: 26 }},
        {{ label: 'Thôi học', data: [c.ret.HN.dropoutPct, c.ret.HCM.dropoutPct], backgroundColor: '#B91C1C', labelColor: '#FFFFFF', barThickness: 26 }}
      ]);
    }}
  }}
}}

function buildCampusPanel(campusKey, title, hdrClass) {{
  const rows = [];
  if (activeCoh === 'ALL') {{
    for (const co of ['KS24', 'KS25', 'KS26']) {{
      const c = DATA.cohorts[co];
      const r = c.ret[campusKey], a = c.acad[campusKey], t = c.tiers[campusKey];
      const sr = DATA.statusRisk[co] && DATA.statusRisk[co][campusKey];
      const retCls = r.retentionPct < 75 ? ' txt-alert' : '';
      const kgCls = (t && campusKey === 'HCM' && c.tiers.HN && t.khaGioiPct < c.tiers.HN.khaGioiPct - 8) ? ' txt-alert' : '';
      rows.push(`
        <tr>
          <td><b>${{co}}</b></td>
          <td class="r">${{r.active}}/${{r.total}}</td>
          <td class="r${{retCls}}"><b>${{pct(r.retentionPct)}}</b></td>
          <td class="r">${{r.bl}}</td>
          <td class="r">${{r.th}}</td>
          <td class="r${{sr && sr.riskPct >= 12 ? ' txt-alert' : ''}}">${{sr ? sr.risk + ' SV' : '—'}}</td>
          <td class="r">${{a ? pct(a.passPct) : '—'}}</td>
          <td class="r${{kgCls}}">${{t ? pct(t.khaGioiPct) : '—'}}</td>
        </tr>
      `);
    }}
    const s = DATA.summary[campusKey];
    const srTot = DATA.statusRisk.ALL[campusKey];
    rows.push(`
      <tr class="tot-row">
        <td>Tổng cộng</td>
        <td class="r">${{s.ret.active}}/${{s.ret.total}}</td>
        <td class="r">${{pct(s.ret.retentionPct)}}</td>
        <td class="r">${{s.ret.bl}}</td>
        <td class="r">${{s.ret.th}}</td>
        <td class="r">${{srTot ? srTot.risk + ' SV' : '—'}}</td>
        <td class="r">${{pct(s.acad.passPct)}}</td>
        <td class="r">${{pct(s.tiers.khaGioiPct)}}</td>
      </tr>
    `);
  }} else {{
    const c = DATA.cohorts[activeCoh];
    for (const maj of ['CNTT', 'QTKD']) {{
      const key = `${{maj}}_${{campusKey}}`;
      const r = c.ret[key];
      if (!r || r.total === 0) continue;
      const a = c.acad[key], t = c.tiers[key];
      rows.push(`
        <tr>
          <td><b>${{maj}}</b></td>
          <td class="r">${{r.active}}/${{r.total}}</td>
          <td class="r"><b>${{pct(r.retentionPct)}}</b></td>
          <td class="r">${{r.bl}}</td>
          <td class="r">${{r.th}}</td>
          <td class="r">—</td>
          <td class="r">${{a ? pct(a.passPct) : '—'}}</td>
          <td class="r">${{t ? pct(t.khaGioiPct) : '—'}}</td>
        </tr>
      `);
    }}
    const rt = c.ret[campusKey], at = c.acad[campusKey], tt = c.tiers[campusKey];
    const srTot = DATA.statusRisk[activeCoh] && DATA.statusRisk[activeCoh][campusKey];
    rows.push(`
      <tr class="tot-row">
        <td>Tổng ${{activeCoh}}</td>
        <td class="r">${{rt.active}}/${{rt.total}}</td>
        <td class="r">${{pct(rt.retentionPct)}}</td>
        <td class="r">${{rt.bl}}</td>
        <td class="r">${{rt.th}}</td>
        <td class="r">${{srTot ? srTot.risk + ' SV' : '—'}}</td>
        <td class="r">${{at ? pct(at.passPct) : '—'}}</td>
        <td class="r">${{tt ? pct(tt.khaGioiPct) : '—'}}</td>
      </tr>
    `);
  }}
  const col1 = activeCoh === 'ALL' ? 'Khóa' : 'Ngành';
  return `
    <div class="campus-panel">
      <div class="campus-hdr ${{hdrClass}}">
        <span>Cơ sở ${{title}}</span>
        <span style="font-weight:500;font-size:11.5px;opacity:0.9;">${{activeCoh === 'ALL' ? 'KS24 → KS26' : activeCoh}}</span>
      </div>
      <div class="tbl-wrap">
        <table>
          <thead>
            <tr>
              <th>${{col1}}</th>
              <th class="r">Sĩ số</th>
              <th class="r">Duy trì</th>
              <th class="r">Bảo lưu</th>
              <th class="r">Thôi học</th>
              <th class="r">Nguy cơ HV</th>
              <th class="r">Qua môn</th>
              <th class="r">Khá – Giỏi</th>
            </tr>
          </thead>
          <tbody>${{rows.join('')}}</tbody>
        </table>
      </div>
    </div>
  `;
}}

function renderTablesAndSummary() {{
  const hasWCharts = (DATA.weeklyTrend[activeCoh] || []).length >= 2;
  const tblNum = hasWCharts ? 7 : 5;
  document.getElementById('tblTitle').textContent =
    activeCoh === 'ALL' ? `${{tblNum}}. Chi tiết theo từng Cơ sở` : `${{tblNum}}. Chi tiết Khóa ${{activeCoh}} theo Cơ sở và Ngành`;
  document.getElementById('tblNote').textContent =
    activeCoh === 'ALL'
      ? 'Tách riêng Cụm Hà Nội và Cụm TP.HCM theo trình tự khóa KS24 đến KS26'
      : 'Tách riêng Cụm Hà Nội và Cụm TP.HCM theo hai ngành CNTT và QTKD';

  document.getElementById('campusTables').innerHTML =
    buildCampusPanel('HN', 'Hà Nội', 'hn') + buildCampusPanel('HCM', 'TP.HCM', 'hcm');

  const k24 = DATA.cohorts.KS24, k25 = DATA.cohorts.KS25, k26 = DATA.cohorts.KS26;
  const wAll = DATA.weeklyOps.ALL;
  const srAll = DATA.statusRisk.ALL;
  if (activeCoh === 'ALL') {{
    document.getElementById('sumTitle').textContent = 'Tóm tắt thực trạng số liệu';
    document.getElementById('sumList').innerHTML = `
      <li><b>Chỉ số vận hành tuần hiện tại:</b><br/>Tỷ lệ đủ điều kiện dự thi đạt <b>${{pct(wAll.ALL.eligPct)}}</b> — Hà Nội <b>${{pct(wAll.HN.eligPct)}}</b>, TP.HCM <b>${{pct(wAll.HCM.eligPct)}}</b>; tỷ lệ chuyên cần đạt chuẩn là <b>${{pct(wAll.ALL.ccOkPct)}}</b>.</li>
      <li><b>Dự báo sinh viên có nguy cơ biến động học vụ (Bảo lưu / Thôi học):</b><br/>Tổng cộng <b>${{srAll.ALL.risk}} SV</b> (chiếm <b>${{pct(srAll.ALL.riskPct)}}</b>) — Hà Nội <b>${{srAll.HN.risk}} SV</b>, TP.HCM <b>${{srAll.HCM.risk}} SV</b>.<br/>Tín hiệu ghi nhận gồm: <b>${{srAll.ALL.heavyAbs}} SV</b> nghỉ vượt 30% số buổi môn hiện tại, <b>${{srAll.ALL.freqLeave}} SV</b> thường xuyên làm đơn xin phép, và <b>${{srAll.ALL.chronic}} SV</b> vắng kéo dài trên 20% qua nhiều môn liên tiếp.</li>
      <li><b>Duy trì sĩ số và chất lượng chốt theo tháng (KS24 → KS26):</b><br/>Tỷ lệ duy trì sĩ số theo khóa: KS24 <b>${{pct(k24.ret.ALL.retentionPct)}}</b> → KS25 <b>${{pct(k25.ret.ALL.retentionPct)}}</b> → KS26 <b>${{pct(k26.ret.ALL.retentionPct)}}</b>.<br/>Tại KS25, học lực Khá – Giỏi của TP.HCM đạt <b>${{pct(k25.tiers.HCM.khaGioiPct)}}</b> so với Hà Nội <b>${{pct(k25.tiers.HN.khaGioiPct)}}</b>.</li>
    `;
  }} else {{
    const c = DATA.cohorts[activeCoh];
    const wc = DATA.weeklyOps[activeCoh];
    const src = DATA.statusRisk[activeCoh];
    document.getElementById('sumTitle').textContent = `Thực trạng số liệu Khóa ${{activeCoh}}`;
    document.getElementById('sumList').innerHTML = `
      <li><b>Duy trì sĩ số:</b><br/>Toàn khóa đạt <b>${{pct(c.ret.ALL.retentionPct)}}</b> — Hà Nội <b>${{pct(c.ret.HN.retentionPct)}}</b>, TP.HCM <b>${{pct(c.ret.HCM.retentionPct)}}</b>; bảo lưu <b>${{c.ret.ALL.bl}} SV</b>, thôi học <b>${{c.ret.ALL.th}} SV</b>.</li>
      ${{src && src.ALL ? `<li><b>Dự báo nguy cơ biến động học vụ tuần này:</b><br/>Ghi nhận <b>${{src.ALL.risk}} SV</b> (<b>${{pct(src.ALL.riskPct)}}</b>) — Hà Nội <b>${{src.HN.risk}} SV</b>, TP.HCM <b>${{src.HCM.risk}} SV</b> (nghỉ nặng ≥ 30%: <b>${{src.ALL.heavyAbs}} SV</b>, làm đơn phép nhiều: <b>${{src.ALL.freqLeave}} SV</b>, vắng kéo dài nhiều môn: <b>${{src.ALL.chronic}} SV</b>).</li>` : ''}}
      ${{wc && wc.ALL ? `<li><b>Chỉ số vận hành tuần:</b><br/>Đủ điều kiện dự thi đạt <b>${{pct(wc.ALL.eligPct)}}</b> — Hà Nội <b>${{pct(wc.HN.eligPct)}}</b>, TP.HCM <b>${{pct(wc.HCM.eligPct)}}</b>; chuyên cần đạt chuẩn <b>${{pct(wc.ALL.ccOkPct)}}</b>.</li>` : ''}}
      ${{c.acad.ALL ? `<li><b>Chất lượng đầu ra chốt theo tháng:</b><br/>Tỷ lệ qua môn đạt <b>${{pct(c.acad.ALL.passPct)}}</b>; học lực Khá – Giỏi tại Hà Nội đạt <b>${{pct(c.tiers.HN.khaGioiPct)}}</b>, TP.HCM đạt <b>${{pct(c.tiers.HCM.khaGioiPct)}}</b>.</li>` : ''}}
    `;
  }}
}}

function selectCohort(co) {{
  activeCoh = co;
  document.querySelectorAll('#segCohort button').forEach(b => b.classList.toggle('active', b.getAttribute('data-coh') === co));
  renderKpis();
  renderCharts();
  renderTablesAndSummary();
}}

document.querySelectorAll('#segCohort button').forEach(btn => {{
  btn.addEventListener('click', () => selectCohort(btn.getAttribute('data-coh')));
}});

renderHeader();
selectCohort('ALL');

async function syncLive() {{
  try {{
    const res = await fetch('ceo_ptit_payload.json?t=' + Date.now(), {{ cache: 'no-store' }});
    if (!res.ok) return;
    const fresh = await res.json();
    if (fresh && fresh.generatedAt && fresh.generatedAt !== DATA.generatedAt) {{
      Object.assign(DATA, fresh);
      renderHeader();
      selectCohort(activeCoh);
    }}
  }} catch (e) {{}}
}}
if (location.protocol.startsWith('http')) {{
  syncLive();
  setInterval(syncLive, 300000);
}}
</script>
</body>
</html>"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    return OUT_HTML, OUT_JSON


def send_ceo_lark_card(data: dict[str, Any]) -> dict[str, Any]:
    """Gửi thẻ Báo cáo Điều hành Hệ PTIT 2 Tầng (trục thời gian KS23 → KS26, thuần số liệu) vào nhóm AI Report."""
    _load_dotenv()
    webhook = os.getenv("LARK_WEBHOOK_URL", "").strip()
    if not webhook:
        raise RuntimeError("Thiếu LARK_WEBHOOK_URL trong .env")

    s_all = data["summary"]["ALL"]["ret"]
    w_all = data["weeklyOps"]["ALL"]
    sr_all = data["statusRisk"]["ALL"]
    k24, k25, k26 = data["cohorts"]["KS24"], data["cohorts"]["KS25"], data["cohorts"]["KS26"]

    # Chart 1 (Line): Chu kỳ Tuần — Tỷ lệ đủ điều kiện dự thi theo tuần
    el_trend_vals = []
    for pt in data["weeklyTrend"].get("ALL", []):
        el_trend_vals.append({"week": pt["label"], "campus": "Hà Nội", "val": pt["hnElig"]})
        el_trend_vals.append({"week": pt["label"], "campus": "TP.HCM", "val": pt["hcmElig"]})

    # Chart 2 (Line): Chu kỳ Tháng — Tỷ lệ duy trì sĩ số (KS24 → KS26)
    ret_line_vals = []
    for co in ("KS24", "KS25", "KS26"):
        ret_line_vals.append({"cohort": co, "campus": "Hà Nội", "val": data["cohorts"][co]["ret"]["HN"]["retentionPct"]})
        ret_line_vals.append({"cohort": co, "campus": "TP.HCM", "val": data["cohorts"][co]["ret"]["HCM"]["retentionPct"]})

    # Chart 3 (Bar): Số lượng Bảo lưu, Thôi học và Dự báo nguy cơ học vụ theo từng khóa & Tổng hệ
    status_bar_vals = []
    for co in ("KS24", "KS25", "KS26"):
        rc = data["cohorts"][co]["ret"]["ALL"]
        sr_co = (data["statusRisk"].get(co) or {}).get("ALL")
        status_bar_vals.append({"group": co, "type": "Đang bảo lưu", "val": rc["bl"]})
        status_bar_vals.append({"group": co, "type": "Đã thôi học", "val": rc["th"]})
        status_bar_vals.append({"group": co, "type": "Dự báo nguy cơ HV", "val": sr_co["risk"] if sr_co else 0})
    status_bar_vals.append({"group": "Tổng hệ", "type": "Đang bảo lưu", "val": s_all["bl"]})
    status_bar_vals.append({"group": "Tổng hệ", "type": "Đã thôi học", "val": s_all["th"]})
    status_bar_vals.append({"group": "Tổng hệ", "type": "Dự báo nguy cơ HV", "val": sr_all["ALL"]["risk"]})

    def kpi_col(title: str, big: str, lines: list[str]) -> dict[str, Any]:
        return {
            "tag": "column",
            "width": "weighted",
            "weight": 1,
            "vertical_align": "top",
            "elements": [{"tag": "markdown", "content": f"<font color='grey'>{title}</font>\n**{big}**\n<font color='grey'>" + "\n".join(lines) + "</font>"}],
        }

    card = {
        "msg_type": "interactive",
        "card": {
            "schema": "2.0",
            "config": {"wide_screen_mode": True},
            "header": {
                "template": "wathet",
                "title": {"tag": "plain_text", "content": f"📊 BÁO CÁO ĐIỀU HÀNH HỆ ĐẠI HỌC PTIT — {data['weekCode']}"},
                "subtitle": {"tag": "plain_text", "content": f"Vận hành tuần: {data['sourceDates']['weekly']} · Sĩ số: {data['sourceDates']['master']} · Điểm môn: {data['sourceDates']['grades']}"},
            },
            "body": {
                "elements": [
                    {
                        "tag": "column_set",
                        "flex_mode": "bisect",
                        "background_style": "grey",
                        "horizontal_spacing": "default",
                        "columns": [
                            kpi_col("QUY MÔ PTIT", f"{s_all['active']:,} SV", [f"Nhập học: {s_all['total']:,} SV", f"Duy trì: {s_all['retentionPct']:.1f}%"]),
                            kpi_col("ĐỦ ĐK DỰ THI TUẦN", f"{w_all['ALL']['eligPct']:.1f}%", [f"Hà Nội: {w_all['HN']['eligPct']:.1f}%", f"TP.HCM: {w_all['HCM']['eligPct']:.1f}%"]),
                            kpi_col("CHUYÊN CẦN TUẦN", f"{w_all['ALL']['ccOkPct']:.1f}%", [f"Hà Nội: {w_all['HN']['ccOkPct']:.1f}%", f"TP.HCM: {w_all['HCM']['ccOkPct']:.1f}%"]),
                            kpi_col("NGUY CƠ HỌC VỤ", f"{sr_all['ALL']['risk']} SV", [f"Hà Nội: {sr_all['HN']['risk']} SV ({sr_all['HN']['riskPct']:.1f}%)", f"TP.HCM: {sr_all['HCM']['risk']} SV ({sr_all['HCM']['riskPct']:.1f}%)"]),
                        ],
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "line",
                            "title": {"text": "1. Chu kỳ Tuần — Tỷ lệ đủ điều kiện dự thi theo tuần"},
                            "data": {"values": el_trend_vals},
                            "xField": "week",
                            "yField": "val",
                            "seriesField": "campus",
                            "color": ["#1E293B", "#B91C1C"],
                            "legends": {"visible": True, "orient": "top"},
                            "point": {"visible": True},
                            "label": {"visible": True, "overlap": {"hideOnHit": True}},
                        },
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "line",
                            "title": {"text": "2. Chu kỳ Tháng — Tỷ lệ duy trì sĩ số (KS24 → KS26)"},
                            "data": {"values": ret_line_vals},
                            "xField": "cohort",
                            "yField": "val",
                            "seriesField": "campus",
                            "color": ["#1E293B", "#B91C1C"],
                            "legends": {"visible": True, "orient": "top"},
                            "point": {"visible": True},
                            "label": {"visible": True, "overlap": {"hideOnHit": True}},
                        },
                    },
                    {
                        "tag": "chart",
                        "aspect_ratio": "16:9",
                        "chart_spec": {
                            "type": "bar",
                            "title": {"text": "3. Bảo lưu, Thôi học và Dự báo nguy cơ học vụ (Từng khóa & Tổng hệ)"},
                            "data": {"values": status_bar_vals},
                            "xField": ["group", "type"],
                            "yField": "val",
                            "seriesField": "type",
                            "color": ["#94A3B8", "#1E293B", "#B91C1C"],
                            "legends": {"visible": True, "orient": "top"},
                            "label": {"visible": True, "overlap": {"hideOnHit": True}},
                        },
                    },
                    {
                        "tag": "markdown",
                        "content": (
                            "**TÓM TẮT THỰC TRẠNG SỐ LIỆU (KS24 – KS26)**\n\n"
                            f"**1. Bảo lưu, Thôi học và Dự báo nguy cơ học vụ từng khóa**\n"
                            f"• **KS24:** Đang học **{k24['ret']['ALL']['active']}/{k24['ret']['ALL']['total']}** ({k24['ret']['ALL']['retentionPct']:.1f}%) · Bảo lưu **{k24['ret']['ALL']['bl']} SV** · Thôi học **{k24['ret']['ALL']['th']} SV** · Dự báo nguy cơ **{data['statusRisk']['KS24']['ALL']['risk']} SV**\n"
                            f"• **KS25:** Đang học **{k25['ret']['ALL']['active']}/{k25['ret']['ALL']['total']}** ({k25['ret']['ALL']['retentionPct']:.1f}%) · Bảo lưu **{k25['ret']['ALL']['bl']} SV** · Thôi học **{k25['ret']['ALL']['th']} SV** · Dự báo nguy cơ **{data['statusRisk']['KS25']['ALL']['risk']} SV**\n"
                            f"• **KS26:** Đang học **{k26['ret']['ALL']['active']}/{k26['ret']['ALL']['total']}** ({k26['ret']['ALL']['retentionPct']:.1f}%) · Bảo lưu **{k26['ret']['ALL']['bl']} SV** · Thôi học **{k26['ret']['ALL']['th']} SV** · Dự báo nguy cơ **{data['statusRisk']['KS26']['ALL']['risk']} SV**\n"
                            f"• **Tổng hệ (KS24–KS26):** Đang học **{s_all['active']}/{s_all['total']}** ({s_all['retentionPct']:.1f}%) · Bảo lưu **{s_all['bl']} SV** · Thôi học **{s_all['th']} SV** · Dự báo nguy cơ **{sr_all['ALL']['risk']} SV** (**{sr_all['ALL']['riskPct']:.1f}%**)\n\n"
                            f"**2. Tín hiệu dự báo nguy cơ học vụ tuần hiện tại**\n"
                            f"• Hà Nội **{sr_all['HN']['risk']} SV** ({sr_all['HN']['riskPct']:.1f}%) · TP.HCM **{sr_all['HCM']['risk']} SV** ({sr_all['HCM']['riskPct']:.1f}%).\n"
                            f"• Gồm: **{sr_all['ALL']['heavyAbs']} SV** nghỉ ≥ 30% môn hiện tại · **{sr_all['ALL']['freqLeave']} SV** thường xuyên làm đơn phép · **{sr_all['ALL']['chronic']} SV** vắng kéo dài nhiều môn.\n\n"
                            f"**3. Kết quả học tập chốt theo tháng**\n"
                            f"• Tỷ lệ qua môn: KS24 **{k24['acad']['ALL']['passPct']:.1f}%** · KS25 **{k25['acad']['ALL']['passPct']:.1f}%** · KS26 **{k26['acad']['ALL']['passPct']:.1f}%**.\n"
                            f"• Học lực Khá – Giỏi KS25: Hà Nội **{k25['tiers']['HN']['khaGioiPct']:.1f}%**, TP.HCM **{k25['tiers']['HCM']['khaGioiPct']:.1f}%**.\n\n"
                            "🔗 [Mở báo cáo điều hành chi tiết Hệ Đại học PTIT](https://ptit-executive-report-yukimarin1.vercel.app)"
                        ),
                    },
                ]
            },
        },
    }

    req = urllib.request.Request(
        webhook,
        data=json.dumps(card, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


if __name__ == "__main__":
    payload = compute_ceo_ptit_payload()
    html_p, json_p = build_ceo_ptit_html(payload)
    print(f"OK HTML: {html_p} ({html_p.stat().st_size:,} bytes)")
    print(f"OK JSON: {json_p} ({json_p.stat().st_size:,} bytes)")
    if "--send-lark" in sys.argv:
        res = send_ceo_lark_card(payload)
        print("OK LARK:", json.dumps(res, ensure_ascii=False))
