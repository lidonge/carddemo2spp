"""CardDemo fixed-field boundary for the generated account maintenance services."""

from decimal import Decimal
from functools import cache
import json
import re

from account_view import FILES, lookup
from indexed_listing import templates
from oracle import ROOT, fields, pack, unpack
from transaction_add import fixed, numeric

MONEY = ("limit", "cashLimit", "balance", "credit", "debit")
DATES = ("opened", "expires", "reissued", "birthDate")
PHONES = ("phone1", "phone2")
REQUEST = (
    ("id", 11), ("active", 1), *((name, 15) for name in MONEY),
    *((name + part, width) for name in DATES[:3] for part, width in (("Year", 4), ("Month", 2), ("Day", 2))),
    ("group", 10), ("customer", 9), ("ssnArea", 3), ("ssnGroup", 2), ("ssnSerial", 4),
    ("birthDateYear", 4), ("birthDateMonth", 2), ("birthDateDay", 2),
    ("fico", 3), ("first", 25), ("middle", 25), ("last", 25),
    ("address1", 50), ("address2", 50), ("address3", 50), ("state", 2), ("country", 3), ("zip", 5),
    *((name + part, width) for name in PHONES for part, width in (("Area", 3), ("Prefix", 3), ("Line", 4))),
    ("governmentId", 20), ("eftAccount", 10), ("primary", 1),
)
EDITED_TEXT = ("first", "middle", "last", "address1", "address2", "address3",
               "state", "country", "governmentId")
STATE_CODES = {
    "Unloaded": " ", "Reviewing": "S", "Invalid": "E", "AwaitingConfirmation": "N",
    "AccountLockFailed": "L", "WriteFailed": "F", "Completed": "C",
}
ACTIONS = {"Load": "L", "Review": "R", "Confirm": "C"}
AMOUNT_PATTERN = re.compile(r"(?i)\s*([+-])?\s*\$?\s*([0-9][0-9,]*(?:\.[0-9]*)?|\.[0-9]+)\s*([+-]|CR|DB)?\s*")
CENTS_MODULUS = 10 ** 12
DB_FIELDS = {"accounts": {"limit": "creditLimit", "group": "accountGroup"},
             "customers": {"primary": "primaryHolder"}}


@cache
def reference_data():
    with (ROOT / "app" / "account-update-reference.json").open() as source:
        return {name: set(values) for name, values in json.load(source).items()}


def normalized(value, width):
    raw = fixed(value, width)
    return "\0" * width if raw.strip() in ("", "*") else raw


def number(value):
    return int(value) if numeric(value) else 0


def amount(value):
    match = AMOUNT_PATTERN.fullmatch(value)
    if match is None:
        return None
    leading, digits, trailing = match.groups()
    if leading and trailing:
        return None
    cents = int(Decimal(digits.replace(",", "")) * 100) % CENTS_MODULUS
    return -cents if leading == "-" or (trailing or "").upper() in ("-", "CR", "DB") else cents


def compact_date(text):
    return fixed(text, 10)[:4] + fixed(text, 10)[5:7] + fixed(text, 10)[8:10]


def select_fields(account, customer):
    values = account | customer
    for field in DATES:
        text = compact_date(values.get(field, ""))
        values.update({field + "Year": text[:4], field + "Month": text[4:6], field + "Day": text[6:]})
    for field in PHONES:
        text = fixed(values.get(field, ""), 15)
        values.update({field + "Area": text[1:4], field + "Prefix": text[5:8], field + "Line": text[9:13]})
    ssn = f"{values.get('ssn', 0):09d}"
    values.update(customer=f"{values.get('customer', 0):09d}", fico=f"{values.get('fico', 0):03d}",
                  ssnArea=ssn[:3], ssnGroup=ssn[3:5], ssnSerial=ssn[5:])
    return values


def oracle_arguments(case):
    request = case["request"]
    return [ACTIONS[case["action"]], case["fail_write"], *case["session"],
            *(request.get(name, "") for name, _ in REQUEST)]


def comparisons(proposal, before, current):
    for field, width in REQUEST:
        previous = before.get(field, "")
        stored = current.get(field, "")
        incoming = proposal[field]
        if field in MONEY:
            previous = str(previous or 0)
            stored = str(stored or 0)
            incoming = str(amount(incoming) or 0)
        else:
            previous = fixed(previous, 10 if field == "zip" else width)
            stored = fixed(stored, 10 if field == "zip" else width)
            if field == "zip":
                incoming = fixed(incoming, 10)
        before_review = previous
        if field == "active":
            before_review, incoming = previous.upper(), incoming.upper()
        elif field in (*EDITED_TEXT, "customer", "primary", "zip", "group"):
            before_review, incoming = previous.strip().upper(), incoming.strip().upper()
        if field in (*EDITED_TEXT, "group"):
            previous, stored = previous.upper(), stored.upper()
        if field == "customer" or field == "id" or field.startswith(PHONES):
            stored = previous
        yield dict(previous=before_review, proposed=incoming, original=previous, current=stored)
    for field in PHONES:
        yield dict(previous="", proposed="", original=fixed(before.get(field, ""), 15),
                   current=fixed(current.get(field, ""), 15))


def validations(values, work_date):
    ref = reference_data()

    def edit(field, rule, value, *, valid=None, known=False):
        return dict(field=field, rule=rule, supplied=bool(value.strip(" \0")),
                    validShape=numeric(value) if valid is None else valid, inReferenceData=known,
                    number=number(value) if len(value) <= 9 else int(numeric(value) and int(value) != 0))

    def date_fields(field, key):
        year, month, day = (values[key + part] for part in ("Year", "Month", "Day"))
        for part, value in (("Year", year), ("Month", month), ("Day", day)):
            yield edit(field, "Date" + part, value)
        yield dict(field=field, rule="DateCalendar", year=number(year), month=number(month), day=number(day))
        if key == "birthDate":
            yield dict(field=field, rule="BirthDate", number=number(year + month + day), year=work_date)

    def phone_fields(field, key):
        area, prefix, line = (values[key + part] for part in ("Area", "Prefix", "Line"))
        if not area.strip(" \0") and not prefix.strip(" \0") and not line.strip("\0"):
            return
        yield edit(field, "PhoneArea", area, known=area in ref["areaCodes"])
        yield edit(field, "PhonePrefix", prefix)
        yield edit(field, "PhoneLine", line)

    def alpha(field, key, rule="Alpha", known=False):
        value = values[key]
        return edit(field, rule, value, valid=bool(re.fullmatch(r"[a-zA-Z ]+", value)), known=known)

    yield edit("Status", "YesNo", values["active"], valid=values["active"] in ("Y", "N"), known=values["active"] == "0")
    yield from date_fields("OpenDate", "opened")
    yield edit("CreditLimit", "Money", values["limit"], valid=amount(values["limit"]) is not None)
    yield from date_fields("ExpiryDate", "expires")
    yield edit("CashLimit", "Money", values["cashLimit"], valid=amount(values["cashLimit"]) is not None)
    yield from date_fields("ReissueDate", "reissued")
    for field, key in (("Balance", "balance"), ("CycleCredit", "credit"), ("CycleDebit", "debit")):
        yield edit(field, "Money", values[key], valid=amount(values[key]) is not None)
    yield edit("SsnArea", "SsnArea", values["ssnArea"])
    yield edit("SsnGroup", "Digits", values["ssnGroup"])
    yield edit("SsnSerial", "Digits", values["ssnSerial"])
    yield from date_fields("BirthDate", "birthDate")
    yield edit("Fico", "Fico", values["fico"])
    yield alpha("FirstName", "first")
    yield alpha("MiddleName", "middle", "OptionalAlpha")
    yield alpha("LastName", "last")
    yield edit("Address", "Required", values["address1"])
    yield alpha("State", "state", "State", values["state"] in ref["states"])
    yield edit("Zip", "Digits", values["zip"])
    yield alpha("City", "address3")
    yield alpha("Country", "country")
    yield from phone_fields("PhoneOne", "phone1")
    yield from phone_fields("PhoneTwo", "phone2")
    yield edit("Eft", "Digits", values["eftAccount"])
    yield edit("PrimaryHolder", "YesNo", values["primary"], valid=values["primary"] in ("Y", "N"), known=values["primary"] == "0")
    yield dict(field="StateZip", rule="StateZip", inReferenceData=values["state"] + values["zip"][:2] in ref["stateZip"])


def replacements(values):
    def update_date(key):
        return "-".join(values[key + part] for part in ("Year", "Month", "Day"))

    def updated_phone(key):
        return f"({values[key + 'Area']}){values[key + 'Prefix']}-{values[key + 'Line']}"

    account = {key: amount(values[key]) for key in MONEY}
    account.update(id=values["id"], active=values["active"], opened=update_date("opened"),
                   expires=update_date("expires"), reissued=update_date("reissued"), zip=values["group"])
    customer = {key: values[key] for key in (*EDITED_TEXT, "zip", "eftAccount", "primary")}
    customer.update(customer=number(values["customer"]), fico=number(values["fico"]),
                    ssn=number(values["ssnArea"] + values["ssnGroup"] + values["ssnSerial"]),
                    birthDate=update_date("birthDate"), phone1=updated_phone("phone1"), phone2=updated_phone("phone2"))
    return account, customer


def database_row(layout, row, field_names):
    plain, = unpack(layout, pack(layout, row))
    return {field_names.get(field, field): fixed(plain[field], width) if kind == "x" else plain[field]
            for field, kind, width in fields(layout) if field != "filler"}


def persisted_rows(case, plan, values, account, customer, scenarios):
    fixture = {
        name: [database_row(layout, row, DB_FIELDS[name]) for row in case[name]]
        if dd not in case["missing_files"] else []
        for dd, _, layout, name, _ in FILES if name in DB_FIELDS
    }
    proposed = replacements(values) if plan["persist"] else ({}, {})
    account_row, customer_row = (
        database_row(layout, row, DB_FIELDS[name]) if row else None
        for (_, _, layout, name, _), row in zip(
            (entry for entry in FILES if entry[3] in DB_FIELDS), proposed, strict=True)
    )
    images = dict(observedAccount=database_row(FILES[0][2], account, DB_FIELDS["accounts"]),
                       observedCustomer=database_row(FILES[2][2], customer, DB_FIELDS["customers"]),
                       proposedAccount=account_row, proposedCustomer=customer_row) if plan["persist"] else {}
    result = scenarios.run("saveCardAccountUpdate", account_update_fixture=fixture | {"failWrite": case["fail_write"]},
                           accountUpdatePlan=plan, cardAccountUpdateImages=images,
                           cardAccountUpdateRow=dict(id=account["id"]) if account else None,
                           cardCustomerUpdateRow=dict(customer=customer["customer"]) if customer else None)
    return result["accountUpdatePlan"], result["accountUpdateFixture"]


def render_response(plan, account_id, customer_id):
    locale = templates()["accountUpdate"]
    outcome = plan["outcome"]
    if outcome == "InvalidChange":
        field = locale["fields"].get(plan["field"], "")
        issue = plan["issue"]
        message = locale["issues"][issue].format(field=field)
    else:
        message = locale["outcomes"].get(outcome, "").format(account=account_id, customer=customer_id)
    return STATE_CODES[plan["state"]] + fixed(message, 75)


def account_update_job(case, scenarios):
    values = {name: normalized(case["request"].get(name, ""), width) for name, width in REQUEST}
    action = case["action"]
    missing = case["missing_files"]
    user, customer_id, account_id, card = case["session"]
    before_acct, before_cust = case["before"]
    names = ("", "", "")
    active = ""
    selected = values["id"]
    cross = next((row for row in case["xrefs"] if row["account"] == selected), {})
    if action == "Load" and cross:
        customer_id = f"{cross['customer']:09d}"
    elif action != "Load":
        customer_id = f"{before_cust['customer']:09d}"
    account = next((row for row in case["accounts"] if row["id"] == selected), {})
    customer = next((row for row in case["customers"] if f"{row['customer']:09d}" == customer_id), {})
    facts = dict(action=action, accountSupplied=bool(selected.strip("\0")), accountNumeric=numeric(selected),
                 accountNonzero=number(selected) != 0, crossReference=lookup(cross, "XREFFILE", missing),
                 account=lookup(account, "ACCTFILE", missing), customer=lookup(customer, "CUSTFILE", missing))
    compared = list(comparisons(values, select_fields(before_acct, before_cust), select_fields(account, customer))) if action != "Load" else []
    edits = list(validations(values, case["work_date"])) if action != "Load" else []
    plan = scenarios.run("planCardAccountUpdate", accountUpdateFacts=facts, accountUpdateComparisons=compared,
                         accountUpdateEdits=edits, accountUpdatePlan={})["accountUpdatePlan"]

    message_customer = customer_id
    if action == "Load":
        if facts["crossReference"] != "Found":
            customer_id = case["session"][1]
        account_id = selected if facts["accountNumeric"] else "0" * 11
        if plan["useCrossReference"]:
            card = cross["card"]
        if plan["projectMasters"]:
            account_id = account["id"] if facts["account"] == "Found" else "0" * 11
            customer_id = f"{customer['customer']:09d}" if facts["customer"] == "Found" else "0" * 9
            if facts["account"] == "Found":
                active = account.get("active", "")
            if facts["customer"] == "Found":
                names = tuple(customer.get(key, "") for key in ("first", "middle", "last"))
    else:
        account_id, active = before_acct["id"], before_acct["active"]
        names = tuple(before_cust.get(key, "") for key in ("first", "middle", "last"))
    commarea = "".join(fixed(value, width) for value, width in zip(
        (user, customer_id, account_id, card, active, *names), (8, 9, 11, 16, 1, 25, 25, 25), strict=True))
    plan, snapshots = persisted_rows(case, plan, values, account, customer, scenarios)
    response = render_response(plan, selected, message_customer).encode("ascii")
    if action == "Load" and plan["state"] == "Reviewing":
        account_details = pack(FILES[0][2], account if facts["account"] == "Found" else {"id": "0" * 11})
        response += account_details[:102] + account_details[112:122] + pack(FILES[2][2], customer)[:332]
    saved_keys = {"accounts": selected, "customers": int(customer_id)} if plan["outcome"] == "Saved" else {}
    after = {}
    for dd, _, layout, name, key in FILES:
        rows = {row[key]: row for row in case[name]} if dd not in missing else {}
        if name in snapshots:
            original_fields = {column: field for field, column in DB_FIELDS[name].items()}
            records = []
            for stored in snapshots[name]:
                row = {original_fields.get(column, column): value for column, value in stored.items()}
                if row[key] != saved_keys.get(name):
                    row["filler"] = rows[row[key]].get("filler", "")
                records.append(row)
        else:
            records = list(rows.values())
        after[name] = b"".join(pack(layout, row) for row in sorted(records, key=lambda row: row[key]))
    return dict(exit=0, abend=None, response=response, commarea=commarea.encode("ascii"), **after)
