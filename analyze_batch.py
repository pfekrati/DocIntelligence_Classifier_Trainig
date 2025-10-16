from __future__ import annotations
from typing import Dict, List
from http_utils import HttpClient, poll_operation
from config import settings

ANALYZE_BATCH_PATH = "/documentintelligence/documentModels/prebuilt-layout:analyzeBatch"


def submit_analyze_batch(client: HttpClient, prefix: str) -> str:
    body = {
        "azureBlobSource": {
            "containerUrl": settings.train_container_url,
            "prefix": f"{prefix}/train/"
        },
        "resultContainerUrl": settings.result_container_sas_url,
        "resultPrefix": f"{prefix}/train/",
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
        raise RuntimeError("Missing Operation-Location header in analyze batch response")
    return op_location


def poll_analyze_batch(client: HttpClient, operation_url: str) -> dict:
    return poll_operation(client, operation_url, lambda d: d.get("status", ""))
