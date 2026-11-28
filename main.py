import os
import httpx

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.pretty import pprint

from diagnostics import check_connection, verify_location
from benchmark import run_benchmark
from reporting import save_report


load_dotenv(override=True, interpolate=False)

console = Console()

host = os.getenv("PROXY_HOST")
port = os.getenv("PROXY_PORT")
username = os.getenv("PROXY_USERNAME")
password = os.getenv("PROXY_PASSWORD")

expected_country = os.getenv("EXPECTED_COUNTRY")

proxy_url = None

if all([host, port, username, password]):
    proxy_url = httpx.Proxy(
        url=f"http://{host}:{port}",
        auth=(username, password)
    )


def main():

    console.print(
        Panel(
            "Proxy Diagnostics & Performance Toolkit",
            title="ProxyDoctor",
            border_style="cyan"
        )
    )

    console.print("\n[bold]Testing direct connection...[/bold]")

    direct_result = check_connection()
    pprint(direct_result)

    if proxy_url is None:
        console.print(
            "\n[yellow]Incomplete proxy configuration[/yellow]"
        )
        return

    console.print("\n[bold]Testing proxy connection...[/bold]")

    proxy_result = check_connection(proxy_url)
    pprint(proxy_result)

    if proxy_result["status"] != "success":
        console.print(
            "\n[red]Proxy diagnostics failed.[/red]"
        )
        return

    if direct_result["status"] == "success":

        if direct_result["ip"] != proxy_result["ip"]:
            console.print(
                "\n[green]Different exit IP detected.[/green]"
            )
        else:
            console.print(
                "\n[yellow]Exit IP has not changed.[/yellow]"
            )

    console.print("\n[bold]Verifying proxy location...[/bold]")

    location_result = verify_location(
        proxy_result,
        expected_country
    )

    pprint(location_result)

    if location_result["status"] == "passed":
        console.print(
            "\n[green]Geolocation verification passed.[/green]"
        )

    elif location_result["status"] == "failed":
        console.print(
            "\n[red]Geolocation mismatch detected.[/red]"
        )

    else:
        console.print(
            "\n[yellow]Geolocation could not be verified.[/yellow]"
        )
    benchmark_result = run_benchmark(
        proxy_url,
        requests_count=5
    )

    console.print("\n[bold]Benchmark results:[/bold]")

    pprint(benchmark_result)

    report_path = save_report(
        "diagnostics",
        {
            "direct_connection": direct_result,
            "proxy_connection": proxy_result,
            "geolocation": location_result,
            "benchmark": benchmark_result
        }
    )

    console.print(f"\n[green]Report saved: {report_path}[/green]")


if __name__ == "__main__":
    main()
