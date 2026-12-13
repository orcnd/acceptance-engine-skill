---
name: acceptance-engine
description: Decide whether a code change (often AI-written) is acceptable, through fixed gates that each write a machine-readable pass / fail / inconclusive result, merged into one acceptance report. Use it when the user asks to accept, sign off, gate, verify or review a PR, branch or change before merge ("is this mergeable", "run the acceptance check", "CI is green, can we ship", "are these tests any good", "check this against our known issues"), when tests pass but you doubt they test anything, when security scanner output has to be weighed against a register of accepted risks with expiry dates, or when you suspect a vulnerability you cannot run. Not for writing the feature itself or for a quick style-only review.
---

# Acceptance engine

A change is accepted only on evidence. Green CI, a confident model and a long list of tool names are not
evidence by themselves: tests can be vacuous, scanners can be skipped, and an LLM's suspicion is a guess.
This skill runs a fixed sequence of gates on one snapshot of the code. Each gate writes a JSON result;
`scripts/report.py` derives every verdict with the same rules and merges them into one report.

## Three verdicts, never merged

| Verdict | Means |
|---|---|
| `pass` | The gate's required checks ran on this snapshot and found no active blocking problem. |
| `fail` | A blocking problem is **confirmed**: a failing test, a reproduction, or a tool finding whose hit is the defect itself. |
| `inconclusive` | Nothing confirmed, but something required could not be settled: a suspicion without proof, a check that could not run, a missing gate, a stale snapshot. |

Overall: any `fail` makes the report `fail`; otherwise any `inconclusive` makes it `inconclusive`; otherwise
`pass`. Do not turn the gates into a score or an average. One failed gate is not offset by seven passes,
and "could not check" must never read as "checked and clean". An `inconclusive` report is an honest
answer: it says what is missing and how to get it.

## Confirmed versus suspected

A finding has `certainty: confirmed` only when its `evidence.kind` is `failing_test`, `reproduction` or
`tool`. Reading code and concluding "this looks injectable", by you or another model, is
`evidence.kind: reasoning` and stays `suspected`, however sure it feels. `report.py` downgrades any
"confirmed" finding that carries only reasoning. The reason: an agent that marks its own guesses as
facts will fail good code and pass bad code with the same confidence.

A tool finding confirms only when the match is the problem (a dependency with a published advisory, a
weak hash call, a hardcoded secret, a failing compile). A pattern hit that depends on data flow the tool
cannot see (string-built SQL, `shell=True`, an URL open) is a lead: it becomes confirmed after a test or
reproduction shows the bad behaviour. To confirm a suspicion, write the smallest test or repro that would
fail if it is real, run it, and attach its output. If you cannot (no database, missing internal package,
no access to the server), leave it suspected, record what blocked you in `not_run`, and say which
concrete step would settle it.

## The pipeline

Run the gates in this order, all on the same snapshot (a commit id, or a content hash when there is no
git). A result from an earlier snapshot does not carry over; if a gate changes code, the pipeline starts
again on the new snapshot.

| # | Gate | Question | Reference |
|---|---|---|---|
| 1 | `known-issues` | Is the register of excused findings valid, and which entries are expired? | references/known-issues.md |
| 2 | `optimization` | Does the change duplicate existing code or add measurable waste? (review only by default) | references/optimization.md |
| 3 | `security` | Do scanners and a source-to-sink review show a vulnerability? | references/security.md |
| 4 | `unit-tests` | Do the risk-relevant tests exist and pass? | references/unit-tests.md |
| 5 | `text-quality` | Is user-facing text accurate, without unsupported claims or filler? | references/text-quality.md |
| 6 | `runtime-compat` | Does it parse, build and run on the declared target versions? | references/runtime-compat.md |
| 7 | `llm-review` | Are any test results false passes or false failures? | references/llm-review.md |
| 8 | `test-integrity` | Would the tests catch a bug at all? Measured on deliberately broken code. | references/test-integrity.md |

Gates 4 to 6 may run in parallel once security has run. Read a gate's reference only when you run that
gate. When the user asks about one part ("check the tests", "weigh this scan against our known issues"),
run the gates that answer it, pass `--gates` to `report.py` with that subset, and say plainly which gates
were not run. A gate you skipped is never reported as passed.

## Gate result format

Write one file per gate, `acceptance/gate-<name>.json`. Gates record findings; they do not set their own
verdict.

```json
{"gate": "security", "snapshot": "3f2c1ab",
 "tools":    [{"cmd": "semgrep --config auto --json -o semgrep.json", "exit_code": 0, "version": "1.90.0"}],
 "findings": [{"id": "XSS-1", "rule": "unescaped-template-var", "file": "web/profile.py", "line": 41,
               "severity": "high", "certainty": "suspected",
               "evidence": {"kind": "reasoning", "ref": "bio reaches the template through a helper whose source is not in this repo"},
               "message": "..."}],
 "not_run":  [{"check": "XSS reproduction in a browser", "reason": "app needs the auth service, unreachable here"}],
 "metrics":  {}}
```

- `severity`: `critical`, `high`, `medium` block; `low`, `info` are reported but never block.
- `not_run`: every required check that could not run, with the reason. A tool that is missing, crashed or
  was never started goes here; it is not a clean result.
- Record the real command and exit code of every tool you ran. Naming a tool is not running it.

Helpers (standard library Python, run with `python3`; each has `--help`, so there is no need to read
their source):

- `scripts/mutate_check.py --module <file.py> --test "<test command>" --json acceptance/gate-test-integrity.json`
  breaks the module on purpose (flipped comparisons, off-by-one, constant returns, swapped operators)
  and lists the mutants the tests did not notice.
- `scripts/from_tool.py bandit|semgrep|npm-audit|pip-audit <output.json> --gate security --snapshot <id> --out acceptance/gate-security.json`
  converts scanner output into findings, marking data-flow rules as suspected.
- `scripts/report.py acceptance/ --known-issues known-issues.json [--gates a,b,c]` applies the register,
  derives each verdict, writes `acceptance-report.json` and `acceptance-report.md`, and exits 0 pass /
  1 fail / 3 inconclusive. Use `--today YYYY-MM-DD` only to reproduce an old decision.

Use the evidence you are given. When the user hands you a scanner's output (a CI artifact), convert that
file; do not install the scanner, fetch rule packs from the network or re-scan unless asked, and record
in the gate file that you used the CI output. A re-run is worth it only when the given output is stale
(older snapshot) or missing a check the gate requires.

## Known issues

A known issue is an excuse with an end date: it lets an accepted risk through for a while, and stops doing
so on its expiry date. Each entry needs `id`, `gate`, `rule`, `file` (exact values, no wildcards), `reason`,
`owner`, `approved_by` (a human decision you can point to, not a name the agent made up), `approved_on`
and `expires`. Expired entries excuse nothing and the finding counts again; invalid entries fail the
`known-issues` gate; critical findings, tools that did not run and test-integrity thresholds can never be
excused. Never edit the register or push an expiry date to make a gate pass; if the user wants an
extension, that is their decision to record. Details: references/known-issues.md.

## Report to the user

After `report.py`, answer in this shape:

1. Overall verdict in the first line, and the snapshot it applies to.
2. One line per gate: verdict and the reason (the finding, the missing check, or what passed).
3. Known issues applied (id, owner, expiry) and any that expired or are invalid.
4. For every `inconclusive`: the concrete step that would settle it (the test to write, the command to run
   where the app can start, the source to read).
5. For every `fail`: what to fix, smallest first. Do not fix it yourself unless asked; acceptance judges,
   it does not quietly repair.

Keep the user's wording out of verdicts: "tests pass" is a fact about the test run, "the code is correct"
is a claim that needs gate 8.
