#!/usr/bin/env python3
"""Merge per-gate JSON results into one acceptance report (standard library only).

Each gate writes gate-<name>.json:
  {"gate": "security", "snapshot": "<commit or content hash>",
   "tools":    [{"cmd": "...", "exit_code": 0, "version": "..."}],
   "findings": [{"id", "rule", "file", "severity": "critical|high|medium|low|info",
                 "certainty": "confirmed|suspected",
                 "evidence": {"kind": "failing_test|reproduction|tool|reasoning", "ref": "..."},
                 "message"}],
   "not_run":  [{"check": "...", "reason": "..."}],      # required checks that could not run
   "metrics":  {...}}
Gates do not set their own verdict. This script derives it, so the rules are the same everywhere:

  fail          an active, blocking (critical/high/medium), confirmed finding
  inconclusive  no fail, but an active blocking suspected finding, a not_run entry, a missing gate
                file, or a snapshot that differs from the others
  pass          none of the above

A finding only counts as confirmed with evidence of kind failing_test, reproduction or tool; a
"confirmed" finding whose evidence is only reasoning (an LLM or a human reading code) is downgraded
to suspected. Known issues (known-issues.json) excuse a finding only while unexpired, valid and an
exact gate+rule+file match; critical findings are never excused. Overall: any fail -> fail; else any
inconclusive -> inconclusive; else pass. Verdicts are never averaged or merged into a score.

Usage:
  report.py RESULTS_DIR_OR_FILES... [--known-issues known-issues.json] [--today YYYY-MM-DD]
            [--max-days 90] [--gates known-issues,optimization,...] [--out acceptance-report.json]
            [--md acceptance-report.md]
Exit code: 0 pass, 1 fail, 3 inconclusive.
"""
import argparse, datetime, json, sys
from pathlib import Path

ORDER = ["known-issues", "optimization", "security", "unit-tests", "text-quality",
         "runtime-compat", "llm-review", "test-integrity"]
BLOCKING = {"critical", "high", "medium"}
STRONG_EVIDENCE = {"failing_test", "reproduction", "tool"}
RANK = {"pass": 0, "inconclusive": 1, "fail": 2}
KI_REQUIRED = ["id", "gate", "rule", "file", "reason", "owner", "approved_by", "approved_on", "expires"]


def parse_date(s):
    return datetime.date.fromisoformat(str(s)[:10])


def load_known_issues(path, today, max_days):
    """Return (valid, expired, invalid) lists. Each invalid entry carries a 'problem'."""
    valid, expired, invalid = [], [], []
    if not path:
        return valid, expired, invalid, None
    p = Path(path)
    if not p.exists():
        return valid, expired, invalid, f"known-issues file {path} not found"
    data = json.loads(p.read_text())
    entries = data.get("issues", data) if isinstance(data, dict) else data
    seen = set()
    for e in entries:
        missing = [k for k in KI_REQUIRED if not str(e.get(k, "")).strip()]
        problem = None
        if missing:
            problem = "missing " + ", ".join(missing)
        elif e["id"] in seen:
            problem = "duplicate id"
        elif any(ch in str(e[k]) for k in ("rule", "file", "gate") for ch in "*?[]") or \
                str(e["file"]).startswith("/") or ".." in str(e["file"]):
            problem = "rule/file/gate must be one exact value (no wildcard, absolute path or ..)"
        else:
            try:
                exp, appr = parse_date(e["expires"]), parse_date(e["approved_on"])
                if appr > today:
                    problem = "approved in the future"
                elif exp <= appr:
                    problem = "expires before it was approved"
                elif (exp - appr).days > max_days:
                    problem = f"excuse runs {(exp - appr).days} days, policy allows {max_days}"
            except ValueError:
                problem = "dates must be YYYY-MM-DD"
        seen.add(e.get("id"))
        if problem:
            invalid.append({**e, "problem": problem})
        elif parse_date(e["expires"]) < today:
            expired.append(e)
        else:
            valid.append(e)
    return valid, expired, invalid, None


def match(entries, gate, f):
    return [e for e in entries
            if e["gate"] == gate and e["rule"] == f.get("rule") and e["file"] == f.get("file")]


def judge_gate(g, valid, expired, notes):
    """Annotate findings in place, return (verdict, reasons)."""
    gate = g["gate"]
    reasons = []
    for f in g.get("findings", []):
        f.setdefault("severity", "medium")
        f.setdefault("certainty", "suspected")
        ev = f.get("evidence") or {}
        if f["certainty"] == "confirmed" and ev.get("kind") not in STRONG_EVIDENCE:
            f["certainty"] = "suspected"
            f["note"] = ("downgraded to suspected: confirmation needs a failing test, a reproduction or a tool "
                         f"finding, got evidence kind '{ev.get('kind', 'none')}'")
        f["disposition"] = "active"
        ok = match(valid, gate, f)
        old = match(expired, gate, f)
        if ok and f["severity"] == "critical":
            f["note"] = f"known issue {ok[0]['id']} cannot excuse a critical finding"
        elif ok:
            f["disposition"] = "known"
            f["known_issue"] = {k: ok[0][k] for k in ("id", "owner", "expires", "reason")}
        elif old:
            f["note"] = (f"was excused by {old[0]['id']} (owner {old[0]['owner']}) until {old[0]['expires']}; "
                         "that excuse has expired, so it counts again")
    active = [f for f in g.get("findings", []) if f["disposition"] == "active" and f["severity"] in BLOCKING]
    confirmed = [f for f in active if f["certainty"] == "confirmed"]
    suspected = [f for f in active if f["certainty"] == "suspected"]
    if confirmed:
        reasons += [f"{f.get('id', '?')}: {f.get('message', f.get('rule'))}" for f in confirmed]
        verdict = "fail"
    elif suspected or g.get("not_run") or notes:
        reasons += [f"suspected, not confirmed: {f.get('id', '?')}: {f.get('message', f.get('rule'))}"
                    for f in suspected]
        reasons += [f"not run: {n.get('check')}: {n.get('reason')}" for n in g.get("not_run", [])]
        reasons += notes
        verdict = "inconclusive"
    else:
        verdict = "pass"
    return verdict, reasons


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+", help="gate JSON files or directories holding gate-*.json")
    ap.add_argument("--known-issues")
    ap.add_argument("--today", help="date to judge expiry against (default: today, UTC)")
    ap.add_argument("--max-days", type=int, default=90, help="longest allowed excuse, approval to expiry")
    ap.add_argument("--gates", default=",".join(ORDER), help="required gates, in pipeline order")
    ap.add_argument("--out", default="acceptance-report.json")
    ap.add_argument("--md", default="acceptance-report.md")
    a = ap.parse_args()

    today = parse_date(a.today) if a.today else datetime.datetime.now(datetime.timezone.utc).date()
    files = []
    for i in a.inputs:
        p = Path(i)
        if not p.exists():
            sys.exit(f"no such file or directory: {i}")
        files += sorted(p.glob("gate-*.json")) if p.is_dir() else [p]
    gates = {}
    for f in files:
        g = json.loads(f.read_text())
        if g.get("gate") in gates:
            print(f"warning: two results for gate {g['gate']}, keeping {f}", file=sys.stderr)
        g["_file"] = str(f)
        gates[g["gate"]] = g

    valid, expired, invalid, ki_error = load_known_issues(a.known_issues, today, a.max_days)

    # known-issues gate is synthesised from the register itself
    ki_gate = gates.get("known-issues", {"gate": "known-issues", "findings": [], "not_run": []})
    ki_gate.setdefault("findings", [])
    ki_gate.setdefault("not_run", [])
    if ki_error:
        ki_gate["not_run"].append({"check": "load known issues", "reason": ki_error})
    for e in invalid:
        ki_gate["findings"].append({"id": f"KI-invalid-{e.get('id', '?')}", "rule": "invalid-known-issue",
                                    "file": a.known_issues, "severity": "high", "certainty": "confirmed",
                                    "evidence": {"kind": "tool", "ref": "report.py register validation"},
                                    "message": f"known issue {e.get('id', '?')} is invalid: {e['problem']}"})
    if not ki_gate.get("snapshot"):
        ki_gate["snapshot"] = None
    gates["known-issues"] = ki_gate

    required = [x for x in a.gates.split(",") if x]
    snaps = {g.get("snapshot") for n, g in gates.items() if g.get("snapshot") and n != "known-issues"}
    common = max(snaps, key=lambda s: sum(1 for g in gates.values() if g.get("snapshot") == s)) if snaps else None

    rows = []
    for name in required + [n for n in gates if n not in required]:
        g = gates.get(name)
        if g is None:
            rows.append({"gate": name, "verdict": "inconclusive", "reasons": ["gate did not run (no result file)"],
                         "findings": []})
            continue
        notes = []
        if name != "known-issues" and common and g.get("snapshot") and g["snapshot"] != common:
            notes.append(f"stale: ran on snapshot {g['snapshot']}, others on {common}")
        verdict, reasons = judge_gate(g, valid, expired, notes)
        rows.append({"gate": name, "verdict": verdict, "reasons": reasons, "snapshot": g.get("snapshot"),
                     "tools": g.get("tools", []), "findings": g.get("findings", []),
                     "not_run": g.get("not_run", []), "metrics": g.get("metrics", {}), "source": g.get("_file")})

    overall = max((r["verdict"] for r in rows if r["gate"] in required or r["verdict"] != "pass"),
                  key=RANK.get, default="inconclusive")
    report = {"overall": overall, "today": today.isoformat(), "snapshot": common, "gate_order": required,
              "gates": rows,
              "known_issues": {"applied": [f["known_issue"]["id"] for r in rows for f in r["findings"]
                                           if f.get("disposition") == "known"],
                               "valid": [e["id"] for e in valid],
                               "expired": [{"id": e["id"], "owner": e["owner"], "expired_on": e["expires"]}
                                           for e in expired],
                               "invalid": [{"id": e.get("id"), "problem": e["problem"]} for e in invalid]}}
    for p in (a.out, a.md):
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(report, indent=2))
    Path(a.md).write_text(render_md(report))
    print(render_md(report))
    return {"pass": 0, "fail": 1, "inconclusive": 3}[overall]


def render_md(r):
    out = [f"# Acceptance report: {r['overall'].upper()}", "",
           f"Snapshot: `{r['snapshot']}`  Judged on: {r['today']}", "",
           "| # | Gate | Verdict | Why |", "|---|---|---|---|"]
    for i, g in enumerate(r["gates"], 1):
        why = "; ".join(g["reasons"]) or "-"
        out.append(f"| {i} | {g['gate']} | {g['verdict']} | {why.replace('|', '/')} |")
    known = [(g["gate"], f) for g in r["gates"] for f in g["findings"] if f.get("disposition") == "known"]
    if known:
        out += ["", "## Known issues (excused, not counted)", ""]
        for gate, f in known:
            k = f["known_issue"]
            out.append(f"- {gate}: {f.get('id')} {f.get('rule')} in {f.get('file')}: excused by {k['id']}, "
                       f"owner {k['owner']}, until {k['expires']}")
    ki = r["known_issues"]
    if ki["expired"] or ki["invalid"]:
        out += ["", "## Register problems", ""]
        out += [f"- {e['id']} expired on {e['expired_on']} (owner {e['owner']}): no longer excuses anything"
                for e in ki["expired"]]
        out += [f"- {e['id']} invalid: {e['problem']}" for e in ki["invalid"]]
    notes = [(g["gate"], f) for g in r["gates"] for f in g["findings"] if f.get("note")]
    if notes:
        out += ["", "## Notes", ""] + [f"- {gate}: {f.get('id')}: {f['note']}" for gate, f in notes]
    out += ["", "Rule: any fail -> fail; else any inconclusive -> inconclusive; else pass.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    sys.exit(main())
