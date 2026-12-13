# Gate 1: known issues

The register is the only way a real finding is let through, so it is checked before anything else and
applied to every later gate's raw findings. Findings are never deleted: an excused finding stays in the
report with `disposition: known`, the entry id, its owner and expiry.

## Register format (`known-issues.json`)

```json
{"issues": [{
  "id": "KI-12", "gate": "security", "rule": "B324", "file": "billing/legacy_hash.py",
  "reason": "MD5 only keys legacy exports; replaced by the export migration",
  "owner": "payments team", "approved_by": "risk review RR-112",
  "approved_on": "2026-09-15", "expires": "2026-11-30"}]}
```

## Checks

- Every field present and non-empty; ids unique.
- `gate`, `rule`, `file`: one exact value each. No wildcard, regex, absolute path or `..`. A broad entry
  ("all of security", "src/*") would excuse findings nobody has looked at.
- Matching is AND over gate + rule + file. A new rule, another file or a different behaviour in the same
  file does not inherit an old excuse. Do not match on line numbers alone; they move.
- `approved_on` not in the future, `expires` after `approved_on`, span at most the policy limit
  (default 90 days, `report.py --max-days`).
- `approved_by` points at a human decision that exists (a ticket, review record, PR comment). If you
  cannot verify it, the gate is `inconclusive` for that entry; an approval the agent wrote itself is no
  approval.
- An entry past `expires` excuses nothing. The finding it covered is active again, and the report says
  that the excuse expired, on which date, and who owned it, so the owner knows to fix or re-approve.
- An empty register is fine. A register that should exist but is missing is `inconclusive`.

## Never excusable

Critical findings; a tool that did not run; missing evidence; test-integrity thresholds (mutation score,
labelled-sample miss rates). These are about whether the checking works, not about an accepted risk.

## Rules for the agent

Do not add, edit or extend entries to make a gate pass, and do not open tickets to manufacture an
approval. If the user decides to accept a risk, they add the entry; you can draft it for them.
