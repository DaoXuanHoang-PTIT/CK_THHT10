"""Script tai lap du lieu chuyen doi Adapter (v1 -> v2) va trang thai hang doi Middleware.

Dung de kiem chung va chup Anh minh chung 3 (tai lap duoc tu repo sach).
"""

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

from version_b_loose.academic_b import build_canonical_event, get_enrollment_status, submit_enrollment_loose
from version_b_loose.finance_adapter import create_adapter_server, transform_canonical_to_internal
from version_b_loose.finance_b import create_finance_b_server
from version_b_loose.middleware_broker import create_middleware_server


def main() -> None:
    with (PROJECT_ROOT / "data" / "mock_enrollments.json").open("r", encoding="utf-8") as f:
        sample = json.load(f)["sample_enrollments"][0]

    canonical = build_canonical_event(sample)
    internal_v2 = transform_canonical_to_internal(canonical, "v2")

    print("=== 1. CHUYEN DOI DU LIEU TAI FINANCE ADAPTER (Canonical v1 -> Internal v2) ===")
    print("Canonical v1 (Academic B phat):")
    print(
        json.dumps(
            {
                "eventId": canonical["eventId"],
                "studentId": canonical["studentId"],
                "courses": canonical["courses"],
            },
            ensure_ascii=False,
        )
    )
    print("Internal v2 (Finance B nhan):")
    print(json.dumps(internal_v2, ensure_ascii=False))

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
                "delivery_timeout_sec": 0.5,
                "retry_interval_sec": 0.1,
                "backoff_multiplier": 1.0,
                "backoff_max_sec": 10.0,
                "max_retries": 5,
            },
            "adapter": {
                "host": "127.0.0.1",
                "port": 0,
                "finance_url": f"http://127.0.0.1:{fin_b.server_address[1]}/finance/internal/bill",
                "target_internal_schema": "v2",
                "request_timeout_sec": 0.4,
            },
            "finance_b": {"host": "127.0.0.1", "port": fin_b.server_address[1]},
        }
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        adp, _ = create_adapter_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
        threading.Thread(target=adp.serve_forever, daemon=True).start()
        cfg["middleware"]["adapter_url"] = f"http://127.0.0.1:{adp.server_address[1]}/adapter/charge"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        mw, mw_rt = create_middleware_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
        threading.Thread(target=mw.serve_forever, daemon=True).start()
        cfg["academic_b"]["middleware_url"] = f"http://127.0.0.1:{mw.server_address[1]}/events/enrollment"
        cfg["academic_b"]["status_url"] = f"http://127.0.0.1:{mw.server_address[1]}/events/status"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        try:
            submit_enrollment_loose(sample, config_path=cfg_path)
            deadline = time.time() + 3.0
            while time.time() < deadline:
                if get_enrollment_status(sample["eventId"], config_path=cfg_path)["status"] == "DELIVERED":
                    break
                time.sleep(0.05)

            # Tao 1 ca DEAD_LETTER do lech schema Adapter (v1 -> Finance v2)
            cfg["adapter"]["target_internal_schema"] = "v1"
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
            submit_enrollment_loose({**sample, "eventId": "EVT-DLQ-DEMO"}, config_path=cfg_path)
            deadline = time.time() + 3.0
            while time.time() < deadline:
                if get_enrollment_status("EVT-DLQ-DEMO", config_path=cfg_path)["status"] == "DEAD_LETTER":
                    break
                time.sleep(0.05)

            with urllib.request.urlopen(
                f"http://127.0.0.1:{mw.server_address[1]}/events/status", timeout=2.0
            ) as r:
                status_json = json.loads(r.read().decode("utf-8"))
            print("\n=== 2. TRUY VAN HANG DOI MIDDLEWARE (GET /events/status) ===")
            print(json.dumps(status_json, indent=2, ensure_ascii=False))
        finally:
            mw_rt.stop()
            mw.shutdown()
            mw.server_close()
            adp.shutdown()
            adp.server_close()
            fin_b.shutdown()
            fin_b.server_close()


if __name__ == "__main__":
    main()
