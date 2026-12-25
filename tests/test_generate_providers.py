"""Providers for `colabgram generate` (S2, S3): request shape, key from env, errors.

No test makes a network request: `_post` (the single HTTP seam) is monkeypatched,
and the urllib-level tests replace `urllib.request.urlopen` with a fake.
"""

import io
import json
import urllib.error

import pytest

from colabgram.generate import providers
from colabgram.generate.providers import GenerateError, complete

KEY = "sk-secret-test-key-123"
MESSAGES = [{"role": "user", "content": "make a video"}]


class FakePost:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def __call__(self, url, headers, body, timeout):
        self.calls.append({"url": url, "headers": headers, "body": body, "timeout": timeout})
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture
def env(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def install(monkeypatch, answer):
    fake = FakePost(answer)
    monkeypatch.setattr(providers, "_post", fake)
    return fake


def test_constants():
    assert providers.PROVIDERS == ("anthropic", "openai", "ollama")
    assert set(providers.DEFAULT_MODELS) == set(providers.PROVIDERS)
    assert providers.ENV_KEYS == {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
    assert issubclass(GenerateError, RuntimeError)


# --- request shape and answer extraction -------------------------------------------------


def test_anthropic_request_and_answer(env):
    env.setenv("ANTHROPIC_API_KEY", KEY)
    fake = install(env, {"content": [{"type": "text", "text": "a: 1\n"},
                                     {"type": "text", "text": "b: 2"}]})
    out = complete("anthropic", "claude-x", "SYS", MESSAGES, timeout=7)
    assert out == "a: 1\nb: 2"
    (call,) = fake.calls
    assert call["url"] == "https://api.anthropic.com/v1/messages"
    assert call["headers"]["x-api-key"] == KEY
    assert call["headers"]["anthropic-version"] == "2023-06-01"
    assert call["headers"]["content-type"] == "application/json"
    body = call["body"]
    assert body["model"] == "claude-x"
    assert body["system"] == "SYS"
    assert body["messages"] == MESSAGES
    assert isinstance(body["max_tokens"], int) and body["max_tokens"] > 0
    assert KEY not in json.dumps(body)
    assert call["timeout"] == 7


def test_openai_request_and_answer(env):
    env.setenv("OPENAI_API_KEY", KEY)
    fake = install(env, {"choices": [{"message": {"role": "assistant", "content": "x: 1"}}]})
    out = complete("openai", "gpt-x", "SYS", MESSAGES)
    assert out == "x: 1"
    (call,) = fake.calls
    assert call["url"] == "https://api.openai.com/v1/chat/completions"
    assert call["headers"]["Authorization"] == f"Bearer {KEY}"
    assert call["headers"]["content-type"] == "application/json"
    body = call["body"]
    assert body["model"] == "gpt-x"
    assert body["messages"] == [{"role": "system", "content": "SYS"}] + MESSAGES
    assert KEY not in json.dumps(body)


def test_ollama_request_and_answer_default_host(env):
    fake = install(env, {"message": {"role": "assistant", "content": "y: 2"}})
    out = complete("ollama", "llama-x", "SYS", MESSAGES)
    assert out == "y: 2"
    (call,) = fake.calls
    assert call["url"] == "http://localhost:11434/api/chat"
    assert not any(k.lower() in ("authorization", "x-api-key") for k in call["headers"])
    body = call["body"]
    assert body["model"] == "llama-x"
    assert body["stream"] is False
    assert body["messages"] == [{"role": "system", "content": "SYS"}] + MESSAGES


def test_ollama_host_override(env):
    env.setenv("OLLAMA_HOST", "http://gpu-box:9999/")
    fake = install(env, {"message": {"content": "z: 3"}})
    complete("ollama", "llama-x", "SYS", MESSAGES)
    assert fake.calls[0]["url"] == "http://gpu-box:9999/api/chat"


def test_default_model_used_when_none(env):
    env.setenv("OPENAI_API_KEY", KEY)
    fake = install(env, {"choices": [{"message": {"content": "ok"}}]})
    complete("openai", None, "SYS", MESSAGES)
    assert fake.calls[0]["body"]["model"] == providers.DEFAULT_MODELS["openai"]


# --- errors ------------------------------------------------------------------------------


def test_unknown_provider(env):
    fake = install(env, {})
    with pytest.raises(GenerateError) as exc:
        complete("x", None, "SYS", MESSAGES)
    assert str(exc.value) == "unknown provider 'x'; valid: anthropic, openai, ollama"
    assert fake.calls == []


@pytest.mark.parametrize("provider,var", [("anthropic", "ANTHROPIC_API_KEY"),
                                          ("openai", "OPENAI_API_KEY")])
def test_missing_key_fails_before_request(env, provider, var):
    fake = install(env, {})
    with pytest.raises(GenerateError) as exc:
        complete(provider, None, "SYS", MESSAGES)
    assert str(exc.value) == f"set {var} to use --provider {provider}"
    assert fake.calls == []


def test_empty_key_counts_as_missing(env):
    env.setenv("ANTHROPIC_API_KEY", "")
    fake = install(env, {})
    with pytest.raises(GenerateError, match="set ANTHROPIC_API_KEY"):
        complete("anthropic", None, "SYS", MESSAGES)
    assert fake.calls == []


@pytest.mark.parametrize("provider,answer", [
    ("anthropic", {"content": []}),
    ("anthropic", {"content": [{"type": "text", "text": "  "}]}),
    ("openai", {"choices": [{"message": {"content": None}}]}),
    ("openai", {"choices": []}),
    ("ollama", {"message": {"content": ""}}),
    ("ollama", {}),
])
def test_empty_answer(env, provider, answer):
    env.setenv("ANTHROPIC_API_KEY", KEY)
    env.setenv("OPENAI_API_KEY", KEY)
    install(env, answer)
    with pytest.raises(GenerateError) as exc:
        complete(provider, None, "SYS", MESSAGES)
    assert str(exc.value) == f"{provider} returned an empty answer"


# --- urllib-level: HTTP and connection errors through a fake urlopen ---------------------


def http_error(code, payload):
    data = json.dumps(payload).encode() if not isinstance(payload, bytes) else payload
    return urllib.error.HTTPError("http://x", code, "err", {}, io.BytesIO(data))


class FakeUrlopen:
    def __init__(self, result):
        self.result = result
        self.requests = []

    def __call__(self, request, timeout=None):
        self.requests.append((request, timeout))
        if isinstance(self.result, Exception):
            raise self.result
        return io.BytesIO(json.dumps(self.result).encode())


def test_post_sends_json_through_urlopen(env):
    env.setenv("ANTHROPIC_API_KEY", KEY)
    fake = FakeUrlopen({"content": [{"type": "text", "text": "ok"}]})
    env.setattr(providers.urllib.request, "urlopen", fake)
    assert complete("anthropic", "m", "SYS", MESSAGES, timeout=5) == "ok"
    ((request, timeout),) = fake.requests
    assert request.get_method() == "POST"
    assert request.full_url == "https://api.anthropic.com/v1/messages"
    assert request.get_header("X-api-key") == KEY
    assert json.loads(request.data)["model"] == "m"
    assert KEY.encode() not in request.data
    assert timeout == 5


@pytest.mark.parametrize("provider,payload,expected", [
    ("anthropic", {"type": "error", "error": {"type": "authentication_error",
                                              "message": "invalid x-api-key"}},
     "anthropic request failed: HTTP 401 invalid x-api-key"),
    ("openai", {"error": {"message": "Incorrect API key provided", "type": "x"}},
     "openai request failed: HTTP 401 Incorrect API key provided"),
    ("ollama", {"error": "model 'nope' not found"},
     "ollama request failed: HTTP 404 model 'nope' not found"),
])
def test_http_error_message(env, provider, payload, expected):
    env.setenv("ANTHROPIC_API_KEY", KEY)
    env.setenv("OPENAI_API_KEY", KEY)
    code = 404 if provider == "ollama" else 401
    env.setattr(providers.urllib.request, "urlopen", FakeUrlopen(http_error(code, payload)))
    with pytest.raises(GenerateError) as exc:
        complete(provider, None, "SYS", MESSAGES)
    assert str(exc.value) == expected
    assert KEY not in str(exc.value)


def test_http_error_non_json_body_is_short(env):
    env.setenv("OPENAI_API_KEY", KEY)
    env.setattr(providers.urllib.request, "urlopen",
                FakeUrlopen(http_error(502, b"Bad Gateway " + b"x" * 1000)))
    with pytest.raises(GenerateError) as exc:
        complete("openai", None, "SYS", MESSAGES)
    msg = str(exc.value)
    assert msg.startswith("openai request failed: HTTP 502 Bad Gateway")
    assert len(msg) < 300


def test_http_error_body_echoing_key_is_redacted(env):
    env.setenv("OPENAI_API_KEY", KEY)
    env.setattr(providers.urllib.request, "urlopen",
                FakeUrlopen(http_error(401, {"error": {"message": f"bad key {KEY}"}})))
    with pytest.raises(GenerateError) as exc:
        complete("openai", None, "SYS", MESSAGES)
    assert KEY not in str(exc.value)


def test_connection_error_cloud(env):
    env.setenv("ANTHROPIC_API_KEY", KEY)
    env.setattr(providers.urllib.request, "urlopen",
                FakeUrlopen(urllib.error.URLError("Name or service not known")))
    with pytest.raises(GenerateError) as exc:
        complete("anthropic", None, "SYS", MESSAGES)
    assert str(exc.value) == "anthropic request failed: Name or service not known"


def test_connection_error_ollama_hints_host(env):
    env.setenv("OLLAMA_HOST", "http://gpu-box:9999")
    env.setattr(providers.urllib.request, "urlopen",
                FakeUrlopen(urllib.error.URLError("Connection refused")))
    with pytest.raises(GenerateError) as exc:
        complete("ollama", None, "SYS", MESSAGES)
    assert str(exc.value) == ("ollama request failed: Connection refused; "
                              "is Ollama running at http://gpu-box:9999?")


def test_timeout_is_a_connection_error(env):
    env.setenv("OPENAI_API_KEY", KEY)
    env.setattr(providers.urllib.request, "urlopen", FakeUrlopen(TimeoutError("timed out")))
    with pytest.raises(GenerateError) as exc:
        complete("openai", None, "SYS", MESSAGES)
    assert str(exc.value) == "openai request failed: timed out"


def test_answer_that_is_not_json(env):
    env.setenv("OPENAI_API_KEY", KEY)
    env.setattr(providers.urllib.request, "urlopen", lambda request, timeout=None: io.BytesIO(b"<html>"))
    with pytest.raises(GenerateError) as excinfo:
        complete("openai", "m", "SYS", MESSAGES)
    assert str(excinfo.value) == "openai returned an invalid answer (not JSON)"


# --- verify T2 (S2, S3): redaction before truncation, no key in the exception chain -------
@pytest.mark.parametrize("pad", [150, 190, 199])
def test_http_error_key_straddling_limit_is_redacted(env, pad):  # S3
    env.setenv("OPENAI_API_KEY", KEY)
    env.setattr(providers.urllib.request, "urlopen",
                FakeUrlopen(http_error(401, {"error": {"message": "p" * pad + " " + KEY}})))
    with pytest.raises(GenerateError) as exc:
        complete("openai", None, "SYS", MESSAGES)
    assert KEY[:8] not in str(exc.value)


def _chain(error):
    seen, e = [], error
    while e is not None:
        seen.append(repr(e) + repr(e.args) + repr(getattr(e, "reason", "")))
        e = e.__cause__ or e.__context__
    return "".join(seen)


def test_connection_error_key_not_in_context(env):  # S3
    env.setenv("ANTHROPIC_API_KEY", KEY)
    env.setattr(providers.urllib.request, "urlopen",
                FakeUrlopen(urllib.error.URLError("proxy said " + KEY)))
    with pytest.raises(GenerateError) as exc:
        complete("anthropic", None, "SYS", MESSAGES)
    assert KEY not in _chain(exc.value)


@pytest.mark.parametrize("value", ["  ", "\t\n"])
def test_blank_key_counts_as_missing(env, value):  # S3
    env.setenv("ANTHROPIC_API_KEY", value)
    with pytest.raises(GenerateError) as exc:
        complete("anthropic", None, "SYS", MESSAGES)
    assert str(exc.value) == "set ANTHROPIC_API_KEY to use --provider anthropic"


@pytest.mark.parametrize("bad", [KEY + "\nx", KEY + "\u00e9\u2603"])
def test_key_with_invalid_characters_fails_before_request(env, bad):  # S3
    env.setenv("OPENAI_API_KEY", bad)
    fake = FakeUrlopen({"choices": [{"message": {"content": "ok"}}]})
    env.setattr(providers.urllib.request, "urlopen", fake)
    with pytest.raises(GenerateError) as exc:
        complete("openai", None, "SYS", MESSAGES)
    assert str(exc.value) == "OPENAI_API_KEY contains characters an HTTP header cannot carry"
    assert fake.requests == [] and KEY not in _chain(exc.value)


def test_surrounding_whitespace_of_the_key_is_ignored(env):  # S3: a pasted key often ends in \n
    env.setenv("OPENAI_API_KEY", f" {KEY}\n")
    fake = FakeUrlopen({"choices": [{"message": {"content": "ok"}}]})
    env.setattr(providers.urllib.request, "urlopen", fake)
    assert complete("openai", None, "SYS", MESSAGES) == "ok"
    assert fake.requests[0][0].get_header("Authorization") == f"Bearer {KEY}"


@pytest.mark.parametrize(("host", "url"), [("0.0.0.0", "http://0.0.0.0:11434/api/chat"),
                                         ("127.0.0.1:11434", "http://127.0.0.1:11434/api/chat")])
def test_ollama_host_without_scheme(env, host, url):  # S2
    env.setenv("OLLAMA_HOST", host)
    fake = FakeUrlopen({"message": {"content": "ok"}})
    env.setattr(providers.urllib.request, "urlopen", fake)
    assert complete("ollama", None, "SYS", MESSAGES) == "ok"
    assert fake.requests[0][0].full_url == url


def test_truncated_http_response_is_a_generate_error(env):  # S2
    import http.client

    env.setenv("ANTHROPIC_API_KEY", KEY)
    env.setattr(providers.urllib.request, "urlopen", FakeUrlopen(http.client.IncompleteRead(b"x")))
    with pytest.raises(GenerateError) as exc:
        complete("anthropic", None, "SYS", MESSAGES)
    assert str(exc.value).startswith("anthropic request failed: IncompleteRead")


@pytest.mark.parametrize(("host", "url"), [
    ("0.0.0.0", "http://0.0.0.0:11434"),  # Ollama's own default port when none is given
    ("localhost", "http://localhost:11434"),
    ("127.0.0.1:8080", "http://127.0.0.1:8080"),
    ("https://x.example", "https://x.example"),
])
def test_ollama_bare_host_uses_the_default_port(env, host, url):  # S2
    env.setenv("OLLAMA_HOST", host)
    assert providers._ollama_host() == url


def test_json_escaped_key_echo_is_redacted(env):  # S3
    env.setenv("ANTHROPIC_API_KEY", KEY)
    escaped = "".join("\\u%04x" % ord(c) for c in KEY)
    env.setattr(providers.urllib.request, "urlopen", FakeUrlopen(
        http_error(401, ('{"error":{"message":"bad ' + escaped + '"}}').encode())))
    with pytest.raises(GenerateError) as exc:
        complete("anthropic", None, "SYS", MESSAGES)
    assert KEY not in str(exc.value) and "***" in str(exc.value)
