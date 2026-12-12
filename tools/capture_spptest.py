"""Replay CardDemo fixtures on S++ and verify the archived oracle fingerprints."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from auth_cases import cases as auth_cases
from auth_difftest import JOBS as AUTH_JOBS
from candidate import Scenarios, candidate
from cases import SEEDS, cases
from difftest_db2 import batch_cases, browse_cases, fraud_cases, maintenance_cases
from authorization_fraud import candidate_fraud
from oracle import ROOT
from transaction_type_batch import candidate_batch
from transaction_type_browse import candidate_browse
from transaction_type_maintenance import candidate_maintenance

DB2 = {"COPAUS2C": (fraud_cases, candidate_fraud),
       "COTRTLIC": (browse_cases, candidate_browse),
       "COTRTUPC": (maintenance_cases, candidate_maintenance),
       "COBTUPDT": (batch_cases, candidate_batch)}
# The Db2 report fingerprint normalizes the injected database clock.
DATABASE_DATE = 20261205


class RecordedScenarios(Scenarios):
    def run(self, scenario, **arguments):
        inputs = deepcopy(arguments)
        result = super().run(scenario, **arguments)
        self.calls.append({"scenario": scenario, "inputs": inputs, "result": deepcopy(result)})
        return result


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def verify_batch(program, fixture, expected, scenarios):
    result = candidate(program, fixture, scenarios)
    for key in ("exit", "abend"):
        if result[key] != expected[key]:
            raise ValueError(f"{key}: expected {expected[key]!r}, got {result[key]!r}")
    for field, digest in expected["sha256"].items():
        actual = sha256(result[field]).hexdigest()
        if actual != digest:
            raise ValueError(f"{field}: expected {digest}, got {actual}")


def verify_batch_db2(fixture, records, archived, scenarios):
    """COBTUPDT: one archived step per case; the oracle hash covers exit, display and the final table."""
    result = candidate_batch(scenarios, fixture, records)
    if not records:  # nothing reached the candidate service; the seeded table is unchanged
        result["database"] = fixture
    if len(archived) != 1 or archived[0]["differences"] or fingerprint(result) != archived[0]["sha256"]:
        raise ValueError(f"{archived[0][step]}: recorded Db2 result differs")


def verify_db2(program, fixture, steps, archived, scenarios):
    if program == "COBTUPDT":
        return verify_batch_db2(fixture, steps, archived, scenarios)
    _, migrate = DB2[program]
    state, rows = None, fixture
    if len(steps) != len(archived):
        raise ValueError("Db2 step count changed")
    for index, (step, expected) in enumerate(zip(steps, archived)):
        if program == "COPAUS2C":
            result, rows = migrate(scenarios, step, fixture, index == 0, DATABASE_DATE)
            result["database"] = [
                row | {"reportDate": "database-current-date" if row["reportDate"] == DATABASE_DATE else row["reportDate"]}
                for row in rows
            ]
        else:
            result, state, rows = migrate(scenarios, step, state, rows, seed=index == 0)
            result["database"] = rows
        actual = fingerprint(result)
        if expected["differences"] or actual != expected["sha256"]:
            raise ValueError(f"{expected['step']}: recorded Db2 result differs ({actual})")


def capture_auth(program):
    """Authorization programs: the archived difftest has no differences, so the S++ calls of the legacy-boundary job are the suite."""
    report = json.loads((ROOT / "evidence" / f"{program}-difftest.json").read_text())
    fixtures = auth_cases(program)
    if [row["case"] for row in report] != [name for name, _ in fixtures]:
        raise ValueError(f"{program}: case inventory differs from archived report")
    if any(row["differences"] for row in report):
        raise ValueError(f"{program}: unresolved difftest differences")
    captured = []
    with RecordedScenarios() as scenarios:
        for name, case in fixtures:
            scenarios.calls = []
            AUTH_JOBS[program](case, scenarios)
            captured.append({"case": name, "calls": scenarios.calls})
    return captured


def capture(program):
    if program in AUTH_JOBS:
        return capture_auth(program)
    report = json.loads((ROOT / "evidence" / f"{program}-difftest.json").read_text())
    archived = {row["case"]: row for row in report}
    fixtures = DB2[program][0]() if program in DB2 else cases(program)
    if not isinstance(fixtures, (list, tuple)):
        fixtures = list(fixtures)
    if len(archived) != len(report) or list(archived) != [row[0] for row in fixtures]:
        raise ValueError(f"{program}: case inventory differs from archived report")
    captured = []
    with RecordedScenarios() as scenarios:
        for name, fixture, *steps in fixtures:
            expected = archived[name]
            scenarios.calls = []
            try:
                if steps:
                    verify_db2(program, fixture, steps[0], expected["steps"], scenarios)
                else:
                    if expected["differences"]:
                        raise ValueError("unresolved difftest differences")
                    verify_batch(program, fixture, expected, scenarios)
            except (KeyError, ValueError) as error:
                raise ValueError(f"{program}/{name}: {error}") from error
            captured.append({"case": name, "calls": scenarios.calls})
    return captured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("programs", nargs="*", metavar="PROGRAM")
    args = parser.parse_args()
    unknown = set(args.programs) - (SEEDS.keys() | DB2.keys() | AUTH_JOBS.keys())
    if unknown:
        parser.error("unknown programs: " + ", ".join(sorted(unknown)))
    args.output.mkdir(parents=True, exist_ok=True)
    for program in args.programs or sorted(SEEDS.keys() | DB2.keys() | AUTH_JOBS.keys()):
        result = capture(program)
        (args.output / f"{program}.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
        print(f"{program}: {len(result)} cases, {sum(len(row['calls']) for row in result)} calls", flush=True)


if __name__ == "__main__":
    main()
