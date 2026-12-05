"""Phien ban B - Academic Service B (Loose Coupling).

Dac trung giam phu thuoc (Loose Coupling):
1. Location Decoupling     : Doc dia chi Middleware tu file config ngoai (config/version_b_config.json)
                             hoac bien moi truong ACADEMIC_MIDDLEWARE_URL.
2. Data & Interface        : Phat hanh Canonical Message Contract v1 on dinh, khong phu thuoc schema noi bo Finance.
3. Business Rule Decoupling: Khong tu tinh tien; chi gui du lieu nghiep vu dang ky sang Finance.
4. Temporal Decoupling     : Nhan HTTP 202 Accepted tu Middleware ngay ca khi Finance cham hoac offline.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "version_b_config.json"


def build_canonical_event(enrollment: dict[str, Any]) -> dict[str, Any]:
    """Tao thong diep theo hop dong chuan AcademicEnrollmentEvent_v1."""
    return {
        "schemaVersion": "1.0",
        "eventId": enrollment["eventId"],
        "studentId": enrollment["studentId"],
        "studentName": enrollment["studentName"],
        "programType": enrollment["programType"],
        "discountCode": enrollment["discountCode"],
        "semester": enrollment["semester"],
        "courses": [
            {
                "courseCode": c["courseCode"],
                "courseName": c["courseName"],
                "credits": int(c["credits"]),
                "hasLab": bool(c["hasLab"]),
            }
            for c in enrollment["courses"]
        ],
    }


def load_academic_b_config(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as f:
        cfg = json.load(f)["academic_b"]
    env_url = os.environ.get("ACADEMIC_MIDDLEWARE_URL")
    if env_url:
        cfg["middleware_url"] = env_url
    return cfg


def submit_enrollment_loose(
    enrollment: dict[str, Any],
    config_path: Path = DEFAULT_CONFIG_PATH,
    middleware_url_override: str | None = None,
) -> dict[str, Any]:
    """Gui Canonical Event v1 toi Middleware su dung cau hinh ngoai ma nguon."""
    cfg = load_academic_b_config(config_path)
    target_url = middleware_url_override or cfg["middleware_url"]
    timeout_sec = float(cfg.get("request_timeout_sec", 1.5))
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
                "middleware_response": body,
                "error": None,
            }
    except urllib.error.HTTPError as http_err:
        err_body = http_err.read().decode("utf-8", errors="replace")
        return {
            "accepted": False,
            "http_status": http_err.code,
            "middleware_response": err_body,
            "error": f"HTTP {http_err.code}: {err_body}",
        }
    except Exception as exc:
        return {
            "accepted": False,
            "http_status": None,
            "middleware_response": None,
            "error": str(exc),
        }


def get_enrollment_status(
    event_id: str,
    config_path: Path = DEFAULT_CONFIG_PATH,
    status_url_override: str | None = None,
) -> dict[str, Any]:
    """Truy van trang thai cuoi cung cua su kien qua status_url trong config."""
    cfg = load_academic_b_config(config_path)
    base_status_url = status_url_override or os.environ.get("ACADEMIC_STATUS_URL") or cfg["status_url"]
    timeout_sec = float(cfg.get("request_timeout_sec", 1.5))
    url = f"{base_status_url}?eventId={event_id}"
    with urllib.request.urlopen(url, timeout=timeout_sec) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    events = data.get("events", [])
    if not events:
        return {
            "found": False,
            "eventId": event_id,
            "status": "NOT_FOUND",
            "attempts": 0,
            "last_error": "",
            "result": None,
        }
    ev = events[0]
    return {
        "found": True,
        "eventId": event_id,
        "status": ev["status"],
        "attempts": ev["attempts"],
        "last_error": ev.get("last_error", ""),
        "result": ev.get("result"),
    }
