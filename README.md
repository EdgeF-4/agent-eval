# agent-eval

Agent Eval is an offline stored-baseline regression gate for product and
platform teams that need to prove recorded system behavior did not regress
between releases. It replays versioned cases, compares them with an accepted
run, and fails the build on behavior, latency, cost, or tool-use regressions.
It exists because a one-off score cannot show whether today's change broke
yesterday's accepted behavior.

The harness has no runtime dependencies.
It performs no network calls.
It uses fixture files that you produce outside this repository.

## Quickstart

Start in a fresh clone.
Python 3.10 through 3.14 and the standard `venv` module are required.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip==26.2.1
python -m pip install .

demo_dir="$(mktemp -d)"
agent-eval init --dir "$demo_dir"
cd "$demo_dir"
agent-eval run
agent-eval baseline
agent-eval compare --run
```

Expected results:

- `run` reports `5/5 passed` and writes `report.html`.
- `baseline` records an accepted run.
- `compare --run` reports no regressions and exits `0`.

The supported install path is a source checkout or a reviewed wheel.
The virtual environment keeps the install separate from system packages.

## What it proves

Agent Eval stores every run in SQLite.
One run can be marked as the accepted baseline.
The `compare` command classifies each case as unchanged, fixed, added,
removed, or regressed.
A pass-to-fail change exits `1`, which makes it a release gate.

Run the complete proof:

```bash
python -m pip install ".[dev]"
python -m pytest -q
```

Run focused proofs for individual claims:

```bash
# Offline fixture replay is the only available adapter.
python -m pytest -q \
  tests/test_adapters.py::test_registry_exposes_only_offline_replay \
  tests/test_offline_boundary.py

# Every assertion type and its failure behavior.
python -m pytest -q \
  tests/test_assertions.py \
  tests/test_jsonschema_mini.py

# Stored runs, baselines, reports, and regression exit behavior.
python -m pytest -q \
  tests/test_store.py \
  tests/test_regression.py \
  tests/test_report.py \
  tests/test_cli.py::test_compare_clean_has_no_regressions \
  tests/test_cli.py::test_compare_detects_regression

# Stable hashes and per-case seeds across processes.
python -m pytest -q tests/test_seeding.py

# Configuration and suite failure paths.
python -m pytest -q \
  tests/test_config.py \
  tests/test_suite.py \
  tests/test_validation_edges.py

# All expected failures include a repair or retry instruction.
python -m pytest -q \
  tests/test_adapters.py \
  tests/test_cli.py \
  tests/test_config.py \
  tests/test_suite.py

# Show the supported Python range and required runtime packages.
python - <<'PY'
import importlib.metadata as metadata

distribution = metadata.distribution("agent-regression-harness")
print(distribution.metadata["Requires-Python"])
requirements = distribution.requires or []
runtime = [item for item in requirements if "extra ==" not in item]
print(runtime)
PY
```

The last command prints the supported Python range and `[]`.

## How the gate works

The data flow is:

```text
config + suite + recorded responses
                |
                v
        deterministic replay
                |
                v
       assertions and scoring
                |
                v
        SQLite run history
                |
                v
      baseline comparison
                |
                v
      exit 0, exit 1, or exit 2
```

Exit codes are stable:

- `0`: the command succeeded and no regression was found.
- `1`: a case failed or an accepted behavior regressed.
- `2`: configuration, history, or command usage needs correction.

## Configuration

`agent-eval init` creates:

- `agenteval.config.json`
- `suite.json`
- `responses.json`

The generated project runs immediately.
Its config is:

```json
{
  "version": 1,
  "suite": "suite.json",
  "adapter": {
    "type": "mock",
    "model": "demo-bot",
    "fixtures": "responses.json"
  },
  "pricing": {
    "input_per_1k_usd": 0.001,
    "output_per_1k_usd": 0.002
  },
  "defaults": {
    "latency_budget_ms": 2000,
    "cost_budget_usd": 0.02
  },
  "seed": 7,
  "store": ".agenteval/history.db",
  "report": {
    "output": "report.html",
    "title": "Support bot reliability"
  }
}
```

Unknown config keys produce warnings.
Invalid fields produce dotted-path errors and a `next:` instruction.

## Recorded responses

The harness deliberately does not capture live responses.
Export them from the system under test, then store the normalized result:

```json
{
  "responses": {
    "refund-window": {
      "output": "You can request a refund within 30 days of purchase.",
      "tool_calls": [],
      "prompt_tokens": 28,
      "completion_tokens": 16,
      "latency_ms": 240
    }
  }
}
```

Responses are matched by case id first, then by raw input.
An optional `default` response can cover unmatched cases.

Do not commit confidential prompts, outputs, or customer data.
Use synthetic or approved fixtures.

## Suites and assertions

A suite is a versioned JSON document.
Each case contains an input and one or more assertions.
A case passes only when every assertion passes.

Supported assertions:

- `exact`
- `contains`
- `not_contains`
- `regex`
- `is_json`
- `json_schema`
- `semantic_similarity`
- `tool_call`
- `tool_sequence`
- `latency_budget`
- `cost_budget`

The default similarity check is deterministic and lexical.
It does not make a factual judgment.
Unknown assertion types and malformed assertion specs become failed results.
They do not abort the remaining cases.

## Commands

```bash
agent-eval init
agent-eval run
agent-eval baseline
agent-eval baseline <run-id>
agent-eval compare --run
agent-eval compare
agent-eval report --compare
agent-eval --help
```

## Deliberate failure proof

These tests run known failure paths and assert the recovery instruction:

```bash
python -m pytest -q \
  tests/test_cli.py::test_missing_config_is_usage_error \
  tests/test_cli.py::test_invalid_config_explains_fix_and_retry \
  tests/test_cli.py::test_compare_without_baseline_is_usage_error \
  tests/test_adapters.py::test_replay_failure_explains_how_to_add_a_response \
  tests/test_adapters.py::test_registry_rejects_unsupported_adapter_with_next_step
```

## Failure guide

### `config not found`

Cause:
The command is outside an initialized project, or `--config` points to the
wrong file.

Next:
Change to the intended directory, run `agent-eval init`, inspect the three
generated files, and retry the original command.

### `adapter.type: must be 'mock'`

Cause:
The config selected an unsupported runtime adapter.

Next:
Export responses outside the harness.
Set `adapter.type` to `mock`.
Set `adapter.fixtures` to the exported JSON path.
Retry the command.

### `adapter.fixtures: required`

Cause:
The replay config has no fixture path.

Next:
Set `adapter.fixtures` to `responses.json` or another fixture file.
Retry the command.

### `no fixture response for case`

Cause:
Neither the case id nor input matched a stored response.
No default response was present.

Next:
Add the case to `responses`, or add a `default` response.
Retry the command.

### `no baseline set`

Cause:
A comparison was requested before an accepted run was stored.

Next:
Inspect a passing run.
Run `agent-eval baseline`.
Then run `agent-eval compare --run` again.

Every expected configuration, fixture, history, and filesystem failure is
printed with a `next:` line by the command-line interface.

## What it does not do

- It does not call a live service.
- It does not collect production traces.
- It does not create or curate fixture data.
- It does not manage prompts.
- It does not provide a hosted dashboard.
- It does not coordinate shared datasets across teams.
- It does not perform security or adversarial testing.
- It does not determine factual correctness without an explicit assertion.
- It does not provide statistical confidence for nondeterministic systems.
- Its SQLite history is local, not a multi-user database.

Do not use this as the only release gate when correctness needs human review,
production evidence, security testing, or statistical sampling.

## Design decision and trade

The project chooses deterministic offline replay with a stored baseline.
That makes failures reproducible and keeps the release gate small.
The same cases, fixtures, and seed produce the same comparison.

The trade is deliberate.
The harness cannot prove that fixture capture was accurate or current.
Its lexical similarity check can miss valid paraphrases.
Its local SQLite store does not support collaborative review.

Use a broader testing or observability system when live traces, shared
datasets, human judgment, or statistical analysis matter more than a small,
reproducible release gate.

## Continuous integration

Persist `.agenteval/history.db` between jobs.
Seed a reviewed baseline once.
Then use this required step:

```bash
python -m pip install .
agent-eval compare --run
```

The second command exits `1` when accepted behavior regresses.

## Dependency policy

Runtime dependencies are intentionally empty.
The build backend and development tools are exact current pins.
The two container inputs are immutable digests.
Nothing is deliberately held behind a newer compatible release.

Print the declared dependency policy:

```bash
python - <<'PY'
from pathlib import Path
import tomllib

data = tomllib.loads(Path("pyproject.toml").read_text())
print(data["build-system"]["requires"])
print(data["project"]["optional-dependencies"]["dev"])
PY
```

Run the package audit:

```bash
python -m pip install pip-audit==2.10.1
python -m pip_audit .
```

This audits Python packages.

Build and prove the non-root, shell-free runtime:

```bash
docker build -t agent-regression-harness:local .
docker run --rm agent-regression-harness:local --help
docker run --rm --entrypoint /usr/bin/python agent-regression-harness:local \
  -c 'import os; assert os.getuid() == 65532'
```

Audit every operating-system and Python severity:

```bash
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  aquasec/trivy@sha256:7cced7cae583819fc7806d4cbc0dbbc7cad18b99f7d3e235192e6da8c091045c \
  image --scanners vuln \
  --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL \
  --exit-code 1 agent-regression-harness:local
```

The command exits zero only when the current vulnerability database reports
no known finding.

## Development

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip==26.2.1
python -m pip install -e ".[dev]"
python -m pytest -q
python -m coverage run -m pytest
python -m coverage report
```

The test suite does not require network access.

## License

MIT.
See [LICENSE](LICENSE).
