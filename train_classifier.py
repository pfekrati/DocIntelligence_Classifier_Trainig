from __future__ import annotations
import argparse
from config import settings
from http_utils import HttpClient, print_summary
from blob_utils import list_prefixes
from analyze_batch import submit_analyze_batch, poll_analyze_batch
from classifier_build import build_classifier, poll_classifier_build
from rich.console import Console

console = Console()


def parse_args():
    p = argparse.ArgumentParser(description="Run batch layout analysis and build classifier")
    p.add_argument("--classifier-id", default=settings.classifier_id, help="Classifier ID to create")
    p.add_argument("--prefix-filter", default=None, help="Substring to filter prefixes")
    p.add_argument("--fail-fast", action="store_true", help="Abort if any analyze batch fails")
    p.add_argument("--dry-run", action="store_true", help="Show actions without executing")
    p.add_argument("--base-classifier-id", default=None, help="Existing classifier for incremental training")
    return p.parse_args()


def main():
    args = parse_args()
    client = HttpClient(settings.endpoint, settings.key, settings.api_version)
    prefixes = list_prefixes(settings.train_container_url)
    if args.prefix_filter:
        prefixes = [p for p in prefixes if args.prefix_filter in p]

    if not prefixes:
        console.print("[red]No prefixes discovered matching criteria.[/red]")
        return

    print_summary("Discovered Prefixes", [(str(i+1), p) for i, p in enumerate(prefixes)])

    if args.dry_run:
        console.print("[yellow]Dry run: skipping remote calls.[/yellow]")
        return

    analyze_ops: dict[str, str] = {}
    console.rule("Submitting batch analyze jobs")
    for prefix in prefixes:
        op_url = submit_analyze_batch(client, prefix)
        analyze_ops[prefix] = op_url
        console.print(f"Submitted analyze batch for [bold]{prefix}[/bold] -> {op_url}")

    console.rule("Polling batch analyze jobs")
    failures = []
    for prefix, op_url in analyze_ops.items():
        result = poll_analyze_batch(client, op_url)
        status = result.get("status")
        if status != "succeeded":
            failures.append(prefix)
            console.print(f"[red]Prefix {prefix} analyze status: {status}[/red]")
        else:
            console.print(f"[green]Prefix {prefix} analyze succeeded.[/green]")
    if failures and args.fail_fast:
        console.print(f"[bold red]Aborting due to failures: {failures}[/bold red]")
        return

    console.rule("Building classifier")
    op_url = build_classifier(client, prefixes, base_classifier_id=args.base_classifier_id)
    console.print(f"Classifier build operation: {op_url}")
    build_result = poll_classifier_build(client, op_url)
    status = build_result.get("status")
    if status == "succeeded":
        console.print(f"[bold green]Classifier {args.classifier_id} build succeeded![/bold green]")
    else:
        console.print(f"[bold red]Classifier build failed: {status}\n{build_result}" )

if __name__ == "__main__":
    main()
