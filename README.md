
# ProxyDoctor

A Python-based proxy diagnostics and performance benchmarking
toolkit for web scraping engineers, developers, and technical
support teams.

ProxyDoctor helps identify proxy connectivity, authentication,
geolocation, performance, and IP consistency issues through
structured diagnostics and concurrent testing.

![Python](https://img.shields.io/badge/Python-3.13-blue)
![HTTPX](https://img.shields.io/badge/HTTP-HTTPX-orange)
[![ProxyDoctor CI](https://github.com/shariqmumtaz-commits/proxydoctor/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shariqmumtaz-commits/proxydoctor/actions/workflows/ci.yml)

## Features

- Direct and proxied connection diagnostics
- Proxy authentication verification
- Exit IP detection and comparison
- Country verification and ASN detection using IPinfo Lite
- Structured HTTP and network error classification
- Proxy performance benchmarking
- Average, median, minimum, maximum, and P95 latency
- Concurrent proxy testing with configurable limits
- Exit IP consistency verification
- Rate-limit detection and queued request protection
- Structured JSON report generation
- Sensitive field removal from generated reports
- Automated testing with Pytest
- GitHub Actions CI configuration

## Architecture

```mermaid
flowchart TD
    A[CLI and Configuration] --> B[Diagnostic Engine]
    B --> C[HTTPX Client]
    C --> D[Proxy Gateway]
    D --> E[IPinfo Lite API]
    C --> E
    E --> F[Response Validation]
    F --> G[Error Classification]
    F --> H[Performance Metrics]
    G --> I[Terminal Output]
    H --> I
    G --> J[JSON Reports]
    H --> J
```

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core implementation |
| HTTPX | HTTP requests and proxy authentication |
| Asyncio | Concurrent task orchestration |
| Rich | Terminal interface |
| Argparse | Command-line interface |
| IPinfo Lite | IP geolocation and ASN information |
| Python-dotenv | Environment configuration |
| Pytest | Automated testing |
| GitHub Actions | Continuous integration |

## Project Structure

```text
proxydoctor/
├── .github/
│   └── workflows/
│       └── ci.yml
├── tests/
│   └── test_proxydoctor.py
├── batch.py
├── benchmark.py
├── diagnostics.py
├── reporting.py
├── main.py
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
└── LICENSE
```

## Installation

Python 3.13 was used during development.

Clone the repository and navigate into its directory.

```bash
git clone https://github.com/shariqmumtaz-commits/proxydoctor.git
cd proxydoctor
```

Create a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a local configuration file:

```bash
cp .env.example .env
```

## Configuration

Configure your authorized proxy credentials and IPinfo API
token inside `.env`.

```dotenv
PROXY_HOST=your_proxy_host
PROXY_PORT=your_proxy_port
PROXY_USERNAME=your_username
PROXY_PASSWORD="your_password"
EXPECTED_COUNTRY=DE
IPINFO_TOKEN=your_api_token
```

Never commit actual credentials or API tokens.

## Usage

### Single Proxy Diagnostics

```bash
python main.py
```

Performs direct and proxy connection tests, geolocation
verification, sequential benchmarking, IP consistency checks,
and JSON report generation for completed benchmarks.

### Batch Proxy Testing

Create a local `proxies.txt` file using the following format:

```text
host:port:username:password
```

Add one authorized proxy per line.

Run concurrent diagnostics:

```bash
python batch.py --limit 3 --concurrency 2
```

Run sequential diagnostics:

```bash
python batch.py --limit 3 --concurrency 1
```

Display available command-line options:

```bash
python batch.py --help
```

## Error Classification

| Error Code | Description |
|---|---|
| PROXY_AUTH_ERROR | Proxy authentication failure |
| DNS_ERROR | Hostname resolution failure |
| TLS_ERROR | TLS or certificate failure |
| CONNECT_TIMEOUT | Connection establishment timeout |
| READ_TIMEOUT | Response timeout |
| GEO_MISMATCH | Unexpected proxy country |
| RATE_LIMITED | HTTP 429 response |
| ACCESS_FORBIDDEN | HTTP 403 response |
| SERVICE_UNAVAILABLE | HTTP 503 response |
| RATE_LIMIT_STOP | Queued test skipped after rate limiting |

## Benchmark Results

The following measurements were obtained during development
using real Webshare datacenter proxies.

### Single Proxy Benchmark

| Metric | Observed Result |
|---|---:|
| Total requests | 5 |
| Successful requests | 5 |
| Success rate | 100% |
| Average latency | 247.44 ms |
| Median latency | 243.78 ms |
| P95 latency | 264.98 ms |
| Unique exit IPs | 1 |
| IP consistency | Consistent |

### Concurrent Batch Benchmark

| Proxy | Country | Status | Latency |
|---|---|---|---:|
| 1 | GB | PASS | 546.53 ms |
| 2 | ES | PASS | 646.38 ms |
| 3 | US | PASS | 1040.41 ms |

- Concurrency limit: 2
- Total batch duration: 1.71 seconds
- Successful proxy tests: 3/3

These measurements represent individual development tests,
not guaranteed provider performance or long-term reliability.

## Rate-Limit Protection

When an HTTP 429 response is detected during batch testing,
a shared asyncio Event signals queued tasks to stop launching
additional requests.

Already-running requests may complete normally. Skipped tests are displayed
separately from failed tests. Retry-After
information is displayed when available.

ProxyDoctor does not automatically bypass rate limits.

## JSON Reports

Diagnostic and batch reports are stored locally in the
`reports/` directory.

Known sensitive fields, including raw IP addresses and
credentials, are removed from exported structured results.

Review reports before sharing them externally.

## Testing

Run the automated test suite:

```bash
python -m pytest tests/ -v
```

The initial release passed 14 tests. The suite also includes regression
tests for single-proxy report export and one-pass batch execution.
See the live CI badge for the current workflow status.

Tests cover:

- Geolocation verification
- HTTP error classification
- Percentile calculations
- Invalid benchmark configuration
- Exit IP consistency
- Sensitive field removal
- JSON report generation
- Rate-limit protection
- CLI report generation and skipped-result handling

External network responses are simulated where necessary,
allowing tests to run without commercial proxy credentials.

## Engineering Challenges

During development, several real-world issues were encountered:

- DNS resolution failures
- HTTP 407 proxy authentication errors
- HTTP 429 rate limiting
- HTTP 403 API authentication errors

These challenges informed the implementation of structured
error classification, separate proxy authentication parameters,
authenticated IPinfo requests, and rate-limit protection.

## Limitations

- Concurrent execution uses asyncio with worker threads
  around synchronous HTTPX requests.
- Geolocation accuracy depends on IPinfo.
- IP consistency is measured over a limited observation window.
- Performance measurements include network and endpoint overhead.
- Residential rotation and provider-specific sticky-session
  guarantees have not yet been validated.

## Future Improvements

- Native asynchronous HTTPX networking
- Provider-specific session verification
- Historical benchmark comparisons
- Additional configurable diagnostic endpoints
- SOCKS5 testing

## Responsible Usage

Use ProxyDoctor only with authorized proxy infrastructure
and respect provider policies, API quotas, and access restrictions.

## License

MIT License.
