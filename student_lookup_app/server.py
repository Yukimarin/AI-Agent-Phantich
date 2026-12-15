"""Web Server nhẹ cho Cổng Tra cứu Học tập Sinh viên (chỉ dành cho Tư vấn viên).

Hoàn toàn tách biệt khỏi các báo cáo nội bộ QLĐT.
Hỗ trợ làm mới chỉ số Realtime trực tiếp từ LMS AI qua proxy backend nhẹ.
"""
from __future__ import annotations

import json
import mimetypes
import threading
import urllib.parse
import uuid
import webbrowser
from collections import defaultdict
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from pmo.connectors.lms import call_tool as default_lms_call_tool
from pmo.crm import CRM_NOTES_PATH, STUDENTS_360_PATH, excel_exporter, student_builder
from student_lookup_app import BUNDLE_JS_PATH, STATIC_DIR

LmsFetcher = Callable[[str], dict[str, Any]]


def _default_lms_fetcher(course_class_id: str) -> dict[str, Any]:
    return default_lms_call_tool("lms_course_class_statistics", {"courseClassId": course_class_id})


class LookupState:
    """Thread-safe in-memory cache cho tra cứu sinh viên và ghi chú tư vấn viên."""

    def __init__(
        self,
        data_path: Path = STUDENTS_360_PATH,
        notes_path: Path = CRM_NOTES_PATH,
        bundle_path: Path | None = BUNDLE_JS_PATH,
        lms_fetcher: LmsFetcher | None = None,
    ):
        self.data_path = data_path
        self.notes_path = notes_path
        self.bundle_path = bundle_path
        self.lms_fetcher = lms_fetcher or _default_lms_fetcher
        self.lock = threading.Lock()
        self.payload: dict[str, Any] = {}
        self.by_uid: dict[str, dict[str, Any]] = {}
        self.load_data()

    def load_data(self) -> None:
        if not self.data_path.exists():
            payload = student_builder.build_all(self.data_path, bundle_js_path=self.bundle_path)
        else:
            payload = json.loads(self.data_path.read_text(encoding="utf-8"))
        with self.lock:
            self.payload = payload
            self.by_uid = {s["uid"]: s for s in payload.get("students", [])}

    def rebuild(self) -> dict[str, Any]:
        payload = student_builder.build_all(self.data_path, bundle_js_path=self.bundle_path)
        with self.lock:
            self.payload = payload
            self.by_uid = {s["uid"]: s for s in payload.get("students", [])}
        return payload

    def _persist_payload_locked(self) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.data_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.data_path)
        if self.bundle_path is not None:
            student_builder.write_bundle_js(self.payload, self.bundle_path)

    def bootstrap_data(self) -> dict[str, Any]:
        with self.lock:
            slim_students = [
                {
                    "uid": s["uid"],
                    "studentCode": s["studentCode"],
                    "fullName": s["fullName"],
                    "gender": s["gender"],
                    "dob": s["dob"],
                    "phone": s["phone"],
                    "email": s["email"],
                    "campus": s["campus"],
                    "major": s["major"],
                    "cohort": s["cohort"],
                    "cohorts": s["cohorts"],
                    "cohortTag": s["cohortTag"],
                    "mainClass": s["mainClass"],
                    "status": s["status"],
                    "hasLiveLms": bool(s.get("hasLiveLms")),
                    "lastRealtimeRefresh": s.get("lastRealtimeRefresh", ""),
                    "summary": s["summary"],
                    "searchKey": s["searchKey"],
                }
                for s in self.payload.get("students", [])
            ]
            return {
                "generatedAt": self.payload.get("generatedAt", ""),
                "warehousePeriod": self.payload.get("warehousePeriod", ""),
                "warnings": self.payload.get("warnings", []),
                "stats": self.payload.get("stats", {}),
                "students": slim_students,
            }

    def get_student(self, uid: str) -> dict[str, Any] | None:
        with self.lock:
            st = self.by_uid.get(uid)
            if not st:
                return None
            notes = self._read_notes().get(uid, [])
            return {**st, "notes": notes}

    def refresh_student_lms(self, uid: str) -> dict[str, Any]:
        """Gọi LMS AI realtime cho các lớp-môn đang học của 1 sinh viên."""
        with self.lock:
            st = self.by_uid.get(uid)
            if not st:
                raise KeyError("Không tìm thấy sinh viên")
            ccids = list(dict.fromkeys(
                c.get("courseClassId") or ""
                for c in st.get("courses", [])
                if c.get("courseClassId")
            ))
            student_code_up = (st.get("studentCode") or "").strip().upper()
            student_id_str = str(st.get("studentId") or "").strip()

        if not ccids:
            raise ValueError("Sinh viên không có môn đang học trên LMS AI")

        live_by_ccid: dict[str, dict[str, Any]] = {}
        for ccid in ccids:
            live_by_ccid[ccid] = self.lms_fetcher(ccid)

        updated_count = 0
        refreshed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.lock:
            st = self.by_uid.get(uid)
            if not st:
                raise KeyError("Không tìm thấy sinh viên")

            for idx, course in enumerate(st.get("courses", [])):
                ccid = course.get("courseClassId")
                if not ccid or ccid not in live_by_ccid:
                    continue
                payload = live_by_ccid[ccid] or {}
                cc_meta = payload.get("courseClass") or {}
                matched = None
                for item in payload.get("students", []):
                    item_code = (item.get("studentCode") or "").strip().upper()
                    item_id = str(item.get("studentId") or "").strip()
                    if (student_code_up and item_code == student_code_up) or (student_id_str and item_id == student_id_str):
                        matched = item
                        break
                if matched is None:
                    continue

                new_entry = student_builder.parse_lms_course_entry(
                    matched,
                    ccid=ccid,
                    class_id=course.get("classId") or cc_meta.get("classId") or "",
                    class_name=cc_meta.get("className") or course.get("className") or "",
                    course_code=course.get("courseCode") or "",
                    course_name=cc_meta.get("courseName") or course.get("courseName") or "",
                    teacher_name=course.get("teacherName") or "",
                    planned=cc_meta.get("plannedSessions") or course.get("plannedSessions"),
                )
                st["courses"][idx] = new_entry
                updated_count += 1

            student_builder._compute_student_summary(st)
            st["lastRealtimeRefresh"] = refreshed_at

            by_risk: dict[str, int] = defaultdict(int)
            for s in self.payload.get("students", []):
                by_risk[s["summary"]["riskLevel"]] += 1
            self.payload.setdefault("stats", {})["byRisk"] = dict(by_risk)
            self._persist_payload_locked()
            notes = self._read_notes().get(uid, [])
            return {
                "ok": True,
                "updatedCourses": updated_count,
                "refreshedAt": refreshed_at,
                "student": {**st, "notes": notes},
            }

    def _read_notes(self) -> dict[str, list[dict[str, Any]]]:
        if not self.notes_path.exists():
            return {}
        try:
            return json.loads(self.notes_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def _write_notes(self, all_notes: dict[str, list[dict[str, Any]]]) -> None:
        self.notes_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.notes_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(all_notes, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.notes_path)

    def add_note(self, uid: str, author: str, tag: str, content: str) -> list[dict[str, Any]] | None:
        with self.lock:
            if uid not in self.by_uid:
                return None
            all_notes = self._read_notes()
            items = all_notes.setdefault(uid, [])
            items.insert(0, {
                "id": uuid.uuid4().hex[:10],
                "createdAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "author": author.strip() or "Tư vấn viên",
                "tag": tag.strip() or "Tư vấn",
                "content": content.strip(),
            })
            self._write_notes(all_notes)
            return items

    def delete_note(self, uid: str, note_id: str) -> list[dict[str, Any]] | None:
        with self.lock:
            if uid not in self.by_uid:
                return None
            all_notes = self._read_notes()
            items = all_notes.get(uid, [])
            all_notes[uid] = [n for n in items if n.get("id") != note_id]
            self._write_notes(all_notes)
            return all_notes[uid]


def make_handler(state: LookupState) -> type[BaseHTTPRequestHandler]:
    class LookupHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def _send_json(self, code: int, obj: Any) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, path: Path, base_dir: Path) -> None:
            try:
                resolved = path.resolve()
                base_resolved = base_dir.resolve()
                if not resolved.is_relative_to(base_resolved) or not resolved.is_file():
                    self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                    return
            except OSError:
                self.send_error(HTTPStatus.NOT_FOUND, "Invalid path")
                return

            ctype, _ = mimetypes.guess_type(str(resolved))
            if resolved.suffix.lower() == ".html":
                ctype = "text/html; charset=utf-8"
            elif resolved.suffix.lower() == ".js":
                ctype = "application/javascript; charset=utf-8"
            elif not ctype:
                ctype = "application/octet-stream"

            data = resolved.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_xlsx(self, filename: str, data: bytes) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path == "/" or path == "/index.html":
                self._send_file(STATIC_DIR / "index.html", STATIC_DIR)
                return

            if path == "/data/students_bundle.js" and state.bundle_path is not None:
                self._send_file(state.bundle_path, state.bundle_path.parent)
                return

            if path == "/api/bootstrap":
                self._send_json(HTTPStatus.OK, state.bootstrap_data())
                return

            if path.startswith("/api/student/") and path.endswith("/export.xlsx"):
                uid = urllib.parse.unquote(path[len("/api/student/"):-len("/export.xlsx")]).strip("/")
                st = state.get_student(uid)
                if not st:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy sinh viên"})
                    return
                xlsx_bytes = excel_exporter.build_single_student_workbook_bytes(st)
                safe_code = (st.get("studentCode") or uid).replace("/", "_").replace(" ", "_")
                self._send_xlsx(f"Ho_So_Hoc_Vu_{safe_code}.xlsx", xlsx_bytes)
                return

            if path.startswith("/api/student/"):
                uid = urllib.parse.unquote(path[len("/api/student/"):]).strip("/")
                st = state.get_student(uid)
                if not st:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy sinh viên"})
                    return
                self._send_json(HTTPStatus.OK, st)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path == "/api/export-list.xlsx":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                uids = body.get("uids")
                with state.lock:
                    all_st = state.payload.get("students", [])
                    if isinstance(uids, list) and uids:
                        uid_set = set(uids)
                        selected = [s for s in all_st if s.get("uid") in uid_set]
                    else:
                        selected = list(all_st)
                xlsx_bytes = excel_exporter.build_student_list_workbook_bytes(selected)
                self._send_xlsx(f"Thong_Ke_Hoc_Vu_Va_No_Mon_{datetime.now().strftime('%Y%m%d')}.xlsx", xlsx_bytes)
                return

            if path == "/api/sync":
                payload = state.rebuild()
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "generatedAt": payload.get("generatedAt"),
                    "warehousePeriod": payload.get("warehousePeriod"),
                    "stats": payload.get("stats"),
                    "warnings": payload.get("warnings", []),
                })
                return

            if path.startswith("/api/student/") and path.endswith("/refresh-lms"):
                uid = urllib.parse.unquote(path[len("/api/student/"):-len("/refresh-lms")]).strip("/")
                try:
                    res = state.refresh_student_lms(uid)
                    self._send_json(HTTPStatus.OK, res)
                except KeyError as exc:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_GATEWAY, {"error": f"Không thể kết nối LMS AI: {exc}"})
                return

            if path.startswith("/api/student/") and path.endswith("/notes"):
                uid = urllib.parse.unquote(path[len("/api/student/"):-len("/notes")]).strip("/")
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                content = (body.get("content") or "").strip()
                if not content:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Nội dung ghi chú không được để trống"})
                    return
                notes = state.add_note(uid, body.get("author", ""), body.get("tag", ""), content)
                if notes is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy sinh viên"})
                    return
                self._send_json(HTTPStatus.CREATED, {"notes": notes})
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path.startswith("/api/student/") and "/notes/" in path:
                rest = path[len("/api/student/"):]
                uid_enc, _, note_id = rest.partition("/notes/")
                uid = urllib.parse.unquote(uid_enc).strip("/")
                notes = state.delete_note(uid, note_id.strip("/"))
                if notes is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy sinh viên"})
                    return
                self._send_json(HTTPStatus.OK, {"notes": notes})
                return
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    return LookupHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    data_path: Path = STUDENTS_360_PATH,
    notes_path: Path = CRM_NOTES_PATH,
    bundle_path: Path | None = BUNDLE_JS_PATH,
    lms_fetcher: LmsFetcher | None = None,
) -> tuple[ThreadingHTTPServer, LookupState]:
    state = LookupState(
        data_path=data_path,
        notes_path=notes_path,
        bundle_path=bundle_path,
        lms_fetcher=lms_fetcher,
    )
    srv = ThreadingHTTPServer((host, port), make_handler(state))
    return srv, state


def run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True, rebuild: bool = False) -> None:
    if rebuild or not STUDENTS_360_PATH.exists():
        print("▶ Đang đồng bộ dữ liệu Tra cứu Sinh viên (KS24, KS25, KS26)...")
        payload = student_builder.build_all()
        st = payload["stats"]
        print(f"  ✓ Tổng {st['total']} SV: {st['byCohort']} | Warnings: {len(payload.get('warnings', []))}")

    srv, state = create_server(host=host, port=port)
    url = f"http://{host}:{srv.server_address[1]}/"
    print(f"🚀 Cổng Tra cứu Học tập Sinh viên (Tư vấn viên) đang chạy tại: {url}")
    print(f"   Tổng SV: {state.payload.get('stats', {}).get('total', 0)} · Kho LMS: {state.payload.get('warehousePeriod', '')}")
    print("   Nhấn Ctrl+C để dừng server.")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n⏹ Đã dừng server tra cứu.")
    finally:
        srv.server_close()
