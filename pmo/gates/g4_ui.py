"""GATE 4 — Kiểm định giao diện & tính nhất quán xuất bản (UI & Consistency Gate).

1. Kiểm tra `nhan_dinh.json` (AI commentary) có khớp `dataAt` với `manifest.json` không (WARN nếu lệch).
2. Kiểm tra `worklane_audit_detailed.json` (mọi kỳ) và phần giao diện `worklane_staff_audit.html`
   không chứa bất kỳ nhân sự nào trong `excludedStaff` của `config/worklane_roster.json` (FAIL nếu rò rỉ).
"""
from __future__ import annotations

import json
import re

from pmo.config import CONFIG_DIR, OUTPUT_DIR, ROOT
from pmo.gates.base import Check, FAIL, PASS, WARN
from pmo.warehouse import Snapshot


def run(snap: Snapshot) -> list[Check]:
    checks: list[Check] = []

    # 1. Kiểm tra độ tươi của nhận định AI (dataAt lock)
    manifest = snap.read_json("manifest.json") if snap.exists("manifest.json") else {}
    fetched_at = manifest.get("stages", {}).get("fetch", {}).get("dataAt", "") or manifest.get("fetchedAt", "")
    nhan_dinh_path = OUTPUT_DIR / snap.period / "m4_chan_doan_lop" / "nhan_dinh.json"
    if not nhan_dinh_path.exists():
        checks.append(Check(
            "G4",
            "Nhận định AI (dataAt)",
            WARN,
            f"Chưa có {nhan_dinh_path.relative_to(ROOT)} — cần viết nhận định sau khi chạy pipeline",
        ))
    else:
        try:
            nd = json.loads(nhan_dinh_path.read_text(encoding="utf-8"))
            nd_at = nd.get("dataAt", "")
            if fetched_at and nd_at != fetched_at:
                checks.append(Check(
                    "G4",
                    "Nhận định AI (dataAt)",
                    WARN,
                    f"Lệch dataAt: nhan_dinh.json ({nd_at}) != manifest ({fetched_at}) — cần cập nhật lời bình",
                ))
            else:
                checks.append(Check("G4", "Nhận định AI (dataAt)", PASS, f"Khớp dataAt ({nd_at})"))
        except Exception as e:
            checks.append(Check("G4", "Nhận định AI (dataAt)", WARN, f"Lỗi đọc nhan_dinh.json: {e}"))

    # 2. Kiểm tra không rò rỉ nhân sự đã nghỉ việc trong dữ liệu nhân sự & giao diện Worklane
    roster_cfg_path = CONFIG_DIR / "worklane_roster.json"
    audit_json_path = ROOT / "data" / "processed" / "worklane_audit_detailed.json"
    audit_html_path = ROOT / "output" / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "HTML_Dashboards" / "05_NhanSu_KPI_Worklane_Va_KyLuat_GV_TG.html"
    if not audit_html_path.exists():
        audit_html_path = ROOT / "output" / "dashboards" / "management" / "worklane_staff_audit.html"
    if roster_cfg_path.exists() and audit_html_path.exists():
        try:
            cfg = json.loads(roster_cfg_path.read_text(encoding="utf-8"))
            excluded = {str(n).strip().lower() for n in cfg.get("excludedStaff", []) if str(n).strip()}
            leaked: set[str] = set()

            if audit_json_path.exists():
                audit_data = json.loads(audit_json_path.read_text(encoding="utf-8"))
                periods = audit_data.get("periods", {"default": audit_data})
                for pkey, pval in periods.items():
                    sd = pval.get("staff_details", {})
                    ld = pval.get("leader_details", {})
                    items = (list(sd.values()) if isinstance(sd, dict) else sd) + (
                        list(ld.values()) if isinstance(ld, dict) else ld
                    )
                    for s in items:
                        if isinstance(s, dict):
                            sname = str(s.get("name", "")).strip().lower()
                            if sname in excluded:
                                leaked.add(f"{s.get('name')} (JSON kỳ {pkey})")

            # Kiểm tra markup HTML tĩnh (loại bỏ khối <script> chứa JSON task lịch sử tháng 8)
            html_text = audit_html_path.read_text(encoding="utf-8", errors="ignore")
            html_without_datasets = re.sub(r"<script\b[^>]*>.*?</script>", "", html_text, flags=re.DOTALL | re.IGNORECASE).lower()
            for name in excluded:
                if name in html_without_datasets:
                    leaked.add(f"{name.title()} (HTML UI)")

            if leaked:
                leaked_list = sorted(leaked)
                checks.append(Check(
                    "G4",
                    "Nhân sự đã nghỉ trên UI Worklane",
                    FAIL,
                    f"Phát hiện nhân sự đã loại trừ xuất hiện trên báo cáo: {', '.join(leaked_list)}",
                    leaked_list,
                ))
            else:
                checks.append(Check(
                    "G4",
                    "Nhân sự đã nghỉ trên UI Worklane",
                    PASS,
                    f"0/{len(excluded)} nhân sự nghỉ việc xuất hiện trong danh sách & UI Dashboard",
                ))
        except Exception as e:
            checks.append(Check("G4", "Nhân sự đã nghỉ trên UI Worklane", WARN, f"Không kiểm tra được: {e}"))

    # 3. Kiểm định văn phong nhận định (Chống ngôn từ AI sáo rỗng & đảm bảo tính chặt chẽ)
    FORBIDDEN_PHRASES = [
        "nhìn chung tình hình",
        "nhìn chung",
        "đáng chú ý",
        "cần theo dõi sát sao",
        "tiềm ẩn nhiều rủi ro",
        "tương đối ổn định",
        "có thể thấy rằng",
        "rất tích cực",
        "điểm sáng đáng khen",
    ]
    if nhan_dinh_path.exists():
        try:
            nd_text = nhan_dinh_path.read_text(encoding="utf-8").lower()
            detected_forbidden = [p for p in FORBIDDEN_PHRASES if p in nd_text]
            if detected_forbidden:
                checks.append(Check(
                    "G4",
                    "Chuẩn văn phong điều hành",
                    WARN,
                    f"Nhận định chứa cụm từ AI sáo rỗng/cảm tính: {', '.join(detected_forbidden)}. Cần sửa thành câu lệnh điều hành kèm số liệu và hành động cụ thể.",
                    detected_forbidden,
                ))
            else:
                checks.append(Check(
                    "G4",
                    "Chuẩn văn phong điều hành",
                    PASS,
                    "Văn phong nhận định chuẩn điều hành, không chứa từ ngữ AI cảm tính/sáo rỗng",
                ))
        except Exception as e:
            checks.append(Check("G4", "Chuẩn văn phong điều hành", WARN, f"Không kiểm tra được: {e}"))

    return checks
