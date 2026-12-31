"""Secret storage for provider API keys via Secret Service (§15.2)."""

import shutil
import subprocess


SERVICE = "io.ruryos.Fron.assistant"


class SecretStoreUnavailable(RuntimeError):
    """Raised when no system secret service is reachable."""


class SecretBackend:
    def get(self, provider):
        raise NotImplementedError

    def set(self, provider, value):
        raise NotImplementedError

    def delete(self, provider):
        raise NotImplementedError


class SecretToolBackend(SecretBackend):
    """Secret Service via secret-tool (libsecret). Keys are stored by the OS daemon."""

    def __init__(self, executable=None):
        self.executable = executable if executable is not None else shutil.which("secret-tool")

    def _run(self, args, stdin=None):
        if not self.executable:
            raise SecretStoreUnavailable("secret-tool is not installed")
        try:
            return subprocess.run([self.executable, *args], input=stdin, text=True,
                                  capture_output=True, timeout=30, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            raise SecretStoreUnavailable("Secret Service is unavailable") from exc

    def get(self, provider):
        result = self._run(["lookup", "service", SERVICE, "provider", provider])
        if result.returncode != 0:
            raise SecretStoreUnavailable("Secret Service is unavailable")
        return result.stdout.strip() or None

    def set(self, provider, value):
        if not isinstance(value, str) or not value:
            raise ValueError("empty secret")
        result = self._run(["store", "--label", f"RuryOS: {provider}",
                            "service", SERVICE, "provider", provider], stdin=value)
        if result.returncode != 0:
            raise SecretStoreUnavailable("Secret Service is unavailable")

    def delete(self, provider):
        self._run(["clear", "service", SERVICE, "provider", provider])


class MemoryBackend(SecretBackend):
    """In-memory backend for tests only; never persisted."""

    def __init__(self, initial=None):
        self.items = dict(initial or {})

    def get(self, provider):
        return self.items.get(provider)

    def set(self, provider, value):
        if not isinstance(value, str) or not value:
            raise ValueError("empty secret")
        self.items[provider] = value

    def delete(self, provider):
        self.items.pop(provider, None)


def mask(value):
    if not value:
        return ""
    return "••••" + value[-4:] if len(value) > 4 else "••••"
