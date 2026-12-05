"""Phien ban C - Academic Service C (HTTP dong bo + Config ngoai + Contract + Adapter).

Dung de doi chung cho yeu cau: "Khong ket luan phuong thuc HTTP luon chat":
- Van dung HTTP POST dong bo, khong qua Middleware.
- Nhung doc dia chi tu config ngoai (hoac ACADEMIC_C_ADAPTER_URL),
  phat Canonical Event v1 (khong nhung cong thuc tinh tien) va di qua Finance Adapter.
-> Chieu Location, Data Schema, Interface, Business Rule van LOOSE;
   chi chieu Temporal (thoi diem) con phu thuoc dong bo vao Finance/Adapter.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from version_b_loose.academic_b import build_canonical_event


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "version_c_config.json"


def load_academic_c_config(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as f:
        cfg = json.load(f)["academic_c"]
    env_url = os.environ.get("ACADEMIC_C_ADAPTER_URL")
    if env_url:
        cfg["adapter_url"] = env_url
    return cfg


def submit_enrollment_http_loose(
    enrollment: dict[str, Any],
    config_path: Path = DEFAULT_CONFIG_PATH,
    adapter_url_override: str | None = None,
) -> dict[str, Any]:
    """Gui Canonical Event v1 dong bo qua HTTP toi Finance Adapter."""
    cfg = load_academic_c_config(config_path)
    target_url = adapter_url_override or cfg["adapter_url"]
    timeout_sec = float(cfg.get("request_timeout_sec", 1.0))
    event = build_canonical_event(enrollment)

    req = urllib.request.Request(
        target_url,
        data=json.dumps(event, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return {
                "accepted": True,
                "http_status": resp.status,
                "finance_response": body,
                "error": None,
            }
    except urllib.error.HTTPError as http_err:
        err_body = http_err.read().decode("utf-8", errors="replace")
        return {
            "accepted": False,
            "http_status": http_err.code,
            "finance_response": err_body,
            "error": f"HTTP {http_err.code}: {err_body}",
        }
    except Exception as exc:
        return {
            "accepted": False,
            "http_status": None,
            "finance_response": None,
            "error": str(exc),
        }
