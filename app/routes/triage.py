import json
import logging
import os
from uuid import uuid4

from flask import Blueprint, request, jsonify
from pydantic import ValidationError

from src.llm.client import (
    LLMRejected, LLMTimeout, LLMUnavailable,
    llm_enabled, timeout_s,
)
from src.llm.schema import TriageIn, TriageOut, STUB
from src.llm.triage import classify   # your Stage 2–3 pipeline

log = logging.getLogger("llm")
triage_bp = Blueprint("triage", __name__)

# Deterministic fallback. It must satisfy the same schema as a real answer.
FALLBACK = TriageOut(
    category="other",
    urgency="normal",
    confidence=0.0,
    reason="Automatic triage is paused; a person will review this.",
)


def _reply(payload: dict, status: int, source: str):
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["X-LLM-Source"] = source
    return resp


def _error(status: int, detail: str):
    return jsonify({"detail": detail}), status


@triage_bp.post("/triage")
def triage():
    # Stage 1 validation: reject bad input before any model call.
    try:
        body = TriageIn.model_validate(request.get_json(silent=True) or {})
    except ValidationError as e:
        err = e.errors()[0]
        field = ".".join(str(p) for p in err["loc"])
        return _error(400, f"Invalid field '{field}': {err['msg']}")

    if os.getenv("LLM_STUB") == "1":
        return _reply(STUB.model_dump(mode="json"), 200, "stub")

    if not llm_enabled():
        log.info(json.dumps({"event": "llm_disabled", "action": "fallback"}))
        return _reply(FALLBACK.model_dump(mode="json"), 200, "fallback")

    request_id = uuid4().hex[:12]
    try:
        result = classify(body.text, request_id=request_id)
    except LLMTimeout:
        return _error(
            504,
            f"Model did not answer within {timeout_s():g}s after retries. Try again shortly.",
        )
    except LLMUnavailable:
        return _error(503, "Model provider is unavailable right now. Try again shortly.")
    except LLMRejected as e:
        # Never echo the key or the raw provider message back to the caller.
        return _error(
            502,
            f"Model provider rejected the request (status {e.status}). "
            "Check LLM_API_KEY and LLM_MODEL on the server.",
        )
    # Add an except for your Stage 3 validation exception here, returning 422.

    return _reply(result.model_dump(mode="json"), 200, "model")