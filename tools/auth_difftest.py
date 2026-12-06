"""Differential test of the CardDemo authorization programs: Java oracle (converted COBOL) against the S++ candidate.

Usage: auth_difftest.py PROGRAM REPORT.json [--case NAME ...]
The oracle outcome comes from the committed grid runner (tools/auth_oracle.py); the candidate is the legacy boundary
scaffolding around the generated S++ scenarios. Business observables are compared; DL/I call traces and CICS event
lists of the oracle are not part of the comparison (the S++ side has no DL/I).
"""
import argparse
import json
from decimal import Decimal
from pathlib import Path

from auth_a0c import MONEY, a0c_job
from auth_cases import cases
from auth_s0c import project_oracle as s0c_project, s0c_job
from auth_s1c import project_oracle as s1c_project, s1c_job
from auth_oracle import run_oracle
from candidate import Scenarios

ROOT = Path(__file__).resolve().parents[1]
COMPARED = {"COPAUA0C": ("error", "replies", "database", "errorLog", "mqOpened", "mqClosed"),
            "COPAUS0C": ("error", "steps", "database", "fraudCalls"),
            "COPAUS1C": ("error", "steps", "database", "fraudCalls")}
JOBS = {"COPAUA0C": a0c_job, "COPAUS0C": s0c_job, "COPAUS1C": s1c_job}
PROJECT = {"COPAUS0C": s0c_project, "COPAUS1C": s1c_project}
# non-business screen header fields are masked, see evidence/auth-oracle.md
SCALED = MONEY | {"paCreditLimit"}


def normal(value, name=None):
    if isinstance(value, dict):
        return {k: normal(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [normal(v, name) for v in value]
    if name == "wsFraudAuthRecord":  # the Java oracle keeps link images in Strings, so bytes of 0x80 and above arrive as '?' (D11)
        return "".join(ch if ord(ch) < 128 else "?" for ch in value)
    if name in SCALED and value is not None:
        return str(Decimal(str(value)).quantize(Decimal("0.01")))
    return value


def differences(left, right, path=""):
    if isinstance(left, dict) and isinstance(right, dict):
        out = {}
        for key in dict.fromkeys((*left, *right)):
            out.update(differences(left.get(key), right.get(key), f"{path}.{key}" if path else key))
        return out
    if isinstance(left, list) and isinstance(right, list) and len(left) == len(right):
        out = {}
        for index, (a, b) in enumerate(zip(left, right)):
            out.update(differences(a, b, f"{path}[{index}]"))
        return out
    return {} if left == right else {path: dict(legacy=left, spp=right)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=sorted(JOBS))
    parser.add_argument("report", type=Path)
    parser.add_argument("--case", action="append")
    args = parser.parse_args()
    selected = [(n, c) for n, c in cases(args.program) if not args.case or n in args.case]
    oracle = run_oracle(args.program, selected)
    reports = []
    with Scenarios() as scenarios:
        for name, case in selected:
            keys = COMPARED[args.program]
            shown = PROJECT.get(args.program, lambda o: o)(oracle[name])
            legacy = {k: normal(shown.get(k)) for k in keys}
            try:
                spp = {k: normal(v) for k, v in JOBS[args.program](case, scenarios).items() if k in keys}
                diff = differences(legacy, spp)
            except Exception as error:  # a candidate crash is a difference, not a skipped case
                diff = {"candidate": dict(legacy=None, spp=f"{type(error).__name__}: {error}")}
            row = dict(case=name, differences=diff)
            if diff:
                row["facts"] = case
            reports.append(row)
    args.report.write_text(json.dumps(reports, indent=1) + "\n")
    bad = [r["case"] for r in reports if r["differences"]]
    print(f"{args.program}: {len(reports)} cases, {len(bad)} differ")
    for name in bad:
        first = next(iter(next(r for r in reports if r["case"] == name)["differences"].items()))
        print(f"  {name}: {first[0]} {json.dumps(first[1])[:160]}")
    return bool(bad)


if __name__ == "__main__":
    raise SystemExit(main())
