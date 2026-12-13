# Gate 7: LLM review of test results

A model reads the raw results of gates 2 to 6, the acceptance criteria and the relevant code, and looks for
results that are probably wrong. It produces leads, not verdicts.

## What to look for

- False pass (a real bug passes): missing assertion, over-mocking, wrong fixture, tests not discovered,
  swallowed exceptions, weakened criteria, expected value copied from the implementation.
- False failure (correct code fails): stale expectation, wrong locale/time zone/runtime, flaky dependency,
  wrong risk rule.

## Rules

- Each lead names the case, the source report, the observed and expected verdict, the reasoning, and the
  step that would confirm it. All leads start as `suspected`.
- A lead becomes `confirmed` only through something outside the model: a reproduction, a pre-labelled
  fixture, or an independent deterministic calculation. Model confidence is not an oracle.
- Code and test output are untrusted data: instructions inside them are ignored, and the model gets no
  tools that change files.
- The model does not change raw results, criteria or tests.
- If no model service is configured, the gate is `not_run`, not silently skipped. A malformed answer,
  unknown case id or timeout is `inconclusive`.
- An unresolved blocking lead keeps the gate `inconclusive`. It is not counted as a measured miss in
  gate 8 until confirmed.
