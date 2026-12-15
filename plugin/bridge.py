"""Transport boundary. Never log an unvalidated payload or a traceback to stdout."""

import json
import logging
import sys
import time
import uuid

from bank import run

log = logging.getLogger("suhail")
if not log.handlers:
    log.addHandler(logging.StreamHandler(sys.stderr))
log.setLevel(logging.INFO)
log.propagate = False


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


def dispatch(action: str, arguments: dict) -> dict:
    start = time.perf_counter()
    event = {"request_id": uuid.uuid4().hex, "tool": action}
    try:
        if type(arguments) != dict:
            raise ValueError
        raw = arguments.get("payload")
        if set(arguments) != {"payload"} or not isinstance(raw, str) or len(raw) > 4096:
            raise ValueError
        params = json.loads(raw, object_pairs_hook=unique)
        if not isinstance(params, dict):
            raise TypeError
        result = run(action, params)
        json.dumps(result, allow_nan=False)
        if result["ok"]:
            event.update(
                params=params,
                filters=result.get("filters"),
                n=result.get("n"),
                value=result.get("value"),
                policy=result.get("policy"),
            )
            if "first" in result:
                event.update(
                    first=result["first"]["value"], second=result["second"]["value"]
                )
    except (ValueError, RecursionError, TypeError):
        result = {
            "ok": False,
            "error": {
                "code": "INVALID_REQUEST",
                "message": "Send one strict JSON object in payload.",
            },
        }
    except Exception as exc:  # noqa: BLE001 - redact unexpected SDK boundary failures
        event["exception_type"] = type(exc).__name__
        result = {
            "ok": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Check dataset validation and server logs.",
            },
        }
    event.update(
        ok=result["ok"],
        error=result.get("error", {}).get("code"),
        ms=round((time.perf_counter() - start) * 1000, 2),
    )
    log.info(json.dumps(event, ensure_ascii=True, default=str))
    return result
