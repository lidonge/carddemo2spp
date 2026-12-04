"""Render the two fixed-record CardDemo statement layouts from S++ decisions."""
from collections import defaultdict

from indexed_listing import templates
from oracle import STATEMENT_OUTPUTS
from statement_file import StatementFiles

TEXT, HTML = STATEMENT_OUTPUTS


def records(output, template, **values):
    width = STATEMENT_OUTPUTS[output]
    for line in templates()[template]:
        content = line.format(**values).encode("ascii")
        if len(content) > width:
            raise ValueError(f"{template} exceeds {width} bytes")
        yield content.ljust(width)


def edited_amount(cents, *, zero_fill=False):
    whole, fraction = divmod(abs(cents), 100)
    whole %= 1_000_000_000
    digits = str(whole) if whole or zero_fill else ""
    return digits.rjust(9, "0" if zero_fill else " ") + f".{fraction:02d}" + ("-" if cents < 0 else " ")


def formatted_header(customer, account):
    def first_word(field):
        return customer.get(field, "").partition(" ")[0]

    name = " ".join(first_word(field) for field in ("first", "middle", "last"))
    address = " ".join(first_word(field) for field in ("address3", "state", "country", "zip"))
    values = dict(name=name[:75], line1=customer.get("address1", "")[:50],
                  line2=customer.get("address2", "")[:50], line3=address[:80],
                  account=account["id"], fico=f"{customer.get('fico', 0):03d}",
                  balance=edited_amount(account["balance"], zero_fill=True))
    text = b"".join(records(TEXT, "statementTextHeader", **values))

    for name, width in (("name", 50), ("line1", 50), ("line2", 50), ("line3", 80)):
        values[name] = values[name][:width].ljust(width).partition("  ")[0]
    for name in ("account", "fico"):
        values[name] = values[name].ljust(20)
    return text, b"".join(records(HTML, "statementHtmlHeader", **values))


def statement(case, scenarios):
    output = {dd: bytearray() for dd in STATEMENT_OUTPUTS}
    state = {"total": 0}
    files = StatementFiles(case, scenarios)

    def result(abend=None):
        return dict(exit=99 if abend else 0, abend=abend, **{dd: bytes(rows) for dd, rows in output.items()})

    def decide(step, *, read_ok=True, eof=False, customer_found=False, account_found=False, amount=0):
        nonlocal state
        facts = dict(step=step, readOk=read_ok, eof=eof, customerFound=customer_found, accountFound=account_found,
                     amount=amount)
        reply = scenarios.run("compileStatementStep", statementFacts=facts, statementState=state, statementPlan={})
        state = reply["statementState"]
        return reply["statementPlan"]["outcome"]

    if files.call("TRNXFILE", "O")[0] not in ("00", "04"):
        return result("OPENING TRNXFILE")
    status, row = files.call("TRNXFILE", "R")
    if decide("FirstTransaction", read_ok=status in ("00", "04"), eof=status == "10") != "Ready":
        return result("READING TRNXFILE")

    transactions = defaultdict(list)
    while status in ("00", "04"):
        transactions[row["card"]].append(row)
        status, row = files.call("TRNXFILE", "R")
    if status != "10":
        return result("READING TRNXFILE")
    for dd in ("XREFFILE", "CUSTFILE", "ACCTFILE"):
        if files.call(dd, "O")[0] != "00":
            return result(f"OPENING {dd}")

    status, xref = files.call("XREFFILE", "R")
    while status == "00":
        customer_key = f"{xref['customer']:09d}"
        _, customer = files.call("CUSTFILE", "K", customer_key, len(customer_key))
        account = None
        if customer is not None:
            account_key = xref["account"]
            _, account = files.call("ACCTFILE", "K", account_key, len(account_key))
        outcome = decide("CrossReference", customer_found=customer is not None, account_found=account is not None)
        if outcome != "Header":
            return result({"MissingCustomer": "READING CUSTFILE", "MissingAccount": "READING ACCTFILE",
                           "CrossReferenceReadError": "READING XREFFILE"}[outcome])
        text, html = formatted_header(customer, account)
        output[TEXT].extend(text)
        output[HTML].extend(html)
        for row in transactions.get(xref["card"], ()):
            if decide("Transaction", amount=row["amount"]) != "Detail":
                raise ValueError("Statement scenario did not emit a transaction detail")
            values = dict(id=row["id"].ljust(16), description=row["description"][:49].ljust(49),
                          amount=edited_amount(row["amount"]))
            output[TEXT].extend(b"".join(records(TEXT, "statementTextDetail", **values)))
            values = {key: value.partition("*")[0] for key, value in values.items()}
            output[HTML].extend(b"".join(records(HTML, "statementHtmlDetail", **values)))
        if decide("EndCard") != "Footer":
            raise ValueError("Statement scenario did not close the card")
        output[TEXT].extend(b"".join(records(TEXT, "statementTextFooter", total=edited_amount(state["total"]))))
        output[HTML].extend(b"".join(records(HTML, "statementHtmlFooter")))

        status, xref = files.call("XREFFILE", "R")

    if decide("CrossReference", read_ok=False, eof=status == "10") != "Done":
        return result("READING XREFFILE")
    for dd in ("TRNXFILE", "XREFFILE", "CUSTFILE", "ACCTFILE"):
        if files.call(dd, "C")[0] != "00":
            return result(f"CLOSING {dd}")
    return result()
