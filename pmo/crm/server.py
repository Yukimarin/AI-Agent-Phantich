"""Tương thích ngược cho `pmo.crm.server` — ủy quyền toàn bộ sang `student_lookup_app.server`."""
from __future__ import annotations

from student_lookup_app.server import (
    LookupState as CRMState,
    create_server,
    make_handler,
    run_server,
)

__all__ = ["CRMState", "create_server", "make_handler", "run_server"]
