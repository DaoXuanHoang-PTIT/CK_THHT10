"""Phien ban A - Academic Service A (Tight Coupling).

Dac trung phu thuoc chat (Tight Coupling):
1. Location Coupling   : Gan cung URL http://127.0.0.1:8101/api/v1/tuition/charge trong ma nguon.
2. Data Schema Coupling: Tu tao payload theo ten truong noi bo v1 cua Finance ('ma_sv', 'so_tin_chi', ...).
3. Interface Coupling  : Goi thang endpoint REST noi bo khong co Adapter/Contract chung.
4. Business Rule Coupling: Tu tinh 'tong_tien_tu_tinh' voi don gia 480,000 gan cung trong Academic.
5. Temporal Coupling   : Goi HTTP dong bo; neu Finance cham (> timeout) hoac tat, Academic tu choi yeu cau.
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from typing import Any


# GAN CUNG VI TRI VA QUY TAC NGHIEP VU TRONG MA NGUON (TIGHT COUPLING)
HARDCODED_FINANCE_A_URL = "http://127.0.0.1:8101/api/v1/tuition/charge"
HARDCODED_PRICE_PER_CREDIT = 480000
SYNC_TIMEOUT_SEC = 1.0


def submit_enrollment_tight(
    enrollment: dict[str, Any],
    finance_url: str = HARDCODED_FINANCE_A_URL,
    timeout_sec: float = SYNC_TIMEOUT_SEC,
) -> dict[str, Any]:
    """Gui thong tin dang ky tu Academic A sang Finance A theo kieu Tight Coupling."""
    total_credits = sum(int(c["credits"]) for c in enrollment["courses"])

    # Quy tac tinh tien bi nhung cung trong Academic (Business Rule Coupling)
    self_calculated_tuition = total_credits * HARDCODED_PRICE_PER_CREDIT

    # Cau truc du lieu gan cung theo schema noi bo v1 cua Finance A (Data Coupling)
    tight_payload = {
        "ma_sv": enrollment["studentId"],
        "ho_ten": enrollment["studentName"],
        "so_tin_chi": total_credits,
        "he_dao_tao": enrollment["programType"],
        "tong_tien_tu_tinh": self_calculated_tuition,
    }

    req = urllib.request.Request(
        finance_url,
        data=json.dumps(tight_payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return {
                "accepted": True,
                "status": "COMPLETED_SYNC",
                "http_status": resp.status,
                "finance_response": body,
                "error": None,
            }
    except urllib.error.HTTPError as http_err:
        err_body = http_err.read().decode("utf-8", errors="replace")
        return {
            "accepted": False,
            "status": "FAILED_SCHEMA_OR_INTERFACE",
            "http_status": http_err.code,
            "finance_response": err_body,
            "error": f"HTTP {http_err.code}: {err_body}",
        }
    except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError) as net_err:
        return {
            "accepted": False,
            "status": "REJECTED_TEMPORAL_OR_LOCATION",
            "http_status": None,
            "finance_response": None,
            "error": f"Loi ket noi / timeout toi {finance_url}: {net_err}",
        }
