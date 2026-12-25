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

import http.client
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


class _InvalidAnswer(Exception):
    """A 200 answer whose body is not JSON."""


def _post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    """POST ``body`` as JSON and return the decoded JSON answer (the only network call)."""
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError:
        raise _InvalidAnswer from None


def _ollama_host() -> str:
    host = (os.environ.get("OLLAMA_HOST") or OLLAMA_DEFAULT_HOST).rstrip("/")
    if "://" in host:
        return host
    # Ollama's own form: "127.0.0.1:11434", or a bare "0.0.0.0" meaning its default port
    return f"http://{host}" if ":" in host else f"http://{host}:11434"


def _redact(text: str, key: str | None) -> str:
    return text.replace(key, "***") if key else text


def _http_error_message(error: urllib.error.HTTPError, key: str | None) -> str:
    """Short human message from an HTTP error body (JSON ``error`` field or raw text); the
    key is removed before the text is cut, so no part of it survives the cut."""
    try:
        raw = _redact(error.read().decode("utf-8", "replace"), key)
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
    message = _redact(" ".join(message.split()), key)  # again: JSON may have escaped it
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
        name = ENV_KEYS[provider]
        key = (os.environ.get(name) or "").strip()  # a pasted key often ends in a newline
        if not key:
            raise GenerateError(f"set {name} to use --provider {provider}")
        if not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
            raise GenerateError(f"{name} contains characters an HTTP header cannot carry")
    url, headers, body = _request(provider, model or DEFAULT_MODELS[provider],
                                  system, messages, key)
    # The GenerateError is raised after the try block, so no original exception (which may
    # quote the key) stays attached as __context__.
    failure = None
    try:
        data = _post(url, headers, body, timeout)
    except urllib.error.HTTPError as error:
        detail = _http_error_message(error, key)
        failure = f"{provider} request failed: HTTP {error.code} {detail}".rstrip()
    except _InvalidAnswer:  # a 200 whose body is not JSON (a proxy page, a wrong host)
        failure = f"{provider} returned an invalid answer (not JSON)"
    except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError) as error:
        reason = getattr(error, "reason", None) or error
        if isinstance(error, http.client.HTTPException):
            reason = type(error).__name__
        failure = _redact(f"{provider} request failed: {reason}", key)
        if provider == "ollama":
            failure += f"; is Ollama running at {_ollama_host()}?"
    if failure is not None:
        raise GenerateError(failure)
    text = _answer_text(provider, data)
    if not text.strip():
        raise GenerateError(f"{provider} returned an empty answer")
    return text
