# -*- coding: utf-8 -*-
"""Fetch live LMS course-class metrics for all KS25 classes (CNTT & QTKD).

Uses the deterministic Metric Engine (`pmo.metrics.lms_fe`) so CC/BT/EL formulas
are 100% identical to LMS Frontend and KS26 PMO Data Hub.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pmo.connectors import lms
from pmo.metrics import lms_fe


ACTIVE_KS25_CODES = {
    "IT-301",
    "DA301",
    "IT-106-K25",
    "IT105-K25",
    "AI301",
    "BI301",
}


def fetch_ks25_lms(missing_only: bool = False, active_only: bool = False) -> dict:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    out_path = ROOT / "data" / "processed" / "ks25_lms_current_courses.json"
    existing_by_ccid: dict[str, dict] = {}
    if (missing_only or active_only) and out_path.exists():
        prev = json.loads(out_path.read_text(encoding="utf-8"))
        for c in prev.get("classes", []):
            if c.get("courseClassId"):
                existing_by_ccid[c["courseClassId"]] = c

    cls_map: dict[str, dict] = {}
    if active_only and existing_by_ccid:
        for c in existing_by_ccid.values():
            if c.get("courseCode") in ACTIVE_KS25_CODES and c.get("classId"):
                cls_map[c["classId"]] = {"id": c["classId"], "name": c["className"]}
    if not cls_map:
        for q in ("KS25", "K25"):
            res = lms.call_tool("lms_find_classes", {"search": q, "limit": 50})
            for it in res.get("items", []):
                name = str(it.get("name") or "").strip()
                if any(name.startswith(p) for p in ("HN-KS25-", "HCM-KS25-", "HN-K25-QTKD", "HCM-K25-QTKD")):
                    cls_map[it["id"]] = it

    print(f"▶ Tìm thấy {len(cls_map)} lớp KS25 cần quét trên LMS.", flush=True)

    def _list_cc(pair):
        cid, cinfo = pair
        cc_res = lms.call_tool("lms_list_course_classes", {"classId": cid})
        items = cc_res.get("items", []) if isinstance(cc_res, dict) else cc_res
        return cinfo, items

    course_tasks: list[tuple[dict, dict]] = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for cinfo, items in pool.map(_list_cc, sorted(cls_map.items(), key=lambda kv: kv[1]["name"])):
            for cc in items:
                ccid = cc.get("courseClassId")
                ccode = cc.get("courseCode") or ""
                if not ccid:
                    continue
                if missing_only and ccid in existing_by_ccid:
                    continue
                if active_only and ccid in existing_by_ccid and ccode not in ACTIVE_KS25_CODES:
                    continue
                course_tasks.append((cinfo, cc))

    print(f"▶ Tổng số lớp-học-phần KS25 cần đồng bộ: {len(course_tasks)} (đã giữ cache lịch sử: {len(existing_by_ccid)})", flush=True)

    def _fetch_one(pair: tuple[dict, dict]) -> dict | None:
        cinfo, cc = pair
        ccid = cc["courseClassId"]
        try:
            raw = lms.call_tool("lms_course_class_statistics", {"courseClassId": ccid})
        except Exception as e:
            print(f"  ⚠️ Lỗi lấy {cinfo['name']} / {cc.get('courseCode')}: {e}")
            return None
        students = raw.get("students") or []
        m = lms_fe.calc_all_metrics(students)
        b = lms_fe.assign_badge(m)
        planned = max((int((s.get("absence") or {}).get("plannedSessions") or 0) for s in students), default=0)
        attended_max = max((int((s.get("absence") or {}).get("attendedSessions") or 0) for s in students), default=0)
        hw_done_max = max((int((s.get("homework") or {}).get("done") or 0) for s in students), default=0)
        hw_total = max((int((s.get("homework") or {}).get("total") or 0) for s in students), default=0)
        inelig = []
        for s in students:
            rp = ((s.get("learning") or {}).get("rpoint") or {})
            if rp.get("examEligible") is False:
                inelig.append({
                    "code": s.get("studentCode"),
                    "name": s.get("fullName"),
                    "rpoint": rp.get("totalScore"),
                })
        return {
            "className": cinfo["name"],
            "classId": cinfo["id"],
            "courseClassId": ccid,
            "courseCode": cc.get("courseCode") or (raw.get("courseClass") or {}).get("courseCode") or "",
            "courseName": cc.get("courseName") or (raw.get("courseClass") or {}).get("courseName") or "",
            "teacherName": cc.get("teacherName") or (raw.get("courseClass") or {}).get("teacherName") or "",
            "totalStudents": m["totalStudents"],
            "cc": m["cc"],
            "bt": m["bt"],
            "el": m["el"],
            "badge": b["badge"],
            "badgeEmoji": b["emoji"],
            "plannedSessions": planned,
            "attendedMax": attended_max,
            "hwDoneMax": hw_done_max,
            "hwTotal": hw_total,
            "ineligibleCount": len(inelig),
            "ineligibleStudents": inelig,
        }

    with ThreadPoolExecutor(max_workers=3) as pool:
        fetched = [r for r in pool.map(_fetch_one, course_tasks) if r is not None]

    for r in fetched:
        existing_by_ccid[r["courseClassId"]] = r
    results = list(existing_by_ccid.values())
    results.sort(key=lambda x: (x["className"], x["courseCode"]))
    payload = {
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
        "classes": results,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ Đã lưu {len(results)} lớp-môn KS25 tại {out_path}")
    return payload


if __name__ == "__main__":
    fetch_ks25_lms(
        missing_only="--missing-only" in sys.argv,
        active_only="--active-only" in sys.argv,
    )
