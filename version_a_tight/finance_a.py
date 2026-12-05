"""Phien ban A - Finance Service A (Tight Coupling).

Nhan truc tiep HTTP POST /api/v1/tuition/charge voi schema noi bo co dinh.
Ho tro thay doi schema_mode (v1 -> v2) va delay_sec de mo phong cac tinh huong
thay doi cau truc du lieu va do tre phan hoi.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DATA_PATH = PROJECT_ROOT / "data" / "mock_enrollments.json"


class FinanceAState:
    def __init__(self, schema_mode: str = "v1", delay_sec: float = 0.0) -> None:
        self.schema_mode = schema_mode
        self.delay_sec = delay_sec
        self.received_charges: list[dict[str, Any]] = []
        with DATA_PATH.open("r", encoding="utf-8") as f:
            self.pricing = json.load(f)["finance_pricing_policy"]


def create_finance_a_server(
    host: str = "127.0.0.1",
    port: int = 8101,
    schema_mode: str = "v1",
    delay_sec: float = 0.0,
    verbose: bool = True,
) -> tuple[ThreadingHTTPServer, FinanceAState]:
    state = FinanceAState(schema_mode=schema_mode, delay_sec=delay_sec)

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
            path = urlparse(self.path).path
            if path == "/health":
                self._send_json(
                    200,
                    {
                        "status": "UP",
                        "service": "FinanceA",
                        "schema_mode": state.schema_mode,
                        "delay_sec": state.delay_sec,
                    },
                )
                return
            self._send_json(404, {"error": "NOT_FOUND"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/admin/delay":
                qs = parse_qs(parsed.query)
                sec_raw = qs.get("sec", [""])[0]
                try:
                    sec_val = float(sec_raw)
                    if sec_val < 0:
                        raise ValueError("sec must be >= 0")
                except ValueError:
                    self._send_json(400, {"error": "INVALID_DELAY", "message": "Tham so sec khong hop le"})
                    return
                state.delay_sec = sec_val
                self._send_json(200, {"status": "UPDATED", "delay_sec": state.delay_sec})
                return

            if path != "/api/v1/tuition/charge":
                self._send_json(404, {"error": "ENDPOINT_NOT_FOUND", "path": path})
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8", errors="replace")
            try:
                payload = json.loads(raw_body)
            except json.JSONDecodeError as exc:
                self._send_json(400, {"error": "INVALID_JSON", "message": str(exc)})
                return

            if state.delay_sec > 0:
                time.sleep(state.delay_sec)

            if state.schema_mode == "v1":
                required = ("ma_sv", "ho_ten", "so_tin_chi", "he_dao_tao", "tong_tien_tu_tinh")
                missing = [k for k in required if k not in payload]
                if missing:
                    self._send_json(
                        400,
                        {
                            "error": "SCHEMA_MISMATCH",
                            "expected_schema": "v1",
                            "message": f"Thieu truong bat buoc theo schema v1: {missing}",
                        },
                    )
                    return
                student_id = payload["ma_sv"]
                charged = int(payload["tong_tien_tu_tinh"])
            else:
                # Schema v2: Finance doi ma_sv -> student_code va so_tin_chi -> course_items
                required_v2 = ("student_code", "full_name", "course_items", "program_type")
                missing = [k for k in required_v2 if k not in payload]
                if missing:
                    self._send_json(
                        400,
                        {
                            "error": "SCHEMA_MISMATCH",
                            "expected_schema": "v2",
                            "message": (
                                "Finance A da nang cap schema v2 (doi 'ma_sv' -> 'student_code', "
                                f"'so_tin_chi' -> 'course_items'). Thieu: {missing}"
                            ),
                        },
                    )
                    return
                student_id = payload["student_code"]
                price = int(state.pricing["price_per_credit"].get(payload["program_type"], 480000))
                charged = sum(int(c["credits"]) * price for c in payload["course_items"])

            record = {
                "invoiceId": f"INV-A-{uuid.uuid4().hex[:8].upper()}",
                "studentId": student_id,
                "chargedAmount": charged,
                "schemaMode": state.schema_mode,
            }
            state.received_charges.append(record)
            self._send_json(200, {"status": "CHARGED", **record})

    server = ThreadingHTTPServer((host, port), Handler)
    return server, state


def main() -> None:
    parser = argparse.ArgumentParser(description="Phien ban A - Finance Service (Tight Coupling)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8101)
    parser.add_argument("--schema-mode", choices=["v1", "v2"], default="v1")
    parser.add_argument("--delay", type=float, default=0.0)
    args = parser.parse_args()

    srv, _ = create_finance_a_server(
        host=args.host,
        port=args.port,
        schema_mode=args.schema_mode,
        delay_sec=args.delay,
        verbose=True,
    )
    print(
        f"[Finance A] Dang chay tai http://{args.host}:{args.port}/api/v1/tuition/charge "
        f"(schema={args.schema_mode}, delay={args.delay}s)"
    )
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    main()
