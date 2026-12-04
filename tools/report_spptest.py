"""Join Basic Surefire reports to the CardDemo source-case inventory."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def test_names(path):
    return [json.loads(match[1]) for match in re.finditer(r'^test ("(?:[^"\\]|\\.)*") scenario ', path.read_text(), re.M)]


def native_result(path, report_dirs, names):
    relative = f"src/test/spp/carddemo/{path.name}"
    digest = sha256(relative.encode()).hexdigest()[:24]
    report_name = f"TEST-com.servpp.spptest.generated.SppTest_{digest}Test.xml"
    reports = [directory / report_name for directory in reversed(report_dirs)]
    report = next((candidate for candidate in reports if candidate.is_file()), None)
    if report is None:
        raise ValueError(f"Missing Basic test report for {path.name}")
    cases = ET.parse(report).getroot().findall("testcase")
    if len(names) != len(cases):
        raise ValueError(f"Native suite test count differs for {path.name}")
    result = {}
    for case in cases:
        method = re.fullmatch(r"test(\d+)_0", case.get("name", ""))
        if not method:
            raise ValueError(f"Unexpected generated test method {case.get('name')} in {report.name}")
        label = names[int(method[1]) - 1]
        failure = case.find("failure")
        error = case.find("error")
        if failure is not None or error is not None:
            status = "failed"
        elif case.find("skipped") is not None:
            status = "skipped"
        else:
            status = "passed"
        if label in result:
            raise ValueError(f"Duplicate Basic test result for {label} in {path.name}")
        result[label] = status
    if set(result) != set(names):
        raise ValueError(f"Native suite identity differs for {path.name}")
    return result


def summarize(inventory, suites, report_dirs):
    summary = {}
    for program, cases in inventory.items():
        actual, digests = {}, {}
        for path in sorted(suites.glob(f"{program}-*.spptest")):
            names = test_names(path)
            result = native_result(path, report_dirs, names)
            if actual.keys() & result.keys():
                raise ValueError(f"{program}: duplicate native tests between suite files")
            actual.update(result)
            digests[path.name] = sha256(path.read_bytes()).hexdigest()
        expected = [label for entry in cases.values() for label in entry["tests"]]
        if len(actual) != len(expected) or actual.keys() != set(expected):
            raise ValueError(f"{program}: exported suite names differ from the case inventory")
        case_counts = Counter()
        for entry in cases.values():
            entry["tests"] = {label: actual[label] for label in entry["tests"]}
            states = set(entry["tests"].values())
            if not states:
                status = "unexpressed"
            elif "failed" in states:
                status = "failed"
            elif "skipped" in states:
                status = "skipped"
            elif entry["omitted"]:
                status = "partial"
            else:
                status = "passed"
            entry["status"] = status
            case_counts[status] += 1
        summary[program] = {"difftestCases": len(cases), "caseStatus": dict(case_counts),
                            "nativeTests": dict(Counter(actual.values())), "suiteSha256": digests}
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("suites", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("reports", nargs="+", type=Path)
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text())
    summary = summarize(inventory, args.suites, args.reports)
    args.output.write_text(json.dumps({"programs": summary, "cases": inventory}, indent=2) + "\n")
    print("| Program | Difftest cases | Native pass | Native fail | Native skip | Partial cases | Unexpressed cases |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for program, row in summary.items():
        counts = row["nativeTests"]
        cases = row["caseStatus"]
        print(f"| {program} | {row['difftestCases']} | {counts.get('passed', 0)} | "
              f"{counts.get('failed', 0)} | {counts.get('skipped', 0)} | "
              f"{cases.get('partial', 0)} | {cases.get('unexpressed', 0)} |")
    return any(row["nativeTests"].get("failed", 0) or row["nativeTests"].get("skipped", 0) for row in summary.values())


if __name__ == "__main__":
    raise SystemExit(main())
