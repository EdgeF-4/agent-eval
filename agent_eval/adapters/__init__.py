"""Pluggable agent adapters."""

from __future__ import annotations

from .anthropic import AnthropicAdapter
from .base import Adapter, AdapterError, AdapterRequest, resolve_api_key
from .http import HttpAdapter
from .mock import MockAdapter
from .openai import OpenAIAdapter
from .registry import available_adapters, build_adapter

__all__ = [
    "Adapter",
    "AdapterError",
    "AdapterRequest",
    "AnthropicAdapter",
    "HttpAdapter",
    "MockAdapter",
    "OpenAIAdapter",
    "available_adapters",
    "build_adapter",
    "resolve_api_key",
]
