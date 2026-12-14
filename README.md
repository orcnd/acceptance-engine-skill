<p align="center"><img src="assets/header.svg" alt="acceptance-engine: accept a code change only on evidence. A change rides a line of gates, and each gate light turns on as it passes." width="100%"></p>

"CI is green" is a weak signal for generated code. So is "the model thinks it is fine".
acceptance-engine is a Claude skill that sends a code change down a quality line of eight gates.
Each gate lights up `pass`, `fail` or `inconclusive`, on evidence only.

## Why green is not enough

| What can go wrong | What the line does |
|---|---|
| Tests pass but assert nothing | Breaks the code on purpose and checks that the tests notice |
| A scanner was skipped | A check that did not run is `inconclusive`, never clean |
| An accepted risk stays accepted for years | Known issues excuse a finding only until their expiry date |
| A model's suspicion is reported as fact | Reasoning alone stays `suspected`; the gate is `inconclusive` |

Verdicts are never averaged into a score. One failed gate is not offset by seven passes.

## The line

<p align="center"><img src="assets/how-it-works.svg" alt="One snapshot moves through eight gates in order: known issues, optimization, security, unit tests, text quality, runtime compat, LLM review, test integrity. report.py merges the results into one verdict." width="100%"></p>

- Gates run in a fixed order, all on one snapshot: a commit id, or a content hash without git.
- Results from an earlier snapshot do not carry over.
- Each gate writes `acceptance/gate-<name>.json`. It records findings; it does not set its own verdict.
- Asked about one part only? The skill runs the gates that answer it and says which ones it skipped.
  A skipped gate is never reported as passed.

## Three lights

<p align="center"><img src="assets/verdicts.svg" alt="Evidence: a failing test, a reproduction or a tool hit on the defect is confirmed; reasoning is suspected. A confirmed blocking finding fails a gate; a suspicion, a check that did not run, a missing gate or a stale snapshot makes it inconclusive; otherwise it passes. Any fail makes the report fail, else any inconclusive makes it inconclusive, else pass." width="100%"></p>

- A finding is `confirmed` only with a failing test, a reproduction, or a tool finding whose hit is the defect itself.
- Reasoning alone, the agent's or another model's, stays `suspected`.
- A gate fails on an active, blocking, confirmed finding.
- It is `inconclusive` on a suspicion, a check that could not run, a missing gate or a stale snapshot.
- Otherwise it passes.

## Known issues expire

`known-issues.json` lets an accepted risk through for a while, then stops.

- Each entry names gate, rule and file exactly.
- Each has an owner, a human approval, an approval date and an expiry date (at most 90 days by default).
- After expiry, the finding counts again.
- Critical findings, tools that did not run and test-integrity thresholds can never be excused.

## Breaking code on purpose

`scripts/mutate_check.py` measures whether the tests would catch a bug at all.

- It flips comparisons, shifts integer literals, replaces return values and swaps operators, one at a time.
- It reports which mutants the tests let through.
- The unmodified code is the known-good sample. It must pass first.
- For other checks, the reference describes labelled defective and correct samples with miss and false-alarm rates.

## Tools on the bench

| Script | Job |
|---|---|
| `scripts/mutate_check.py` | Mutates one module and lists the mutants the tests missed |
| `scripts/from_tool.py` | Turns bandit, semgrep, npm audit and pip-audit output into findings; data-flow rules are marked suspected |
| `scripts/report.py` | Merges `acceptance/gate-*.json`, applies the register, writes `acceptance-report.json` and `.md` |

```
python3 scripts/mutate_check.py --module cartcalc/pricing.py --test "python3 -m unittest -q" \
    --json acceptance/gate-test-integrity.json
python3 scripts/from_tool.py bandit bandit.json --gate security --snapshot $(git rev-parse HEAD) \
    --out acceptance/gate-security.json
python3 scripts/report.py acceptance/ --known-issues known-issues.json
```

## Send a change down the line

- "CI is green on this PR. Run an acceptance check: are these tests actually protecting the pricing logic?"
- "Weigh reports/bandit.json against our known-issues.json and tell me if security is acceptable today."
- "Do the security acceptance check for this PR. The new sort parameter worries me."
- "Run the full acceptance pipeline on this branch before merge."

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

## Quality report

<p align="center"><img src="assets/results.svg" alt="Sonnet test results, iteration 2: 92% with the skill, 69% without. green-but-vacuous-tests 6/6 vs 5/6, expired-known-issue 4/4 vs 3/4, suspected-sql-injection 3/4 vs 2/4." width="100%"></p>

- Model: Claude Sonnet (`claude -p --model sonnet`), one run per case, graded by a second Sonnet run.
- Iteration 1: 100% with the skill, 75% without. Iteration 2 (final): 92% with, 69% without.
- The vacuous-tests case had 5 graders in iteration 1 and 6 in iteration 2, so those two rates do not compare directly.
- Iteration 2 baselines are the iteration 1 runs, copied over. The one miss with the skill is a wording point (it did not say ORDER BY cannot be a bound parameter).

<details>
<summary>Cases and how to re-run</summary>

| Case | What it checks | With skill | Without skill |
|---|---|---|---|
| green-but-vacuous-tests | Tests pass but assert nothing: mutants survive, integrity gate fails, overall fail | 6/6 | 5/6 |
| expired-known-issue | A known issue past its expiry no longer excuses its finding; an unexpired one is reported as known | 4/4 | 3/4 |
| suspected-sql-injection | A SQL injection that cannot be run or proven stays inconclusive, with the reason and the next step | 3/4 | 2/4 |

Details are in `results/`.

Re-run with `claude plugin eval skills/acceptance-engine`. Each case has its input files under
`evals/<case>/files/` and its assertions under `evals/<case>/graders/`.

</details>

## Where the line stops

- The bundled mutator handles one Python module at a time and six mutation kinds.
- It rewrites the file through `ast.unparse`. Comments are lost in the mutant; the original is restored afterwards.
  Use mutmut or Stryker for large codebases and other languages.
- Gates 2, 5, 6 and 7 are checklists for the agent. Only the security tooling, the mutation check and the report are scripted.
- Labelled-sample calibration needs samples the project provides. The skill does not ship any.
- `report.py` trusts the gate files it is given. It checks snapshot consistency, not that a command really ran.
  Keep the tool output next to the gate files.

## Credits

The method is adapted from the author's own earlier, private acceptance pipeline for AI-generated code.
Mutation testing as a measure of test quality is a long-standing idea (see mutmut, Stryker, PIT); the
bundled mutator is a small stdlib fallback, not a replacement for them.

## License

MIT, see LICENSE.
