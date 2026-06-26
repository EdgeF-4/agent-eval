# agent-eval

**A reliability and regression harness for LLM agents.** Run a versioned suite
of test cases against your agent, score every case, keep the history, and fail
the build when a prompt or model change quietly breaks behaviour.

![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/runtime%20deps-0-brightgreen)

---

I kept shipping changes to LLM-backed features — a reworded system prompt, a
model bump, a cheaper provider — and finding out *days later* that something
subtle had broken: the bot stopped citing the refund window, started wrapping
JSON in prose, or quietly got slower and more expensive. The eval scripts I
reached for could score a single run, but none of them remembered what "good"
looked like yesterday, so nothing ever *failed*. A regression you don't catch in
CI is a regression you ship.

agent-eval is the harness I wanted: a versioned suite, a pluggable adapter for
whatever agent you run, real assertions (not just string-match), persistent run
history, and a `compare` command that exits non-zero the moment a case that used
to pass starts failing. It has **zero runtime dependencies** — the whole thing
runs on the Python standard library — so it drops into any project and any CI
runner without dragging a tree of packages behind it.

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

### With pip (≈60 seconds, no API key)

```bash
pip install agent-eval        # or: git clone … && pip install .
agent-eval init               # scaffolds a config, suite, and offline fixtures
agent-eval run                # scores 5 cases, writes report.html
```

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
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install .
      - uses: actions/cache@v4
        with:
          path: .agenteval
          key: agenteval-history-${{ hashFiles('suite.json') }}
      - run: agent-eval compare --run        # exits 1 if anything regressed
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

Seed the baseline once (`agent-eval baseline`, commit/cache the result), and
every PR afterwards is checked against it.

## Determinism

Reproducibility is a requirement, not a nice-to-have: the same suite, adapter,
and seed produce the same run. agent-eval seeds a dedicated RNG, derives a stable
per-case seed from the global seed (so adding a case doesn't perturb the others),
and uses SHA-256 — never Python's per-process-randomized `hash()` — anywhere a
value has to be stable across processes.

## Development

```bash
pip install -e ".[dev]"
python -m pytest                       # full suite
python -m coverage run -m pytest && python -m coverage report
```

No network is touched by the tests — the HTTP adapters take an injectable
transport and the suite runs against the mock adapter.

## License

MIT — see [LICENSE](LICENSE).
