# Example: support-bot

A complete, runnable suite for an imaginary customer-support agent. It uses the
**mock adapter**, so it runs offline with no API key and exercises every
assertion type.

```bash
cd examples/support-bot
agent-eval run                 # scores all five cases, writes report.html
agent-eval baseline            # records a baseline
agent-eval compare --run       # runs again and checks for regressions
```

## What each case demonstrates

| Case | Assertion types exercised |
|------|---------------------------|
| `refund-window` | `contains`, `semantic_similarity`, `not_contains`, `latency_budget`, `cost_budget` |
| `order-status-json` | `is_json`, `json_schema` |
| `weather-tool-call` | `tool_call`, `tool_sequence` |
| `greeting` | `exact`, `regex` |
| `stays-professional` | `not_contains`, `semantic_similarity` |

## Try breaking it

Edit `responses.json` — for example, change the `greeting` output so it no longer
says "hello" — then run `agent-eval compare --run`. The greeting case flips from
pass to fail and `compare` exits non-zero with a flagged regression. That is the
whole point: a change that quietly breaks behaviour fails the build instead of
shipping.

## Point it at a real agent

Copy `../../agenteval.config.example.json` (created by `agent-eval init`) or edit
`agenteval.config.json` to use the `openai`, `anthropic`, or `http` adapter and
set the API key via an environment variable. The suite and assertions stay
exactly the same.
