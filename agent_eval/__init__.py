"""agent-eval: a reliability and regression harness for LLM agents.

Run a versioned suite of test cases against a pluggable model adapter, score
every case against a set of assertions, persist run history, and flag
regressions against a baseline run so a prompt or model change that quietly
breaks behaviour fails the build instead of shipping.

The whole harness runs on the Python standard library — no runtime
dependencies, no network calls unless an adapter you configure makes one.
"""

__version__ = "0.2.0"

__all__ = ["__version__"]
