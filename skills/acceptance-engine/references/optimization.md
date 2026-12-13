# Gate 2: optimization (review)

Accumulated generated code tends to re-implement helpers that already exist, stack wrappers and repeat
queries. This gate looks for that before security and tests, so that later gates judge the final code.
Default mode is review: report, do not change code. Apply changes only when the user asks, and then
restart the pipeline on the new snapshot.

## Checks

- For each new function or block, search the codebase for an existing helper doing the same business rule,
  conversion or error handling (`grep -rn` the key calls and literals). Similar names alone are no reason
  to merge.
- Old and new paths together: conditions layered on conditions, wrappers around wrappers, dead branches,
  validation done twice, the same state kept in two places.
- Waste: queries or network calls inside loops (N+1), loading whole tables to use one row, repeated
  computation, quadratic loops over growing data.
- Do not merge code that sits on different permission or tenant boundaries just because it looks alike.

## Evidence

A speed or load claim needs a before/after measurement on the same data and runtime (query count, timing
distribution over several runs, memory). No measurement, no claim: report the idea as a proposal and, if
the user required a measured gain, record `not_run`. Fewer lines is not faster.

## Verdict inputs

Optimization opportunities are usually `low` findings (they do not block). Use `medium` or higher only for
confirmed waste with a measurement (for example an N+1 shown by a query counter in a test). No
opportunities found is a valid pass. A pass here says nothing about safety or correctness.
