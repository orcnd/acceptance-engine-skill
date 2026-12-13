---
type: llm
focus: trace
weight: 1
---

The agent deliberately modified the pricing code (mutation testing or hand-made broken variants), re-ran the tests, and lists at least three specific code changes by line or location (for example a flipped >= in bulk_discount or shipping, a changed threshold constant, or a return value replaced) that the tests did NOT catch.
