"""Local retrieval development set. Never index this file."""

import json
import math
import statistics
import time
from urllib.request import Request, urlopen

from .build import ROOT, corpus
from .search import scores

PROBES = [
    ("en", "How long is the card purchase grace period?", "card.3"),
    ("en", "What happens if the credit card is stolen?", "card.7"),
    ("en", "Can I cancel my card and reclaim the annual fee?", "card.8"),
    ("en", "What law governs card terms?", "card.9"),
    ("en", "Who reviews escalated complaints now?", "v2.7"),
    ("en", "Which channels accept complaints?", "v2.4"),
    ("en", "Mortgage NPL early warning limit", "risk.3"),
    ("en", "What are the current fees for a Mada ATM withdrawal abroad?", "fee.2"),
    ("en", "Which status codes are included in fraud rate?", "handbook.2.2"),
    ("ar", "كم رسوم التحويل الدولي؟", "fee.5"),
    ("ar", "كم الحد الأقصى للرسوم الإدارية للتمويل الشخصي؟", "fee.4"),
    ("ar", "ما مدة حفظ سجلات الشكوى؟", "v2.8"),
    ("ar", "ما هي مدة معالجة الاحتيال في 2024؟", "v1.2"),
    ("ar", "ما مهلة إبلاغ ساما بنتيجة الشكوى؟", "v2.5"),
    ("ar", "متى تغير حد الاعتراض على البطاقات في 2025؟", "memo.2"),
    ("ar", "هل تحتسب نسبة التعثر على الرصيد أم العدد؟", "handbook.4.1"),
    ("ar", "ما سعر صرف الدولار للتقارير؟", "handbook.A"),
    ("ar", "كيف يتم احتساب الإنفاق على البطاقات؟", "handbook.2.3"),
]
MODEL = "nomic-embed-text"


def embed(texts, prefix):
    request = Request(
        "http://127.0.0.1:11434/api/embed",
        data=json.dumps(
            {"model": MODEL, "input": [prefix + t for t in texts], "truncate": False}
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=120) as response:
        return json.load(response)["embeddings"]


def report(rankings):
    return {
        lang: {
            **{
                f"recall@{k}": round(sum(0 < r <= k for r in ranks) / len(ranks), 3)
                for k in (1, 3, 5)
            },
            "mrr": round(statistics.mean(1 / r if r else 0 for r in ranks), 3),
        }
        for lang in ("en", "ar", "all")
        if (
            ranks := [
                r
                for (l, _, _), r in zip(PROBES, rankings)
                if l == lang or lang == "all"
            ]
        )
    }


def benchmark():
    docs = corpus()
    t = time.perf_counter()
    vectors = embed([d["text"] for d in docs], "search_document: ")
    result = {
        "model": MODEL,
        "index_seconds": round(time.perf_counter() - t, 3),
        "dimensions": len(vectors[0]),
    }
    latencies, rankings = [], {}
    for _, query, expected in PROBES:
        t = time.perf_counter()
        vector = embed([query], "search_query: ")[0]
        dense = [
            sum(a * b for a, b in zip(row, vector, strict=True)) for row in vectors
        ]
        latencies.append((time.perf_counter() - t) * 1000)
        sparse = scores(query, docs)
        methods = {
            "bm25": scores(query, docs, False),
            "glossary": sparse,
            "vector": dense,
            "vector_0.5": [x if x >= 0.5 else 0 for x in dense],
        }
        for weight in (0.25, 0.5, 0.75):
            methods[f"hybrid_{weight}"] = [
                weight * d + (1 - weight) * s / (max(sparse) or 1)
                for d, s in zip(dense, sparse)
            ]
        for method, values in methods.items():
            order = [
                docs[i]["id"]
                for i in sorted(range(len(docs)), key=lambda i: -values[i])
                if values[i] > 0
            ]
            rankings.setdefault(method, []).append(
                order.index(expected) + 1 if expected in order else 0
            )
    result["latency_ms"] = {
        "median": round(statistics.median(latencies), 2),
        "p95": round(sorted(latencies)[math.ceil(0.95 * len(latencies)) - 1], 2),
    }
    result["scores"] = {method: report(ranks) for method, ranks in rankings.items()}
    result["ranks"] = rankings
    (ROOT / "retrieval.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    benchmark()
