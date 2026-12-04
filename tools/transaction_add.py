"""Legacy fixed-width boundary for the generated transaction-add scenarios."""
from datetime import date
import re

from billing import CONFIRMATIONS, unsigned_display_move
from indexed_listing import templates
from oracle import TRAN, pack

REQUEST = (
    ("account", 11), ("card", 16), ("type", 2), ("category", 4),
    ("source", 10), ("description", 60), ("amount", 12), ("original", 10),
    ("processed", 10), ("merchant", 9), ("name", 30), ("city", 25),
    ("zip", 10), ("confirm", 1),
)
SESSION_WIDTHS = (8, 9, 11, 16, 16)
DATA_FIELDS = dict(type="type", category="category", source="source", description="description",
                amount="amount", originalDate="original", processedDate="processed",
                merchant="merchant", name="name", city="city", zip="zip")


def fixed(value, width):
    return value[:width].ljust(width)


def amount_display(cents):
    whole, fraction = divmod(abs(cents) % 10_000_000_000, 100)
    return f"{'-' if cents < 0 else '+'}{whole:08d}.{fraction:02d}"


def amount_cents(text):
    return int(text.replace(".", "")) if re.fullmatch(r"[+-][0-9]{8}\.[0-9]{2}", text) else None


def date_result(text):
    shape = bool(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text))
    if not shape:
        return False, "Invalid"
    try:
        value = date.fromisoformat(text)
    except ValueError:
        return True, "Invalid"
    return True, "Valid" if value >= date(1582, 10, 15) else "UnsupportedRange"


def numeric(text):
    return bool(re.fullmatch(r"[0-9]+", text))


def transaction_add_job(case, scenarios):
    request = {name: fixed(case["request"].get(name, ""), width) for name, width in REQUEST}
    key = dict(accountPresent=bool(request["account"].strip()), accountNumeric=numeric(request["account"]),
               cardPresent=bool(request["card"].strip()), cardNumeric=numeric(request["card"]))
    plan = scenarios.run("routeTransactionAdd", transactionAddKey=key,
                         transactionAddPlan={})["transactionAddPlan"]
    route = plan["outcome"]
    transactions = {row["id"]: row for row in case["transactions"]}
    new_id = ""
    if route in ("FindAccount", "FindCard"):
        column = "account" if route == "FindAccount" else "card"
        xref = next((row for row in case["xrefs"] if row[column] == request[column]), None)
        last_id = max(transactions, default="")
        last = transactions.get(last_id, {})
        copy_last = case.get("action") == "COPY"
        if xref is not None:
            request.update(account=xref["account"], card=xref["card"])
            if copy_last:
                copied = dict(last, amount=amount_display(last.get("amount", 0)),
                              category=last.get("category", "0000"),
                              merchant=f"{last.get('merchant', 0):09d}")
                request.update({name: fixed(copied.get(name, ""), width)
                                for name, width in REQUEST if name in DATA_FIELDS.values()})
        cents = amount_cents(request["amount"])
        original_shape, original_date = date_result(request["original"])
        processed_shape, processed_date = date_result(request["processed"])
        facts = dict(route=route, lookup="Found" if xref is not None else "Missing", browse="Found",
                     copyLast=copy_last, typeNumeric=numeric(request["type"]),
                     categoryNumeric=numeric(request["category"]), merchantNumeric=numeric(request["merchant"]),
                     amountFormat=cents is not None, amount=cents or 0,
                     originalDateFormat=original_shape, originalDate=original_date,
                     processedDateFormat=processed_shape, processedDate=processed_date,
                     confirmation=CONFIRMATIONS.get(request["confirm"].strip().upper(), "Invalid"),
                     previousId=unsigned_display_move(last_id))
        facts.update({field + "Present": bool(request[column].strip()) for field, column in DATA_FIELDS.items()})
        plan = scenarios.run("assessTransactionAdd", transactionAddFacts=facts,
                             transactionAddPlan={})["transactionAddPlan"]
        if plan["normalizeAmount"]:
            request["amount"] = amount_display(plan["amount"])
        if plan["outcome"] == "Insert":
            attempted_id = f"{plan['transactionId']:016d}"
            status = "Duplicate" if attempted_id in transactions else "Written"
            if status == "Written":
                transactions[attempted_id] = dict(request, id=attempted_id, amount=plan["amount"],
                                                  merchant=int(request["merchant"]),
                                                  filler=last.get("filler", ""))
                new_id = attempted_id
                request = {name: " " * width for name, width in REQUEST}
            plan = scenarios.run("reportTransactionAdd", transactionAddWriteResult=dict(status=status),
                                 transactionAddPlan=plan)["transactionAddPlan"]

    message = templates()["transactionAddResponse"][plan["outcome"]].format(transaction_id=new_id)
    response = message.ljust(80) + new_id.ljust(16) + "".join(request.values())
    session = "".join(fixed(value, width) for value, width in zip(case["session"], SESSION_WIDTHS, strict=True))
    return dict(exit=0, abend=None, response=response.encode("ascii"), commarea=session.encode("ascii"),
                transactions=b"".join(pack(TRAN, transactions[key]) for key in sorted(transactions)))
