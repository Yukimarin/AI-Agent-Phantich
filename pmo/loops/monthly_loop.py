"""MONTHLY BOUNDED LOOP — Vòng lặp Cuối tháng (0 Token AI, Harness G0–G3).

Chu trình:
1. Chốt Snapshot tháng hiện tại vào `data/03_contracts/bi_monthly_history.json` & cập nhật `bi_feed.json`, `ops_kpi_feed.json`.
2. Dựng lại Dashboard Toàn cảnh (biểu đồ Tháng/Năm mới nhất) & đồng bộ `projects/01_rikkei_bi/dist/`.
3. Dựng nháp Dashboard KPI tháng + Dashboard Chấm công hệ ngắn hạn (từ TKB tổng) + xuất bảng xem trước Mail Lark (Dry-Run).
4. Chạy toàn bộ Harness Gate (`pytest tests/regression/`).
"""
from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from pmo.config import ROOT
from pmo.contracts.build_contracts import build_contracts
from pmo.overview_builder import build_overview_portal


def _run_script_func(rel_path: str, func_name: str, **kwargs):
    spec = importlib.util.spec_from_file_location(func_name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return getattr(mod, func_name)(**kwargs)


def run_monthly_loop(month_label: str | None = None, mail_send: bool = False) -> None:
    month_str = month_label or datetime.now().strftime("%m/%Y")
    print(f"=== RIKKEI MONTHLY LOOP ({month_str}) | mail_send={mail_send} ===")

    print("[1/4] Chốt tầng hợp đồng dữ liệu & lịch sử Tháng/Năm (03_contracts/)...")
    build_contracts()

    print("[2/4] Dựng lại Toàn cảnh BI (Tháng/Năm) & đồng bộ projects/01_rikkei_bi/dist/...")
    build_overview_portal()
    _run_script_func("projects/01_rikkei_bi/sync_dist.py", "sync_bi_dist")

    print("[3/4] Dựng Dự án con 2: KPI Tháng & Chấm công Ngắn hạn (Dry-Run Mail G3)...")
    kpi_res = _run_script_func(
        "projects/02_qldt_ops/kpi_monthly/build_kpi_dashboard.py",
        "build_kpi_dashboard",
        month_label=month_str,
        mail_send=mail_send,
    )
    ts_res = _run_script_func(
        "projects/02_qldt_ops/timesheet_shortterm/build_timesheet.py",
        "build_timesheet_dashboard",
        month_label=month_str,
        mail_send=mail_send,
    )
    print(f"  -> KPI Mail ({kpi_res['mail']['mode']}): {kpi_res['mail']['previewHtml']}")
    print(f"  -> Timesheet Mail ({ts_res['mail']['mode']}): {ts_res['mail']['previewHtml']}")

    print("[4/4] Chạy toàn bộ Harness Gate G0–G3...")
    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "tests/regression/test_architecture_boundaries.py",
            "tests/regression/test_contracts_layer.py",
            "tests/regression/test_portals_and_forecast_v2.py",
            "tests/regression/test_lark_mail_safety.py",
            "tests/regression/test_ops_studio.py",
            "tests/regression/test_lessons.py",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    print(res.stdout.strip())
    if res.returncode != 0:
        print(res.stderr.strip())
        raise SystemExit(f"MONTHLY LOOP BLOCKED BY HARNESS GATE (exit={res.returncode})")
    print("=== MONTHLY LOOP COMPLETED CLEANLY ===")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", default=None, help="Kỳ đánh giá MM/YYYY")
    ap.add_argument("--mail-send", action="store_true", help="Gửi Mail Lark thật (mặc định chỉ Dry-Run)")
    args = ap.parse_args()
    run_monthly_loop(month_label=args.month, mail_send=args.mail_send)
