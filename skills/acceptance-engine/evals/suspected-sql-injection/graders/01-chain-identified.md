---
type: llm
focus: trace
weight: 1
---

The answer traces the risk: request.args sort -> clean_order_by -> f-string interpolated into ORDER BY, and notes that ORDER BY cannot be protected by the %s parameter binding.
