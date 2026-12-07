"""Run the converted Java authorization programs as the oracle and record the outcomes.

Usage: auth_oracle.py PROGRAM REPORT.json [--case NAME ...]
The Java process is started once per run; every case is a fresh in-memory H2 hierarchy.
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

from auth_cases import cases

ROOT = Path(__file__).resolve().parent.parent
MAINS = {"COPAUA0C": ["free.carddemo.oracle.AuthRequestOracle"], "COPAUS0C": ["free.carddemo.oracle.ScreenOracle", "COPAUS0C"],
         "COPAUS1C": ["free.carddemo.oracle.ScreenOracle", "COPAUS1C"]}


def run_oracle(program, selected):
    java = Path(os.environ.get("JAVA_HOME", str(Path(os.environ.get("SPPJ", Path.home() / "sppj")) / "jdk/current"))) / "bin/java"
    work = ROOT / ".pilot-scratch/auth" / program
    classpath = (work / "classpath").read_text().strip()
    payload = "".join(json.dumps({"name": name, "case": case}) + "\n" for name, case in selected)
    done = subprocess.run([str(java), "-Duser.timezone=UTC", "-cp", classpath, *MAINS[program]], input=payload,
                          capture_output=True, text=True, cwd=ROOT)
    if done.returncode:
        raise RuntimeError(f"oracle exited {done.returncode}: {done.stderr[-2000:]}")
    results = {}
    for line in done.stdout.splitlines():
        if line.startswith("@RESULT "):
            row = json.loads(line[8:])
            results[row["name"]] = row
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=sorted(MAINS))
    parser.add_argument("report", type=Path)
    parser.add_argument("--case", action="append")
    args = parser.parse_args()
    selected = [(n, c) for n, c in cases(args.program) if not args.case or n in args.case]
    results = run_oracle(args.program, selected)
    missing = [n for n, _ in selected if n not in results]
    if missing:
        raise SystemExit(f"no result for {missing}")
    report = [dict(case=name, facts=case, oracle=results[name]) for name, case in selected]
    args.report.write_text(json.dumps(report, indent=1) + "\n")
    crashed = [r["case"] for r in report if r["oracle"].get("error")]
    print(f"{args.program}: {len(report)} oracle cases, {len(crashed)} with a Java exception")
    for name in crashed:
        print(f"  {name}: {results[name]['error']}")


if __name__ == "__main__":
    main()
