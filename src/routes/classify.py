import os
import json
import logging
from uuid import uuid4

from flask import Blueprint, request, jsonify
from pydantic import ValidationError

from src.llm.schema import ClassifyInput, ClassifyOutput
from src.llm.prompts import load_prompt
from src.llm.call import ask, FATAL, RETRYABLE
from src.llm.client import LLMTimeout, llm_enabled, timeout_s
from src.llm.parse import parse_output
from src.llm.quarantine import quarantine

log = logging.getLogger("llm")

PROMPT_VERSION = "classify-v1"
SYSTEM_PROMPT = load_prompt("classify-v1.md")

FALLBACK = ClassifyOutput(
    category="other",
    urgency="normal",
    confidence=0.0,
    reason="Automatic classification is disabled; route to manual review.",
)

bp = Blueprint("classify", __name__)


def _reply(payload: dict, status: int, source: str):
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["X-LLM-Source"] = source
    return resp


def _error(status: int, body: dict):
    resp = jsonify(body)
    resp.status_code = status
    return resp


@bp.post("/classify")
def classify():
    try:
        body = ClassifyInput.model_validate(request.get_json(silent=True) or {})
    except ValidationError as e:
        fields = [
            {"field": ".".join(str(p) for p in err["loc"]) or "body", "message": err["msg"]}
            for err in e.errors()
        ]
        return _error(400, {"error": "invalid_input", "fields": fields})

    request_id = uuid4().hex[:12]

    if os.getenv("LLM_STUB") == "1":
        out = ClassifyOutput(
            category="other",
            urgency="normal",
            confidence=0.3,
            reason="Stub response: no model was called.",
        )
        return _reply(out.model_dump(), 200, "stub")

    if not llm_enabled():
        log.info(json.dumps({"event": "llm_disabled", "request_id": request_id,
                             "prompt_version": PROMPT_VERSION}))
        return _reply(FALLBACK.model_dump(), 200, "fallback")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps({"message": body.text})},
    ]

    try:
        raw1 = ask(messages, request_id=request_id,
                   prompt_version=PROMPT_VERSION, repaired=False)
        out, err = parse_output(raw1)
        if out is not None:
            return _reply(out.model_dump(), 200, "model")

        repair_messages = messages + [
            {"role": "assistant", "content": raw1},
            {"role": "user", "content": (
                f"Your previous answer was rejected for this reason: {err}. "
                "Return only corrected JSON matching the schema."
            )},
        ]
        raw2 = ask(repair_messages, request_id=request_id,
                   prompt_version=PROMPT_VERSION, repaired=True)

    except LLMTimeout:   # must come before RETRYABLE, which also contains LLMTimeout
        return _error(504, {"error": "model_timeout",
                            "message": f"The model did not answer within {timeout_s():g}s. Try again shortly."})
    except FATAL as e:
        # Generic message: a 404 for a wrong model name is not an auth problem.
        return _error(502, {"error": "provider_rejected",
                            "message": "The model provider rejected the request. Check LLM_API_KEY and LLM_MODEL on the server."})
    except RETRYABLE:
        return _error(503, {"error": "provider_unavailable",
                            "message": "The model provider is unavailable. Try again later."})

    out, err2 = parse_output(raw2)
    if out is not None:
        return _reply(out.model_dump(), 200, "model")

    quarantine(body.text, err2, [raw1, raw2], PROMPT_VERSION, request_id=request_id)
    return _error(422, {"error": "model_output_invalid",
                        "message": "The model's answer did not match the schema after one repair."})