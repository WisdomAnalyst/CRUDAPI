import os
from flask import Blueprint, request, jsonify
from pydantic import ValidationError
from src.llm.schema import ClassifyInput, ClassifyOutput

bp = Blueprint("classify", __name__)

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

    return jsonify(error="not_implemented", message="Real model call comes in Stage 2."), 501