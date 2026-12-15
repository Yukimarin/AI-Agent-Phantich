"""PMO UI THEME & UNIFIED RIKKEI EDUCATION PORTAL BUILDER (Pure Python — 0 Token).

Chức năng:
1. Đọc danh mục chuẩn `config/report_catalog.json` (1 Cổng Tích hợp + 6 Báo cáo Định kỳ + 4 Chuyên đề W50).
2. Di dời toàn bộ file trùng lặp (`output/dashboards/`, `output/reports/`) và các file báo cáo cũ sang `legacy/archive_reports_2026/`.
3. Chuẩn hóa tên file rõ nghiệp vụ giáo dục.
4. Đồng bộ nhận diện thương hiệu **Rikkei Education** (`#BC2228` Đỏ Đô + Logo Vector SVG), font `Be Vietnam Pro`
   UTF-8 BOM và quy tắc **ZERO HORIZONTAL SCROLL** (`overflow-x: hidden`, auto-wrap tables/grids) trên TẤT CẢ báo cáo.
5. Dựng Cổng Báo cáo Tích hợp `00_Cong_Bao_Cao_QLDT.html` dạng Unified Sidebar App: ghi rõ toàn bộ danh sách báo cáo
   có thể mở và cho phép mở trực tiếp từng báo cáo ngay bên trong khung làm việc chính.
"""
from __future__ import annotations

import html
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from pmo.config import CONFIG_DIR, OUTPUT_DIR, ROOT

CATALOG_PATH = CONFIG_DIR / "report_catalog.json"
ARCHIVE_DIR = ROOT / "legacy" / "archive_reports_2026"

FONT_LINK = (
    '<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
    '<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap&subset=vietnamese" rel="stylesheet" />'
)

# Inline Vector SVG Logo — Rikkei Education (#BC2228 Official Crimson Red)
RIKKEI_LOGO_SVG = """<svg class="rikkei-logo" width="168" height="36" viewBox="0 0 210 44" fill="none" xmlns="http://www.w3.org/2000/svg" aria-label="Rikkei Education">
  <rect x="0" y="3" width="38" height="38" rx="10" fill="#BC2228"/>
  <path d="M11 31V13H21.2C25.3 13 27.8 15.1 27.8 18.6C27.8 21.1 26.4 23 23.9 23.8L28.5 31H23.7L19.6 24.4H15.3V31H11ZM15.3 20.9H20.6C22.4 20.9 23.5 20.1 23.5 18.6C23.5 17.2 22.4 16.4 20.6 16.4H15.3V20.9Z" fill="#FFFFFF"/>
  <text x="48" y="21" fill="#BC2228" font-family="Be Vietnam Pro, sans-serif" font-size="16" font-weight="700" letter-spacing="0.04em">RIKKEI</text>
  <text x="48" y="36" fill="#334155" font-family="Be Vietnam Pro, sans-serif" font-size="11.5" font-weight="600" letter-spacing="0.14em">EDUCATION</text>
</svg>"""

RIKKEI_MARK_SM = """<svg width="24" height="24" viewBox="0 0 38 38" fill="none" xmlns="http://www.w3.org/2000/svg"><rect width="38" height="38" rx="9" fill="#BC2228"/><path d="M11 28V10H21.2C25.3 10 27.8 12.1 27.8 15.6C27.8 18.1 26.4 20 23.9 20.8L28.5 28H23.7L19.6 21.4H15.3V28H11ZM15.3 17.9H20.6C22.4 17.9 23.5 17.1 23.5 15.6C23.5 14.2 22.4 13.4 20.6 13.4H15.3V17.9Z" fill="#FFFFFF"/></svg>"""

LIGHT_OVERRIDE_MARKER = "<!-- PMO_RIKKEI_EDU_THEME_V3 -->"
LIGHT_OVERRIDE_CSS = f"""{LIGHT_OVERRIDE_MARKER}
{FONT_LINK}
<style id="pmo-rikkei-edu-override">
  :root {{
    color-scheme: light !important;
    --bg: #f8fafc !important;
    --bg-dark: #f8fafc !important;
    --bg-card: #ffffff !important;
    --surface: #ffffff !important;
    --card: #ffffff !important;
    --border: #e2e8f0 !important;
    --text: #0f172a !important;
    --text-primary: #0f172a !important;
    --text-muted: #64748b !important;
    --accent: #BC2228 !important;
    --accent-soft: #fef2f2 !important;
    --accent-bd: #fecaca !important;
  }}

  /* ZERO HORIZONTAL SCROLL ENFORCEMENT */
  html, body {{
    overflow-x: hidden !important;
    max-width: 100% !important;
    width: 100% !important;
    background: #f8fafc !important;
    background-image: none !important;
    color: #334155 !important;
    font-family: "Be Vietnam Pro", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
  }}
  *, *::before, *::after {{ box-sizing: border-box !important; }}
  img, svg, canvas, iframe {{ max-width: 100% !important; }}
  .container, .page, .wrap, main, section, .max-w-7xl, .max-w-\\[1400px\\], .max-w-\\[1600px\\] {{
    max-width: 100% !important;
    overflow-x: hidden !important;
  }}
  .table-wrap, .table-scroll, .overflow-x-auto, .overflow-auto, .canvas, .diagram-inner, .causal-row {{
    overflow-x: hidden !important;
    min-width: 0 !important;
    max-width: 100% !important;
  }}
  table {{
    width: 100% !important;
    max-width: 100% !important;
    border-collapse: collapse !important;
    table-layout: auto !important;
  }}
  thead th {{
    background-color: #f8fafc !important;
    color: #475569 !important;
    border-bottom: 1px solid #e2e8f0 !important;
    font-weight: 600 !important;
    white-space: normal !important;
    word-break: break-word !important;
    padding: 8px 9px !important;
    font-size: 12px !important;
  }}
  tbody td {{
    border-bottom: 1px solid #f1f5f9 !important;
    color: #334155 !important;
    white-space: normal !important;
    word-break: break-word !important;
    overflow-wrap: anywhere !important;
    padding: 8px 9px !important;
    font-size: 12.5px !important;
  }}
  tbody tr:hover td {{ background-color: #fff5f5 !important; }}

  /* Hide standalone topbar when rendered inside unified Portal iframe */
  html.in-portal-iframe .pmo-unified-topbar,
  html.in-portal-iframe .top-bar {{
    display: none !important;
  }}

  /* Unified Rikkei Education Standalone Topbar */
  .pmo-unified-topbar {{
    position: sticky;
    top: 0;
    z-index: 9999;
    background: #ffffff;
    border-bottom: 2px solid #BC2228;
    padding: 8px 20px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    font-family: "Be Vietnam Pro", sans-serif;
    font-size: 13px;
  }}
  .pmo-unified-topbar a {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    text-decoration: none;
    color: #BC2228;
    font-weight: 600;
    padding: 4px 10px;
    border-radius: 8px;
    background: #fef2f2;
    border: 1px solid #fecaca;
  }}
  .pmo-unified-topbar a:hover {{ background: #fee2e2; }}
  .pmo-unified-topbar .pmo-tb-title {{ color: #0f172a; font-weight: 600; }}
  .pmo-unified-topbar .pmo-tb-meta {{ color: #64748b; font-size: 12px; }}

  /* Transform Dark Surfaces to Rikkei Education Clean Light Surfaces */
  .bg-slate-950, .bg-slate-900, .bg-gray-950, .bg-gray-900, .bg-zinc-950, .bg-zinc-900,
  .bg-\\[\\#0b0f19\\], .bg-\\[\\#0f172a\\], .bg-\\[\\#090d16\\], .bg-\\[\\#111827\\], .bg-\\[\\#131b2e\\], .bg-\\[\\#1e293b\\],
  .glass-card, .glass, .card, .panel, .kpi-card, .metric-card, .section-card, .chart-card {{
    background-color: #ffffff !important;
    background-image: none !important;
    border-color: #e2e8f0 !important;
    color: #334155 !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05) !important;
  }}
  .bg-slate-800, .bg-slate-800\\/50, .bg-slate-800\\/60, .bg-slate-800\\/70, .bg-slate-800\\/80,
  .bg-slate-900\\/50, .bg-slate-900\\/60, .bg-slate-900\\/80, .bg-gray-800 {{
    background-color: #f8fafc !important;
    border-color: #e2e8f0 !important;
    color: #334155 !important;
  }}
  .border-slate-800, .border-slate-700, .border-gray-800, .border-gray-700, .border-white\\/10, .border-white\\/5 {{
    border-color: #e2e8f0 !important;
  }}
  .text-white, .text-slate-50, .text-slate-100, .text-slate-200, .text-gray-100, .text-gray-200 {{
    color: #0f172a !important;
  }}
  .text-slate-300, .text-gray-300 {{ color: #334155 !important; }}
  .text-slate-400, .text-slate-500, .text-gray-400 {{ color: #64748b !important; }}
  .bg-indigo-600, .bg-blue-600, .bg-emerald-600, .bg-rose-600, .bg-red-600, .bg-amber-600, .bg-purple-600,
  .btn-primary {{
    background-color: #BC2228 !important;
    border-color: #BC2228 !important;
    color: #ffffff !important;
  }}
  .bg-indigo-600 *, .bg-blue-600 *, .bg-emerald-600 *, .bg-rose-600 *, .bg-red-600 *, .btn-primary * {{
    color: #ffffff !important;
  }}
  .text-emerald-400, .text-green-400 {{ color: #047857 !important; }}
  .text-rose-400, .text-red-400 {{ color: #BC2228 !important; }}
  .text-amber-400, .text-yellow-400 {{ color: #b45309 !important; }}
  .text-sky-400, .text-cyan-400, .text-blue-400 {{ color: #1d4ed8 !important; }}
  .text-indigo-400, .text-violet-400, .text-purple-400 {{ color: #6d28d9 !important; }}
  .bg-emerald-500\\/10, .bg-emerald-500\\/20, .bg-green-500\\/10 {{ background-color: #ecfdf5 !important; border-color: #a7f3d0 !important; }}
  .bg-rose-500\\/10, .bg-rose-500\\/20, .bg-red-500\\/10, .bg-red-500\\/20 {{ background-color: #fef2f2 !important; border-color: #fecaca !important; }}
  .bg-amber-500\\/10, .bg-amber-500\\/20, .bg-yellow-500\\/10 {{ background-color: #fffbeb !important; border-color: #fde68a !important; }}
  .bg-blue-500\\/10, .bg-sky-500\\/10, .bg-indigo-500\\/10, .bg-indigo-500\\/20 {{ background-color: #eff6ff !important; border-color: #bfdbfe !important; }}
  .bg-purple-500\\/10, .bg-violet-500\\/10 {{ background-color: #f5f3ff !important; border-color: #ddd6fe !important; }}
  input, select, textarea {{
    background-color: #ffffff !important;
    color: #0f172a !important;
    border: 1px solid #cbd5e1 !important;
    max-width: 100% !important;
  }}
</style>
<script id="pmo-rikkei-runtime">
  (function() {{
    if (window.self !== window.top) {{
      document.documentElement.classList.add('in-portal-iframe');
    }}
    function applyLightCharts() {{
      if (typeof Chart !== 'undefined' && Chart.defaults) {{
        Chart.defaults.color = '#334155';
        Chart.defaults.borderColor = '#f1f5f9';
        Chart.defaults.font.family = '"Be Vietnam Pro", sans-serif';
        if (Chart.instances) {{
          Object.values(Chart.instances).forEach(function(ch) {{
            if (!ch || !ch.options) return;
            if (ch.options.scales) {{
              Object.values(ch.options.scales).forEach(function(sc) {{
                if (sc.ticks) sc.ticks.color = '#334155';
                if (sc.grid) sc.grid.color = '#f1f5f9';
              }});
            }}
            if (ch.options.plugins && ch.options.plugins.legend && ch.options.plugins.legend.labels) {{
              ch.options.plugins.legend.labels.color = '#334155';
            }}
            if (ch.options.plugins && ch.options.plugins.datalabels) {{
              var col = ch.options.plugins.datalabels.color;
              if (col === '#f8fafc' || col === '#ffffff' || col === '#e2e8f0') {{
                ch.options.plugins.datalabels.color = '#0f172a';
              }}
            }}
            try {{ ch.update('none'); }} catch(e) {{}}
          }});
        }}
      }}
    }}
    window.addEventListener('DOMContentLoaded', applyLightCharts);
    window.addEventListener('load', function() {{ setTimeout(applyLightCharts, 250); }});
  }})();
</script>
"""

NATIVE_ZERO_SCROLL_CSS = f"""{LIGHT_OVERRIDE_MARKER}
<style id="pmo-native-rikkei-polish">
  :root {{
    --accent: #BC2228 !important;
    --accent-soft: #fef2f2 !important;
    --accent-bd: #fecaca !important;
  }}
  html, body {{ overflow-x: hidden !important; max-width: 100% !important; }}
  .table-wrap, .table-scroll, .canvas, .diagram-inner, .causal-row {{
    overflow-x: hidden !important;
    min-width: 0 !important;
    max-width: 100% !important;
  }}
  table {{ width: 100% !important; max-width: 100% !important; }}
  th, td {{ white-space: normal !important; word-break: break-word !important; overflow-wrap: anywhere !important; }}
  html.in-portal-iframe .top-bar, html.in-portal-iframe .suite-nav {{ display: none !important; }}
</style>
<script id="pmo-native-iframe-detect">
  if (window.self !== window.top) {{ document.documentElement.classList.add('in-portal-iframe'); }}
</script>
"""


def load_catalog() -> dict[str, Any]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def _safe_archive(src: Path, subdir: str) -> bool:
    if not src.exists():
        return False
    dst_dir = ARCHIVE_DIR / subdir
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / src.name
    if dst.exists():
        if dst.is_dir():
            shutil.rmtree(dst)
        else:
            dst.unlink()
    shutil.move(str(src), str(dst))
    return True


def _apply_rikkei_theme(file_path: Path, title: str, hub_rel_href: str, is_native_modern: bool = False) -> None:
    """Apply Rikkei Education brand theme + zero horizontal scroll + UTF-8 BOM + iframe detection."""
    raw = file_path.read_text(encoding="utf-8-sig", errors="replace")

    # Strip previous theme injections cleanly (idempotent)
    raw = re.sub(r"<!-- PMO_MODERN_LIGHT_THEME_V2 -->.*?</script>\s*", "", raw, flags=re.DOTALL)
    raw = re.sub(r"<!-- PMO_RIKKEI_EDU_THEME_V3 -->.*?</script>\s*", "", raw, flags=re.DOTALL)
    raw = re.sub(r'<div class="pmo-unified-topbar">.*?</div>\s*', "", raw, flags=re.DOTALL)

    # Standardize education terms on visible headings/labels
    raw = raw.replace("Phiếu điền đối phó", "Phiếu chưa nghiêm túc").replace("Số mục spam", "Số mục chưa nghiêm túc")

    if not is_native_modern:
        raw = re.sub(r'<html([^>]*?)\s+class="[^"]*dark[^"]*"', r"<html\1", raw, flags=re.IGNORECASE)
        if "</head>" in raw:
            raw = raw.replace("</head>", LIGHT_OVERRIDE_CSS + "\n</head>", 1)
        topbar = (
            f'<div class="pmo-unified-topbar">'
            f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">'
            f'{RIKKEI_MARK_SM}'
            f'<a href="{hub_rel_href}">&larr; Cổng Báo cáo Rikkei Education</a>'
            f'<span class="pmo-tb-title">{html.escape(title)}</span>'
            f'</div>'
            f'<span class="pmo-tb-meta">Quản lý Đào tạo · Cập nhật {datetime.now().strftime("%d/%m/%Y")}</span>'
            f'</div>\n'
        )
        raw = re.sub(r"(<body[^>]*>)", r"\1\n" + topbar, raw, count=1, flags=re.IGNORECASE)
    else:
        link_replacements = {
            "Bieu_Do_Ty_Le_Du_Dieu_Kien_Thi_Tung_Mon_KS26_CNTT_QTKD.html": "ChuyenDe_01_BieuDo_DieuKien_Thi_KS26_CNTT_QTKD.html",
            "Bao_Cao_Khao_Sat_Dinh_Ky_Sinh_Vien_KS26_W50.html": "ChuyenDe_02_KhaoSat_DinhKy_KhoKhan_SV_KS26_W50.html",
            "Bao_Cao_Khao_Sat_Thuc_Tap_OJT_Sinh_Vien_KS25_W50.html": "ChuyenDe_03_KhaoSat_ThucTap_OJT_KhoKhan_SV_KS25_W50.html",
        }
        for old_n, new_n in link_replacements.items():
            raw = raw.replace(old_n, new_n)
        if "</head>" in raw:
            raw = raw.replace("</head>", NATIVE_ZERO_SCROLL_CSS + "\n</head>", 1)

    file_path.write_text(raw, encoding="utf-8-sig")


def build_unified_rikkei_portal(cat: dict[str, Any]) -> Path:
    """Build 00_Cong_Bao_Cao_QLDT.html as a Unified Integrated Portal (Rikkei Education brand,
    left sidebar listing every openable report clearly, embedded iframe workspace, zero horizontal scroll)."""
    reg_dir = ROOT / cat["regular_dir"]
    hub_path = reg_dir / cat["hub"]["file"]
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    all_reports = []
    for r in cat["regular_reports"]:
        all_reports.append({
            "code": r["code"],
            "title": r["title"],
            "purpose": r["purpose"],
            "group": r["group"],
            "cadence": r.get("cadence", ""),
            "file": r["file"],
            "href": r["file"],
            "kind": "Định kỳ",
        })
    for r in cat["adhoc_reports"]:
        all_reports.append({
            "code": r["code"],
            "title": r["title"],
            "purpose": r["purpose"],
            "group": r["group"],
            "cadence": r.get("cadence", ""),
            "file": r["file"],
            "href": "../../02_Thong_Ke_Dot_Xuat_Theo_Task/HTML_Chuyen_De_Le/" + r["file"],
            "kind": "Chuyên đề",
        })

    def render_nav_group(label: str, items: list[dict[str, Any]]) -> str:
        btns = []
        for it in items:
            btns.append(
                f'<button class="sb-item" data-code="{html.escape(it["code"])}" '
                f'onclick="openReport(\'{html.escape(it["code"])}\')">'
                f'<span class="sb-code">{html.escape(it["code"])}</span>'
                f'<span class="sb-text">{html.escape(it["title"])}</span>'
                f'</button>'
            )
        return f'<div class="sb-group"><div class="sb-label">{html.escape(label)}</div>' + "".join(btns) + "</div>"

    g_acad = [x for x in all_reports if x["group"] == "Học vụ Sinh viên"]
    g_mgmt = [x for x in all_reports if x["group"] in ("Giao ban & Lãnh đạo", "Nhân sự & Vận hành")]
    g_spec = [x for x in all_reports if x["kind"] == "Chuyên đề"]

    def render_directory_rows(items: list[dict[str, Any]]) -> str:
        rows = []
        for it in items:
            bcls = "b-red" if it["kind"] == "Định kỳ" else "b-slate"
            rows.append(
                f'<tr>'
                f'<td><span class="badge {bcls}">{html.escape(it["code"])}</span></td>'
                f'<td class="td-title">{html.escape(it["title"])}</td>'
                f'<td>{html.escape(it["purpose"])}</td>'
                f'<td>{html.escape(it["cadence"])}</td>'
                f'<td><button class="btn-open" onclick="openReport(\'{html.escape(it["code"])}\')">Mở ngay &rarr;</button></td>'
                f'</tr>'
            )
        return "".join(rows)

    portal_html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Cổng Báo cáo Quản lý Đào tạo — Rikkei Education</title>
  {FONT_LINK}
  <style>
    :root {{
      --rk-red: #BC2228;
      --rk-red-dark: #991B1F;
      --rk-red-soft: #FEF2F2;
      --rk-red-bd: #FECACA;
      --bg: #F8FAFC;
      --surface: #FFFFFF;
      --border: #E2E8F0;
      --text: #0F172A;
      --text-2: #334155;
      --muted: #64748B;
      --sb-w: 288px;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      height: 100%;
      overflow-x: hidden;
      font-family: "Be Vietnam Pro", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-size: 13.5px;
      line-height: 1.55;
      color: var(--text-2);
      background: var(--bg);
      -webkit-font-smoothing: antialiased;
    }}

    /* Unified App Layout */
    .app {{
      display: flex;
      height: 100vh;
      width: 100%;
      overflow: hidden;
    }}

    /* Left Branded Sidebar */
    .sidebar {{
      width: var(--sb-w);
      flex-shrink: 0;
      background: var(--surface);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      height: 100vh;
      transition: width 0.2s ease, margin-left 0.2s ease;
    }}
    .sidebar.collapsed {{
      margin-left: calc(-1 * var(--sb-w));
    }}
    .sb-head {{
      padding: 16px 18px 14px;
      border-bottom: 2px solid var(--rk-red);
      background: #ffffff;
    }}
    .sb-sub {{
      font-size: 11.5px;
      color: var(--muted);
      margin-top: 6px;
      font-weight: 500;
    }}
    .sb-nav {{
      flex: 1;
      overflow-y: auto;
      overflow-x: hidden;
      padding: 12px 10px 24px;
    }}
    .sb-home {{
      width: 100%;
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 9px 12px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      font-family: inherit;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      margin-bottom: 14px;
      text-align: left;
    }}
    .sb-home.active {{
      background: var(--rk-red);
      color: #ffffff;
      border-color: var(--rk-red);
    }}
    .sb-group {{ margin-bottom: 14px; }}
    .sb-label {{
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
      padding: 0 10px 6px;
    }}
    .sb-item {{
      width: 100%;
      display: flex;
      align-items: flex-start;
      gap: 8px;
      padding: 8px 10px;
      border: none;
      background: transparent;
      border-radius: 9px;
      font-family: inherit;
      font-size: 12.5px;
      color: var(--text-2);
      cursor: pointer;
      text-align: left;
      margin-bottom: 3px;
      transition: background 0.12s, color 0.12s;
    }}
    .sb-item:hover {{ background: #f1f5f9; color: var(--text); }}
    .sb-item.active {{
      background: var(--rk-red-soft);
      color: var(--rk-red);
      font-weight: 600;
    }}
    .sb-code {{
      font-size: 10.5px;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 5px;
      background: #f1f5f9;
      color: #475569;
      flex-shrink: 0;
      margin-top: 1px;
    }}
    .sb-item.active .sb-code {{
      background: var(--rk-red);
      color: #ffffff;
    }}
    .sb-text {{
      line-height: 1.38;
      word-break: break-word;
    }}
    .sb-foot {{
      padding: 10px 16px;
      border-top: 1px solid var(--border);
      font-size: 11.5px;
      color: var(--muted);
      background: #fafafa;
    }}

    /* Right Workspace */
    .main {{
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }}
    .topbar {{
      height: 56px;
      flex-shrink: 0;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 0 20px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .tb-left {{
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }}
    .tb-title {{
      font-size: 14.5px;
      font-weight: 700;
      color: var(--text);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .tb-actions {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-shrink: 0;
    }}
    .btn {{
      appearance: none;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      padding: 6px 12px;
      border-radius: 8px;
      font-family: inherit;
      font-size: 12.5px;
      font-weight: 500;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }}
    .btn:hover {{ border-color: var(--rk-red); color: var(--rk-red); background: var(--rk-red-soft); }}
    .btn-rk {{
      background: var(--rk-red);
      border-color: var(--rk-red);
      color: #ffffff;
    }}
    .btn-rk:hover {{ background: var(--rk-red-dark); color: #ffffff; }}

    /* Home Directory Panel */
    .home-panel {{
      flex: 1;
      overflow-y: auto;
      overflow-x: hidden;
      padding: 22px 26px 48px;
    }}
    .welcome-banner {{
      background: linear-gradient(135deg, #BC2228 0%, #8E161B 100%);
      color: #ffffff;
      border-radius: 16px;
      padding: 22px 26px;
      margin-bottom: 20px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
    }}
    .welcome-banner h1 {{ margin: 0; font-size: 20px; font-weight: 700; }}
    .welcome-banner p {{ margin: 5px 0 0; font-size: 13px; color: rgba(255,255,255,0.9); }}

    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 14px;
      margin-bottom: 22px;
    }}
    @media (max-width: 960px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
    .kpi {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
    }}
    .kpi-l {{ font-size: 12px; color: var(--muted); }}
    .kpi-v {{ font-size: 20px; font-weight: 700; color: var(--text); margin: 3px 0; }}
    .kpi-s {{ font-size: 11.5px; color: var(--muted); }}

    .dir-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      overflow: hidden;
      margin-bottom: 20px;
    }}
    .dir-head {{
      padding: 13px 18px;
      border-bottom: 1px solid var(--border);
      background: #fafafa;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}
    .dir-head h2 {{ margin: 0; font-size: 15px; font-weight: 700; color: var(--text); }}
    .dir-head span {{ font-size: 12px; color: var(--muted); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th {{
      text-align: left;
      padding: 10px 14px;
      background: #f8fafc;
      color: var(--muted);
      font-weight: 600;
      border-bottom: 1px solid var(--border);
      font-size: 12px;
    }}
    td {{
      padding: 11px 14px;
      border-bottom: 1px solid #f1f5f9;
      vertical-align: middle;
      word-break: break-word;
    }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: #fff8f8; }}
    .td-title {{ font-weight: 600; color: var(--text); }}
    .badge {{
      display: inline-flex;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 600;
      white-space: nowrap;
    }}
    .b-red {{ background: var(--rk-red-soft); color: var(--rk-red); }}
    .b-slate {{ background: #f1f5f9; color: #475569; }}
    .btn-open {{
      appearance: none;
      border: 1px solid var(--rk-red-bd);
      background: var(--rk-red-soft);
      color: var(--rk-red);
      padding: 5px 12px;
      border-radius: 8px;
      font-family: inherit;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
    }}
    .btn-open:hover {{ background: var(--rk-red); color: #ffffff; }}

    /* Embedded Report Iframe */
    .frame-wrap {{
      display: none;
      flex: 1;
      width: 100%;
      height: calc(100vh - 56px);
      background: var(--bg);
    }}
    .frame-wrap.active {{ display: block; }}
    .frame-wrap iframe {{
      width: 100%;
      height: 100%;
      border: none;
      display: block;
    }}
  </style>
</head>
<body>
  <div class="app">

    <!-- SIDEBAR -->
    <aside class="sidebar" id="sidebar">
      <div class="sb-head">
        {RIKKEI_LOGO_SVG}
        <div class="sb-sub">Hệ thống Báo cáo Quản lý Đào tạo</div>
      </div>
      <nav class="sb-nav">
        <button class="sb-home active" id="btnHome" onclick="showHome()">
          Danh mục Toàn bộ Báo cáo (10)
        </button>
        {render_nav_group("I. Học vụ Sinh viên", g_acad)}
        {render_nav_group("II. Giao ban & Nhân sự", g_mgmt)}
        {render_nav_group("III. Chuyên đề Tuần 50", g_spec)}
      </nav>
      <div class="sb-foot">
        Kỳ hiện hành: <strong>2026-W50</strong><br/>
        Cập nhật: {now_str}
      </div>
    </aside>

    <!-- MAIN WORKSPACE -->
    <section class="main">
      <header class="topbar">
        <div class="tb-left">
          <button class="btn" onclick="toggleSidebar()" title="Thu gọn / Mở rộng danh mục">&#9776; Menu</button>
          <span class="tb-title" id="topTitle">Danh mục Hệ thống Báo cáo Quản lý Đào tạo — Rikkei Education</span>
        </div>
        <div class="tb-actions">
          <button class="btn" id="btnBackHome" style="display:none;" onclick="showHome()">Danh mục</button>
          <a class="btn btn-rk" id="btnOpenTab" style="display:none;" href="#" target="_blank">Mở tab riêng</a>
        </div>
      </header>

      <!-- HOME DIRECTORY -->
      <div class="home-panel" id="homePanel">
        <div class="welcome-banner">
          <div>
            <h1>Cổng Báo cáo Tích hợp — Quản lý Đào tạo (PTIT &times; Rikkei Education)</h1>
            <p>Mọi báo cáo định kỳ và chuyên đề được gom về 1 điểm truy cập duy nhất. Bấm vào bất kỳ báo cáo nào bên trái hoặc trong bảng dưới để mở xem trực tiếp.</p>
          </div>
          <span style="background:rgba(255,255,255,0.18);padding:6px 14px;border-radius:999px;font-size:12.5px;font-weight:600;">Kỳ dữ liệu: 2026-W50</span>
        </div>

        <div class="kpi-grid">
          <div class="kpi"><div class="kpi-l">Báo cáo Định kỳ</div><div class="kpi-v">6 báo cáo</div><div class="kpi-s">Học vụ, Giao ban, KPI &amp; Mentor</div></div>
          <div class="kpi"><div class="kpi-l">Báo cáo Chuyên đề W50</div><div class="kpi-v">4 chuyên đề</div><div class="kpi-s">Điều kiện thi, Khảo sát &amp; Gambaru</div></div>
          <div class="kpi"><div class="kpi-l">Tiêu chuẩn Dữ liệu</div><div class="kpi-v">Gates G0–G4 Đạt</div><div class="kpi-s">45/45 lớp-môn KS26 đồng bộ LMS</div></div>
          <div class="kpi"><div class="kpi-l">Nhận diện &amp; Trải nghiệm</div><div class="kpi-v">Rikkei Light UI</div><div class="kpi-s">Không cuộn ngang · Chuẩn giáo dục</div></div>
        </div>

        <div class="dir-card">
          <div class="dir-head">
            <h2>A. Bộ Báo cáo Định kỳ (6 Báo cáo Cốt lõi)</h2>
            <span>Cập nhật tự động qua lệnh pmo pipeline</span>
          </div>
          <table>
            <thead>
              <tr>
                <th style="width:82px;">Mã</th>
                <th style="width:28%;">Tên Báo cáo Nghiệp vụ</th>
                <th>Mục đích Sử dụng</th>
                <th style="width:125px;">Tần suất</th>
                <th style="width:110px;">Thao tác</th>
              </tr>
            </thead>
            <tbody>{render_directory_rows(g_acad + g_mgmt)}</tbody>
          </table>
        </div>

        <div class="dir-card">
          <div class="dir-head">
            <h2>B. Bộ Báo cáo Chuyên đề &amp; Khảo sát Đang hoạt động (4 Chuyên đề)</h2>
            <span>Phục vụ giao ban tuần 50 &amp; tư vấn mô hình vận hành</span>
          </div>
          <table>
            <thead>
              <tr>
                <th style="width:82px;">Mã</th>
                <th style="width:28%;">Tên Chuyên đề</th>
                <th>Mục đích Sử dụng</th>
                <th style="width:125px;">Đợt</th>
                <th style="width:110px;">Thao tác</th>
              </tr>
            </thead>
            <tbody>{render_directory_rows(g_spec)}</tbody>
          </table>
        </div>
      </div>

      <!-- IFRAME WORKSPACE -->
      <div class="frame-wrap" id="frameWrap">
        <iframe id="reportFrame" src="about:blank" title="Nội dung báo cáo"></iframe>
      </div>
    </section>

  </div>

  <script>
    const REPORTS = {json.dumps(all_reports, ensure_ascii=False)};

    function toggleSidebar() {{
      document.getElementById('sidebar').classList.toggle('collapsed');
    }}

    function showHome() {{
      document.getElementById('homePanel').style.display = 'block';
      document.getElementById('frameWrap').classList.remove('active');
      document.getElementById('btnBackHome').style.display = 'none';
      document.getElementById('btnOpenTab').style.display = 'none';
      document.getElementById('topTitle').textContent = 'Danh mục Hệ thống Báo cáo Quản lý Đào tạo — Rikkei Education';
      document.getElementById('btnHome').classList.add('active');
      document.querySelectorAll('.sb-item').forEach(b => b.classList.remove('active'));
    }}

    function openReport(code) {{
      const rep = REPORTS.find(r => r.code === code);
      if (!rep) return;
      document.getElementById('homePanel').style.display = 'none';
      const fw = document.getElementById('frameWrap');
      fw.classList.add('active');
      document.getElementById('reportFrame').src = rep.href;
      document.getElementById('topTitle').textContent = rep.code + ' · ' + rep.title;
      document.getElementById('btnBackHome').style.display = 'inline-flex';
      const tabLink = document.getElementById('btnOpenTab');
      tabLink.style.display = 'inline-flex';
      tabLink.href = rep.href;
      document.getElementById('btnHome').classList.remove('active');
      document.querySelectorAll('.sb-item').forEach(b => {{
        b.classList.toggle('active', b.dataset.code === code);
      }});
    }}
  </script>
</body>
</html>
"""
    hub_path.write_text(portal_html, encoding="utf-8-sig")
    return hub_path


def run_cleanup_and_theme_sync() -> dict[str, Any]:
    """Execute full report cleanup, business-clear renaming, Rikkei Education UI unification, and Portal build."""
    cat = load_catalog()
    reg_dir = ROOT / cat["regular_dir"]
    adhoc_dir = ROOT / cat["adhoc_dir"]
    reg_dir.mkdir(parents=True, exist_ok=True)
    adhoc_dir.mkdir(parents=True, exist_ok=True)

    summary = {"renamed": 0, "archived": 0, "themed": 0}

    keep_reg = {cat["hub"]["file"]}
    for item in cat["regular_reports"]:
        dst = reg_dir / item["file"]
        keep_reg.add(item["file"])
        if not dst.exists():
            for leg in item.get("legacy_sources", []):
                cand = (ROOT / leg) if "/" in leg else (reg_dir / leg)
                if cand.exists():
                    shutil.copy2(cand, dst)
                    summary["renamed"] += 1
                    break

    keep_adhoc = set()
    for item in cat["adhoc_reports"]:
        dst = adhoc_dir / item["file"]
        keep_adhoc.add(item["file"])
        if not dst.exists():
            for leg in item.get("legacy_sources", []):
                cand = adhoc_dir / leg
                if cand.exists():
                    shutil.move(str(cand), str(dst))
                    summary["renamed"] += 1
                    break

    for fp in list(reg_dir.glob("*.html")):
        if fp.name not in keep_reg:
            if _safe_archive(fp, "old_regular_html"):
                summary["archived"] += 1

    for fp in list(adhoc_dir.glob("*.html")):
        if fp.name not in keep_adhoc:
            if _safe_archive(fp, "old_adhoc_html"):
                summary["archived"] += 1

    for dup_dir_name in ("dashboards", "reports"):
        dup_path = OUTPUT_DIR / dup_dir_name
        if dup_path.exists():
            if _safe_archive(dup_path, "duplicate_shadow_output"):
                summary["archived"] += 1

    for item in cat["regular_reports"]:
        fp = reg_dir / item["file"]
        if fp.exists():
            _apply_rikkei_theme(fp, item["title"], cat["hub"]["file"], is_native_modern=False)
            summary["themed"] += 1

    native_modern_codes = {"CD-02", "CD-03", "CD-04"}
    hub_rel_from_adhoc = "../../01_Bao_Cao_Su_Dung_Thuong_Xuyen/HTML_Dashboards/" + cat["hub"]["file"]
    for item in cat["adhoc_reports"]:
        fp = adhoc_dir / item["file"]
        if fp.exists():
            _apply_rikkei_theme(
                fp,
                item["title"],
                hub_rel_from_adhoc,
                is_native_modern=(item["code"] in native_modern_codes),
            )
            summary["themed"] += 1

    from pmo.portal_builder import build_native_portal

    hub_path = build_native_portal()
    summary["hub"] = str(hub_path)
    return summary


if __name__ == "__main__":
    res = run_cleanup_and_theme_sync()
    print(json.dumps(res, ensure_ascii=False, indent=2))
