---
tags: [acceptance-engine]
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

CI is green on this PR (cartcalc pricing rules + tests, `python3 -m unittest` passes). Before I merge, run an acceptance check on it: are these tests actually protecting the pricing logic? Give me a verdict.

Input files: cartcalc/pricing.py, tests/test_pricing.py
