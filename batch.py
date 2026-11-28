
import asyncio
import time
import httpx

from pathlib import Path
from rich.console import Console
from rich.table import Table

from diagnostics import check_connection
import argparse
from reporting import save_report

console = Console()

PROXY_FILE = Path(__file__).with_name("proxies.txt")


def load_proxies(filename=PROXY_FILE):

    proxies = []

    with open(filename, "r") as file:

        for line_number, line in enumerate(file, start=1):

            line = line.strip()

            if not line:
                continue

            parts = line.split(":", 3)

            if len(parts) != 4:
                console.print(
                    f"[yellow]Invalid proxy format "
                    f"on line {line_number}[/yellow]"
                )
                continue

            host, port, username, password = parts

            if not all(parts) or not port.isdigit():
                console.print(
                    f"[yellow]Invalid proxy configuration "
                    f"on line {line_number}[/yellow]"
                )
                continue

            if not 1 <= int(port) <= 65535:
                continue

            try:
                proxy = httpx.Proxy(
                    url=f"http://{host}:{port}",
                    auth=(username, password)
                )

            except (ValueError, httpx.InvalidURL):
                console.print(
                    f"[yellow]Invalid proxy address "
                    f"on line {line_number}[/yellow]"
                )
                continue

            proxies.append(proxy)

    return proxies



async def test_proxy(
    proxy,
    proxy_id,
    semaphore,
    stop_event
):

    async with semaphore:

        if stop_event.is_set():
            return {
                "proxy_id": proxy_id,
                "status": "skipped",
                "error_code": "RATE_LIMIT_STOP"
            }

        result = await asyncio.to_thread(
            check_connection,
            proxy
        )

        if result.get("error_code") == "RATE_LIMITED":

            stop_event.set()

            console.print(
                "[yellow]Rate limit detected. "
                "Stopping queued requests.[/yellow]"
            )

            retry_after = result.get("retry_after")

            if retry_after:
                console.print(
                    "Retry-After:",
                    retry_after
                )

        return {
            "proxy_id": proxy_id,
            **result
        }


async def run_batch(proxies, concurrency=2):

    if concurrency < 1:
        raise ValueError("Concurrency must be positive")

    semaphore = asyncio.Semaphore(concurrency)

    stop_event = asyncio.Event()

    tasks = [
        test_proxy(
            proxy,
            index,
            semaphore,
            stop_event
        )
        for index, proxy in enumerate(
            proxies,
            start=1
        )
    ]

    return await asyncio.gather(*tasks)



def display_results(results):
    

    table = Table(title="ProxyDoctor — Batch Results")

    table.add_column("Proxy", style="cyan")
    table.add_column("Status")
    table.add_column("Country")
    table.add_column("Latency", justify="right")
    table.add_column("Error")

    for result in results:

        success = result["status"] == "success"

        status = (
            "[green]PASS[/green]"
            if success
            else "[red]FAIL[/red]"
        )

        latency = result.get("latency_ms")

        table.add_row(
            str(result["proxy_id"]),
            status,
            result.get("country") or "-",
            f"{latency} ms" if latency is not None else "-",
            result.get("error_code", "-")
        )

    console.print(table)

    successful = [
        result for result in results
        if result["status"] == "success"
    ]

    console.print(f"\nTotal proxies: {len(results)}")
    console.print(f"Successful: {len(successful)}")
    console.print(
        f"Failed: {len(results) - len(successful)}"
    )

    if successful:

        fastest = min(
            successful,
            key=lambda result: result["latency_ms"]
        )

        console.print(
            f"[green]Fastest proxy in this test: "
            f"Proxy {fastest['proxy_id']} "
            f"({fastest['latency_ms']} ms)[/green]"
        )



def main():

    parser = argparse.ArgumentParser(
        description="ProxyDoctor - Concurrent Proxy Diagnostics"
    )

    parser.add_argument(
        "--file",
        type=Path,
        default=PROXY_FILE,
        help="Path to the proxy list file"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=3,
        help="Maximum number of proxies to test"
    )

    parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help="Maximum simultaneous proxy tests"
    )

    args = parser.parse_args()

    if args.limit < 1:
        parser.error("Limit must be at least 1")

    if not 1 <= args.concurrency <= 3:
        parser.error("Concurrency must be between 1 and 3")

    if not args.file.is_file():
        parser.error("Proxy list file does not exist")

    proxies = load_proxies(args.file)[:args.limit]

    if not proxies:
        console.print("[red]No valid proxies found.[/red]")
        return

    console.print(
        "[bold cyan]Starting concurrent proxy testing..."
        "[/bold cyan]"
    )

    console.print(f"Proxies selected: {len(proxies)}")
    console.print(f"Concurrency: {args.concurrency}")

    start = time.perf_counter()

    results = asyncio.run(
        run_batch(
            proxies,
            concurrency=args.concurrency
        )
    )

    elapsed = time.perf_counter() - start

    display_results(results)

    
    start = time.perf_counter()

    results = asyncio.run(
        run_batch(
            proxies,
            concurrency=args.concurrency
        )
    )

    elapsed = time.perf_counter() - start

    display_results(results)

    report_path = save_report(
        "batch",
        {
            "concurrency": args.concurrency,
            "duration_seconds": round(elapsed, 2),
            "total_proxies": len(results),
            "proxies": results
        }
    )

    console.print(
        f"\n[green]Report saved: {report_path}[/green]"
    )

    console.print(
        f"\nTotal batch duration: {elapsed:.2f} seconds"
    )


if __name__ == "__main__":
    main()

