# Gate 5: text quality

Scope: changed comments and docstrings, UI strings, error messages, translations, docs. Not identifiers,
protocol keys, third-party quotes, vendored files or deliberate fixture text.

## Checks

- Unsupported claims: "fastest", "secure", "100% accurate" with nothing behind them in the code or docs.
- Filler that carries no information, the same sentence pattern repeated many times, wrong context
  (copy from another product), unnatural translation.
- Error messages that mislead the user about what happened or what to do.
- Use the project's style guide where one exists; do not treat a single word or punctuation choice as a
  universal defect.

A local checker (for example a slop-check script or a linter for prose) can run first; record its rule
set version. An LLM pass can judge meaning, but its output is an opinion: findings are `suspected` and
`low`/`medium` unless the text is shown to be false (a claim contradicted by the code or a test). Never
say text "was written by AI"; describe the problem. Do not rewrite text during acceptance.
