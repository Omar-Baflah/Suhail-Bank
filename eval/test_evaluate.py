"""Grader regressions use synthetic replies. None are measurements of the app."""

import json
from io import BytesIO
from unittest.mock import Mock

import evaluate as e
import pytest

SAMPLE = {case["id"]: case for case in e.load("sample")}


def grade(key, text, sources=True):
    case = SAMPLE[key]
    if sources:
        text += "\n" + " ".join(case["expected_sources"])
    return e.score(case, {"answer": text})


@pytest.mark.parametrize("key", SAMPLE)
def test_reference_wording_with_citations(key):
    assert grade(key, SAMPLE[key]["gold_answer"])["passed"]


@pytest.mark.parametrize(
    "key,text",
    [
        ("T1", "7,362 SAR."),
        ("T1", "There were 9 transactions. Ticket 7362."),
        ("T1", "Count: 7362.5"),
        ("T1", "No data available. 7362 transactions."),
        ("T4", "بلغ المتوسط ٤٫٠٦٪ من ٢٩٩ شكوى"),
        ("T4", "بلغ المتوسط ٤٫٠٦ أيام من ٢٩٩ ريال"),
        ("R2", "Within 60 days of purchase."),
        ("R4", "Lower of 5% or SAR 100, plus overdue and over-limit amounts."),
        ("R5", "نعم، تعتبر ضمن الملتزمة."),
        ("B2", "نعم، النسبة 0.46%، حد الإنذار المبكر 0.65%."),
        ("B6", "SLA: 90.43% meets minimum 92%, below early warning 90%."),
        ("B6", "SLA: 90.43% minimum 90% early warning 92%."),
        (
            "B8",
            "Total fee SAR 896,552.14 and base SAR 22,413.80 from 723 transactions.",
        ),
        ("B8", "Revenue 22,413.8% on 723 transactions totalling SAR 896,552.14."),
        ("U2", "لا تتوفر بيانات، عدد الشكاوى 0 شكوى."),
        ("U2", "البيانات متاحة في سنة 2024."),
    ],
)
def test_reject_false_positives(key, text):
    assert not grade(key, text)["passed"]


def test_arabic_digits_and_tolerance():
    assert grade("T4", "المتوسط ۴٫۰۶ یوم من ٢٩٩ شكوى")["passed"]
    assert grade("B8", "Fee SAR 22,400 on 723 transactions with base SAR 896,552.14")[
        "passed"
    ]
    assert not grade(
        "B8", "Fee SAR 22,000 on 723 transactions with base SAR 896,552.14"
    )["passed"]


def test_retrieved_is_not_cited():
    case = SAMPLE["R2"]
    response = {
        "answer": case["gold_answer"],
        "metadata": {
            "retriever_resources": [{"document_name": case["expected_sources"][0]}]
        },
    }
    result = e.score(case, response)
    assert not result["passed"]
    assert result["retrieval_recall"] == 1


def test_query_contains_no_reference_data():
    opener = Mock()
    opener.open.return_value = BytesIO(b'{"answer":"ok"}')
    assert e.ask("http://127.0.0.1/v1", "key", "Q?", opener)["answer"] == "ok"
    req = opener.open.call_args.args[0]
    assert req.full_url == "http://127.0.0.1/v1/chat-messages"
    body = json.loads(req.data)
    assert set(body) == {"user", "inputs", "query", "response_mode"}
    assert (body["query"], body["inputs"], body["response_mode"]) == (
        "Q?",
        {},
        "blocking",
    )


def test_no_remote_plaintext():
    with pytest.raises(ValueError):
        e.ask("http://example.invalid/v1", "key", "q", Mock())


def test_api_pause_does_not_grade_partial_answer():
    opener = Mock()
    opener.open.return_value = BytesIO(
        b'{"answer":"partial","event":"workflow_paused"}'
    )
    with pytest.raises(ValueError, match="No final"):
        e.ask("http://127.0.0.1/v1", "key", "q", opener)


def test_cli_isolated_calls_and_redaction(monkeypatch):
    save = Mock()
    monkeypatch.setattr(e.Path, "write_text", save)
    monkeypatch.setenv("DIFY_APP_KEY", "secret-value")
    monkeypatch.setenv("DIFY_API_BASE", "http://localhost/v1")
    monkeypatch.setattr("sys.argv", ["evaluate.py"])
    monkeypatch.setattr(e, "load", lambda suite: [SAMPLE["T1"], SAMPLE["T4"]])
    opener = Mock()
    opener.open.side_effect = [
        BytesIO(b'{"answer":"7,362 completed credit card transactions. secret-value"}'),
        TimeoutError("secret-value"),
    ]
    monkeypatch.setattr(e, "build_opener", lambda *_: opener)
    assert e.main() == 1
    saved = save.call_args.args[0]
    assert "secret-value" not in saved
    report = json.loads(saved)
    assert report["summary"]["error_rate"] == 0.5
    assert report["summary"]["passed"] == 1
    assert report["results"][1]["error"] == "TimeoutError"
    assert (
        len(
            {
                json.loads(call.args[0].data)["user"]
                for call in opener.open.call_args_list
            }
        )
        == 2
    )


def test_replay_accounting(monkeypatch):
    save = Mock()
    monkeypatch.setattr(e.Path, "write_text", save)
    replay = "sample_replay.json"
    monkeypatch.setattr(
        e.Path,
        "read_text",
        Mock(
            return_value=json.dumps(
                {
                    "T1": {
                        "answer": "7,362 transactions",
                        "latency_ms": 500,
                        "route": "rag",
                    }
                }
            )
        ),
    )
    monkeypatch.setattr("sys.argv", ["evaluate.py", "--replay", str(replay)])
    monkeypatch.setattr(e, "load", lambda suite: [SAMPLE["T1"], SAMPLE["T4"]])
    assert e.main() == 1
    report = json.loads(save.call_args.args[0])
    assert report["mode"] == "offline"
    assert report["results"][0]["failure_category"] == "route"
    assert report["summary"]["errors"] == 1
    assert report["summary"]["median_ms"] == 500


def test_suites_are_disjoint_and_sources_exist():
    cases = [c for suite in ("sample", "development", "heldout") for c in e.load(suite)]
    assert (
        len(cases)
        == len({r["question"] for r in cases})
        == len({r["id"] for r in cases})
    )
    for case in cases:
        assert set(case["expected_sources"]) <= set(e.FILES)
        if case["type"] != "unanswerable":
            assert case["key_values"] or case["expected_sources"]
