# Architecture

agent-eval is a small pipeline of single-responsibility modules. Data flows one
way — config + suite → run → score → store → compare/report — and every stage is
a plain function or dataclass that you can test in isolation.

## Module map

| Module | Responsibility |
|--------|----------------|
| `config.py` | Parse and validate the config; `Config`/`AdapterConfig`/`Pricing` models with dotted-path error reporting. |
| `suite.py` | Load a versioned suite; build `TestCase`s; compute an order-independent content hash. |
| `models.py` | Shared dataclasses: `AdapterResponse`, `TestCase`, `AssertionResult`, `CaseResult`, `RunResult` — all with `to_dict`/`from_dict`. |
| `seeding.py` | SHA-256 stable hashing and per-case seed derivation. |
| `adapters/` | One class per backend (`mock`, `openai`, `anthropic`, `http`) normalizing to `AdapterResponse`; `registry.build_adapter` is the factory. |
| `assertions/` | Pure `(spec, ctx) -> AssertionResult` functions; `registry.evaluate_assertion` dispatches and contains failures. |
| `jsonschema_mini.py` | Dependency-free JSON Schema validator (Draft-07 subset) used by the `json_schema` assertion. |
| `embedding.py` | Deterministic lexical embedders + cosine, used by `semantic_similarity`. |
| `scoring.py` | `score_case`: pass = all assertions pass; score = weighted mean. |
| `runner.py` | Orchestrates a run; deterministic and side-effect-free (clock/id are injectable). |
| `store.py` | SQLite run history + baseline pointer. |
| `regression.py` | `compare_runs`: classify each case (regression/fixed/added/removed/unchanged) and compute metric deltas. |
| `report.py` | Self-contained HTML and plain-text renderers for runs and comparisons. |
| `scaffold.py` | Canonical starter files for `init`. |
| `cli.py` | argparse front door with CI-friendly exit codes. |

## Key design decisions

- **Zero runtime dependencies.** Everything is standard library (`urllib`,
  `sqlite3`, `json`, `argparse`, `html`, `hashlib`). The JSON Schema validator
  and the similarity embedder are implemented in-tree precisely to avoid pulling
  in a dependency tree.
- **Adapters normalize, the core stays vendor-agnostic.** The scorer, store, and
  reporter only ever see `AdapterResponse`.
- **Injectable transport.** HTTP adapters take a `transport` callable, so most
  adapter tests use a fake transport without mocking `urllib`. Three integration
  tests exercise the real transport through an ephemeral loopback server.
- **Failures are data, not exceptions.** An adapter error on one case, or a
  malformed assertion, becomes a failing result. A 200-case run never aborts on
  one bad case.
- **Determinism is enforced, not hoped for.** Stable hashing (`hashlib`, never
  `hash()`), per-case seed derivation, injectable clock and id factory.

## On-disk formats

- **Config** — `agenteval.config.json` (gitignored, mode 600). Committed template
  is `agenteval.config.example.json`.
- **Suite** — `suite.json`: `{ name, version, cases[] }`.
- **Mock fixtures** — `responses.json`: `{ responses: { <case-id|input>: {...} }, default? }`.
- **History** — SQLite at `.agenteval/history.db`: a `runs` table (summary columns
  + the full `RunResult` as JSON) and a `baselines` table mapping suite → run id.
- **Reports** — single-file HTML with inline CSS; no external assets.

## Extension points

- **New adapter** — subclass `adapters.base.Adapter`, return an `AdapterResponse`,
  register it in `adapters/registry.py`.
- **New assertion** — write a `(spec, ctx) -> AssertionResult` function and add it
  to `assertions/registry.py`.
- **Real embeddings** — replace `embedding.embed` with any function returning a
  sparse `{feature: weight}` vector; `cosine` and the assertion are unchanged.
