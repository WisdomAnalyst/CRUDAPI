import json
import logging
import os
import random
import time

from openai import (
    OpenAI,
    APITimeoutError,
    APIConnectionError,
    RateLimitError,
    InternalServerError,
)

log = logging.getLogger("llm")

BASE_BACKOFF_S = 1.0       
MAX_RETRY_AFTER_S = 20.0   


class LLMTimeout(Exception):
    """Every attempt timed out."""


class LLMUnavailable(Exception):
    """429 / 5xx / connection errors persisted through all retries."""


class LLMRejected(Exception):
    """Non-retryable failure (400, 401, 403...). Retrying would not help."""

    def __init__(self, status: int | None, message: str):
        super().__init__(message)
        self.status = status


# ---- config, read from env ----

def llm_enabled() -> bool:
    return os.getenv("LLM_ENABLED", "true").strip().lower() != "false"


def timeout_s() -> float:
    return float(os.getenv("LLM_TIMEOUT_S", "30"))


def max_retries() -> int:
    return int(os.getenv("LLM_MAX_RETRIES", "2"))


_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=os.environ["LLM_BASE_URL"],
            api_key=os.environ["LLM_API_KEY"],
            timeout=timeout_s(),   # explicit, never the 10-minute default
            max_retries=0,         # we own the retry policy, so every attempt is logged
        )
    return _client


# ---- retry helpers ----

def _is_retryable(err: Exception) -> bool:
    # APITimeoutError is a subclass of APIConnectionError, so timeouts are covered.
    return isinstance(err, (APIConnectionError, RateLimitError, InternalServerError))


def _retry_after(err: Exception) -> float | None:
    response = getattr(err, "response", None)
    if response is None:
        return None
    raw = response.headers.get("retry-after")
    if raw is None:
        return None
    try:
        return min(float(raw), MAX_RETRY_AFTER_S)
    except ValueError:
        return None  # HTTP-date form: fall back to backoff


def _backoff(retry_number: int) -> float:
    # retry_number starts at 1 → 1s, 2s, 4s, each plus up to 0.5s of jitter
    return BASE_BACKOFF_S * (2 ** (retry_number - 1)) + random.uniform(0, 0.5)


# ---- logging ----

def _log(**fields) -> None:
    fields.setdefault("event", "llm_call")
    log.info(json.dumps(fields))


# ---- the one function the rest of the app calls ----

def complete(
    messages: list[dict],
    *,
    request_id: str,
    prompt_version: str,
    is_repair: bool = False,
    temperature: float = 0.2,
) -> str:
    client = get_client()
    model = os.environ["LLM_MODEL"]
    limit = max_retries()
    retries = 0

    while True:
        attempt = retries + 1
        started = time.monotonic()
        base = dict(
            request_id=request_id,
            prompt_version=prompt_version,
            model=model,
            attempt=attempt,
            is_repair=is_repair,
        )

        try:
            res = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
            )
        except Exception as err:
            duration_ms = round((time.monotonic() - started) * 1000)
            status = getattr(err, "status_code", None)

            if _is_retryable(err) and retries < limit:
                retries += 1
                wait = _retry_after(err) or _backoff(retries)
                _log(**base, outcome="retrying", status=status,
                     error=type(err).__name__, duration_ms=duration_ms,
                     wait_s=round(wait, 2))
                time.sleep(wait)
                continue

            if isinstance(err, APITimeoutError):
                _log(**base, outcome="timeout", error=type(err).__name__,
                     duration_ms=duration_ms)
                raise LLMTimeout() from err
            if _is_retryable(err):
                _log(**base, outcome="retry_exhausted", status=status,
                     error=type(err).__name__, duration_ms=duration_ms)
                raise LLMUnavailable() from err

            _log(**base, outcome="rejected", status=status,
                 error=type(err).__name__, duration_ms=duration_ms)
            raise LLMRejected(status, str(err)) from err

        duration_ms = round((time.monotonic() - started) * 1000)
        usage = res.usage
        _log(
            **base,
            outcome="ok",
            input_tokens=usage.prompt_tokens if usage else None,
            output_tokens=usage.completion_tokens if usage else None,
            duration_ms=duration_ms,
        )
        return res.choices[0].message.content or ""