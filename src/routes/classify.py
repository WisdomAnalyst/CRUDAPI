import os
import json
from flask import Blueprint, request, jsonify
from pydantic import ValidationError
from src.llm.schema import ClassifyInput, ClassifyOutput
from src.llm.prompts import load_prompt
from src.llm.client import get_client
from src.llm.parse import parse_output
from src.llm.quarantine import quarantine

PROMPT_VERSION = "classify-v1"
SYSTEM_PROMPT = load_prompt("classify-v1.md")

bp = Blueprint("classify", __name__)


def _ask(messages):
    resp = get_client().chat.completions.create(
        model=os.environ["LLM_MODEL"],
        temperature=0,
        messages=messages,
    )
    return resp.choices[0].message.content or ""


@bp.post("/classify")
def classify():
    try:
        body = ClassifyInput.model_validate(request.get_json(silent=True) or {})
    except ValidationError as e:
        fields = [
            {"field": ".".join(str(p) for p in err["loc"]) or "body", "message": err["msg"]}
            for err in e.errors()
        ]
        return jsonify(error="invalid_input", fields=fields), 400

    if os.environ.get("LLM_STUB") == "1":
        out = ClassifyOutput(
            category="other",
            urgency="normal",
            confidence=0.3,
            reason="Stub response: no model was called.",
        )
        return jsonify(out.model_dump()), 200

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps({"message": body.text})},
    ]

    # Attempt 1
    raw1 = _ask(messages)
    out, err = parse_output(raw1)
    if out is not None:
        return jsonify(out.model_dump()), 200

    # Attempt 2: one repair, with the broken answer and the exact error
    repair_messages = messages + [
        {"role": "assistant", "content": raw1},
        {"role": "user", "content": (
            f"Your previous answer was rejected for this reason: {err}. "
            "Return only corrected JSON matching the schema."
        )},
    ]
    raw2 = _ask(repair_messages)
    out, err2 = parse_output(raw2)
    if out is not None:
        return jsonify(out.model_dump()), 200

    # Give up cleanly. Never return model text to the caller.
    quarantine(body.text, err2, [raw1, raw2], PROMPT_VERSION)
    return jsonify(
        error="model_output_invalid",
        message="The model's answer did not match the schema after one repair.",
    ), 422
