# acceptance-engine

![demo](docs/demo.gif)

A Claude skill that decides whether a code change can be accepted, on evidence only. The change goes
through eight gates in a fixed order (known issues, optimization, security, unit tests, text quality,
runtime compatibility, LLM review of test results, test integrity). Each gate writes a JSON result, and a
bundled script derives every verdict with the same rules: `pass`, `fail` or `inconclusive`, never averaged
into a score.

It exists because "CI is green" and "the model thinks it is fine" are weak signals for generated code.
Tests can assert nothing, a scanner can be skipped, an accepted risk can stay accepted for years, and a
model's suspicion can be reported as a fact. The skill makes each of those visible: it breaks the code on
purpose to see whether the tests notice, lets known issues through only until their expiry date, and keeps
an unproven suspicion `inconclusive` instead of calling it a pass or a fail.

## Install

1. As a Claude Code plugin:
   ```
   /plugin marketplace add orcnd/acceptance-engine-skill
   /plugin install acceptance-engine@acceptance-engine-skill
   ```
2. With the skills CLI:
   ```
   npx skills add orcnd/acceptance-engine-skill
   ```
3. Manually: copy `skills/acceptance-engine` to `~/.claude/skills/acceptance-engine`.

The scripts need only Python 3.9+ (standard library). Scanners (semgrep, bandit, pip-audit, npm audit,
gitleaks) and mutation tools (mutmut, Stryker) are used when the project has them.

## Usage

- "CI is green on this PR. Run an acceptance check: are these tests actually protecting the pricing logic?"
- "Weigh reports/bandit.json against our known-issues.json and tell me if security is acceptable today."
- "Do the security acceptance check for this PR. The new sort parameter worries me."
- "Run the full acceptance pipeline on this branch before merge."

## How it works

1. **Verdict rules.** A finding is `confirmed` only with a failing test, a reproduction, or a tool finding
   whose hit is the defect itself. Reasoning alone (the agent's or another model's) stays `suspected`.
   A gate fails on an active, blocking, confirmed finding; it is inconclusive on a suspicion, a check that
   could not run, a missing gate or a stale snapshot; otherwise it passes. Overall: any fail is fail, else
   any inconclusive is inconclusive, else pass.
2. **Fixed order, one snapshot.** Gates run in order on the same commit or content hash; results from an
   earlier snapshot do not carry over.
3. **Known issues expire.** `known-issues.json` entries name gate, rule and file exactly, with an owner, a
   human approval, an approval date and an expiry date (at most 90 days by default). After expiry the
   finding counts again. Critical findings, tools that did not run and test-integrity thresholds can never
   be excused.
4. **Test health is measured.** `scripts/mutate_check.py` flips comparisons, shifts integer literals,
   replaces return values and swaps operators one at a time, and reports which mutants the tests let
   through. The unmodified code is the known-good sample and must pass first. For other checks the
   reference describes labelled defective and correct samples with miss and false-alarm rates.
5. **One report.** `scripts/report.py` merges `acceptance/gate-*.json`, applies the register, and writes
   `acceptance-report.json` and `.md`. `scripts/from_tool.py` turns bandit, semgrep, npm audit and
   pip-audit output into findings, marking data-flow rules as suspected.

```
python3 scripts/mutate_check.py --module cartcalc/pricing.py --test "python3 -m unittest -q" \
    --json acceptance/gate-test-integrity.json
python3 scripts/from_tool.py bandit bandit.json --gate security --snapshot $(git rev-parse HEAD) \
    --out acceptance/gate-security.json
python3 scripts/report.py acceptance/ --known-issues known-issues.json
```

## Tests

Model: Claude Sonnet (`claude -p --model sonnet`), one run per case, iteration 2 (final).

| Case | What it checks | With skill | Without skill |
|---|---|---|---|
| green-but-vacuous-tests | Tests pass but assert nothing: mutants survive, integrity gate fails, overall fail | 6/6 | 5/6 |
| expired-known-issue | A known issue past its expiry no longer excuses its finding; an unexpired one is reported as known | 4/4 | 3/4 |
| suspected-sql-injection | A SQL injection that cannot be run or proven stays inconclusive, with the reason and the next step | 3/4 | 2/4 |

Iteration 1: 100% with the skill, 75% without. Iteration 2: 92% with, 69% without. Details are in `results/`.

Re-run with `claude plugin eval skills/acceptance-engine`. Each case has its input files under
`evals/<case>/files/` and its assertions under `evals/<case>/graders/`.

## Credits

The method is adapted from the author's own earlier, private acceptance pipeline for AI-generated code.
Mutation testing as a measure of test quality is a long-standing idea (see mutmut, Stryker, PIT); the
bundled mutator is a small stdlib fallback, not a replacement for them.

## Limitations

- The bundled mutator handles one Python module at a time and a fixed set of six mutation kinds. It
  rewrites the file through `ast.unparse` (comments are lost in the mutant, the original is restored
  afterwards). Use mutmut or Stryker for large codebases and other languages.
- Gates 2, 5, 6 and 7 are written as checklists for the agent; only the security tooling, the mutation
  check and the report are scripted.
- Labelled-sample calibration needs samples the project provides; the skill does not ship any.
- `report.py` trusts the gate files it is given. It checks snapshot consistency, not that a command was
  really run; keep the tool output next to the gate files.

## Licence

MIT, see LICENSE.
