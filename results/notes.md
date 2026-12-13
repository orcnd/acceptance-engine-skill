# Eval notes

- Iteration 1 ran both configurations in full (6 runs, $1.14 Sonnet).
- Iteration 2, first attempt: all three with_skill runs hit the account usage limit and stopped without a
  final answer ($0.65 spent). They were not graded, because there was no answer to grade, and were re-run
  once after the limit reset ($0.92). The iteration 2 figures come from that re-run.
- Iteration 2 baselines are the iteration 1 without_skill runs, copied over. The vacuous-tests baseline was
  re-graded only (`--grade-only`) against the new sixth grader (machine-readable result).
- Iteration 1 used 5 graders for green-but-vacuous-tests and iteration 2 used 6, so the two pass rates are
  not directly comparable for that case.
- The remaining with_skill miss (suspected-sql-injection) is a wording point: the answer did not state that
  ORDER BY cannot be bound as a query parameter. The security reference already says so; no change made.
- The fixtures use unittest-style tests (pytest-compatible), because pytest is not installed on the eval host.
