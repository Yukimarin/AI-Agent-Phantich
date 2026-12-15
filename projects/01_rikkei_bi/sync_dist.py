"""Đồng bộ trọn bộ Dự án con 1 (Visual BI Suite + live_data.json) vào `projects/01_rikkei_bi/dist/`."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sync_bi_dist() -> list[Path]:
    spec = importlib.util.spec_from_file_location(
        "build_bi_suite", ROOT / "projects" / "01_rikkei_bi" / "build_bi_suite.py"
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    outs = mod.build_bi_suite()
    return list(outs.values())


if __name__ == "__main__":
    files = sync_bi_dist()
    print(f"OK synced {len(files)} Visual BI files -> {ROOT / 'projects' / '01_rikkei_bi' / 'dist'}")
