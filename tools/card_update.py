"""Fixed-width migration I/O for the card update service."""

import re

from card_list import CARD_LAYOUT, filter_kind, filters
from indexed_listing import templates
from oracle import pack
from transaction_add import fixed, numeric

UPDATE_CARD_LAYOUT = CARD_LAYOUT.replace("cvv:n3", "cvv:3")

ACTIONS = dict(Search="L", Select="S", Review="R", Cancel="X", Confirm="C")
PHASES = dict(Unloaded=" ", Details="S", Invalid="E", AwaitingConfirmation="N",
              LockFailed="L", WriteFailed="F", Completed="C")


def request(case):
    account, card = filters(case)
    edit = case["proposal"]
    return (account, card, fixed(edit["name"], 50), fixed(edit["active"], 1),
            fixed(edit["day"], 2), fixed(edit["month"], 2), fixed(edit["year"], 4))


def arguments(case):
    return [ACTIONS[case["action"]], PHASES[case["state"]], "Y" if case["fail_write"] else "N",
            *case["session"]]


def expiry_key(expiry):
    value = fixed(expiry, 10)
    return value[:4] + value[5:7] + value[8:10]


def verification_bytes(value):
    return f"{value:03d}" if isinstance(value, int) else fixed(value, 3)


def table_row(row):
    return dict(card=row["card"], account=row["account"], name=fixed(row["name"], 50),
                foldedName=fixed(row["name"], 50).upper(), cvv=verification_bytes(row.get("cvv", 0)),
                expires=fixed(row["expires"], 10), expiryKey=expiry_key(row["expires"]),
                active=fixed(row["active"], 1))


def oracle_request(case):
    before = table_row(case["before"])
    image = image_bytes(f'{before["account"]:011d}', before["card"], before)
    return ("".join(request(case)) + image).encode("ascii")


def image_bytes(account, card, row):
    return account + card + row["cvv"] + row["foldedName"] + row["expiryKey"] + row["active"]


def unmask(text):
    return "\0" * len(text) if text == fixed("*", len(text)) or not text.strip() else text


def card_update_job(case, scenarios):
    account, card, name, active, day, month, year = request(case)
    direct = case["action"] == "Search"
    if direct:
        account, card = unmask(account), unmask(card)
    before = table_row(case["before"])
    name, active, month, year = map(unmask, (name, active, month, year))
    proposed = dict(card=card, submittedAccount=int(account) if numeric(account) else 0,
                    holder=name, canonicalHolder=name.upper(), status=active,
                    expiration=f"{year}-{month}-{day}", expirationComponents=year + month + day)
    facts = dict(action=case["action"], state=case["state"], account=account, card=card,
                 beforeAccount=f'{before["account"]:011d}', accountFilter=filter_kind(account),
                 cardFilter=filter_kind(card), masterAvailable=not case["missing_file"],
                 nameSupplied=name not in ("\0" * 50, "0" * 50),
                 nameAlphabetic=bool(re.fullmatch("[A-Za-z ]+", name)),
                 month=int(month) if numeric(month) else -1, year=int(year) if numeric(year) else -1,
                 beforeReviewExpiry=before["expiryKey"].upper(), proposalReviewExpiry=proposed["expirationComponents"].upper(),
                 beforeReviewStatus=before["active"].upper(), proposalReviewStatus=active.upper())
    original = {} if case["missing_file"] else {row["card"]: row for row in case["cards"]}
    result = scenarios.run("updateCard", cardUpdateFacts=facts, cardMasterRow={}, cardMasterRows=[],
                           cardUpdateImages=dict(beforeCard=before, proposedCard=proposed), cardUpdateResult={},
                           card_master_fixture=dict(rows=[table_row(row) for row in original.values()],
                                                    failWrite=case["fail_write"]))
    plan = result["cardUpdateResult"]
    phase, outcome = plan["state"], plan["outcome"]
    response = fixed(templates()["cardUpdateResponse"][outcome], 75)
    user, customer = case["session"]
    keys = plan["account"] + plan["card"]
    commarea = fixed(user, 8) + fixed(customer, 9) + keys + PHASES[phase]
    if phase == "Details":
        if outcome in ("Loaded", "Missing", "ReadError", "Stale"):
            current = result["cardMasterRow"] if outcome == "Stale" else next(iter(result["cardMasterRows"]), None)
            current = current or dict(cvv=" " * 3, foldedName=" " * 50, expiryKey=" " * 8, active=" ")
        else:
            current = result["cardUpdateImages"]["beforeCard"]
        expiry = current["expiryKey"]
        response += current["foldedName"] + expiry[6:8] + expiry[4:6] + expiry[:4] + current["active"]
        commarea += image_bytes(plan["account"], plan["card"], current)
    elif phase != "Unloaded":
        images = result["cardUpdateImages"]
        retained = images["beforeCard"]
        draft = images["proposedCard"]
        expiry = draft["expirationComponents"]
        response += draft["holder"] + retained["expiryKey"][6:8] + expiry[4:6] + expiry[:4] + draft["status"]
        commarea += image_bytes(plan["account"], plan["card"], retained)
        commarea += draft["holder"] + expiry + draft["status"]
    rewritten = phase == "Completed" and plan["persist"]
    records = []
    for row in result["cardMasterFixture"]:
        persisted = {key: row[key] for key in ("card", "account", "cvv", "name", "expires", "active")}
        persisted["filler"] = "" if rewritten and row["card"] == card else original[row["card"]].get("filler", "")
        records.append(pack(UPDATE_CARD_LAYOUT, persisted))
    return dict(exit=0, abend=None, response=response.encode("ascii"), commarea=commarea.encode("ascii"),
                cards=b"".join(records))
