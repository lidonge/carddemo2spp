"""Deterministic fixtures for the CardDemo authorization oracles (COPAUA0C, COPAUS0C, COPAUS1C)."""
from random import Random

A0C_SEED = 29201
GENERATED = 40
CARD = "4111111111111111"


def card(number):
    return f"411111111111{number:04d}"


def request(number=1, amount="+0000001250.00", card_number=None, txn=None, time="123456", fields=None, drop=0):
    """One CSV request message in the COPAUA0C wire order."""
    values = [
        "061226", time, card(number) if card_number is None else card_number, "PUR ", "1229", "0100  ", "POS   ",
        "000000", amount, "5411", "USA", "05", f"M{number:014d}"[:15], "Corner Shop", "Springfield", "IL",
        "627040000", txn or f"TX{number:013d}",
    ]
    if fields:
        values = [fields.get(index, value) for index, value in enumerate(values)]
    if drop:
        values = values[:-drop]
    return ",".join(values)


def message(data, correlid="CORR0001", replyq="CARDDEMO.REPLY"):
    return {"data": data, "correlid": correlid, "replyq": replyq}


def account(number=1, limit="5000.00", balance="100.00", cash="500.00"):
    return {"acctId": number, "acctActiveStatus": "Y", "acctCurrBal": balance, "acctCreditLimit": limit,
            "acctCashCreditLimit": cash}


def xref(number=1, account_number=None, customer=None):
    return {"xrefCardNum": card(number), "xrefCustId": number if customer is None else customer,
            "xrefAcctId": number if account_number is None else account_number}


def customer(number=1):
    return {"custId": number}


def summary(number=1, limit="9000.00", balance="0.00", approved=0, declined=0, approved_amt="0.00",
            declined_amt="0.00", cash="700.00", cust=None):
    return {"paAcctId": number, "paCustId": number if cust is None else cust, "paCreditLimit": limit,
            "paCashLimit": cash, "paCreditBalance": balance, "paCashBalance": "0.00",
            "paApprovedAuthCnt": approved, "paDeclinedAuthCnt": declined, "paApprovedAuthAmt": approved_amt,
            "paDeclinedAuthAmt": declined_amt}


def detail(number, date9c, time9c, **values):
    row = {"_acct": number, "paAuthDate9c": date9c, "paAuthTime9c": time9c, "paCardNum": card(number),
           "paAuthRespCode": "00", "paMatchStatus": "P", "paTransactionAmt": "10.00", "paApprovedAmt": "10.00"}
    row.update(values)
    return row


def job(name, messages, accounts=(1,), summaries=(), details=(), customers=None, xrefs=None, **inject):
    accts = [a if isinstance(a, dict) else account(a) for a in accounts]
    numbers = [a["acctId"] for a in accts]
    case = {
        "messages": [m if isinstance(m, dict) else message(m) for m in messages],
        "xrefs": xrefs if xrefs is not None else [xref(n) for n in numbers],
        "accounts": accts,
        "customers": customers if customers is not None else [customer(n) for n in numbers],
        "summaries": list(summaries),
        "details": list(details),
    }
    case.update(inject)
    return name, case


def a0c_edges():
    one = [request()]
    yield job("empty_queue", [])
    yield job("approve_account_basis", one)
    yield job("decline_account_basis_over_limit", [request(amount="+0000005000.00")])
    yield job("boundary_equal_available_approves", [request(amount="+0000004900.00")])
    yield job("boundary_one_cent_over_declines", [request(amount="+0000004900.01")])
    yield job("approve_summary_basis", one, summaries=[summary(1, limit="2000.00", balance="500.00")])
    yield job("decline_summary_basis", [request(amount="+0000001500.01")],
              summaries=[summary(1, limit="2000.00", balance="500.00")])
    yield job("summary_overrides_larger_account_limit", [request(amount="+0000003000.00")],
              summaries=[summary(1, limit="2000.00", balance="0.00")])
    yield job("summary_counters_updated", one,
              summaries=[summary(1, balance="100.00", approved=3, declined=1, approved_amt="300.00", declined_amt="50.00")])
    yield job("decline_updates_declined_counters", [request(amount="+0000009999.00")],
              summaries=[summary(1, limit="2000.00", balance="500.00", approved=2, declined=2, approved_amt="10.00", declined_amt="20.00")])
    yield job("zero_amount", [request(amount="+0000000000.00")])
    yield job("amount_without_decimals", [request(amount="100")])
    yield job("amount_negative", [request(amount="-5.00")])
    yield job("amount_large", [request(amount="9999999999.99")])
    yield job("card_not_in_xref", [request(number=9)], xrefs=[xref(1)])
    yield job("account_missing_declines_3100", one, accounts=(), xrefs=[xref(1)], customers=[customer(1)])
    yield job("customer_missing_still_approves", one, customers=[])
    yield job("account_and_customer_missing", one, accounts=(), customers=[])
    yield job("account_missing_but_summary_present", one, accounts=(), xrefs=[xref(1)],
              summaries=[summary(1, limit="2000.00", balance="100.00")])
    yield job("two_accounts_two_messages", [request(1), request(2, txn="TX0000000000002")], accounts=(1, 2))
    yield job("same_account_twice_duplicate_key", [request(1), request(1, txn="TX0000000000009")])
    yield job("three_messages_mixed", [request(1), request(2, amount="+0000009000.00"), request(7)],
              accounts=(1, 2), xrefs=[xref(1), xref(2)])
    yield job("existing_detail_other_key", one, details=[detail(1, 70000, 5)])
    yield job("existing_detail_same_key_duplicate", one, details=[detail(1, 73659, 999999999)])
    yield job("clock_afternoon", one, clock=1796561112)
    yield job("clock_year_start", one, clock=1767225600)
    yield job("clock_year_end", one, clock=1798675199)
    yield job("message_truncated_over_buffer", [request(fields={13: "X" * 600})])
    yield job("message_missing_trailing_fields", [request(drop=4)])
    yield job("message_extra_field", [request() + ",EXTRA"])
    yield job("long_merchant_name_truncated", [request(fields={13: "A very long merchant name exceeding the field"})])
    yield job("processing_code_nonzero", [request(fields={7: "004000", 11: "81"})])
    yield job("reply_queue_blank", [message(request(), replyq="")])
    yield job("correlid_full_width", [message(request(), correlid="C" * 24)])
    yield job("open_fails", one, mq={"open": [2, 2035]})
    yield job("get_unexpected_error_first", one, mq={"get": {"1": [2, 2009]}})
    yield job("get_unexpected_error_second", [request(1), request(2, txn="TX0000000000002")], accounts=(1, 2),
              mq={"get": {"2": [2, 2009]}})
    yield job("put_fails", one, mq={"put": [2, 2053]})
    yield job("close_fails", one, mq={"close": [2, 2018]})
    yield job("schd_busy_te", one, dliFail={"SCHD": "TE"})
    yield job("schd_scheduled_tc", one, dliFail={"SCHD": "TC"})
    yield job("gu_summary_ba", one, dliFail={"GU": "BA"})
    yield job("gu_summary_other_status", one, dliFail={"GU": "AB"})
    yield job("repl_summary_fails", one, summaries=[summary(1)], dliFail={"REPL": "BA"})
    yield job("isrt_summary_fails", one, dliFail={"ISRT:PAUTSUM0": "BA"})
    yield job("isrt_detail_fails", one, dliFail={"ISRT:PAUTDTL1": "BA"})
    yield job("xref_file_unavailable", one, fileFail={"CCXREF": [12, 80]})
    yield job("account_file_unavailable", one, fileFail={"ACCTDAT": [12, 80]})
    yield job("customer_file_unavailable", one, fileFail={"CUSTDAT": [12, 80]})
    yield job("five_hundred_one_messages_then_stop", [request(i) for i in range(1, 502)], accounts=range(1, 502))
    yield job("five_hundred_two_messages_one_left", [request(i) for i in range(1, 503)], accounts=range(1, 503))


def generated(rng, index):
    count = rng.randint(1, 4)
    numbers = rng.sample(range(1, 40), count)
    accounts, summaries, messages, xrefs = [], [], [], []
    for n in numbers:
        limit = rng.choice(["500.00", "1000.00", "5000.00", "20000.00"])
        balance = rng.choice(["0.00", "100.00", "999.99", "4999.00"])
        if rng.random() < 0.85:
            accounts.append(account(n, limit=limit, balance=balance))
        if rng.random() < 0.8:
            xrefs.append(xref(n))
        if rng.random() < 0.4:
            summaries.append(summary(n, limit=rng.choice(["500.00", "3000.00", "9000.00"]),
                                     balance=rng.choice(["0.00", "250.00", "2999.00"]),
                                     approved=rng.randint(0, 5), declined=rng.randint(0, 5)))
        amount = rng.choice(["+0000000001.00", "+0000000250.00", "+0000001000.00", "+0000002999.50", "+0000008000.00", "10.5"])
        messages.append(request(n, amount=amount, txn=f"TX{index:05d}{n:08d}", time=f"{rng.randint(0, 23):02d}{rng.randint(0, 59):02d}{rng.randint(0, 59):02d}"))
    customers = [customer(n) for n in numbers if rng.random() < 0.9]
    return job(f"generated_{index:02d}", messages, accounts=accounts, xrefs=xrefs, customers=customers,
               summaries=summaries, clock=1796515200 + rng.randint(0, 86399))


def a0c_cases():
    rng = Random(A0C_SEED)
    yield from a0c_edges()
    for index in range(GENERATED):
        yield generated(rng, index)


def cases(program):
    if program == "COPAUA0C":
        return list(a0c_cases())
    raise KeyError(program)
