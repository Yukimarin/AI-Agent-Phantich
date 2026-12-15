# -*- coding: utf-8 -*-
"""Thin CLI entrypoint for modular pmo.reports package (replaces 241KB monolith)."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pmo.reports import (
    build_report1_data,
    build_report2_data,
    build_report3_data,
    build_report4_data,
    run_all,
)

if __name__ == "__main__":
    run_all()
    print("✅ Built all 4 modular QLĐT reports via pmo.reports")
