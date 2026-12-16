"""Thống kê Khung giờ Nộp bài tập (Giờ Việt Nam UTC+7) của SV KS25 & KS26 theo 4 khối môn hiện tại.

Nguồn: `lms_homework_events` (READ-ONLY) từ 2026-12-01 đến 2026-12-16.
Đầu ra:
  - `projects/02_qldt_ops/outputs/Thong_Ke_Khung_Gio_Nop_Bai_KS25_KS26_T12_2026.xlsx`
  - `projects/02_qldt_ops/outputs/khung_gio_nop_bai_ks25_ks26.json`
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pmo.config import ROOT
from pmo.connectors import lms

ACTIVE_20 = ROOT / "data" / "processed" / "active_20_course_classes.json"
OUT_XLSX = ROOT / "projects" / "02_qldt_ops" / "outputs" / "Thong_Ke_Khung_Gio_Nop_Bai_KS25_KS26_T12_2026.xlsx"
OUT_JSON = ROOT / "projects" / "02_qldt_ops" / "outputs" / "khung_gio_nop_bai_ks25_ks26.json"

VN_TZ = timezone(timedelta(hours=7))

BANDS = [
    ("05:00 – 07:59 (Sáng sớm)", lambda h: 5 <= h <= 7),
    ("08:00 – 11:59 (Buổi sáng)", lambda h: 8 <= h <= 11),
    ("12:00 – 17:59 (Trưa – Chiều)", lambda h: 12 <= h <= 17),
    ("18:00 – 21:59 (Buổi tối)", lambda h: 18 <= h <= 21),
    ("22:00 – 23:59 (Khuya sát hạn)", lambda h: 22 <= h <= 23),
    ("00:00 – 04:59 (Rạng sáng)", lambda h: 0 <= h <= 4),
]


def _band_for_hour(h: int) -> str:
    for lbl, fn in BANDS:
        if fn(h):
            return lbl
    return BANDS[0][0]


def _course_matches(item_course_name: str, target_code: str) -> bool:
    cn = (item_course_name or "").upper()
    tc = (target_code or "").upper()
    if any(x in cn for x in ("TIẾNG ANH", "TIẾNG NHẬT", "ENG", "JPN", "JAX")):
        return False
    if tc == "IT-301":
        return "IT301" in cn or "IT-301" in cn or "CẤU TRÚC DỮ LIỆU" in cn
    if tc == "DA301":
        return "DA301" in cn or "AI AGENT" in cn
    if tc == "IT103A-K26":
        return "IT103" in cn or "GIAO DIỆN WEB" in cn or "PHÁT TRIỂN" in cn
    if tc == "MKT101":
        return "MKT101" in cn or "DIGITAL MARKETING" in cn
    return tc in cn


def _fetch_one_class(item: dict[str, Any]) -> dict[str, Any]:
    cls_name = item["className"]
    ccode = item["courseCode"]
    block_key = f"{item['cohort']} – {item['block']} ({ccode})"
    hours_counter: Counter[int] = Counter()
    band_counter: Counter[str] = Counter()
    sessions_counted = 0
    total_submissions = 0

    try:
        offset = 0
        while True:
            res = lms.call_tool(
                "lms_homework_events",
                {"classId": item["classId"], "from": "2026-12-01", "to": "2026-12-16", "offset": offset, "limit": 10},
                timeout=90,
            )
            items = res.get("items") or []
            total_avail = int(res.get("total") or 0)
            for sess in items:
                cname = (sess.get("course") or {}).get("name") or ""
                if not _course_matches(cname, ccode):
                    continue
                sessions_counted += 1
                for st in sess.get("students") or []:
                    # Lấy mốc nộp đầu tiên của SV trong buổi học để tránh đếm trùng click nộp 2 file liên tiếp
                    sub_times = [
                        ev.get("at")
                        for ev in (st.get("events") or [])
                        if ev.get("type") == "SUBMITTED" and ev.get("at")
                    ]
                    if not sub_times:
                        continue
                    first_ts = sorted(sub_times)[0]
                    dt_utc = datetime.fromisoformat(first_ts.replace("Z", "+00:00"))
                    dt_vn = dt_utc.astimezone(VN_TZ)
                    h = dt_vn.hour
                    hours_counter[h] += 1
                    band_counter[_band_for_hour(h)] += 1
                    total_submissions += 1
            offset += len(items)
            if not items or offset >= total_avail or offset >= 50:
                break
    except Exception as exc:
        return {
            "className": cls_name,
            "cohort": item["cohort"],
            "block": item["block"],
            "courseCode": ccode,
            "blockKey": block_key,
            "error": str(exc),
            "sessions": 0,
            "totalSubmissions": 0,
            "hours": {},
            "bands": {},
        }

    return {
        "className": cls_name,
        "cohort": item["cohort"],
        "block": item["block"],
        "courseCode": ccode,
        "blockKey": block_key,
        "sessions": sessions_counted,
        "totalSubmissions": total_submissions,
        "hours": dict(hours_counter),
        "bands": dict(band_counter),
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    active_20 = json.loads(ACTIVE_20.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(_fetch_one_class, it) for it in active_20]
        for fut in as_completed(futs):
            r = fut.result()
            results.append(r)
            print(f"DONE {r['className']} ({r['courseCode']}): {r['sessions']} buổi · {r['totalSubmissions']} lượt nộp", flush=True)

    results.sort(key=lambda x: (x["cohort"], x["block"], x["className"]))

    # Tổng hợp theo 4 khối
    by_block: dict[str, dict[str, Any]] = {}
    for r in results:
        bk = r["blockKey"]
        b = by_block.setdefault(
            bk,
            {
                "blockKey": bk,
                "cohort": r["cohort"],
                "block": r["block"],
                "courseCode": r["courseCode"],
                "classes": 0,
                "sessions": 0,
                "totalSubmissions": 0,
                "hours": Counter(),
                "bands": Counter(),
            },
        )
        b["classes"] += 1
        b["sessions"] += r["sessions"]
        b["totalSubmissions"] += r["totalSubmissions"]
        for h, cnt in r["hours"].items():
            b["hours"][int(h)] += cnt
        for bnd, cnt in r["bands"].items():
            b["bands"][bnd] += cnt

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(
            {
                "generatedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "range": "2026-12-01 -> 2026-12-16 (UTC+7)",
                "byBlock": [
                    {
                        **{k: v for k, v in b.items() if k not in ("hours", "bands")},
                        "hours": dict(b["hours"]),
                        "bands": dict(b["bands"]),
                    }
                    for b in sorted(by_block.values(), key=lambda x: (x["cohort"], x["block"]))
                ],
                "byClass": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # Xuất Excel 3 sheet
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill("solid", fgColor="BC2228")
    sub_fill = PatternFill("solid", fgColor="F8FAFC")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=10.5, bold=True, color="0F172A")
    body_font = Font(name="Calibri", size=10, color="0F172A")
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    band_labels = [b[0] for b in BANDS]

    # Sheet 1: Theo 4 khối
    ws1 = wb.active
    ws1.title = "01_Khung_Gio_Theo_Khoi"
    ws1.views.sheetView[0].showGridLines = False
    h1 = ["Khối & Môn hiện hành", "Số lớp", "Lượt nộp (T12)", *band_labels, "Giờ cao điểm nhất"]
    w1 = [28, 9, 14, 18, 18, 18, 18, 18, 18, 22]
    ws1.append(h1)
    ws1.row_dimensions[1].height = 28
    for i, w in enumerate(w1, 1):
        c = ws1.cell(1, i)
        c.fill = hdr_fill; c.font = hdr_font; c.border = border
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws1.column_dimensions[get_column_letter(i)].width = w

    for r_i, b in enumerate(sorted(by_block.values(), key=lambda x: (x["cohort"], x["block"])), 2):
        tot = max(b["totalSubmissions"], 1)
        top_h = b["hours"].most_common(1)[0] if b["hours"] else (0, 0)
        row = [b["blockKey"], b["classes"], b["totalSubmissions"]]
        for bl in band_labels:
            cnt = b["bands"].get(bl, 0)
            row.append(f"{cnt/tot*100:.1f}% ({cnt})")
        row.append(f"{top_h[0]:02d}:00–{top_h[0]:02d}:59 ({top_h[1]} lượt)" if top_h[1] else "—")
        ws1.append(row)
        ws1.row_dimensions[r_i].height = 24
        for i in range(1, len(h1) + 1):
            c = ws1.cell(r_i, i)
            c.border = border
            c.font = bold_font if i in (1, 3) else body_font
            c.alignment = Alignment(horizontal="left" if i == 1 else "center", vertical="center")
            if r_i % 2 == 1:
                c.fill = sub_fill

    # Sheet 2: Chi tiết 24 khung giờ (00h–23h)
    ws2 = wb.create_sheet("02_Chi_Tiet_24_Gio")
    ws2.views.sheetView[0].showGridLines = False
    block_keys = [b["blockKey"] for b in sorted(by_block.values(), key=lambda x: (x["cohort"], x["block"]))]
    ws2.append(["Khung giờ (VN)", *block_keys, "Tổng toàn khối"])
    for i in range(1, len(block_keys) + 3):
        c = ws2.cell(1, i)
        c.fill = hdr_fill; c.font = hdr_font; c.border = border
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws2.column_dimensions[get_column_letter(i)].width = 22 if i > 1 else 16
    for h in range(24):
        vals = [by_block[bk]["hours"].get(h, 0) for bk in block_keys]
        ws2.append([f"{h:02d}:00 – {h:02d}:59", *vals, sum(vals)])
        for i in range(1, len(block_keys) + 3):
            c = ws2.cell(h + 2, i)
            c.border = border; c.font = body_font
            c.alignment = Alignment(horizontal="center", vertical="center")

    # Sheet 3: Theo từng lớp (20 lớp)
    ws3 = wb.create_sheet("03_Chi_Tiet_20_Lop")
    ws3.views.sheetView[0].showGridLines = False
    h3 = ["Khóa", "Khối", "Lớp", "Môn", "Số buổi có BTVN", "Lượt nộp", *band_labels]
    ws3.append(h3)
    for i in range(1, len(h3) + 1):
        c = ws3.cell(1, i)
        c.fill = hdr_fill; c.font = hdr_font; c.border = border
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws3.column_dimensions[get_column_letter(i)].width = 16
    for idx_r, r in enumerate(results, 2):
        tot = max(r["totalSubmissions"], 1)
        row = [r["cohort"], r["block"], r["className"], r["courseCode"], r["sessions"], r["totalSubmissions"]]
        for bl in band_labels:
            cnt = r["bands"].get(bl, 0)
            row.append(f"{cnt/tot*100:.1f}% ({cnt})" if r["totalSubmissions"] else "—")
        ws3.append(row)
        for i in range(1, len(h3) + 1):
            c = ws3.cell(idx_r, i)
            c.border = border; c.font = body_font
            c.alignment = Alignment(horizontal="center", vertical="center")

    wb.save(OUT_XLSX)
    print(f"\nOK EXCEL: {OUT_XLSX}")
    print("\n=== TỔNG HỢP 4 KHỐI ===")
    for b in sorted(by_block.values(), key=lambda x: (x["cohort"], x["block"])):
        tot = max(b["totalSubmissions"], 1)
        top_h = b["hours"].most_common(2)
        parts = [f"{bl.split(' ')[0]}={b['bands'].get(bl,0)/tot*100:.1f}%" for bl in band_labels]
        print(f"{b['blockKey']} | N={b['totalSubmissions']} | " + " | ".join(parts) + f" | Peak={top_h}")


if __name__ == "__main__":
    main()
