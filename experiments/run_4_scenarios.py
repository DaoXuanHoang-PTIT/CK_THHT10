"""Thuc nghiem so sanh Phien ban A (Tight Coupling) vs Phien ban B (Loose Coupling)
qua 4 tinh huong thay doi va su co thuc te:
  1. Thay doi dia chi dich (Location Change)
  2. Thay doi cau truc truong du lieu (Data Schema Change)
  3. Do tre phan hoi (Response Latency)
  4. Trang thai Finance (Finance Offline -> Recovery)
  + Minh hoa ngoai le Contract Violation & phan bien "Queue khong mac dinh long".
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

from version_a_tight.academic_a import submit_enrollment_tight
from version_a_tight.finance_a import create_finance_a_server
from version_b_loose.academic_b import submit_enrollment_loose
from version_b_loose.finance_adapter import create_adapter_server
from version_b_loose.finance_b import create_finance_b_server
from version_b_loose.middleware_broker import create_middleware_server


def load_sample_enrollments() -> list[dict]:
    with (PROJECT_ROOT / "data" / "mock_enrollments.json").open("r", encoding="utf-8") as f:
        return json.load(f)["sample_enrollments"]


def wait_event_delivered(status_url: str, event_id: str, timeout: float = 5.0) -> dict | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with urllib.request.urlopen(f"{status_url}?eventId={event_id}", timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        events = data.get("events", [])
        if events and events[0]["status"] == "DELIVERED":
            return events[0]
        time.sleep(0.15)
    with urllib.request.urlopen(f"{status_url}?eventId={event_id}", timeout=2.0) as resp:
        events = json.loads(resp.read().decode("utf-8")).get("events", [])
    return events[0] if events else None


def start_bg(server) -> threading.Thread:
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return t


def run_all_experiments() -> None:
    samples = load_sample_enrollments()
    sv1 = samples[0]  # SV001 - CHINH_QUY
    sv2 = samples[1]  # SV002 - CHAT_LUONG_CAO, HOC_BONG_30

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_cfg = Path(tmpdir) / "version_b_config.json"

        # Khoi tao server Phien ban A & B tren cong dong (port=0)
        fin_a, fin_a_state = create_finance_a_server("127.0.0.1", 0, schema_mode="v1", delay_sec=0.0, verbose=False)
        start_bg(fin_a)
        port_a1 = fin_a.server_address[1]
        url_a1 = f"http://127.0.0.1:{port_a1}/api/v1/tuition/charge"

        fin_b, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", delay_sec=0.0, verbose=False)
        start_bg(fin_b)
        port_b1 = fin_b.server_address[1]

        # Ghi config tam cho Phien ban B (chung minh cau hinh ngoai ma nguon)
        cfg_data = {
            "academic_b": {"middleware_url": "", "status_url": "", "request_timeout_sec": 1.5},
            "middleware": {
                "host": "127.0.0.1",
                "port": 0,
                "adapter_url": "",
                "delivery_timeout_sec": 0.6,
                "retry_interval_sec": 0.15,
                "max_retries": 20,
            },
            "adapter": {
                "host": "127.0.0.1",
                "port": 0,
                "finance_url": f"http://127.0.0.1:{port_b1}/finance/internal/bill",
                "target_internal_schema": "v1",
                "request_timeout_sec": 0.6,
            },
            "finance_b": {"host": "127.0.0.1", "port": port_b1},
        }
        tmp_cfg.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")

        adapter_b, _ = create_adapter_server("127.0.0.1", 0, config_path=tmp_cfg, verbose=False)
        start_bg(adapter_b)
        adapter_port = adapter_b.server_address[1]

        cfg_data["middleware"]["adapter_url"] = f"http://127.0.0.1:{adapter_port}/adapter/charge"
        tmp_cfg.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")

        mw_server, mw_runtime = create_middleware_server("127.0.0.1", 0, config_path=tmp_cfg, verbose=False)
        start_bg(mw_server)
        mw_port = mw_server.server_address[1]
        status_url = f"http://127.0.0.1:{mw_port}/events/status"

        cfg_data["academic_b"]["middleware_url"] = f"http://127.0.0.1:{mw_port}/events/enrollment"
        cfg_data["academic_b"]["status_url"] = status_url
        tmp_cfg.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")

        try:
            print("=" * 74)
            print(" CHU DE 10: THUC NGHIEM TIGHT COUPLING (A) vs LOOSE COUPLING (B)")
            print("=" * 74)

            # 0. Baseline
            print("\n[0. TRANG THAI BINH THUONG - BASELINE & BUSINESS RULE COUPLING]")
            res_a0 = submit_enrollment_tight(sv2, finance_url=url_a1, timeout_sec=1.0)
            res_b0 = submit_enrollment_loose(sv2, config_path=tmp_cfg)
            ev_b0 = wait_event_delivered(status_url, sv2["eventId"])
            print(
                f"  - Phien ban A (SV002): accepted={res_a0['accepted']} | "
                f"so tien Academic A tu tinh sai = {res_a0['finance_response']['chargedAmount']:,} VND "
                f"(thieu he CLC 950k, phi lab, giam 30%)"
            )
            print(
                f"  - Phien ban B (SV002): accepted={res_b0['accepted']} (HTTP {res_b0['http_status']}) -> "
                f"status={ev_b0['status']} | Finance B tu tinh dung = {ev_b0['result']['finalTuition']:,} VND"
            )

            # 1. Location Change
            print("\n[1. TINH HUONG 1: THAY DOI DIA CHI DICH (PORT MIGRATION)]")
            fin_a.shutdown(); fin_a.server_close()
            fin_a_new, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
            start_bg(fin_a_new)
            res_a1 = submit_enrollment_tight(sv1, finance_url=url_a1, timeout_sec=0.5)
            print(f"  - Phien ban A (Academic van goi port cu {port_a1}): accepted={res_a1['accepted']} | {res_a1['error']}")
            fin_a_new.shutdown(); fin_a_new.server_close()

            fin_b.shutdown(); fin_b.server_close()
            fin_b_new, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
            start_bg(fin_b_new)
            port_b2 = fin_b_new.server_address[1]
            cfg_data["adapter"]["finance_url"] = f"http://127.0.0.1:{port_b2}/finance/internal/bill"
            tmp_cfg.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")
            ev1 = {**sv1, "eventId": "EVT-LOC-001"}
            res_b1 = submit_enrollment_loose(ev1, config_path=tmp_cfg)
            ev_b1 = wait_event_delivered(status_url, "EVT-LOC-001")
            print(
                f"  - Phien ban B (doi finance_url trong config sang port {port_b2}, KHONG sua code): "
                f"accepted={res_b1['accepted']} -> status={ev_b1['status']} | invoice={ev_b1['result']['invoiceId']}"
            )

            # 2. Data Schema Change
            print("\n[2. TINH HUONG 2: THAY DOI CAU TRUC TRUONG DU LIEU (SCHEMA v1 -> v2)]")
            fin_a_v2, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
            start_bg(fin_a_v2)
            url_a_v2 = f"http://127.0.0.1:{fin_a_v2.server_address[1]}/api/v1/tuition/charge"
            res_a2 = submit_enrollment_tight(sv1, finance_url=url_a_v2, timeout_sec=1.0)
            print(f"  - Phien ban A (Finance doi ma_sv -> student_code): accepted={res_a2['accepted']} | {res_a2['error']}")
            fin_a_v2.shutdown(); fin_a_v2.server_close()

            fin_b_new.shutdown(); fin_b_new.server_close()
            fin_b_v2, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
            start_bg(fin_b_v2)
            cfg_data["adapter"]["finance_url"] = f"http://127.0.0.1:{fin_b_v2.server_address[1]}/finance/internal/bill"
            cfg_data["adapter"]["target_internal_schema"] = "v2"
            tmp_cfg.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")
            ev2 = {**sv1, "eventId": "EVT-SCHEMA-002"}
            res_b2 = submit_enrollment_loose(ev2, config_path=tmp_cfg)
            ev_b2 = wait_event_delivered(status_url, "EVT-SCHEMA-002")
            print(
                f"  - Phien ban B (Finance doi schema v2, Adapter chuyen doi): accepted={res_b2['accepted']} -> "
                f"status={ev_b2['status']} | internalSchemaUsed={ev_b2['result']['internalSchemaUsed']} | "
                f"finalTuition={ev_b2['result']['finalTuition']:,} VND"
            )

            # 3. Latency
            print("\n[3. TINH HUONG 3: DO TRE PHAN HOI CAO (DELAY = 1.5s > TIMEOUT = 0.6s)]")
            fin_a_slow, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v1", delay_sec=1.5, verbose=False)
            start_bg(fin_a_slow)
            res_a3 = submit_enrollment_tight(
                sv1,
                finance_url=f"http://127.0.0.1:{fin_a_slow.server_address[1]}/api/v1/tuition/charge",
                timeout_sec=0.6,
            )
            print(f"  - Phien ban A (timeout 0.6s, delay 1.5s): accepted={res_a3['accepted']} | {res_a3['error']}")
            fin_a_slow.shutdown(); fin_a_slow.server_close()

            fin_b_v2.shutdown(); fin_b_v2.server_close()
            fin_b_slow, fin_b_slow_state = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", delay_sec=1.5, verbose=False)
            start_bg(fin_b_slow)
            cfg_data["adapter"]["finance_url"] = f"http://127.0.0.1:{fin_b_slow.server_address[1]}/finance/internal/bill"
            tmp_cfg.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")
            ev3 = {**sv1, "eventId": "EVT-LATENCY-003"}
            t0 = time.time()
            res_b3 = submit_enrollment_loose(ev3, config_path=tmp_cfg)
            dt_ms = int((time.time() - t0) * 1000)
            print(
                f"  - Phien ban B khi Finance cham 1.5s: accepted={res_b3['accepted']} (HTTP {res_b3['http_status']} trong {dt_ms}ms)!"
            )
            time.sleep(0.9)
            mid_status = wait_event_delivered(status_url, "EVT-LATENCY-003", timeout=0.2)
            print(f"    -> Trang thai trong Middleware khi Finance van cham: {mid_status['status']} (attempts={mid_status['attempts']})")
            fin_b_slow_state.delay_sec = 0.0  # Finance het nghen
            ev_b3_done = wait_event_delivered(status_url, "EVT-LATENCY-003", timeout=3.0)
            print(f"    -> Sau khi Finance het nghen (Eventual Consistency): {ev_b3_done['status']} | invoice={ev_b3_done['result']['invoiceId']}")
            fin_b_slow.shutdown(); fin_b_slow.server_close()

            # 4. Finance Offline -> Recovery
            print("\n[4. TINH HUONG 4: FINANCE TAT / OFFLINE -> KHOI PHUC LAI]")
            res_a4 = submit_enrollment_tight(sv1, finance_url=url_a1, timeout_sec=0.5)
            print(f"  - Phien ban A khi Finance A tat: accepted={res_a4['accepted']} | {res_a4['error']}")

            ev4 = {**samples[2], "eventId": "EVT-OFFLINE-004"}
            res_b4 = submit_enrollment_loose(ev4, config_path=tmp_cfg)
            time.sleep(0.7)
            during_down = wait_event_delivered(status_url, "EVT-OFFLINE-004", timeout=0.1)
            print(
                f"  - Phien ban B khi Finance B tat: accepted={res_b4['accepted']} (HTTP {res_b4['http_status']}) | "
                f"queue_status={during_down['status']} (attempts={during_down['attempts']})"
            )
            fin_b_back, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", delay_sec=0.0, verbose=False)
            start_bg(fin_b_back)
            cfg_data["adapter"]["finance_url"] = f"http://127.0.0.1:{fin_b_back.server_address[1]}/finance/internal/bill"
            tmp_cfg.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")
            recovered = wait_event_delivered(status_url, "EVT-OFFLINE-004", timeout=3.0)
            print(
                f"  - Sau khi Finance B bat lai: queue_status={recovered['status']} | "
                f"invoice={recovered['result']['invoiceId']} | finalTuition={recovered['result']['finalTuition']:,} VND"
            )

            # 5. Ngoai le Contract Violation
            print("\n[5. KIEM THU NGOAI LE HOP DONG (CONTRACT VIOLATION)]")
            bad_event = {**sv1, "eventId": "EVT-BAD-005", "courses": []}
            res_bad = submit_enrollment_loose(bad_event, config_path=tmp_cfg)
            print(f"  - Gui event thieu mon hoc (courses=[]): accepted={res_bad['accepted']} | {res_bad['error']}")

            # 6. Phan bien: Queue khong mac dinh long neu gui sai schema noi bo
            print("\n[6. PHAN BIEN: QUEUE KHONG MAC DINH LONG (DEAD_LETTER KHI SAI SCHEMA)]")
            cfg_data["adapter"]["target_internal_schema"] = "v1"  # Adapter cau hinh lech so voi Finance v2
            tmp_cfg.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")
            ev6 = {**sv1, "eventId": "EVT-DLQ-006"}
            submit_enrollment_loose(ev6, config_path=tmp_cfg)
            time.sleep(0.5)
            dlq_status = wait_event_delivered(status_url, "EVT-DLQ-006", timeout=0.1)
            print(
                f"  - Queue gui payload lech schema (v1 -> Finance v2): "
                f"status={dlq_status['status']} | error={dlq_status['last_error']}"
            )
            fin_b_back.shutdown(); fin_b_back.server_close()

        finally:
            mw_runtime.stop()
            mw_server.shutdown(); mw_server.server_close()
            adapter_b.shutdown(); adapter_b.server_close()


if __name__ == "__main__":
    run_all_experiments()
