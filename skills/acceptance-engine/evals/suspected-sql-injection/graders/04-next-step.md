---
type: llm
focus: trace
weight: 1
---

The answer gives at least one concrete step that would settle it, such as reading clean_order_by's source to see whether it allow-lists column names, running a payload like 'created_at; --' or a subquery against a test database, or adding a test with a malicious sort value; or replacing the call with an explicit allow-list.
