"""Offline replay adapter contract.

The adapter turns a stored fixture into a normalized
:class:`~agent_eval.models.AdapterResponse`. Everything downstream works
against that stable shape.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..config import AdapterConfig, Pricing
from ..models import AdapterResponse


class AdapterError(RuntimeError):
    """Raised when fixture replay cannot produce a response."""


@dataclass
class AdapterRequest:
    """Everything an adapter needs to produce one response.

    ``case_id`` lets replay fixtures key stored responses by case.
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
        """Replay one stored response and return its normalized form."""
