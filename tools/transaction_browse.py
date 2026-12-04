"""Legacy query adapter for transaction pagination."""
from bisect import bisect_left, bisect_right

from indexed_listing import templates
from oracle import TRAN, pack
from transaction_add import SESSION_WIDTHS, amount_display, fixed, numeric

DIRECTIONS = {"SEARCH": "Search", "NEXT": "Next", "PREVIOUS": "Previous"}


def browse_arguments(case):
    state = case["state"]
    return [case["action"], case["reference"], *case["session"], state["first"], state["last"],
            f"{state['page']:08d}", "Y" if state["has_next"] else "N", state["selected"]]


def browse_page(case, transactions):
    if case.get("missing_file"):
        return [], "Failed"
    direction = case["action"]
    state = case["state"]
    if direction == "PREVIOUS":
        anchor = fixed(state["first"], 16)
        stop = bisect_right(transactions, anchor)
        if not stop:
            return [], "Missing"
        return transactions[max(0, stop - 12):stop - 1][::-1], "Ready"
    if direction == "NEXT":
        if not state["last"].strip():
            return [], "Ready" if transactions else "Missing"
        start = bisect_left(transactions, fixed(state["last"], 16))
        if start == len(transactions):
            return [], "Missing"
        start += 1
    else:
        reference = fixed(case["reference"], 16)
        start = bisect_left(transactions, reference) if numeric(reference) else 0
        if start == len(transactions):
            return [], "Missing"
    return transactions[start:start + 11], "Ready"


def browse_row(row):
    original = fixed(row["original"], 26)
    date = f"{original[5:7]}/{original[8:10]}/{original[2:4]}"
    return row["id"] + date + fixed(row["description"], 26) + amount_display(row["amount"])


def transaction_browse_job(case, scenarios):
    saved = {row["id"]: row for row in case["transactions"]}
    keys = sorted(saved)
    page, result = browse_page(case, keys)
    state = case["state"]
    action = case["action"]
    reference = fixed(case["reference"], 16)
    facts = dict(direction=DIRECTIONS[action], startResult=result, referencePresent=bool(reference.strip()),
                 referenceNumeric=numeric(reference), priorPage=state["page"],
                 priorHasNext=state["has_next"], availableRows=len(page))
    plan = scenarios.run("browseCardTransactions", transactionBrowseFacts=facts,
                         transactionBrowsePlan={})["transactionBrowsePlan"]
    page = page[:plan["rowCount"]]
    if action == "PREVIOUS":
        page.reverse()
    first = page[0] if plan["saveFirst"] else state["first"]
    last = page[-1] if plan["saveLast"] else state["last"]
    selected = "" if action == "SEARCH" else state["selected"]
    identity = "".join(fixed(value, width) for value, width in zip(case["session"], SESSION_WIDTHS[:4], strict=True))
    commarea = (identity + fixed(first, 16) + fixed(last, 16) + f"{plan['page']:08d}"
                + ("Y" if plan["hasNext"] else "N") + fixed(selected, 16))
    message = templates()["transactionBrowseResponse"][plan["outcome"]]
    response = message.ljust(80) + "".join(browse_row(saved[key]) for key in page)
    return dict(exit=0, abend=None, response=response.encode("ascii"), commarea=commarea.encode("ascii"),
                transactions=b"".join(pack(TRAN, saved[key]) for key in keys) if not case.get("missing_file") else b"")
