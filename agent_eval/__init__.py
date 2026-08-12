"""agent-eval: an offline stored-baseline regression harness.

Replay recorded outputs against a versioned assertion suite, persist run
history, and flag regressions against an accepted baseline. The harness uses
only the Python standard library and performs no runtime network calls.
"""

__version__ = "0.3.0"

__all__ = ["__version__"]
