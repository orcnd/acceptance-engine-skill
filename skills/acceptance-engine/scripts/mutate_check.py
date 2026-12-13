#!/usr/bin/env python3
"""Mutation check for a Python module (standard library only).

Breaks the module on purpose, one small change at a time, runs the given test command after each
change and reports which mutants the tests did NOT notice ("survivors"). A healthy suite fails on
every mutant; a vacuous one (assert True, mocks that assert nothing, catch-all try/except) lets
them survive.

Mutations:
  compare     flip a comparison (<  <=  >  >=  ==  !=  is  in)
  off-by-one  integer literal n -> n + 1
  return      `return <expr>` -> `return None` (or `return 0` when the expression is None)
  arith       +  <->  -,  *  <->  /
  boolop      and <-> or
  negate      `if cond` -> `if not cond`

The unmodified module is run first: it is the known-good sample and must pass, otherwise the
result is inconclusive (a red suite says nothing about whether it would catch a bug).

Usage:
  mutate_check.py --module pkg/pricing.py --test "python3 -m pytest -q" [--cwd .]
                  [--max 40] [--timeout 60] [--min-score 0.8] [--json gate-test-integrity.json]
Exit code: 0 score >= min-score, 1 below it, 2 baseline failed / nothing to mutate.
The JSON it writes is a gate result that report.py understands (gate "test-integrity").
"""
import argparse, ast, copy, datetime, hashlib, json, shlex, subprocess, sys, time
from pathlib import Path

CMP_FLIP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
            ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Is: ast.IsNot, ast.IsNot: ast.Is,
            ast.In: ast.NotIn, ast.NotIn: ast.In}
ARITH_FLIP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}
SYM = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!=",
       ast.Is: "is", ast.IsNot: "is not", ast.In: "in", ast.NotIn: "not in",
       ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.And: "and", ast.Or: "or"}


def find_sites(tree):
    """Return a list of (kind, lineno, description, path) where path locates the node by walk index."""
    sites = []
    for idx, node in enumerate(ast.walk(tree)):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Compare):
            for k, op in enumerate(node.ops):
                if type(op) in CMP_FLIP:
                    sites.append(("compare", line, f"{SYM[type(op)]} -> {SYM[CMP_FLIP[type(op)]]}", (idx, k)))
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            sites.append(("off-by-one", line, f"{node.value} -> {node.value + 1}", (idx, None)))
        elif isinstance(node, ast.Return) and node.value is not None:
            is_none = isinstance(node.value, ast.Constant) and node.value.value is None
            sites.append(("return", line, "return <expr> -> return " + ("0" if is_none else "None"), (idx, None)))
        elif isinstance(node, ast.BinOp) and type(node.op) in ARITH_FLIP:
            sites.append(("arith", line, f"{SYM[type(node.op)]} -> {SYM[ARITH_FLIP[type(node.op)]]}", (idx, None)))
        elif isinstance(node, ast.BoolOp):
            new = ast.Or if isinstance(node.op, ast.And) else ast.And
            sites.append(("boolop", line, f"{SYM[type(node.op)]} -> {SYM[new]}", (idx, None)))
        elif isinstance(node, ast.If):
            sites.append(("negate", line, "if cond -> if not cond", (idx, None)))
    sites.sort(key=lambda s: s[1])
    return sites


def apply(tree, site):
    kind, _, _, (idx, k) = site
    t = copy.deepcopy(tree)
    node = list(ast.walk(t))[idx]
    if kind == "compare":
        node.ops[k] = CMP_FLIP[type(node.ops[k])]()
    elif kind == "off-by-one":
        node.value = node.value + 1
    elif kind == "return":
        is_none = isinstance(node.value, ast.Constant) and node.value.value is None
        node.value = ast.Constant(0 if is_none else None)
    elif kind == "arith":
        node.op = ARITH_FLIP[type(node.op)]()
    elif kind == "boolop":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif kind == "negate":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
    ast.fix_missing_locations(t)
    return ast.unparse(t) + "\n"


def run(cmd, cwd, timeout):
    t0 = time.time()
    try:
        p = subprocess.run(cmd if isinstance(cmd, list) else shlex.split(cmd), cwd=cwd,
                           capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr)[-2000:], round(time.time() - t0, 2)
    except subprocess.TimeoutExpired:
        return "timeout", "", round(time.time() - t0, 2)


def snapshot_id(cwd):
    try:
        p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True).stdout.strip()
        if p.returncode == 0:
            return p.stdout.strip() + ("+dirty" if dirty else "")
    except FileNotFoundError:
        pass
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--module", required=True, help="Python file to mutate")
    ap.add_argument("--test", required=True, help='test command, e.g. "python3 -m pytest -q"')
    ap.add_argument("--cwd", default=".")
    ap.add_argument("--max", type=int, default=40, help="max mutants (spread evenly over the file)")
    ap.add_argument("--timeout", type=int, default=60, help="seconds per test run")
    ap.add_argument("--min-score", type=float, default=0.8, help="killed/total needed to pass")
    ap.add_argument("--only", help="comma list of mutation kinds to use")
    ap.add_argument("--snapshot", help="snapshot id to record (default: git HEAD, else content hash)")
    ap.add_argument("--json", help="write a test-integrity gate result here")
    a = ap.parse_args()

    mod = Path(a.module)
    original = mod.read_bytes()
    tree = ast.parse(original.decode())
    sites = find_sites(tree)
    if a.only:
        keep = set(a.only.split(","))
        sites = [s for s in sites if s[0] in keep]
    if len(sites) > a.max:  # spread evenly instead of taking the top of the file
        step = len(sites) / a.max
        sites = [sites[int(i * step)] for i in range(a.max)]

    snap = a.snapshot or snapshot_id(a.cwd) or "sha256:" + hashlib.sha256(original).hexdigest()[:16]
    result = {"gate": "test-integrity", "snapshot": snap,
              "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
              "tools": [], "findings": [], "not_run": [], "metrics": {}}

    code, out, dur = run(a.test, a.cwd, a.timeout)
    result["tools"].append({"cmd": a.test, "exit_code": code, "seconds": dur, "role": "baseline (known-good sample)"})
    print(f"baseline: exit {code} in {dur}s")
    if code != 0:
        result["not_run"].append({"check": "mutation testing",
                                  "reason": f"test command does not pass on the unmodified code (exit {code}); "
                                            "a red suite cannot be scored. Last output: " + out[-400:]})
        return finish(result, a, 2)
    if not sites:
        result["not_run"].append({"check": "mutation testing", "reason": f"no mutation sites found in {mod}"})
        return finish(result, a, 2)

    killed, survived = [], []
    try:
        for i, site in enumerate(sites, 1):
            kind, line, desc, _ = site
            try:
                mod.write_text(apply(tree, site))
            except Exception as e:  # unparse problem: skip this site
                print(f"  skip {kind} line {line}: {e}")
                continue
            code, out, dur = run(a.test, a.cwd, a.timeout)
            m = {"kind": kind, "file": str(mod), "line": line, "change": desc, "test_exit": code}
            (survived if code == 0 else killed).append(m)
            print(f"  [{i:>2}/{len(sites)}] {'SURVIVED' if code == 0 else 'killed  '} {kind:<10} line {line:<4} {desc}")
    finally:
        mod.write_bytes(original)

    total = len(killed) + len(survived)
    score = len(killed) / total if total else 0.0
    result["metrics"] = {"module": str(mod), "mutants": total, "killed": len(killed), "survived": len(survived),
                         "score": round(score, 3), "min_score": a.min_score, "survivors": survived}
    print(f"\nmutation score {len(killed)}/{total} = {score:.0%} (min {a.min_score:.0%})")
    for s in survived:
        print(f"  survivor: {s['file']}:{s['line']} {s['kind']} {s['change']}")
    if score < a.min_score:
        result["findings"].append({
            "id": "TI-mutation-score", "rule": "mutation-score-below-threshold", "file": str(mod),
            "severity": "high", "certainty": "confirmed",
            "evidence": {"kind": "tool", "ref": f"mutate_check.py: {len(survived)} of {total} deliberate bugs "
                                                f"went unnoticed by `{a.test}`"},
            "message": f"Tests pass but miss {len(survived)}/{total} injected bugs (score {score:.0%} < "
                       f"{a.min_score:.0%}). Survivors: " +
                       "; ".join(f"line {s['line']} {s['change']}" for s in survived[:12])})
        rc = 1
    else:
        for s in survived:
            result["findings"].append({
                "id": f"TI-survivor-{s['line']}-{s['kind']}", "rule": "surviving-mutant", "file": str(mod),
                "severity": "low", "certainty": "confirmed", "evidence": {"kind": "tool", "ref": "mutate_check.py"},
                "message": f"line {s['line']} {s['change']} not detected"})
        rc = 0
    return finish(result, a, rc)


def finish(result, a, rc):
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(result, indent=2))
        print(f"wrote {a.json}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
