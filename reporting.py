
import json

from pathlib import Path
from datetime import datetime, timezone


REPORT_DIR = Path(__file__).parent / "reports"


def remove_sensitive_fields(data):

    if isinstance(data, dict):
        return {
            key: remove_sensitive_fields(value)
            for key, value in data.items()
            if key.lower() not in {
                "ip",
                "password",
                "username",
                "token",
                "proxy_url",
                "authorization"
            }
        }

    if isinstance(data, list):
        return [
            remove_sensitive_fields(item)
            for item in data
        ]

    return data


def save_report(report_type, results):

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    now = datetime.now(timezone.utc)

    timestamp = now.strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    filename = REPORT_DIR / (
        f"{report_type}_{timestamp}.json"
    )

    report = {
        "tool": "ProxyDoctor",
        "report_type": report_type,
        "generated_at": now.isoformat(),
        "results": remove_sensitive_fields(results)
    }

    with filename.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    return filename
