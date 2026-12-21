"""Xuất Báo cáo Tuần tự động Hệ Dài Hạn PTIT (.docx + .md) từ dữ liệu chuẩn hóa v2.

Chạy lệnh duy nhất mỗi cuối tuần:
  uv run python -m pmo.exporters.export_ptit_weekly_report
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

from pmo.config import OUTPUT_DIR, ROOT, _load_dotenv
from pmo.exporters.build_ptit_dashboard_v2 import OUT_PAYLOAD, build_ptit_dashboard_v2
from pmo.exporters.render_ptit_weekly_slides import render_ptit_weekly_slides

NAVY = RGBColor(0x1B, 0x36, 0x5D)
CRIMSON = RGBColor(0xC8, 0x10, 0x2E)
DARK = RGBColor(0x0F, 0x17, 0x2A)
MUTED = RGBColor(0x47, 0x55, 0x69)


def _shade(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=80, bottom=80, left=120, right=120) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _add_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths_cm: list[float] | None = None) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        _shade(cell, "1B365D")
        _set_cell_margins(cell)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(h)
        run.bold = True
        run.font.name = "Segoe UI"
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for r_idx, row in enumerate(rows, 1):
        bg = "F8FAFC" if r_idx % 2 == 0 else "FFFFFF"
        for c_idx, val in enumerate(row):
            cell = tbl.rows[r_idx].cells[c_idx]
            _shade(cell, bg)
            _set_cell_margins(cell)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if (c_idx > 0 and any(ch.isdigit() for ch in val) and len(val) <= 18) else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(str(val))
            run.font.name = "Segoe UI"
            run.font.size = Pt(9.5)
            run.font.color.rgb = DARK
            if c_idx == 0:
                run.bold = True
    if col_widths_cm:
        for row in tbl.rows:
            for i, w in enumerate(col_widths_cm):
                row.cells[i].width = Cm(w)


def _pct(a: int, b: int) -> float:
    return round(a * 100.0 / b, 1) if b > 0 else 0.0


def export_ptit_weekly_report() -> tuple[Path, Path]:
    # Đảm bảo payload & dashboard luôn mới nhất trước khi xuất báo cáo tuần
    _, payload_path = build_ptit_dashboard_v2()
    data: dict[str, Any] = json.loads(payload_path.read_text(encoding="utf-8"))
    slide1_path, slide2_path = render_ptit_weekly_slides(data)

    week_code = data["weekCode"]
    gen_at = data["generatedAt"]
    snap_date = data["snapshotDate"]
    students = data["students"]
    classes = data["classes"]
    risk_causes = data["riskCauses"]

    # Aggregate helpers
    def ret_stats(co: str | None, ca: str) -> dict[str, Any]:
        sub = [s for s in students if s["ca"] == ca and (co is None or s["co"] == co)]
        n = len(sub)
        act = sum(1 for s in sub if s["st"] == "ĐANG HỌC")
        bl = sum(1 for s in sub if s["st"] == "BẢO LƯU")
        bh = sum(1 for s in sub if s["st"] in ("BỎ HỌC", "ĐÌNH CHỈ"))
        return {"n": n, "act": act, "bl": bl, "bh": bh, "ret": _pct(act, n), "drop": _pct(bl + bh, n)}

    def ops_stats(ca: str) -> dict[str, Any]:
        sub = [c for c in classes if c["ca"] == ca]
        tot = sum(c["n"] for c in sub)
        if not tot:
            return {"cls": 0, "tot": 0, "cc": 0, "bt": 0, "elig": 0, "pass": 0, "red": 0, "redPct": 0}
        w = lambda k: round(sum(c[k] * c["n"] for c in sub) / tot, 1)
        red = sum(c["r"] for c in sub)
        return {"cls": len(sub), "tot": tot, "cc": w("cc"), "bt": w("bt"), "elig": w("elig"), "pass": w("pass"), "red": red, "redPct": _pct(red, tot)}

    hn_all, hcm_all = ret_stats(None, "HN"), ret_stats(None, "HCM")
    hn_ops, hcm_ops = ops_stats("HN"), ops_stats("HCM")
    hot_classes = sorted(classes, key=lambda c: c["pass"])[:6]

    # Risk causes summary
    def cause_pct(ca: str, key: str) -> str:
        sub = [x for x in risk_causes if x["ca"] == ca]
        cnt = sum(1 for x in sub if x["cause"] == key)
        return f"{cnt} SV ({_pct(cnt, len(sub))}%)"

    # === 1. BUILD WORD DOCUMENT (.docx) ===
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Cm(1.8)
        sec.bottom_margin = Cm(1.8)
        sec.left_margin = Cm(1.8)
        sec.right_margin = Cm(1.8)

    normal = doc.styles["Normal"]
    normal.font.name = "Segoe UI"
    normal.font.size = Pt(10)
    normal.font.color.rgb = DARK

    # Title block
    p_kicker = doc.add_paragraph()
    r_k = p_kicker.add_run("RIKKEI EDUCATION · PHÒNG QUẢN LÝ ĐÀO TẠO")
    r_k.bold = True; r_k.font.size = Pt(9.5); r_k.font.color.rgb = CRIMSON

    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(4)
    r_t = p_title.add_run(f"BÁO CÁO TUẦN HỆ DÀI HẠN PTIT ({week_code})")
    r_t.bold = True; r_t.font.size = Pt(16); r_t.font.color.rgb = NAVY

    p_meta = doc.add_paragraph()
    p_meta.paragraph_format.space_after = Pt(10)
    r_m = p_meta.add_run(f"Xuất tự động lúc: {gen_at} · Dữ liệu LMS chụp ngày: {snap_date} · Phạm vi: KS23, KS24, KS25, KS26 (Hà Nội & TP.HCM)")
    r_m.italic = True; r_m.font.size = Pt(9.5); r_m.font.color.rgb = MUTED

    def add_h2(text: str) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(5)
        r = p.add_run(text)
        r.bold = True; r.font.size = Pt(12); r.font.color.rgb = NAVY

    # Section 1: Executive Summary + Visual Slides
    add_h2("1. Tóm tắt điều hành tuần & Biểu đồ trực quan (Hà Nội vs TP.HCM)")
    for sp in (slide1_path, slide2_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_after = Pt(6)
        p_img.add_run().add_picture(str(sp), width=Cm(17.2))

    _add_table(
        doc,
        ["Chỉ số trọng yếu", "Hà Nội", "TP.HCM", "Đánh giá chênh lệch"],
        [
            ["Tổng sĩ số đang học / Tổng hồ sơ", f"{hn_all['act']}/{hn_all['n']} ({hn_all['ret']}%)", f"{hcm_all['act']}/{hcm_all['n']} ({hcm_all['ret']}%)", f"HCM hao hụt cao hơn (+{round(hcm_all['drop']-hn_all['drop'],1)} điểm %)"],
            ["Lớp hiện hành (KS25–KS26)", f"{hn_ops['cls']} lớp · {hn_ops['tot']} SV", f"{hcm_ops['cls']} lớp · {hcm_ops['tot']} SV", "Đang theo dõi thực thời trên LMS"],
            ["Tỷ lệ đủ ĐK dự thi môn hiện tại", f"{hn_ops['elig']}%", f"{hcm_ops['elig']}%", f"HCM thấp hơn ({round(hcm_ops['elig']-hn_ops['elig'],1)} điểm %)"],
            ["Dự báo qua môn v3.1 (MAE 4.08%)", f"{hn_ops['pass']}%", f"{hcm_ops['pass']}%", "Mặt bằng chung 2 cơ sở ngang nhau"],
            ["SV Nguy cơ rất cao (Mức Đỏ)", f"{hn_ops['red']} SV ({hn_ops['redPct']}%)", f"{hcm_ops['red']} SV ({hcm_ops['redPct']}%)", f"Tỷ lệ Mức Đỏ tại HCM cao hơn (+{round(hcm_ops['redPct']-hn_ops['redPct'],1)} điểm %)"],
        ],
        [5.6, 3.6, 3.6, 4.6],
    )

    # Section 2: Retention by Cohort
    add_h2("2. Sức khỏe sĩ số & Giữ chân theo từng Khóa (KS23 – KS26)")
    ret_rows = []
    for co in ("KS23", "KS24", "KS25", "KS26"):
        rh, rc = ret_stats(co, "HN"), ret_stats(co, "HCM")
        ret_rows.append([
            co,
            f"{rh['act']}/{rh['n']} ({rh['ret']}%)",
            f"BL: {rh['bl']} · BH/ĐC: {rh['bh']}",
            f"{rc['act']}/{rc['n']} ({rc['ret']}%)",
            f"BL: {rc['bl']} · BH/ĐC: {rc['bh']}",
        ])
    _add_table(
        doc,
        ["Khóa", "Hà Nội (Đang học)", "Hao hụt HN", "TP.HCM (Đang học)", "Hao hụt HCM"],
        ret_rows,
        [2.0, 4.0, 3.7, 4.0, 3.7],
    )

    # Section 3: Hot classes needing immediate action
    add_h2("3. Top 6 lớp có dự báo qua môn thấp nhất cần đôn đốc ngay")
    _add_table(
        doc,
        ["Lớp học", "Cơ sở", "Môn", "Sĩ số", "Vắng CC", "Đủ ĐK thi", "Dự báo pass"],
        [
            [c["cls"], c["ca"], c["course"], str(c["n"]), f"{c['cc']}%", f"{c['elig']}%", f"{c['pass']}%"]
            for c in hot_classes
        ],
        [4.2, 1.8, 2.4, 1.6, 2.2, 2.4, 2.8],
    )

    # Section 4: Risk Root Causes Comparison
    add_h2("4. Phân loại nguyên nhân gốc nhóm sinh viên nguy cơ (HN vs TP.HCM)")
    _add_table(
        doc,
        ["Nhóm nguyên nhân gốc", "Hà Nội", "TP.HCM", "Gợi ý can thiệp"],
        [
            ["Thiếu BTVN / Trễ EL / R-point", cause_pct("HN", "BT_EL"), cause_pct("HCM", "BT_EL"), "Nhóm cứu nhanh nhất trước thi (đôn đốc 5 ngày)"],
            ["Đủ ĐK thi nhưng cần kèm sát (Vàng)", cause_pct("HN", "AMBER"), cause_pct("HCM", "AMBER"), "Cảnh báo sớm, kèm sát tránh tụt xuống Mức Đỏ"],
            ["Vắng chuyên cần (>20%)", cause_pct("HN", "CC"), cause_pct("HCM", "CC"), "CVHT gọi điện kiểm tra nguyên nhân & xét bảo lãnh"],
            ["Bỏ học thực tế / Bảo lưu", cause_pct("HN", "INACTIVE"), cause_pct("HCM", "INACTIVE"), "Chốt dứt điểm trạng thái học vụ giữa Excel & LMS"],
            ["Vi phạm kép (CC + BTVN)", cause_pct("HN", "DUAL"), cause_pct("HCM", "DUAL"), "Phối hợp phụ huynh & lập lộ trình học lại"],
        ],
        [5.2, 3.2, 3.2, 5.8],
    )

    # Section 5: Weekly Action Plan
    add_h2("5. Đầu việc ưu tiên triển khai tuần tới")
    actions = [
        ("Làm sạch dữ liệu học vụ (Học vụ + Admin LMS): ", "Gỡ dứt điểm 43 SV đã Bảo lưu/Bỏ học/Đình chỉ (nhóm 1A) khỏi 20 lớp LMS hiện hành, mở lại 8 SV đã quay lại học (nhóm 2) và khử trùng MSSV cho nhóm Học lại khóa sau."),
        ("Cơ sở TP.HCM (CVHT & QLĐT HCM): ", "Tập trung cứu điểm 2 lớp nóng KS25-CNTT7 (DB 67.9%) và KS25-CNTT6 (DB 67.6%); xử lý sạch 14 đơn phép tồn; nhắc BTVN lúc 19h–20h và siết điểm danh ca 07:00."),
        ("Chuyên môn KS25-CNTT (Leader chuyên môn HN & HCM): ", "Tổ chức phụ đạo tăng cường mảng Backend (Python & FastAPI — điểm gãy năng lực của KS25 HCM: 55.6% → 44.3%) và rà soát 64.6% SV KS25-CNTT HN đang nợ từ 3 môn trở lên."),
        ("Cơ sở vật chất & LMS (IT + Vận hành HCM): ", "Xử lý phản ánh lặp lại nhiều lần tại KS26-CNTT2 (thiếu ổ điện phòng 2E34, WiFi yếu khi thi), lắp rèm cửa & sửa TV phòng E35 (QTKD1), và kiểm tra lỗi ghi nhận hoàn thành E-learning trên LMS."),
    ]
    for head, body in actions:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(4)
        r1 = p.add_run(head); r1.bold = True; r1.font.color.rgb = NAVY
        p.add_run(body)

    out_docx = OUTPUT_DIR / "01_rikkei_bi" / f"Bao_Cao_Tuan_He_Dai_Han_PTIT_{week_code}.docx"
    doc.save(out_docx)

    # === 2. BUILD MARKDOWN DIGEST (.md) FOR LARK / EMAIL ===
    md_lines = [
        f"# BÁO CÁO TUẦN HỆ DÀI HẠN PTIT ({week_code})",
        f"*Xuất tự động lúc {gen_at} · Dữ liệu LMS {snap_date}*",
        "",
        "## 1. Chỉ số nhanh Hà Nội vs TP.HCM",
        f"- **Giữ chân (Đang học):** HN `{hn_all['act']}/{hn_all['n']} ({hn_all['ret']}%)` · HCM `{hcm_all['act']}/{hcm_all['n']} ({hcm_all['ret']}%)`",
        f"- **Đủ ĐK dự thi (20 lớp KS25–KS26):** HN `{hn_ops['elig']}%` · HCM `{hcm_ops['elig']}%`",
        f"- **Dự báo qua môn v3.1:** HN `{hn_ops['pass']}%` · HCM `{hcm_ops['pass']}%`",
        f"- **SV Nguy cơ rất cao (Mức Đỏ):** HN `{hn_ops['red']} SV ({hn_ops['redPct']}%)` · HCM `{hcm_ops['red']} SV ({hcm_ops['redPct']}%)`",
        "",
        "## 2. Top 6 lớp cần đôn đốc ngay",
    ]
    for c in hot_classes:
        md_lines.append(f"- **{c['cls']}** ({c['ca']} · {c['course']}): Đủ ĐK `{c['elig']}%` · Dự báo pass **`{c['pass']}%`** (Vắng CC `{c['cc']}%`)")
    md_lines += [
        "",
        "## 3. Ưu tiên xử lý tuần tới",
        "1. Gỡ 43 SV đã Bảo lưu/Bỏ học/Đình chỉ khỏi 20 lớp LMS hiện hành để chuẩn hóa mẫu số BI.",
        "2. Kéo chỉ số 2 lớp nóng HCM (`KS25-CNTT7` & `KS25-CNTT6`) và duyệt dứt điểm 14 đơn phép tồn.",
        "3. Phụ đạo Backend (`Python/FastAPI`) cho KS25 HCM & xử lý nợ môn dày ở KS25-CNTT HN.",
    ]
    out_md = OUTPUT_DIR / "01_rikkei_bi" / f"Bao_Cao_Tuan_He_Dai_Han_PTIT_{week_code}.md"
    out_md.write_text("\n".join(md_lines), encoding="utf-8")

    return out_docx, out_md, (slide1_path, slide2_path), data


def _get_lark_tenant_token(app_id: str, app_secret: str) -> str:
    req = urllib.request.Request(
        "https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal",
        data=json.dumps({"app_id": app_id, "app_secret": app_secret}).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        res = json.loads(r.read().decode("utf-8"))
    if res.get("code") != 0 or not res.get("tenant_access_token"):
        raise RuntimeError(f"Lark token error: {res}")
    return res["tenant_access_token"]


def _upload_lark_image(tenant_token: str, image_path: Path) -> str:
    boundary = f"----LarkBoundary{uuid.uuid4().hex}"
    img_bytes = image_path.read_bytes()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image_type"\r\n\r\nmessage\r\n'
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{image_path.name}"\r\n'
        f"Content-Type: image/png\r\n\r\n"
    ).encode("utf-8") + img_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        "https://open.larksuite.com/open-apis/im/v1/images",
        data=body,
        headers={
            "Authorization": f"Bearer {tenant_token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        res = json.loads(r.read().decode("utf-8"))
    img_key = (res.get("data") or {}).get("image_key")
    if res.get("code") != 0 or not img_key:
        raise RuntimeError(f"Lark upload image failed: {res}")
    return img_key


def send_lark_weekly_card(data: dict[str, Any], slide_paths: tuple[Path, Path], mode: str = "auto") -> dict[str, Any]:
    """Gửi Báo cáo Tuần Hệ PTIT vào nhóm Lark AI Report.

    - mode='auto' / 'image': Nếu có LARK_APP_ID & LARK_APP_SECRET -> upload 2 ảnh Slide PNG & gửi Thẻ kèm ảnh trực tiếp (Cách 1).
    - Nếu chưa có App ID/Secret (hoặc mode='columns'): Gửi Thẻ Executive Column-Set gọn sạch + nút mở 2 Slide HD & Dashboard (Cách 2).
    """
    _load_dotenv()
    webhook = os.environ.get("LARK_WEBHOOK_URL", "").strip()
    if not webhook:
        raise RuntimeError("Thiếu LARK_WEBHOOK_URL trong file .env")

    week_code = data["weekCode"]
    gen_at = data["generatedAt"]
    snap_date = data["snapshotDate"]
    app_id = os.environ.get("LARK_APP_ID", "").strip()
    app_secret = os.environ.get("LARK_APP_SECRET", "").strip()

    use_images = (mode in ("auto", "image")) and bool(app_id and app_secret)

    if use_images:
        tenant_token = _get_lark_tenant_token(app_id, app_secret)
        img_key_1 = _upload_lark_image(tenant_token, slide_paths[0])
        img_key_2 = _upload_lark_image(tenant_token, slide_paths[1])
        card = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "template": "blue",
                    "title": {"tag": "plain_text", "content": f"📊 BÁO CÁO TUẦN HỆ DÀI HẠN PTIT ({week_code})"},
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": f"**Cập nhật:** {gen_at}  ·  **Dữ liệu LMS:** {snap_date}  ·  *Bấm vào ảnh để phóng to rõ nét*",
                        },
                    },
                    {
                        "tag": "img",
                        "img_key": img_key_1,
                        "alt": {"tag": "plain_text", "content": "Slide 1: Toàn cảnh Sức khỏe Hệ PTIT (HN vs TP.HCM)"},
                        "mode": "fit_horizontal",
                    },
                    {
                        "tag": "img",
                        "img_key": img_key_2,
                        "alt": {"tag": "plain_text", "content": "Slide 2: Top lớp báo động & Điểm gãy năng lực KS25"},
                        "mode": "fit_horizontal",
                    },
                    {"tag": "hr"},
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": (
                                "**3 ĐẦU VIỆC TRỌNG TÂM CẦN CHỈ ĐẠO TUẦN TỚI**\n"
                                "1. **Làm sạch học vụ:** Gỡ `43 SV` đã Bảo lưu/Bỏ học/Đình chỉ khỏi 20 lớp LMS hiện hành để chuẩn hóa chỉ số.\n"
                                "2. **Cơ sở TP.HCM:** Kéo chỉ số 2 lớp nóng `KS25-CNTT7` & `KS25-CNTT6`, duyệt sạch `14` đơn phép tồn & xử lý WiFi/ổ điện phòng `2E34`.\n"
                                "3. **Chuyên môn KS25-CNTT:** Phụ đạo gấp mảng Backend (`Python/FastAPI`) cho TP.HCM & rà nhóm nợ ≥3 môn tại Hà Nội (`64.6%`)."
                            ),
                        },
                    },
                    {
                        "tag": "action",
                        "actions": [
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "🌐 Mở Dashboard PTIT tương tác"},
                                "type": "primary",
                                "url": "https://yukimarin.github.io/AI-Agent-Phantich/bi/01_He_Dai_Han_PTIT.html",
                            },
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "📥 Tải Báo cáo Tuần (.docx)"},
                                "type": "default",
                                "url": f"https://yukimarin.github.io/AI-Agent-Phantich/bi/Bao_Cao_Tuan_He_Dai_Han_PTIT_{week_code}.docx",
                            },
                        ],
                    },
                ],
            },
        }
    else:
        # CÁCH MẶC ĐỊNH (Card JSON 2.0 — Biểu đồ tương tác VChart hiện TRỰC TIẾP trong tin nhắn, KHÔNG cần bấm mở link, KHÔNG cần Lark App!)
        students = data["students"]
        classes = data["classes"]
        ks25c = data["curves"]["KS25"]

        def ret_s(ca: str | None) -> tuple[int, int, float]:
            sub = [s for s in students if (ca is None or s["ca"] == ca)]
            act = sum(1 for s in sub if s["st"] == "ĐANG HỌC")
            return act, len(sub), _pct(act, len(sub))

        def ops_s(ca: str | None, ma: str | None = None) -> dict[str, Any]:
            sub = [c for c in classes if (ca is None or c["ca"] == ca) and (ma is None or c["ma"] == ma)]
            tot = sum(c["n"] for c in sub)
            if not tot:
                return {"cls": 0, "tot": 0, "cc": 0.0, "bt": 0.0, "elig": 0.0, "pass": 0.0, "red": 0, "redPct": 0.0}
            w = lambda k: round(sum(c[k] * c["n"] for c in sub) / tot, 1)
            red = sum(c["r"] for c in sub)
            return {"cls": len(sub), "tot": tot, "cc": w("cc"), "bt": w("bt"), "elig": w("elig"), "pass": w("pass"), "red": red, "redPct": _pct(red, tot)}

        all_act, all_n, all_ret = ret_s(None)
        _, _, hn_ret = ret_s("HN")
        _, _, hcm_ret = ret_s("HCM")
        o_all, o_hn, o_hcm = ops_s(None), ops_s("HN"), ops_s("HCM")
        o_cntt, o_qtkd = ops_s(None, "CNTT"), ops_s(None, "QTKD")

        bar_vals = [
            {"metric": "Vắng CC", "campus": "Hà Nội", "val": o_hn["cc"]},
            {"metric": "Vắng CC", "campus": "TP.HCM", "val": o_hcm["cc"]},
            {"metric": "Thiếu BTVN", "campus": "Hà Nội", "val": o_hn["bt"]},
            {"metric": "Thiếu BTVN", "campus": "TP.HCM", "val": o_hcm["bt"]},
            {"metric": "Đủ ĐK thi", "campus": "Hà Nội", "val": o_hn["elig"]},
            {"metric": "Đủ ĐK thi", "campus": "TP.HCM", "val": o_hcm["elig"]},
            {"metric": "Dự báo pass", "campus": "Hà Nội", "val": o_hn["pass"]},
            {"metric": "Dự báo pass", "campus": "TP.HCM", "val": o_hcm["pass"]},
        ]
        short_subs = ["NM CNTT", "Lập trình C", "HTML/CSS", "JavaScript", "CSDL", "Python", "FastAPI"]
        line_vals = []
        for idx_s, s_lbl in enumerate(short_subs):
            line_vals.append({"sub": s_lbl, "campus": "Hà Nội", "val": ks25c["hn"][idx_s]})
            line_vals.append({"sub": s_lbl, "campus": "TP.HCM", "val": ks25c["hcm"][idx_s]})

        def kpi_col(title: str, big: str, sub: str) -> dict[str, Any]:
            return {
                "tag": "column",
                "width": "weighted",
                "weight": 1,
                "vertical_align": "top",
                "elements": [
                    {
                        "tag": "markdown",
                        "content": f"<font color='grey'>{title}</font>\n**{big}**\n<font color='grey'>{sub}</font>",
                    }
                ],
            }

        card = {
            "msg_type": "interactive",
            "card": {
                "schema": "2.0",
                "config": {"wide_screen_mode": True},
                "header": {
                    "template": "blue",
                    "title": {"tag": "plain_text", "content": f"📊 BÁO CÁO TUẦN HỆ DÀI HẠN PTIT ({week_code})"},
                    "subtitle": {"tag": "plain_text", "content": f"Cập nhật: {gen_at} · Chốt LMS: {snap_date} · So sánh Hà Nội vs TP.HCM"},
                },
                "body": {
                    "elements": [
                        {
                            "tag": "column_set",
                            "flex_mode": "bisect",
                            "background_style": "grey",
                            "horizontal_spacing": "default",
                            "columns": [
                                kpi_col("GIỮ CHÂN TOÀN HỆ", f"{all_ret}%", f"HN {hn_ret}% | HCM {hcm_ret}%"),
                                kpi_col("ĐỦ ĐK DỰ THI", f"{o_all['elig']}%", f"HN {o_hn['elig']}% | HCM {o_hcm['elig']}%"),
                                kpi_col("DỰ BÁO QUA MÔN", f"{o_all['pass']}%", f"CNTT {o_cntt['pass']}% | QTKD {o_qtkd['pass']}%"),
                                kpi_col("NGUY CƠ CAO (ĐỎ)", f"{o_all['redPct']}%", f"{o_all['red']} SV (HN {o_hn['red']} · HCM {o_hcm['red']})"),
                            ],
                        },
                        {
                            "tag": "chart",
                            "aspect_ratio": "16:9",
                            "chart_spec": {
                                "type": "bar",
                                "title": {"text": "1. Chỉ số môn hiện tại: Hà Nội vs TP.HCM (%)"},
                                "data": {"values": bar_vals},
                                "xField": ["metric", "campus"],
                                "yField": "val",
                                "seriesField": "campus",
                                "color": ["#1B365D", "#C8102E"],
                                "legends": {"visible": True, "orient": "top"},
                                "label": {"visible": True},
                            },
                        },
                        {
                            "tag": "chart",
                            "aspect_ratio": "16:9",
                            "chart_spec": {
                                "type": "line",
                                "title": {"text": "2. Đường cong qua môn KS25-CNTT (Kỳ I → Kỳ II: Điểm gãy Backend HCM)"},
                                "data": {"values": line_vals},
                                "xField": "sub",
                                "yField": "val",
                                "seriesField": "campus",
                                "color": ["#1B365D", "#C8102E"],
                                "legends": {"visible": True, "orient": "top"},
                                "label": {"visible": True},
                            },
                        },
                        {
                            "tag": "markdown",
                            "content": (
                                "**3 ĐẦU VIỆC TRỌNG TÂM TUẦN TỚI**\n"
                                "1. **Làm sạch học vụ:** Gỡ `43 SV` đã Bảo lưu/Bỏ học/Đình chỉ khỏi 20 lớp LMS hiện hành.\n"
                                "2. **Cơ sở TP.HCM:** Kéo 2 lớp nóng `KS25-CNTT7` (`67.9%`) & `CNTT6` (`67.6%`), duyệt sạch `14` đơn phép tồn & sửa WiFi/ổ điện `2E34`.\n"
                                "3. **Chuyên môn KS25:** Phụ đạo gấp Backend (`Python/FastAPI`) cho HCM & rà nhóm nợ ≥3 môn tại HN (`64.6%`).\n\n"
                                f"🔗 [Mở Dashboard PTIT tương tác](https://yukimarin.github.io/AI-Agent-Phantich/bi/01_He_Dai_Han_PTIT.html)  ·  [Tải bản Word (.docx)](https://yukimarin.github.io/AI-Agent-Phantich/bi/Bao_Cao_Tuan_He_Dai_Han_PTIT_{week_code}.docx)"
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
        res = json.loads(resp.read().decode("utf-8"))
        res["_mode"] = "image_card" if use_images else "column_set_card"
        return res


if __name__ == "__main__":
    docx_p, md_p, slide_paths, payload_data = export_ptit_weekly_report()
    print(f"OK SLIDE 1: {slide_paths[0]} ({slide_paths[0].stat().st_size:,} bytes)")
    print(f"OK SLIDE 2: {slide_paths[1]} ({slide_paths[1].stat().st_size:,} bytes)")
    print(f"OK DOCX:    {docx_p} ({docx_p.stat().st_size:,} bytes)")
    print(f"OK MD:      {md_p} ({md_p.stat().st_size:,} bytes)")
    if "--send-lark" in sys.argv:
        res = send_lark_weekly_card(payload_data, slide_paths)
        print("OK LARK:", json.dumps(res, ensure_ascii=False))
