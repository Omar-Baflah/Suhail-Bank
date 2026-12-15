"""Dry-run by default. Load a dedicated local Dify KB and verify segment boundaries."""

import argparse
import http.client
import json
import logging
import os
import re
import time
from itertools import groupby
from urllib.parse import urlsplit
from uuid import UUID

from .build import corpus

SEPARATOR = "\nSUHAIL_SECTION_BREAK\n"
LOG = logging.getLogger(__name__)


def payloads() -> list[dict]:
    documents = []
    for source, rows in groupby(corpus(), key=lambda c: c["source"]):
        texts = [row["text"] for row in rows]
        if any(SEPARATOR.strip() in t for t in texts):
            raise ValueError("Reserved separator in content")
        documents.append(
            {
                "name": source,
                "text": SEPARATOR.join(texts),
                "indexing_technique": "high_quality",
                "doc_form": "text_model",
                "process_rule": {
                    "mode": "custom",
                    "rules": {
                        "pre_processing_rules": [
                            {"id": "remove_extra_spaces", "enabled": False},
                            {"id": "remove_urls_emails", "enabled": False},
                        ],
                        "segmentation": {
                            "separator": SEPARATOR,
                            "max_tokens": 1000,
                            "chunk_overlap": 0,
                        },
                    },
                },
            }
        )
    return documents


def endpoint(base: str):
    if not re.fullmatch(r"https?://127\.0\.0\.1(?::[0-9]{1,5})?/v1/?", base):
        raise ValueError("Use a loopback DIFY_API_URL, including /v1")
    parsed = urlsplit(base)
    connection = (
        http.client.HTTPSConnection
        if parsed.scheme == "https"
        else http.client.HTTPConnection
    )
    return connection("127.0.0.1", parsed.port, timeout=60)


def api(path: str, body: dict | None = None) -> dict:
    dataset = UUID(os.environ["DIFY_DATASET_ID"])
    client = endpoint(os.environ["DIFY_API_URL"])
    try:
        client.request(
            "GET" if body is None else "POST",
            f"/v1/datasets/{dataset}/{path}",
            body=None if body is None else json.dumps(body).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + os.environ["DIFY_DATASET_KEY"],
            },
        )
        response = client.getresponse()
        if not 200 <= response.status < 300:
            raise RuntimeError(
                f"Knowledge API HTTP {response.status}. Check API version and KB settings."
            )
        return json.loads(response.read())
    finally:
        client.close()


def verify(documents: list[dict]):
    expected = {p["name"]: p["text"].split(SEPARATOR) for p in documents}
    for _ in range(60):
        result = api("documents?limit=100")
        rows = result["data"]
        if (
            result.get("has_more")
            or len(rows) != len(expected)
            or {r["name"] for r in rows} != set(expected)
        ):
            raise ValueError("Wrong document set. Use a dedicated knowledge base.")
        if any(r["indexing_status"] in {"error", "paused"} for r in rows):
            raise RuntimeError("Indexing stopped. Inspect document status in Dify.")
        if all(r["indexing_status"] == "completed" and r["enabled"] for r in rows):
            break
        time.sleep(3)
    else:
        raise TimeoutError("Indexing still pending. Retry --verify later.")
    for row in rows:
        segments = api(f"documents/{UUID(row['id'])}/segments?limit=100")
        chunks = sorted(segments["data"], key=lambda s: s["position"])
        if (
            any(not s["enabled"] for s in chunks)
            or [s["content"].strip() for s in chunks] != expected[row["name"]]
        ):
            raise ValueError(f"Review segment content or boundaries in {row['name']}")
    LOG.info("Verified seven documents against approved evidence")


def main():
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--upload", action="store_true")
    modes.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    documents = payloads()
    LOG.info("Prepared %d documents from %d sections", len(documents), len(corpus()))
    if args.upload:
        if api("documents?limit=1")["total"] != 0:
            raise ValueError(
                "Refusing to append to an existing corpus. Use --verify or a new empty KB."
            )
        for doc in documents:
            api("document/create-by-text", doc)
            LOG.info("Submitted %s", doc["name"])
    if args.verify or args.upload:
        verify(documents)


if __name__ == "__main__":
    main()
