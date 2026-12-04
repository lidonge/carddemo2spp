"""Render COACCT01's fixed-width queue records from the generated inquiry."""
from account_update import DB_FIELDS, database_row
from indexed_listing import templates
from oracle import ACCOUNT, pack
from transaction_add import fixed

QUEUE_RECORD_SIZE = 1000
ACCOUNT_KEY_SIZE = 11
REQUEST_FUNCTION = "INQA"
DISPLAY_ZERO_ACCOUNT = "0" * ACCOUNT_KEY_SIZE
ACCOUNT_AMOUNTS = ("balance", "creditLimit", "cashLimit", "credit", "debit")
ACCOUNT_FIELDS = {column: field for field, column in DB_FIELDS["accounts"].items()}


def request_fields(case):
    return fixed(case["function"], 4), fixed(case["account"], ACCOUNT_KEY_SIZE), fixed(case["queue"], 48)


def account_inquiry_request(case):
    function, key, queue = request_fields(case)
    return ((function + key).ljust(QUEUE_RECORD_SIZE) + queue).encode("ascii")


def account_inquiry_job(case, scenarios):
    function, key, queue = request_fields(case)
    available = not case["missing_file"]
    rows = {row["id"]: row for row in case["accounts"]} if available else {}
    fixture = dict(accounts=[database_row(ACCOUNT, row, DB_FIELDS["accounts"]) for row in rows.values()],
                   customers=[], failWrite="")
    facts = dict(inquiry=function == REQUEST_FUNCTION, keyAboveZero=key > DISPLAY_ZERO_ACCOUNT,
                 fileAvailable=available)
    result = scenarios.run("inquireCardAccount", account_update_fixture=fixture, cardAccountUpdateRow={"id": key},
                           cardAccountUpdateRows=[], accountInquiryFacts=facts, accountInquiryResult={})
    plan = result["accountInquiryResult"]
    locale = templates()["accountInquiry"]
    reply = error = b""
    if plan["outcome"] == "Found":
        fields = plan["account"]
        display = {name: pack(f"{name}:s12", fields).decode("ascii") for name in ACCOUNT_AMOUNTS}
        text = locale["Found"].format(**(fields | display))
        reply = text.ljust(QUEUE_RECORD_SIZE).encode("ascii")
    elif plan["outcome"] == "ReadFailed":
        error = locale["ReadFailed"].format(queue=queue).ljust(QUEUE_RECORD_SIZE).encode("ascii")
    else:
        reply = locale[plan["outcome"]].format(account=key, function=function).ljust(QUEUE_RECORD_SIZE).encode("ascii")

    after = []
    for stored in result["accountUpdateFixture"]["accounts"]:
        row = {ACCOUNT_FIELDS.get(name, name): value for name, value in stored.items()}
        row["filler"] = rows[row["id"]].get("filler", "")
        after.append(row)
    accounts = b"".join(pack(ACCOUNT, row) for row in sorted(after, key=lambda row: row["id"]))
    return dict(exit=0, abend=None, inquiryReply=reply, inquiryError=error, accounts=accounts)
