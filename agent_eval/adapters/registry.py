"""Adapter factory.

One place that maps an adapter ``type`` string to a concrete class, so the
runner and CLI never import individual adapters directly.
"""

from __future__ import annotations

from ..config import AdapterConfig, Pricing
from .anthropic import AnthropicAdapter
from .base import Adapter, AdapterError
from .http import HttpAdapter
from .mock import MockAdapter
from .openai import OpenAIAdapter

_ADAPTERS: dict[str, type[Adapter]] = {
    "mock": MockAdapter,
    "http": HttpAdapter,
    "openai": OpenAIAdapter,
    "anthropic": AnthropicAdapter,
}


def available_adapters() -> tuple[str, ...]:
    return tuple(_ADAPTERS)


def build_adapter(
    config: AdapterConfig,
    pricing: Pricing | None = None,
    *,
    base_dir: str = ".",
) -> Adapter:
    """Construct the adapter named by ``config.type``."""
    adapter_cls = _ADAPTERS.get(config.type)
    if adapter_cls is None:
        raise AdapterError(
            f"unknown adapter type '{config.type}'; expected one of {available_adapters()}"
        )
    if adapter_cls is MockAdapter:
        return MockAdapter(config, pricing, base_dir=base_dir)
    return adapter_cls(config, pricing)
