"""LLM providers for `colabgram generate`, over the standard library only (urllib + json).

Providers (S2): ``anthropic`` (Messages API), ``openai`` (Chat Completions) and
``ollama`` (local ``/api/chat``). API keys come only from the environment (S3):
ANTHROPIC_API_KEY / OPENAI_API_KEY, read at call time, never logged, never written
anywhere and never included in an error message. Ollama needs no key; its host is
OLLAMA_HOST (default http://localhost:11434).

Default models (overridable with ``--model``):
  anthropic -> claude-sonnet-4-5   openai -> gpt-4o   ollama -> llama3.1

All HTTP goes through the single private seam ``_post`` so tests run offline.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

PROVIDERS = ("anthropic", "openai", "ollama")
DEFAULT_MODELS = {"anthropic": "claude-sonnet-4-5", "openai": "gpt-4o", "ollama": "llama3.1"}
ENV_KEYS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
OLLAMA_DEFAULT_HOST = "http://localhost:11434"
DEFAULT_TIMEOUT = 120.0
MAX_TOKENS = 8192
_ERROR_BODY_LIMIT = 200


class GenerateError(RuntimeError):
    """A `colabgram generate` failure with an actionable message."""


def _post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    """POST ``body`` as JSON and return the decoded JSON answer (the only network call)."""
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _ollama_host() -> str:
    return (os.environ.get("OLLAMA_HOST") or OLLAMA_DEFAULT_HOST).rstrip("/")


def _http_error_message(error: urllib.error.HTTPError) -> str:
    """Short human message from an HTTP error body (JSON ``error`` field or raw text)."""
    try:
        raw = error.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 - a body we cannot read just yields no detail
        raw = ""
    message = raw
    try:
        data = json.loads(raw)
    except ValueError:
        data = None
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            message = str(err.get("message") or "")
        elif isinstance(err, str):
            message = err
    message = " ".join(message.split())
    return message[:_ERROR_BODY_LIMIT]


def _request(provider: str, model: str, system: str, messages: list, key: str | None):
    if provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01",
                   "content-type": "application/json"}
        body = {"model": model, "max_tokens": MAX_TOKENS, "system": system,
                "messages": list(messages)}
    elif provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {key}", "content-type": "application/json"}
        body = {"model": model,
                "messages": [{"role": "system", "content": system}, *messages]}
    else:
        url = f"{_ollama_host()}/api/chat"
        headers = {"content-type": "application/json"}
        body = {"model": model, "stream": False,
                "messages": [{"role": "system", "content": system}, *messages]}
    return url, headers, body


def _answer_text(provider: str, data) -> str:
    try:
        if provider == "anthropic":
            text = "".join(block.get("text", "") for block in data.get("content") or []
                           if block.get("type") == "text")
        elif provider == "openai":
            text = data["choices"][0]["message"]["content"]
        else:
            text = data["message"]["content"]
    except (KeyError, IndexError, TypeError, AttributeError):
        text = None
    return text if isinstance(text, str) else ""


def complete(provider: str, model: str | None, system: str, messages: list,
             timeout: float = DEFAULT_TIMEOUT) -> str:
    """Send ``system`` + ``messages`` to ``provider`` and return the answer text.

    ``messages`` is ``[{"role": "user"|"assistant", "content": str}, ...]``;
    ``model`` None uses ``DEFAULT_MODELS[provider]``. Raises GenerateError.
    """
    if provider not in PROVIDERS:
        raise GenerateError(f"unknown provider {provider!r}; valid: {', '.join(PROVIDERS)}")
    key = None
    if provider in ENV_KEYS:
        key = os.environ.get(ENV_KEYS[provider])
        if not key:
            raise GenerateError(f"set {ENV_KEYS[provider]} to use --provider {provider}")
    url, headers, body = _request(provider, model or DEFAULT_MODELS[provider],
                                  system, messages, key)
    try:
        data = _post(url, headers, body, timeout)
    except urllib.error.HTTPError as error:
        detail = _http_error_message(error)
        if key:
            detail = detail.replace(key, "***")
        raise GenerateError(
            f"{provider} request failed: HTTP {error.code} {detail}".rstrip()) from None
    except (urllib.error.URLError, OSError) as error:
        reason = getattr(error, "reason", None) or error
        message = f"{provider} request failed: {reason}"
        if key:
            message = message.replace(key, "***")
        if provider == "ollama":
            message += f"; is Ollama running at {_ollama_host()}?"
        raise GenerateError(message) from None
    except ValueError:  # a 200 whose body is not JSON (a proxy page, a wrong host)
        raise GenerateError(f"{provider} returned an invalid answer (not JSON)") from None
    text = _answer_text(provider, data)
    if not text.strip():
        raise GenerateError(f"{provider} returned an empty answer")
    return text
