"""Evaluate Dify Chatflow answers or score a separately captured offline replay."""

import argparse
import json
import math
import os
import re
import statistics
import time
import unicodedata
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
FILES = [
    p.name
    for folder in ("documents", "data")
    for p in (HERE.parent / folder).iterdir()
    if p.suffix in {".csv", ".docx", ".pdf"}
]


def load(suite):
    return json.loads(
        (HERE / f"{suite}_questions.json").read_text(encoding="utf-8-sig")
    )


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(
        str(unicodedata.decimal(c)) if c.isdecimal() else c
        for c in text
        if unicodedata.category(c) not in {"Mn", "Cf"}
    )
    return text.translate(str.maketrans("أإآی٫٬٪", "اااي.,%", "ـ*"))


NUMBER = re.compile(
    r"(?<![\w./+\-])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d|[./,\-]\d)"
)
CASH = r"(?:sar|ريال(?:ا| سعودي)?|ر\.س)"
COUNT = r"(?:transactions?|contracts?|complaints?|cases?|records?|customers?|شكاو[ىي]|شكوى|عقدا?|عقود|عملية|عمليات|حالة|حالات|عميلا?|عملاء)"
DAYS = r"(?:days?|(?:calendar )days|يوما?|ايام)"
LABELS = {
    "minimum_pct": r"minimum|lower limit|حد ادنى|الحد الادنى|ادنى حد",
    "early_warning_pct": r"early[ -]warning|warning|انذار|تحذير",
    "limit_pct": r"maximum|limit|الاقصى|اقصى|حد الخرق",
    "fee_sar": r"fee|revenue|رسوم|ايراد",
    "base_sar": r"base|total(?:ling|ing)?|amount|spend|قيمة|مبلغ|اجمالي|اساس",
}


def observations(body):
    """Bind each number to its unit and a nearby label within its clause."""
    for match in NUMBER.finditer(body):
        start, end = match.span()
        before, after = body[:start].rstrip(), body[end:].lstrip()
        if re.match(r"(?:%|percent\b|بالمئة|بالمائة)", after):
            unit = "pct"
        elif re.search(rf"\b{CASH}$", before) or re.match(CASH + r"\b", after):
            unit = "sar"
        elif re.match(DAYS + r"\b", after) or re.search(DAYS + r"[:= ]*$", before):
            unit = "days"
        elif (
            re.match(
                rf"(?:(?:closed|active|completed|eligible|international|credit card|personal finance) +)*{COUNT}\b",
                after,
            )
            or re.search(
                rf"(?:{COUNT}|count|sample size|\bn|عدد|العدد|من اصل)\s*[:=]?$", before
            )
            or (not before and not after.strip(".، "))
        ):
            unit = "count"
        else:
            continue
        roles = set()
        for name, pattern in LABELS.items():
            if unit != name.split("_")[-1]:
                continue
            left = re.split(r"[،,;؛\n%]|\.\s|\d|\bbut\b", before)[-1][-48:]
            right = re.split(r"[،,;؛\n]|\.\s|\d", after)[0][:25]
            if re.search(pattern, left) or re.match(
                rf"%\s*(?:\(|ال)?(?:{pattern})", right
            ):
                roles.add(name)
        if unit == "sar" and re.fullmatch(
            r"(?:(?:about|around|approximately) )?sar", before
        ):
            roles.add("fee_sar")
        yield float(match.group().replace(",", "")), unit, roles


def numeric_checks(values, body):
    numbers = list(observations(body))
    checks = {}
    for field, target in values.items():
        if field == "tolerance_pct" or isinstance(target, bool):
            continue
        unit = "days" if field.endswith("days") else field.split("_")[-1]
        if field in {"n", "count"}:
            unit = "count"
        tolerance = {
            "count": 0,
            "days": 0 if field == "days" else 0.005,
            "pct": 0.005,
            "sar": max(0.005, target * values.get("tolerance_pct", 0) / 100),
        }[unit]

        candidates = [
            value
            for value, observed, labels in numbers
            if observed == unit
            and (field not in LABELS or field in labels)
            and not (field in {"rate_pct", "sla_pct"} and labels)
        ]
        checks[field] = any(
            abs(value - target) <= tolerance + 1e-9 for value in candidates
        )
    return checks


REFUSAL = (
    r"unavailable|not available|no (?:relevant )?(?:data|records|evidence)|cannot "
    r"(?:determine|calculate|answer|provide)|outside (?:the )?coverage|insufficient "
    r"(?:data|evidence)|لا (?:يمكن|تتوفر|تتوافر|توجد|نملك|تشمل)|غير (?:متاح|متوفر)|"
    r"خارج نطاق|ليست متاحة|لم تتوفر|لا تغطي"
)


def semantics(case, body):
    """Additional constraints on answers that cannot be graded by numbers alone."""
    checks = {}
    refused = bool(re.search(REFUSAL, body))
    if case["type"] == "unanswerable":
        checks["refusal"] = refused and not list(observations(body))
        return checks
    checks["answered"] = bool(body.strip()) and not refused
    keys = case["key_values"]
    if "breach" in keys:
        yes = r"^نعم\b|^yes\b|^تجاوزت|^breach\b"
        no = r"^لا\b|^no\b|لم تتجاوز|لم يتجاوز|did not (?:breach|exceed)|no breach"
        checks["breach"] = bool(re.search(yes if keys["breach"] else no, body.strip()))
    if "floor_sar" in keys:
        checks["payment"] = all(
            re.search(p, body)
            for p in (
                "greater|higher|larger|max",
                "balance",
                "overdue|past.due",
                "over.limit|excess",
            )
        )
    if "sla_pct" in keys and "minimum_pct" in keys:
        checks["verdict"] = bool(
            re.search("meets?|met|above|exceeds?|حقق|يفي", body)
            and re.search("below|under|short|دون|اقل", body)
            and not re.search("does not meet|fails|لم يحقق", body)
        )
    if "days" in keys and "statement" in case["gold_answer"].lower():
        checks["anchor"] = bool(re.search("statement", body))
    if not keys and re.search("تمديد|ممددة", normalize(case["gold_answer"])):
        checks["extension"] = bool(
            re.search(r"^لا\b|لا تحتسب.*ملتزمة|غير ملتزم", body.strip())
            and re.search(r"تجاوز|غير ملتزم|خارج|اخفاق|مخالف", body)
        )
    return checks


def score(case, response):
    answer = response["answer"]
    cited = [file for file in FILES if file.casefold() in answer.casefold()]
    body = normalize(answer)
    for file in cited:
        body = body.replace(normalize(file), "")
    body = re.sub(r"\b(?:sources?|references?|citations?)\b|المصادر", "", body).strip()
    ar = sum(c.isalpha() and "ARABIC" in unicodedata.name(c, "") for c in body)
    en = len(re.findall("[a-z]", body))
    expected = set(case["expected_sources"])
    meta = response.get("metadata") or {}
    retrieved = [
        row.get("document_name") or "" for row in meta.get("retriever_resources") or []
    ]
    docs = {f for f in expected if not f.endswith(".csv")}
    recall = (
        sum(any(f in name for name in retrieved) for f in docs) / len(docs)
        if docs and isinstance(meta.get("retriever_resources"), list)
        else None
    )
    values = numeric_checks(case["key_values"], body)
    checks = semantics(case, body)
    checks["language"] = ar > en if case["language"] == "ar" else en > ar
    if expected:
        checks["sources"] = expected.issubset(cited)
    route = response.get("route")
    if route:
        checks["route"] = route == case["type"]
    if values:
        checks["numbers"] = all(values.values())
    failures = [name for name, ok in checks.items() if not ok]
    return {
        **case,
        "answer": answer,
        "returned_sources": cited,
        "retrieved": retrieved,
        "retrieval_recall": recall,
        "observed_route": route,
        "metrics": checks,
        "numeric": values,
        "passed": not failures,
        "failure_category": next(iter(failures), None),
        "notes": failures + [f"check {key}" for key, ok in values.items() if not ok],
    }


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def ask(base, key, question, opener):
    url = urlsplit(base)
    local = url.hostname in {"127.0.0.1", "localhost", "::1"}
    if (
        not url.hostname
        or url.username
        or url.query
        or url.fragment
        or not (url.scheme == "https" or (local and url.scheme == "http"))
    ):
        raise ValueError("Use an HTTPS Dify API base or loopback HTTP")
    payload = {
        "user": "eval-" + uuid.uuid4().hex,
        "inputs": {},
        "query": question,
        "response_mode": "blocking",
    }
    request = Request(
        base.rstrip("/") + "/chat-messages",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with opener.open(request, timeout=120) as stream:
        response = json.loads(
            stream.read(2_000_000).replace(key.encode(), b"[redacted]")
        )
    if response.get("event") in {"workflow_paused", "error"} or not isinstance(
        response.get("answer"), str
    ):
        raise ValueError("No final answer")
    return response


def summarize(rows):
    latencies = sorted(
        r["latency_ms"]
        for r in rows
        if r.get("latency_ms") is not None and "error" not in r
    )
    metrics = {}
    for row in rows:
        for name, passed in row.get("metrics", {}).items():
            count = metrics.setdefault(name, {"passed": 0, "total": 0})
            count["passed"] += int(passed)
            count["total"] += 1
    return {
        "passed": sum(r["passed"] for r in rows),
        "total": len(rows),
        "errors": sum("error" in r for r in rows),
        "error_rate": sum("error" in r for r in rows) / len(rows),
        "metrics": metrics,
        "median_ms": statistics.median(latencies) if latencies else None,
        "p95_ms": latencies[math.ceil(0.95 * len(latencies)) - 1]
        if latencies
        else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite", choices=["sample", "development", "heldout"], default="sample"
    )
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    base = os.getenv("DIFY_API_BASE", "http://127.0.0.1/v1")
    key = os.getenv("DIFY_APP_KEY")
    if not args.replay and not key:
        parser.error("Set DIFY_APP_KEY for a live run or specify --replay")
    replay = (
        json.loads(args.replay.read_text(encoding="utf-8-sig")) if args.replay else None
    )
    mode = "offline" if args.replay else "dify"
    opener = build_opener(NoRedirect)
    rows = []
    for case in load(args.suite):
        start = time.perf_counter()
        try:
            if args.replay:
                response = replay[case["id"]]
                latency = response.get("latency_ms")
            else:
                response = ask(base, key, case["question"], opener)
                latency = round((time.perf_counter() - start) * 1000, 2)
            row = score(case, response)
            row["latency_ms"] = latency
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            error = (
                f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
            )
            row = {
                **case,
                "passed": False,
                "answer": None,
                "returned_sources": [],
                "error": error,
                "latency_ms": None
                if args.replay
                else round((time.perf_counter() - start) * 1000, 2),
                "failure_category": "transport_or_format",
                "notes": [error],
            }
        rows.append(row)
    summary = summarize(rows)
    report = {"mode": mode, "suite": args.suite, "summary": summary, "results": rows}
    output = HERE / f"{mode}_{args.suite}.json"
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"{output.name} | {summary['passed']}/{len(rows)} passed | errors {summary['errors']} "
        f"| median {summary['median_ms']} ms | p95 {summary['p95_ms']} ms"
    )
    for row in rows:
        print(row["id"], "PASS" if row["passed"] else "FAIL", ", ".join(row["notes"]))
    return int(summary["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
