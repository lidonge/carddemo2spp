"""Compare generated S++ jobs against the two compiled CardDemo COBOL programs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from candidate import Scenarios, candidate
from cases import SEEDS, cases
from oracle import ACCOUNT, CATEGORY, REJECT, SCRATCH, TRAN, oracle, unpack

LAYOUTS = dict(accounts=ACCOUNT, categories=CATEGORY, transactions=TRAN, rejects=REJECT)
KEY_FIELDS = {
    "accounts": ("id",), "categories": ("account", "type", "category"),
    "transactions": ("id",), "rejects": ("reason",),
}


def group_differences(field, old, new):
    if field not in LAYOUTS:
        return {field: dict(legacy=old, spp=new)}
    old_rows, new_rows = unpack(LAYOUTS[field], old), unpack(LAYOUTS[field], new)
    results = {}
    if len(old_rows) != len(new_rows):
        results[f"{field}.count"] = dict(legacy=len(old_rows), spp=len(new_rows))
    for index, (left, right) in enumerate(zip(old_rows, new_rows), start=1):
        key = "/".join(str(left[name]) for name in KEY_FIELDS[field])
        for name in left:
            if left[name] != right[name]:
                results[f"{field}[{index}:{key}].{name}"] = dict(legacy=left[name], spp=right[name])
    if not results and old != new:
        results[f"{field}.encoding"] = dict(legacy=old.hex(), spp=new.hex())
    return results


def compare(program, case_name, fixture, work, scenarios):
    legacy, spp = oracle(program, fixture, work), candidate(program, fixture, scenarios)
    differences = {}
    for key in legacy:
        if legacy[key] != spp[key]:
            differences.update(group_differences(key, legacy[key], spp[key]))
    counts = {name: len(unpack(layout, legacy[name]))
              for name, layout in LAYOUTS.items() if name in legacy}
    report = dict(case=case_name, exit=legacy["exit"], abend=legacy["abend"], records=counts,
                  differences=differences,
                  sha256={key: sha256(legacy[key]).hexdigest() for key in counts})
    if differences:
        report["facts"] = fixture
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=SEEDS)
    parser.add_argument("report", type=Path)
    parser.add_argument("--case", action="append", help="run just these named cases")
    args = parser.parse_args()

    with TemporaryDirectory(prefix=f"dt-{args.program}-", dir=SCRATCH) as temp, Scenarios() as scenarios:
        reports = [compare(args.program, name, case, Path(temp) / name, scenarios)
                   for name, case in cases(args.program) if not args.case or name in args.case]
    if not reports or (args.case and set(args.case) != {report["case"] for report in reports}):
        parser.error("at least one named case was not found")
    args.report.write_text(json.dumps(reports, indent=2) + "\n")
    differences = [row["case"] for row in reports if row["differences"]]
    print(f"{args.program}: {len(reports)} cases, {len(differences)} differ")
    for name in differences:
        print(f"  {name}")
    return bool(differences)


if __name__ == "__main__":
    raise SystemExit(main())
