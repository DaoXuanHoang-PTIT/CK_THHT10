"""Thuc nghiem so sanh Phien ban A (Tight), Phien ban C (HTTP Loose) va Phien ban B (Middleware Loose)
qua day du cac tinh huong thay doi va su co thuc te:
  0. Baseline & Business Rule Coupling
  1. Thay doi dia chi dich (Location Change)
  2. Thay doi cau truc truong du lieu (Data Schema v1 -> v2)
  3. Do tre phan hoi cao (Latency > Timeout -> hoa don 'ma' o A, IDEMPOTENT_OK o B)
  4. Finance tat / offline -> bat lai dung cong cu (SHA-256 config khong doi)
  5. Ngoai le Contract Violation (HTTP 400)
  6. Phan bien Queue khong mac dinh long (DEAD_LETTER attempts=1) + TH6b Replay DEAD_LETTER
  7. Middleware sap & hang doi ben vung tren file SQLite
  8. Doi chung Phien ban C (HTTP + Config + Contract + Adapter) & Bang tong hop A / C / B
"""

from __future__ import annotations

import hashlib
import json
import os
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
from version_b_loose.academic_b import get_enrollment_status, submit_enrollment_loose
from version_b_loose.finance_adapter import create_adapter_server
from version_b_loose.finance_b import create_finance_b_server
from version_b_loose.middleware_broker import create_middleware_server
from version_c_http_loose.academic_c import submit_enrollment_http_loose


def load_sample_enrollments() -> list[dict]:
    with (PROJECT_ROOT / "data" / "mock_enrollments.json").open("r", encoding="utf-8") as f:
        return json.load(f)["sample_enrollments"]


def write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for _ in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.02)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.unlink(missing_ok=True)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def wait_event_status(
    config_path: Path, event_id: str, target_statuses: tuple[str, ...], timeout: float = 5.0
) -> dict:
    deadline = time.time() + timeout
    last: dict = {}
    while time.time() < deadline:
        last = get_enrollment_status(event_id, config_path=config_path)
        if last.get("found") and last.get("status") in target_statuses:
            return last
        time.sleep(0.1)
    return last


def start_bg(server) -> threading.Thread:
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return t


def run_all_experiments() -> None:
    samples = load_sample_enrollments()
    sv1, sv2, sv3 = samples[0], samples[1], samples[2]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_cfg = Path(tmpdir) / "version_b_config.json"

        # Khoi tao Phien ban A & B
        fin_a, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v1", delay_sec=0.0, verbose=False)
        start_bg(fin_a)
        port_a1 = fin_a.server_address[1]
        url_a1 = f"http://127.0.0.1:{port_a1}/api/v1/tuition/charge"

        fin_b, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", delay_sec=0.0, verbose=False)
        start_bg(fin_b)
        port_b1 = fin_b.server_address[1]

        cfg_data = {
            "academic_b": {"middleware_url": "", "status_url": "", "request_timeout_sec": 1.5},
            "middleware": {
                "host": "127.0.0.1",
                "port": 0,
                "adapter_url": "",
                "delivery_timeout_sec": 0.7,
                "retry_interval_sec": 0.15,
                "backoff_multiplier": 1.5,
                "backoff_max_sec": 2.0,
                "max_retries": 10,
            },
            "adapter": {
                "host": "127.0.0.1",
                "port": 0,
                "finance_url": f"http://127.0.0.1:{port_b1}/finance/internal/bill",
                "target_internal_schema": "v1",
                "request_timeout_sec": 0.5,
            },
            "finance_b": {"host": "127.0.0.1", "port": port_b1},
        }
        write_json_atomic(tmp_cfg, cfg_data)

        adapter_b, _ = create_adapter_server("127.0.0.1", 0, config_path=tmp_cfg, verbose=False)
        start_bg(adapter_b)
        adapter_port = adapter_b.server_address[1]
        cfg_data["middleware"]["adapter_url"] = f"http://127.0.0.1:{adapter_port}/adapter/charge"
        write_json_atomic(tmp_cfg, cfg_data)

        mw_server, mw_runtime = create_middleware_server("127.0.0.1", 0, config_path=tmp_cfg, verbose=False)
        start_bg(mw_server)
        mw_port = mw_server.server_address[1]
        cfg_data["academic_b"]["middleware_url"] = f"http://127.0.0.1:{mw_port}/events/enrollment"
        cfg_data["academic_b"]["status_url"] = f"http://127.0.0.1:{mw_port}/events/status"
        write_json_atomic(tmp_cfg, cfg_data)

        try:
            print("=" * 78)
            print(" CHU DE 10: THUC NGHIEM TIGHT COUPLING (A) vs HTTP LOOSE (C) vs LOOSE (B)")
            print("=" * 78)

            # 0. Baseline
            print("\n[0. TRANG THAI BINH THUONG - BASELINE & BUSINESS RULE COUPLING]")
            res_a0 = submit_enrollment_tight(sv2, finance_url=url_a1, timeout_sec=1.0)
            res_b0 = submit_enrollment_loose(sv2, config_path=tmp_cfg)
            ev_b0 = wait_event_status(tmp_cfg, sv2["eventId"], ("DELIVERED",))
            print(
                f"  - Phien ban A (SV002): accepted={res_a0['accepted']} | "
                f"so tien Academic A tu tinh sai = {res_a0['finance_response']['chargedAmount']:,} VND"
            )
            print(
                f"  - Phien ban B (SV002): accepted={res_b0['accepted']} (HTTP {res_b0['http_status']}) -> "
                f"status={ev_b0['status']} | invoice={ev_b0['result']['invoiceId']} | "
                f"Finance B tinh dung = {ev_b0['result']['finalTuition']:,} VND"
            )

            # 1. Location Change
            print("\n[1. TINH HUONG 1: THAY DOI DIA CHI DICH (PORT MIGRATION)]")
            fin_a.shutdown(); fin_a.server_close()
            fin_a_new, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
            start_bg(fin_a_new)
            res_a1 = submit_enrollment_tight(sv1, finance_url=url_a1, timeout_sec=0.4)
            print(f"  - Phien ban A (Academic van goi port cu {port_a1}): accepted={res_a1['accepted']} | {res_a1['error']}")
            fin_a_new.shutdown(); fin_a_new.server_close()

            fin_b.shutdown(); fin_b.server_close()
            fin_b_new, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
            start_bg(fin_b_new)
            port_b2 = fin_b_new.server_address[1]
            cfg_data["adapter"]["finance_url"] = f"http://127.0.0.1:{port_b2}/finance/internal/bill"
            write_json_atomic(tmp_cfg, cfg_data)
            ev1 = {**sv1, "eventId": "EVT-LOC-001"}
            res_b1 = submit_enrollment_loose(ev1, config_path=tmp_cfg)
            ev_b1 = wait_event_status(tmp_cfg, "EVT-LOC-001", ("DELIVERED",))
            print(
                f"  - Phien ban B (doi finance_url trong config sang port {port_b2}, 0 dong code): "
                f"accepted={res_b1['accepted']} -> status={ev_b1['status']} | invoice={ev_b1['result']['invoiceId']}"
            )

            # 2. Data Schema Change
            print("\n[2. TINH HUONG 2: THAY DOI CAU TRUC TRUONG DU LIEU (SCHEMA v1 -> v2)]")
            fin_a_v2, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
            start_bg(fin_a_v2)
            url_a_v2 = f"http://127.0.0.1:{fin_a_v2.server_address[1]}/api/v1/tuition/charge"
            res_a2 = submit_enrollment_tight(sv1, finance_url=url_a_v2, timeout_sec=1.0)
            print(f"  - Phien ban A (Finance doi schema v2): accepted={res_a2['accepted']} | HTTP {res_a2['http_status']} SCHEMA_MISMATCH")
            fin_a_v2.shutdown(); fin_a_v2.server_close()

            fin_b_new.shutdown(); fin_b_new.server_close()
            fin_b_v2, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
            start_bg(fin_b_v2)
            cfg_data["adapter"]["finance_url"] = f"http://127.0.0.1:{fin_b_v2.server_address[1]}/finance/internal/bill"
            cfg_data["adapter"]["target_internal_schema"] = "v2"
            write_json_atomic(tmp_cfg, cfg_data)
            ev2 = {**sv1, "eventId": "EVT-SCHEMA-002"}
            res_b2 = submit_enrollment_loose(ev2, config_path=tmp_cfg)
            ev_b2 = wait_event_status(tmp_cfg, "EVT-SCHEMA-002", ("DELIVERED",))
            print(
                f"  - Phien ban B (Adapter map sang v2): accepted={res_b2['accepted']} -> "
                f"status={ev_b2['status']} | invoice={ev_b2['result']['invoiceId']} | "
                f"schema={ev_b2['result']['internalSchemaUsed']} | finalTuition={ev_b2['result']['finalTuition']:,} VND"
            )

            # 3. Latency + Hoa don 'ma' o A & IDEMPOTENT_OK o B (C6)
            print("\n[3. TINH HUONG 3: DO TRE CAO (DELAY 1.5s > TIMEOUT) & HOA DON MA / IDEMPOTENCY]")
            fin_a_slow, fin_a_slow_state = create_finance_a_server("127.0.0.1", 0, schema_mode="v1", delay_sec=1.5, verbose=False)
            start_bg(fin_a_slow)
            url_a_slow = f"http://127.0.0.1:{fin_a_slow.server_address[1]}/api/v1/tuition/charge"
            res_a3 = submit_enrollment_tight(sv1, finance_url=url_a_slow, timeout_sec=0.6)
            time.sleep(1.1)  # Cho request cu chay xong ben Finance A
            ghost_cnt = len(fin_a_slow_state.received_charges)
            res_a3_retry = submit_enrollment_tight(sv1, finance_url=url_a_slow, timeout_sec=2.0)
            dup_cnt = len(fin_a_slow_state.received_charges)
            print(
                f"  - Phien ban A (timeout 0.6s): accepted={res_a3['accepted']} | "
                f"nhung sau 1.1s Finance A van lap {ghost_cnt} hoa don 'ma' -> "
                f"gui lai (accepted={res_a3_retry['accepted']}) thanh {dup_cnt} hoa don cho SV001!"
            )
            fin_a_slow.shutdown(); fin_a_slow.server_close()

            fin_b_v2.shutdown(); fin_b_v2.server_close()
            fin_b_slow, fin_b_slow_state = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", delay_sec=1.5, verbose=False)
            start_bg(fin_b_slow)
            port_b3 = fin_b_slow.server_address[1]
            cfg_data["adapter"]["finance_url"] = f"http://127.0.0.1:{port_b3}/finance/internal/bill"
            write_json_atomic(tmp_cfg, cfg_data)
            ev3 = {**sv1, "eventId": "EVT-LATENCY-003"}
            t0 = time.time()
            res_b3 = submit_enrollment_loose(ev3, config_path=tmp_cfg)
            dt_ms = int((time.time() - t0) * 1000)
            mid_status = wait_event_status(tmp_cfg, "EVT-LATENCY-003", ("RETRY_PENDING",), timeout=2.5)
            print(f"  - Phien ban B: accepted={res_b3['accepted']} (HTTP {res_b3['http_status']} trong {dt_ms}ms) -> {mid_status['status']} (attempts={mid_status['attempts']})")
            fin_b_slow_state.delay_sec = 0.0
            ev_b3_done = wait_event_status(tmp_cfg, "EVT-LATENCY-003", ("DELIVERED",), timeout=5.0)
            time.sleep(1.0)  # Cho cac request dang bay truoc do hoan tat
            fin_b_inv_cnt = sum(1 for k in fin_b_slow_state.invoices_by_event if k == "EVT-LATENCY-003")
            print(
                f"    -> DELIVERED | invoice={ev_b3_done['result']['invoiceId']} | "
                f"Finance B nhan {fin_b_slow_state.received_count.get('EVT-LATENCY-003', 0)} requests -> "
                f"{fin_b_inv_cnt} hoa don | lan giao cuoi={ev_b3_done['result']['status']}"
            )
            fin_b_slow.shutdown(); fin_b_slow.server_close()
            time.sleep(0.1)

            # 4. Finance Offline -> Bat lai DUNG CONG CU, khong sua config (C7)
            print("\n[4. TINH HUONG 4: FINANCE TAT -> BAT LAI DUNG CONG CU (SHA-256 CONFIG KHONG DOI)]")
            fin_a4, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
            start_bg(fin_a4)
            port_a4 = fin_a4.server_address[1]
            url_a4 = f"http://127.0.0.1:{port_a4}/api/v1/tuition/charge"
            fin_a4.shutdown(); fin_a4.server_close()
            time.sleep(0.1)
            res_a4 = submit_enrollment_tight(sv3, finance_url=url_a4, timeout_sec=0.4)
            fin_a4_back, fin_a4_back_state = create_finance_a_server("127.0.0.1", port_a4, schema_mode="v1", verbose=False)
            start_bg(fin_a4_back)
            print(
                f"  - Phien ban A khi Finance A tat: accepted={res_a4['accepted']} | "
                f"bat lai Finance A o port {port_a4} -> so hoa don={len(fin_a4_back_state.received_charges)} (yeu cau da mat)"
            )
            fin_a4_back.shutdown(); fin_a4_back.server_close()

            sha_before = file_sha256(tmp_cfg)
            ev4 = {**sv3, "eventId": "EVT-OFFLINE-004"}
            res_b4 = submit_enrollment_loose(ev4, config_path=tmp_cfg)
            during_down = wait_event_status(tmp_cfg, "EVT-OFFLINE-004", ("RETRY_PENDING",), timeout=2.5)
            print(
                f"  - Phien ban B khi Finance B (port {port_b3}) tat: accepted={res_b4['accepted']} (HTTP {res_b4['http_status']}) | "
                f"status={during_down['status']} (attempts={during_down['attempts']})"
            )
            fin_b_back, _ = create_finance_b_server("127.0.0.1", port_b3, schema_mode="v2", delay_sec=0.0, verbose=False)
            start_bg(fin_b_back)
            recovered = wait_event_status(tmp_cfg, "EVT-OFFLINE-004", ("DELIVERED",), timeout=5.0)
            sha_after = file_sha256(tmp_cfg)
            print(
                f"  - Bat lai Finance B DUNG port {port_b3}: status={recovered['status']} | "
                f"invoice={recovered['result']['invoiceId']} | finalTuition={recovered['result']['finalTuition']:,} VND | "
                f"SHA-256 config: {sha_before} == {sha_after}"
            )

            # 5. Ngoai le Contract Violation
            print("\n[5. KIEM THU NGOAI LE HOP DONG (CONTRACT VIOLATION)]")
            bad_event = {**sv1, "eventId": "EVT-BAD-005", "courses": []}
            res_bad = submit_enrollment_loose(bad_event, config_path=tmp_cfg)
            print(f"  - Gui event thieu mon hoc (courses=[]): accepted={res_bad['accepted']} | {res_bad['error']}")

            # 6. Queue khong mac dinh long + TH6b Replay DEAD_LETTER (C1, C3, C8)
            print("\n[6. PHAN BIEN QUEUE & TH6b PHAT LAI DEAD_LETTER (POST /events/replay)]")
            cfg_data["adapter"]["target_internal_schema"] = "v1"
            write_json_atomic(tmp_cfg, cfg_data)
            ev6 = {**sv1, "eventId": "EVT-DLQ-006"}
            submit_enrollment_loose(ev6, config_path=tmp_cfg)
            dlq_status = wait_event_status(tmp_cfg, "EVT-DLQ-006", ("DEAD_LETTER",), timeout=3.0)
            print(
                f"  - [TH6] Queue gui lech schema (v1 -> Finance v2): status={dlq_status['status']} "
                f"(attempts={dlq_status['attempts']})"
            )
            cfg_data["adapter"]["target_internal_schema"] = "v2"
            write_json_atomic(tmp_cfg, cfg_data)
            replay_req = urllib.request.Request(
                f"http://127.0.0.1:{mw_port}/events/replay?eventId=EVT-DLQ-006",
                data=b"",
                method="POST",
            )
            with urllib.request.urlopen(replay_req, timeout=2.0) as r_rep:
                rep_data = json.loads(r_rep.read().decode("utf-8"))
            rep_done = wait_event_status(tmp_cfg, "EVT-DLQ-006", ("DELIVERED",), timeout=3.0)
            print(
                f"  - [TH6b] Sua Adapter ve v2 + replay EVT-DLQ-006: replayed={rep_data['replayed']} -> "
                f"status={rep_done['status']} | invoice={rep_done['result']['invoiceId']}"
            )
            fin_b_back.shutdown(); fin_b_back.server_close()

            # 7. Middleware sap & hang doi ben vung SQLite (C8)
            print("\n[7. TINH HUONG 7: MIDDLEWARE SAP & HANG DOI BEN VUNG TREN FILE SQLITE]")
            db_file = str(Path(tmpdir) / "mw_persist.db")
            cfg_mw2 = Path(tmpdir) / "cfg_mw2.json"
            fin_b7, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
            start_bg(fin_b7)
            adp7, _ = create_adapter_server("127.0.0.1", 0, config_path=cfg_mw2, verbose=False)
            mw2_data = {
                "academic_b": {"middleware_url": "", "status_url": "", "request_timeout_sec": 1.0},
                "middleware": {
                    "host": "127.0.0.1",
                    "port": 0,
                    "adapter_url": "http://127.0.0.1:59997/dead",
                    "delivery_timeout_sec": 0.4,
                    "retry_interval_sec": 0.15,
                    "backoff_multiplier": 1.0,
                    "backoff_max_sec": 1.0,
                    "max_retries": 10,
                },
                "adapter": {
                    "host": "127.0.0.1",
                    "port": adp7.server_address[1],
                    "finance_url": f"http://127.0.0.1:{fin_b7.server_address[1]}/finance/internal/bill",
                    "target_internal_schema": "v2",
                    "request_timeout_sec": 0.4,
                },
            }
            write_json_atomic(cfg_mw2, mw2_data)
            start_bg(adp7)
            mw2, mw2_rt = create_middleware_server("127.0.0.1", 0, config_path=cfg_mw2, db_path=db_file, verbose=False)
            start_bg(mw2)
            mw2_port = mw2.server_address[1]
            mw2_data["academic_b"]["middleware_url"] = f"http://127.0.0.1:{mw2_port}/events/enrollment"
            mw2_data["academic_b"]["status_url"] = f"http://127.0.0.1:{mw2_port}/events/status"
            write_json_atomic(cfg_mw2, mw2_data)

            ev7 = {**sv3, "eventId": "EVT-PERSIST-007"}
            submit_enrollment_loose(ev7, config_path=cfg_mw2)
            s7_before = wait_event_status(cfg_mw2, "EVT-PERSIST-007", ("RETRY_PENDING",), timeout=2.0)
            print(f"  - Buoc 1: Gui EVT-PERSIST-007 vao SQLite Middleware -> status={s7_before['status']}")

            mw2_rt.stop(); mw2.shutdown(); mw2.server_close()
            time.sleep(0.1)
            res_mw_down = submit_enrollment_loose({**sv1, "eventId": "EVT-MW-DOWN"}, config_path=cfg_mw2)
            print(f"  - Buoc 2: Khi Middleware sap, Academic B bi tu choi: accepted={res_mw_down['accepted']}")

            mw2_up, mw2_up_rt = create_middleware_server("127.0.0.1", mw2_port, config_path=cfg_mw2, db_path=db_file, verbose=False)
            start_bg(mw2_up)
            persisted = get_enrollment_status("EVT-PERSIST-007", config_path=cfg_mw2)
            print(f"  - Buoc 3a: Khoi dong lai Middleware (SQLite cu) -> su kien con ton tai: found={persisted['found']} ({persisted['status']})")
            mw2_data["middleware"]["adapter_url"] = f"http://127.0.0.1:{adp7.server_address[1]}/adapter/charge"
            write_json_atomic(cfg_mw2, mw2_data)
            s7_done = wait_event_status(cfg_mw2, "EVT-PERSIST-007", ("DELIVERED",), timeout=3.0)
            print(f"  - Buoc 3b: Giao thanh cong sau restart -> status={s7_done['status']} | finalTuition={s7_done['result']['finalTuition']:,} VND")

            mw2_up_rt.stop(); mw2_up.shutdown(); mw2_up.server_close()
            adp7.shutdown(); adp7.server_close()
            fin_b7.shutdown(); fin_b7.server_close()

            # 8. Phien ban C (HTTP + Config + Contract + Adapter) (C9)
            print("\n[8. TINH HUONG 8: PHIEN BAN C (HTTP DONG BO NHUNG LOI CONFIG/CONTRACT/ADAPTER)]")
            cfg_c = Path(tmpdir) / "version_c_config.json"
            fin_c1, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
            start_bg(fin_c1)
            c_data = {
                "academic_c": {"adapter_url": "", "request_timeout_sec": 0.6},
                "adapter": {
                    "host": "127.0.0.1",
                    "port": 0,
                    "finance_url": f"http://127.0.0.1:{fin_c1.server_address[1]}/finance/internal/bill",
                    "target_internal_schema": "v1",
                    "request_timeout_sec": 0.5,
                },
            }
            write_json_atomic(cfg_c, c_data)
            adp_c, _ = create_adapter_server("127.0.0.1", 0, config_path=cfg_c, verbose=False)
            start_bg(adp_c)
            c_data["academic_c"]["adapter_url"] = f"http://127.0.0.1:{adp_c.server_address[1]}/adapter/charge"
            write_json_atomic(cfg_c, c_data)

            c_base = submit_enrollment_http_loose(sv2, config_path=cfg_c)
            fin_c1.shutdown(); fin_c1.server_close()

            fin_c2, fin_c2_state = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
            start_bg(fin_c2)
            c_data["adapter"]["finance_url"] = f"http://127.0.0.1:{fin_c2.server_address[1]}/finance/internal/bill"
            c_data["adapter"]["target_internal_schema"] = "v2"
            write_json_atomic(cfg_c, c_data)
            c_loc_schema = submit_enrollment_http_loose({**sv1, "eventId": "EVT-C-02"}, config_path=cfg_c)

            fin_c2_state.delay_sec = 1.0
            c_slow = submit_enrollment_http_loose({**sv1, "eventId": "EVT-C-SLOW"}, config_path=cfg_c)
            time.sleep(0.7)
            fin_c2_state.delay_sec = 0.0
            c_slow_retry = submit_enrollment_http_loose({**sv1, "eventId": "EVT-C-SLOW"}, config_path=cfg_c)

            fin_c2.shutdown(); fin_c2.server_close()
            c_down = submit_enrollment_http_loose({**sv1, "eventId": "EVT-C-DOWN"}, config_path=cfg_c)
            adp_c.shutdown(); adp_c.server_close()

            print(
                f"  - C Baseline SV002={c_base['finance_response']['finalTuition']:,} VND | "
                f"Doi port+v2={c_loc_schema['accepted']} ({c_loc_schema['finance_response']['internalSchemaUsed']}) | "
                f"Tre={c_slow['accepted']} -> gui lai cung eventId={c_slow_retry['finance_response']['status']} (1 hoa don) | "
                f"Offline={c_down['accepted']} (HTTP {c_down['http_status']})"
            )

            print("\n=== BANG TONG HOP DOI CHUNG A vs C vs B ===")
            print(f"{'Tinh huong':<28} | {'A: HTTP chat':<24} | {'C: HTTP+Config+Adapter':<26} | {'B: Middleware'}")
            print("-" * 108)
            print(f"{'Quy tac nghiep vu (SV002)':<28} | {'Sai: 3,360,000 VND':<24} | {'Dung: 5,155,000 VND':<26} | {'Dung: 5,155,000 VND'}")
            print(f"{'Doi dia chi dich':<28} | {'Loi, phai sua code':<24} | {'OK, sua config':<26} | {'OK, sua config'}")
            print(f"{'Doi cau truc du lieu (v2)':<28} | {'Loi HTTP 400':<24} | {'OK, sua Adapter':<26} | {'OK, sua Adapter'}")
            print(f"{'Do tre cao':<28} | {'Timeout + 2 hoa don':<24} | {'Loi; gui lai -> 1 hoa don':<26} | {'HTTP 202; 1 hoa don'}")
            print(f"{'Finance tat roi bat lai':<28} | {'Loi, mat yeu cau':<24} | {'Loi, mat yeu cau':<26} | {'HTTP 202; tu DELIVERED'}")

        finally:
            mw_runtime.stop()
            mw_server.shutdown(); mw_server.server_close()
            adapter_b.shutdown(); adapter_b.server_close()


if __name__ == "__main__":
    run_all_experiments()
