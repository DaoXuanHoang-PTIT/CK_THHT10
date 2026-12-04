"""Phien ban B - Middleware Broker (Outbox Queue + Retry + Dead-Letter).

Cung cap hang doi luu tru ben vung (SQLite) giua Academic B va Finance Adapter:
- Kiem tra Canonical Contract v1 khi tiep nhan su kien (POST /events/enrollment).
- Tra HTTP 202 Accepted ngay lap tuc (giam Temporal Coupling).
- Worker nen gui sang Finance Adapter; neu Finance cham hoac offline, su kien duoc
  giu lai hang doi (RETRY_PENDING) va tu dong gui lai khi Finance san sang (Eventual Consistency).
- Ho tro Dead-Letter Queue (DEAD_LETTER) khi vuot qua so lan thu hoac loi hop dong vinh vien.
"""

from __future__ import annotations

import argparse
import json
import socket
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "version_b_config.json"


def validate_canonical_event(event: dict[str, Any]) -> list[str]:
    """Kiem tra hop dong Canonical Message Contract v1."""
    errors: list[str] = []
    if event.get("schemaVersion") != "1.0":
        errors.append("schemaVersion phai la '1.0'")
    for req in ("eventId", "studentId", "studentName", "programType", "discountCode", "semester"):
        if not isinstance(event.get(req), str) or not event[req].strip():
            errors.append(f"Thieu hoac rong truong '{req}'")
    if event.get("programType") not in ("CHINH_QUY", "CHAT_LUONG_CAO"):
        errors.append("programType khong hop le")
    courses = event.get("courses")
    if not isinstance(courses, list) or len(courses) == 0:
        errors.append("courses phai la danh sach co it nhat 1 hoc phan")
    else:
        for idx, c in enumerate(courses):
            if not isinstance(c, dict) or not c.get("courseCode"):
                errors.append(f"courses[{idx}] thieu courseCode")
            if not isinstance(c.get("credits"), int) or c["credits"] <= 0:
                errors.append(f"courses[{idx}].credits phai la so nguyen duong")
            if not isinstance(c.get("hasLab"), bool):
                errors.append(f"courses[{idx}].hasLab phai la boolean")
    return errors


class PersistentEventQueue:
    """Hang doi ben vung tren SQLite cho Middleware Broker."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT DEFAULT '',
                    result_json TEXT DEFAULT '',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            self.conn.commit()

    def enqueue(self, event: dict[str, Any]) -> tuple[str, bool]:
        """Dua su kien vao hang doi (idempotent theo eventId)."""
        event_id = event["eventId"]
        now = time.time()
        with self.lock:
            existing = self.conn.execute(
                "SELECT status FROM events WHERE event_id = ?", (event_id,)
            ).fetchone()
            if existing is not None:
                return str(existing["status"]), False
            self.conn.execute(
                """
                INSERT INTO events (event_id, payload_json, status, attempts, created_at, updated_at)
                VALUES (?, ?, 'QUEUED', 0, ?, ?)
                """,
                (event_id, json.dumps(event, ensure_ascii=False), now, now),
            )
            self.conn.commit()
            return "QUEUED", True

    def fetch_pending(self) -> list[dict[str, Any]]:
        with self.lock:
            rows = self.conn.execute(
                """
                SELECT event_id, payload_json, status, attempts
                FROM events
                WHERE status IN ('QUEUED', 'RETRY_PENDING')
                ORDER BY created_at ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_delivered(self, event_id: str, attempts: int, result: dict[str, Any]) -> None:
        with self.lock:
            self.conn.execute(
                """
                UPDATE events
                SET status = 'DELIVERED', attempts = ?, last_error = '', result_json = ?, updated_at = ?
                WHERE event_id = ?
                """,
                (attempts, json.dumps(result, ensure_ascii=False), time.time(), event_id),
            )
            self.conn.commit()

    def mark_retry_or_dead(
        self, event_id: str, attempts: int, error: str, max_retries: int
    ) -> str:
        new_status = "DEAD_LETTER" if attempts >= max_retries else "RETRY_PENDING"
        with self.lock:
            self.conn.execute(
                """
                UPDATE events
                SET status = ?, attempts = ?, last_error = ?, updated_at = ?
                WHERE event_id = ?
                """,
                (new_status, attempts, error, time.time(), event_id),
            )
            self.conn.commit()
        return new_status

    def get_status(self, event_id: str | None = None) -> list[dict[str, Any]]:
        with self.lock:
            if event_id:
                rows = self.conn.execute(
                    "SELECT * FROM events WHERE event_id = ?", (event_id,)
                ).fetchall()
            else:
                rows = self.conn.execute("SELECT * FROM events ORDER BY created_at ASC").fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["result"] = json.loads(d["result_json"]) if d["result_json"] else None
                del d["result_json"]
                del d["payload_json"]
                out.append(d)
            return out

    def close(self) -> None:
        with self.lock:
            self.conn.close()


class MiddlewareRuntime:
    def __init__(
        self, config_path: Path = DEFAULT_CONFIG_PATH, db_path: str = ":memory:"
    ) -> None:
        self.config_path = config_path
        self.override: dict[str, Any] = {}
        self._last_cfg: dict[str, Any] = {}
        self.queue = PersistentEventQueue(db_path=db_path)
        self.stop_event = threading.Event()
        self.worker_thread: threading.Thread | None = None

    def get_cfg(self) -> dict[str, Any]:
        for _ in range(3):
            try:
                with self.config_path.open("r", encoding="utf-8") as f:
                    cfg = json.load(f)["middleware"]
                cfg.update(self.override)
                self._last_cfg = cfg
                return cfg
            except (json.JSONDecodeError, OSError, KeyError):
                time.sleep(0.02)
        if self._last_cfg:
            return dict(self._last_cfg)
        return {"adapter_url": "", "delivery_timeout_sec": 1.0, "retry_interval_sec": 0.3, "max_retries": 5}

    def _deliver_one(self, row: dict[str, Any]) -> None:
        cfg = self.get_cfg()
        adapter_url = cfg.get("adapter_url", "")
        if not adapter_url:
            return
        timeout_sec = float(cfg.get("delivery_timeout_sec", 1.0))
        max_retries = int(cfg.get("max_retries", 5))
        attempts = int(row["attempts"]) + 1
        event_id = row["event_id"]

        req = urllib.request.Request(
            adapter_url,
            data=row["payload_json"].encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                self.queue.mark_delivered(event_id, attempts, result)
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", errors="replace")
            if err.code == 400:
                # Loi schema/du lieu vinh vien -> dua thang vao Dead Letter
                self.queue.mark_retry_or_dead(
                    event_id, max_retries, f"HTTP 400: {detail}", max_retries
                )
            else:
                self.queue.mark_retry_or_dead(
                    event_id, attempts, f"HTTP {err.code}: {detail}", max_retries
                )
        except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError) as net_err:
            self.queue.mark_retry_or_dead(
                event_id, attempts, f"Delivery error: {net_err}", max_retries
            )

    def _worker_loop(self) -> None:
        while not self.stop_event.is_set():
            pending = self.queue.fetch_pending()
            for row in pending:
                if self.stop_event.is_set():
                    break
                self._deliver_one(row)
            interval = float(self.get_cfg().get("retry_interval_sec", 0.3))
            self.stop_event.wait(interval)

    def start_worker(self) -> None:
        if self.worker_thread is None or not self.worker_thread.is_alive():
            self.stop_event.clear()
            self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
            self.worker_thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.worker_thread is not None:
            self.worker_thread.join(timeout=2.0)
        self.queue.close()


def create_middleware_server(
    host: str = "127.0.0.1",
    port: int = 8200,
    config_path: Path = DEFAULT_CONFIG_PATH,
    db_path: str = ":memory:",
    verbose: bool = True,
) -> tuple[ThreadingHTTPServer, MiddlewareRuntime]:
    runtime = MiddlewareRuntime(config_path=config_path, db_path=db_path)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            if verbose:
                super().log_message(format, *args)

        def _send_json(self, status: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/health":
                self._send_json(200, {"status": "UP", "service": "MiddlewareBroker", **runtime.get_cfg()})
                return
            if parsed.path == "/events/status":
                qs = parse_qs(parsed.query)
                eid = qs.get("eventId", [None])[0]
                self._send_json(200, {"events": runtime.queue.get_status(eid)})
                return
            self._send_json(404, {"error": "NOT_FOUND"})

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/events/enrollment":
                self._send_json(404, {"error": "ENDPOINT_NOT_FOUND"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            try:
                event = json.loads(self.rfile.read(length).decode("utf-8", errors="replace"))
            except json.JSONDecodeError as exc:
                self._send_json(400, {"error": "INVALID_JSON", "message": str(exc)})
                return

            errors = validate_canonical_event(event)
            if errors:
                self._send_json(
                    400,
                    {"error": "CONTRACT_VIOLATION", "contract": "AcademicEnrollmentEvent_v1", "details": errors},
                )
                return

            status, created = runtime.queue.enqueue(event)
            self._send_json(
                202,
                {
                    "accepted": True,
                    "eventId": event["eventId"],
                    "status": status,
                    "created": created,
                    "consistency": "EVENTUAL",
                },
            )

    runtime.start_worker()
    server = ThreadingHTTPServer((host, port), Handler)
    return server, runtime


def main() -> None:
    parser = argparse.ArgumentParser(description="Phien ban B - Middleware Broker")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    parser.add_argument("--db", default=str(PROJECT_ROOT / "data" / "middleware_queue.db"))
    args = parser.parse_args()

    cfg_path = Path(args.config)
    with cfg_path.open("r", encoding="utf-8") as f:
        cfg = json.load(f)["middleware"]

    srv, runtime = create_middleware_server(
        host=cfg["host"],
        port=int(cfg["port"]),
        config_path=cfg_path,
        db_path=args.db,
        verbose=True,
    )
    print(
        f"[Middleware] Dang chay tai http://{cfg['host']}:{cfg['port']}/events/enrollment "
        f"-> Adapter: {cfg['adapter_url']}"
    )
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        runtime.stop()
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    main()
