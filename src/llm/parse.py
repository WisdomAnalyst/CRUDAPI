# src/llm/parse.py
import json
import re
from pydantic import ValidationError
from src.llm.schema import ClassifyOutput

FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)

def extract_json(raw: str) -> str:
    m = FENCE.search(raw)
    text = m.group(1) if m else raw
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("no JSON object found in the model's answer")
    return text[start : end + 1]

def parse_output(raw: str):
    """Returns (ClassifyOutput, None) on success or (None, error_message) on failure."""
    try:
        return ClassifyOutput.model_validate_json(extract_json(raw)), None
    except ValidationError as e:
        details = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or 'body'}: {err['msg']}"
            for err in e.errors()
        )
        return None, f"schema validation failed: {details}"
    except ValueError as e:
        return None, str(e)