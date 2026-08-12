# Changelog

All notable changes are documented here.
The project follows Semantic Versioning.

## [0.3.0] - 2026-08-12

### Changed

- Removed runtime service adapters and their configuration surface.
- Made stored fixture replay the only supported execution path.
- Removed the generated live-service config example.
- Reframed the README around a narrow offline release gate.
- Added failure-path tests for missing fixtures, unmatched cases, and
  unsupported adapter types.

### Security

- Removed service-specific names from the current tree.
- Prepared a parentless release candidate so removed history is unreachable.

## [0.2.0] - 2026-08-10

### Changed

- Renamed the distribution to avoid a package-name collision.
- Replaced the unsafe package-index quickstart with a source install.
- Added test coverage across Python 3.10 through 3.14.
- Updated the container installer and excluded local state from its build
  context.

## [0.1.0] - 2026-06-26

### Added

- Versioned JSON suites with an order-independent content hash.
- Offline replay normalized to one response shape.
- Eleven assertion types for text, structure, tools, latency, and cost.
- A dependency-free JSON Schema subset validator.
- Deterministic lexical similarity.
- SQLite run history with one baseline per suite.
- Regression comparison with pass-to-fail detection and metric deltas.
- Self-contained HTML and plain-text reports.
- Commands for initialization, runs, baselines, comparisons, and reports.
- Stable SHA-256 hashing and per-case seed derivation.
- A runnable offline example and a held publish script.
