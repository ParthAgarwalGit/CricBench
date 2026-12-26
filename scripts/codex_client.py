"""
Client for the OpenAI Responses API: OpenAI itself, or OpenRouter for any model it serves
(OPENAI_BASE_URL). Used by `--client codex`.
"""

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from typing import Optional

logger = logging.getLogger(__name__)


class SessionLimitError(Exception):
    pass

class _AuthError(Exception):
    pass

class _RetryableError(Exception):
    pass


def _base_url() -> str:
    return os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")


def _api_key() -> str:
    return os.environ.get("OPENAI_API_KEY", "").strip()


def _headers(api_key: str) -> dict:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def _retry_after_seconds(headers, message: str = "") -> Optional[float]:
    retry_after = headers.get("Retry-After")
    if retry_after:
        try:
            return max(1.0, float(retry_after))
        except Exception:
            pass

    low = (message or "").lower()
    for token in ("retry after", "try again in", "wait"):
        if token in low:
            m = re.search(r"(?:retry after|try again in|wait)\s+(\d+(?:\.\d+)?)\s*s?",
                           low)
            if m:
                try:
                    return max(1.0, float(m.group(1)))
                except Exception:
                    pass
    return None


def _parse_error_body(body: str) -> tuple[str, str]:
    try:
        payload = json.loads(body)
    except Exception:
        return "", body.strip()

    if isinstance(payload, dict):
        err = payload.get("error", payload)
        if isinstance(err, dict):
            err_type = str(err.get("type") or err.get("code") or "").strip().lower()
            message = str(err.get("message") or payload.get("message") or body).strip()
            return err_type, message
        return "", str(err).strip()
    return "", body.strip()


def _is_limit_error(status: int, err_type: str, message: str) -> bool:
    low = f"{err_type} {message}".lower()
    return status == 429 or any(
        kw in low for kw in [
            "rate_limit",
            "rate limit",
            "quota",
            "insufficient_quota",
            "billing_hard_limit",
            "too many requests",
        ]
    )


def _is_retryable_status(status: int) -> bool:
    return status in {408, 409, 500, 502, 503, 504}


def _request_responses(
    prompt: str,
    system_prompt: str,
    model_slug: str,
    timeout_sec: float,
    max_output_tokens: int = 4096,
    reasoning_effort: str = "low",
    service_tier: Optional[str] = None,
) -> dict:
    api_key = _api_key()
    if not api_key:
        raise _AuthError("OPENAI_API_KEY is not set")

    payload = {
        "model": model_slug,
        "instructions": system_prompt,
        "input": prompt,
        "max_output_tokens": max_output_tokens,
        "reasoning": {"effort": reasoning_effort},
    }
    # Only a processing tier ("flex": cheaper, slower); it does not change the model's settings.
    if service_tier:
        payload["service_tier"] = service_tier

    req = urllib.request.Request(
        f"{_base_url()}/responses",
        data=json.dumps(payload).encode("utf-8"),
        headers=_headers(api_key),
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
        err_type, message = _parse_error_body(body)
        status = int(getattr(e, "code", 0) or 0)

        if status in {401, 403}:
            raise _AuthError(message or f"HTTP {status}") from e

        if _is_limit_error(status, err_type, message):
            retry_after = _retry_after_seconds(getattr(e, "headers", {}), message)
            if retry_after is not None:
                message = f"{message} (retry_after={retry_after:.0f}s)"
            raise SessionLimitError(message or f"HTTP {status}") from e

        if _is_retryable_status(status):
            raise _RetryableError(message or f"HTTP {status}") from e

        raise RuntimeError(message or f"HTTP {status}") from e
    except urllib.error.URLError as e:
        raise _RetryableError(str(e)) from e


def _response_meta(response: dict) -> dict:
    """Token usage and whether the response stopped at max_output_tokens
    (Responses API: status "incomplete", incomplete_details.reason "max_output_tokens")."""
    usage = (response or {}).get("usage") or {}
    details = (response or {}).get("incomplete_details") or {}
    return {
        "truncated": (response or {}).get("status") == "incomplete"
        and details.get("reason") == "max_output_tokens",
        "input_tokens": usage.get("input_tokens") or 0,
        "output_tokens": usage.get("output_tokens") or 0,
        "reasoning_tokens": (usage.get("output_tokens_details") or {}).get("reasoning_tokens") or 0,
    }


def _extract_response_text(response: dict) -> str:
    if not isinstance(response, dict):
        return ""

    direct = response.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()

    # Only the answer: "message" items' text parts. Reasoning items also carry readable
    # text (OpenRouter returns Claude's summarized thinking this way); joining them in
    # put the reasoning, and any draft SQL in it, in front of the answer.
    chunks = []
    for item in response.get("output", []) or []:
        if not isinstance(item, dict) or item.get("type", "message") != "message":
            continue
        content = item.get("content", []) or []
        for part in content:
            if not isinstance(part, dict) or part.get("type", "output_text") not in ("output_text", "text"):
                continue
            text = part.get("text")
            if isinstance(text, str) and text:
                chunks.append(text)
    return "".join(chunks).strip()


def check_cli_auth(
    model_slug: str = "gpt-5.4-mini",
    timeout_sec: float = 30.0,
) -> Optional[str]:
    try:
        response = _request_responses(
            prompt="ok",
            system_prompt="Reply with ok.",
            model_slug=model_slug,
            timeout_sec=timeout_sec,
            max_output_tokens=256,
            reasoning_effort="low",
        )
    except _AuthError as e:
        return str(e)
    except SessionLimitError as e:
        return str(e)
    except _RetryableError as e:
        return f"probe failed: {type(e).__name__}: {e}"
    except Exception as e:
        return f"probe failed: {type(e).__name__}: {e}"

    # A reasoning model can spend the whole probe budget on reasoning; it still answered.
    if not _extract_response_text(response) and not _response_meta(response)["truncated"]:
        return f"empty response (model={model_slug})"
    return None


def call_codex(
    prompt: str,
    system_prompt: str,
    model_slug: str = "gpt-5.4-mini",
    timeout_sec: float = 120.0,
    max_retries: int = 3,
    backoff_factor: float = 2.0,
    max_output_tokens: int = 4096,
    reasoning_effort: str = "low",
    return_meta: bool = False,
    service_tier: Optional[str] = None,
):
    """
    Returns the response text, or None on an infrastructure failure.

    max_output_tokens includes the model's reasoning tokens. With return_meta=True,
    returns (text, meta) instead: meta has "truncated" (the response stopped at
    max_output_tokens) and input/output/reasoning token counts summed over attempts.
    A truncated response is returned as is, even if empty: it is the model's answer
    within the budget, and retrying would hit the same limit.
    """
    meta = {"truncated": False, "input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}

    def done(text):
        return (text, meta) if return_meta else text

    for attempt in range(max_retries):
        try:
            logger.debug(f"Call attempt {attempt + 1}/{max_retries}")
            response = _request_responses(
                prompt=prompt,
                system_prompt=system_prompt,
                model_slug=model_slug,
                timeout_sec=timeout_sec,
                max_output_tokens=max_output_tokens,
                reasoning_effort=reasoning_effort,
                service_tier=service_tier,
            )
            response_text = _extract_response_text(response)
            call_meta = _response_meta(response)
            for k in ("input_tokens", "output_tokens", "reasoning_tokens"):
                meta[k] += call_meta[k]
            if call_meta["truncated"]:
                meta["truncated"] = True
                logger.warning(f"Response hit max_output_tokens={max_output_tokens} "
                               f"({call_meta['reasoning_tokens']} reasoning tokens)")
                return done(response_text)
            if response_text:
                logger.info(f"Success on attempt {attempt + 1}")
                return done(response_text)

            logger.error(f"Empty response (attempt {attempt + 1})")
            if attempt < max_retries - 1:
                _sleep_with_backoff(attempt, backoff_factor)
                continue
            return done(None)

        except SessionLimitError:
            raise

        except _AuthError as e:
            logger.error(f"OpenAI auth error: {e}")
            return done(None)

        except _RetryableError as e:
            logger.warning(f"Retryable OpenAI error: {e}")
            if attempt < max_retries - 1:
                _sleep_with_backoff(attempt, backoff_factor)
                continue
            return done(None)

        except urllib.error.HTTPError as e:
            logger.error(f"HTTP error: {getattr(e, 'code', 'unknown')} {e}")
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
