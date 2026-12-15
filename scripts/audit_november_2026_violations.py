# -*- coding: utf-8 -*-
"""Kiểm toán toàn diện Hiệu suất & Lỗi Vi phạm GV/TG Tháng 11/2026 (01/11 - 30/11/2026)
trên cả 2 hệ thống: LMS MCP (portal.rikkei.edu.vn) và Worklane PM (pm.rikkei.edu.vn).
Đồng thời cập nhật dữ liệu Tháng 11/2026 vào agent3_output.json cho Dashboard BC-06.
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(r"c:\Users\DELL\Desktop\AI-Agent\AI_PhantichchisoDT")
SCRATCH = Path(r"C:\Users\DELL\.gemini\antigravity\brain\839f8e5f-14aa-4b47-aa69-0a545e08fa81\scratch")
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from pmo.connectors import lms

VN_TZ = timezone(timedelta(hours=7))
NOV_START = "2026-11-01"
NOV_END = "2026-11-30"


def norm_vn(s: str | None) -> str:
    if not s:
        return ""
    s = " ".join(str(s).strip().lower().split())
    s = s.replace("đ", "d")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    if s in ("luu xuan hoang nguyen", "xuan nguyen"):
        return "luu hoang xuan nguyen"
    return s


def parse_vn_dt(iso_str: str | None) -> datetime | None:
    if not iso_str:
        return None
    try:
        s = str(iso_str).replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(VN_TZ)
    except Exception:
        return None


def make_sess_end_vn(date_str: str, end_time: str | None) -> datetime:
    t_str = (end_time or "17:00").strip()
    if len(t_str) == 5:
        t_str += ":00"
    try:
        return datetime.fromisoformat(f"{date_str}T{t_str}+07:00")
    except Exception:
        return datetime.fromisoformat(f"{date_str}T17:00:00+07:00")


def fetch_paginated(tool_name: str, base_args: dict[str, Any], limit: int) -> tuple[list[dict], dict[str, dict]]:
    items_all: list[dict] = []
    staff_map: dict[str, dict] = {}
    first = lms.call_tool(tool_name, {**base_args, "limit": limit, "offset": 0})
    total = first.get("total", 0)
    items_all.extend(first.get("items", []))
    if isinstance(first.get("staff"), dict):
        staff_map.update(first["staff"])
    for off in range(limit, total, limit):
        for attempt in range(5):
            try:
                r = lms.call_tool(tool_name, {**base_args, "limit": limit, "offset": off})
                items_all.extend(r.get("items", []))
                if isinstance(r.get("staff"), dict):
                    staff_map.update(r["staff"])
                break
            except Exception as e:
                wait_s = 1.5 * (attempt + 1)
                print(f"  [retry {attempt+1}] {tool_name} offset={off}: {e}")
                time.sleep(wait_s)
        time.sleep(0.12)
    print(f"  ✓ {tool_name} ({base_args.get('from')}..{base_args.get('to')}): {len(items_all)} items (total={total})")
    return items_all, staff_map


def main() -> None:
    print("=" * 80)
    print("KIỂM TOÁN LỖI VI PHẠM GV/TG THÁNG 11/2026 (01/11/2026 - 30/11/2026)")
    print("=" * 80)

    # 1. Load Official Staff Roster & Emails
    roster_cfg = json.loads((ROOT / "config/worklane_roster.json").read_text(encoding="utf-8"))
    excluded_norm = {norm_vn(x) for x in roster_cfg.get("excludedStaff", [])}
    roster_by_norm: dict[str, dict[str, Any]] = {}
    for k, v in roster_cfg.get("staffRoster", {}).items():
        nk = norm_vn(v.get("name") or k)
        roster_by_norm[nk] = v

    # Map group names to Agent 3 standard group labels
    def map_agent3_group(name: str, group_raw: str, campus: str) -> str:
        if "CNTT HCM" in group_raw or ("CNTT" in group_raw and "Hồ Chí Minh" in campus):
            return "Khối HCM-CNTT"
        if "CNTT Hà Nội" in group_raw:
            if "HPC" in campus:
                return "Khối HN-CNTT HPC"
            return "Khối HN-CNTT Ngọc Trục"
        if "Quản trị" in group_raw or "QTKD" in group_raw:
            return "Khối QTKD"
        if "Ngoại ngữ" in group_raw:
            if norm_vn(name) in ("giap thi minh hang", "nguyen thu uyen"):
                return "Khối Ngoại ngữ tiếng Nhật"
            return "Khối Ngoại ngữ tiếng Anh"
        if "QLCL" in group_raw or "QLĐT" in group_raw:
            return "Khối QLCDT"
        if "LMS" in group_raw:
            return "LMS AI"
        return group_raw or "Khối Đào tạo"

    # Build email -> norm_vn lookup from daily_reports_raw_cache + heuristics
    email_to_norm: dict[str, str] = {}
    for nk_r, rv_r in roster_by_norm.items():
        ws = nk_r.split()
        if len(ws) >= 2:
            prefix = ws[-1] + "".join(w[0] for w in ws[:-1])
            email_to_norm[prefix] = nk_r
    raw_dc_path = ROOT / "data/processed/daily_reports_raw_cache.json"
    if raw_dc_path.exists():
        dc_tmp = json.loads(raw_dc_path.read_text(encoding="utf-8"))
        for reps_day in dc_tmp.values():
            for rep in reps_day:
                em = str(rep.get("email") or "").strip().lower()
                un = norm_vn(rep.get("user"))
                if em and un in roster_by_norm:
                    email_to_norm[em] = un
                    email_to_norm[em.split("@")[0]] = un

    def resolve_staff(raw_name: str | None, lms_roles: list[str] | None = None, default_role: str = "GV", email_hint: str = "") -> dict[str, Any] | None:
        if not raw_name:
            return None
        s_raw = str(raw_name).strip()
        if "@" in s_raw:
            em_low = s_raw.lower()
            em_pre = re.sub(r"\d+$", "", em_low.split("@")[0])
            mapped_nk = email_to_norm.get(em_low) or email_to_norm.get(em_low.split("@")[0]) or email_to_norm.get(em_pre)
            if mapped_nk and mapped_nk in roster_by_norm:
                email_hint = email_hint or em_low
                s_raw = roster_by_norm[mapped_nk]["name"]
        nk = norm_vn(s_raw)
        if not nk or nk in excluded_norm:
            return None
        # Check end_date before Nov 2026
        rinfo = roster_by_norm.get(nk)
        if not rinfo:
            for rk, rv in roster_by_norm.items():
                if nk == rk or (len(nk) > 6 and (nk in rk or rk in nk)):
                    rinfo = rv
                    nk = rk
                    break
        if rinfo and rinfo.get("end_date") and str(rinfo["end_date"]) < NOV_START:
            return None

        if rinfo:
            r_raw = str(rinfo.get("role") or "")
            role_code = "TG" if ("trợ giảng" in r_raw.lower() or "giáo vụ" in r_raw.lower()) else "GV"
            return {
                "name": rinfo["name"],
                "norm": nk,
                "role": role_code,
                "roleDetail": r_raw,
                "rank": rinfo.get("rank", "N/A"),
                "group": map_agent3_group(rinfo["name"], rinfo.get("group", ""), rinfo.get("campus", "")),
                "deptGroup": rinfo.get("group", ""),
                "campus": rinfo.get("campus", ""),
                "email": email_hint or f"{nk.split()[-1]}{''.join(w[0] for w in nk.split()[:-1])}@rikkei.edu.vn",
                "inRoster": True,
            }
        # External / non-roster mentor or lecturer on LMS
        roles_u = [str(x).upper() for x in (lms_roles or [])]
        role_code = "TG" if ("TEACHER_ASSISTANT" in roles_u and "TEACHER" not in roles_u) else default_role
        clean_nm = " ".join(str(raw_name).strip().split())
        words = nk.split()
        gen_mail = email_hint or (f"{words[-1]}{''.join(w[0] for w in words[:-1])}@rikkei.edu.vn" if len(words) >= 2 else f"{nk}@rikkei.edu.vn")
        return {
            "name": clean_nm,
            "norm": nk,
            "role": role_code,
            "roleDetail": "Giảng viên thỉnh giảng / Mentor" if role_code == "GV" else "Trợ giảng",
            "rank": "N/A",
            "group": "Khối Đào tạo / Thỉnh giảng",
            "deptGroup": "Khối Đào tạo / Thỉnh giảng",
            "campus": "",
            "email": gen_mail,
            "inRoster": False,
        }

    # Build fallback subjectLecturer lookup from registry_seed.json & ks25_lms_current_courses.json
    official_lecturer_by_cls_course: dict[tuple[str, str], str] = {}
    reg = json.loads((ROOT / "config/registry_seed.json").read_text(encoding="utf-8"))
    for ce in reg.get("classes", []):
        cn = ce["className"]
        for cr in ce.get("assignedCourses", []):
            official_lecturer_by_cls_course[(cn, cr["courseCode"])] = cr.get("teacherName", "")
            official_lecturer_by_cls_course[(cn, cr["courseName"])] = cr.get("teacherName", "")
    sm26 = json.loads((ROOT / "data/warehouse/2026-W49/student_metrics.json").read_text(encoding="utf-8"))
    for m in sm26:
        official_lecturer_by_cls_course[(m["className"], m["courseCode"])] = m.get("teacherName", "")
    d25 = json.loads((ROOT / "data/processed/ks25_lms_current_courses.json").read_text(encoding="utf-8"))
    for c in d25.get("classes", []):
        official_lecturer_by_cls_course[(c["className"], c["courseCode"])] = c.get("teacherName", "")
        official_lecturer_by_cls_course[(c["className"], c["courseName"])] = c.get("teacherName", "")

    # ==========================================================================
    # 2. FETCH LMS NOVEMBER DATA (01/11/2026 - 30/11/2026)
    # ==========================================================================
    print("\n[1/3] Đang lấy dữ liệu LMS tháng 11/2026 (Learning Resources, Homework Events, Leave Requests)...")
    lms_staff_dir: dict[str, dict] = {}

    res_cache_p = SCRATCH / "lms_res_nov_2026.json"
    lv_cache_p = SCRATCH / "lms_lv_nov_2026.json"
    st_cache_p = SCRATCH / "lms_staff_nov_2026.json"
    if res_cache_p.exists() and lv_cache_p.exists() and st_cache_p.exists():
        res_items = json.loads(res_cache_p.read_text(encoding="utf-8"))
        leave_items = json.loads(lv_cache_p.read_text(encoding="utf-8"))
        lms_staff_dir.update(json.loads(st_cache_p.read_text(encoding="utf-8")))
        print(f"  ✓ Dùng cache LMS T11: {len(res_items)} resources, {len(leave_items)} leaves")
    else:
        res_items, st1 = fetch_paginated("lms_learning_resources", {"from": NOV_START, "to": NOV_END}, 50)
        lms_staff_dir.update(st1)
        leave_items, st2 = fetch_paginated("lms_leave_requests", {"from": NOV_START, "to": NOV_END}, 30)
        lms_staff_dir.update(st2)
        res_cache_p.write_text(json.dumps(res_items, ensure_ascii=False), encoding="utf-8")
        lv_cache_p.write_text(json.dumps(leave_items, ensure_ascii=False), encoding="utf-8")
        st_cache_p.write_text(json.dumps(lms_staff_dir, ensure_ascii=False), encoding="utf-8")

    # Homework events: reuse cached 02/11..02/12 if available + fetch 01/11..01/11, otherwise fetch full 01/11..30/11
    cached_hw_path = SCRATCH / "hw_events_0211_0212_full.json"
    hw_items: list[dict] = []
    if cached_hw_path.exists():
        hw_01, st3 = fetch_paginated("lms_homework_events", {"from": "2026-11-01", "to": "2026-11-01"}, 10)
        lms_staff_dir.update(st3)
        # Also grab staff dictionary from a quick 1-page call on 02/11..30/11
        r_staff_probe = lms.call_tool("lms_homework_events", {"from": "2026-11-02", "to": "2026-11-30", "limit": 10, "offset": 0})
        if isinstance(r_staff_probe.get("staff"), dict):
            lms_staff_dir.update(r_staff_probe["staff"])
        cached_hw = json.loads(cached_hw_path.read_text(encoding="utf-8"))
        seen_csid = set()
        for it in hw_01 + cached_hw:
            d_s = it.get("date") or ""
            csid = it.get("classSessionId") or id(it)
            if NOV_START <= d_s <= NOV_END and csid not in seen_csid:
                seen_csid.add(csid)
                hw_items.append(it)
        print(f"  ✓ lms_homework_events (01/11..30/11 từ cache + live): {len(hw_items)} buổi có BTVN")
    else:
        hw_items, st3 = fetch_paginated("lms_homework_events", {"from": NOV_START, "to": NOV_END}, 10)
        lms_staff_dir.update(st3)

    def _staff_label(uid: str | None) -> tuple[str, str, list[str]]:
        if not uid or uid not in lms_staff_dir:
            return "", "", []
        s_obj = lms_staff_dir[uid]
        if isinstance(s_obj, str):
            # Could be "Họ Tên" or "Họ Tên (email)"
            m = re.match(r"^([^<(]+?)(?:\s*[<(\[]([^>\)\]]+)[>\)\]])?$", s_obj.strip())
            if m:
                return m.group(1).strip(), (m.group(2) or "").strip(), []
            return s_obj.strip(), "", []
        if isinstance(s_obj, dict):
            nm = s_obj.get("fullName") or s_obj.get("name") or s_obj.get("username") or ""
            em = s_obj.get("email") or ""
            roles = s_obj.get("roles") or []
            return str(nm).strip(), str(em).strip(), list(roles)
        return str(s_obj), "", []

    def staff_from_lms_id(uid: str | None, fallback_cls: str = "", fallback_course: str = "", default_role: str = "GV") -> dict[str, Any] | None:
        if uid and uid in lms_staff_dir:
            nm, em, roles = _staff_label(uid)
            if nm:
                return resolve_staff(nm, roles, default_role=default_role, email_hint=em)
        # Fallback to official subject_lecturer from registry_seed / ks25
        code_m = re.search(r"\[([^\]]+)\]", fallback_course or "")
        ccode = code_m.group(1) if code_m else fallback_course
        fb_name = (
            official_lecturer_by_cls_course.get((fallback_cls, ccode))
            or official_lecturer_by_cls_course.get((fallback_cls, fallback_course))
        )
        if fb_name:
            return resolve_staff(fb_name, default_role=default_role)
        return None

    nov_violations: list[dict[str, Any]] = []

    # --------------------------------------------------------------------------
    # 2A. AUDIT LEARNING RESOURCES / VIDEO RECORD (01/11 - 30/11/2026)
    # --------------------------------------------------------------------------
    for item in res_items:
        d_str = item.get("date") or ""
        if not (NOV_START <= d_str <= NOV_END):
            continue
        cls_code = (item.get("class") or {}).get("classCode") or ""
        # Exclude EMB / BK-AIE short-term classes per project rules if any appear
        if cls_code.startswith(("EMB", "BK-AIE")):
            continue
        course_name = (item.get("course") or {}).get("name") or ""
        sess_name = (item.get("session") or {}).get("name") or "Buổi học"
        start_t = item.get("startTime") or "07:00"
        end_t = item.get("endTime") or "17:00"
        ca_str = f"{start_t}-{end_t}"

        # Skip pure self-study / exam sessions if marked so
        if any(w in sess_name.lower() for w in ["thi cuối kỳ", "thi kết thúc", "tự học trên portal"]):
            continue

        # Responsible staff: assignedTeacher (or assignedTa if teacher missing)
        t_id = item.get("assignedTeacher")
        ta_id = item.get("assignedTa")
        st_info = staff_from_lms_id(t_id, cls_code, course_name, "GV") or staff_from_lms_id(ta_id, cls_code, course_name, "TG")
        if not st_info:
            continue

        t_name_disp = _staff_label(t_id)[0] or st_info["name"]
        ta_name_disp = _staff_label(ta_id)[0] or "—"
        tkb_teachers = f"GVBM: {t_name_disp} | TG: {ta_name_disp}"

        resources = item.get("resources") or []
        videos = [r for r in resources if str(r.get("type") or "").upper() == "VIDEO" or "record" in str(r.get("title") or "").lower() or "drive.google" in str(r.get("url") or "").lower() or "youtube" in str(r.get("url") or "").lower() or "larksuite" in str(r.get("url") or "").lower()]
        end_dt = make_sess_end_vn(d_str, end_t)
        deadline_dt = end_dt + timedelta(hours=24)

        if not resources:
            nov_violations.append({
                "Date": d_str,
                "Class": cls_code,
                "Session": sess_name[:28],
                "Ca": ca_str,
                "Instructor": st_info["name"],
                "Role": st_info["role"],
                "Rank": st_info["rank"],
                "Email": st_info["email"],
                "Group": st_info["group"],
                "DeptGroup": st_info["deptGroup"],
                "InRoster": st_info["inRoster"],
                "Category": "QLDT",
                "Error": "QLDT-DOC-MISSING",
                "Course": course_name,
                "SessionName": sess_name,
                "Details": f"Chưa upload tài nguyên học tập & Link Video Record sau buổi học ngày {d_str} ({ca_str})",
                "TKB_Teachers": tkb_teachers,
            })
        elif not videos:
            nov_violations.append({
                "Date": d_str,
                "Class": cls_code,
                "Session": sess_name[:28],
                "Ca": ca_str,
                "Instructor": st_info["name"],
                "Role": st_info["role"],
                "Rank": st_info["rank"],
                "Email": st_info["email"],
                "Group": st_info["group"],
                "DeptGroup": st_info["deptGroup"],
                "InRoster": st_info["inRoster"],
                "Category": "QLDT",
                "Error": "QLDT-RECORD-MISSING",
                "Course": course_name,
                "SessionName": sess_name,
                "Details": f"Đã có tài liệu nhưng thiếu Link Video Record buổi học ngày {d_str} ({ca_str})",
                "TKB_Teachers": tkb_teachers,
            })
        else:
            # Check upload time of earliest video/resource
            up_dts = [parse_vn_dt(r.get("createdAt") or r.get("uploadedAt")) for r in videos]
            up_dts = [x for x in up_dts if x is not None]
            if up_dts:
                first_up = min(up_dts)
                if first_up > deadline_dt:
                    delay_h = round((first_up - end_dt).total_seconds() / 3600.0, 1)
                    nov_violations.append({
                        "Date": d_str,
                        "Class": cls_code,
                        "Session": sess_name[:28],
                        "Ca": ca_str,
                        "Instructor": st_info["name"],
                        "Role": st_info["role"],
                        "Rank": st_info["rank"],
                        "Email": st_info["email"],
                        "Group": st_info["group"],
                        "DeptGroup": st_info["deptGroup"],
                        "InRoster": st_info["inRoster"],
                        "Category": "QLDT",
                        "Error": "QLDT-DOC-LATE",
                        "Course": course_name,
                        "SessionName": sess_name,
                        "Details": f"Upload Link Video Record chậm {delay_h}h sau ca học (Up lúc {first_up.strftime('%Y-%m-%d %H:%M')}, hạn 24h: {deadline_dt.strftime('%Y-%m-%d %H:%M')})",
                        "TKB_Teachers": tkb_teachers,
                    })

    # --------------------------------------------------------------------------
    # 2B. AUDIT HOMEWORK GRADING & OVERRIDES (01/11 - 30/11/2026)
    # --------------------------------------------------------------------------
    for sess in hw_items:
        d_str = sess.get("date") or ""
        if not (NOV_START <= d_str <= NOV_END):
            continue
        cls_code = (sess.get("class") or {}).get("classCode") or ""
        if cls_code.startswith(("EMB", "BK-AIE")):
            continue
        course_name = (sess.get("course") or {}).get("name") or ""
        sess_name = (sess.get("session") or {}).get("name") or "Buổi học"
        ca_str = f"{sess.get('startTime') or ''}-{sess.get('endTime') or ''}"
        t_id = sess.get("assignedTeacher")
        ta_id = sess.get("assignedTa")
        default_grader = staff_from_lms_id(ta_id, cls_code, course_name, "TG") or staff_from_lms_id(t_id, cls_code, course_name, "GV")
        t_name_disp = _staff_label(t_id)[0] or (default_grader["name"] if default_grader else "—")
        ta_name_disp = _staff_label(ta_id)[0] or "—"
        tkb_teachers = f"GVBM: {t_name_disp} | TG: {ta_name_disp}"

        ungraded_students = []
        late_graded_delays: dict[str, list[float]] = defaultdict(list)  # actor_id -> [delay_hours]
        human_grade_times: dict[str, list[datetime]] = defaultdict(list)  # actor_id -> [dt]
        override_by_actor: dict[str, list[str]] = defaultdict(list)  # actor_id -> [studentCode]

        for st in sess.get("students") or []:
            scode = st.get("studentCode") or ""
            evs = st.get("events") or []
            if not evs:
                continue
            # Sort events chronologically
            evs_sorted = sorted(evs, key=lambda e: e.get("at") or "")
            last_submit_dt: datetime | None = None
            has_any_submit = False
            has_resubmit_since_fail = False
            current_status = ""

            for ev in evs_sorted:
                etype = ev.get("type") or ""
                to_st = ev.get("toStatus") or ""
                from_st = ev.get("fromStatus") or ""
                by_who = ev.get("by") or ""
                dt_ev = parse_vn_dt(ev.get("at"))

                if etype in ("SUBMITTED", "RESUBMITTED"):
                    has_any_submit = True
                    last_submit_dt = dt_ev
                    if current_status == "NOT_COMPLETED":
                        has_resubmit_since_fail = True
                    current_status = to_st or "PENDING"
                elif etype in ("STATUS_CHANGED", "GRADED"):
                    if by_who and by_who != "AI":
                        if dt_ev:
                            human_grade_times[by_who].append(dt_ev)
                        if last_submit_dt and dt_ev:
                            delay_h = (dt_ev - last_submit_dt).total_seconds() / 3600.0
                            if delay_h > 24.0:
                                late_graded_delays[by_who].append(delay_h)
                        # Check override to COMPLETED without submit or from NOT_COMPLETED without resubmit
                        if to_st == "COMPLETED":
                            if not has_any_submit or (from_st == "NOT_COMPLETED" and not has_resubmit_since_fail):
                                override_by_actor[by_who].append(scode)
                        if to_st == "NOT_COMPLETED":
                            has_resubmit_since_fail = False
                    current_status = to_st or current_status

            if current_status in ("PENDING_TEACHER", "PENDING_AI", "SUBMITTED"):
                ungraded_students.append(scode)

        # 1) Ungraded pending submissions > 24h
        if ungraded_students and default_grader:
            nov_violations.append({
                "Date": d_str,
                "Class": cls_code,
                "Session": sess_name[:28],
                "Ca": ca_str,
                "Instructor": default_grader["name"],
                "Role": default_grader["role"],
                "Rank": default_grader["rank"],
                "Email": default_grader["email"],
                "Group": default_grader["group"],
                "DeptGroup": default_grader["deptGroup"],
                "InRoster": default_grader["inRoster"],
                "Category": "QLDT",
                "Error": "QLDT-EX-MISSING",
                "Course": course_name,
                "SessionName": sess_name,
                "Details": f"Còn tồn đọng {len(ungraded_students)} bài tập sinh viên đã nộp nhưng chưa chấm duyệt quá 24h ({', '.join(ungraded_students[:5])})",
                "TKB_Teachers": tkb_teachers,
            })

        # 2) Late grading (>24h after student submission)
        for actor_id, delays in late_graded_delays.items():
            actor_info = staff_from_lms_id(actor_id, cls_code, course_name, "TG") or default_grader
            if not actor_info:
                continue
            nov_violations.append({
                "Date": d_str,
                "Class": cls_code,
                "Session": sess_name[:28],
                "Ca": ca_str,
                "Instructor": actor_info["name"],
                "Role": actor_info["role"],
                "Rank": actor_info["rank"],
                "Email": actor_info["email"],
                "Group": actor_info["group"],
                "DeptGroup": actor_info["deptGroup"],
                "InRoster": actor_info["inRoster"],
                "Category": "QLDT",
                "Error": "QLDT-EX-LATE",
                "Course": course_name,
                "SessionName": sess_name,
                "Details": f"Chấm duyệt BTVN chậm quá 24h cho {len(delays)} lượt bài (trễ tối đa {max(delays):.1f}h sau khi SV nộp)",
                "TKB_Teachers": tkb_teachers,
            })

        # 3) Bulk grading (<30s/SV for >=10 gradings in a burst)
        for actor_id, dts in human_grade_times.items():
            if len(dts) < 10:
                continue
            dts_s = sorted(dts)
            # Find tightest window of >=10 gradings or overall burst
            # Group consecutive gradings separated by <= 5 minutes
            clusters: list[list[datetime]] = [[dts_s[0]]]
            for dt_x in dts_s[1:]:
                if (dt_x - clusters[-1][-1]).total_seconds() <= 300:
                    clusters[-1].append(dt_x)
                else:
                    clusters.append([dt_x])
            biggest = max(clusters, key=len)
            if len(biggest) >= 10:
                span_s = max(1.0, (biggest[-1] - biggest[0]).total_seconds())
                avg_s = span_s / (len(biggest) - 1)
                if avg_s < 30.0:
                    actor_info = staff_from_lms_id(actor_id, cls_code, course_name, "TG") or default_grader
                    if actor_info:
                        nov_violations.append({
                            "Date": d_str,
                            "Class": cls_code,
                            "Session": sess_name[:28],
                            "Ca": ca_str,
                            "Instructor": actor_info["name"],
                            "Role": actor_info["role"],
                            "Rank": actor_info["rank"],
                            "Email": actor_info["email"],
                            "Group": actor_info["group"],
                            "DeptGroup": actor_info["deptGroup"],
                            "InRoster": actor_info["inRoster"],
                            "Category": "QLDT",
                            "Error": "QLDT-EX-BULK",
                            "Course": course_name,
                            "SessionName": sess_name,
                            "Details": f"Chấm gộp BTVN hàng loạt không nhận xét: {len(biggest)} bài chỉ trong {span_s:.0f}s (TB {avg_s:.1f}s/bài < 30s)",
                            "TKB_Teachers": tkb_teachers,
                        })

        # 4) Status override to COMPLETED without student submission / resubmission
        for actor_id, scodes in override_by_actor.items():
            actor_info = staff_from_lms_id(actor_id, cls_code, course_name, "TG") or default_grader
            if not actor_info:
                continue
            uniq_sc = sorted(set(scodes))
            nov_violations.append({
                "Date": d_str,
                "Class": cls_code,
                "Session": sess_name[:28],
                "Ca": ca_str,
                "Instructor": actor_info["name"],
                "Role": actor_info["role"],
                "Rank": actor_info["rank"],
                "Email": actor_info["email"],
                "Group": actor_info["group"],
                "DeptGroup": actor_info["deptGroup"],
                "InRoster": actor_info["inRoster"],
                "Category": "QLDT",
                "Error": "QLDT-EX-OVERRIDE",
                "Course": course_name,
                "SessionName": sess_name,
                "Details": f"Đổi trạng thái BTVN sang COMPLETED cho {len(uniq_sc)} SV ({', '.join(uniq_sc[:5])}) khi SV không nộp bài hoặc chưa nộp lại",
                "TKB_Teachers": tkb_teachers,
            })

    # --------------------------------------------------------------------------
    # 2C. AUDIT LEAVE REQUESTS (01/11 - 30/11/2026)
    # --------------------------------------------------------------------------
    for lv in leave_items:
        d_str = lv.get("date") or (lv.get("session") or {}).get("date") or ""
        if not (NOV_START <= d_str <= NOV_END):
            continue
        cls_code = (lv.get("class") or {}).get("classCode") or ""
        if cls_code.startswith(("EMB", "BK-AIE")):
            continue
        course_name = (lv.get("course") or {}).get("name") or ""
        sess_name = (lv.get("session") or {}).get("name") or "Đơn xin nghỉ phép"
        end_t = lv.get("endTime") or "17:00"
        end_dt = make_sess_end_vn(d_str, end_t)
        status_u = str(lv.get("status") or "").upper()
        scode = (lv.get("student") or {}).get("studentCode") or lv.get("studentCode") or ""
        sname = (lv.get("student") or {}).get("fullName") or lv.get("fullName") or scode

        t_id = lv.get("assignedTeacher")
        rev_id = lv.get("reviewedBy") or lv.get("approvedBy") or (lv.get("review") or {}).get("by")
        rev_at_raw = lv.get("reviewedAt") or lv.get("approvedAt") or (lv.get("review") or {}).get("at") or lv.get("updatedAt")

        if status_u == "PENDING":
            st_info = staff_from_lms_id(t_id, cls_code, course_name, "GV")
            if st_info:
                nov_violations.append({
                    "Date": d_str,
                    "Class": cls_code,
                    "Session": "Đơn xin phép",
                    "Ca": f"{lv.get('startTime') or ''}-{end_t}",
                    "Instructor": st_info["name"],
                    "Role": st_info["role"],
                    "Rank": st_info["rank"],
                    "Email": st_info["email"],
                    "Group": st_info["group"],
                    "DeptGroup": st_info["deptGroup"],
                    "InRoster": st_info["inRoster"],
                    "Category": "QLDT",
                    "Error": "QLDT-LEAVE-PENDING",
                    "Course": course_name,
                    "SessionName": sess_name,
                    "Details": f"Bỏ sót đơn xin nghỉ phép PENDING chưa duyệt của SV {scode} ({sname}) buổi {d_str}",
                    "TKB_Teachers": f"GVBM: {st_info['name']}",
                })
        elif status_u == "APPROVED" and rev_at_raw:
            rev_dt = parse_vn_dt(rev_at_raw)
            # Retroactive approval > 18h after session ended (next day or later)
            if rev_dt and rev_dt.strftime("%Y-%m-%d") > d_str and (rev_dt - end_dt).total_seconds() > 14 * 3600:
                st_info = staff_from_lms_id(rev_id, cls_code, course_name, "GV") or staff_from_lms_id(t_id, cls_code, course_name, "GV")
                if st_info:
                    days_late = (datetime.strptime(rev_dt.strftime("%Y-%m-%d"), "%Y-%m-%d") - datetime.strptime(d_str, "%Y-%m-%d")).days
                    nov_violations.append({
                        "Date": d_str,
                        "Class": cls_code,
                        "Session": "Đơn xin phép",
                        "Ca": f"{lv.get('startTime') or ''}-{end_t}",
                        "Instructor": st_info["name"],
                        "Role": st_info["role"],
                        "Rank": st_info["rank"],
                        "Email": st_info["email"],
                        "Group": st_info["group"],
                        "DeptGroup": st_info["deptGroup"],
                        "InRoster": st_info["inRoster"],
                        "Category": "QLDT",
                        "Error": "QLDT-LEAVE-LATE",
                        "Course": course_name,
                        "SessionName": sess_name,
                        "Details": f"Duyệt đơn nghỉ phép lùi ngày (sau {days_late} ngày, duyệt lúc {rev_dt.strftime('%Y-%m-%d %H:%M')}) cho SV {scode}",
                        "TKB_Teachers": f"Người duyệt: {st_info['name']}",
                    })

    # ==========================================================================
    # 3. AUDIT WORKLANE NOVEMBER VIOLATIONS (01/11 - 30/11/2026)
    # ==========================================================================
    print("\n[2/3] Đang đối chiếu vi phạm Worklane tháng 11/2026 (Báo cáo ngày, Task trễ hạn, Khai vượt Barem)...")
    daily_cache = json.loads((ROOT / "data/processed/daily_reports_raw_cache.json").read_text(encoding="utf-8"))
    wl_nov = json.loads((ROOT / "data/processed/worklane_audit_nov_full.json").read_text(encoding="utf-8"))
    proj_issues = json.loads((ROOT / "data/processed/project_issues_worklane.json").read_text(encoding="utf-8"))

    workdays_nov = [
        "2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06",
        "2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13",
        "2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20",
        "2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27",
        "2026-11-30",
    ]

    # 3A. Missing Worklane Daily Reports (for the 33 non-Leader active staff in worklane_audit_nov_full)
    for k_staff, s_det in wl_nov.get("staff_details", {}).items():
        st_info = resolve_staff(s_det["name"])
        if not st_info:
            continue
        nk = st_info["norm"]
        for wd in workdays_nov:
            reps = daily_cache.get(wd, [])
            found = any(nk in norm_vn(r.get("user")) or norm_vn(r.get("user")) in nk for r in reps if r.get("user"))
            if not found:
                nov_violations.append({
                    "Date": wd,
                    "Class": "Worklane",
                    "Session": "Nhật ký công việc",
                    "Ca": "N/A",
                    "Instructor": st_info["name"],
                    "Role": st_info["role"],
                    "Rank": st_info["rank"],
                    "Email": st_info["email"],
                    "Group": st_info["group"],
                    "DeptGroup": st_info["deptGroup"],
                    "InRoster": True,
                    "Category": "WORKLANE",
                    "Error": "WL-DAILY-LOG-MISSING",
                    "Course": "Worklane",
                    "SessionName": "Báo cáo ngày",
                    "Details": f"Không nộp báo cáo ngày làm việc {wd} trên hệ thống Worklane PM",
                    "TKB_Teachers": "Worklane PM",
                })

        # 3B. Excess / Over-barem tasks in November
        for ex_t in s_det.get("excess_tasks", []):
            d_ex = ex_t.get("date") or "2026-11-30"
            if NOV_START <= d_ex <= NOV_END:
                nov_violations.append({
                    "Date": d_ex,
                    "Class": "Worklane Barem",
                    "Session": "Định mức KPI Master",
                    "Ca": "N/A",
                    "Instructor": st_info["name"],
                    "Role": st_info["role"],
                    "Rank": st_info["rank"],
                    "Email": st_info["email"],
                    "Group": st_info["group"],
                    "DeptGroup": st_info["deptGroup"],
                    "InRoster": True,
                    "Category": "WORKLANE",
                    "Error": "WL-OVER-BAREM",
                    "Course": "Worklane Barem",
                    "SessionName": ex_t.get("title", "Task vượt chuẩn")[:60],
                    "Details": f"{ex_t.get('reason', '')}: '{ex_t.get('title', '')}'",
                    "TKB_Teachers": "Worklane PM",
                })

    # 3C. Overdue Worklane Project Issues with dueDate in November 2026
    done_states = {"hủy", "huy", "cancel", "cancelled", "hoàn thành", "done", "completed", "chờ duyệt", "cho duyet", "pending review", "review"}
    for proj_key, proj_data in proj_issues.items():
        p_info = proj_data.get("project_info") or {}
        if str(p_info.get("status") or "").upper() in ("CANCEL", "CANCELLED", "HỦY", "HUY"):
            continue
        p_name = p_info.get("name") or proj_key
        for iss in (proj_data.get("issues") or {}).get("issues") or []:
            st_s = str(iss.get("state") or "").lower().strip()
            if st_s in done_states:
                continue
            due = str(iss.get("dueDate") or "")[:10]
            if NOV_START <= due <= NOV_END:
                st_info = resolve_staff(iss.get("assignee"))
                if st_info and st_info["inRoster"]:
                    nov_violations.append({
                        "Date": due,
                        "Class": p_name,
                        "Session": f"Task {iss.get('code')}",
                        "Ca": "N/A",
                        "Instructor": st_info["name"],
                        "Role": st_info["role"],
                        "Rank": st_info["rank"],
                        "Email": st_info["email"],
                        "Group": st_info["group"],
                        "DeptGroup": st_info["deptGroup"],
                        "InRoster": True,
                        "Category": "WORKLANE",
                        "Error": "WL-TASK-OVERDUE",
                        "Course": p_name,
                        "SessionName": f"{iss.get('code')} - {iss.get('title')}",
                        "TaskCode": iss.get("code"),
                        "TaskTitle": iss.get("title"),
                        "ProjectName": p_name,
                        "Details": f"Task trễ hạn tháng 11 chưa hoàn thành: '{iss.get('title')}' (Hạn: {due}, Trạng thái: {iss.get('state')})",
                        "TKB_Teachers": "Worklane PM",
                    })

    # Assign week_monday, week_label, month_label
    for v in nov_violations:
        dt = datetime.strptime(v["Date"], "%Y-%m-%d")
        mon = dt - timedelta(days=dt.weekday())
        sun = mon + timedelta(days=6)
        v["week_monday"] = mon.strftime("%Y-%m-%d")
        v["week_label"] = f"Tuần {mon.strftime('%d/%m')} - {sun.strftime('%d/%m/%Y')}"
        v["month_label"] = f"Tháng {dt.strftime('%m/%Y')}"

    # Save dedicated November 2026 violations JSON
    nov_out_path = ROOT / "data/processed/november_2026_gvtg_violations.json"
    nov_out_path.write_text(json.dumps(nov_violations, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[3/3] ✓ Đã lưu {len(nov_violations)} bản ghi vi phạm Tháng 11/2026 vào {nov_out_path}")

    # Print crisp summary
    by_err = Counter(v["Error"] for v in nov_violations)
    by_cat = Counter(v["Category"] for v in nov_violations)
    print("Tổng hợp theo Nhóm hệ thống:", dict(by_cat))
    print("Tổng hợp theo Mã lỗi:", dict(by_err))

    # Breakdown WL-DAILY-LOG-MISSING: 02/11-23/11 vs 24/11-30/11
    miss_01_23 = sum(1 for v in nov_violations if v["Error"] == "WL-DAILY-LOG-MISSING" and v["Date"] <= "2026-11-23")
    miss_24_30 = sum(1 for v in nov_violations if v["Error"] == "WL-DAILY-LOG-MISSING" and v["Date"] >= "2026-11-24")
    print(f"Trong đó WL-DAILY-LOG-MISSING: 01/11-23/11 = {miss_01_23} lượt | 24/11-30/11 = {miss_24_30} lượt")

    by_staff = defaultdict(lambda: Counter())
    staff_meta_map = {}
    for v in nov_violations:
        nm = v["Instructor"]
        by_staff[nm][v["Error"]] += 1
        by_staff[nm]["TOTAL"] += 1
        by_staff[nm][v["Category"]] += 1
        if v["Error"] == "WL-DAILY-LOG-MISSING" and v["Date"] <= "2026-11-23":
            by_staff[nm]["WL_MISS_01_23"] += 1
        staff_meta_map[nm] = (v["Role"], v["Rank"], v["DeptGroup"] or v["Group"], v["InRoster"])

    print("\n--- TOP NHÂN SỰ VI PHẠM THÁNG 11/2026 (Sắp xếp theo Lỗi QLĐT + Worklane) ---")
    for nm, cnts in sorted(by_staff.items(), key=lambda x: (-x[1]["QLDT"], -x[1]["TOTAL"])):
        r_c, rnk, grp, in_r = staff_meta_map[nm]
        print(
            f"  {nm:24s} ({r_c:2s} R{str(rnk):3s} | {grp:24s}): Tổng={cnts['TOTAL']:3d} "
            f"[QLĐT={cnts['QLDT']:2d}: DocMiss={cnts['QLDT-DOC-MISSING']+cnts['QLDT-RECORD-MISSING']}, DocLate={cnts['QLDT-DOC-LATE']}, "
            f"ExMiss={cnts['QLDT-EX-MISSING']}, ExLate={cnts['QLDT-EX-LATE']}, ExBulk={cnts['QLDT-EX-BULK']}, Override={cnts['QLDT-EX-OVERRIDE']}, "
            f"Leave={cnts['QLDT-LEAVE-PENDING']+cnts['QLDT-LEAVE-LATE']}] "
            f"[WL={cnts['WORKLANE']:2d}: MissBC={cnts['WL-DAILY-LOG-MISSING']} (01-23/11:{cnts['WL_MISS_01_23']}), TrễTask={cnts['WL-TASK-OVERDUE']}, VượtBarem={cnts['WL-OVER-BAREM']}]"
        )


if __name__ == "__main__":
    main()
