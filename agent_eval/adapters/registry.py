"""Adapter factory.

One place that maps an adapter ``type`` string to a concrete class, so the
runner and CLI never import individual adapters directly.
"""

from __future__ import annotations

from ..config import AdapterConfig, Pricing
from .base import Adapter, AdapterError
from .mock import MockAdapter

_ADAPTERS: dict[str, type[Adapter]] = {
    "mock": MockAdapter,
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
            f"unknown adapter type '{config.type}'; use 'mock', set "
            "adapter.fixtures to a fixture JSON file, and retry"
        )
    return MockAdapter(config, pricing, base_dir=base_dir)
