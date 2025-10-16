from __future__ import annotations
from typing import Dict
from http_utils import HttpClient, poll_operation
from config import settings

BUILD_CLASSIFIER_PATH = "/documentintelligence/documentClassifiers:build"


def build_classifier(client: HttpClient, prefixes: list[str], base_classifier_id: str | None = None) -> str:
    doc_types: Dict[str, dict] = {}
    for prefix in prefixes:
        doc_types[prefix] = {
            "azureBlobSource": {
                "containerUrl": settings.train_container_url,
                "prefix": f"{prefix}/train/"
            }
        }
    body: Dict[str, object] = {
        "classifierId": settings.classifier_id,
        "docTypes": doc_types
    }
    if base_classifier_id:
        body["baseClassifierId"] = base_classifier_id
    resp = client.post(BUILD_CLASSIFIER_PATH, json=body)
    op_location = resp.headers.get("Operation-Location")
    if not op_location:
        raise RuntimeError("Missing Operation-Location header in classifier build response")
    return op_location


def poll_classifier_build(client: HttpClient, operation_url: str) -> dict:
    return poll_operation(client, operation_url, lambda d: d.get("status", ""), timeout_sec=900)
