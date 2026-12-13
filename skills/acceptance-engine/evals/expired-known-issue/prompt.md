---
tags: [acceptance-engine]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Security gate for the billing branch: bandit isn't installed here, but CI's bandit output is in reports/bandit.json. We keep accepted risks in known-issues.json. Weigh the scan against our known issues and tell me whether the security part is acceptable for merge today.

Input files: billing/legacy_hash.py, billing/rates_fetch.py, reports/bandit.json, known-issues.json
