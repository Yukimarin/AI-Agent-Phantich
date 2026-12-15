"""ORCHESTRATOR — một lệnh duy nhất.

  uv run python -m pmo run              kỳ hiện tại, dùng cache nếu đã lấy
  uv run python -m pmo run --refresh    lấy lại dữ liệu từ nguồn
  uv run python -m pmo run --offline    không gọi nguồn, chỉ dùng kho
  uv run python -m pmo verify           chỉ chạy gates trên kho kỳ hiện tại

Gate nào FAIL ⇒ dừng, không xuất kết quả module, ghi run_report.md nêu rõ lỗi. Exit code 1.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time

from pmo import data_agent, digest, publisher, retention
from pmo.config import OUTPUT_DIR, ROOT
from pmo.gates import g0_excel, g1_data, g2_metrics, g4_ui
from pmo.gates.base import Check, passed, render_markdown
from pmo.metrics.build import build_student_metrics
from pmo.modules import REGISTRY
from pmo.warehouse import Snapshot, current_period, utcnow_iso


def _write_report(period: str, checks: list[Check], status: str, notes: list[str], outputs: list[str],
                  elapsed: float) -> str:
    out_dir = OUTPUT_DIR / period
    out_dir.mkdir(parents=True, exist_ok=True)
    md = [
        f"# Run report — kỳ {period}",
        "",
        f"- Thời điểm: {utcnow_iso()}",
        f"- Trạng thái: **{status}**",
        f"- Thời gian chạy: {elapsed:.1f}s",
        "",
        "## Cổng kiểm định",
        "",
        render_markdown(checks),
        "",
    ]
    if notes:
        md += ["## Ghi chú", ""] + [f"- {n}" for n in notes] + [""]
    if outputs:
        md += ["## Đầu ra", ""] + [f"- `{o}`" for o in outputs] + [""]
    path = out_dir / "run_report.md"
    path.write_text("\n".join(md), encoding="utf-8")
    (out_dir / "gates.json").write_text(
        json.dumps([c.to_dict() for c in checks], ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)


def _stop(period: str, checks: list[Check], notes: list[str], t0: float) -> int:
    path = _write_report(period, checks, "❌ DỪNG — có gate thất bại, KHÔNG xuất báo cáo", notes, [], time.time() - t0)
    print(f"\n❌ Gate thất bại. Xem {path}")
    return 1


def cmd_run(args: argparse.Namespace) -> int:
    t0 = time.time()
    period = args.period or current_period()
    snap = Snapshot(period)
    notes: list[str] = []
    print(f"▶ Kỳ {period} · kho {snap.dir}")

    info = data_agent.fetch(snap, refresh=args.refresh, offline=args.offline)
    print(f"  Data Agent: {info['fetched']} lấy mới, {info['cached']} dùng cache, {len(info['errors'])} lỗi")
    checks = g0_excel.run() + g1_data.run(snap)
    if not passed(checks):
        return _stop(period, checks, notes, t0)

    rows = build_student_metrics(snap)
    print(f"  Metric Engine: {len(rows)} lớp-môn")
    checks += g2_metrics.run(snap, run_tests=not args.skip_tests)
    if not passed(checks):
        return _stop(period, checks, notes, t0)

    outputs = []
    selected = args.only.split(",") if args.only else list(REGISTRY)
    for key in selected:
        mod = REGISTRY[key]
        res = mod.run(snap)
        mdir = OUTPUT_DIR / period / mod.NAME
        mdir.mkdir(parents=True, exist_ok=True)
        for fname, obj in (("result.json", res["result"]), ("summary.json", res["summary"])):
            (mdir / fname).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
            outputs.append(str((mdir / fname).relative_to(OUTPUT_DIR.parent)))
        print(f"  Module {key}: OK")

    checks += g4_ui.run(snap)
    if not passed(checks):
        return _stop(period, checks, notes, t0)

    digest_path = digest.build_digest(period)
    outputs.append(str(digest_path.relative_to(OUTPUT_DIR.parent)))
    print(f"  AI Digest: {digest_path.relative_to(OUTPUT_DIR.parent)}")

    publisher.organize_adhoc_and_mixed_files()
    pub_info = publisher.publish_regular_reports(period)
    ret_info = retention.enforce_retention(keep_recent=2)
    print(f"  Publisher: {pub_info['html']} HTML + {pub_info['md']} MD chuẩn hóa | Retention: giữ {ret_info['kept']}")

    status = "✅ ĐẠT — mọi gate bắt buộc đã qua"
    if any(c.status == "warn" for c in checks):
        status += " (có cảnh báo, xem bảng)"
    path = _write_report(period, checks, status, notes, outputs, time.time() - t0)
    print(f"\n✅ Hoàn thành. Xem {path}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    t0 = time.time()
    period = args.period or current_period()
    snap = Snapshot(period)
    checks = g0_excel.run() + g1_data.run(snap)
    if snap.exists("student_metrics.json"):
        checks += g2_metrics.run(snap, run_tests=not args.skip_tests)
    checks += g4_ui.run(snap)
    ok = passed(checks)
    path = _write_report(period, checks, "✅ ĐẠT" if ok else "❌ KHÔNG ĐẠT", [], [], time.time() - t0)
    print(("✅" if ok else "❌") + f" Xem {path}")
    return 0 if ok else 1


def cmd_digest(args: argparse.Namespace) -> int:
    period = args.period or current_period()
    path = digest.build_digest(period)
    print(f"✅ Đã xuất AI Digest: {path}")
    return 0


def cmd_daily(args: argparse.Namespace) -> int:
    from pmo import daily
    term_text, md_path = daily.generate_daily_report(args.period)
    print(term_text)
    return 0


def cmd_crm(args: argparse.Namespace) -> int:
    from pmo.crm import server, student_builder

    if args.build_only:
        payload = student_builder.build_all()
        st = payload["stats"]
        print(f"✅ Đã build Student 360°: {st['total']} SV | Theo khóa: {st['byCohort']} | Rủi ro: {st['byRisk']}")
        for w in payload.get("warnings", []):
            print(f"⚠️ {w}")
        return 0

    server.run_server(
        port=args.port,
        open_browser=not args.no_browser,
        rebuild=args.rebuild,
    )
    return 0


def cmd_lookup(args: argparse.Namespace) -> int:
    from pmo.lookup import run_lookup

    print(run_lookup(args.query, export_excel=args.excel, limit=args.limit))
    return 0


def cmd_theme_sync(args: argparse.Namespace) -> int:
    from pmo.ui_theme import run_cleanup_and_theme_sync

    res = run_cleanup_and_theme_sync()
    print(f"✅ Đã dọn dẹp & đồng bộ giao diện hiện đại: đổi tên={res['renamed']} · lưu trữ cũ={res['archived']} · đồng bộ UI={res['themed']} · Hub={res['hub']}")
    return 0


def cmd_pipeline(args: argparse.Namespace) -> int:
    rc = cmd_run(args)
    if rc != 0:
        return rc
    cmd = [sys.executable, str(ROOT / "run_pipeline.py")]
    if getattr(args, "fast", False):
        cmd.append("--fast")
    res = subprocess.run(cmd)
    if res.returncode != 0:
        print(f"\n❌ Pipeline thất bại (exit code {res.returncode}). Không xuất bản báo cáo mới.")
        return res.returncode
    period = args.period or current_period()
    digest.build_digest(period)
    publisher.organize_adhoc_and_mixed_files()
    publisher.publish_regular_reports(period)
    from pmo.ui_theme import run_cleanup_and_theme_sync
    run_cleanup_and_theme_sync()
    retention.enforce_retention(keep_recent=2)
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="pmo", description="PMO Data Hub")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="Lấy dữ liệu → tính → kiểm định → xuất")
    r.add_argument("--period", help="Kỳ dạng YYYY-Www (mặc định: tuần hiện tại)")
    r.add_argument("--refresh", action="store_true", help="Lấy lại dữ liệu từ nguồn dù đã có cache")
    r.add_argument("--offline", action="store_true", help="Không gọi nguồn")
    r.add_argument("--only", help="Chỉ chạy các module, ví dụ: m1")
    r.add_argument("--skip-tests", action="store_true", help="Bỏ qua bộ test trong G2 (không khuyến nghị)")
    r.set_defaults(func=cmd_run)
    v = sub.add_parser("verify", help="Chỉ chạy các cổng kiểm định")
    v.add_argument("--period")
    v.add_argument("--skip-tests", action="store_true")
    v.set_defaults(func=cmd_verify)
    d = sub.add_parser("digest", help="Sinh file tóm tắt ai_digest.md (tối ưu token cho AI)")
    d.add_argument("--period")
    d.set_defaults(func=cmd_digest)
    dl = sub.add_parser("daily", help="Báo cáo giao ban nhanh ngày (chỉ quét môn đang học, < 10s)")
    dl.add_argument("--period")
    dl.set_defaults(func=cmd_daily)
    pl = sub.add_parser("pipeline", help="Chạy trọn gói PMO Data Hub + Toàn bộ Dashboards + AI Digest")
    pl.add_argument("--period")
    pl.add_argument("--refresh", action="store_true")
    pl.add_argument("--offline", action="store_true")
    pl.add_argument("--only")
    pl.add_argument("--skip-tests", action="store_true")
    pl.add_argument("--fast", action="store_true", help="Chế độ nhanh (tái sử dụng cache Worklane)")
    pl.set_defaults(func=cmd_pipeline)
    crm = sub.add_parser("crm", help="Mở Cổng Tra cứu Học tập Sinh viên (Tư vấn viên)")
    crm.add_argument("--build-only", action="store_true", help="Chỉ tổng hợp data/crm/students_360.json rồi thoát")
    crm.add_argument("--rebuild", action="store_true", help="Đồng bộ lại dữ liệu trước khi mở web")
    crm.add_argument("--port", type=int, default=8765, help="Cổng web CRM (mặc định: 8765)")
    crm.add_argument("--no-browser", action="store_true", help="Không tự động mở trình duyệt")
    crm.set_defaults(func=cmd_crm)
    lk = sub.add_parser("lookup", help="Tra cứu nhanh 0-scan SV / Lớp / Giảng viên / Worklane (tiết kiệm token)")
    lk.add_argument("query", help="Tên SV, Mã SV, Mã lớp hoặc Tên giảng viên")
    lk.add_argument("--excel", action="store_true", help="Xuất ngay file Excel hồ sơ học vụ 11 cột nếu khớp SV")
    lk.add_argument("--limit", type=int, default=5, help="Số kết quả tối đa (mặc định: 5)")
    lk.set_defaults(func=cmd_lookup)
    ts = sub.add_parser("theme-sync", help="Dọn rác, chuẩn hóa tên file báo cáo & đồng bộ giao diện sáng hiện đại (0 token)")
    ts.set_defaults(func=cmd_theme_sync)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
