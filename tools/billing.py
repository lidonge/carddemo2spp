"""CardDemo bill-payment APP request, response and persistence adapter."""
import re

from indexed_listing import templates
from oracle import ACCOUNT, CLOCK, TRAN, pack

CONFIRMATIONS = {"": "Unspecified", "Y": "Yes", "N": "No"}


def unsigned_display_move(source):
    """Read the integer part of a legacy alphanumeric-to-DISPLAY move."""
    compact = source.replace(" ", "").replace(",", "")
    digits = re.fullmatch(r"[+-]?([0-9]*)(?:\.[0-9]*)?[^0-9]*", compact)
    if digits is None or compact.count("+") + compact.count("-") > 1:
        return 0
    return int(digits[1] or "0")


def bill_job(case, scenarios):
    request = case["request"]
    account_id_present = bool(request["account"].strip())
    account_id = f"{unsigned_display_move(request['account']):011d}"
    confirmation = CONFIRMATIONS.get(request["confirm"].strip().upper(), "Invalid")
    accounts = {row["id"]: row for row in case["accounts"]}
    transactions = {row["id"]: row for row in case["transactions"]}
    account = accounts.get(account_id) if confirmation in ("Yes", "Unspecified") else None
    balance = account["balance"] if account else 0
    last_id = max(transactions, default="")
    previous = transactions.get(last_id, {})
    facts = dict(accountIdPresent=account_id_present, confirmation=confirmation,
                 lookup="Found" if account else "NotFound",
                 previousTransactionId=unsigned_display_move(last_id))
    scenarios.ordinal += 1
    position = dict(positionId=f"{account_id}/{scenarios.ordinal}", balance=balance)
    plan = scenarios.run("assessBillPayment", billPaymentFacts=facts, billPaymentAccount=position,
                         billPaymentPlan={})["billPaymentPlan"]
    outcome = plan["outcome"]

    sign = "-" if balance < 0 else "+"
    whole, cents = divmod(abs(balance), 100)
    displayed = f"{sign}{whole:010d}.{cents:02d}"
    transaction_id = ""
    if outcome == "MissingAccountId":
        displayed = " " * 14
    elif outcome == "AttemptPayment":
        transaction_id = f"{plan['transactionId']:016d}"
        if transaction_id in transactions:
            outcome = "DuplicateTransaction"
        else:
            xref = next((row for row in case["xrefs"] if row["account"] == account_id), None)
            date, time = CLOCK.split()
            timestamp = f"{date.replace('/', '-')} {time[:8]}.000000"
            transactions[transaction_id] = dict(templates()["billCodes"], id=transaction_id,
                                                amount=plan["amount"], card=xref["card"] if xref else "",
                                                original=timestamp, processed=timestamp,
                                                filler=previous.get("filler", ""))
            outcome = "Paid"
            displayed = " " * 14
        settled = scenarios.run("settleBillPayment", billPaymentAccount=position, billPaymentPlan=plan,
                                billPaymentLeg=dict(positionId=position["positionId"], clearing=0))
        new_balance = settled["billPaymentAccount"]["balance"]
        clearing = settled["billPaymentLeg"]["clearing"]
        if clearing != plan["amount"] or new_balance + clearing != balance:
            raise ValueError("Bill payment did not conserve cents")
        accounts[account_id] = dict(account, balance=new_balance)

    message = templates()["billResponse"][outcome].format(transaction_id=transaction_id)
    response = message.ljust(80) + displayed
    session_user, session_customer, session_account, session_card = case["session"]
    commarea = session_user.ljust(8) + session_customer + session_account + session_card
    return dict(exit=0, abend=None, response=response.encode("ascii"), commarea=commarea.encode("ascii"),
                accounts=b"".join(pack(ACCOUNT, accounts[key]) for key in sorted(accounts)),
                transactions=b"".join(pack(TRAN, transactions[key]) for key in sorted(transactions)))
