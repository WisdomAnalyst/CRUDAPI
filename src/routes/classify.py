import os
from flask import Blueprint, request, jsonify
from pydantic import ValidationError
from src.llm.schema import ClassifyInput, ClassifyOutput
import json
from src.llm.prompts import load_prompt
from src.llm.client import get_client



PROMPT_VERSION = "classify-v1"
SYSTEM_PROMPT = load_prompt("classify-v1.md")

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
    
    
    resp = get_client().chat.completions.create(
        model=os.environ["LLM_MODEL"],
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({"message": body.text})},
        ],
    )
    raw = resp.choices[0].message.content
   
    return jsonify(raw=raw, prompt_version=PROMPT_VERSION), 200




