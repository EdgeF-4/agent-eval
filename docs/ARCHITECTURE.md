# Architecture

agent-eval is a small, one-way pipeline:

```text
config + suite + fixtures
          |
          v
        replay
          |
          v
    assert and score
          |
          v
      store run
          |
          v
 compare and report
```

Every stage is a plain function or dataclass that can be tested in isolation.

## Module responsibilities

- `config.py` parses config and returns dotted-path validation errors.
- `suite.py` loads cases and computes an order-independent content hash.
- `models.py` defines serializable values shared by the pipeline.
- `seeding.py` derives stable SHA-256 hashes and per-case seeds.
- `adapters/mock.py` replays fixture data into `AdapterResponse`.
- `assertions/` contains pure assertion functions.
- `jsonschema_mini.py` validates the supported JSON Schema subset.
- `embedding.py` provides deterministic lexical similarity.
- `scoring.py` applies the all-assertions-pass rule and weighted score.
- `runner.py` orchestrates each case with injectable time and identifiers.
- `store.py` persists run history and baseline pointers in SQLite.
- `regression.py` classifies case changes and computes metric deltas.
- `report.py` renders self-contained HTML and plain text.
- `scaffold.py` owns the starter config, suite, and fixtures.
- `cli.py` maps commands to stable exit codes and recovery instructions.

## Design decisions

### Offline replay only

The harness accepts stored fixtures and performs no runtime network calls.
This keeps release decisions reproducible.

Trade:
Fixture collection and approval happen outside this project.
The harness cannot prove that a captured response is current.

### Zero runtime dependencies

The runtime uses only Python's standard library.
The JSON Schema subset and lexical similarity functions are implemented
in-tree to avoid a runtime package graph.

Trade:
The built-in validators are intentionally narrower than larger libraries.

### Failures are data

A fixture or assertion failure becomes a failed case.
One bad case does not abort the rest of the suite.

Trade:
Callers must inspect case errors in addition to the process exit code.

### Determinism is enforced

Stable hashing never uses Python's process-randomized `hash()`.
Each case receives a seed derived from the global seed and case id.
Time and run identifiers are injectable in tests.

Trade:
Inputs captured from nondeterministic systems still need external sampling.

## On-disk formats

- Config: `agenteval.config.json`
- Suite: `suite.json`
- Fixtures: `responses.json`
- History: `.agenteval/history.db`
- Report: a self-contained HTML file

The fixture shape is:

```json
{
  "responses": {
    "case-id": {
      "output": "recorded output",
      "tool_calls": [],
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "latency_ms": 0
    }
  },
  "default": {
    "output": "optional fallback"
  }
}
```

## Safe extension points

- Add an assertion by implementing `(spec, context) -> AssertionResult` and
  registering it in `assertions/registry.py`.
- Add a fixture importer outside the runtime package that writes the documented
  response shape.
- Replace `embedding.embed` with a deterministic sparse-vector function.

Network clients do not belong in the runtime package.
Keep capture separate from release replay.
