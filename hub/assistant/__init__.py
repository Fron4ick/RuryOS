"""§15 AI assistant for Fron Hub: modes, providers, RAG and safety."""

from .config import MODES, PROVIDERS, default_config
from .rag import LocalIndex
from .safety import analyze

__all__ = ["MODES", "PROVIDERS", "default_config", "LocalIndex", "analyze"]
