"""Card-list migration boundary for fixed-width filters, index reads and responses."""
from bisect import bisect_left

from indexed_listing import LISTINGS, templates
from oracle import pack
from transaction_add import fixed, numeric

CARD_LAYOUT = LISTINGS["CBACT02C"].layout
CURSOR_FIELDS = (("firstCard", 16), ("firstAccount", 11), ("lastCard", 16), ("lastAccount", 11))
ACTIONS = {"Refresh": "R", "Next": "N", "Previous": "P"}


def arguments(case):
    cursor = case["cursor"]
    return [ACTIONS[case["action"]], *case["session"],
            *(cursor[name] for name, _ in CURSOR_FIELDS), str(cursor["page"]),
            "Y" if cursor["hasNext"] else "N"]


def filters(case):
    return fixed(case["account"], 11), fixed(case["card"], 16)


def filter_kind(value):
    if value in ("0" * len(value), "\0" * len(value)) or not value.strip():
        return "Absent"
    return "Valid" if numeric(value) else "Invalid"


def index_rows(rows, anchor, descending):
    keys = [row["card"] for row in rows]
    start = bisect_left(keys, anchor)
    if descending:
        if start == len(rows):
            return []
        return rows[:start][::-1]
    return rows[start:]


def card_list_job(case, scenarios):
    account, card = filters(case)
    request = dict(action=case["action"], accountFilter=filter_kind(account), cardFilter=filter_kind(card),
                   account=account, card=card)
    state = scenarios.run("planCardList", cardListRequest=request,
                          cardListCursor=case["cursor"], cardListResponse={})
    cursor, result = state["cardListCursor"], state["cardListResponse"]
    records = [] if case["missing_file"] else sorted(case["cards"], key=lambda row: row["card"])
    page = []
    if result["browse"]:
        records_to_read = index_rows(records, result["anchor"], result["descending"])
        stream = [dict(card=row["card"], account=f"{row['account']:011}", status=fixed(row["active"], 1))
                  for row in records_to_read]
        state = scenarios.run("completeCardList", cardListRequest=request, cardListCursor=cursor,
                              cardListResponse=result, cardListRows=stream,
                              cardListReadResult={"status": "Failed" if case["missing_file"] else "End"})
        cursor, result = state["cardListCursor"], state["cardListResponse"]
        page = sorted((row for row in state["cardListRows"] if row["position"]), key=lambda row: row["position"])
    message = templates()["cardListResponse"][result["outcome"]]
    response = fixed(message, 75) + "".join(row["account"] + row["card"] + row["status"] for row in page)
    user, customer = case["session"]
    commarea = fixed(user, 8) + fixed(customer, 9) + result["account"] + result["card"]
    commarea += "".join(fixed(cursor[name], width) for name, width in CURSOR_FIELDS)
    commarea += str(cursor["page"]) + ("Y" if cursor["hasNext"] else "\0")
    return dict(exit=0, abend=None, response=response.encode("ascii"), commarea=commarea.encode("ascii"),
                cards=b"".join(pack(CARD_LAYOUT, row) for row in records))
