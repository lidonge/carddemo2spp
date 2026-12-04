"""APP adapter for the indexed branch export job."""
from indexed_listing import render
from migration_layout import export_record
from oracle import CLOCK, MIGRATION_INPUTS

FILES = dict(CUSTFILE="CUSTOMER-INPUT", ACCTFILE="ACCOUNT-INPUT", XREFFILE="XREF-INPUT",
             TRANSACT="TRANSACTION-INPUT", CARDFILE="CARD-INPUT")
LABELS = {
    "Customer": ("customer", "Customers", "Customers"),
    "Account": ("account", "Accounts", "Accounts"),
    "CrossReference": ("cross-reference", "Cross-references", "XRefs"),
    "Transaction": ("transaction", "Transactions", "Transactions"),
    "Card": ("card", "Cards", "Cards"),
}


def export_job(case, scenarios):
    transcript = bytearray(render("exportStart"))
    missing = case.get("missing_dd")
    if missing:
        error = render("exportOpenFailure", file=FILES[missing], status="35")
        transcript.extend(error + render("exportAbend"))
        return dict(exit=99, abend=error.decode("ascii").rstrip(), EXPFILE=b"", transcript=bytes(transcript))

    date, clock = CLOCK.split()
    date, time = date.replace("/", "-"), clock[:8]
    transcript.extend(render("exportDate", date=date) + render("exportTime", time=time))
    timestamp = f"{date} {time}.00".encode("ascii")
    state = dict(dataset="Customer", sequence=0, datasetCount=0)
    output = bytearray()
    counts = {}

    def process(status):
        nonlocal state
        result = scenarios.run("processExportRow", exportFacts={"status": status}, exportState=state, exportPlan={})
        state = result["exportState"]
        return result["exportPlan"]

    while state["dataset"] != "Done":
        dataset = state["dataset"]
        _, _, _, name, key = MIGRATION_INPUTS[dataset]
        label, processing, summary = LABELS[dataset]
        transcript.extend(render("exportRead", name=label))
        for row in sorted(case[name], key=lambda row: row[key]):
            if process("Row")["outcome"] != "Emit":
                raise RuntimeError("Export scenario did not emit an input record")
            output.extend(export_record(dataset, row, state["sequence"], timestamp))
        counts[summary] = process("End")["closedCount"]
        transcript.extend(render("exportReadCount", name=processing, count=counts[summary]))
    transcript.extend(render("exportComplete"))
    for label, count in counts.items():
        transcript.extend(render("exportSummary", name=label, count=count))
    transcript.extend(render("exportTotal", count=state["sequence"]))
    return dict(exit=0, abend=None, EXPFILE=bytes(output), transcript=bytes(transcript))
