# Gate 6: runtime compatibility

Does the change run on the versions it will be deployed to, not on the agent's machine?

## Find the target

Exact versions of language runtime, package manager, OS/arch, extensions and services, taken from a
deploy manifest, image digest or the server's own version output. `latest`, a range, or an unfilled
example value is not a target. If the declared and the observed target disagree: `fail`. If there is no
way to know the target: `inconclusive`.

## Checks on a matching isolated runtime (container, VM, CI runner)

- Run the runtime's version command and record expected vs observed. If they differ, the check does not
  count.
- Install dependencies from the lockfile without changing it.
- Parse/compile with the target interpreter (`python3.X -m py_compile`, `php -l`, `node --check`), lint,
  type check (record the checker's version separately from the runtime's), and the release build.
- Look for language features, APIs or extensions newer than the target (for example `match` on Python 3.9,
  `str.removeprefix` on 3.8, PHP 8 syntax on 7.4) and native packages with no build for the target arch.
- If the environment cannot be built, every check is `not_run`. Running on the host version and calling
  it compatible is a false pass.
