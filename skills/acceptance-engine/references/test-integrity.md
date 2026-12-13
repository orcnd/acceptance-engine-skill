# Gate 8: test integrity

Green tests are only worth something if they would turn red on a bug. This gate measures that on code
known to be broken and code known to be correct. The pass rate of the real test suite is not this metric.

## Mutation check (always, for changed modules)

```
python3 scripts/mutate_check.py --module pkg/pricing.py --test "python3 -m pytest -q tests/test_pricing.py" \
    --min-score 0.8 --json acceptance/gate-test-integrity.json
```

- The unmodified module runs first. It is the known-good sample and must pass; if it does not, the result
  is `inconclusive` (a red suite cannot be scored), and the red tests belong to gate 4.
- Then each mutant (flipped comparison, off-by-one literal, `return None`, swapped `+`/`-`, `and`/`or`,
  negated `if`) is applied alone and the tests run. Killed = tests failed. Survived = tests still pass.
- Score below the threshold is a confirmed `fail` with the surviving mutants listed (file, line, change).
  Above it, survivors are listed as `low` findings to look at.
- Fuller tools when available: `mutmut run` (Python), `npx stryker run` (JS/TS), `infection` (PHP). Record
  their score the same way. The bundled script is a small, dependency-free fallback.

For each survivor, say which test should have caught it and what assertion is missing. Common causes:
no assertion or `assert True`; `assertIsNotNone`/truthiness checks on a value; a mock that is never
asserted on; `try/except Exception: pass` around the assertions; boundary values never tested (`>=` vs `>`).

## Labelled samples (for checks that are not unit tests)

For the security, text-quality and runtime-compat checks, keep small labelled sets: samples known to be
defective and samples known to be correct, labelled by a human, not by the checker. Run the check on each:

- defective rejected = TP, defective passed = FN; correct passed = TN, correct rejected = FP
- miss rate FNR = FN / (TP + FN); false alarm rate FPR = FP / (TN + FP)

Report each suite separately with raw counts; a strong aggregate must not hide a weak security suite.
Exceeding a policy limit is `fail`; a zero denominator or too few samples is `inconclusive`. Without any
calibration, do not call the checks healthy.

## Never

Lower a threshold, delete a test, or change a label to make this gate pass. Known issues cannot excuse it.
Suggest fixes (the missing assertion, the boundary case); do not apply them during acceptance.
