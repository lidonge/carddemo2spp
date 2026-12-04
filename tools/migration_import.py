"""APP adapter for splitting the indexed branch export into fixed files."""
from datetime import datetime

from indexed_listing import render
from migration_layout import WIRE_TYPES, import_input, import_record
from oracle import CLOCK, IMPORT_OUTPUTS

DESTINATIONS = dict(Customer="CUSTOUT", Account="ACCTOUT", CrossReference="XREFOUT",
                    Transaction="TRNXOUT", Card="CARDOUT", Error="ERROUT")
LABELS = dict(Customer="Customers", Account="Accounts", CrossReference="XRefs",
              Transaction="Transactions", Card="Cards")
DATASETS = {wire: dataset for dataset, wire in WIRE_TYPES.items()}


def import_job(case, scenarios):
    transcript = bytearray(render("importStart"))
    outputs = {dd: bytearray() for dd in IMPORT_OUTPUTS}

    def result(abend=None):
        return dict(exit=99 if abend else 0, abend=abend, transcript=bytes(transcript),
                    **{dd: bytes(rows) for dd, rows in outputs.items()})

    if case.get("missing_input"):
        error = render("exportOpenFailure", file="EXPORT-INPUT", status="35")
        transcript.extend(error + render("importAbend"))
        return result(error.decode("ascii").rstrip())

    frozen = datetime.strptime(CLOCK, "%Y/%m/%d %H:%M:%S.%f")
    transcript.extend(render("importDate", date=frozen.strftime("%Y-%m-%d")))
    transcript.extend(render("importTime", time=frozen.strftime("%H:%M:%S")))
    timestamp = frozen.strftime("%Y%m%d%H%M%S") + "00+0000"
    state = dict(total=0, unknownCount=0)
    counts = dict.fromkeys(LABELS, 0)
    for record in sorted(import_input(case), key=lambda record: record[27:31]):
        wire = chr(record[0])
        sequence = int.from_bytes(record[27:31], "big")
        facts = dict(kind=DATASETS.get(wire, "Error"), sequence=sequence)
        reply = scenarios.run("processImportRow", importFacts=facts, importState=state, importPlan={})
        plan, state = reply["importPlan"], reply["importState"]
        destination = plan["destination"]
        dd = DESTINATIONS[destination]
        if destination == "Error":
            content = render("importUnknownRecord", timestamp=timestamp, kind=wire, sequence=plan["errorSequence"])
            outputs[dd].extend(content.removesuffix(b"\n").ljust(IMPORT_OUTPUTS[dd]))
        else:
            outputs[dd].extend(import_record(destination, record))
            counts[destination] += 1

    transcript.extend(render("importValidation") + render("importValidationResult") + render("importComplete"))
    transcript.extend(render("importTotal", count=state["total"]))
    for destination, label in LABELS.items():
        transcript.extend(render("importSummary", name=label, count=counts[destination]))
    transcript.extend(render("importErrors", count=state["unknownCount"]))
    transcript.extend(render("importUnknown", count=state["unknownCount"]))
    return result()
