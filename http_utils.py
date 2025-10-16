from __future__ import annotations
import time
import typing as t
import requests
from rich.console import Console
from rich.table import Table

console = Console()

class HttpClient:
    def __init__(self, endpoint: str, key: str, api_version: str) -> None:
        self.endpoint = endpoint
        self.key = key
        self.api_version = api_version
        self.session = requests.Session()
        self.session.headers.update({"Ocp-Apim-Subscription-Key": key})

    def post(self, path: str, json: dict, params: dict | None = None) -> requests.Response:
        url = f"{self.endpoint}{path}"
        params = params or {"api-version": self.api_version}
        resp = self.session.post(url, json=json, params=params)
        resp.raise_for_status()
        return resp

    def get(self, url_or_path: str, params: dict | None = None) -> requests.Response:
        if url_or_path.startswith("http"):
            url = url_or_path
            params = params or {}
        else:
            url = f"{self.endpoint}{url_or_path}"
            params = params or {"api-version": self.api_version}
        resp = self.session.get(url, params=params)
        resp.raise_for_status()
        return resp


def poll_operation(client: HttpClient, operation_url: str, get_status: t.Callable[[dict], str], timeout_sec: int = 1800, initial_delay: float = 2.0, max_delay: float = 15.0) -> dict:
    start = time.time()
    attempt = 0
    while True:
        attempt += 1
        resp = client.get(operation_url)
        data = resp.json()
        status = get_status(data).lower()
        if status in {"succeeded", "failed", "canceled"}:
            return data
        elapsed = time.time() - start
        if elapsed > timeout_sec:
            raise TimeoutError(f"Polling timeout after {timeout_sec} seconds for {operation_url}")
        delay = min(initial_delay * (2 ** (attempt - 1)), max_delay)
        console.log(f"[poll] status={status} attempt={attempt} next_wait={delay:.1f}s")
        time.sleep(delay)


def print_summary(title: str, rows: list[tuple[str, str]]):
    table = Table(title=title)
    table.add_column("Key", style="cyan")
    table.add_column("Value", style="green")
    for k, v in rows:
        table.add_row(k, v)
    console.print(table)
