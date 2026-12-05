"""Phien ban B - Finance Adapter (Anti-Corruption Layer).

Nhan thong diep theo hop dong chuan (Canonical Contract v1) va chuyen doi sang
dinh dang noi bo cua Finance B (v1 hoac v2) dua tren cau hinh ngoai ma nguon.
Nho Adapter nay, khi Finance B thay doi schema hoac port, Academic B khong phai sua.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from version_b_loose.middleware_broker import validate_canonical_event

DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "version_b_config.json"


def transform_canonical_to_internal(
    event: dict[str, Any], target_schema: str
) -> dict[str, Any]:
    """Anh xa Canonical Event v1 -> Internal Schema cua Finance B."""
    if target_schema == "v1":
        return {
            "eventId": event["eventId"],
            "studentId": event["studentId"],
            "programType": event["programType"],
            "discountCode": event["discountCode"],
            "courses": event["courses"],
        }
    if target_schema == "v2":
        return {
            "tx_ref": event["eventId"],
            "learner_code": event["studentId"],
            "study_track": event["programType"],
            "waiver_code": event["discountCode"],
            "subjects": [
                {
                    "code": c["courseCode"],
                    "credit_units": int(c["credits"]),
                    "practice_lab": bool(c["hasLab"]),
                }
                for c in event["courses"]
            ],
        }
    raise ValueError(f"Khong ho tro target_internal_schema: {target_schema}")


class AdapterConfigRef:
    """Tham chieu cau hinh dong cho phep cap nhat khong can sua code."""

    def __init__(self, config_path: Path = DEFAULT_CONFIG_PATH) -> None:
        self.config_path = config_path
        self.override: dict[str, Any] = {}
        self._last_cfg: dict[str, Any] = {}

    def get_adapter_cfg(self) -> dict[str, Any]:
        for _ in range(3):
            try:
                with self.config_path.open("r", encoding="utf-8") as f:
                    cfg = json.load(f)["adapter"]
                cfg.update(self.override)
                self._last_cfg = cfg
                return cfg
            except (json.JSONDecodeError, OSError, KeyError):
                time.sleep(0.02)
        return dict(self._last_cfg)


def create_adapter_server(
    host: str = "127.0.0.1",
    port: int = 8201,
    config_path: Path = DEFAULT_CONFIG_PATH,
    verbose: bool = True,
) -> tuple[ThreadingHTTPServer, AdapterConfigRef]:
    cfg_ref = AdapterConfigRef(config_path=config_path)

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
                self._send_json(200, {"status": "UP", "service": "FinanceAdapter", **cfg_ref.get_adapter_cfg()})
                return
            self._send_json(404, {"error": "NOT_FOUND"})

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/adapter/charge":
                self._send_json(404, {"error": "ENDPOINT_NOT_FOUND"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            try:
                canonical_event = json.loads(self.rfile.read(length).decode("utf-8", errors="replace"))
            except json.JSONDecodeError as exc:
                self._send_json(400, {"error": "INVALID_JSON", "message": str(exc)})
                return

            errors = validate_canonical_event(canonical_event)
            if errors:
                self._send_json(400, {"error": "CONTRACT_VIOLATION", "details": errors})
                return

            cfg = cfg_ref.get_adapter_cfg()
            finance_url = cfg["finance_url"]
            target_schema = cfg["target_internal_schema"]
            timeout_sec = float(cfg.get("request_timeout_sec", 1.0))

            try:
                mapped_payload = transform_canonical_to_internal(canonical_event, target_schema)
            except (KeyError, ValueError, TypeError) as exc:
                self._send_json(400, {"error": "CANONICAL_MAPPING_ERROR", "message": str(exc)})
                return

            req = urllib.request.Request(
                finance_url,
                data=json.dumps(mapped_payload).encode("utf-8"),
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                    resp_data = json.loads(resp.read().decode("utf-8"))
                    self._send_json(resp.status, resp_data)
            except urllib.error.HTTPError as err:
                err_body = err.read().decode("utf-8", errors="replace")
                self._send_json(err.code, {"error": "FINANCE_HTTP_ERROR", "detail": err_body})
            except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError) as net_err:
                self._send_json(
                    503,
                    {"error": "FINANCE_UNAVAILABLE", "message": str(net_err), "target": finance_url},
                )

    return ThreadingHTTPServer((host, port), Handler), cfg_ref


def main() -> None:
    parser = argparse.ArgumentParser(description="Phien ban B - Finance Schema Adapter")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    args = parser.parse_args()

    cfg_path = Path(args.config)
    with cfg_path.open("r", encoding="utf-8") as f:
        cfg = json.load(f)["adapter"]

    srv, _ = create_adapter_server(
        host=cfg["host"],
        port=int(cfg["port"]),
        config_path=cfg_path,
        verbose=True,
    )
    print(
        f"[Finance Adapter] Dang chay tai http://{cfg['host']}:{cfg['port']}/adapter/charge "
        f"-> {cfg['finance_url']} (schema={cfg['target_internal_schema']})"
    )
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    main()