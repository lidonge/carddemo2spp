"""Legacy record and response projections for account inquiry."""
from indexed_listing import CUSTOMER, templates
from oracle import ACCOUNT, XREF, pack
from transaction_add import SESSION_WIDTHS, fixed, numeric

FILES = (
    ("ACCTFILE", "account", ACCOUNT, "accounts", "id"),
    ("XREFFILE", "xref-interest", XREF, "xrefs", "card"),
    ("CUSTFILE", "customer", CUSTOMER, "customers", "customer"),
)
MONEY_FIELDS = ("balance", "limit", "cashLimit", "credit", "debit")
ACCOUNT_TEXT = (("opened", 10), ("expires", 10), ("reissued", 10), ("group", 10))
CUSTOMER_TEXT = (
    ("birthDate", 10), ("first", 25), ("middle", 25), ("last", 25), ("address1", 50), ("address2", 50),
    ("address3", 50), ("state", 2), ("zip", 5), ("country", 3), ("phone1", 13), ("phone2", 13),
    ("governmentId", 20), ("eftAccount", 10), ("primary", 1),
)


def view_money(cents):
    whole, fraction = divmod(abs(cents) % 100_000_000_000, 100)
    sign = "-" if cents < 0 else "+"
    if abs(cents) >= 100_000_000_000:
        digits = f"{whole:09d}"
        integer = f"{digits[:3]},{digits[3:6]},{digits[6:]}"
    else:
        integer = f"{whole:,}" if whole else ""
    return sign + integer.rjust(11) + f".{fraction:02d}"


def account_detail(row):
    return (fixed(row.get("active", ""), 1)
            + "".join(view_money(row.get(field, 0)) for field in MONEY_FIELDS)
            + "".join(fixed(row.get(field, ""), width) for field, width in ACCOUNT_TEXT))


def customer_detail(row):
    ssn = f"{row.get('ssn', 0):09d}"
    return (f"{row['customer']:09d}{ssn[:3]}-{ssn[3:5]}-{ssn[5:]}\0{row.get('fico', 0):03d}"
            + "".join(fixed(row.get(field, ""), width) for field, width in CUSTOMER_TEXT))


def lookup(row, path, missing_files):
    if path in missing_files:
        return "Failed"
    return "Found" if row else "Missing"


def account_view_job(case, scenarios):
    request_id = fixed(case["account"], 11)
    missing_files = case.get("missing_files", ())
    cross_ref = next((row for row in case["xrefs"] if row["account"] == request_id), {})
    account = next((row for row in case["accounts"] if row["id"] == request_id), {})
    customer = next((row for row in case["customers"] if row["customer"] == cross_ref.get("customer")), {})
    facts = dict(supplied=request_id.strip() not in ("", "*"), numeric=numeric(request_id),
                 nonzero=request_id != "0" * 11, crossReference=lookup(cross_ref, "XREFFILE", missing_files),
                 account=lookup(account, "ACCTFILE", missing_files), customer=lookup(customer, "CUSTFILE", missing_files))
    plan = scenarios.run("viewCardAccount", accountViewFacts=facts,
                         accountViewPlan={})["accountViewPlan"]
    user, customer_id, _, card_id = case["session"]
    account_id = "0" * 11 if plan["clearAccountId"] else request_id
    if plan["useCrossReferenceIdentity"]:
        customer_id = f"{cross_ref['customer']:09d}"
        card_id = cross_ref["card"]
    output = templates()["accountView"]
    message = output[plan["outcome"]].format(account=account_id, customer=customer_id)
    response = fixed(message, 75) + fixed(output["prompt"], 40)
    if plan["includeAccount"]:
        response += account_detail(account if facts["account"] == "Found" else {})
    if plan["includeCustomer"]:
        response += customer_detail(customer)
    commarea = "".join(fixed(value, width) for value, width in
                      zip((user, customer_id, account_id, card_id), SESSION_WIDTHS[:4], strict=True))
    after = {}
    for dd, _, layout, name, key in FILES:
        rows = () if dd in missing_files else sorted(case[name], key=lambda row: row[key])
        after[name] = b"".join(pack(layout, row) for row in rows)
    return dict(exit=0, abend=None, response=response.encode("ascii"), commarea=commarea.encode("ascii"), **after)
