"""Call the same transport boundary without loading Dify."""

import argparse
import json
import sys
from pathlib import Path

from bridge import dispatch

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=["aggregate", "compute_kpi", "compare_periods", "describe_dataset"],
    )
    parser.add_argument("request", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            dispatch(args.action, {"payload": args.request.read_text("utf8")}),
            ensure_ascii=False,
            indent=2,
        )
    )
