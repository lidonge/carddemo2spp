"""Compare generated S++ jobs against the compiled CardDemo COBOL programs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from account_extract import FIXED_LENGTHS, count_variable_records
from candidate import Scenarios, candidate
from card_update import UPDATE_CARD_LAYOUT
from cases import SEEDS, cases
from indexed_listing import LISTINGS
from oracle import ACCOUNT, CATEGORY, CUSTOMER, IMPORT_OUTPUTS, MIGRATION_RECORD_SIZE, QUEUE_RECORD_SIZE, REJECT, REPORT_SIZE, SCRATCH, STATEMENT_OUTPUTS, STATEMENT_REPLY_SIZE, TRAN, XREF, fields, oracle, unpack

from report_submission import RECORD_SIZE as REPORT_JOB_SIZE
from sign_on import USER_SECURITY
from user_browse import PUBLIC_ROW

FIXED_JOB_OUTPUTS = FIXED_LENGTHS | STATEMENT_OUTPUTS | IMPORT_OUTPUTS | {"JOBS": REPORT_JOB_SIZE, "REPLIES": STATEMENT_REPLY_SIZE, "EXPFILE": MIGRATION_RECORD_SIZE,
    "userDirectory": sum(size for _, _, size in fields(PUBLIC_ROW)),
    "OUTFIL1": 100, "OUTFIL2": 206, "PASFILOP": 100, "PADFILOP": 200, "database": 201,
    "inquiryReply": QUEUE_RECORD_SIZE, "inquiryError": QUEUE_RECORD_SIZE, "systemDateReply": QUEUE_RECORD_SIZE,
}
LAYOUTS = dict(cards=LISTINGS["CBACT02C"].layout, accounts=ACCOUNT, categories=CATEGORY, transactions=TRAN, rejects=REJECT, customers=CUSTOMER, xrefs=XREF, users=USER_SECURITY)
KEY_FIELDS = {
    "cards": ("card",), "accounts": ("id",), "categories": ("account", "type", "category"),
    "transactions": ("id",), "rejects": ("reason",), "customers": ("customer",), "xrefs": ("card",), "users": ("userId",),
}


def group_differences(field, old, new, layouts):
    if isinstance(old, bytes) or isinstance(new, bytes):
        if field not in layouts or old is None or new is None:
            return {field: dict(legacy=old.hex() if old is not None else None,
                                spp=new.hex() if new is not None else None)}
    if field not in layouts:
        return {field: dict(legacy=old, spp=new)}
    old_rows, new_rows = unpack(layouts[field], old), unpack(layouts[field], new)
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
    layouts = LAYOUTS | {"cards": UPDATE_CARD_LAYOUT} if program == "COCRDUPC" else LAYOUTS
    differences = {}
    for key in dict.fromkeys((*legacy, *spp)):
        if legacy.get(key) != spp.get(key):
            differences.update(group_differences(key, legacy.get(key), spp.get(key), layouts))
    counts = {name: len(unpack(layout, legacy[name]))
              for name, layout in layouts.items() if name in legacy}
    for name, length in FIXED_JOB_OUTPUTS.items():
        if name in legacy:
            count, remainder = divmod(len(legacy[name]), length)
            if remainder:
                raise ValueError(f"Partial {length}-byte {name} record")
            counts[name] = count
    if "report" in legacy:
        count, remainder = divmod(len(legacy["report"]), REPORT_SIZE)
        if remainder:
            raise ValueError(f"Partial {REPORT_SIZE}-byte report record")
        counts["report"] = count
    if "VBRCFILE" in legacy:
        counts["VBRCFILE"] = count_variable_records(legacy["VBRCFILE"])
    if "listing" in legacy:
        width = LISTINGS[program].width if program in LISTINGS else sum(size for _, _, size in fields(TRAN))
        counts["listing"] = sum(len(line) == width for line in legacy["listing"].split(b"\n"))
    hashed = dict.fromkeys((*counts, *(key for key in ("response", "commarea") if key in legacy)))
    report = dict(case=case_name, exit=legacy["exit"], abend=legacy["abend"], records=counts,
                  differences=differences,
                  sha256={key: sha256(legacy[key]).hexdigest() for key in hashed})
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
