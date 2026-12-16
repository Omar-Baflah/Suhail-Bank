"""Local test transport. Dify uses its Ollama provider instead."""

import json
import urllib.request
from pathlib import Path


def generate(system, question):
    body = {
        "model": "qwen2.5:14b",
        "stream": False,
        "format": "json",
        "keep_alive": "15m",
        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 350},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": question},
        ],
    }
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.load(resp)
    return data["message"]["content"], {
        k: round(data[k] / 1e6, 2)
        for k in ("total_duration", "load_duration", "eval_duration")
    }


def plan(question):
    return generate(
        (Path(__file__).parent / "prompts" / "intent_extraction.txt").read_text("utf8"),
        question,
    )


if __name__ == "__main__":
    for q in (
        "Count complaints in Aseer and Najran",
        "Compare Tabuk with Aseer",
        "How many complaints in 2025?",
        "Count complaints in Aseer and Najran",
    ):
        print(plan(q))
