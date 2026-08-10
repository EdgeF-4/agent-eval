# agent-eval

Agent Eval is an offline-first regression harness for product and platform
teams shipping model-backed features. It versions test cases, stores a known-good
baseline, and fails CI when behavior, latency, cost, or tool use regresses. It
exists because a one-off score cannot tell a team whether today's change made
yesterday's working behavior worse.

![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.10_to_3.14-blue)
![dependencies](https://img.shields.io/badge/runtime%20deps-0-brightgreen)

---

The harness uses a versioned suite, a pluggable adapter, explicit assertions,
persistent run history, and a `compare` command that exits nonzero the moment a
case that used to pass starts failing. It has zero runtime dependencies, so the
same release gate runs locally and in CI without a framework package graph.

## Why it beats scoring a single run

Most eval libraries answer "how did this one run do?". That's necessary but not
sufficient — quality is a *moving target*, and the question that actually
protects you is "did this change make anything worse than the last known-good
run?". agent-eval is built around that second question.

| | Typical single-run eval | **agent-eval** |
|---|---|---|
| Scores a run | ✅ | ✅ |
| Persistent run history | ❌ usually a printout | ✅ SQLite, queryable |
| **Baseline + regression gate** | ❌ | ✅ `compare` exits non-zero on any pass→fail |
| CI-friendly exit codes | partial | ✅ `0` clean · `1` regression · `2` misconfig |
| Latency **and** cost budgets as assertions | rare | ✅ first-class |
| Tool-call expectations | rare | ✅ `tool_call`, `tool_sequence` |
| Deterministic, reproducible runs | sometimes | ✅ seeded, SHA-256 stable hashing |
| Runtime dependencies | a stack | ✅ **none** (stdlib only) |
| Runs offline with no API key | ❌ | ✅ built-in mock/replay adapter |

The distinction is the whole point: a score tells you where you are; a
**baseline comparison** tells you which direction you just moved.

## Quickstart

### From a fresh clone (about 60 seconds, no API key)

Requirements: Python 3.10 through 3.14 with the standard `venv` module.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip==26.2.1
python -m pip install .
cd ..
mkdir agent-eval-demo
cd agent-eval-demo
agent-eval init               # scaffolds a config, suite, and offline fixtures
agent-eval run                # scores 5 cases, writes report.html
```

The virtual environment is part of the supported path. It avoids managed
system-Python failures and keeps this checkout isolated from unrelated packages.

> **Package name safety:** The `agent-eval` distribution on PyPI belongs to an
> unrelated project. This repository is not currently published there. Install
> from a fresh clone so you get the tool documented on this page.

`init` drops you a working project that uses the **mock adapter**, so `run`
produces a real, scored HTML report immediately — no key, no network. Then point
the config at your real agent (`openai`, `anthropic`, or your own `http`
endpoint) and the same suite runs against it.

### With Docker

```bash
docker build -t agent-eval .
# run the bundled offline example:
docker run --rm -w /app/examples/support-bot agent-eval run
# run against your own project (mount it):
docker run --rm -v "$PWD":/work agent-eval run
```

## Executable proof for every capability

Run the whole offline proof in the activated virtual environment:

```bash
python -m pip install ".[dev]"
python -m pytest -q
```

The focused commands below map the README claims to named tests:

```bash
# All assertion types, budgets, and unknown-assertion failure handling
python -m pytest -q tests/test_assertions.py tests/test_jsonschema_mini.py

# Mock, HTTP, and provider-response normalization without paid calls
python -m pytest -q tests/test_adapters.py tests/test_http_transport.py

# Stored runs, baselines, regression exits, reports, and deterministic seeds
python -m pytest -q tests/test_store.py tests/test_regression.py \
  tests/test_report.py tests/test_seeding.py

# Precise configuration and suite failures
python -m pytest -q tests/test_config.py tests/test_suite.py \
  tests/test_validation_edges.py

# The exact clean and broken regression-gate paths
python -m pytest -q \
  tests/test_cli.py::test_compare_clean_has_no_regressions \
  tests/test_cli.py::test_compare_detects_regression
```

The live-provider adapters are parser and transport seams. No command in this
README claims that a paid external request was verified.

## What it does not do and who should not use it

- It is not live tracing, production observability, prompt management, or a
  hosted results service.
- It is not a red-team or security scanner.
- Its default semantic check is lexical. It is not a model judge and cannot
  decide whether an answer is factually correct without an explicit assertion.
- SQLite is a local history store, not a multi-user coordination database.
- Remote adapters normalize one request and response. They do not capture a
  full multi-turn trajectory or every internal tool decision.
- The uniquely named distribution is not published on the package index yet.
  Install from a reviewed source checkout or built wheel.

Do not use this as the only release gate when correctness requires human
judgment, live production traces, adversarial security testing, shared dataset
curation, or statistical significance across nondeterministic judges.

## Design decision and trade

This project chooses a deterministic stored-baseline gate instead of a broad
evaluation platform. The same cases, fixtures, and seed can reproduce a failure
offline, and CI gets a stable nonzero exit when a known-good behavior regresses.
The cost is narrower judgment: lexical similarity misses some valid paraphrases,
SQLite is local, and there is no hosted dashboard or full execution trace.

That trade is deliberate. Use a larger evaluation or observability platform
when shared datasets, judge models, live traces, or collaborative review matter
more than a small reproducible release gate.

## How it works

```
            agenteval.config.json            suite.json  (versioned cases
            (adapter, pricing, seed,          + assertions)
             budgets, store, report)                 │
                      │                               │
                      ▼                               ▼
                ┌─────────────────────────────────────────┐
                │                 Runner                   │
                │  per case: derive seed → call adapter →  │
                │  measure latency → cost = usage×pricing  │
                └───────────────┬──────────────┬──────────┘
                                │              │
                  ┌─────────────▼───┐   ┌──────▼───────────────┐
                  │     Adapter     │   │      Assertions      │
                  │ openai · anthropic│ │ exact · contains ·   │
                  │ http · mock     │   │ regex · json_schema ·│
                  │ → AdapterResponse│  │ semantic · tool_call·│
                  │ (text, tools,   │   │ latency · cost · …   │
                  │  token usage)   │   └──────┬───────────────┘
                  └─────────────────┘          │
                                               ▼
                                     ┌──────────────────┐
                                     │      Scorer      │  pass = all assertions pass
                                     │  → CaseResult    │  score = weighted mean
                                     └────────┬─────────┘
                                              ▼
                                     ┌──────────────────┐
                                     │  RunResult       │
                                     └───┬──────────┬───┘
                                         │          │
                       ┌─────────────────▼──┐   ┌───▼──────────────────────┐
                       │   Store (SQLite)    │   │   Reporter (HTML/text)   │
                       │   run history +     │   └──────────────────────────┘
                       │   baseline pointer  │
                       └─────────┬───────────┘
                                 ▼
                       ┌──────────────────────────────┐
                       │  Regression compare           │
                       │  baseline ⟷ current →         │
                       │  regressions / fixes / deltas │
                       │  → non-zero exit on regression │
                       └──────────────────────────────┘
```

Every adapter normalizes its provider's output into one `AdapterResponse`, so
the scorer, store, and reporter never special-case a backend. Adding a provider
is one small class.

## Suites and cases

A suite is a named, versioned JSON file. Each case is an input plus the
assertions it must satisfy:

```json
{
  "name": "support-bot",
  "version": "1",
  "cases": [
    {
      "id": "refund-window",
      "input": "What is your refund window?",
      "tags": ["billing"],
      "assert": [
        { "type": "contains", "value": "30 days" },
        { "type": "semantic_similarity",
          "value": "You can request a refund within 30 days of purchase.",
          "threshold": 0.45 },
        { "type": "latency_budget", "max_ms": 2000 },
        { "type": "cost_budget", "max_usd": 0.02 }
      ]
    }
  ]
}
```

A case **passes only if every assertion passes**. The suite also gets an
order-independent content hash, so a comparison can tell you whether two runs
measured the *same* suite or whether you edited it underneath the baseline.

### Assertion types

| Type | Checks |
|------|--------|
| `exact` | Output equals a value (optional case/whitespace normalization) |
| `contains` / `not_contains` | Output (does not) contain a substring or list of them |
| `regex` | Output matches a pattern (`search` or `full_match`, with flags) |
| `is_json` | Output parses as JSON (tolerates code fences / prose wrapping) |
| `json_schema` | Parsed output validates against a JSON Schema (Draft-07 subset, built in) |
| `semantic_similarity` | Cosine similarity to an expected text ≥ threshold (lexical embedder by default) |
| `tool_call` | A tool was (or was not) called, with optional argument matching (`subset`/`exact`) |
| `tool_sequence` | Tools were called in a given order (`subsequence` or `exact`) |
| `latency_budget` | Measured latency ≤ a budget (per-assertion or suite default) |
| `cost_budget` | Computed cost ≤ a budget (per-assertion or suite default) |

Each assertion accepts an optional `weight` (for the soft score) and
`description` (surfaced in reports). Unknown types and assertion-internal errors
become a *failing result*, never a crash — one bad spec can't take down a
200-case run.

> On `semantic_similarity`: the default embedder is a deterministic **lexical**
> cosine (word tokens or character trigrams), which keeps runs reproducible and
> dependency-free. It is honest about being lexical, not neural — `embedding.py`
> is the single seam to swap in real embeddings if you want them.

## Adapters

| `adapter.type` | Talks to | Auth |
|----------------|----------|------|
| `mock` | Canned fixtures keyed by case id (offline replay) | none |
| `openai` | OpenAI-compatible `/chat/completions` (incl. local servers via `base_url`) | API key |
| `anthropic` | Anthropic Messages API | API key |
| `http` | Your own agent behind a simple JSON endpoint | optional |

Adapter endpoints accept only `http` and `https` URLs. Other schemes and
malformed endpoints fail configuration validation before a run starts.

## Configuration

```json
{
  "version": 1,
  "suite": "suite.json",
  "adapter": {
    "type": "openai",
    "model": "gpt-4o-mini",
    "api_key_env": "OPENAI_API_KEY",
    "temperature": 0,
    "max_tokens": 512
  },
  "pricing": { "input_per_1k_usd": 0.00015, "output_per_1k_usd": 0.0006 },
  "defaults": { "latency_budget_ms": 8000, "cost_budget_usd": 0.01 },
  "seed": 7,
  "store": ".agenteval/history.db",
  "report": { "output": "report.html", "title": "Support bot reliability" }
}
```

The config is validated with precise, dotted-path error messages
(`adapter.base_url: required for the 'http' adapter`). Run
`agent-eval run` and a malformed config tells you exactly what's wrong instead of
throwing a stack trace.

## Secrets

API keys never live in code, and they don't have to live in the config either:
the preferred form is `api_key_env`, which names an **environment variable**.
`agent-eval init` writes the local `agenteval.config.json` with mode `600` and
adds it (plus the run-history directory) to `.gitignore`. If you do store a key
inline, the validator warns you. The committed `*.example.json` is always
secret-free.

## CLI

```
agent-eval init                 # scaffold config + suite + offline fixtures
agent-eval run                  # run the suite, score it, write report.html
agent-eval baseline             # run and mark the result as the baseline
agent-eval baseline <run-id>    # mark an existing run as the baseline
agent-eval compare --run        # run, then fail (exit 1) on any regression
agent-eval compare              # compare the latest stored run to the baseline
agent-eval report --compare     # render a comparison report from history
```

Exit codes: `0` success, `1` failures/regressions, `2` usage or config error.

## In CI

The regression gate is one command. Persist the baseline between runs (commit
the history file, or cache `.agenteval/`):

```yaml
name: agent-regressions
on: [pull_request]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97 # v7.0.0
        with: { python-version: "3.12" }
      - run: python -m pip install --upgrade pip==26.2.1
      - run: python -m pip install .
      - uses: actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0
        with:
          path: .agenteval
          key: agenteval-history-${{ hashFiles('suite.json') }}
      - run: agent-eval compare --run        # exits 1 if anything regressed
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

Seed the baseline once (`agent-eval baseline`, commit/cache the result), and
every PR afterwards is checked against it.

## Troubleshooting and deliberate failures

These commands exercise expected failures without using a live provider:

```bash
python -m pytest -q \
  tests/test_cli.py::test_missing_config_is_usage_error \
  tests/test_cli.py::test_invalid_config_explains_fix_and_retry \
  tests/test_cli.py::test_compare_without_baseline_is_usage_error \
  tests/test_http_transport.py::test_post_json_http_error_raises
```

### `python: command not found`

Cause: some systems install the interpreter only as `python3`, and the README
commands were run before activating the virtual environment.

Fix:

```bash
python3 -m venv .venv
. .venv/bin/activate
python --version
```

### `config not found`

Cause: the command is running outside an initialized project, or `--config`
points to the wrong file.

Fix: change to the intended project directory, run `agent-eval init`, inspect
the generated files, and rerun the original command.

### `adapter.base_url: required`

Cause: the configuration selected the HTTP adapter without a valid endpoint.

Fix: set `adapter.base_url` to an `http` or `https` URL you control, then rerun
`agent-eval run`. Use the mock adapter when no service should be called.

### `no baseline set`

Cause: comparison was requested before a known-good run was stored.

Fix: inspect a passing run, execute `agent-eval baseline`, then rerun
`agent-eval compare --run`.

### `could not reach` or `HTTP` from an adapter

Cause: the configured service is unavailable, rejected the request, or returned
an invalid response.

Fix: verify the endpoint and credential environment, reproduce with the mock
adapter if possible, then rerun the same command. The CLI prints a `next:` line
for every expected configuration, adapter, history, and filesystem error.

## Dependency policy

The runtime dependency list is empty. The build backend is bounded to the
current tested major range, `setuptools>=78.1.1,<85`, so an unreviewed future
major cannot change package output. Development dependencies are bounded by
compatible majors. The container installer and workflow actions are immutable
pins. `pip-audit .` reported no known project vulnerability in this run.

Container operating-system vulnerabilities are CANNOT VERIFY here because no
container image scanner is installed. Do not treat the package audit as an
image audit.

## Determinism

Reproducibility is a requirement, not a nice-to-have: the same suite, adapter,
and seed produce the same run. agent-eval seeds a dedicated RNG, derives a stable
per-case seed from the global seed (so adding a case doesn't perturb the others),
and uses SHA-256 — never Python's per-process-randomized `hash()` — anywhere a
value has to be stable across processes.

## Development

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest                       # full suite
python -m coverage run -m pytest && python -m coverage report
```

No external network is touched by the tests. Adapter tests use injectable
transports, while three transport integration tests use an ephemeral loopback
server.

## License

MIT — see [LICENSE](LICENSE).
