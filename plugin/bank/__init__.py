"""Public SDK-independent analytics entry point."""

import json
import logging
from time import perf_counter
from uuid import uuid4

from pydantic import ValidationError

from .engine import execute
from .errors import Invalid, require
from .schema import ACTIONS

logger = logging.getLogger(__name__)


def run(action: str, params: dict) -> dict:
    start = perf_counter()
    request_id = uuid4().hex[:12]
    known = type(action) is str and action in ACTIONS
    try:
        require(
            known and type(params) is dict,
            "INVALID_INPUT",
            "Choose one documented action and supply a JSON object.",
        )
        require(
            len(params) <= 10
            and len(json.dumps(params, allow_nan=False, ensure_ascii=False)) <= 4096
            and None not in params.values(),
            "INVALID_INPUT",
            "Limit parameters and omit null fields.",
        )
        request = ACTIONS[action].model_validate(params)
        result = dict(ok=True, **execute(request))
        logger.info(
            "request=%s action=%s params=%s n=%s value=%s policy=%s",
            request_id,
            action,
            request.model_dump(exclude_none=True, exclude={"filters"}),
            result.get("n"),
            result.get("value"),
            result.get("policy"),
        )
    except Invalid as exc:
        result = {"ok": False, "error": exc.detail}
    except ValidationError as exc:
        code = (
            "INVALID_FILTER"
            if any(e["loc"][:1] == ("filters",) for e in exc.errors())
            else "INVALID_INPUT"
        )
        result = {
            "ok": False,
            "error": Invalid(code, "Check field names, types and lengths.").detail,
        }
    except (TypeError, ValueError, RecursionError):
        result = {
            "ok": False,
            "error": Invalid(
                "INVALID_INPUT", "Expected bounded JSON parameters."
            ).detail,
        }
    if not result["ok"]:
        logger.warning(
            "request=%s action=%s code=%s",
            request_id,
            action if known else "unknown",
            result["error"]["code"],
        )
    logger.info(
        "request=%s elapsed_ms=%.2f", request_id, (perf_counter() - start) * 1000
    )
    return result
