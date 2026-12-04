"""Legacy card-detail fields and H2 fixture conversion."""
from card_list import CARD_LAYOUT, filter_kind, filters
from indexed_listing import templates
from oracle import pack
from transaction_add import fixed


def arguments(case):
    return ["S" if case["selected"] else "D", *case["session"], *case["selected_keys"]]


def card_view_job(case, scenarios):
    account, card = filters(case)
    if case["selected"]:
        account, card = case["selected_keys"]
    else:
        account = " " * 11 if account == fixed("*", 11) else account
        card = " " * 16 if card == fixed("*", 16) else card
    request = dict(input="Selected" if case["selected"] else "Direct", account=account, card=card,
                   accountFilter=filter_kind(account), cardFilter=filter_kind(card),
                   masterAvailable=not case["missing_file"])
    rows = {} if case["missing_file"] else {row["card"]: row for row in case["cards"]}
    projection = ("card", "account", "name", "expires", "active")
    result = scenarios.run("viewCardDetail", cardDetailRequest=request, cardDetailResult={},
                           cardMasterRow={}, cardMasterRows=[],
                           card_master_fixture=[{field: row[field] for field in projection} for row in rows.values()])
    detail = result["cardDetailResult"]
    response = fixed(templates()["cardDetailResponse"][detail["outcome"]], 75)
    if detail["outcome"] == "Found":
        expiry = fixed(detail["expiry"], 10)
        response += fixed(detail["holder"], 50) + expiry[5:7] + expiry[:4] + fixed(detail["status"], 1)
    user, customer = case["session"]
    commarea = fixed(user, 8) + fixed(customer, 9) + detail["account"] + detail["card"]
    cards = b"".join(pack(CARD_LAYOUT, dict(rows[row["card"]], **{field: row[field] for field in projection}))
                     for row in result["cardMasterFixture"])
    return dict(exit=0, abend=None, response=response.encode("ascii"), commarea=commarea.encode("ascii"), cards=cards)
