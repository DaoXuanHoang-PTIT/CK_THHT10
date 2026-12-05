"""Phien ban B - Finance Service B (Dich vu dich).

Tu so huu quy tac tinh hoc phi (tinh tu don gia, phi thuc hanh, mien giam),
dam bao idempotent nguyen tu theo eventId va ho tro mo phong doi schema noi bo (v1 <-> v2)
cung do tre phan hoi (delay_sec) va endpoint /admin/delay.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DATA_PATH = PROJECT_ROOT / "data" / "mock_enrollments.json"


class FinanceBState:
    def __init__(self, schema_mode: str = "v1", delay_sec: float = 0.0) -> None:
        self.schema_mode = schema_mode
        self.delay_sec = delay_sec
        self.lock = threading.Lock()
        self.invoices_by_event: dict[str, dict[str, Any]] = {}
        self.received_count: dict[str, int] = {}
        self.fingerprints: dict[str, str] = {}
        with DATA_PATH.open("r", encoding="utf-8") as f:
            self.pricing = json.load(f)["finance_pricing_policy"]


def create_finance_b_server(
    host: str = "127.0.0.1",
    port: int = 8202,
    schema_mode: str = "v1",
    delay_sec: float = 0.0,
    verbose: bool = True,
) -> tuple[ThreadingHTTPServer, FinanceBState]:
    state = FinanceBState(schema_mode=schema_mode, delay_sec=delay_sec)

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
            if urlparse(self.path).path == "/health":
                self._send_json(
                    200,
                    {
                        "status": "UP",
                        "service": "FinanceB",
                        "schema_mode": state.schema_mode,
                        "delay_sec": state.delay_sec,
                    },
                )
                return
            self._send_json(404, {"error": "NOT_FOUND"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/admin/delay":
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

            if parsed.path != "/finance/internal/bill":
                self._send_json(404, {"error": "ENDPOINT_NOT_FOUND"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8", errors="replace"))
            except json.JSONDecodeError as exc:
                self._send_json(400, {"error": "INVALID_JSON", "message": str(exc)})
                return

            if state.delay_sec > 0:
                time.sleep(state.delay_sec)

            if state.schema_mode == "v1":
                required = ("eventId", "studentId", "programType", "discountCode", "courses")
                missing = [k for k in required if k not in payload]
                if missing:
                    self._send_json(
                        400,
                        {
                            "error": "INTERNAL_SCHEMA_MISMATCH",
                            "schema": "v1",
                            "missing": missing,
                        },
                    )
                    return
                tx_id = payload["eventId"]
                student_id = payload["studentId"]
                program_type = payload["programType"]
                discount_code = payload["discountCode"]
                course_items = [
                    {"code": c.get("courseCode"), "credits": int(c["credits"]), "has_lab": bool(c["hasLab"])}
                    for c in payload["courses"]
                ]
            else:
                required_v2 = ("tx_ref", "learner_code", "study_track", "waiver_code", "subjects")
                missing = [k for k in required_v2 if k not in payload]
                if missing:
                    self._send_json(
                        400,
                        {
                            "error": "INTERNAL_SCHEMA_MISMATCH",
                            "schema": "v2",
                            "missing": missing,
                        },
                    )
                    return
                tx_id = payload["tx_ref"]
                student_id = payload["learner_code"]
                program_type = payload["study_track"]
                discount_code = payload["waiver_code"]
                course_items = [
                    {"code": s.get("code"), "credits": int(s["credit_units"]), "has_lab": bool(s["practice_lab"])}
                    for s in payload["subjects"]
                ]

            if program_type not in state.pricing["price_per_credit"]:
                self._send_json(
                    400,
                    {
                        "error": "UNKNOWN_PROGRAM_TYPE",
                        "message": f"He dao tao '{program_type}' khong ton tai trong bang gia Finance.",
                    },
                )
                return

            if discount_code not in state.pricing["discount_rates"]:
                self._send_json(
                    400,
                    {
                        "error": "UNKNOWN_DISCOUNT_CODE",
                        "message": f"Ma mien giam '{discount_code}' khong ton tai trong chinh sach Finance.",
                    },
                )
                return

            price = int(state.pricing["price_per_credit"][program_type])
            lab_unit = int(state.pricing["lab_fee_per_course"])
            discount_rate = float(state.pricing["discount_rates"][discount_code])

            base_tuition = sum(item["credits"] * price for item in course_items)
            lab_fee = sum(lab_unit for item in course_items if item["has_lab"])
            discount_amount = int(round(base_tuition * discount_rate))
            final_tuition = base_tuition - discount_amount + lab_fee

            fingerprint = json.dumps([student_id, program_type, discount_code, course_items], sort_keys=True)

            with state.lock:
                state.received_count[tx_id] = state.received_count.get(tx_id, 0) + 1
                existing_invoice = state.invoices_by_event.get(tx_id)
                if existing_invoice is not None and state.fingerprints[tx_id] != fingerprint:
                    self._send_json(409, {"error": "EVENT_ID_CONFLICT", "eventId": tx_id})
                    return
                if existing_invoice is not None:
                    resp_status = "IDEMPOTENT_OK"
                    resp_invoice = existing_invoice
                else:
                    invoice = {
                        "invoiceId": f"INV-B-{tx_id}",
                        "eventId": tx_id,
                        "studentId": student_id,
                        "programType": program_type,
                        "baseTuition": base_tuition,
                        "labFee": lab_fee,
                        "discountAmount": discount_amount,
                        "finalTuition": final_tuition,
                        "currency": "VND",
                        "internalSchemaUsed": state.schema_mode,
                    }
                    state.invoices_by_event[tx_id] = invoice
                    state.fingerprints[tx_id] = fingerprint
                    resp_status = "BILLED"
                    resp_invoice = invoice

            self._send_json(200, {"status": resp_status, **resp_invoice})

    class ConcurrentThreadingHTTPServer(ThreadingHTTPServer):
        request_queue_size = 64

    return ConcurrentThreadingHTTPServer((host, port), Handler), state


def main() -> None:
    parser = argparse.ArgumentParser(description="Phien ban B - Finance Service B")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8202)
    parser.add_argument("--schema-mode", choices=["v1", "v2"], default="v1")
    parser.add_argument("--delay", type=float, default=0.0)
    args = parser.parse_args()

    srv, _ = create_finance_b_server(
        host=args.host,
        port=args.port,
        schema_mode=args.schema_mode,
        delay_sec=args.delay,
        verbose=True,
    )
    print(
        f"[Finance B] Dang chay tai http://{args.host}:{args.port}/finance/internal/bill "
        f"(schema={args.schema_mode}, delay={args.delay}s)"
    )
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    main()