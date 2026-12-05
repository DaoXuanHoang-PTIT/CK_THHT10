"""Minh hoa phat lai su kien trong DEAD_LETTER bang POST /events/replay va GET /events/status."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from version_b_loose.academic_b import get_enrollment_status, submit_enrollment_loose
from version_b_loose.finance_adapter import create_adapter_server
from version_b_loose.finance_b import create_finance_b_server
from version_b_loose.middleware_broker import create_middleware_server


def main() -> None:
    with (PROJECT_ROOT / "data" / "mock_enrollments.json").open("r", encoding="utf-8") as f:
        sample = json.load(f)["sample_enrollments"][0]

    with tempfile.TemporaryDirectory() as td:
        cfg_path = Path(td) / "cfg.json"
        fin_b, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
        threading.Thread(target=fin_b.serve_forever, daemon=True).start()
        cfg = {
            "academic_b": {"middleware_url": "", "status_url": "", "request_timeout_sec": 1.5},
            "middleware": {
                "host": "127.0.0.1",
                "port": 0,
                "adapter_url": "",
                "delivery_timeout_sec": 0.6,
                "retry_interval_sec": 0.1,
                "backoff_multiplier": 1.0,
                "backoff_max_sec": 10.0,
                "max_retries": 5,
            },
            "adapter": {
                "host": "127.0.0.1",
                "port": 0,
                "finance_url": f"http://127.0.0.1:{fin_b.server_address[1]}/finance/internal/bill",
                "target_internal_schema": "v1",
                "request_timeout_sec": 0.4,
            },
        }
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        adp, _ = create_adapter_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
        threading.Thread(target=adp.serve_forever, daemon=True).start()
        cfg["middleware"]["adapter_url"] = f"http://127.0.0.1:{adp.server_address[1]}/adapter/charge"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        mw, mw_rt = create_middleware_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
        threading.Thread(target=mw.serve_forever, daemon=True).start()
        mw_port = mw.server_address[1]
        cfg["academic_b"]["middleware_url"] = f"http://127.0.0.1:{mw_port}/events/enrollment"
        cfg["academic_b"]["status_url"] = f"http://127.0.0.1:{mw_port}/events/status"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        try:
            submit_enrollment_loose({**sample, "eventId": "EVT-REPLAY-01"}, config_path=cfg_path)
            while get_enrollment_status("EVT-REPLAY-01", config_path=cfg_path)["status"] != "DEAD_LETTER":
                time.sleep(0.05)

            print("=== 1. TRUOC KHI PHAT LAI (GET /events/status?eventId=EVT-REPLAY-01) ===")
            print(json.dumps(get_enrollment_status("EVT-REPLAY-01", config_path=cfg_path), indent=2, ensure_ascii=False))

            print("\n=== 2. SUA ADAPTER SANG v2 & GOI POST /events/replay?eventId=EVT-REPLAY-01 ===")
            cfg["adapter"]["target_internal_schema"] = "v2"
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
            req = urllib.request.Request(
                f"http://127.0.0.1:{mw_port}/events/replay?eventId=EVT-REPLAY-01",
                data=b"",
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2.0) as r:
                print(json.dumps(json.loads(r.read().decode("utf-8")), indent=2, ensure_ascii=False))

            while get_enrollment_status("EVT-REPLAY-01", config_path=cfg_path)["status"] != "DELIVERED":
                time.sleep(0.05)

            print("\n=== 3. SAU KHI PHAT LAI (GET /events/status?eventId=EVT-REPLAY-01) ===")
            print(json.dumps(get_enrollment_status("EVT-REPLAY-01", config_path=cfg_path), indent=2, ensure_ascii=False))
        finally:
            mw_rt.stop(); mw.shutdown(); mw.server_close()
            adp.shutdown(); adp.server_close()
            fin_b.shutdown(); fin_b.server_close()


if __name__ == "__main__":
    main()
