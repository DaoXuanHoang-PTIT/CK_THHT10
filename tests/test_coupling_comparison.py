"""Bo kiem thu so sanh Phien ban A, Phien ban C va Phien ban B (14 ca kiem thu)."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from version_a_tight.academic_a import submit_enrollment_tight
from version_a_tight.finance_a import create_finance_a_server
from version_b_loose.academic_b import (
    build_canonical_event,
    get_enrollment_status,
    submit_enrollment_loose,
)
from version_b_loose.finance_adapter import create_adapter_server
from version_b_loose.finance_b import create_finance_b_server
from version_b_loose.middleware_broker import PersistentEventQueue, create_middleware_server
from version_c_http_loose.academic_c import submit_enrollment_http_loose


def _start_bg(srv) -> None:
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def _write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    for _ in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.02)
    path.write_text(json.dumps(data), encoding="utf-8")
    tmp.unlink(missing_ok=True)


def _poll_status(
    status_url: str, event_id: str, expected: str, timeout: float = 5.0
) -> dict:
    deadline = time.time() + timeout
    last: dict = {}
    while time.time() < deadline:
        with urllib.request.urlopen(f"{status_url}?eventId={event_id}", timeout=2.0) as resp:
            events = json.loads(resp.read().decode("utf-8")).get("events", [])
        if events:
            last = events[0]
            if last["status"] == expected:
                return last
        time.sleep(0.08)
    return last


def _http_post_json(url: str, payload: object, timeout: float = 5.0) -> tuple[int, dict]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


class TestCouplingComparison(unittest.TestCase):
    """Kiem chung Phien ban A, C, B qua 14 ca kiem thu."""

    @classmethod
    def setUpClass(cls) -> None:
        with (PROJECT_ROOT / "data" / "mock_enrollments.json").open("r", encoding="utf-8") as f:
            cls.samples = json.load(f)["sample_enrollments"]

    def _setup_version_b(
        self,
        tmpdir: str,
        schema_mode: str = "v1",
        delay_sec: float = 0.0,
        delivery_timeout_sec: float = 0.45,
        adapter_timeout_sec: float = 0.35,
        backoff_multiplier: float = 1.0,
        max_retries: int = 20,
        db_path: str = ":memory:",
    ):
        cfg_path = Path(tmpdir) / "cfg.json"
        fin_b, fin_state = create_finance_b_server(
            "127.0.0.1", 0, schema_mode=schema_mode, delay_sec=delay_sec, verbose=False
        )
        _start_bg(fin_b)
        cfg = {
            "academic_b": {"middleware_url": "", "status_url": "", "request_timeout_sec": 1.5},
            "middleware": {
                "host": "127.0.0.1",
                "port": 0,
                "adapter_url": "",
                "delivery_timeout_sec": delivery_timeout_sec,
                "retry_interval_sec": 0.1,
                "backoff_multiplier": backoff_multiplier,
                "backoff_max_sec": 2.0,
                "max_retries": max_retries,
            },
            "adapter": {
                "host": "127.0.0.1",
                "port": 0,
                "finance_url": f"http://127.0.0.1:{fin_b.server_address[1]}/finance/internal/bill",
                "target_internal_schema": schema_mode,
                "request_timeout_sec": adapter_timeout_sec,
            },
            "finance_b": {"host": "127.0.0.1", "port": fin_b.server_address[1]},
        }
        _write_json_atomic(cfg_path, cfg)

        adapter, _ = create_adapter_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
        _start_bg(adapter)
        cfg["middleware"]["adapter_url"] = f"http://127.0.0.1:{adapter.server_address[1]}/adapter/charge"
        _write_json_atomic(cfg_path, cfg)

        mw, mw_rt = create_middleware_server(
            "127.0.0.1", 0, config_path=cfg_path, db_path=db_path, verbose=False
        )
        _start_bg(mw)
        status_url = f"http://127.0.0.1:{mw.server_address[1]}/events/status"
        cfg["academic_b"]["middleware_url"] = f"http://127.0.0.1:{mw.server_address[1]}/events/enrollment"
        cfg["academic_b"]["status_url"] = status_url
        _write_json_atomic(cfg_path, cfg)
        return cfg_path, cfg, fin_b, fin_state, adapter, mw, mw_rt, status_url

    def test_01_baseline_business_rule_drift_in_a_vs_correct_in_b(self) -> None:
        fin_a, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
        _start_bg(fin_a)
        try:
            res_a = submit_enrollment_tight(
                self.samples[1],
                finance_url=f"http://127.0.0.1:{fin_a.server_address[1]}/api/v1/tuition/charge",
            )
            self.assertTrue(res_a["accepted"])
            self.assertEqual(res_a["finance_response"]["chargedAmount"], 3360000)
        finally:
            fin_a.shutdown(); fin_a.server_close()

        with tempfile.TemporaryDirectory() as td:
            cfg_path, _, fin_b, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td)
            try:
                res_b = submit_enrollment_loose(self.samples[1], config_path=cfg_path)
                self.assertEqual(res_b["http_status"], 202)
                ev = _poll_status(status_url, self.samples[1]["eventId"], "DELIVERED")
                self.assertEqual(ev["status"], "DELIVERED")
                st = get_enrollment_status(self.samples[1]["eventId"], config_path=cfg_path)
                self.assertEqual(st["result"]["finalTuition"], 5155000)
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b.shutdown(); fin_b.server_close()

    def test_02_location_change_breaks_a_but_not_b(self) -> None:
        res_a = submit_enrollment_tight(
            self.samples[0], finance_url="http://127.0.0.1:59991/api/v1/tuition/charge", timeout_sec=0.3
        )
        self.assertFalse(res_a["accepted"])
        self.assertEqual(res_a["status"], "REJECTED_TEMPORAL_OR_LOCATION")

        with tempfile.TemporaryDirectory() as td:
            cfg_path, cfg, fin_b1, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td)
            try:
                fin_b1.shutdown(); fin_b1.server_close()
                fin_b2, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
                _start_bg(fin_b2)
                cfg["adapter"]["finance_url"] = f"http://127.0.0.1:{fin_b2.server_address[1]}/finance/internal/bill"
                _write_json_atomic(cfg_path, cfg)

                res_b = submit_enrollment_loose({**self.samples[0], "eventId": "EVT-T02"}, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                ev = _poll_status(status_url, "EVT-T02", "DELIVERED")
                self.assertEqual(ev["status"], "DELIVERED")
                fin_b2.shutdown(); fin_b2.server_close()
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()

    def test_03_schema_change_breaks_a_but_adapter_isolates_b(self) -> None:
        fin_a_v2, _ = create_finance_a_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
        _start_bg(fin_a_v2)
        try:
            res_a = submit_enrollment_tight(
                self.samples[0],
                finance_url=f"http://127.0.0.1:{fin_a_v2.server_address[1]}/api/v1/tuition/charge",
            )
            self.assertFalse(res_a["accepted"])
            self.assertEqual(res_a["http_status"], 400)
            self.assertIn("SCHEMA_MISMATCH", res_a["error"])
        finally:
            fin_a_v2.shutdown(); fin_a_v2.server_close()

        with tempfile.TemporaryDirectory() as td:
            cfg_path, _, fin_b_v2, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td, schema_mode="v2")
            try:
                res_b = submit_enrollment_loose({**self.samples[0], "eventId": "EVT-T03"}, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                ev = _poll_status(status_url, "EVT-T03", "DELIVERED")
                self.assertEqual(ev["status"], "DELIVERED")
                self.assertEqual(ev["result"]["internalSchemaUsed"], "v2")
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b_v2.shutdown(); fin_b_v2.server_close()

    def test_04_high_latency_rejects_a_but_b_accepts_and_recovers(self) -> None:
        fin_a_slow, _ = create_finance_a_server("127.0.0.1", 0, delay_sec=0.8, verbose=False)
        _start_bg(fin_a_slow)
        try:
            res_a = submit_enrollment_tight(
                self.samples[0],
                finance_url=f"http://127.0.0.1:{fin_a_slow.server_address[1]}/api/v1/tuition/charge",
                timeout_sec=0.25,
            )
            self.assertFalse(res_a["accepted"])
        finally:
            fin_a_slow.shutdown(); fin_a_slow.server_close()

        with tempfile.TemporaryDirectory() as td:
            cfg_path, _, fin_b, fin_state, adapter, mw, mw_rt, status_url = self._setup_version_b(
                td, delay_sec=0.9, delivery_timeout_sec=0.4, adapter_timeout_sec=0.25
            )
            try:
                res_b = submit_enrollment_loose({**self.samples[0], "eventId": "EVT-T04"}, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                self.assertEqual(res_b["http_status"], 202)
                mid = _poll_status(status_url, "EVT-T04", "RETRY_PENDING", timeout=2.5)
                self.assertEqual(mid["status"], "RETRY_PENDING")
                fin_state.delay_sec = 0.0
                ev = _poll_status(status_url, "EVT-T04", "DELIVERED", timeout=4.0)
                self.assertEqual(ev["status"], "DELIVERED")
                self.assertGreaterEqual(ev["attempts"], 2)
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b.shutdown(); fin_b.server_close()

    def test_05_finance_offline_same_port_and_contract_validation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg_path, cfg, fin_b1, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td)
            try:
                port_b = fin_b1.server_address[1]
                fin_b1.shutdown(); fin_b1.server_close()
                time.sleep(0.1)

                res_b = submit_enrollment_loose({**self.samples[2], "eventId": "EVT-T05"}, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                mid = _poll_status(status_url, "EVT-T05", "RETRY_PENDING", timeout=2.0)
                self.assertEqual(mid["status"], "RETRY_PENDING")

                # Bat lai Finance B dung cong cu, khong sua config (C7, C18)
                fin_b_up, _ = create_finance_b_server("127.0.0.1", port_b, schema_mode="v1", verbose=False)
                _start_bg(fin_b_up)
                done = _poll_status(status_url, "EVT-T05", "DELIVERED", timeout=4.0)
                self.assertEqual(done["status"], "DELIVERED")
                fin_b_up.shutdown(); fin_b_up.server_close()

                # C14: kiem tra 4 lo hong JSON Schema + courses=[]
                mw_enroll_url = cfg["academic_b"]["middleware_url"]
                bad_list_body_status, _ = _http_post_json(mw_enroll_url, [1, 2])
                self.assertEqual(bad_list_body_status, 400)

                base_ev = build_canonical_event({**self.samples[0], "eventId": "EVT-SCHEMA-CHECK"})
                bad_cases = [
                    {**base_ev, "courses": []},
                    {**base_ev, "courses": ["abc"]},
                    {**base_ev, "courses": [{"courseCode": "IT101", "credits": True, "hasLab": False}]},
                    {**base_ev, "courses": [{"courseCode": 123, "credits": 3, "hasLab": False}]},
                ]
                for bc in bad_cases:
                    st, body = _http_post_json(mw_enroll_url, bc)
                    self.assertEqual(st, 400)
                    self.assertEqual(body["error"], "CONTRACT_VIOLATION")

                # C16: Trung eventId nhung khac noi dung -> 409 EVENT_ID_CONFLICT; giong het -> 202 created=False
                same_st, same_body = _http_post_json(mw_enroll_url, build_canonical_event({**self.samples[2], "eventId": "EVT-T05"}))
                self.assertEqual(same_st, 202)
                self.assertFalse(same_body["created"])

                diff_st, diff_body = _http_post_json(mw_enroll_url, build_canonical_event({**self.samples[0], "eventId": "EVT-T05"}))
                self.assertEqual(diff_st, 409)
                self.assertEqual(diff_body["error"], "EVENT_ID_CONFLICT")
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()

    def test_06_queue_with_tight_schema_and_unknown_discount_dead_letter(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg_path, cfg, fin_b_v2, fin_state, adapter, mw, mw_rt, status_url = self._setup_version_b(
                td, schema_mode="v2"
            )
            try:
                cfg["adapter"]["target_internal_schema"] = "v1"
                _write_json_atomic(cfg_path, cfg)
                res_b = submit_enrollment_loose({**self.samples[0], "eventId": "EVT-DLQ"}, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                dlq = _poll_status(status_url, "EVT-DLQ", "DEAD_LETTER", timeout=3.0)
                self.assertEqual(dlq["status"], "DEAD_LETTER")
                self.assertEqual(dlq["attempts"], 1)
                self.assertIn("INTERNAL_SCHEMA_MISMATCH", dlq["last_error"])

                # C15: Ma mien giam sai (HOC_BONG30) bi Finance B tu choi -> DEAD_LETTER, khong lap hoa don
                cfg["adapter"]["target_internal_schema"] = "v2"
                _write_json_atomic(cfg_path, cfg)
                bad_disc = {**self.samples[1], "eventId": "EVT-BAD-DISC", "discountCode": "HOC_BONG30"}
                submit_enrollment_loose(bad_disc, config_path=cfg_path)
                dlq_disc = _poll_status(status_url, "EVT-BAD-DISC", "DEAD_LETTER", timeout=3.0)
                self.assertEqual(dlq_disc["status"], "DEAD_LETTER")
                self.assertIn("UNKNOWN_DISCOUNT_CODE", dlq_disc["last_error"])
                self.assertNotIn("EVT-BAD-DISC", fin_state.invoices_by_event)
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b_v2.shutdown(); fin_b_v2.server_close()

    def test_07_version_a_ghost_invoice_and_duplicate_on_retry(self) -> None:
        """C6: Finance A cham 0.8s, timeout 0.3s -> Academic A bao loi nhung van co 1 hoa don; gui lai thanh 2."""
        fin_a, state_a = create_finance_a_server("127.0.0.1", 0, delay_sec=0.8, verbose=False)
        _start_bg(fin_a)
        try:
            url_a = f"http://127.0.0.1:{fin_a.server_address[1]}/api/v1/tuition/charge"
            res1 = submit_enrollment_tight(self.samples[0], finance_url=url_a, timeout_sec=0.3)
            self.assertFalse(res1["accepted"])
            time.sleep(0.7)
            self.assertEqual(len(state_a.received_charges), 1)

            res2 = submit_enrollment_tight(self.samples[0], finance_url=url_a, timeout_sec=1.5)
            self.assertTrue(res2["accepted"])
            self.assertEqual(len(state_a.received_charges), 2)
        finally:
            fin_a.shutdown(); fin_a.server_close()

    def test_08_version_b_slow_finance_delivers_once_with_idempotency(self) -> None:
        """C5, C6: Finance B cham -> DELIVERED, received_count >= 2 nhung chi 1 hoa don."""
        with tempfile.TemporaryDirectory() as td:
            cfg_path, _, fin_b, fin_state, adapter, mw, mw_rt, status_url = self._setup_version_b(
                td, delay_sec=0.9, delivery_timeout_sec=0.45, adapter_timeout_sec=0.3
            )
            try:
                submit_enrollment_loose({**self.samples[0], "eventId": "EVT-T08"}, config_path=cfg_path)
                _poll_status(status_url, "EVT-T08", "RETRY_PENDING", timeout=2.5)
                fin_state.delay_sec = 0.0
                done = _poll_status(status_url, "EVT-T08", "DELIVERED", timeout=4.0)
                self.assertEqual(done["status"], "DELIVERED")
                time.sleep(0.9)
                self.assertGreaterEqual(fin_state.received_count.get("EVT-T08", 0), 2)
                self.assertEqual(sum(1 for k in fin_state.invoices_by_event if k == "EVT-T08"), 1)
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b.shutdown(); fin_b.server_close()

    def test_09_finance_b_restart_same_port_config_sha_unchanged(self) -> None:
        """C7: Tat Finance B, bat lai dung cong cu -> DELIVERED 970000, SHA-256 config giu nguyen."""
        with tempfile.TemporaryDirectory() as td:
            cfg_path, _, fin_b, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td)
            port_b = fin_b.server_address[1]
            try:
                fin_b.shutdown(); fin_b.server_close()
                time.sleep(0.1)
                sha_before = hashlib.sha256(cfg_path.read_bytes()).hexdigest()

                submit_enrollment_loose({**self.samples[2], "eventId": "EVT-T09"}, config_path=cfg_path)
                _poll_status(status_url, "EVT-T09", "RETRY_PENDING", timeout=2.0)

                fin_b_back, _ = create_finance_b_server("127.0.0.1", port_b, schema_mode="v1", verbose=False)
                _start_bg(fin_b_back)
                done = _poll_status(status_url, "EVT-T09", "DELIVERED", timeout=4.0)
                sha_after = hashlib.sha256(cfg_path.read_bytes()).hexdigest()
                self.assertEqual(done["status"], "DELIVERED")
                self.assertEqual(done["result"]["finalTuition"], 970000)
                self.assertEqual(sha_before, sha_after)
                fin_b_back.shutdown(); fin_b_back.server_close()
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()

    def test_10_middleware_sqlite_persistence_across_restart(self) -> None:
        """C8: Middleware dung file SQLite: tat thi Academic B bi tu choi; bat lai thi su kien cu van con."""
        with tempfile.TemporaryDirectory() as td:
            db_file = str(Path(td) / "mw_persist.db")
            cfg_path = Path(td) / "cfg.json"
            fin_b, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
            _start_bg(fin_b)
            adapter, _ = create_adapter_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
            cfg = {
                "academic_b": {"middleware_url": "", "status_url": "", "request_timeout_sec": 1.0},
                "middleware": {
                    "host": "127.0.0.1",
                    "port": 0,
                    "adapter_url": "http://127.0.0.1:59998/dead",
                    "delivery_timeout_sec": 0.3,
                    "retry_interval_sec": 0.1,
                    "backoff_multiplier": 1.0,
                    "backoff_max_sec": 1.0,
                    "max_retries": 20,
                },
                "adapter": {
                    "host": "127.0.0.1",
                    "port": adapter.server_address[1],
                    "finance_url": f"http://127.0.0.1:{fin_b.server_address[1]}/finance/internal/bill",
                    "target_internal_schema": "v1",
                    "request_timeout_sec": 0.3,
                },
            }
            _write_json_atomic(cfg_path, cfg)
            _start_bg(adapter)

            mw1, mw1_rt = create_middleware_server("127.0.0.1", 0, config_path=cfg_path, db_path=db_file, verbose=False)
            _start_bg(mw1)
            mw_port = mw1.server_address[1]
            cfg["academic_b"]["middleware_url"] = f"http://127.0.0.1:{mw_port}/events/enrollment"
            cfg["academic_b"]["status_url"] = f"http://127.0.0.1:{mw_port}/events/status"
            _write_json_atomic(cfg_path, cfg)

            try:
                r1 = submit_enrollment_loose({**self.samples[2], "eventId": "EVT-T10"}, config_path=cfg_path)
                self.assertTrue(r1["accepted"])
                _poll_status(cfg["academic_b"]["status_url"], "EVT-T10", "RETRY_PENDING", timeout=2.0)

                mw1_rt.stop(); mw1.shutdown(); mw1.server_close()
                time.sleep(0.1)

                r_down = submit_enrollment_loose({**self.samples[0], "eventId": "EVT-T10-DOWN"}, config_path=cfg_path)
                self.assertFalse(r_down["accepted"])

                mw2, mw2_rt = create_middleware_server(
                    "127.0.0.1", mw_port, config_path=cfg_path, db_path=db_file, verbose=False
                )
                _start_bg(mw2)
                try:
                    st_after = get_enrollment_status("EVT-T10", config_path=cfg_path)
                    self.assertTrue(st_after["found"])
                    cfg["middleware"]["adapter_url"] = f"http://127.0.0.1:{adapter.server_address[1]}/adapter/charge"
                    _write_json_atomic(cfg_path, cfg)
                    done = _poll_status(cfg["academic_b"]["status_url"], "EVT-T10", "DELIVERED", timeout=3.0)
                    self.assertEqual(done["status"], "DELIVERED")
                    self.assertEqual(done["result"]["finalTuition"], 970000)
                finally:
                    mw2_rt.stop(); mw2.shutdown(); mw2.server_close()
            finally:
                adapter.shutdown(); adapter.server_close()
                fin_b.shutdown(); fin_b.server_close()

    def test_11_dead_letter_attempts_and_replay_api(self) -> None:
        """C1, C3: DEAD_LETTER ghi attempts == 1; replay tra 400, 404, 200 (DELIVERED), 409."""
        with tempfile.TemporaryDirectory() as td:
            cfg_path, cfg, fin_b_v2, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td, schema_mode="v2")
            try:
                cfg["adapter"]["target_internal_schema"] = "v1"
                _write_json_atomic(cfg_path, cfg)
                submit_enrollment_loose({**self.samples[0], "eventId": "EVT-T11"}, config_path=cfg_path)
                dlq = _poll_status(status_url, "EVT-T11", "DEAD_LETTER", timeout=3.0)
                self.assertEqual(dlq["attempts"], 1)

                base_replay = f"http://127.0.0.1:{mw.server_address[1]}/events/replay"
                st400, _ = _http_post_json(base_replay, {})
                self.assertEqual(st400, 400)
                st404, _ = _http_post_json(f"{base_replay}?eventId=NO-SUCH-ID", {})
                self.assertEqual(st404, 404)

                cfg["adapter"]["target_internal_schema"] = "v2"
                _write_json_atomic(cfg_path, cfg)
                st200, b200 = _http_post_json(f"{base_replay}?eventId=EVT-T11", {})
                self.assertEqual(st200, 200)
                self.assertTrue(b200["replayed"])

                done = _poll_status(status_url, "EVT-T11", "DELIVERED", timeout=3.0)
                self.assertEqual(done["status"], "DELIVERED")

                st409, _ = _http_post_json(f"{base_replay}?eventId=EVT-T11", {})
                self.assertEqual(st409, 409)
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b_v2.shutdown(); fin_b_v2.server_close()

    def test_12_version_c_http_loose_dimensions_and_temporal_limit(self) -> None:
        """C9: Phien ban C dung 5155000 cho SV002; doi port + v2 OK; cham hoac tat -> that bai (HTTP 503)."""
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "cfg_c.json"
            fin1, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
            _start_bg(fin1)
            cfg = {
                "academic_c": {"adapter_url": "", "request_timeout_sec": 0.6},
                "adapter": {
                    "host": "127.0.0.1",
                    "port": 0,
                    "finance_url": f"http://127.0.0.1:{fin1.server_address[1]}/finance/internal/bill",
                    "target_internal_schema": "v1",
                    "request_timeout_sec": 0.4,
                },
            }
            _write_json_atomic(cfg_path, cfg)
            adp, _ = create_adapter_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
            _start_bg(adp)
            cfg["academic_c"]["adapter_url"] = f"http://127.0.0.1:{adp.server_address[1]}/adapter/charge"
            _write_json_atomic(cfg_path, cfg)

            try:
                r_base = submit_enrollment_http_loose(self.samples[1], config_path=cfg_path)
                self.assertTrue(r_base["accepted"])
                self.assertEqual(r_base["finance_response"]["finalTuition"], 5155000)
                fin1.shutdown(); fin1.server_close()

                fin2, fin2_state = create_finance_b_server("127.0.0.1", 0, schema_mode="v2", verbose=False)
                _start_bg(fin2)
                cfg["adapter"]["finance_url"] = f"http://127.0.0.1:{fin2.server_address[1]}/finance/internal/bill"
                cfg["adapter"]["target_internal_schema"] = "v2"
                _write_json_atomic(cfg_path, cfg)

                r_v2 = submit_enrollment_http_loose({**self.samples[0], "eventId": "EVT-C-V2"}, config_path=cfg_path)
                self.assertTrue(r_v2["accepted"])
                self.assertEqual(r_v2["finance_response"]["internalSchemaUsed"], "v2")

                fin2_state.delay_sec = 0.9
                r_slow = submit_enrollment_http_loose({**self.samples[0], "eventId": "EVT-C-SLOW"}, config_path=cfg_path)
                self.assertFalse(r_slow["accepted"])
                fin2_state.delay_sec = 0.0
                time.sleep(0.95)
                r_retry = submit_enrollment_http_loose({**self.samples[0], "eventId": "EVT-C-SLOW"}, config_path=cfg_path)
                self.assertTrue(r_retry["accepted"])
                self.assertEqual(r_retry["finance_response"]["status"], "IDEMPOTENT_OK")

                fin2.shutdown(); fin2.server_close()
                r_down = submit_enrollment_http_loose({**self.samples[0], "eventId": "EVT-C-DOWN"}, config_path=cfg_path)
                self.assertFalse(r_down["accepted"])
                self.assertEqual(r_down["http_status"], 503)
            finally:
                adp.shutdown(); adp.server_close()

    def test_13_finance_b_concurrent_idempotency_24_requests(self) -> None:
        """C5: 24 request dong thoi cung eventId toi Finance B -> 1 BILLED, 23 IDEMPOTENT_OK."""
        fin_b, fin_state = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
        _start_bg(fin_b)
        url = f"http://127.0.0.1:{fin_b.server_address[1]}/finance/internal/bill"
        payload = {
            "eventId": "EVT-CONCURRENT-24",
            "studentId": self.samples[0]["studentId"],
            "programType": self.samples[0]["programType"],
            "discountCode": self.samples[0]["discountCode"],
            "courses": self.samples[0]["courses"],
        }
        try:
            with ThreadPoolExecutor(max_workers=24) as pool:
                results = list(pool.map(lambda _: _http_post_json(url, payload), range(24)))
            statuses = [r[1]["status"] for r in results]
            self.assertEqual(statuses.count("BILLED"), 1)
            self.assertEqual(statuses.count("IDEMPOTENT_OK"), 23)
            self.assertEqual(len(fin_state.invoices_by_event), 1)
            self.assertEqual(fin_state.received_count["EVT-CONCURRENT-24"], 24)
        finally:
            fin_b.shutdown(); fin_b.server_close()

    def test_14_queue_backoff_and_worker_resilience(self) -> None:
        """C2, C13: Backoff an su kien trong fetch_pending(); worker khong chet khi gap URL/JSON loi."""
        q = PersistentEventQueue()
        try:
            q.enqueue(build_canonical_event({**self.samples[0], "eventId": "EVT-Q1"}))
            self.assertEqual(len(q.fetch_pending()), 1)
            st = q.mark_retry_or_dead("EVT-Q1", attempts=1, error="err", max_retries=3, backoff_sec=5.0)
            self.assertEqual(st, "RETRY_PENDING")
            self.assertEqual(q.fetch_pending(), [])

            st_dead = q.mark_retry_or_dead("EVT-Q1", attempts=3, error="err", max_retries=3, backoff_sec=0.0)
            self.assertEqual(st_dead, "DEAD_LETTER")
        finally:
            q.close()

        # C13: adapter_url thieu http:// & server tra text khong phai JSON -> worker van song & phuc hoi khi sua config
        class PlainTextHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                pass
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                if length > 0:
                    self.rfile.read(length)
                body = b"NOT_JSON_RESPONSE"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        bad_srv = ThreadingHTTPServer(("127.0.0.1", 0), PlainTextHandler)
        _start_bg(bad_srv)
        try:
            with tempfile.TemporaryDirectory() as td:
                cfg_path, cfg, fin_b, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td)
                try:
                    # 1) Thieu http:// -> ValueError
                    cfg["middleware"]["adapter_url"] = "localhost/no-scheme"
                    _write_json_atomic(cfg_path, cfg)
                    submit_enrollment_loose({**self.samples[0], "eventId": "EVT-C13-URL"}, config_path=cfg_path)
                    r_url = _poll_status(status_url, "EVT-C13-URL", "RETRY_PENDING", timeout=2.0)
                    self.assertIn("Unexpected error", r_url["last_error"])

                    # 2) Non-JSON 200 -> JSONDecodeError
                    cfg["middleware"]["adapter_url"] = f"http://127.0.0.1:{bad_srv.server_address[1]}/plain"
                    _write_json_atomic(cfg_path, cfg)
                    submit_enrollment_loose({**self.samples[0], "eventId": "EVT-C13-JSON"}, config_path=cfg_path)
                    r_json = _poll_status(status_url, "EVT-C13-JSON", "RETRY_PENDING", timeout=2.0)
                    self.assertIn("Unexpected error", r_json["last_error"])

                    with urllib.request.urlopen(f"http://127.0.0.1:{mw.server_address[1]}/health", timeout=2.0) as h:
                        health = json.loads(h.read().decode("utf-8"))
                    self.assertTrue(health["worker_alive"])

                    # Sua lai adapter_url dung -> ca 2 tu DELIVERED ma khong can khoi dong lai Middleware
                    cfg["middleware"]["adapter_url"] = f"http://127.0.0.1:{adapter.server_address[1]}/adapter/charge"
                    _write_json_atomic(cfg_path, cfg)
                    self.assertEqual(_poll_status(status_url, "EVT-C13-URL", "DELIVERED", timeout=3.0)["status"], "DELIVERED")
                    self.assertEqual(_poll_status(status_url, "EVT-C13-JSON", "DELIVERED", timeout=3.0)["status"], "DELIVERED")
                finally:
                    mw_rt.stop(); mw.shutdown(); mw.server_close()
                    adapter.shutdown(); adapter.server_close()
                    fin_b.shutdown(); fin_b.server_close()
        finally:
            bad_srv.shutdown(); bad_srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
