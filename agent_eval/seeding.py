"""Deterministic seeding helpers.

Reproducibility is the whole point of a regression harness: the same suite, the
same adapter, and the same seed should produce the same run. Two rules make
that hold:

* Never use Python's built-in ``hash()`` for anything that crosses a process
  boundary — it is randomized per interpreter (``PYTHONHASHSEED``). We use
  SHA-256 instead so a case always maps to the same derived value.
* Derive a per-case seed from the global seed and the case id, so adding or
  reordering cases does not perturb the seed of unrelated cases.
"""

from __future__ import annotations

import hashlib
import random

# 2**32 - 1; keeps derived seeds inside the range most provider SDKs accept.
_SEED_MODULUS = 0xFFFFFFFF


def stable_hash(text: str) -> int:
    """Return a deterministic non-negative integer hash for ``text``."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def stable_hexdigest(text: str) -> str:
    """Return the full hex SHA-256 of ``text`` (used for suite content hashes)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def seed_for_case(global_seed: int | None, case_id: str) -> int | None:
    """Derive a stable per-case seed.

    If no global seed is configured we return ``None`` and let the adapter run
    unseeded. Otherwise we fold the case id into the global seed so each case is
    independently reproducible.
    """
    if global_seed is None:
        return None
    mixed = (global_seed & _SEED_MODULUS) ^ (stable_hash(case_id) & _SEED_MODULUS)
    return mixed & _SEED_MODULUS


def make_rng(seed: int | None) -> random.Random:
    """Return a freshly seeded ``random.Random`` instance.

    A dedicated instance (rather than the module-global ``random``) means
    callers never perturb, or get perturbed by, unrelated randomness.
    """
    # The RNG provides reproducible test cases and is never used for security.
    return random.Random(seed)  # nosec B311
