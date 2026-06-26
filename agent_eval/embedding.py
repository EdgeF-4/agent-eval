"""Local, deterministic text embedders for similarity assertions.

These are *lexical* embedders, not neural ones — they turn text into a sparse
term-frequency vector and compare with cosine similarity. That keeps the
``semantic_similarity`` assertion dependency-free and perfectly reproducible,
which is what a regression harness needs. Two methods are available:

* ``lexical`` (default) — word tokens; good for "did the answer mention the
  right things" checks.
* ``char_ngram`` — character trigrams; more forgiving of word-order and minor
  wording changes.

If you need true neural-embedding similarity, ``embed`` is the single seam to
replace: return any sparse ``{feature: weight}`` mapping and ``cosine`` does the
rest.
"""

from __future__ import annotations

import math
import re
from collections import Counter

_WORD_RE = re.compile(r"[a-z0-9]+")


def _word_tokens(text: str) -> list[str]:
    return _WORD_RE.findall(text.lower())


def _char_ngrams(text: str, n: int = 3) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text.lower()).strip()
    if len(cleaned) < n:
        return [cleaned] if cleaned else []
    return [cleaned[i : i + n] for i in range(len(cleaned) - n + 1)]


def embed(text: str, method: str = "lexical") -> dict[str, float]:
    """Return a sparse term-frequency vector for ``text``."""
    if method == "char_ngram":
        features = _char_ngrams(text)
    elif method == "lexical":
        features = _word_tokens(text)
    else:
        raise ValueError(f"unknown embedding method '{method}'")
    return dict(Counter(features))


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    """Cosine similarity between two sparse vectors, in ``[0, 1]``."""
    if not a or not b:
        return 0.0
    shared = set(a) & set(b)
    dot = sum(a[k] * b[k] for k in shared)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def similarity(text_a: str, text_b: str, method: str = "lexical") -> float:
    """Cosine similarity between two texts under the chosen embedder."""
    return cosine(embed(text_a, method), embed(text_b, method))
