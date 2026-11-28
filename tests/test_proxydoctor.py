import asyncio
import json
import sys

import pytest

import batch
import benchmark
import reporting

from diagnostics import (
    verify_location,
    classify_http_error
)


def test_correct_country():

    result = {
        "status": "success",
        "country": "DE"
    }

    location = verify_location(result, "DE")

    assert location["status"] == "passed"


def test_country_mismatch():

    result = {
        "status": "success",
        "country": "DE"
    }

    location = verify_location(result, "US")

    assert location["status"] == "failed"
    assert location["error_code"] == "GEO_MISMATCH"


def test_missing_geolocation():

    result = {
        "status": "success",
        "country": None
    }

    location = verify_location(result, "DE")

    assert location["status"] == "unknown"


@pytest.mark.parametrize(
    "status_code, expected_error",
    [
        (407, "PROXY_AUTH_ERROR"),
        (429, "RATE_LIMITED"),
        (403, "ACCESS_FORBIDDEN"),
        (503, "SERVICE_UNAVAILABLE")
    ]
)
def test_http_error_classification(
    status_code,
    expected_error
):

    result = classify_http_error(status_code)

    assert result["status"] == "failed"
    assert result["error_code"] == expected_error
    assert result["status_code"] == status_code


def test_p95_calculation():

    latencies = [100, 200, 300, 400, 500]

    assert benchmark.calculate_p95(latencies) == 500


def test_empty_latency():

    assert benchmark.calculate_p95([]) is None


def test_invalid_request_count():

    with pytest.raises(ValueError):

        benchmark.run_benchmark(
            None,
            requests_count=0
        )


def test_session_consistency(monkeypatch):

    def mock_connection(proxy):

        return {
            "status": "success",
            "ip": "192.0.2.10",
            "latency_ms": 200
        }

    monkeypatch.setattr(
        benchmark,
        "check_connection",
        mock_connection
    )

    monkeypatch.setattr(
        benchmark.time,
        "sleep",
        lambda seconds: None
    )

    result = benchmark.run_benchmark(
        None,
        requests_count=3
    )

    assert result["success_rate"] == 100
    assert result["unique_exit_ips"] == 1
    assert result["session_status"] == "CONSISTENT"


def test_sensitive_data_removal():

    data = {
        "ip": "192.0.2.10",
        "username": "testuser",
        "password": "testpassword",
        "country": "DE",
        "latency_ms": 250
    }

    result = reporting.remove_sensitive_fields(data)

    assert "ip" not in result
    assert "username" not in result
    assert "password" not in result
    assert result["country"] == "DE"


def test_json_report_creation(
    tmp_path,
    monkeypatch
):

    monkeypatch.setattr(
        reporting,
        "REPORT_DIR",
        tmp_path
    )

    filename = reporting.save_report(
        "test",
        {
            "status": "success",
            "country": "DE",
            "ip": "192.0.2.10"
        }
    )

    assert filename.exists()

    data = json.loads(filename.read_text())

    assert data["tool"] == "ProxyDoctor"
    assert data["report_type"] == "test"
    assert data["results"]["status"] == "success"
    assert "ip" not in data["results"]


def test_batch_rate_limit(monkeypatch):

    calls = []

    def mock_connection(proxy):

        calls.append(proxy)

        return {
            "status": "failed",
            "error_code": "RATE_LIMITED",
            "status_code": 429
        }

    monkeypatch.setattr(
        batch,
        "check_connection",
        mock_connection
    )

    results = asyncio.run(
        batch.run_batch(
            ["proxy1", "proxy2", "proxy3"],
            concurrency=1
        )
    )

    assert len(calls) == 1
    assert results[0]["status"] == "failed"
    assert results[1]["status"] == "skipped"
    assert results[2]["status"] == "skipped"

def test_batch_cli_runs_once_and_reports_skips(tmp_path, monkeypatch, capsys):
    proxy_file = tmp_path / "proxies.txt"
    proxy_file.write_text("placeholder")
    monkeypatch.setattr(sys, "argv", [
        "batch.py", "--file", str(proxy_file),
        "--limit", "3", "--concurrency", "1"
    ])
    monkeypatch.setattr(batch, "load_proxies", lambda path: ["p1", "p2", "p3"])
    monkeypatch.setattr(reporting, "REPORT_DIR", tmp_path)
    calls = []

    def mock_connection(proxy):
        calls.append(proxy)
        return {
            "status": "failed",
            "error_code": "RATE_LIMITED",
            "status_code": 429
        }

    monkeypatch.setattr(batch, "check_connection", mock_connection)

    batch.main()

    assert calls == ["p1"]
    output = capsys.readouterr().out
    assert "Failed: 1" in output
    assert "Skipped: 2" in output
    assert "SKIP" in output
    reports = list(tmp_path.glob("batch_*.json"))
    assert len(reports) == 1
    data = json.loads(reports[0].read_text())
    assert [r["status"] for r in data["results"]["proxies"]] == [
        "failed", "skipped", "skipped"
    ]


def test_single_proxy_cli_saves_report(tmp_path, monkeypatch):
    # Avoid reading local credentials during import.
    import dotenv
    monkeypatch.setattr(dotenv, "load_dotenv", lambda **kwargs: None)
    for key in ("PROXY_HOST", "PROXY_PORT", "PROXY_USERNAME", "PROXY_PASSWORD"):
        monkeypatch.delenv(key, raising=False)

    import main

    proxy = object()
    monkeypatch.setattr(main, "proxy_url", proxy)
    monkeypatch.setattr(main, "expected_country", "DE")
    monkeypatch.setattr(reporting, "REPORT_DIR", tmp_path)

    def mock_connection(selected_proxy=None):
        return {
            "status": "success",
            "ip": "192.0.2.10" if selected_proxy is None else "192.0.2.20",
            "country": "LT" if selected_proxy is None else "DE",
            "latency_ms": 200,
            "status_code": 200
        }

    monkeypatch.setattr(main, "check_connection", mock_connection)
    monkeypatch.setattr(main, "run_benchmark", lambda proxy, requests_count: {
        "successful_requests": requests_count,
        "session_status": "CONSISTENT"
    })

    main.main()

    reports = list(tmp_path.glob("diagnostics_*.json"))
    assert len(reports) == 1
    data = json.loads(reports[0].read_text())
    results = data["results"]
    assert results["geolocation"]["status"] == "passed"
    assert results["benchmark"]["successful_requests"] == 5
    assert "ip" not in results["direct_connection"]
    assert "ip" not in results["proxy_connection"]
