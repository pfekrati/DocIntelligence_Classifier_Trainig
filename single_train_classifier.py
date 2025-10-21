"""Single-file script to run batch layout analysis on prefixes and build a classifier.
Usage (after creating .env):
    python single_train_classifier.py --classifier-id my_classifier
Dry run:
    DRY_RUN=true python single_train_classifier.py --dry-run
"""
from __future__ import annotations
import os
import argparse
import time
import typing as t
import re
import requests
from dotenv import load_dotenv

# Optional rich output; fallback gracefully if not installed
try:
    from rich.console import Console
    from rich.table import Table
    from rich.rule import Rule
except ImportError:  # minimal fallback
    class Console:
        def print(self, *a, **k):
            print(*a)
        def log(self, *a, **k):
            print(*a)
    class Table:
        def __init__(self, title: str = ""):
            self.title = title
            self.rows = []
        def add_column(self, *a, **k):
            pass
        def add_row(self, *row):
            self.rows.append(row)
    def Rule(title: str):
        return f"---- {title} ----"

console = Console()

REQUIRED_VARS = [
    "AZURE_DOCINTEL_ENDPOINT",
    "AZURE_DOCINTEL_KEY",
    "AZURE_TRAIN_CONTAINER_URL",
    "AZURE_RESULT_CONTAINER_SAS_URL",
    "CLASSIFIER_ID"
]

# Settings loader inline
class Settings:
    def __init__(self) -> None:
        load_dotenv()
        self.dry_run_flag = os.getenv("DRY_RUN", "false").lower() == "true"
        missing = [v for v in REQUIRED_VARS if not os.getenv(v)]
        if missing and not self.dry_run_flag:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
        self.endpoint = (os.getenv("AZURE_DOCINTEL_ENDPOINT") or "https://placeholder.cognitiveservices.azure.com").rstrip('/')
        self.key = os.getenv("AZURE_DOCINTEL_KEY") or "PLACEHOLDER_KEY"
        self.train_container_url = (os.getenv("AZURE_TRAIN_CONTAINER_URL") or "https://placeholder.blob.core.windows.net/container").rstrip('/')
        self.result_container_sas_url = os.getenv("AZURE_RESULT_CONTAINER_SAS_URL") or "https://placeholder.blob.core.windows.net/container?sig=placeholder"
        self.classifier_id = os.getenv("CLASSIFIER_ID") or "dry_run_classifier"
        self.pages = os.getenv("PAGES", "1-5")
        self.locale = os.getenv("LOCALE", "en-US")
        self.string_index_type = os.getenv("STRING_INDEX_TYPE", "textElements")
        self.api_version = os.getenv("DOCINTEL_API_VERSION", "2024-11-30")

settings = Settings()

# Simple HTTP client inline
class HttpClient:
    def __init__(self, endpoint: str, key: str, api_version: str) -> None:
        self.endpoint = endpoint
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

# Polling helper

def poll_operation(client: HttpClient, operation_url: str, get_status: t.Callable[[dict], str], timeout_sec: int = 1800, initial_delay: float = 2.0, max_delay: float = 15.0) -> dict:
    start = time.time()
    attempt = 0
    while True:
        attempt += 1
        data = client.get(operation_url).json()
        status = get_status(data).lower()
        if status in {"succeeded", "failed", "canceled"}:
            return data
        if time.time() - start > timeout_sec:
            raise TimeoutError(f"Polling timeout after {timeout_sec} seconds: {operation_url}")
        delay = min(initial_delay * (2 ** (attempt - 1)), max_delay)
        console.log(f"[poll] status={status} attempt={attempt} next_wait={delay:.1f}s")
        time.sleep(delay)

# Prefix discovery inline (simplified) using azure-storage-blob; optional fallback
try:
    from azure.storage.blob import ContainerClient
except ImportError:
    ContainerClient = None

PREFIX_TRAIN_SUB = "train/"

def list_prefixes(container_url: str) -> list[str]:
    if settings.dry_run_flag:
        return ["SampleTypeA", "SampleTypeB"]
    if not ContainerClient:
        raise RuntimeError("azure-storage-blob not installed; pip install azure-storage-blob")
    client = ContainerClient.from_container_url(container_url)
    prefixes: set[str] = set()
    pattern = re.compile(r"([^/]+)/" + re.escape(PREFIX_TRAIN_SUB))
    for blob in client.list_blobs(name_starts_with=""):
        m = pattern.match(blob.name)
        if m:
            prefixes.add(m.group(1))
    return sorted(prefixes)

# Analyze batch submission inline
ANALYZE_BATCH_PATH = "/documentintelligence/documentModels/prebuilt-layout:analyzeBatch"
CLASSIFIER_BUILD_PATH = "/documentintelligence/documentClassifiers:build"


def submit_analyze_batch(client: HttpClient, prefix: str) -> str:
    body = {
        "azureBlobSource": {
            "containerUrl": settings.train_container_url,
            "prefix": f"{prefix}/{PREFIX_TRAIN_SUB}"
        },
        "resultContainerUrl": settings.result_container_sas_url,
        "resultPrefix": f"{prefix}/{PREFIX_TRAIN_SUB}",
        "overwriteExisting": True
    }
    params = {
        "api-version": settings.api_version,
        "locale": settings.locale,
        "stringIndexType": settings.string_index_type,
        "pages": settings.pages
    }
    resp = client.post(ANALYZE_BATCH_PATH, json=body, params=params)
    op_location = resp.headers.get("Operation-Location")
    if not op_location:
        raise RuntimeError("Missing Operation-Location header for analyze batch")
    return op_location


def build_classifier(client: HttpClient, prefixes: list[str], classifier_id: str, base_classifier_id: str | None) -> str:
    doc_types: dict[str, dict] = {}
    for prefix in prefixes:
        doc_types[prefix] = {
            "azureBlobSource": {
                "containerUrl": settings.train_container_url,
                "prefix": f"{prefix}/{PREFIX_TRAIN_SUB}"
            }
        }
    body: dict[str, t.Any] = {
        "classifierId": classifier_id,
        "docTypes": doc_types
    }
    if base_classifier_id:
        body["baseClassifierId"] = base_classifier_id
    resp = client.post(CLASSIFIER_BUILD_PATH, json=body)
    op_location = resp.headers.get("Operation-Location")
    if not op_location:
        raise RuntimeError("Missing Operation-Location header for classifier build")
    return op_location

# CLI

def parse_args():
    p = argparse.ArgumentParser(description="Single-file batch analyze + classifier build")
    p.add_argument("--classifier-id", default=settings.classifier_id)
    p.add_argument("--prefix-filter", default=None)
    p.add_argument("--fail-fast", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--base-classifier-id", default=None)
    p.add_argument("--skip-analyze", action="store_true", help="Skip batch analyze and just build classifier")
    return p.parse_args()


def print_prefix_table(prefixes: list[str]):
    table = Table(title="Discovered Prefixes")
    try:
        table.add_column("#")
        table.add_column("Prefix")
    except Exception:
        pass
    for i, p in enumerate(prefixes, 1):
        try:
            table.add_row(str(i), p)
        except Exception:
            console.print(f"{i}\t{p}")
    console.print(table)


def main():
    args = parse_args()
    # Dry-run flag can come from either env or CLI
    if args.dry_run:
        settings.dry_run_flag = True
    client = HttpClient(settings.endpoint, settings.key, settings.api_version)

    prefixes = list_prefixes(settings.train_container_url)
    if args.prefix_filter:
        prefixes = [p for p in prefixes if args.prefix_filter in p]
    if not prefixes:
        console.print("[red]No prefixes discovered.[/red]")
        return
    print_prefix_table(prefixes)

    if args.dry_run:
        console.print("[yellow]Dry run: skipping remote operations.[/yellow]")
        return

    analyze_ops: dict[str, str] = {}
    if not args.skip_analyze:
        console.print(Rule("Submitting batch analyze jobs"))
        for prefix in prefixes:
            op_url = submit_analyze_batch(client, prefix)
            analyze_ops[prefix] = op_url
            console.print(f"Submitted analyze batch for {prefix} -> {op_url}")

        console.print(Rule("Polling batch analyze jobs"))
        failures = []
        for prefix, op_url in analyze_ops.items():
            result = poll_operation(client, op_url, lambda d: d.get("status", ""))
            status = result.get("status")
            if status != "succeeded":
                failures.append(prefix)
                console.print(f"[red]Analyze {prefix} status: {status}[/red]")
            else:
                console.print(f"[green]Analyze {prefix} succeeded." )
        if failures and args.fail_fast:
            console.print(f"[bold red]Aborting due to failures: {failures}[/bold red]")
            return
    else:
        console.print("[cyan]Skipping analyze step as requested.[/cyan]")

    console.print(Rule("Building classifier"))
    build_op = build_classifier(client, prefixes, args.classifier_id, args.base_classifier_id)
    console.print(f"Classifier build operation: {build_op}")
    build_result = poll_operation(client, build_op, lambda d: d.get("status", ""), timeout_sec=900)
    status = build_result.get("status")
    if status == "succeeded":
        console.print(f"[bold green]Classifier {args.classifier_id} build succeeded![/bold green]")
    else:
        console.print(f"[bold red]Classifier build failed: {status}\n{build_result}")

if __name__ == "__main__":
    main()
