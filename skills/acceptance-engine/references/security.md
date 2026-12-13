# Gate 3: security

Two layers: tools first, then a source-to-sink review of the changed code and its trust boundaries.
Never attack production or real accounts.

## Tools (run what fits the stack; record command, version, exit code)

| Stack | Static analysis | Dependencies | Secrets |
|---|---|---|---|
| Python | `bandit -r . -f json -o bandit.json`, `semgrep --config auto --json -o semgrep.json` | `pip-audit -f json -o pip-audit.json` | `gitleaks detect --report-format json` |
| JS/TS | `semgrep --config auto --json`, eslint security plugin | `npm audit --json > audit.json` | `gitleaks` |
| PHP | `semgrep --config auto --json` | `composer audit --format=json` | `gitleaks` |

Convert output with `scripts/from_tool.py <tool> <file> --gate security --snapshot <id> --out acceptance/gate-security.json`.
A tool that is not installed and cannot be installed in a throwaway venv goes to `not_run`; it does not
mean "no issues". Never paste a real secret into the report; give type, masked value and location.

## Review the change by hand (mandatory areas when touched, directly or through a shared helper)

| Area | Look for |
|---|---|
| Passwords, tokens, reset links | crypto RNG, enough entropy, slow password hash, token expiry and single use, secrets in logs or responses |
| Login | auth bypass, user enumeration, rate limit or lockout, session fixation, cookie flags, MFA bypass |
| Registration | allow-listed fields, mass assignment of role/tenant, verification bypass, duplicate-signup races |
| Authorization | deny by default, server-side checks, object-level access (IDOR), tenant isolation, stale cached permissions |
| Privilege changes | admin routes, alternate HTTP methods, bulk endpoints, trusting role/owner/tenant sent by the client |
| Injection and I/O | parameterised queries (including ORDER BY / column names, which cannot be bound), output encoding, path and command injection, SSRF |

For each suspicion write the chain: attacker precondition, input they control, the missing guard, the
sensitive operation, the impact. If an area is not touched, note which files and routes you looked at.

## Confirm or leave suspected

- Confirmed: a test or script that shows the exploit working (or the guard missing) on this snapshot,
  run in isolation; or a tool finding whose hit is the defect (known-vulnerable version, hardcoded secret).
- Suspected: everything else, including a SAST pattern hit whose safety depends on a helper, config or
  database you cannot see or run. Record `certainty: suspected`, `evidence.kind: reasoning`, and a
  `not_run` entry naming what blocked confirmation, plus the next step (read the helper's source, run the
  payload against a test database, add a test with a malicious value).
- A model saying "this is safe" does not remove a tool finding. A tool saying nothing does not clear a
  hand-found chain.
- An unresolved suspicion in a mandatory area keeps the gate `inconclusive`; it is not a pass and not a
  fail.
