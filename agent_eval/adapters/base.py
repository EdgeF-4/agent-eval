"""Adapter contract.

An adapter is the only part of the harness that knows how to talk to a
specific agent or provider. Everything downstream works against the normalized
:class:`~agent_eval.models.AdapterResponse`, so adding a new backend never
touches the scorer, store, or reporter.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..config import AdapterConfig, Pricing
from ..models import AdapterResponse


class AdapterError(RuntimeError):
    """Raised when an adapter cannot produce a response (auth, transport, parse)."""


def resolve_api_key(config: AdapterConfig, *, required: bool = True) -> str | None:
    """Resolve an API key from the environment (preferred) or inline config.

    We never read secrets from anywhere but the configured env var or an inline
    field the user explicitly set; nothing is guessed from ambient state.
    """
    if config.api_key_env:
        value = os.environ.get(config.api_key_env)
        if value:
            return value
    if config.api_key:
        return config.api_key
    if required:
        hint = config.api_key_env or "<api_key_env>"
        raise AdapterError(
            f"{config.type} adapter needs an API key: set the '{hint}' "
            "environment variable or 'adapter.api_key' in your config."
        )
    return None


@dataclass
class AdapterRequest:
    """Everything an adapter needs to produce one response.

    ``case_id`` is carried so replay/mock adapters can key canned responses by
    case; live adapters ignore it.
    """

    input: Any
    case_id: str = ""
    seed: int | None = None
    tools: list[dict[str, Any]] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class Adapter(ABC):
    type: str = ""

    def __init__(self, config: AdapterConfig, pricing: Pricing | None = None) -> None:
        self.config = config
        self.pricing = pricing or Pricing()

    @abstractmethod
    def generate(self, request: AdapterRequest) -> AdapterResponse:
        """Run the agent on one request and return a normalized response."""

    # -- shared helpers ---------------------------------------------------
    def _messages_from_input(self, input_value: Any) -> list[dict[str, Any]]:
        """Coerce a string or message list into a chat-style message list."""
        if isinstance(input_value, str):
            return [{"role": "user", "content": input_value}]
        if isinstance(input_value, list):
            return input_value
        raise AdapterError(
            f"{self.type} adapter expects input to be a string or a list of "
            f"messages, got {type(input_value).__name__}"
        )
