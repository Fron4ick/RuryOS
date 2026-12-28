"""Assistant modes, provider registry and non-secret configuration (§15.1, §15.2)."""

from copy import deepcopy
from pathlib import Path
import tomllib


MODES = ("disabled", "local", "cloud")

# provider id -> adapter description. `style` selects the wire protocol;
# `mode` tells whether the endpoint is expected to run on this machine.
PROVIDERS = {
    "openai": {
        "title": "OpenAI", "mode": "cloud", "style": "openai",
        "base_url": "https://api.openai.com/v1", "auth": "bearer",
        "models_path": "/models", "chat_path": "/chat/completions",
    },
    "anthropic": {
        "title": "Anthropic", "mode": "cloud", "style": "anthropic",
        "base_url": "https://api.anthropic.com/v1", "auth": "x-api-key",
        "models_path": "/models", "chat_path": "/messages",
    },
    "gemini": {
        "title": "Google Gemini", "mode": "cloud", "style": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta", "auth": "x-goog-api-key",
        "models_path": "/models", "chat_path": "/models/{model}:generateContent",
    },
    "openrouter": {
        "title": "OpenRouter", "mode": "cloud", "style": "openai",
        "base_url": "https://openrouter.ai/api/v1", "auth": "bearer",
        "models_path": "/models", "chat_path": "/chat/completions",
    },
    "ollama": {
        "title": "Ollama", "mode": "local", "style": "ollama",
        "base_url": "http://127.0.0.1:11434", "auth": "none",
        "models_path": "/api/tags", "chat_path": "/api/chat",
    },
    "llamacpp": {
        "title": "llama.cpp Server", "mode": "local", "style": "llamacpp",
        "base_url": "http://127.0.0.1:8080", "auth": "optional",
        "models_path": "/v1/models", "chat_path": "/v1/chat/completions",
    },
    "custom": {
        "title": "Пользовательский OpenAI-compatible endpoint", "mode": "cloud", "style": "openai",
        "base_url": "", "auth": "optional",
        "models_path": "/models", "chat_path": "/chat/completions",
    },
}

CONFIG_PATH = Path.home() / ".config" / "ruryos" / "assistant.toml"
ALLOWED_FIELDS = {"schema", "mode", "provider", "model", "base_url", "providers", "privacy"}


def default_config():
    return {
        "schema": 1,
        "mode": "disabled",
        "provider": "ollama",
        "model": "",
        "base_url": "",
        "providers": {},
        "privacy": {"consent_system": False, "consent_logs": False, "consent_files": False},
    }


def load(path=CONFIG_PATH):
    """Read non-secret settings; a missing file yields the safe default (AI off)."""
    path = Path(path)
    config = default_config()
    if not path.exists():
        return config
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    if data.get("schema") != 1:
        raise ValueError("invalid assistant config schema")
    unknown = set(data) - ALLOWED_FIELDS
    if unknown:
        raise ValueError("unknown assistant config fields: " + ", ".join(sorted(unknown)))
    for key in ("mode", "provider", "model", "base_url"):
        if key in data:
            if not isinstance(data[key], str):
                raise ValueError(f"invalid {key}")
            config[key] = data[key]
    if "providers" in data:
        if not isinstance(data["providers"], dict):
            raise ValueError("invalid providers section")
        for pid, row in data["providers"].items():
            if pid not in PROVIDERS or not isinstance(row, dict):
                raise ValueError(f"invalid provider {pid}")
            if set(row) - {"model", "base_url"}:
                raise ValueError(f"provider {pid} has unsupported fields")
            config["providers"][pid] = {k: v for k, v in row.items() if isinstance(v, str)}
    if "privacy" in data:
        if not isinstance(data["privacy"], dict):
            raise ValueError("invalid privacy section")
        for key in ("consent_system", "consent_logs", "consent_files"):
            if key in data["privacy"]:
                if not isinstance(data["privacy"][key], bool):
                    raise ValueError(f"invalid privacy.{key}")
                config["privacy"][key] = data["privacy"][key]
    validate(config)
    return config


def validate(config):
    if config.get("mode") not in MODES:
        raise ValueError("unknown assistant mode")
    provider = config.get("provider", "")
    if provider and provider not in PROVIDERS:
        raise ValueError("unknown assistant provider")
    if config.get("mode") == "local" and provider and PROVIDERS[provider]["mode"] != "local":
        # A custom endpoint may be local if its base URL is a loopback address.
        base = config.get("base_url") or config.get("providers", {}).get(provider, {}).get("base_url", "")
        if not (provider == "custom" and is_loopback(base)):
            raise ValueError("local mode needs a local provider")
    if config.get("mode") == "cloud" and provider in ("ollama", "llamacpp"):
        raise ValueError("cloud mode needs a cloud provider")
    return config


def is_loopback(url):
    from urllib.parse import urlparse
    host = (urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def _toml_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def dump(config):
    """Serialize only whitelisted, non-secret settings; keys never live here."""
    validate(config)
    lines = ["schema = 1", f"mode = {_toml_string(config['mode'])}",
             f"provider = {_toml_string(config.get('provider', ''))}"]
    for key in ("model", "base_url"):
        if config.get(key):
            lines.append(f"{key} = {_toml_string(config[key])}")
    for pid, row in sorted(config.get("providers", {}).items()):
        lines.append("")
        lines.append(f"[providers.{pid}]")
        for key in ("model", "base_url"):
            if row.get(key):
                lines.append(f"{key} = {_toml_string(row[key])}")
    lines.append("")
    lines.append("[privacy]")
    for key in ("consent_system", "consent_logs", "consent_files"):
        lines.append(f"{key} = {'true' if config.get('privacy', {}).get(key) else 'false'}")
    return "\n".join(lines) + "\n"


def save(config, path=CONFIG_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(dump(config), encoding="utf-8")
    tmp.replace(path)
    return path


def resolve(config, provider=None):
    """Return the effective provider row (spec + overrides) for a request."""
    provider = provider or config.get("provider") or "ollama"
    if provider not in PROVIDERS:
        raise ValueError("unknown assistant provider")
    spec = deepcopy(PROVIDERS[provider])
    overrides = config.get("providers", {}).get(provider, {})
    if config.get("provider") == provider:
        if config.get("model"):
            spec["model"] = config["model"]
        if config.get("base_url"):
            spec["base_url"] = config["base_url"]
    if overrides.get("model"):
        spec["model"] = overrides["model"]
    if overrides.get("base_url"):
        spec["base_url"] = overrides["base_url"]
    spec["provider"] = provider
    if not spec["base_url"]:
        raise ValueError(f"provider {provider} needs a base_url")
    return spec


def set_mode(config, mode):
    if mode not in MODES:
        raise ValueError("unknown assistant mode")
    config["mode"] = mode
    validate(config)
    return config
