"""Local integration rehearsal. Only the evaluation harness reads question files."""

import argparse
import json
import logging
import sys
import time
from functools import lru_cache
from pathlib import Path

from app import doc_state, evidence, ground, model, preflight, query, render, route
from ingestion.build import corpus
from ingestion.search import rank

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin"))
from bridge import dispatch

documents = lru_cache(maxsize=1)(corpus)
log = logging.getLogger(__name__)


def ask(question: str, state: str = "") -> dict:
    start = time.perf_counter()
    gate = preflight.main(question)
    if gate["action"] not in {"route", "rules"}:
        return {
            "answer": gate["message"],
            "route": gate["action"],
            "latency_ms": round(1000 * (time.perf_counter() - start), 1),
            "state": state,
            "profile": {},
        }
    proposal, profile = (
        model.plan(question) if gate["action"] == "route" else ("{}", {})
    )
    decision = route.main(question, proposal, state)
    action = decision["action"]
    lang = decision["language"]
    path = "unanswerable"
    answer = decision["message"]
    next_state = state
    if action == "snapshot":
        next_state = decision["state"]
    elif action == "rag":
        path = "rag"
        q = decision["query"]
        hits = rank(query.main(q)["search"], documents())
        evidence_result = evidence.main(q, hits, lang)
        context = evidence_result["context"]
        answer = evidence_result["direct"]
        if not answer:
            prompt = Path(__file__).with_name("answer.txt").read_text("utf8")
            draft, profile["generation"] = model.generate(
                prompt, f"Language {lang}\nQuestion {q}\nExcerpts\n{context}"
            )
            answer = ground.main(context, draft, lang)["answer"]
        next_state = doc_state.main(answer, context, decision["state"], state)["state"]
        log.debug("references=%s", [h["id"] for h in hits[:6]])
    elif action != "clarify":
        result = dispatch(action, {"payload": decision["payload"]})
        rendered = render.main(
            json.dumps(result), lang, decision["query"], decision["state"], state
        )
        next_state = rendered["state"]
        path = rendered["route"]
        answer = rendered["answer"]
    latency = round(1000 * (time.perf_counter() - start), 1)
    log.info("route=%s lang=%s ms=%s", path, lang, latency)
    return {
        "answer": answer,
        "route": path,
        "latency_ms": latency,
        "state": next_state,
        "profile": profile,
    }


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="?")
    parser.add_argument("--suite", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if args.suite and args.out:
        rows = {}
        for sample in json.loads(args.suite.read_text("utf-8-sig")):
            rows[sample["id"]] = ask(sample["question"])
            args.out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), "utf8")
    elif args.question:
        print(ask(args.question)["answer"])
    else:
        parser.error("Supply a question or --suite and --out")
