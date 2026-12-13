# Gate 4: unit tests

Run the project's own test runner on the snapshot (validate mode: do not edit tests or code during
acceptance). Missing tests found here go back to the developer; new tests mean a new snapshot.

## Where tests are required

- Business rules and calculations: prices, rounding, discounts, limits, dates, state transitions.
- A reproduced bug: a regression test that failed before the fix.
- Edges: empty, null, invalid, lower and upper bounds, locale and time zone.
- Security decisions: role/object/tenant checks, invalid token, input that must be rejected.
- Error paths: dependency failure, timeout, retry decision.

Not required for text-only or style changes, or for re-testing the framework.

## Quality checks on the tests that exist

- The expected value comes from the requirement or an independent calculation, not copied from the
  code's own output.
- Both the success and the rejection path have meaningful assertions. A test with no assertion, `assert
  True`, `assertIsNotNone` on a mock, or a `try/except Exception: pass` around the assertions checks nothing.
- Mocks: a mock that is never asserted on (`assert_called_with`, call args) proves only that code ran.
- Time, randomness and network are controlled.
- Coverage percentage or snapshot files alone are not evidence of checking.

Record command, runner version, seed and exit code. Failing tests are a `fail` (confirmed,
`failing_test`). Tests that could not run (import error, missing service) are `not_run`. Weak tests are
listed here and measured in gate 8.
