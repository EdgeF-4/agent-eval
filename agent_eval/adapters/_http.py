"""Tiny JSON-over-HTTP transport built on the standard library.

Factored into its own module and injected into adapters as a callable so the
adapters can be unit-tested with a fake transport — no network, no mocking of
``urllib`` internals.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .base import AdapterError


def post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout: float = 30.0,
) -> dict[str, Any]:
    """POST ``payload`` as JSON and return the parsed JSON response.

    Raises :class:`AdapterError` for transport and decode failures so callers
    get one consistent exception type.
    """
    try:
        parsed_url = urllib.parse.urlsplit(url)
        parsed_port = parsed_url.port
    except ValueError as exc:
        raise AdapterError("invalid endpoint URL") from exc
    if parsed_url.scheme.lower() not in {"http", "https"}:
        raise AdapterError("unsupported URL scheme: expected http or https")
    if not parsed_url.hostname:
        raise AdapterError("invalid endpoint URL: missing hostname")
    if parsed_port is not None and not 1 <= parsed_port <= 65535:
        raise AdapterError("invalid endpoint URL: port must be between 1 and 65535")

    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="POST")
    request.add_header("Content-Type", "application/json")
    for key, value in headers.items():
        request.add_header(key, value)
    try:
        # The scheme allowlist above excludes local-file and custom handlers.
        with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace") if hasattr(exc, "read") else str(exc)
        raise AdapterError(f"HTTP {exc.code} from {url}: {detail[:500]}") from exc
    except urllib.error.URLError as exc:  # pragma: no cover - network dependent
        raise AdapterError(f"could not reach {url}: {exc.reason}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AdapterError(f"non-JSON response from {url}: {raw[:200]}") from exc
