"""Render the CBTRN01C verification transcript through the APP locale."""

from itertools import chain

from indexed_listing import render, render_open_error
from oracle import TRAN, VERIFY_INPUT_NAMES, pack


def verify_daily(case, scenarios):
    program = "CBTRN01C"
    output = bytearray(render("jobStarted", program=program))
    if missing := case.get("missing_dd"):
        output.extend(render_open_error(VERIFY_INPUT_NAMES[missing]))
        return dict(exit=99, abend="InputOpen", listing=bytes(output))
    xrefs = {row["card"].ljust(16): row for row in case["xrefs"]}
    accounts = {row["id"] for row in case["accounts"]}
    daily = case["transactions"]
    retained = daily[-1] if daily else {}
    for row, at_eof in chain(((item, False) for item in daily), [(retained, True)]):
        card = row.get("card", "").ljust(16)
        xref = xrefs.get(card)
        facts = dict(atEof=at_eof, crossReferenceFound=xref is not None,
                     accountFound=xref is not None and xref["account"] in accounts)
        plan = scenarios.run("verifyDailyTransaction", transactionCheckFacts=facts,
                             transactionCheckPlan={})["transactionCheckPlan"]
        if plan["emitRecord"]:
            output.extend(pack(TRAN, row) + b"\n")
        outcome = plan["outcome"]
        if outcome == "MissingCrossReference":
            output.extend(render("missingCrossReference"))
            output.extend(render("skippedDailyTransaction", card=card, transaction=row.get("id", "")))
            continue
        output.extend(render("verifiedCrossReference"))
        output.extend(render("verifiedCardNumber", card=xref["card"]))
        output.extend(render("verifiedAccountId", account=xref["account"]))
        output.extend(render("verifiedCustomerId", customer=xref["customer"]))
        if outcome == "MissingAccount":
            output.extend(render("missingAccount"))
            output.extend(render("accountLookupFailed", account=xref["account"]))
        else:
            output.extend(render("verifiedAccount"))
    output.extend(render("jobEnded", program=program))
    return dict(exit=0, abend=None, listing=bytes(output))
