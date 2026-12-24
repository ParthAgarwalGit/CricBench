"""
Local open-source model client, for any OpenAI-compatible chat-completions
server.
"""

import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Optional

logger = logging.getLogger(__name__)


class SessionLimitError(Exception):
    pass

class _RetryableError(Exception):
    pass

def _base_url() -> str:
    return os.environ.get("LOCAL_MODEL_BASE_URL", "http://localhost:11434/v1").rstrip("/")


def _api_key() -> str:
    return os.environ.get("LOCAL_MODEL_API_KEY", "not-needed")


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {_api_key()}",
        "Content-Type": "application/json",
    }


def _request_chat_completion(
    prompt: str,
    system_prompt: str,
    model_slug: str,
    timeout_sec: float,
    max_tokens: int = 512,
    temperature: Optional[float] = 0,
) -> dict:
    payload = {
        "model": model_slug,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
    }
    if temperature is not None:  # None: leave it out, for models that reject it
        payload["temperature"] = temperature

    req = urllib.request.Request(
        f"{_base_url()}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=_headers(),
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        status = int(getattr(e, "code", 0) or 0)
        if status == 429:
            raise SessionLimitError(body or f"HTTP {status}") from e
        if status in {408, 500, 502, 503, 504}:
            raise _RetryableError(body or f"HTTP {status}") from e
        raise RuntimeError(body or f"HTTP {status}") from e
    except urllib.error.URLError as e:
        # Server not running / wrong port / connection refused, etc.
        raise _RetryableError(str(e)) from e


def _response_meta(response: dict) -> dict:
    """Token usage and whether the response stopped at max_tokens (finish_reason "length")."""
    try:
        finish_reason = response["choices"][0].get("finish_reason")
    except Exception:
        finish_reason = None
    usage = (response or {}).get("usage") or {}
    return {
        "truncated": finish_reason == "length",
        "input_tokens": usage.get("prompt_tokens") or 0,
        "output_tokens": usage.get("completion_tokens") or 0,
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0,
    }


def _extract_text(response: dict) -> str:
    try:
        return (response["choices"][0]["message"]["content"] or "").strip()
    except Exception:
        return ""


def check_cli_auth(
    model_slug: str = "local-model",
    timeout_sec: float = 30.0,
) -> Optional[str]:
    try:
        response = _request_chat_completion(
            prompt="ok", system_prompt="Reply with ok.",
            model_slug=model_slug, timeout_sec=timeout_sec, max_tokens=4,
            temperature=None,  # the probe only checks reachability; some models reject temperature
        )
    except SessionLimitError as e:
        return str(e)
    except _RetryableError as e:
        return (
            f"could not reach local server at {_base_url()}: {e}. "
            "Is it running? (e.g. `ollama serve`, or start your vLLM/LM Studio server)"
        )
    except Exception as e:
        return f"probe failed: {type(e).__name__}: {e}"

    # A reasoning model can spend the whole probe budget on reasoning; it still answered.
    if not _extract_text(response) and not _response_meta(response)["truncated"]:
        return f"empty response from model={model_slug}"
    return None


def call_local(
    prompt: str,
    system_prompt: str,
    model_slug: str = "local-model",
    timeout_sec: float = 120.0,
    max_retries: int = 3,
    backoff_factor: float = 2.0,
    max_tokens: int = 512,
    temperature: Optional[float] = 0,
    return_meta: bool = False,
):
    """
    Returns the response text, or None on an infrastructure failure.

    With return_meta=True, returns (text, meta) instead: meta has "truncated" (the
    response stopped at max_tokens) and input/output/reasoning token counts summed
    over attempts. A truncated response is returned as is, even if empty: it is the
    model's answer within the budget, and retrying would hit the same limit.
    """
    meta = {"truncated": False, "input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}

    def done(text):
        return (text, meta) if return_meta else text

    for attempt in range(max_retries):
        try:
            logger.debug(f"Call attempt {attempt + 1}/{max_retries}")
            response = _request_chat_completion(
                prompt=prompt, system_prompt=system_prompt,
                model_slug=model_slug, timeout_sec=timeout_sec,
                max_tokens=max_tokens, temperature=temperature,
            )
            text = _extract_text(response)
            call_meta = _response_meta(response)
            for k in ("input_tokens", "output_tokens", "reasoning_tokens"):
                meta[k] += call_meta[k]
            if call_meta["truncated"]:
                meta["truncated"] = True
                logger.warning(f"Response hit max_tokens={max_tokens}")
                return done(text)
            if text:
                logger.info(f"Success on attempt {attempt + 1}")
                return done(text)

            logger.error(f"Empty response (attempt {attempt + 1})")
            if attempt < max_retries - 1:
                _sleep_with_backoff(attempt, backoff_factor)
                continue
            return done(None)

        except SessionLimitError:
            raise

        except _RetryableError as e:
            logger.warning(f"Retryable error: {e}")
            if attempt < max_retries - 1:
                _sleep_with_backoff(attempt, backoff_factor)
                continue
            return done(None)

        except Exception as e:
            logger.error(f"Exception: {type(e).__name__}: {e}")
            if attempt < max_retries - 1:
                _sleep_with_backoff(attempt, backoff_factor)
                continue
            return done(None)

    logger.error("All retries exhausted")
    return done(None)


def _sleep_with_backoff(attempt: int, factor: float = 2.0) -> None:
    delay = 1.0 * (factor ** attempt)
    logger.debug(f"Sleeping {delay:.1f}s")
    time.sleep(delay)
