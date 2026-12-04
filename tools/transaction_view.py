"""Legacy codec for the native APP-backed transaction view."""
from indexed_listing import templates
from oracle import TRAN, pack, unpack
from transaction_add import SESSION_WIDTHS, amount_display, fixed

DETAILS = (
    ("id", 16), ("card", 16), ("type", 2), ("category", 4), ("source", 10),
    ("description", 60), ("amount", 12), ("original", 10), ("processed", 10),
    ("merchant", 9), ("name", 30), ("city", 25), ("zip", 10),
)


def view_arguments(case):
    return [case["action"], case["reference"], *case["session"]]


def transaction_view_job(case, scenarios):
    selected = case["session"][-1]
    reference = fixed(selected if case["action"] == "SELECT" else case["reference"], 16)
    available = not case.get("missing_file")
    input_rows = unpack(TRAN, b"".join(pack(TRAN, row) for row in case["transactions"])) if available else []
    filler = {fixed(row["id"], 16): row.pop("filler") for row in input_rows}
    for row in input_rows:
        row["id"] = fixed(row["id"], 16)
    view = scenarios.run("viewCardTransaction", journal_fixture=input_rows,
                         cardJournalRow={"id": reference}, cardJournalRows=[],
                         transactionViewFacts=dict(referencePresent=bool(reference.strip()), journalAvailable=available),
                         transactionViewResult={})
    result = view["transactionViewResult"]
    details = {}
    if result["row"]:
        details = dict(result["row"], amount=amount_display(result["row"]["amount"]),
                       merchant=f"{result['row']['merchant']:09d}")
    message = templates()["transactionViewResponse"][result["outcome"]]
    response = message.ljust(80) + "".join(fixed(details.get(name, ""), width) for name, width in DETAILS)
    commarea = "".join(fixed(value, width) for value, width in zip(case["session"], SESSION_WIDTHS, strict=True))
    transactions = b"".join(pack(TRAN, dict(row, filler=filler[row["id"]])) for row in view["journalFixture"])
    return dict(exit=0, abend=None, response=response.encode("ascii"), commarea=commarea.encode("ascii"),
                transactions=transactions)
