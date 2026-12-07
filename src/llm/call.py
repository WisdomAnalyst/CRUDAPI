# src/llm/call.py
# src/llm/call.py
from src.llm.client import complete, LLMRejected, LLMTimeout, LLMUnavailable

# Exception groups the route maps to HTTP status codes.
FATAL = (LLMRejected,)             # 400/401/403/404: retrying won't help
RETRYABLE = (LLMTimeout, LLMUnavailable)


def ask(messages, *, request_id, prompt_version, repaired=False) -> str:
    # One call, no retry loop here. complete() owns retries and logging.
    return complete(
        messages,
        request_id=request_id,
        prompt_version=prompt_version,
        is_repair=repaired,
    )