# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/), and the project aims to follow
[Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-08-10

### Changed

- Renamed the distribution to `agent-regression-harness` because the previous
  package name belongs to an unrelated project on PyPI. The `agent-eval` command
  and Python import path are unchanged.
- Replaced the unsafe package-index quickstart with a verified source install.
- Added CI across Python 3.10 through 3.14.
- Restricted adapter endpoints to HTTP and HTTPS URL schemes.
- Updated the container installer and excluded local state from its build
  context.
- Clarified that transport integration tests use loopback but no external
  network.

## [0.1.0] — 2026-06-26

First release.

### Added
- Versioned JSON suites with an order-independent content hash.
- Pluggable adapters: `mock` (offline replay), `openai`, `anthropic`, and a
  generic `http` adapter, all normalizing to one response shape.
- Eleven assertion types: `exact`, `contains`, `not_contains`, `regex`,
  `is_json`, `json_schema`, `semantic_similarity`, `tool_call`, `tool_sequence`,
  `latency_budget`, `cost_budget`.
- Dependency-free JSON Schema validator (Draft-07 subset) and deterministic
  lexical similarity embedder.
- SQLite run history with a per-suite baseline pointer.
- Regression comparison that flags pass→fail cases and reports metric deltas.
- Self-contained HTML and plain-text reports for runs and comparisons.
- CLI: `init`, `run`, `baseline`, `compare`, `report`, with CI-friendly exit
  codes.
- Deterministic seeding (stable SHA-256 hashing, per-case seed derivation).
- Offline example suite, Docker quickstart, and a held publish script.
