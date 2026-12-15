from __future__ import annotations
from pmo.reports.common import *

def build_report2_data() -> dict[str, Any]:
    students_all: list[dict[str, Any]] = []

    # --- PART A: KS25 (All students from Bao_Cao_Hoc_Vu_K25 + agent2_output + Live LMS KS25) ---
    a2 = json.loads((ROOT / "data" / "processed" / "agent2_output.json").read_text(encoding="utf-8"))
    care_by_name: dict[str, dict[str, Any]] = {}
    for x in a2.get("care_list", []):
        if x.get("batch") in ("K25", "QTKD K25"):
            care_by_name[str(x.get("full_name", "")).strip().lower()] = x

    # Load live LMS student-level violations for KS25 courses (IT-301, DA301, IT-106-K25, IT105-K25, AI301)
    ks25_lms_viol_by_student: dict[tuple[str, str], list[str]] = defaultdict(list)
    ks25_lms_metrics_by_student: dict[tuple[str, str], dict[str, float]] = defaultdict(lambda: {"att": 0.0, "hw": 0.0, "el": 0.0})
    ks25_lms_path = ROOT / "data" / "processed" / "ks25_lms_current_courses.json"
    if ks25_lms_path.exists():
        ks25_lms_raw = json.loads(ks25_lms_path.read_text(encoding="utf-8"))
        active_k25_codes = {
            "IT-301": "IT301A (CTDL&GT)",
            "DA301": "DA301 (PTDL AI Agent)",
            "IT-106-K25": "IT206 (Agile/Scrum)",
            "IT105-K25": "IT105 (PTTKHT)",
            "AI301": "AI301 (AI Agent)",
        }
        for c in ks25_lms_raw.get("classes", []):
            code = c.get("courseCode", "")
            if code not in active_k25_codes:
                continue
            c_label = active_k25_codes[code]
            cname_norm = norm_k25_class(c.get("className", ""))
            for d in (c.get("cc") or {}).get("details", []):
                nm_key = str(d.get("name") or "").strip().lower()
                rate = float(d.get("absRate") or 0.0)
                ks25_lms_viol_by_student[(cname_norm, nm_key)].append(f"{c_label}: Vắng {rate:.1f}% ({d.get('absentSessions', 0)} buổi)")
                ks25_lms_metrics_by_student[(cname_norm, nm_key)]["att"] = max(ks25_lms_metrics_by_student[(cname_norm, nm_key)]["att"], rate)
            for d in (c.get("bt") or {}).get("details", []):
                nm_key = str(d.get("name") or "").strip().lower()
                rate = float(d.get("missingRate") or 0.0)
                ks25_lms_viol_by_student[(cname_norm, nm_key)].append(f"{c_label}: Thiếu BTVN {rate:.1f}% ({d.get('done', 0)}/{d.get('hwTotal', 0)} bài)")
                ks25_lms_metrics_by_student[(cname_norm, nm_key)]["hw"] = max(ks25_lms_metrics_by_student[(cname_norm, nm_key)]["hw"], rate)
            for d in (c.get("el") or {}).get("details", []):
                nm_key = str(d.get("name") or "").strip().lower()
                rate = float(d.get("violationPercent") or 0.0)
                ks25_lms_viol_by_student[(cname_norm, nm_key)].append(f"{c_label}: Trễ EL {rate:.1f}%")
                ks25_lms_metrics_by_student[(cname_norm, nm_key)]["el"] = max(ks25_lms_metrics_by_student[(cname_norm, nm_key)]["el"], rate)

    wb25_path = ROOT / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx" / "02_Hoc_Vu_K25_Va_Doi_Soat_PTIT" / "Bao_Cao_Hoc_Vu_K25_Trang_Thai_Va_Tin_Chi_Xuong_Khoa_K26_LarkBase_v2.xlsx"
    if wb25_path.exists():
        wb25 = openpyxl.load_workbook(wb25_path, data_only=True)
        ws25 = wb25["01_DS_K25_Trang_Thai_Va_Tin_Chi"] if "01_DS_K25_Trang_Thai_Va_Tin_Chi" in wb25.sheetnames else wb25[wb25.sheetnames[0]]
        # Auto-detect header row (Row 1 in LarkBase_v2, Row 4 in legacy sheet)
        hdr_row_idx = 1
        for candidate_r in (1, 2, 3, 4):
            row_strs = [str(ws25.cell(candidate_r, c).value or "").strip() for c in range(1, ws25.max_column + 1)]
            if "Mã sinh viên" in row_strs or "Tên sinh viên" in row_strs:
                hdr_row_idx = candidate_r
                break
        h25 = [str(ws25.cell(hdr_row_idx, c).value or "").strip() for c in range(1, ws25.max_column + 1)]
        ks25_iter_rows = range(hdr_row_idx + 1, ws25.max_row + 1)
    else:
        ws25 = None
        h25 = []
        ks25_iter_rows = range(0)

    # Track K25 students who transferred down to K26 classes so we can enrich KS26 or keep them cleanly classified
    k25_down_to_k26_notes: dict[str, dict[str, Any]] = {}

    for r in ks25_iter_rows:
        vals = [ws25.cell(r, c).value for c in range(1, ws25.max_column + 1)]
        if not any(vals):
            continue
        d = dict(zip(h25, vals))
        code = str(d.get("Mã sinh viên") or "").strip()
        name = str(d.get("Tên sinh viên") or "").strip()
        raw_cls = str(d.get("Mã lớp hiện tại") or "").strip()
        if not raw_cls:
            continue
        cl = norm_k25_class(raw_cls)
        sys_status = str(d.get("Trạng thái trên hệ thống") or "").strip()
        study_state = str(d.get("Tình trạng học tập") or "").strip()
        detail_note = str(d.get("Chi tiết tình trạng học tập") or "").strip()
        def _safe_int(val: Any) -> int:
            try:
                return int(float(str(val or 0).strip().replace("—", "0").replace("-", "0") or 0))
            except ValueError:
                return 0
        total_mon = _safe_int(d.get("Tổng môn K1&2"))
        fail_mon = _safe_int(d.get("Số môn trượt K1&2"))
        fail_rate_str = str(d.get("Tỷ lệ trượt K1&2") or "0%").replace("%", "").replace("—", "0").strip()
        try:
            fail_rate = float(fail_rate_str)
        except ValueError:
            fail_rate = round(fail_mon / total_mon * 100, 1) if total_mon else 0.0
        if fail_rate <= 1.0 and fail_mon > 0 and total_mon > 0:
            fail_rate = round(fail_mon / total_mon * 100, 1)

        # If this student's current class is a K26 class (transferred down to K26), store in k25_down_to_k26_notes
        if "K26" in cl or "KS26" in cl:
            k25_down_to_k26_notes[name.lower()] = {
                "code": code,
                "className": cl,
                "sysStatus": sys_status,
                "studyState": study_state,
                "detailNote": detail_note,
                "failMon": fail_mon,
                "totalMon": total_mon,
                "failRate": fail_rate,
            }
            continue

        care = care_by_name.get(name.lower())
        lms_viols = ks25_lms_viol_by_student.get((cl, name.lower()), [])
        lms_m = ks25_lms_metrics_by_student.get((cl, name.lower()), {"att": 0.0, "hw": 0.0, "el": 0.0})

        if care:
            att = round(max(float(care.get("att") or 0), lms_m["att"]), 1)
            hw_care = float(care.get("hw") or 100.0)
            # In agent2 care_list, hw is completion rate (0-100) or missing rate; convert to missing rate if > 50 and no violation reason
            hw_miss = round(100.0 - hw_care, 1) if hw_care > 50 else round(hw_care, 1)
            hw = round(max(hw_miss, lms_m["hw"]), 1)
            el = round(max(float(care.get("el") or 0), lms_m["el"]), 1)
            rp = round(float(care.get("rp") or 0), 1)
            p_pass = round(float(care.get("p_final") or 0), 1)
            course_name = "IT301A (CTDL&GT) & Agile/PTTKHT" if "CNTT" in cl else "DA301 (PTDL AI Agent) & AI301"
            reasons = "; ".join(care.get("reasons") or [])
            risk_lvl = care.get("risk_level", "")
        else:
            att = round(lms_m["att"], 1) if lms_m["att"] > 0 else 0.0
            hw = round(lms_m["hw"], 1) if lms_m["hw"] > 0 else 0.0
            el = round(lms_m["el"], 1) if lms_m["el"] > 0 else 0.0
            rp = None
            p_pass = None
            course_name = "IT301A (CTDL&GT) & Agile/PTTKHT" if "CNTT" in cl else "DA301 (PTDL AI Agent) & AI301"
            reasons = ""
            risk_lvl = ""

        # Classify into exact 4 categories + explicit sub-category + severity + action plan
        if sys_status == "Bảo lưu" or study_state == "Bảo lưu":
            group = "Bảo lưu"
            p_pass = 0.0
            risk_sub = "7. Hồ sơ Bảo lưu học vụ"
            risk_lvl_lbl = "🟣 Bảo lưu"
            criteria_hit = f"Bảo lưu học vụ ({detail_note})"
            action_plan = "Giáo vụ & CVHT theo dõi lịch hẹn quay lại học hoặc chuyển khóa K26"
        elif sys_status == "Đình chỉ" or study_state == "Đình chỉ" or sys_status == "Chưa xếp lớp":
            group = "Bỏ học / Đình chỉ"
            p_pass = 0.0
            risk_sub = "6. Nghỉ học kéo dài / Vắng 100% chờ rút lớp"
            risk_lvl_lbl = "⛔ Bỏ học / Đình chỉ"
            criteria_hit = f"{sys_status} ({detail_note})"
            action_plan = "Giáo vụ đối soát quyết định đình chỉ & chốt danh sách khóa tài khoản điểm danh"
        else:
            # Active student ("Đang học"): evaluate pass prediction via 6-pillar criteria + LMS live violations
            if p_pass is None:
                p_pass = round(max(15.0, 92.0 - fail_rate * 0.65 - att * 0.55 - hw * 0.40 - el * 0.20 - (8.0 if sys_status == "Học lại" else 0.0)), 1)
            elif lms_viols:
                p_pass = round(max(12.0, min(p_pass, 90.0 - att * 0.60 - hw * 0.45 - fail_rate * 0.35)), 1)

            hit_list = []
            if lms_viols:
                hit_list.extend(lms_viols)
            if att is not None and att >= 20 and not any("Vắng" in x for x in hit_list):
                hit_list.append(f"Vắng chuyên cần {att}% (>=20%)")
            if hw is not None and hw >= 20 and not any("Thiếu BTVN" in x for x in hit_list):
                hit_list.append(f"Thiếu BTVN {hw}% (>=20%)")
            if el is not None and el >= 20 and not any("Trễ EL" in x for x in hit_list):
                hit_list.append(f"Chậm E-learning {el}%")
            if rp is not None and rp < 60:
                hit_list.append(f"R-point thấp ({rp}đ)")
            if fail_mon >= 2 or fail_rate >= 35:
                hit_list.append(f"Tồn đọng trượt {fail_mon}/{total_mon} môn Kỳ 1&2 ({fail_rate:.0f}%)")
            if study_state == "Nguy cơ xuống khóa":
                hit_list.append("Cảnh báo nguy cơ xuống khóa K26")

            is_at_risk = (
                p_pass < 65.0
                or risk_lvl == "RED"
                or study_state == "Nguy cơ xuống khóa"
                or fail_rate >= 50.0
                or (att is not None and att >= 20.0)
                or (hw is not None and hw >= 25.0)
            )
            if is_at_risk:
                group = "Nguy cơ không qua môn"
                criteria_hit = "; ".join(hit_list) if hit_list else (reasons or detail_note or f"Xác suất qua môn thấp ({p_pass}%)")
                risk_lvl_lbl = "🚨 Nguy cơ Đỏ (P < 50%)" if p_pass < 50.0 or (att and att >= 25) or fail_rate >= 60 else "⚠️ Nguy cơ Vàng (P 50–65%)"
                if (att and att >= 15) and (hw and hw >= 15):
                    risk_sub = "1. Vi phạm Kép (Chuyên cần + Bài tập/EL)"
                    action_plan = "CVHT gọi điện phụ huynh/SV cam kết chuyên cần; GV bộ môn & TG kèm làm bù BTVN trong 48h"
                elif att and att >= 20:
                    risk_sub = "2. Vi phạm Chuyên cần (Nguy cơ cấm thi >= 20%)"
                    action_plan = "CVHT liên hệ trực tiếp SV cảnh báo ngưỡng cấm thi 20%; kiểm soát điểm danh đầu ca"
                elif (hw and hw >= 20) or (el and el >= 20):
                    risk_sub = "3. Nợ Bài tập / Lab & Chậm E-Learning"
                    action_plan = "Trợ giảng mở phiên phụ đạo 1-1 đôn đốc nộp bù bài tập thực hành & hoàn thành E-Learning"
                elif rp is not None and rp < 60:
                    risk_sub = "4. Chưa đạt R-Point / Chưa đủ ĐK thi môn đang học"
                    action_plan = "GV bộ môn giao bài tập bổ sung cải thiện điểm R-Point trước kỳ xét điều kiện thi"
                else:
                    risk_sub = "5. Tồn đọng nợ môn kỳ trước / Nguy cơ xuống khóa"
                    action_plan = "Giáo vụ & CVHT rà soát lộ trình trả nợ môn, tư vấn học ghép hoặc bảo lãnh học thuật"
            else:
                group = "Đang học an toàn"
                risk_sub = "8. Đạt chuẩn tiến độ (An toàn)"
                risk_lvl_lbl = "🟢 An toàn (P >= 65%)"
                criteria_hit = "; ".join(hit_list) if hit_list else (reasons if reasons else "Đạt tiêu chuẩn chuyên cần & tiến độ môn hiện tại")
                action_plan = "Duy trì theo dõi định kỳ trên LMS"

        students_all.append({
            "studentCode": code,
            "fullName": name,
            "cohort": "KS25",
            "campus": "TP.HCM" if cl.startswith("HCM") else ("Hà Nội" if cl.startswith("HN") else "Chưa phân"),
            "major": "QTKD" if "QTKD" in cl else "CNTT",
            "className": cl,
            "courseContext": course_name,
            "sysStatus": sys_status,
            "studyState": study_state,
            "group": group,
            "riskSubCategory": risk_sub,
            "riskLevelLabel": risk_lvl_lbl,
            "pPass": p_pass,
            "attViol": att if att is not None else 0.0,
            "hwViol": hw if hw is not None else 0.0,
            "elViol": el if el is not None else 0.0,
            "debtSummary": f"Trượt {fail_mon}/{total_mon} môn ({fail_rate:.0f}%)" if total_mon else "0 môn nợ",
            "criteriaReason": criteria_hit,
            "actionPlan": action_plan,
        })

    # --- PART B: KS26 (All distinct students from raw LMS JSONs + M4 diagnosis + TS Doi Soat Excel) ---
    ts_notes: dict[str, dict[str, str]] = {}
    wb26_ds_path = ROOT / "output" / "02_Thong_Ke_Dot_Xuat_Theo_Task" / "Excel_Xlsx" / "Doi_Soat_Va_Phan_Loai_Hoc_Vu_SV_KS26_Gui_Tuyen_Sinh_29102026.xlsx"
    if wb26_ds_path.exists():
        wb26_ds = openpyxl.load_workbook(wb26_ds_path, data_only=True)
        ws_lech = wb26_ds["01_DS_LECH_BOI_VANG"]
        for r in range(6, ws_lech.max_row + 1):
            nm = str(ws_lech.cell(r, 6).value or "").strip().lower()
            st = str(ws_lech.cell(r, 10).value or "").strip()
            nt = str(ws_lech.cell(r, 11).value or "").strip()
            cl = str(ws_lech.cell(r, 3).value or "").strip()
            cd = str(ws_lech.cell(r, 5).value or ws_lech.cell(r, 4).value or "").strip()
            if nm:
                ts_notes[nm] = {"status": st, "note": nt, "class": cl, "code": cd}

    import sys

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from pmo.warehouse import current_period

    active_period = current_period()
    if not (ROOT / "data" / "warehouse" / active_period / "student_metrics.json").exists():
        active_period = "2026-W49"
    m4_data = json.loads((ROOT / "output" / active_period / "m4_chan_doan_lop" / "result.json").read_text(encoding="utf-8"))
    absent_all_by_class: dict[str, set[str]] = defaultdict(set)
    roster_gap_by_class: dict[str, dict[str, list[str]]] = defaultdict(dict)
    multi_by_class: dict[str, set[str]] = defaultdict(set)
    triple_by_class: dict[str, set[str]] = defaultdict(set)
    for cobj in m4_data.get("classes", []):
        cn = cobj["className"]
        for it in cobj.get("absentAllSessions", []):
            absent_all_by_class[cn].add(str(it.get("code", "")).strip())
        for it in cobj.get("rosterGaps", []):
            roster_gap_by_class[cn][str(it.get("code", "")).strip()] = it.get("missingFrom", [])
        for it in cobj.get("multiCourseStudents", []):
            multi_by_class[cn].add(str(it.get("code", "")).strip())
        for it in cobj.get("tripleInOneCourse", []):
            triple_by_class[cn].add(str(it.get("code", "")).strip())

    # Aggregate student metrics across all LMS courses of KS26 (per (className, studentCode))
    sm_list = json.loads((ROOT / "data" / "warehouse" / active_period / "student_metrics.json").read_text(encoding="utf-8"))
    cid_to_meta = {item["courseClassId"]: item for item in sm_list}
    raw_lms_dir = ROOT / "data" / "warehouse" / active_period / "raw" / "lms"

    ks26_stu_map: dict[tuple[str, str], dict[str, Any]] = {}
    for fp in sorted(raw_lms_dir.glob("*.json")):
        if fp.name.startswith("registry_"):
            continue
        d = json.loads(fp.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            continue
        cc = d.get("courseClass", {})
        cid = cc.get("courseClassId", "")
        meta = cid_to_meta.get(cid, {})
        cn = meta.get("className") or cc.get("className", "")
        code_c = meta.get("courseCode") or cc.get("courseCode", "")
        if not cn or code_c == "Orientation":
            continue
        for s in d.get("students", []):
            scode = str(s.get("studentCode") or "").strip()
            sname = str(s.get("fullName") or "").strip()
            if not scode:
                continue
            key = (cn, scode)
            if key not in ks26_stu_map:
                ks26_stu_map[key] = {
                    "className": cn,
                    "studentCode": scode,
                    "fullName": sname,
                    "courses": [],
                }
            learn = s.get("learning") or {}
            rp = learn.get("rpoint") or {}
            ks26_stu_map[key]["courses"].append({
                "courseCode": code_c,
                "attRate": float(learn.get("absenceRate") or 0),
                "btRate": float(learn.get("homeworkMissingRate") or 0),
                "elViol": round(100.0 - float((s.get("elearning") or {}).get("rate") or 100.0), 1),
                "rpoint": float(rp.get("totalScore") or 0) if rp.get("totalScore") is not None else 100.0,
                "examEligible": rp.get("examEligible") is True,
                "attended": int((s.get("absence") or {}).get("attendedSessions") or 0),
                "planned": int((s.get("absence") or {}).get("plannedSessions") or 0),
            })

    active_k26_course_names = {
        "IT216-K26": "IT216 (Thiết kế Web)",
        "IT206-K26": "IT206 (Prompting AI)",
        "SEL101": "SEL101 (Bán hàng)",
        "ENG105-K26": "ENG105 (Tiếng Anh)",
        "JPN105-K26": "JPN105 (Tiếng Nhật)",
    }

    for (cn, scode), rec in sorted(ks26_stu_map.items()):
        cs = rec["courses"]
        avg_att = round(sum(c["attRate"] for c in cs) / len(cs), 1)
        avg_bt = round(sum(c["btRate"] for c in cs) / len(cs), 1)
        avg_el = round(sum(c["elViol"] for c in cs) / len(cs), 1)
        max_att = max(c["attRate"] for c in cs)
        max_bt = max(c["btRate"] for c in cs)
        max_el = max(c["elViol"] for c in cs)
        min_rp = min(c["rpoint"] for c in cs)
        inelig_courses = [c["courseCode"] for c in cs if not c["examEligible"]]
        total_att = sum(c["attended"] for c in cs)
        total_plan = sum(c["planned"] for c in cs)

        # Build per-course violation breakdown focusing on active courses first (IT216-K26, SEL101, IT206-K26, ENG105, JPN105)
        active_viol_notes = []
        for c in cs:
            ccode = c["courseCode"]
            c_parts = []
            if c["attRate"] >= 10:
                c_parts.append(f"Vắng {c['attRate']:.1f}%")
            if c["btRate"] >= 10:
                c_parts.append(f"Nợ BT {c['btRate']:.1f}%")
            if c["elViol"] >= 10:
                c_parts.append(f"Trễ EL {c['elViol']:.1f}%")
            if not c["examEligible"] and c["rpoint"] < 100:
                c_parts.append(f"R-Point {c['rpoint']:.0f}đ")
            if c_parts:
                lbl = active_k26_course_names.get(ccode, ccode)
                active_viol_notes.append(f"{lbl} ({', '.join(c_parts)})")

        # Deterministic 6-pillar pass prediction probability
        p_raw = 100.0 - (avg_att * 0.65 + avg_bt * 0.45 + avg_el * 0.25 + max(0.0, (70.0 - min_rp)) * 0.35 + len(inelig_courses) * 12.0)
        p_pass = round(max(5.0, min(99.5, p_raw)), 1)

        is_absent_all = scode in absent_all_by_class[cn] or (total_plan > 0 and total_att == 0)
        is_roster_gap = scode in roster_gap_by_class[cn]
        is_multi = scode in multi_by_class[cn]
        is_triple = scode in triple_by_class[cn]
        ts_info = ts_notes.get(rec["fullName"].lower(), {})
        ts_st = ts_info.get("status", "")
        ts_nt = ts_info.get("note", "")
        k25_down = k25_down_to_k26_notes.get(rec["fullName"].lower())

        if "bảo lưu" in ts_nt.lower() or "bảo lưu" in ts_st.lower():
            group = "Bảo lưu"
            sys_st = "Bảo lưu"
            study_st = "Bảo lưu"
            risk_sub = "7. Hồ sơ Bảo lưu học vụ"
            risk_lvl_lbl = "🟣 Bảo lưu"
            p_pass = 0.0
            reason = f"Ghi nhận Bảo lưu ({ts_nt or ts_st})"
            action_plan = "Giáo vụ cập nhật trạng thái bảo lưu trên LMS & rút khỏi danh sách điểm danh"
        elif is_absent_all or (is_roster_gap and max_att >= 60) or ("đình chỉ học phần" in ts_st.lower() and max_att >= 75):
            group = "Bỏ học / Đình chỉ"
            sys_st = "Nghỉ hoàn toàn / Chờ rút DS"
            study_st = "Bỏ học / Đình chỉ"
            risk_sub = "6. Nghỉ học kéo dài / Vắng 100% chờ rút lớp"
            risk_lvl_lbl = "⛔ Bỏ học / Đình chỉ"
            p_pass = 0.0
            parts = []
            if is_absent_all:
                parts.append("Vắng 100% các buổi học trên LMS")
            if is_roster_gap:
                parts.append(f"Đã rút khỏi môn {', '.join(roster_gap_by_class[cn][scode])}")
            if ts_st:
                parts.append(ts_st)
            if active_viol_notes:
                parts.append("Chi tiết: " + "; ".join(active_viol_notes[:3]))
            reason = "; ".join(parts)
            action_plan = "Giáo vụ & Tuyển sinh chốt quyết định rút tên đồng bộ khỏi tất cả các môn trên LMS"
        else:
            hit = []
            if active_viol_notes:
                hit.append("Môn vi phạm: " + " | ".join(active_viol_notes[:3]))
            if inelig_courses:
                hit.append(f"Chưa đủ ĐK thi ({len(inelig_courses)} môn): {', '.join(inelig_courses)}")
            if min_rp < 60:
                hit.append(f"R-Point thấp ({min_rp:.0f}đ)")
            if is_triple:
                hit.append("Vi phạm kép cả 3 chỉ số (CC + BT + EL) trong 1 môn")
            elif is_multi:
                hit.append("Vi phạm đồng thời >= 2 môn")
            if is_roster_gap:
                hit.append(f"Lệch danh sách (thiếu tên ở {', '.join(roster_gap_by_class[cn][scode])})")
            if k25_down:
                hit.append(f"SV K25 chuyển xuống ({k25_down['detailNote'][:60]})")

            if len(inelig_courses) > 0 or p_pass < 65.0 or is_triple or max_att >= 20 or max_bt >= 25:
                group = "Nguy cơ không qua môn"
                sys_st = "Đang học (Cảnh báo)"
                study_st = "Nguy cơ trượt môn"
                reason = "; ".join(hit) if hit else f"Xác suất qua môn thấp ({p_pass}%)"
                risk_lvl_lbl = "🚨 Nguy cơ Đỏ (P < 50%)" if (p_pass < 50.0 or max_att >= 25 or is_triple) else "⚠️ Nguy cơ Vàng (P 50–65%)"
                if is_triple or (max_att >= 15 and (max_bt >= 15 or max_el >= 20)):
                    risk_sub = "1. Vi phạm Kép (Chuyên cần + Bài tập/EL)"
                    action_plan = "CVHT gặp trực tiếp SV & gọi gia đình; GV bộ môn + TG kèm nộp bù BTVN & EL trước buổi kế tiếp"
                elif max_att >= 20:
                    risk_sub = "2. Vi phạm Chuyên cần (Nguy cơ cấm thi >= 20%)"
                    action_plan = "CVHT cảnh báo ngưỡng cấm thi & hướng dẫn làm đơn bảo lãnh nếu có lý do chính đáng"
                elif max_bt >= 20 or max_el >= 20:
                    risk_sub = "3. Nợ Bài tập / Lab & Chậm E-Learning"
                    action_plan = "Trợ giảng đôn đốc nộp bù bài tập thực hành & hoàn thành 100% E-Learning trước giờ học"
                else:
                    risk_sub = "4. Chưa đạt R-Point / Chưa đủ ĐK thi môn đang học"
                    action_plan = "GV bộ môn kiểm tra và chấm bổ sung bài tập để gỡ trạng thái chưa đủ ĐK thi trên LMS"
            else:
                group = "Đang học an toàn"
                sys_st = "Đang học"
                study_st = "Đúng tiến độ"
                risk_sub = "8. Đạt chuẩn tiến độ (An toàn)"
                risk_lvl_lbl = "🟢 An toàn (P >= 65%)"
                reason = "; ".join(hit) if hit else "Đủ điều kiện thi & đạt chuẩn R-Point tất cả các môn"
                action_plan = "Duy trì nề nếp học tập"

        students_all.append({
            "studentCode": scode,
            "fullName": rec["fullName"],
            "cohort": "KS26",
            "campus": "TP.HCM" if cn.startswith("HCM") else "Hà Nội",
            "major": "QTKD" if "QTKD" in cn else "CNTT",
            "className": cn,
            "courseContext": ", ".join(c["courseCode"] for c in cs),
            "sysStatus": sys_st,
            "studyState": study_st,
            "group": group,
            "riskSubCategory": risk_sub,
            "riskLevelLabel": risk_lvl_lbl,
            "pPass": p_pass,
            "attViol": avg_att,
            "hwViol": avg_bt,
            "elViol": avg_el,
            "debtSummary": f"Chưa đủ ĐK thi: {len(inelig_courses)}/{len(cs)} môn ({', '.join(inelig_courses)})" if inelig_courses else f"Đủ ĐK {len(cs)}/{len(cs)} môn",
            "criteriaReason": reason,
            "actionPlan": action_plan,
        })

    # Build Per-Class Pass Prediction Summary Table
    by_class: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for st in students_all:
        by_class[st["className"]].append(st)

    class_summaries: list[dict[str, Any]] = []
    for cl_name in sorted(by_class.keys()):
        lst = by_class[cl_name]
        cohort = lst[0]["cohort"]
        campus = lst[0]["campus"]
        major = lst[0]["major"]
        total_n = len(lst)
        baoluu_n = sum(1 for x in lst if x["group"] == "Bảo lưu")
        bohoc_n = sum(1 for x in lst if x["group"] == "Bỏ học / Đình chỉ")
        nguyco_n = sum(1 for x in lst if x["group"] == "Nguy cơ không qua môn")
        antoan_n = sum(1 for x in lst if x["group"] == "Đang học an toàn")
        active_n = antoan_n + nguyco_n
        # Breakdown by riskSubCategory for this class
        cat_counts = Counter(x["riskSubCategory"] for x in lst if x["group"] != "Đang học an toàn")
        top_cat_summary = "; ".join(f"{k.split('. ', 1)[-1]}: {v} SV" for k, v in sorted(cat_counts.items())) if cat_counts else "100% An toàn"

        if active_n > 0:
            avg_p_active = round(sum(x["pPass"] for x in lst if x["group"] in ("Đang học an toàn", "Nguy cơ không qua môn")) / active_n, 1)
            pred_pass_cnt = round(sum((x["pPass"] / 100.0) for x in lst if x["group"] in ("Đang học an toàn", "Nguy cơ không qua môn")))
            pred_pass_rate = round(pred_pass_cnt / active_n * 100.0, 1)
        else:
            avg_p_active = 0.0
            pred_pass_cnt = 0
            pred_pass_rate = 0.0

        class_summaries.append({
            "className": cl_name,
            "cohort": cohort,
            "campus": campus,
            "major": major,
            "total": total_n,
            "activeTotal": active_n,
            "safeCount": antoan_n,
            "riskCount": nguyco_n,
            "leaveCount": baoluu_n,
            "dropCount": bohoc_n,
            "predPassCount": pred_pass_cnt,
            "predPassRate": pred_pass_rate,
            "avgProb": avg_p_active,
            "riskBreakdown": top_cat_summary,
        })

    return {
        "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M GMT+7") + " (Kỳ 2026-W49)",
        "classSummaries": class_summaries,
        "students": students_all,
    }


# ==============================================================================
# REPORT 3 DATA: Monthly Staff Performance & KPI + Email Actions for Low Performers
# ==============================================================================


def write_report2_html(data: dict[str, Any]) -> Path:
    out_path = OUT_DIR / "11_Bao_Cao_Du_Bao_Ty_Le_Qua_Mon_KS25_KS26.html"
    payload = json_for_script(data)
    content = render_shell_head("Báo Cáo 2: Dự Báo Tỷ Lệ Qua Môn KS25 – KS26 & Danh Sách Cảnh Báo")
    content += render_suite_navbar(2, "Báo cáo 2/4 · Dự báo tỷ lệ qua môn khóa KS25 & KS26 với phân loại nguyên nhân chi tiết từng lớp & xuất Excel đa Sheet")
    content += f"""
  <main class="max-w-[1680px] mx-auto px-4 sm:px-6 pt-6 space-y-6">
    <!-- Header -->
    <section class="glass-card rounded-2xl p-6 flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4">
      <div>
        <div class="flex flex-wrap items-center gap-2 mb-1.5">
          <span class="px-2.5 py-0.5 rounded-lg bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 text-[11px] font-bold uppercase tracking-wider">Báo cáo 02</span>
          <span class="px-2.5 py-0.5 rounded-lg bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[11px] font-semibold">Khóa KS25 &amp; KS26 · Hệ Thống Cảnh Báo Sớm (Kỳ 2026-W49)</span>
        </div>
        <h1 class="text-2xl font-extrabold text-white tracking-tight">DỰ BÁO TỶ LỆ QUA MÔN &amp; PHÂN LOẠI NGUY CƠ HỌC VỤ KHÓA KS25 – KS26</h1>
        <p class="text-xs text-slate-400 mt-1">
          Đánh giá đa chiều tỷ lệ qua môn từng lớp, phân loại rõ ràng theo <strong class="text-cyan-300">7 nhóm nguyên nhân</strong> kèm lý do chi tiết từng môn (<strong class="text-white">IT216-K26, IT206-K26, SEL101, IT301A-KS25, DA301</strong>) và xuất Excel tách riêng từng lớp.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2.5">
        <button onclick="exportAtRiskByClassExcel()" class="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-rose-600/25 transition">
          <i class="fa-solid fa-layer-group"></i> Xuất Excel SV Nguy Cơ Theo Từng Lớp (Tách Sheet Lớp)
        </button>
        <button onclick="exportFilteredStudentsExcel()" class="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-blue-600/25 transition">
          <i class="fa-solid fa-filter"></i> Xuất Excel Đang Lọc (.xlsx)
        </button>
        <button onclick="exportFullWorkbookExcel()" class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-emerald-600/25 transition">
          <i class="fa-solid fa-file-excel"></i> Xuất Toàn Bộ Báo Cáo (5 Sheet)
        </button>
      </div>
    </section>

    <!-- 6-Pillar Explicit Prediction Criteria Panel -->
    <section class="glass-card rounded-2xl p-5 space-y-4">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-3">
        <h2 class="text-sm font-bold text-white flex items-center gap-2">
          <i class="fa-solid fa-scale-balanced text-cyan-400"></i> Bộ Tiêu Chí Đánh Giá &amp; Mô Hình Dự Báo Tỷ Lệ Qua Môn (6 Trụ Cột Định Lượng)
        </h2>
        <span class="text-[11px] font-mono text-slate-400">Ngưỡng dự báo An toàn: Xác suất qua môn &ge; 65%</span>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
        <div class="p-3.5 rounded-xl bg-slate-900/75 border border-slate-800 space-y-1">
          <div class="flex items-center justify-between"><span class="font-bold text-blue-300">1. Chuyên cần</span><span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300">30%</span></div>
          <p class="text-[11px] text-slate-400">Vắng &le; 10%: An toàn. Vắng 10–20%: Cảnh báo. Vắng &ge; 20%: Nguy cơ cấm thi.</p>
        </div>
        <div class="p-3.5 rounded-xl bg-slate-900/75 border border-slate-800 space-y-1">
          <div class="flex items-center justify-between"><span class="font-bold text-cyan-300">2. BTVN &amp; Lab</span><span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-cyan-500/20 text-cyan-300">25%</span></div>
          <p class="text-[11px] text-slate-400">Thiếu BTVN &lt; 10%: Đạt. 10–25%: Cần nhắc nhở. &ge; 25%: Hổng thực hành.</p>
        </div>
        <div class="p-3.5 rounded-xl bg-slate-900/75 border border-slate-800 space-y-1">
          <div class="flex items-center justify-between"><span class="font-bold text-indigo-300">3. E-Learning</span><span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-300">15%</span></div>
          <p class="text-[11px] text-slate-400">Hoàn thành 100%: Đạt chuẩn. &lt; 80% tự học trước giờ lên lớp: Thiếu nền tảng.</p>
        </div>
        <div class="p-3.5 rounded-xl bg-slate-900/75 border border-slate-800 space-y-1">
          <div class="flex items-center justify-between"><span class="font-bold text-emerald-300">4. R-Point / Dự án</span><span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300">15%</span></div>
          <p class="text-[11px] text-slate-400">R-Point &ge; 70đ &amp; Đủ ĐK thi: Tích cực. Dưới 60đ: Nguy cơ trượt sát hạch.</p>
        </div>
        <div class="p-3.5 rounded-xl bg-slate-900/75 border border-slate-800 space-y-1">
          <div class="flex items-center justify-between"><span class="font-bold text-amber-300">5. Đa môn &amp; Nợ cũ</span><span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300">10%</span></div>
          <p class="text-[11px] text-slate-400">Vi phạm &ge; 2 môn đồng thời hoặc tỷ lệ trượt các kỳ trước &ge; 35%.</p>
        </div>
        <div class="p-3.5 rounded-xl bg-slate-900/75 border border-slate-800 space-y-1">
          <div class="flex items-center justify-between"><span class="font-bold text-rose-300">6. Phân loại rõ lý do</span><span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300">5%</span></div>
          <p class="text-[11px] text-slate-400">Tách rõ <strong class="text-rose-300">Vi phạm kép, Chuyên cần, Bài tập, R-Point, Nợ môn cũ, Bỏ học, Bảo lưu</strong>.</p>
        </div>
      </div>
    </section>

    <!-- Summary KPI Row -->
    <section class="grid grid-cols-2 lg:grid-cols-5 gap-4">
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-blue-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Tổng Quy Mô Hồ Sơ</div>
        <div class="text-2xl font-extrabold text-white mt-2 font-mono" id="r2-kpi-total">0</div>
        <div class="text-[11px] text-slate-400 mt-1" id="r2-kpi-active">0 SV đang học thực tế</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-emerald-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Dự Báo Tỷ Lệ Qua Môn</div>
        <div class="text-2xl font-extrabold text-emerald-400 mt-2 font-mono" id="r2-kpi-pass">0%</div>
        <div class="text-[11px] text-slate-400 mt-1" id="r2-kpi-pass-cnt">0 SV dự báo qua môn</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-rose-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Nguy Cơ Không Qua Môn</div>
        <div class="text-2xl font-extrabold text-rose-400 mt-2 font-mono" id="r2-kpi-risk">0</div>
        <div class="text-[11px] text-rose-300/80 mt-1">Đang học cần can thiệp gấp</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-1 h-full bg-purple-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Bảo Lưu Học Vụ</div>
        <div class="text-2xl font-extrabold text-purple-300 mt-2 font-mono" id="r2-kpi-leave">0</div>
        <div class="text-[11px] text-slate-400 mt-1">Hồ sơ bảo lưu tạm dừng</div>
      </div>
      <div class="glass-card glass-card-hover rounded-2xl p-5 relative overflow-hidden col-span-2 lg:col-span-1">
        <div class="absolute top-0 left-0 w-1 h-full bg-amber-500"></div>
        <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Bỏ Học / Đình Chỉ</div>
        <div class="text-2xl font-extrabold text-amber-300 mt-2 font-mono" id="r2-kpi-drop">0</div>
        <div class="text-[11px] text-slate-400 mt-1">Vắng 100% / Đình chỉ học vụ</div>
      </div>
    </section>

    <!-- Class Forecast Table + Chart -->
    <section class="grid grid-cols-1 xl:grid-cols-12 gap-6">
      <div class="xl:col-span-8 glass-card rounded-2xl overflow-hidden flex flex-col">
        <div class="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h2 class="text-sm font-bold text-white">Dự Báo Tỷ Lệ Qua Môn &amp; Phân Nhóm Rủi Ro Từng Lớp (KS25 – KS26)</h2>
            <p class="text-[11px] text-slate-400">Nhấp vào dòng lớp để lọc danh sách bên dưới, hoặc bấm <strong class="text-emerald-300">Excel Lớp</strong> để tải ngay file Excel nhóm nguy cơ của riêng lớp đó</p>
          </div>
        </div>
        <div class="overflow-auto max-h-[390px] custom-scrollbar">
          <table class="w-full text-left border-collapse text-xs">
            <thead class="sticky top-0 bg-slate-900 z-10">
              <tr class="text-[11px] font-bold uppercase text-slate-400 border-b border-slate-800">
                <th class="px-3.5 py-3">Lớp Học</th>
                <th class="px-2.5 py-3 text-center">Khóa</th>
                <th class="px-2.5 py-3 text-center">Tổng / Đang Học</th>
                <th class="px-2.5 py-3 text-center">Dự Báo Qua Môn</th>
                <th class="px-2.5 py-3 text-center">Nguy Cơ Trượt</th>
                <th class="px-2.5 py-3 text-center">Bảo Lưu</th>
                <th class="px-2.5 py-3 text-center">Bỏ Học/ĐC</th>
                <th class="px-3 py-3">Phân Loại Nguyên Nhân Chính</th>
                <th class="px-3 py-3 text-right">Xuất Lớp</th>
              </tr>
            </thead>
            <tbody id="r2-class-tbody" class="divide-y divide-slate-800/60"></tbody>
          </table>
        </div>
      </div>

      <div class="xl:col-span-4 glass-card rounded-2xl p-5 flex flex-col">
        <h2 class="text-sm font-bold text-white mb-1">Biểu Đồ Tỷ Lệ Dự Báo Qua Môn Theo Lớp Đang Học</h2>
        <p class="text-[11px] text-slate-400 mb-3">Tính trên các lớp có sinh viên đang theo học thực tế (&ge; 5 SV)</p>
        <div class="flex-1 min-h-[320px] relative">
          <canvas id="chartReport2"></canvas>
        </div>
      </div>
    </section>

    <!-- Student Filter & Exportable Risk List -->
    <section class="glass-card rounded-2xl overflow-hidden">
      <div class="p-5 border-b border-slate-800 space-y-4">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-2">
          <div>
            <h2 class="text-base font-bold text-white">Danh Sách Sinh Viên Nguy Cơ, Bảo Lưu &amp; Bỏ Học Kèm Phân Loại Nguyên Nhân &amp; Lý Do Chi Tiết</h2>
            <p class="text-xs text-slate-400">Hiển thị rõ mức độ cảnh báo, nhóm nguyên nhân chính, môn vi phạm, lý do chi tiết và hướng xử lý theo từng lớp.</p>
          </div>
          <span class="text-xs font-mono px-3 py-1 rounded-lg bg-slate-900 border border-slate-700 text-blue-300" id="r2-student-count">0 sinh viên</span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">1. Khóa đào tạo</label>
            <select id="r2-f-cohort" onchange="onR2CohortChange()" class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
              <option value="ALL">Tất cả (KS25 &amp; KS26)</option>
              <option value="KS25">Khóa KS25</option>
              <option value="KS26">Khóa KS26</option>
            </select>
          </div>
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">2. Chọn Chính Xác Lớp Học</label>
            <select id="r2-f-class" onchange="applyR2StudentFilter()" class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500 font-semibold"></select>
          </div>
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">3. Phân Nhóm Trạng Thái</label>
            <select id="r2-f-group" onchange="applyR2StudentFilter()" class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
              <option value="ALL_RISK" selected>Tất cả nhóm cần lưu ý (Nguy cơ + Bảo lưu + Bỏ học)</option>
              <option value="Nguy cơ không qua môn">Chỉ nhóm: Nguy cơ không qua môn</option>
              <option value="Bảo lưu">Chỉ nhóm: Bảo lưu</option>
              <option value="Bỏ học / Đình chỉ">Chỉ nhóm: Bỏ học / Đình chỉ</option>
              <option value="Đang học an toàn">Chỉ nhóm: Đang học an toàn</option>
              <option value="ALL">Toàn bộ sinh viên (Gồm cả An toàn)</option>
            </select>
          </div>
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">4. Phân Loại Nguyên Nhân Nguy Cơ</label>
            <select id="r2-f-subcat" onchange="applyR2StudentFilter()" class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
              <option value="ALL">-- Tất cả nguyên nhân --</option>
              <option value="1. Vi phạm Kép (Chuyên cần + Bài tập/EL)">1. Vi phạm Kép (Chuyên cần + Bài tập/EL)</option>
              <option value="2. Vi phạm Chuyên cần (Nguy cơ cấm thi >= 20%)">2. Vi phạm Chuyên cần (Nguy cơ cấm thi &ge; 20%)</option>
              <option value="3. Nợ Bài tập / Lab & Chậm E-Learning">3. Nợ Bài tập / Lab &amp; Chậm E-Learning</option>
              <option value="4. Chưa đạt R-Point / Chưa đủ ĐK thi môn đang học">4. Chưa đạt R-Point / Chưa đủ ĐK thi</option>
              <option value="5. Tồn đọng nợ môn kỳ trước / Nguy cơ xuống khóa">5. Tồn đọng nợ môn kỳ trước / Xuống khóa</option>
              <option value="6. Nghỉ học kéo dài / Vắng 100% chờ rút lớp">6. Nghỉ học kéo dài / Vắng 100% chờ rút lớp</option>
              <option value="7. Hồ sơ Bảo lưu học vụ">7. Hồ sơ Bảo lưu học vụ</option>
              <option value="8. Đạt chuẩn tiến độ (An toàn)">8. Đạt chuẩn tiến độ (An toàn)</option>
            </select>
          </div>
          <div>
            <label class="text-[11px] font-semibold text-slate-400 block mb-1">5. Tìm kiếm Mã SV / Họ tên / Lý do</label>
            <input id="r2-f-search" oninput="applyR2StudentFilter()" type="text" placeholder="Nhập Mã SV, Họ tên, Môn..." class="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs rounded-xl px-3 py-2 outline-none focus:border-blue-500">
          </div>
        </div>
      </div>

      <div class="overflow-x-auto max-h-[580px] custom-scrollbar">
        <table class="w-full text-left border-collapse text-xs">
          <thead class="sticky top-0 bg-slate-900 z-10">
            <tr class="text-[11px] font-bold uppercase text-slate-400 border-b border-slate-800">
              <th class="px-3.5 py-3">STT</th>
              <th class="px-3.5 py-3">Mã SV</th>
              <th class="px-3.5 py-3">Họ và Tên</th>
              <th class="px-3.5 py-3">Lớp Hiện Tại</th>
              <th class="px-3.5 py-3 text-center">Nhóm &amp; Mức Độ</th>
              <th class="px-3.5 py-3">Phân Loại Nguyên Nhân</th>
              <th class="px-3.5 py-3 text-center">Dự Báo Đỗ</th>
              <th class="px-3.5 py-3 text-center">CC / BTVN / EL (%)</th>
              <th class="px-3.5 py-3">ĐK Thi / Nợ Môn</th>
              <th class="px-3.5 py-3">Lý Do Chi Tiết &amp; Hướng Xử Lý</th>
            </tr>
          </thead>
          <tbody id="r2-student-tbody" class="divide-y divide-slate-800/60"></tbody>
        </table>
      </div>
    </section>
  </main>

  <script>
    const R2_DATA = {payload};
    let r2FilteredStudents = [];
    let r2Chart = null;

    function populateClassDropdown() {{
      const coh = document.getElementById('r2-f-cohort').value;
      const sel = document.getElementById('r2-f-class');
      const prevVal = sel.value;
      const classes = R2_DATA.classSummaries.filter(c => coh === 'ALL' || c.cohort === coh);
      let opts = '<option value="ALL">-- Tất cả các lớp --</option>';
      classes.forEach(c => {{
        opts += `<option value="${{c.className}}">${{c.className}} (${{c.cohort}} · ${{c.total}} SV · Nguy cơ: ${{c.riskCount}} | BL: ${{c.leaveCount}} | Bỏ: ${{c.dropCount}})</option>`;
      }});
      sel.innerHTML = opts;
      if ([...sel.options].some(o => o.value === prevVal)) {{
        sel.value = prevVal;
      }} else {{
        sel.value = 'ALL';
      }}
    }}

    function selectClassFromSummary(className) {{
      const coh = R2_DATA.classSummaries.find(c => c.className === className)?.cohort || 'ALL';
      document.getElementById('r2-f-cohort').value = coh;
      populateClassDropdown();
      document.getElementById('r2-f-class').value = className;
      applyR2StudentFilter();
      document.getElementById('r2-f-class').scrollIntoView({{ behavior: 'smooth', block: 'center' }});
    }}

    function onR2CohortChange() {{
      populateClassDropdown();
      applyR2StudentFilter();
    }}

    function renderSummaryAndChart() {{
      const coh = document.getElementById('r2-f-cohort').value;
      const clsSel = document.getElementById('r2-f-class').value;
      const sums = R2_DATA.classSummaries.filter(c => (coh === 'ALL' || c.cohort === coh) && (clsSel === 'ALL' || c.className === clsSel));

      const tot = sums.reduce((a, b) => a + b.total, 0);
      const act = sums.reduce((a, b) => a + b.activeTotal, 0);
      const predCnt = sums.reduce((a, b) => a + b.predPassCount, 0);
      const risk = sums.reduce((a, b) => a + b.riskCount, 0);
      const leave = sums.reduce((a, b) => a + b.leaveCount, 0);
      const drop = sums.reduce((a, b) => a + b.dropCount, 0);
      const passRate = act > 0 ? (predCnt / act * 100) : 0;

      document.getElementById('r2-kpi-total').textContent = tot;
      document.getElementById('r2-kpi-active').textContent = `${{act}} SV đang theo học`;
      document.getElementById('r2-kpi-pass').textContent = `${{passRate.toFixed(1)}}%`;
      document.getElementById('r2-kpi-pass-cnt').textContent = `~${{predCnt}}/${{act}} SV dự báo qua môn`;
      document.getElementById('r2-kpi-risk').textContent = risk;
      document.getElementById('r2-kpi-leave').textContent = leave;
      document.getElementById('r2-kpi-drop').textContent = drop;

      const allSums = R2_DATA.classSummaries.filter(c => coh === 'ALL' || c.cohort === coh);
      document.getElementById('r2-class-tbody').innerHTML = allSums.map(c => {{
        const isSel = c.className === clsSel ? 'bg-blue-900/40 ring-1 ring-inset ring-blue-500/60' : 'hover:bg-slate-800/40';
        const passBadge = c.activeTotal === 0
          ? '<span class="text-slate-500">—</span>'
          : `<span class="px-2 py-0.5 rounded font-mono font-bold ${{c.predPassRate >= 75 ? 'bg-emerald-500/15 text-emerald-300' : 'bg-amber-500/15 text-amber-300'}}">${{c.predPassRate.toFixed(1)}}%</span>`;
        return `<tr onclick="selectClassFromSummary('${{c.className}}')" class="cursor-pointer transition ${{isSel}}">
          <td class="px-3.5 py-2.5 font-bold text-white">${{c.className}}</td>
          <td class="px-2.5 py-2.5 text-center"><span class="px-2 py-0.5 rounded text-[10px] font-bold ${{c.cohort === 'KS26' ? 'bg-blue-500/15 text-blue-300' : 'bg-indigo-500/15 text-indigo-300'}}">${{c.cohort}}</span></td>
          <td class="px-2.5 py-2.5 text-center font-mono text-slate-200">${{c.total}} / <strong class="text-white">${{c.activeTotal}}</strong></td>
          <td class="px-2.5 py-2.5 text-center">${{passBadge}}</td>
          <td class="px-2.5 py-2.5 text-center font-mono text-rose-300 font-bold">${{c.riskCount}}</td>
          <td class="px-2.5 py-2.5 text-center font-mono text-purple-300">${{c.leaveCount}}</td>
          <td class="px-2.5 py-2.5 text-center font-mono text-amber-300">${{c.dropCount}}</td>
          <td class="px-3 py-2.5 text-[11px] text-slate-300 max-w-[260px] truncate" title="${{c.riskBreakdown || ''}}">${{c.riskBreakdown || '—'}}</td>
          <td class="px-3 py-2.5 text-right">
            <button onclick="exportSingleClassRiskExcel(event, '${{c.className}}')" class="px-2.5 py-1 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/40 text-emerald-300 border border-emerald-500/30 text-[11px] font-bold transition whitespace-nowrap">
              <i class="fa-solid fa-file-excel mr-1"></i>Excel Lớp
            </button>
          </td>
        </tr>`;
      }}).join('');

      const activeClasses = allSums.filter(c => c.activeTotal >= 5);
      const ctx = document.getElementById('chartReport2').getContext('2d');
      if (r2Chart) r2Chart.destroy();
      r2Chart = new Chart(ctx, {{
        type: 'bar',
        data: {{
          labels: activeClasses.map(c => c.className),
          datasets: [
            {{
              label: 'Dự báo Qua môn (%)',
              data: activeClasses.map(c => c.predPassRate),
              backgroundColor: activeClasses.map(c => c.predPassRate >= 75 ? 'rgba(16, 185, 129, 0.78)' : 'rgba(245, 158, 11, 0.78)'),
              borderRadius: 5,
            }}
          ]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{ legend: {{ display: false }} }},
          scales: {{
            x: {{ ticks: {{ color: '#94a3b8', font: {{ size: 9 }} }}, grid: {{ display: false }} }},
            y: {{ min: 0, max: 100, ticks: {{ color: '#94a3b8', callback: v => v + '%' }}, grid: {{ color: 'rgba(148,163,184,0.1)' }} }}
          }}
        }}
      }});
    }}

    function groupBadge(grp, lvl) {{
      const lvlHtml = lvl ? `<div class="text-[10px] text-slate-400 mt-0.5">${{lvl}}</div>` : '';
      if (grp === 'Nguy cơ không qua môn') return `<span class="px-2 py-0.5 rounded-md bg-rose-500/15 text-rose-300 border border-rose-500/30 text-[11px] font-bold">Nguy cơ trượt</span>${{lvlHtml}}`;
      if (grp === 'Bảo lưu') return `<span class="px-2 py-0.5 rounded-md bg-purple-500/15 text-purple-300 border border-purple-500/30 text-[11px] font-bold">Bảo lưu</span>${{lvlHtml}}`;
      if (grp === 'Bỏ học / Đình chỉ') return `<span class="px-2 py-0.5 rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[11px] font-bold">Bỏ học / ĐC</span>${{lvlHtml}}`;
      return `<span class="px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 text-[11px] font-bold">An toàn</span>${{lvlHtml}}`;
    }}

    function subCatBadge(sub) {{
      if (!sub) return '—';
      let cls = 'bg-slate-800 text-slate-300 border-slate-700';
      if (sub.startsWith('1.')) cls = 'bg-rose-500/20 text-rose-200 border-rose-500/40';
      else if (sub.startsWith('2.')) cls = 'bg-orange-500/20 text-orange-200 border-orange-500/40';
      else if (sub.startsWith('3.')) cls = 'bg-cyan-500/20 text-cyan-200 border-cyan-500/40';
      else if (sub.startsWith('4.')) cls = 'bg-indigo-500/20 text-indigo-200 border-indigo-500/40';
      else if (sub.startsWith('5.')) cls = 'bg-amber-500/20 text-amber-200 border-amber-500/40';
      else if (sub.startsWith('6.')) cls = 'bg-amber-600/20 text-amber-300 border-amber-500/40';
      else if (sub.startsWith('7.')) cls = 'bg-purple-500/20 text-purple-200 border-purple-500/40';
      else if (sub.startsWith('8.')) cls = 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30';
      return `<span class="px-2 py-1 rounded-md border text-[11px] font-semibold inline-block ${{cls}}">${{sub}}</span>`;
    }}

    function applyR2StudentFilter() {{
      const coh = document.getElementById('r2-f-cohort').value;
      const clsSel = document.getElementById('r2-f-class').value;
      const grpSel = document.getElementById('r2-f-group').value;
      const subSel = document.getElementById('r2-f-subcat').value;
      const q = document.getElementById('r2-f-search').value.trim().toLowerCase();

      // Exact strict equality filtering on className
      r2FilteredStudents = R2_DATA.students.filter(s => {{
        if (coh !== 'ALL' && s.cohort !== coh) return false;
        if (clsSel !== 'ALL' && s.className !== clsSel) return false;
        if (grpSel === 'ALL_RISK') {{
          if (s.group === 'Đang học an toàn') return false;
        }} else if (grpSel !== 'ALL' && s.group !== grpSel) {{
          return false;
        }}
        if (subSel !== 'ALL' && s.riskSubCategory !== subSel) return false;
        if (q) {{
          const hay = `${{s.studentCode}} ${{s.fullName}} ${{s.className}} ${{s.riskSubCategory}} ${{s.criteriaReason}} ${{s.courseContext}} ${{s.actionPlan}}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }}
        return true;
      }});

      renderSummaryAndChart();
      document.getElementById('r2-student-count').textContent = `${{r2FilteredStudents.length}} sinh viên`;
      const tbody = document.getElementById('r2-student-tbody');
      if (!r2FilteredStudents.length) {{
        tbody.innerHTML = `<tr><td colspan="10" class="px-4 py-8 text-center text-slate-400">Không có sinh viên nào khớp với điều kiện lọc hiện tại.</td></tr>`;
        return;
      }}
      tbody.innerHTML = r2FilteredStudents.map((s, i) => `
        <tr class="hover:bg-slate-800/40 transition">
          <td class="px-3.5 py-2.5 font-mono text-slate-400">${{i + 1}}</td>
          <td class="px-3.5 py-2.5 font-mono text-blue-300 font-semibold">${{s.studentCode}}</td>
          <td class="px-3.5 py-2.5 font-bold text-white">${{s.fullName}}</td>
          <td class="px-3.5 py-2.5">
            <span class="font-semibold text-slate-200">${{s.className}}</span>
            <span class="text-[10px] text-slate-400 ml-1">(${{s.cohort}})</span>
          </td>
          <td class="px-3.5 py-2.5 text-center">${{groupBadge(s.group, s.riskLevelLabel)}}</td>
          <td class="px-3.5 py-2.5">${{subCatBadge(s.riskSubCategory)}}</td>
          <td class="px-3.5 py-2.5 text-center font-mono font-bold ${{s.pPass >= 65 ? 'text-emerald-300' : 'text-rose-300'}}">${{s.pPass}}%</td>
          <td class="px-3.5 py-2.5 text-center font-mono text-[11px] text-slate-300">${{s.attViol}} / ${{s.hwViol}} / ${{s.elViol}}</td>
          <td class="px-3.5 py-2.5 text-slate-300 text-[11px]">${{s.debtSummary}}</td>
          <td class="px-3.5 py-2.5 text-[11px] text-slate-200 space-y-1">
            <div><strong class="text-amber-300">Lý do:</strong> ${{s.criteriaReason}}</div>
            <div class="text-slate-400"><strong class="text-cyan-300">Xử lý:</strong> ${{s.actionPlan || 'Theo dõi định kỳ'}}</div>
          </td>
        </tr>
      `).join('');
    }}

    const STU_EXCEL_HEADERS = [
      'STT', 'Mã Lớp', 'Mã Sinh Viên', 'Họ và Tên Sinh Viên',
      'Mức Độ Cảnh Báo', 'Phân Loại Nguyên Nhân Chính',
      'Dự Báo Đỗ (%)', 'Vắng CC (%)', 'Nợ BTVN (%)', 'Trễ EL (%)',
      'Lý Do Chi Tiết (Môn Học & Chỉ Số Cụ Thể)',
      'Phương Án Xử Lý & Đầu Mối Phụ Trách (GV/TG/CVHT)'
    ];
    const STU_EXCEL_WIDTHS = [6, 17, 15, 25, 22, 32, 14, 12, 12, 12, 50, 44];
    const STU_EXCEL_OPTS = {{
      navyCols: [1],
      boldCols: [2, 3, 5],
      badgeCols: [4, 6],
      warnNumCols: [7, 8, 9],
      leftCols: [3, 5, 10, 11]
    }};

    function getCleanLevelAndStyle(s) {{
      if (s.group === 'Bảo lưu') return {{ text: 'BẢO LƯU HỌC VỤ', key: 'LEAVE' }};
      if (s.group === 'Bỏ học / Đình chỉ') return {{ text: 'BỎ HỌC / CHỜ RÚT DS', key: 'DROP' }};
      if (s.group === 'Nguy cơ không qua môn') {{
        if ((s.riskLevelLabel || '').includes('Đỏ') || Number(s.pPass || 0) < 50) {{
          return {{ text: 'NGUY CƠ ĐỎ (P < 50%)', key: 'RED' }};
        }}
        return {{ text: 'NGUY CƠ VÀNG (P 50-65%)', key: 'YELLOW' }};
      }}
      return {{ text: 'AN TOÀN (P >= 65%)', key: 'SAFE' }};
    }}

    function mapStudentToStyledRow(s, idx) {{
      const lv = getCleanLevelAndStyle(s);
      const debt = s.debtSummary || '';
      let reasonFull = s.criteriaReason || '';
      if (debt && !reasonFull.includes(debt) && !debt.includes('0 môn') && !debt.includes('Đủ ĐK')) {{
        reasonFull = `[${{debt}}] ${{reasonFull}}`;
      }}
      return {{
        badgeKey: lv.key,
        cells: [
          idx + 1,
          s.className,
          s.studentCode,
          s.fullName,
          lv.text,
          s.riskSubCategory || '',
          Number(s.pPass || 0),
          Number(s.attViol || 0),
          Number(s.hwViol || 0),
          Number(s.elViol || 0),
          reasonFull,
          s.actionPlan || ''
        ]
      }};
    }}

    function buildClassGroupedRows(stuList, groupByCat) {{
      const out = [];
      let idx = 0;
      if (groupByCat) {{
        const byCat = {{}};
        stuList.forEach(s => {{
          const k = s.riskSubCategory || 'Khác';
          (byCat[k] = byCat[k] || []).push(s);
        }});
        Object.keys(byCat).sort().forEach(cat => {{
          const arr = byCat[cat];
          out.push({{ __isBanner: true, bannerType: 'CAT', text: `▶ NHÓM NGUYÊN NHÂN ${{cat.toUpperCase()}} — ${{arr.length}} SINH VIÊN` }});
          arr.forEach(s => {{
            out.push(mapStudentToStyledRow(s, idx++));
          }});
        }});
      }} else {{
        const byCls = {{}};
        stuList.forEach(s => {{
          (byCls[s.className] = byCls[s.className] || []).push(s);
        }});
        Object.keys(byCls).sort().forEach(cn => {{
          const arr = byCls[cn];
          const meta = R2_DATA.classSummaries.find(c => c.className === cn) || {{}};
          out.push({{
            __isBanner: true,
            bannerType: 'CLASS',
            text: `■ LỚP ${{cn}} (${{meta.campus || ''}} • Ngành ${{meta.major || ''}}) — Sĩ số: ${{meta.total || arr.length}} SV (Đang học: ${{meta.activeTotal || 0}} SV) | Dự báo đỗ: ${{meta.predPassRate || 0}}% | Nguy cơ: ${{meta.riskCount || 0}} • Bảo lưu: ${{meta.leaveCount || 0}} • Bỏ học/ĐC: ${{meta.dropCount || 0}}`
          }});
          arr.forEach(s => {{
            out.push(mapStudentToStyledRow(s, idx++));
          }});
        }});
      }}
      return out;
    }}

    function buildSummarySheetObj(sums) {{
      const sumHeaders = [
        'STT', 'Khóa', 'Cơ Sở', 'Ngành', 'Mã Lớp',
        'Tổng Hồ Sơ', 'Đang Học Thực Tế', 'Đang Học An Toàn',
        'SV Dự Báo Qua Môn', 'Tỷ Lệ Dự Báo Đỗ (%)',
        'Nguy Cơ Trượt', 'Bảo Lưu', 'Bỏ Học / Chờ Rút DS',
        'Tóm Tắt Phân Loại Nguyên Nhân Nguy Cơ Trong Lớp'
      ];
      const sumWidths = [6, 8, 10, 8, 18, 12, 15, 15, 16, 17, 15, 11, 16, 56];
      const sumRows = sums.map((c, i) => ({{
        badgeKey: c.activeTotal === 0 ? 'DROP' : (c.predPassRate >= 80 ? 'SAFE' : (c.predPassRate >= 65 ? 'YELLOW' : 'RED')),
        cells: [
          i + 1, c.cohort, c.campus, c.major, c.className,
          c.total, c.activeTotal, c.safeCount,
          c.predPassCount, c.predPassRate,
          c.riskCount, c.leaveCount, c.dropCount,
          c.riskBreakdown || ''
        ]
      }}));
      return buildExecutiveExcelSheet(
        'BÁO CÁO TỔNG HỢP DỰ BÁO TỶ LỆ QUA MÔN & PHÂN LOẠI SINH VIÊN NGUY CƠ THEO LỚP (KỲ 2026-W49)',
        `Đơn vị: Khối Đào tạo PTIT x Rikkei  |  Cập nhật: ${{R2_DATA.generatedAt}}  |  Tổng số: ${{sums.length}} lớp`,
        sumHeaders,
        sumRows,
        sumWidths,
        {{ navyCols: [4], boldCols: [5, 6, 8, 10], badgeCols: [9], leftCols: [13] }}
      );
    }}

    function exportSingleClassRiskExcel(ev, className) {{
      if (ev) ev.stopPropagation();
      const wb = XLSX.utils.book_new();
      const meta = R2_DATA.classSummaries.find(c => c.className === className) || {{}};
      const clsStudents = R2_DATA.students.filter(s => s.className === className);
      const riskStudents = clsStudents.filter(s => s.group !== 'Đang học an toàn');
      riskStudents.sort((a, b) => (a.riskSubCategory || '').localeCompare(b.riskSubCategory || '') || a.pPass - b.pPass);

      const wsRisk = buildExecutiveExcelSheet(
        `PHIẾU RÀ SOÁT & CAN THIỆP SINH VIÊN NGUY CƠ — LỚP ${{className}} (KHÓA ${{meta.cohort || ''}} • ${{meta.campus || ''}})`,
        `Sĩ số: ${{meta.total || clsStudents.length}} SV (Đang học: ${{meta.activeTotal || 0}} SV)  |  Dự báo qua môn: ${{meta.predPassRate || 0}}%  |  Nguy cơ trượt: ${{meta.riskCount || 0}} SV • Bảo lưu: ${{meta.leaveCount || 0}} SV • Bỏ học/Chờ rút: ${{meta.dropCount || 0}} SV`,
        STU_EXCEL_HEADERS,
        buildClassGroupedRows(riskStudents, true),
        STU_EXCEL_WIDTHS,
        STU_EXCEL_OPTS
      );
      XLSX.utils.book_append_sheet(wb, wsRisk, '01_SV_Nguy_Co_Can_Xu_Ly');

      const wsAll = buildExecutiveExcelSheet(
        `DANH SÁCH TOÀN BỘ SINH VIÊN & DỰ BÁO QUA MÔN — LỚP ${{className}} (${{clsStudents.length}} SV)`,
        `Bao gồm cả nhóm Đang học an toàn và nhóm Nguy cơ / Bảo lưu / Bỏ học của lớp ${{className}}`,
        STU_EXCEL_HEADERS,
        buildClassGroupedRows(clsStudents, true),
        STU_EXCEL_WIDTHS,
        STU_EXCEL_OPTS
      );
      XLSX.utils.book_append_sheet(wb, wsAll, '02_Toan_Bo_SV_Lop');

      XLSX.writeFile(wb, `Phieu_Ra_Soat_SV_Nguy_Co_${{className}}_W49.xlsx`);
    }}

    function exportAtRiskByClassExcel() {{
      const coh = document.getElementById('r2-f-cohort').value;
      const wb = XLSX.utils.book_new();

      // Sheet 1: Tổng hợp theo lớp
      const sums = R2_DATA.classSummaries.filter(c => coh === 'ALL' || c.cohort === coh);
      XLSX.utils.book_append_sheet(wb, buildSummarySheetObj(sums), '00_TONG_HOP_THEO_LOP');

      // Sheet 2: Toàn bộ SV Nguy cơ đang học (gộp theo Banner Lớp)
      const allRiskActive = R2_DATA.students.filter(s => (coh === 'ALL' || s.cohort === coh) && s.group === 'Nguy cơ không qua môn');
      allRiskActive.sort((a, b) => a.className.localeCompare(b.className) || (a.riskSubCategory || '').localeCompare(b.riskSubCategory || '') || a.pPass - b.pPass);
      XLSX.utils.book_append_sheet(
        wb,
        buildExecutiveExcelSheet(
          `DANH SÁCH SINH VIÊN ĐANG HỌC CÓ NGUY CƠ KHÔNG QUA MÔN (${{allRiskActive.length}} SV — KỲ 2026-W49)`,
          'Đã phân nhóm theo từng Lớp và phân loại rõ 5 nguyên nhân học thuật/kỷ luật kèm phương án xử lý cụ thể',
          STU_EXCEL_HEADERS,
          buildClassGroupedRows(allRiskActive, false),
          STU_EXCEL_WIDTHS,
          STU_EXCEL_OPTS
        ),
        '01_TAT_CA_SV_NGUY_CO'
      );

      // Sheet 3: Toàn bộ SV Cần Lưu Ý (Nguy cơ + Bảo lưu + Bỏ học/ĐC)
      const allFlagged = R2_DATA.students.filter(s => (coh === 'ALL' || s.cohort === coh) && s.group !== 'Đang học an toàn');
      allFlagged.sort((a, b) => a.className.localeCompare(b.className) || (a.riskSubCategory || '').localeCompare(b.riskSubCategory || '') || a.pPass - b.pPass);
      XLSX.utils.book_append_sheet(
        wb,
        buildExecutiveExcelSheet(
          `DANH SÁCH TỔNG HỢP SINH VIÊN NGUY CƠ, BẢO LƯU & BỎ HỌC / CHỜ RÚT DS (${{allFlagged.length}} SV)`,
          'Phân tách rõ ràng theo từng Lớp học và từng nhóm nguyên nhân',
          STU_EXCEL_HEADERS,
          buildClassGroupedRows(allFlagged, false),
          STU_EXCEL_WIDTHS,
          STU_EXCEL_OPTS
        ),
        '02_NGUYCO_BAOLUU_BOHOC'
      );

      // Các Sheet tiếp theo: Tách riêng từng lớp đang học thực tế
      sums.filter(c => c.activeTotal > 0).forEach(c => {{
        const clsFlagged = R2_DATA.students.filter(s => s.className === c.className && s.group !== 'Đang học an toàn');
        if (!clsFlagged.length) return;
        clsFlagged.sort((a, b) => (a.riskSubCategory || '').localeCompare(b.riskSubCategory || '') || a.pPass - b.pPass);
        const sheetName = c.className.replace(/[\\\\/?*\\[\\]:]/g, '_').slice(0, 31);
        const wsCls = buildExecutiveExcelSheet(
          `PHIẾU RÀ SOÁT & CAN THIỆP SINH VIÊN NGUY CƠ — LỚP ${{c.className}} (${{clsFlagged.length}}/${{c.total}} SV)`,
          `Khóa ${{c.cohort}} • Cơ sở ${{c.campus}} • Dự báo qua môn: ${{c.predPassRate}}% (${{c.predPassCount}}/${{c.activeTotal}} SV đang học) • Nguy cơ: ${{c.riskCount}} | Bảo lưu: ${{c.leaveCount}} | Bỏ học/ĐC: ${{c.dropCount}}`,
          STU_EXCEL_HEADERS,
          buildClassGroupedRows(clsFlagged, true),
          STU_EXCEL_WIDTHS,
          STU_EXCEL_OPTS
        );
        XLSX.utils.book_append_sheet(wb, wsCls, sheetName);
      }});

      const tag = coh === 'ALL' ? 'KS25_KS26' : coh;
      XLSX.writeFile(wb, `Danh_Sach_Sinh_Vien_Nguy_Co_Theo_Lop_${{tag}}_W49.xlsx`);
    }}

    function exportFilteredStudentsExcel() {{
      const clsSel = document.getElementById('r2-f-class').value;
      const wb = XLSX.utils.book_new();
      const ws = buildExecutiveExcelSheet(
        `DANH SÁCH SINH VIÊN THEO BỘ LỌC HIỆN TẠI — ${{clsSel === 'ALL' ? 'TOÀN BỘ CÁC LỚP' : 'LỚP ' + clsSel}} (${{r2FilteredStudents.length}} SV)`,
        `Kết xuất từ Báo cáo Dự báo Tỷ lệ Qua môn & Cảnh báo Học vụ (Kỳ 2026-W49) • Thời điểm: ${{R2_DATA.generatedAt}}`,
        STU_EXCEL_HEADERS,
        buildClassGroupedRows(r2FilteredStudents, clsSel !== 'ALL'),
        STU_EXCEL_WIDTHS,
        STU_EXCEL_OPTS
      );
      XLSX.utils.book_append_sheet(wb, ws, clsSel === 'ALL' ? 'DS_Sinh_Vien_Loc' : clsSel.slice(0, 31));
      const tag = clsSel === 'ALL' ? 'TatCaLop' : clsSel;
      XLSX.writeFile(wb, `Du_Bao_Va_Canh_Bao_${{tag}}_W49.xlsx`);
    }}

    function exportFullWorkbookExcel() {{
      const wb = XLSX.utils.book_new();
      XLSX.utils.book_append_sheet(wb, buildSummarySheetObj(R2_DATA.classSummaries), '01_DU_BAO_THEO_LOP');
      const groups = [
        ['Nguy cơ không qua môn', '02_NGUY_CO_KHONG_QUA_MON', 'DANH SÁCH SINH VIÊN ĐANG HỌC CÓ NGUY CƠ KHÔNG QUA MÔN'],
        ['Bảo lưu', '03_DS_BAO_LUU', 'DANH SÁCH HỒ SƠ SINH VIÊN BẢO LƯU HỌC VỤ'],
        ['Bỏ học / Đình chỉ', '04_DS_BO_HOC_DINH_CHI', 'DANH SÁCH SINH VIÊN BỎ HỌC / ĐÌNH CHỈ / CHỜ RÚT DANH SÁCH'],
        ['Đang học an toàn', '05_DS_DANG_HOC_AN_TOAN', 'DANH SÁCH SINH VIÊN ĐANG HỌC AN TOÀN (ĐẠT CHUẨN TIẾN ĐỘ)']
      ];
      groups.forEach(([gName, sName, titleTxt]) => {{
        const list = R2_DATA.students.filter(s => s.group === gName);
        XLSX.utils.book_append_sheet(
          wb,
          buildExecutiveExcelSheet(
            `${{titleTxt}} (${{list.length}} SINH VIÊN)`,
            `Phân nhóm theo từng Lớp học • Kỳ 2026-W49 (${{R2_DATA.generatedAt}})`,
            STU_EXCEL_HEADERS,
            buildClassGroupedRows(list, false),
            STU_EXCEL_WIDTHS,
            STU_EXCEL_OPTS
          ),
          sName
        );
      }});
      XLSX.writeFile(wb, 'Bao_Cao_02_Du_Bao_Qua_Mon_KS25_KS26_Toan_Bo_W49.xlsx');
    }}

    populateClassDropdown();
    applyR2StudentFilter();
  </script>
</body>
</html>"""
    out_path.write_text(content, encoding="utf-8")
    return out_path


# ==============================================================================
# HTML BUILDER 3: Monthly KPI & Performance Evaluation + Low Performer Email Button
# ==============================================================================


def write_report2_excel(data: dict[str, Any]) -> Path:
    import sys
    if str(Path(__file__).resolve().parent) not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from export_executive_risk_excel import export_executive_risk_workbook
    return export_executive_risk_workbook(data, ROOT)


