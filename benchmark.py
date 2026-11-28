
import time
import math

from statistics import mean, median
from collections import Counter

from diagnostics import check_connection


def calculate_p95(values):

    if not values:
        return None

    sorted_values = sorted(values)

    index = math.ceil(
        0.95 * len(sorted_values)
    ) - 1

    return sorted_values[index]


def run_benchmark(proxy_url, requests_count=5):

    if requests_count < 1:
        raise ValueError("Request count must be positive")

    latencies = []
    errors = Counter()
    exit_ips = set()

    successful = 0
    failed = 0

    for request_number in range(1, requests_count + 1):

        result = check_connection(proxy_url)

        if result["status"] == "success":

            successful += 1

            latency = result["latency_ms"]

            latencies.append(latency)
            exit_ips.add(result["ip"])

            print(
                f"Request {request_number}/{requests_count}"
                f" - SUCCESS - {latency} ms"
            )

        else:

            failed += 1

            error_code = result.get(
                "error_code",
                "UNKNOWN_ERROR"
            )

            errors[error_code] += 1

            print(
                f"Request {request_number}/{requests_count}"
                f" - FAILED - {error_code}"
            )

            if error_code in {
                "PROXY_AUTH_ERROR",
                "RATE_LIMITED",
                "ACCESS_FORBIDDEN",
                "UNAUTHORIZED"
            }:
                print("Benchmark stopped due to access error.")

                if result.get("retry_after"):
                    print(
                        "Retry-After:",
                        result["retry_after"]
                    )

                break

        if request_number < requests_count:
            time.sleep(1)

    attempted = successful + failed

    # Session consistency verification

    if successful < 2:
        session_status = "INSUFFICIENT_DATA"

    elif len(exit_ips) == 1:
        session_status = "CONSISTENT"

    else:
        session_status = "IP_CHANGED"

    return {
        "requested": requests_count,
        "total_requests": attempted,
        "successful_requests": successful,
        "failed_requests": failed,
        "success_rate": round(
            successful / attempted * 100, 2
        ),
        "average_latency_ms": round(
            mean(latencies), 2
        ) if latencies else None,
        "median_latency_ms": round(
            median(latencies), 2
        ) if latencies else None,
        "min_latency_ms": min(
            latencies
        ) if latencies else None,
        "max_latency_ms": max(
            latencies
        ) if latencies else None,
        "p95_latency_ms": calculate_p95(latencies),
        "unique_exit_ips": len(exit_ips),
        "session_status": session_status,
        "session_samples": successful,
        "error_breakdown": dict(errors)
    }
