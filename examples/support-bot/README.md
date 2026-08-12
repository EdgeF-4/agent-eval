# Example: support-bot

This runnable example demonstrates the full stored-baseline gate.
It uses synthetic fixtures and requires no network access.

```bash
cd examples/support-bot
agent-eval run
agent-eval baseline
agent-eval compare --run
```

The suite covers:

- refund policy text, similarity, latency, and cost
- structured order status
- expected tool use
- exact and pattern matching
- a professional-response check

## Try a deliberate regression

Change the `greeting` output in `responses.json` so it no longer contains
`hello`.
Then run:

```bash
agent-eval compare --run
```

The greeting case changes from pass to fail.
The command reports a regression and exits `1`.

## Boundary

This example scores recorded fixtures only.
It does not call or configure a live service.
Produce fixtures elsewhere, review them for sensitive data, and replay them
here against the same suite.
