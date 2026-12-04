"""Bo kiem thu so sanh Phien ban A (Tight Coupling) va Phien ban B (Loose Coupling)."""

from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

from version_a_tight.academic_a import submit_enrollment_tight
from version_a_tight.finance_a import create_finance_a_server
from version_b_loose.academic_b import submit_enrollment_loose
from version_b_loose.finance_adapter import create_adapter_server
from version_b_loose.finance_b import create_finance_b_server
from version_b_loose.middleware_broker import create_middleware_server


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _start_bg(srv) -> None:
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def _poll_status(status_url: str, event_id: str, expected: str, timeout: float = 4.0) -> dict:
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        with urllib.request.urlopen(f"{status_url}?eventId={event_id}", timeout=2.0) as resp:
            events = json.loads(resp.read().decode("utf-8")).get("events", [])
        if events:
            last = events[0]
            if last["status"] == expected:
                return last
        time.sleep(0.1)
    return last


class TestCouplingComparison(unittest.TestCase):
    """Kiem chung hanh vi Phien ban A vs Phien ban B trong 4 tinh huong + ngoai le."""

    @classmethod
    def setUpClass(cls) -> None:
        with (PROJECT_ROOT / "data" / "mock_enrollments.json").open("r", encoding="utf-8") as f:
            cls.samples = json.load(f)["sample_enrollments"]

    def _setup_version_b(self, tmpdir: str, schema_mode: str = "v1", delay_sec: float = 0.0):
        cfg_path = Path(tmpdir) / "cfg.json"
        fin_b, fin_state = create_finance_b_server("127.0.0.1", 0, schema_mode=schema_mode, delay_sec=delay_sec, verbose=False)
        _start_bg(fin_b)
        cfg = {
            "academic_b": {"middleware_url": "", "status_url": "", "request_timeout_sec": 1.5},
            "middleware": {
                "host": "127.0.0.1",
                "port": 0,
                "adapter_url": "",
                "delivery_timeout_sec": 0.4,
                "retry_interval_sec": 0.1,
                "max_retries": 20,
            },
            "adapter": {
                "host": "127.0.0.1",
                "port": 0,
                "finance_url": f"http://127.0.0.1:{fin_b.server_address[1]}/finance/internal/bill",
                "target_internal_schema": schema_mode,
                "request_timeout_sec": 0.4,
            },
            "finance_b": {"host": "127.0.0.1", "port": fin_b.server_address[1]},
        }
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        adapter, _ = create_adapter_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
        _start_bg(adapter)
        cfg["middleware"]["adapter_url"] = f"http://127.0.0.1:{adapter.server_address[1]}/adapter/charge"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        mw, mw_rt = create_middleware_server("127.0.0.1", 0, config_path=cfg_path, verbose=False)
        _start_bg(mw)
        status_url = f"http://127.0.0.1:{mw.server_address[1]}/events/status"
        cfg["academic_b"]["middleware_url"] = f"http://127.0.0.1:{mw.server_address[1]}/events/enrollment"
        cfg["academic_b"]["status_url"] = status_url
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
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
            # Academic A gan cung 480k/TC -> 7 * 480k = 3,360,000 (sai quy tac CLC + lab + giam 30%)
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
                self.assertEqual(ev["result"]["finalTuition"], 5155000)
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b.shutdown(); fin_b.server_close()

    def test_02_location_change_breaks_a_but_not_b(self) -> None:
        # Phien ban A: tro vao cong da dong (mo phong Finance doi cong ma khong sua code Academic)
        res_a = submit_enrollment_tight(self.samples[0], finance_url="http://127.0.0.1:59991/api/v1/tuition/charge", timeout_sec=0.3)
        self.assertFalse(res_a["accepted"])
        self.assertEqual(res_a["status"], "REJECTED_TEMPORAL_OR_LOCATION")

        with tempfile.TemporaryDirectory() as td:
            cfg_path, cfg, fin_b1, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td)
            try:
                fin_b1.shutdown(); fin_b1.server_close()
                fin_b2, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
                _start_bg(fin_b2)
                cfg["adapter"]["finance_url"] = f"http://127.0.0.1:{fin_b2.server_address[1]}/finance/internal/bill"
                cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

                ev_payload = {**self.samples[0], "eventId": "EVT-T02"}
                res_b = submit_enrollment_loose(ev_payload, config_path=cfg_path)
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
                ev_payload = {**self.samples[0], "eventId": "EVT-T03"}
                res_b = submit_enrollment_loose(ev_payload, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                ev = _poll_status(status_url, "EVT-T03", "DELIVERED")
                self.assertEqual(ev["status"], "DELIVERED")
                self.assertEqual(ev["result"]["internalSchemaUsed"], "v2")
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b_v2.shutdown(); fin_b_v2.server_close()

    def test_04_high_latency_rejects_a_but_b_accepts_and_recovers(self) -> None:
        fin_a_slow, _ = create_finance_a_server("127.0.0.1", 0, delay_sec=1.0, verbose=False)
        _start_bg(fin_a_slow)
        try:
            res_a = submit_enrollment_tight(
                self.samples[0],
                finance_url=f"http://127.0.0.1:{fin_a_slow.server_address[1]}/api/v1/tuition/charge",
                timeout_sec=0.3,
            )
            self.assertFalse(res_a["accepted"])
        finally:
            fin_a_slow.shutdown(); fin_a_slow.server_close()

        with tempfile.TemporaryDirectory() as td:
            cfg_path, _, fin_b, fin_state, adapter, mw, mw_rt, status_url = self._setup_version_b(td, delay_sec=1.0)
            try:
                ev_payload = {**self.samples[0], "eventId": "EVT-T04"}
                res_b = submit_enrollment_loose(ev_payload, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                self.assertEqual(res_b["http_status"], 202)
                fin_state.delay_sec = 0.0
                ev = _poll_status(status_url, "EVT-T04", "DELIVERED")
                self.assertEqual(ev["status"], "DELIVERED")
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b.shutdown(); fin_b.server_close()

    def test_05_finance_offline_and_recovery_plus_contract_error(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg_path, cfg, fin_b1, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td)
            try:
                fin_b1.shutdown(); fin_b1.server_close()
                ev_payload = {**self.samples[2], "eventId": "EVT-T05"}
                res_b = submit_enrollment_loose(ev_payload, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                time.sleep(0.35)
                mid = _poll_status(status_url, "EVT-T05", "RETRY_PENDING", timeout=1.0)
                self.assertEqual(mid["status"], "RETRY_PENDING")

                fin_b_up, _ = create_finance_b_server("127.0.0.1", 0, schema_mode="v1", verbose=False)
                _start_bg(fin_b_up)
                cfg["adapter"]["finance_url"] = f"http://127.0.0.1:{fin_b_up.server_address[1]}/finance/internal/bill"
                cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
                done = _poll_status(status_url, "EVT-T05", "DELIVERED", timeout=3.0)
                self.assertEqual(done["status"], "DELIVERED")
                fin_b_up.shutdown(); fin_b_up.server_close()

                # Contract violation check
                bad = {**self.samples[0], "eventId": "EVT-BAD", "courses": []}
                res_bad = submit_enrollment_loose(bad, config_path=cfg_path)
                self.assertFalse(res_bad["accepted"])
                self.assertEqual(res_bad["http_status"], 400)
                self.assertIn("CONTRACT_VIOLATION", res_bad["error"])
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()

    def test_06_queue_with_tight_schema_still_fails_dead_letter(self) -> None:
        """Chung minh Message Queue khong mac dinh long neu gui sai schema noi bo."""
        with tempfile.TemporaryDirectory() as td:
            cfg_path, cfg, fin_b_v2, _, adapter, mw, mw_rt, status_url = self._setup_version_b(td, schema_mode="v2")
            try:
                # Gia su adapter bi cau hinh sai ve v1 trong khi Finance B da doi sang v2 -> HTTP 400 -> DEAD_LETTER
                cfg["adapter"]["target_internal_schema"] = "v1"
                cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
                ev_payload = {**self.samples[0], "eventId": "EVT-DLQ"}
                res_b = submit_enrollment_loose(ev_payload, config_path=cfg_path)
                self.assertTrue(res_b["accepted"])
                dlq = _poll_status(status_url, "EVT-DLQ", "DEAD_LETTER", timeout=3.0)
                self.assertEqual(dlq["status"], "DEAD_LETTER")
                self.assertIn("INTERNAL_SCHEMA_MISMATCH", dlq["last_error"])
            finally:
                mw_rt.stop(); mw.shutdown(); mw.server_close()
                adapter.shutdown(); adapter.server_close()
                fin_b_v2.shutdown(); fin_b_v2.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
