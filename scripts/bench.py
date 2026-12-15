"""Time first and repeated calls in one fresh Python process. Excludes Qwen."""

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin"))
from bank import run

if __name__ == "__main__":
    samples = []
    for i in range(41):
        start = time.perf_counter()
        response = run("compute_kpi", {"metric": "dispute_rate", "period": "2025-Q3"})
        if not response["ok"]:
            raise RuntimeError(response["error"]["code"])
        samples.append(round(1000 * (time.perf_counter() - start), 3))
    from bank.data import load

    memory = {
        k: int(load(k).memory_usage(deep=True).sum())
        for k in ("transactions", "complaints", "financing")
    }
    stats = {
        "first_ms": samples[0],
        "repeats": 40,
        "median_ms": statistics.median(samples[1:]),
        "p95_ms": sorted(samples[1:])[37],
        "dataframe_bytes": memory,
    }
    (ROOT / "docs" / "performance.json").write_text(
        json.dumps(stats, indent=2) + "\n", "utf8"
    )
    print(stats)
