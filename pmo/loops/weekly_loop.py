"""WEEKLY BOUNDED LOOP (07:30 Thứ 2 Hàng tuần · 0 Token AI).

Chu trình khép kín trong Harness:
  1. Chạy `pmo pipeline --refresh --fast` (Kéo full LMS + chạy toàn bộ Gate G0–G4).
  2. Nếu BẤT KỲ Gate nào FAIL → DỪNG NGAY (không xuất bản dữ liệu lỗi).
  3. Đồng bộ giao diện Rikkei Education & dựng lại Cổng Tích hợp `00_Cong_Bao_Cao_QLDT.html`.
  4. Tùy chọn `--deploy`: Tự động đẩy `00_Cong_Bao_Cao_QLDT.html` (và `index.html`) lên GitHub Pages (`gh-pages`).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from pmo.config import ROOT
from pmo.portal_builder import HUB_OUT


def deploy_portal_to_gh_pages() -> bool:
    wt = Path(tempfile.gettempdir()) / "pmo_gh_pages_auto_wt"
    if wt.exists():
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=str(ROOT), check=False)
    r1 = subprocess.run(["git", "fetch", "origin", "gh-pages"], cwd=str(ROOT))
    if r1.returncode != 0:
        return False
    r2 = subprocess.run(["git", "worktree", "add", str(wt), "origin/gh-pages"], cwd=str(ROOT))
    if r2.returncode != 0:
        return False
    try:
        shutil.copy2(HUB_OUT, wt / "00_Cong_Bao_Cao_QLDT.html")
        shutil.copy2(HUB_OUT, wt / "index.html")
        subprocess.run(["git", "add", "00_Cong_Bao_Cao_QLDT.html", "index.html"], cwd=str(wt), check=True)
        diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=str(wt))
        if diff.returncode != 0:
            msg = f"Auto-deploy Rikkei Education Portal ({datetime.now().strftime('%Y-%m-%d %H:%M')})"
            subprocess.run(["git", "commit", "-m", msg], cwd=str(wt), check=True)
            subprocess.run(["git", "push", "origin", "HEAD:gh-pages"], cwd=str(wt), check=True)
        return True
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=str(ROOT), check=False)


def run_weekly_loop(deploy: bool = False) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(f"=== PMO WEEKLY LOOP ({datetime.now().strftime('%d/%m/%Y %H:%M')}) ===")

    res = subprocess.run([sys.executable, "-m", "pmo", "pipeline", "--refresh", "--fast"], cwd=str(ROOT))
    if res.returncode != 0:
        print("❌ Pipeline/Gate FAIL — Dừng xuất bản để bảo vệ chất lượng dữ liệu.")
        return res.returncode

    if deploy:
        ok = deploy_portal_to_gh_pages()
        print(f"{'✅' if ok else '⚠️'} GitHub Pages deploy: {'thành công' if ok else 'không thành công'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_weekly_loop(deploy="--deploy" in sys.argv))
