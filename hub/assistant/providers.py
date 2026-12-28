"""HTTP adapters for §15.2 providers (stdlib only, injectable transport for tests)."""

import json
import urllib.error
import urllib.parse
import urllib.request


class ProviderError(RuntimeError):
    """Raised for provider/network failures with a safe, secret-free message."""

    def __init__(self, message, status=None, code=None):
        super().__init__(message)
        self.status = status
        self.code = code


class UrllibTransport:
    """Default transport built on urllib; no third-party dependencies."""

    def __call__(self, method, url, headers, body, timeout):
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read() if exc.fp is not None else b""
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            reason = getattr(exc, "reason", exc)
            raise ProviderError(f"provider is unreachable: {type(reason).__name__}") from None


DEFAULT_TRANSPORT = UrllibTransport()
MAX_RESPONSE_BYTES = 8 * 1024 * 1024


def _url(spec, path):
    return spec["base_url"].rstrip("/") + path


def _auth_headers(spec, api_key):
    style = spec["auth"]
    key = api_key or ""
    if style == "bearer":
        if not key:
            raise ProviderError("API key is required for this provider", code="missing_key")
        return {"Authorization": "Bearer " + key}
    if style == "x-api-key":
        if not key:
            raise ProviderError("API key is required for this provider", code="missing_key")
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if style == "x-goog-api-key":
        if not key:
            raise ProviderError("API key is required for this provider", code="missing_key")
        return {"x-goog-api-key": key}
    if style == "optional":
        return {"Authorization": "Bearer " + key} if key else {}
    return {}


def _send(spec, method, path, api_key, payload=None, transport=None, timeout=60):
    transport = transport or DEFAULT_TRANSPORT
    headers = {"Accept": "application/json", "User-Agent": "FronHub-assistant/0.1"}
    headers.update(_auth_headers(spec, api_key))
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    status, raw = transport(method, _url(spec, path), headers, body, timeout)
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ProviderError("provider response is too large")
    try:
        data = json.loads(raw.decode("utf-8")) if raw else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        data = None
    if not 200 <= status < 300:
        detail = ""
        if isinstance(data, dict):
            error = data.get("error")
            if isinstance(error, dict):
                detail = str(error.get("message", ""))[:200]
            elif isinstance(error, str):
                detail = error[:200]
        suffix = (": " + detail) if detail else ""
        raise ProviderError(f"provider returned HTTP {status}{suffix}", status=status)
    if not isinstance(data, dict):
        raise ProviderError("provider returned malformed JSON")
    return data


def _models_from(data, style):
    result = []
    if style == "ollama":
        rows = data.get("models", [])
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and row.get("name"):
                result.append(str(row["name"]))
    else:
        rows = data.get("data", data.get("models", []))
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            name = row.get("id") or row.get("name") or row.get("model")
            if not name:
                continue
            name = str(name)
            if style == "gemini" and name.startswith("models/"):
                name = name[len("models/"):]
            result.append(name)
    return sorted(dict.fromkeys(result))


def list_models(spec, api_key=None, transport=None, timeout=30):
    """Return the provider's model identifiers from its models endpoint."""
    style = spec["style"]
    path = spec["models_path"]
    query = ""
    if style == "gemini":
        query = "?pageSize=1000"
    data = _send(spec, "GET", path + query, api_key, transport=transport, timeout=timeout)
    return _models_from(data, style)


def _openai_messages(messages):
    return [{"role": m["role"], "content": m["content"]} for m in messages]


def _build_chat(spec, messages):
    style = spec["style"]
    model = spec.get("model", "")
    if not model:
        raise ProviderError("model is not selected", code="no_model")
    if style == "openai":
        payload = {"model": model, "messages": _openai_messages(messages), "stream": False}
        return spec["chat_path"], payload
    if style == "llamacpp":
        payload = {"model": model, "messages": _openai_messages(messages), "stream": False}
        return spec["chat_path"], payload
    if style == "anthropic":
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        turns = [m for m in messages if m["role"] != "system"]
        payload = {"model": model, "max_tokens": 1024,
                   "messages": [{"role": m["role"], "content": m["content"]} for m in turns]}
        if system:
            payload["system"] = system
        return spec["chat_path"], payload
    if style == "ollama":
        payload = {"model": model, "messages": _openai_messages(messages), "stream": False}
        return spec["chat_path"], payload
    if style == "gemini":
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        contents = [{"role": "model" if m["role"] == "assistant" else "user",
                     "parts": [{"text": m["content"]}]} for m in messages if m["role"] != "system"]
        payload = {"contents": contents}
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        path = spec["chat_path"].replace("{model}", urllib.parse.quote(model, safe=""))
        return path, payload
    raise ProviderError("unsupported provider style")


def _extract_text(data, style):
    try:
        if style in ("openai", "llamacpp"):
            content = data["choices"][0]["message"]["content"]
            if isinstance(content, list):
                content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
            return str(content or "")
        if style == "ollama":
            return str(data["message"]["content"] or "")
        if style == "anthropic":
            parts = data.get("content", [])
            return "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict) and p.get("type") == "text")
        if style == "gemini":
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ProviderError("provider returned an unexpected response shape") from None
    raise ProviderError("unsupported provider style")


def chat(spec, messages, api_key=None, transport=None, timeout=120):
    """Send a chat completion and return {text, model, provider}."""
    style = spec["style"]
    path, payload = _build_chat(spec, messages)
    data = _send(spec, "POST", path, api_key, payload=payload, transport=transport, timeout=timeout)
    text = _extract_text(data, style)
    return {"text": text, "model": spec.get("model", ""), "provider": spec.get("provider", "")}
