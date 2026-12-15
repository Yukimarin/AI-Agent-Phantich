"""SHORT-TERM CONNECTOR — Kết hợp TKB Hệ Ngắn hạn (Excel/Lark) + Dữ liệu LMS trực tiếp.

1. Đọc toàn bộ lớp Hệ Ngắn hạn đang hoạt động từ `bc06_mentor_ngan_han.build_report4_data()`
   (kỳ `nov_2026_shortterm_only` + `nov_2026`): danh sách lớp, cơ sở, Mentor, số buổi, số giờ, buổi nghỉ.
2. Tra cứu đối khớp từng mã lớp lên LMS (`lms_find_classes` -> `lms_list_course_classes` -> `lms_course_class_statistics`)
   để bổ sung sĩ số thực tế, chuyên cần (CC), bài tập (BT) và E-Learning (EL) bằng `pmo.metrics.lms_fe`.
3. Phân nhóm thành 5 Nhóm Chương trình Đào tạo Ngắn hạn & lưu `data/processed/shortterm_lms_snapshot.json`.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pmo.config import ROOT
from pmo.connectors import lms
from pmo.metrics import lms_fe
from pmo.reports.bc06_mentor_ngan_han import build_report4_data

OUT_PATH = ROOT / "data" / "processed" / "shortterm_lms_snapshot.json"


def classify_program_group(class_code: str, course_name: str = "") -> str:
    txt = f"{class_code} {course_name}".upper()
    if any(k in txt for k in ("TSUBASA", "BRSE", "JPN", "N3", "N4", "N5", "GAMBARU", "PTIT-JP", "JP-")):
        return "Chương trình Nhật Bản (Tsubasa · BrSE)"
    if any(k in txt for k in ("DATA", "DA-", "DA_", "PBI", "POWER", "BA-", "BA_", "NEU", "ANALYTICS")):
        return "Dữ liệu & Phân tích Nghiệp vụ (Data · BI · BA)"
    if any(k in txt for k in ("TEST", "QA", "AI-", "AI_", "ATTT", "SEC", "XUEBA")):
        return "Kiểm thử, AI & An toàn Thông tin"
    if any(k in txt for k in ("JB-", "JS-", "FE-", "BE-", "FS-", "FULLSTACK", "JAVA", "PYTHON", "WEB", "EMB", "NODE", "REACT", "IOC", "PTHB")):
        return "Lập trình Ứng dụng (Fullstack · Backend · Java)"
    return "Chương trình Hợp tác & Khóa Chuyên đề"


def fetch_shortterm_snapshot() -> dict[str, Any]:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    r4 = build_report4_data()
    st_period = r4["periods"].get("nov_2026_shortterm_only") or r4["periods"].get("nov_2026")
    full_period = r4["periods"].get("nov_2026") or st_period

    # Aggregate active short-term classes from TKB sessions
    cls_agg: dict[str, dict[str, Any]] = {}
    for s in st_period.get("sessions", []):
        cc = str(s.get("classCode") or "").strip()
        if not cc:
            continue
        rec = cls_agg.setdefault(cc, {
            "className": cc,
            "mentors": Counter(),
            "branches": Counter(),
            "sessions": 0,
            "hours": 0.0,
            "rooms": set(),
            "shifts": Counter(),
        })
        rec["sessions"] += 1
        rec["hours"] += float(s.get("hours") or 2.0)
        if s.get("mentor"):
            rec["mentors"][str(s["mentor"])] += 1
        if s.get("branch"):
            rec["branches"][str(s["branch"])] += 1
        if s.get("room"):
            rec["rooms"].add(str(s["room"]))
        if s.get("shift"):
            rec["shifts"][str(s["shift"])] += 1

    print(f"▶ Hệ Ngắn hạn: {len(cls_agg)} lớp đang hoạt động trong TKB ({st_period.get('totalMentors', 0)} Mentor, {st_period.get('totalSessions', 0)} buổi, {st_period.get('totalHours', 0)}h).", flush=True)

    # Enrich each class via LMS (exact classCode match)
    def _enrich_lms(item: dict[str, Any]) -> dict[str, Any]:
        cc = item["className"]
        mentor_main = item["mentors"].most_common(1)[0][0] if item["mentors"] else "Chưa phân công"
        branch_main = item["branches"].most_common(1)[0][0] if item["branches"] else "Hà Nội / Trực tuyến"
        base = {
            "className": cc,
            "mentorName": mentor_main,
            "allMentors": ", ".join(m for m, _ in item["mentors"].most_common(3)),
            "branch": branch_main,
            "sessions": item["sessions"],
            "hours": round(item["hours"], 1),
            "lmsMatched": False,
            "courseCode": "",
            "courseName": "",
            "totalStudents": 0,
            "cc": None,
            "bt": None,
            "el": None,
            "badge": "Theo dõi TKB",
        }
        try:
            found = lms.call_tool("lms_find_classes", {"search": cc, "limit": 10}).get("items", [])
            exact = next((x for x in found if str(x.get("name") or "").strip().upper() == cc.upper()), None)
            if not exact and found:
                exact = found[0]
            if exact and exact.get("id"):
                cc_res = lms.call_tool("lms_list_course_classes", {"classId": exact["id"]})
                cc_items = cc_res.get("items", []) if isinstance(cc_res, dict) else cc_res
                if cc_items:
                    # Pick latest course with students
                    chosen = cc_items[-1]
                    raw = lms.call_tool("lms_course_class_statistics", {"courseClassId": chosen["courseClassId"]})
                    sts = raw.get("students") or []
                    if sts:
                        m = lms_fe.calc_all_metrics(sts)
                        b = lms_fe.assign_badge(m)
                        base.update({
                            "lmsMatched": True,
                            "courseCode": str(chosen.get("courseCode") or ""),
                            "courseName": str(chosen.get("courseName") or ""),
                            "totalStudents": m["totalStudents"],
                            "cc": m["cc"],
                            "bt": m["bt"],
                            "el": m["el"],
                            "badge": b["badge"],
                            "_students": [
                                {"id": str(s.get("studentId") or ""), "code": str(s.get("studentCode") or "").strip(), "name": str(s.get("fullName") or "").strip()}
                                for s in sts
                            ],
                        })
        except Exception:
            pass
        base["programGroup"] = classify_program_group(cc, base["courseName"])
        return base

    records = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(_enrich_lms, sorted(cls_agg.values(), key=lambda x: x["className"])):
            records.append(r)

    # Resolve live academic status (ĐANG HỌC / BẢO LƯU / BỎ HỌC / ĐÌNH CHỈ / ĐÃ TỐT NGHIỆP) from LMS
    all_st_map: dict[str, dict[str, str]] = {}
    for r in records:
        for s in r.pop("_students", []):
            key = s["id"] or s["code"]
            if key and key not in all_st_map:
                all_st_map[key] = {"id": s["id"], "code": s["code"], "name": s["name"], "className": r["className"], "status": ""}

    def _prefix_key(code: str) -> str:
        # Group by prefix + first digit (e.g. "BA - 52" -> "BA - 5") so each query returns <= 50 items
        for idx, ch in enumerate(code):
            if ch.isdigit():
                return code[: idx + 1]
        return code[:6] if code else ""

    prefix_groups: dict[str, list[str]] = defaultdict(list)
    for k, info in all_st_map.items():
        pk = _prefix_key(info["code"])
        if pk:
            prefix_groups[pk].append(k)

    print(f"▶ Đang tra cứu tình trạng học vụ cho {len(all_st_map)} học viên Ngắn hạn ({len(prefix_groups)} nhóm mã)...", flush=True)

    def _query_prefix(pk: str) -> list[dict[str, Any]]:
        try:
            res = lms.call_tool("lms_find_students", {"studentCode": pk, "limit": 50}, timeout=12, retries=0)
            return res.get("items") or []
        except Exception:
            return []

    status_by_id: dict[str, str] = {}
    status_by_code: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for items in pool.map(_query_prefix, list(prefix_groups.keys())):
            for it in items:
                st_val = str(it.get("status") or "").strip().upper()
                if not st_val:
                    continue
                if it.get("id"):
                    status_by_id[str(it["id"])] = st_val
                if it.get("studentCode"):
                    status_by_code[str(it["studentCode"]).strip().upper()] = st_val

    matched_cnt = sum(
        1 for info in all_st_map.values()
        if info["id"] in status_by_id or info["code"].upper() in status_by_code
    )
    print(f"  ✓ Khớp tình trạng học vụ trực tiếp từ LMS: {matched_cnt}/{len(all_st_map)} học viên.", flush=True)

    status_counter: Counter[str] = Counter()
    for k, info in all_st_map.items():
        st_val = status_by_id.get(info["id"]) or status_by_code.get(info["code"].upper()) or "ĐANG HỌC"
        status_counter[st_val] += 1

    records.sort(key=lambda x: (not x["lmsMatched"], -(x["cc"]["percent"] if x["cc"] else -1), x["className"]))

    # Summarize by 5 program groups
    by_grp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        by_grp[r["programGroup"]].append(r)

    group_summary = []
    for gname, arr in sorted(by_grp.items(), key=lambda kv: -len(kv[1])):
        lms_arr = [x for x in arr if x["lmsMatched"] and x["cc"]]
        avg_cc = round(sum(x["cc"]["percent"] for x in lms_arr) / len(lms_arr), 1) if lms_arr else None
        avg_bt = round(sum(x["bt"]["percent"] for x in lms_arr) / len(lms_arr), 1) if lms_arr else None
        avg_el = round(sum(x["el"]["percent"] for x in lms_arr) / len(lms_arr), 1) if lms_arr else None
        red_cnt = sum(1 for x in lms_arr if x["cc"]["percent"] > 20 or x["bt"]["percent"] > 20)
        group_summary.append({
            "programGroup": gname,
            "classCount": len(arr),
            "lmsMatchedCount": len(lms_arr),
            "studentCount": sum(x["totalStudents"] for x in arr),
            "sessions": sum(x["sessions"] for x in arr),
            "hours": round(sum(x["hours"] for x in arr), 1),
            "avgCc": avg_cc,
            "avgBt": avg_bt,
            "avgEl": avg_el,
            "redClasses": red_cnt,
        })

    mentors_out = [
        {
            "name": m.get("mentor") or m.get("name"),
            "branch": m.get("primaryBranch") or m.get("branches") or "",
            "classCount": m.get("classCount", 0),
            "sessions": m.get("totalSessions", 0),
            "hours": round(float(m.get("totalHours") or 0), 1),
        }
        for m in (st_period.get("mentors") or [])
    ]
    mentors_out.sort(key=lambda x: -x["hours"])

    lms_matched_total = sum(1 for x in records if x["lmsMatched"])
    payload = {
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
        "periodLabel": st_period.get("label") or "Tháng 11/2026",
        "totalActiveClasses": len(records),
        "lmsMatchedClasses": lms_matched_total,
        "totalStudents": sum(x["totalStudents"] for x in records),
        "uniqueStudents": len(all_st_map),
        "studentStatusCounts": dict(status_counter),
        "totalMentors": st_period.get("totalMentors", len(mentors_out)),
        "totalSessions": st_period.get("totalSessions", 0),
        "totalHours": round(float(st_period.get("totalHours") or 0), 1),
        "totalOffSessions": st_period.get("totalOff", 0),
        "groupSummary": group_summary,
        "classes": records,
        "mentors": mentors_out,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✓ Đã đồng bộ {len(records)} lớp Hệ Ngắn hạn (khớp LMS: {lms_matched_total} lớp, {payload['totalStudents']} học viên) -> {OUT_PATH}")
    for g in group_summary:
        print(f"  - {g['programGroup']:46s}: {g['classCount']:2d} lớp ({g['lmsMatchedCount']:2d} LMS) | {g['studentCount']:3d} HV | {g['sessions']:3d} buổi | CC={g['avgCc']} | BT={g['avgBt']} | Đỏ={g['redClasses']}")
    return payload


if __name__ == "__main__":
    fetch_shortterm_snapshot()
