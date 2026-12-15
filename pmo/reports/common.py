# -*- coding: utf-8 -*-
"""Build 4 unified HTML reports for AI Application in Training Management (QLĐT).

Outputs (in output/01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/):
1. 10_Bao_Cao_Chi_So_Hoc_Tap_Va_Dieu_Kien_Thi.html
2. 11_Bao_Cao_Du_Bao_Ty_Le_Qua_Mon_KS25_KS26.html
3. 12_Quan_Ly_Hieu_Suat_Va_Danh_Gia_KPI_Thang.html
4. 13_Bao_Cao_Cham_Cong_Mentor_He_Ngan_Han.html
"""
from __future__ import annotations

import glob
import html
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

ROOT = Path(__file__).resolve().parent.parent.parent
OUT_DIR = ROOT / "output" / "01_Bao_Cao_Su_Dung_Thuong_Xuyen" / "HTML_Dashboards"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Verified Worklane email directory (from Worklane MCP list_department_members: DT & IT)
WORKLANE_EMAILS: dict[str, str] = {
    "bùi thanh hải": "haibt@rikkeiacademy.com",
    "giáp thị minh hằng": "hanggtm@rikkeieducation.com",
    "hoàng phương thảo": "thaohp@rikkeiedu.io.vn",
    "hoàng thị hậu": "hauht@rikkeieducation.com",
    "hoàng thị kim oanh": "oanhhtk@rikkeieducation.top",
    "huỳnh thị kim khánh": "khanhhtk@rikkeieducation.com",
    "hồ xuân hùng": "hunghx@rikkei.edu.vn",
    "lâm tùng dương": "duonglt@rikkeieducation.com",
    "lê hà thanh sang": "sanglht@rikkeiacademy.com",
    "lê nhựt mi": "miln@rikkeiedu.org",
    "lê thành ngọc": "ngoclt@rikkei.edu.vn",
    "lê thị bảo yến": "yenltb@rikkeiedu.org",
    "lò thị ngọc anh": "anhltn1@rikkeiacademy.net",
    "lưu hoàng xuân nguyên": "nguyenlxh@rikkeieducation.com",
    "lương quốc tuấn": "tuanlq@rikkeiacademy.com",
    "lại trung lâm": "laitrunglamjr@gmail.com",
    "mai xuân chinh": "chinhmai124@gmail.com",
    "nguyễn bá minh đạo": "daonbm@rikkeiacademy.net",
    "nguyễn công hưởng": "huongnc@rikkeiacademy.com",
    "nguyễn duy quang": "quangnd@rikkei.edu.vn",
    "nguyễn hồng nhung": "nhungnh@rikkeiacademy.net",
    "nguyễn ngọc sơn": "sonnn@rikkeiacademy.com",
    "nguyễn ngọc vân khanh": "khanhnnv@rikkeieducation.top",
    "nguyễn quảng an": "annq@rikkeiacademy.com",
    "nguyễn thu uyên": "uyennt@rikkeieducation.com",
    "nguyễn thị như quỳnh": "quynhntn@rikkeiacademy.net",
    "nguyễn xuân bách": "bachnx@rikkeiacademy.com",
    "nguyễn đức minh": "minhnd@rikkeiacademy.vn",
    "ngọ văn quý": "quynv@rikkeiacademy.com",
    "phan ngọc tài": "taipn@rikkeiedu.io.vn",
    "phạm ngọc kiên": "kienpn@rikkeiedu.io.vn",
    "phạm tuấn bình": "binhpt@rikkeiacademy.com",
    "phạm viết hùng": "22.phamviethung.12a12@gmail.com",
    "triệu thị thanh tâm": "tamttt@rikkeiedu.io.vn",
    "trần minh cường": "cuongtm@rikkei.edu.vn",
    "trần quốc tuấn": "tuantq@rikkeiacademy.com",
    "trần thị mỹ phước": "phuocttm@rikkeieducation.id.vn",
    "trịnh quốc hai": "haitq@rikkeiacademy.com",
    "tạ quang tùng": "taquangtung2003@gmail.com",
    "võ thị ngọc giàu": "giauvtn@rikkeiedu.org",
    "đặng minh luân": "luandm@rikkeiedu.io.vn",
    "đặng quỳnh trang": "trangdq@rikkeieducation.com",
    "đỗ hà khanh": "dohakhanh81204@gmail.com",
    "đỗ thị thu hoài": "hoaidtt@rikkei.edu.vn",
    "nguyễn hữu minh dương": "duongnhm@rikkeiacademy.com",
    "nguyễn văn luận": "luannv@rikkeiacademy.com",
    "trần văn cao": "caotv@rikkeiacademy.com",
}


def load_excluded_staff() -> set[str]:
    roster_path = ROOT / "config" / "worklane_roster.json"
    cfg = json.loads(roster_path.read_text(encoding="utf-8"))
    excl = {str(n).strip().lower() for n in cfg.get("excludedStaff", []) if str(n).strip()}
    excl.add("bùi thị xuân mai")
    return excl


EXCLUDED_STAFF = load_excluded_staff()


def safe_staff_name(name: str | None, fallback: str = "Ban Đào tạo") -> str:
    raw = str(name or "").strip()
    if not raw:
        return fallback
    low = raw.lower()
    for ex in EXCLUDED_STAFF:
        if ex in low:
            return fallback
    return raw


def to_pct_val(val: Any) -> float | None:
    if val is None or val == "":
        return None
    if isinstance(val, str):
        s = val.strip().replace("%", "").replace(",", ".")
        if not s:
            return None
        try:
            num = float(s)
        except ValueError:
            return None
    else:
        try:
            num = float(val)
        except (TypeError, ValueError):
            return None
    if 0 < num <= 1.0:
        # Handle fraction cells like 0.2391 -> 23.91, keep 1.0 as 100 or 1%? Check PTIT_Chiso decimal style
        if num < 1.0:
            return round(num * 100.0, 2)
    return round(num, 2)


def norm_k25_class(c: str | None) -> str:
    s = str(c or "").strip()
    if not s:
        return "Chưa xếp lớp"
    # Normalize HN-K25-CNTT1 -> HN-KS25-CNTT1 (and keep QTKD as HN-K25-QTKDx)
    s = re.sub(r"\(.*?\)", "", s).strip()
    s = s.replace("-K25-CNTT", "-KS25-CNTT")
    return s


def norm_k24_class(c: str | None) -> str:
    s = re.sub(r"\(.*?\)", "", str(c or "")).strip()
    return s.replace("-K24-CNTT", "-KS24-CNTT")


def json_for_script(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False)
    # Escape closing script tag safely
    return raw.replace("</", "<\\/")


# ==============================================================================
# REPORT 1 DATA: Current Active Classes Academic Metrics + Exam Eligibility + History
# ==============================================================================


def render_shell_head(title: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)} — Rikkei Education QLĐT</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/xlsx-js-style@1.2.0/dist/xlsx.bundle.js"></script>
  <script>
    tailwind.config = {{
      theme: {{
        extend: {{
          fontFamily: {{
            sans: ['Plus Jakarta Sans', 'sans-serif'],
            mono: ['JetBrains Mono', 'monospace'],
          }}
        }}
      }}
    }};

    // Global Executive Excel Form Builder (xlsx-js-style)
    function buildExecutiveExcelSheet(title, subtitle, headers, rows, widths, opts) {{
      opts = opts || {{}};
      const ncols = headers.length;
      const thinBorder = {{
        top: {{ style: 'thin', color: {{ rgb: 'CBD5E1' }} }},
        bottom: {{ style: 'thin', color: {{ rgb: 'CBD5E1' }} }},
        left: {{ style: 'thin', color: {{ rgb: 'CBD5E1' }} }},
        right: {{ style: 'thin', color: {{ rgb: 'CBD5E1' }} }}
      }};
      const thBorder = {{
        top: {{ style: 'medium', color: {{ rgb: '1E3A8A' }} }},
        bottom: {{ style: 'medium', color: {{ rgb: '1E3A8A' }} }},
        left: {{ style: 'thin', color: {{ rgb: 'CBD5E1' }} }},
        right: {{ style: 'thin', color: {{ rgb: 'CBD5E1' }} }}
      }};
      const badgePalette = {{
        RED:    {{ fill: 'FEE2E2', font: '991B1B' }},
        YELLOW: {{ fill: 'FEF3C7', font: '92400E' }},
        DROP:   {{ fill: 'FFEDD5', font: '9A3412' }},
        LEAVE:  {{ fill: 'F3E8FF', font: '6B21A8' }},
        SAFE:   {{ fill: 'DCFCE7', font: '166534' }},
        TOTAL:  {{ fill: 'FEF9C3', font: '0F172A' }}
      }};

      const aoa = [];
      const rowHeights = [];
      const merges = [
        {{ s: {{ r: 0, c: 0 }}, e: {{ r: 0, c: ncols - 1 }} }},
        {{ s: {{ r: 1, c: 0 }}, e: {{ r: 1, c: ncols - 1 }} }}
      ];

      // Row 0: Title Banner
      const r0 = new Array(ncols).fill('');
      r0[0] = title;
      aoa.push(r0);
      rowHeights.push({{ hpt: 34 }});

      // Row 1: Subtitle Banner
      const r1 = new Array(ncols).fill('');
      r1[0] = subtitle;
      aoa.push(r1);
      rowHeights.push({{ hpt: 22 }});

      // Row 2: Spacer
      aoa.push(new Array(ncols).fill(''));
      rowHeights.push({{ hpt: 8 }});

      // Row 3: Table Headers
      aoa.push(headers);
      rowHeights.push({{ hpt: 30 }});

      const bannerRowIndices = {{}};
      const rowBadgeMeta = {{}};

      rows.forEach((item) => {{
        const curR = aoa.length;
        if (item && item.__isBanner) {{
          const br = new Array(ncols).fill('');
          br[0] = item.text || '';
          aoa.push(br);
          merges.push({{ s: {{ r: curR, c: 0 }}, e: {{ r: curR, c: ncols - 1 }} }});
          bannerRowIndices[curR] = item.bannerType || 'CLASS';
          rowHeights.push({{ hpt: 26 }});
        }} else {{
          const arr = Array.isArray(item) ? item : (item.cells || []);
          aoa.push(arr);
          if (item && item.badgeKey) rowBadgeMeta[curR] = item.badgeKey;
          // Estimate height from wrapped columns
          let maxLines = 1;
          arr.forEach((val, ci) => {{
            const s = String(val ?? '');
            const w = Math.max(12, (widths[ci] || 15) - 3);
            const lines = Math.ceil(s.length / w);
            if (lines > maxLines) maxLines = lines;
          }});
          rowHeights.push({{ hpt: Math.max(26, Math.min(72, maxLines * 15 + 10)) }});
        }}
      }});

      const ws = XLSX.utils.aoa_to_sheet(aoa);
      ws['!merges'] = merges;
      ws['!cols'] = widths.map(w => ({{ wch: w }}));
      ws['!rows'] = rowHeights;

      const totalRows = aoa.length;
      let dataIdx = 0;
      for (let r = 0; r < totalRows; r++) {{
        for (let c = 0; c < ncols; c++) {{
          const addr = XLSX.utils.encode_cell({{ r, c }});
          if (!ws[addr]) ws[addr] = {{ t: 's', v: '' }};
          const cell = ws[addr];

          if (r === 0) {{
            cell.s = {{
              fill: {{ fgColor: {{ rgb: '0F172A' }} }},
              font: {{ name: 'Segoe UI', sz: 13, bold: true, color: {{ rgb: 'FFFFFF' }} }},
              alignment: {{ horizontal: 'center', vertical: 'center', wrapText: true }}
            }};
          }} else if (r === 1) {{
            cell.s = {{
              fill: {{ fgColor: {{ rgb: 'E2E8F0' }} }},
              font: {{ name: 'Segoe UI', sz: 9.5, bold: true, color: {{ rgb: '1E293B' }} }},
              alignment: {{ horizontal: 'center', vertical: 'center', wrapText: true }}
            }};
          }} else if (r === 2) {{
            cell.s = {{}};
          }} else if (r === 3) {{
            cell.s = {{
              fill: {{ fgColor: {{ rgb: '1E3A8A' }} }},
              font: {{ name: 'Segoe UI', sz: 10, bold: true, color: {{ rgb: 'FFFFFF' }} }},
              alignment: {{ horizontal: 'center', vertical: 'center', wrapText: true }},
              border: thBorder
            }};
          }} else if (bannerRowIndices[r]) {{
            const bType = bannerRowIndices[r];
            const isCat = bType === 'CAT';
            cell.s = {{
              fill: {{ fgColor: {{ rgb: isCat ? 'F1F5F9' : 'DBEAFE' }} }},
              font: {{ name: 'Segoe UI', sz: isCat ? 10 : 10.5, bold: true, color: {{ rgb: isCat ? '0F172A' : '1E3A8A' }} }},
              alignment: {{ horizontal: 'left', vertical: 'center', wrapText: true }},
              border: thinBorder
            }};
          }} else {{
            if (c === 0) dataIdx++;
            const isEven = dataIdx % 2 === 0;
            const bKey = rowBadgeMeta[r];
            const isTotal = bKey === 'TOTAL';
            let fg = isTotal ? 'FEF9C3' : (isEven ? 'F8FAFC' : 'FFFFFF');
            let fColor = '0F172A';
            let isBold = isTotal || (opts.boldCols || []).includes(c);
            const isLeft = (opts.leftCols || []).includes(c);

            if (opts.navyCols && opts.navyCols.includes(c)) {{
              fColor = '1E3A8A';
              isBold = true;
            }}
            if (opts.badgeCols && opts.badgeCols.includes(c) && bKey && badgePalette[bKey]) {{
              fg = badgePalette[bKey].fill;
              fColor = badgePalette[bKey].font;
              isBold = true;
            }}
            if (opts.warnNumCols && opts.warnNumCols.includes(c) && typeof cell.v === 'number') {{
              if (cell.v >= 20) {{ fColor = 'B91C1C'; isBold = true; }}
              else if (cell.v >= 10) {{ fColor = 'B45309'; isBold = true; }}
            }}

            cell.s = {{
              fill: {{ fgColor: {{ rgb: fg }} }},
              font: {{ name: 'Segoe UI', sz: 10, bold: isBold, color: {{ rgb: fColor }} }},
              alignment: {{ horizontal: isLeft ? 'left' : 'center', vertical: 'center', wrapText: true }},
              border: thinBorder
            }};
          }}
        }}
      }}
      return ws;
    }}
  </script>
  <style>
    body {{
      font-family: 'Plus Jakarta Sans', sans-serif;
      background: radial-gradient(circle at 15% 10%, #0f172a 0%, #030712 75%);
      background-attachment: fixed;
      color: #f1f5f9;
    }}
    .glass-card {{
      background: rgba(15, 23, 42, 0.72);
      backdrop-filter: blur(18px);
      -webkit-backdrop-filter: blur(18px);
      border: 1px solid rgba(148, 163, 184, 0.14);
      box-shadow: 0 8px 32px rgba(0, 0, 0, 0.45);
    }}
    .glass-card-hover {{
      transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    }}
    .glass-card-hover:hover {{
      transform: translateY(-2px);
      border-color: rgba(56, 189, 248, 0.35);
      box-shadow: 0 12px 40px rgba(0, 0, 0, 0.55);
    }}
    .custom-scrollbar::-webkit-scrollbar {{
      width: 6px;
      height: 6px;
    }}
    .custom-scrollbar::-webkit-scrollbar-track {{
      background: rgba(15, 23, 42, 0.5);
    }}
    .custom-scrollbar::-webkit-scrollbar-thumb {{
      background: rgba(148, 163, 184, 0.25);
      border-radius: 6px;
    }}
    .nav-pill {{
      transition: all 0.2s ease;
    }}
  </style>
</head>
<body class="min-h-screen antialiased pb-12">"""


def render_suite_navbar(active_idx: int, subtitle: str) -> str:
    tabs = [
        (1, "10_Bao_Cao_Chi_So_Hoc_Tap_Va_Dieu_Kien_Thi.html", "fa-graduation-cap", "BC 1: Chỉ số học tập & ĐK thi"),
        (2, "11_Bao_Cao_Du_Bao_Ty_Le_Qua_Mon_KS25_KS26.html", "fa-shield-halved", "BC 2: Dự báo qua môn KS25–KS26"),
        (3, "12_Quan_Ly_Hieu_Suat_Va_Danh_Gia_KPI_Thang.html", "fa-chart-bar", "BC 3: Hiệu suất & KPI Tháng"),
        (4, "13_Bao_Cao_Cham_Cong_Mentor_He_Ngan_Han.html", "fa-clock", "BC 4: Chấm công Hệ ngắn hạn"),
    ]
    nav_html = []
    for idx, href, icon, label in tabs:
        if idx == active_idx:
            cls = "bg-blue-600 text-white shadow-lg shadow-blue-600/30 border-blue-400/40"
        else:
            cls = "bg-slate-900/70 text-slate-300 hover:text-white hover:bg-slate-800/80 border-slate-700/60"
        nav_html.append(
            f'<a href="./{href}" class="nav-pill px-3.5 py-2 rounded-xl border text-xs font-semibold flex items-center gap-2 whitespace-nowrap {cls}">'
            f'<i class="fa-solid {icon}"></i><span>{html.escape(label)}</span></a>'
        )
    return f"""
  <!-- Top Sticky Unified Suite Navigation -->
  <nav class="sticky top-0 z-40 bg-slate-950/90 backdrop-blur-xl border-b border-slate-800/80">
    <div class="max-w-[1680px] mx-auto px-4 sm:px-6 py-3 flex flex-col xl:flex-row items-start xl:items-center justify-between gap-3">
      <div class="flex items-center gap-3">
        <a href="./00_Cong_Tong_Hop_Toan_Vien.html" class="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center text-white font-bold shadow-lg shadow-blue-500/25" title="Về Cổng Tổng Hợp">
          <i class="fa-solid fa-layer-group text-sm"></i>
        </a>
        <div>
          <div class="flex items-center gap-2">
            <span class="text-xs font-extrabold tracking-wider uppercase text-blue-400">Hệ Thống Quản Lý Đào Tạo PTIT × Rikkei</span>
            <span class="text-[11px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-semibold">Bộ 4 Báo Cáo Đồng Bộ</span>
          </div>
          <p class="text-[11px] text-slate-400 mt-0.5">{html.escape(subtitle)}</p>
        </div>
      </div>
      <div class="flex items-center gap-2 overflow-x-auto w-full xl:w-auto pb-1 xl:pb-0">
        {''.join(nav_html)}
      </div>
    </div>
  </nav>
"""


# ==============================================================================
# HTML BUILDER 1: Academic Metrics + Exam Eligibility + Previous Courses
# ==============================================================================
