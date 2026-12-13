#!/usr/bin/env python3
"""Turn a scanner's JSON output into a gate result for report.py (standard library only).

Supported: bandit (-f json), semgrep (--json), npm audit (--json), pip-audit (-f json).
Every finding becomes certainty "confirmed" with evidence kind "tool" ONLY for rule types whose hit
is itself the defect (a known-vulnerable dependency, a weak hash call, a hardcoded secret). Pattern
rules that depend on data flow the scanner cannot see (SQL built from strings, shell=True, url open)
come out as "suspected": they need a test or reproduction before they can fail a gate. Edit the
result by hand if you confirm one.

Usage:
  from_tool.py bandit reports/bandit.json --gate security --snapshot <id> [--out gate-security.json]
  from_tool.py semgrep semgrep.json ...   |   from_tool.py npm-audit audit.json ...
"""
import argparse, json, sys
from pathlib import Path

SEV = {"CRITICAL": "critical", "HIGH": "high", "ERROR": "high", "MEDIUM": "medium", "MODERATE": "medium",
       "WARNING": "medium", "LOW": "low", "INFO": "info"}
# bandit ids where the match itself is the problem (no data flow needed)
BANDIT_DIRECT = {"B105", "B106", "B107", "B303", "B304", "B305", "B324", "B501", "B502", "B503", "B504",
                 "B505", "B506", "B201", "B104"}
DATAFLOW_WORDS = ("sql", "inject", "taint", "ssrf", "xss", "path-traversal", "shell", "subprocess", "exec")


def bandit(data):
    for r in data.get("results", []):
        direct = r["test_id"] in BANDIT_DIRECT
        yield {"id": f"{r['test_id']}@{r['filename']}:{r['line_number']}", "rule": r["test_id"],
               "file": r["filename"], "line": r["line_number"], "severity": SEV.get(r["issue_severity"], "medium"),
               "certainty": "confirmed" if direct else "suspected",
               "evidence": {"kind": "tool" if direct else "reasoning",
                            "ref": f"bandit {r['test_id']} ({r.get('test_name', '')}), "
                                   f"confidence {r.get('issue_confidence')}"},
               "message": r["issue_text"]}


def semgrep(data):
    for r in data.get("results", []):
        rule = r["check_id"]
        flow = any(w in rule.lower() for w in DATAFLOW_WORDS)
        sev = SEV.get(r.get("extra", {}).get("severity", "WARNING").upper(), "medium")
        yield {"id": f"{rule.split('.')[-1]}@{r['path']}:{r['start']['line']}", "rule": rule, "file": r["path"],
               "line": r["start"]["line"], "severity": sev,
               "certainty": "suspected" if flow else "confirmed",
               "evidence": {"kind": "reasoning" if flow else "tool", "ref": f"semgrep {rule}"},
               "message": r.get("extra", {}).get("message", "")[:300]}


def npm_audit(data):
    for name, v in (data.get("vulnerabilities") or {}).items():
        yield {"id": f"npm:{name}", "rule": f"vulnerable-dependency:{name}", "file": "package-lock.json",
               "severity": SEV.get(str(v.get("severity", "moderate")).upper(), "medium"), "certainty": "confirmed",
               "evidence": {"kind": "tool", "ref": f"npm audit: {name} {v.get('range', '')}"},
               "message": f"{name} {v.get('range', '')} has a published advisory"}


def pip_audit(data):
    deps = data.get("dependencies", data) if isinstance(data, dict) else data
    for d in deps:
        for v in d.get("vulns", []):
            yield {"id": f"pip:{d['name']}:{v['id']}", "rule": f"vulnerable-dependency:{d['name']}",
                   "file": "requirements", "severity": "high", "certainty": "confirmed",
                   "evidence": {"kind": "tool", "ref": f"pip-audit {v['id']}"},
                   "message": f"{d['name']} {d.get('version')} affected by {v['id']}"}


PARSERS = {"bandit": bandit, "semgrep": semgrep, "npm-audit": npm_audit, "pip-audit": pip_audit}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tool", choices=PARSERS)
    ap.add_argument("file")
    ap.add_argument("--gate", default="security")
    ap.add_argument("--snapshot")
    ap.add_argument("--cmd", help="the command that produced the file, for the record")
    ap.add_argument("--out", help="write here; merges into an existing gate file of the same gate")
    a = ap.parse_args()
    data = json.loads(Path(a.file).read_text())
    findings = list(PARSERS[a.tool](data))
    out = Path(a.out or f"gate-{a.gate}.json")
    g = json.loads(out.read_text()) if out.exists() else {"gate": a.gate, "tools": [], "findings": [], "not_run": []}
    g["snapshot"] = a.snapshot or g.get("snapshot")
    g["tools"].append({"cmd": a.cmd or f"{a.tool} (output read from {a.file})", "source": a.file})
    g["findings"] += findings
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(g, indent=2))
    for f in findings:
        print(f"{f['severity']:<8} {f['certainty']:<9} {f['rule']:<14} {f['file']}:{f.get('line', '')}")
    print(f"wrote {out} ({len(findings)} findings)")


if __name__ == "__main__":
    sys.exit(main())
