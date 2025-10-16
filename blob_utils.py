from __future__ import annotations
from azure.storage.blob import ContainerClient
import os
import re

def list_prefixes(container_url: str, train_subfolder: str = "train/", max_prefixes: int | None = None) -> list[str]:
    """Derive top-level prefixes that contain a train/ subfolder.
    We look for blob names like Prefix/train/whatever.ext and collect unique Prefix/.
    """
    if os.getenv("DRY_RUN", "false").lower() == "true":
        return ["SampleTypeA", "SampleTypeB"]
    client = ContainerClient.from_container_url(container_url)
    prefixes: set[str] = set()
    pattern = re.compile(r"([^/]+)/" + re.escape(train_subfolder))
    for blob in client.list_blobs(name_starts_with=""):
        m = pattern.match(blob.name)
        if m:
            prefixes.add(m.group(1))
        if max_prefixes and len(prefixes) >= max_prefixes:
            break
    return sorted(prefixes)
