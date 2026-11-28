import os
import re
import socket
import ssl
import time
from ipaddress import ip_address

import httpx
from dotenv import load_dotenv


IP_CHECK_URL = "https://api.ipinfo.io/lite/me"

def failure(error_code, message, recommendation, status_code=None):
    return {
        "status": "failed",
        "error_code": error_code,
        "error": message,
        "recommendation": recommendation,
        "status_code": status_code
    }


def classify_http_error(status_code):

    errors = {
        401: (
            "UNAUTHORIZED",
            "Destination authentication is required",
            "Check destination authentication requirements"
        ),
        403: (
            "ACCESS_FORBIDDEN",
            "The request was forbidden",
            "Check destination and proxy access restrictions"
        ),
        407: (
            "PROXY_AUTH_ERROR",
            "Proxy authentication failed or is required",
            "Verify proxy credentials and authentication method"
        ),
        429: (
            "RATE_LIMITED",
            "Too many requests",
            "Reduce request frequency and respect Retry-After"
        ),
        502: (
            "BAD_GATEWAY",
            "Gateway or upstream server failure",
            "Investigate the gateway and destination availability"
        ),
        503: (
            "SERVICE_UNAVAILABLE",
            "The service is temporarily unavailable",
            "Check service status and retry later if appropriate"
        )
    }

    code, message, recommendation = errors.get(
        status_code,
        (
            "HTTP_ERROR",
            f"HTTP request failed with status {status_code}",
            "Investigate the HTTP response"
        )
    )

    return failure(
        code, message, recommendation, status_code
    )


def classify_connection_error(exc):

    current = exc
    visited = set()

    while current is not None and id(current) not in visited:

        visited.add(id(current))

        if isinstance(current, socket.gaierror):
            return failure(
                "DNS_ERROR",
                "Hostname resolution failed",
                "Check the hostname and DNS configuration"
            )

        if isinstance(current, ssl.SSLError):
            return failure(
                "TLS_ERROR",
                "TLS connection or certificate verification failed",
                "Check certificate trust and TLS configuration"
            )

        current = current.__cause__ or current.__context__

    return failure(
        "CONNECTION_ERROR",
        "Unable to establish a network connection",
        "Check network connectivity, hostname and port"
    )


def check_connection(proxy_url=None):

    load_dotenv(override=True, interpolate=False)

    token = os.getenv("IPINFO_TOKEN")

    if not token:
        return failure(
            "MISSING_API_TOKEN",
            "IPinfo API token is missing",
            "Add IPINFO_TOKEN to the .env file"
        )

    headers = {
        "Authorization": f"Bearer {token}"
    }

    try:
        with httpx.Client(
            proxy=proxy_url,
            timeout=15.0,
            trust_env=False
        ) as client:

            start = time.perf_counter()

            response = client.get(
                IP_CHECK_URL,
                headers=headers
            )

            response.raise_for_status()

            latency = round(
                (time.perf_counter() - start) * 1000, 2
            )

            data = response.json()
            exit_ip = str(ip_address(data["ip"]))

            return {
                "status": "success",
                "ip": exit_ip,
                "country": data.get("country_code"),
                "country_name": data.get("country"),
                "asn": data.get("asn"),
                "organization": data.get("as_name"),
                "latency_ms": latency,
                "status_code": response.status_code
            }

    except httpx.ProxyError as exc:

        match = re.match(r"^(\d{3})\b", str(exc))

        if match:
            return classify_http_error(int(match.group(1)))

        return failure(
            "PROXY_TUNNEL_ERROR",
            "Proxy connection or tunnel failed",
            "Check proxy configuration and gateway availability"
        )

    except httpx.ConnectTimeout:
        return failure(
            "CONNECT_TIMEOUT",
            "Connection attempt timed out",
            "Check gateway availability and connection timeout"
        )

    except httpx.ReadTimeout:
        return failure(
            "READ_TIMEOUT",
            "The server took too long to respond",
            "Check destination responsiveness"
        )

    except httpx.ConnectError as exc:
        return classify_connection_error(exc)

    except httpx.HTTPStatusError as exc:
        result = classify_http_error(
        exc.response.status_code
    )

        result["error_source"] = "http_response"
        result["retry_after"] = exc.response.headers.get(
        "Retry-After"
    )

        return result

    except httpx.RequestError:
        return failure(
            "REQUEST_ERROR",
            "HTTP request failed",
            "Investigate the network connection"
        )

    except (ValueError, KeyError, TypeError, ImportError):
        return failure(
            "INVALID_CONFIG_OR_RESPONSE",
            "Invalid configuration or unexpected response",
            "Verify proxy settings and endpoint response format"
        )


def verify_location(proxy_result, expected_country):

    if proxy_result["status"] != "success":
        return {
            "status": "skipped",
            "reason": "Proxy connection failed"
        }

    detected_country = proxy_result.get("country")

    expected_country = (
        expected_country or ""
    ).strip().upper()

    if not expected_country:
        return {
            "status": "skipped",
            "reason": "No expected country configured"
        }

    if not detected_country:
        return {
            "status": "unknown",
            "reason": "Geolocation data unavailable"
        }

    if detected_country.upper() == expected_country:
        return {
            "status": "passed",
            "expected_country": expected_country,
            "detected_country": detected_country
        }

    return {
        "status": "failed",
        "error_code": "GEO_MISMATCH",
        "expected_country": expected_country,
        "detected_country": detected_country,
        "recommendation": (
            "Verify proxy country configuration "
            "and cross-check geolocation data"
        )
    }
