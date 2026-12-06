"""Deterministic fixtures for the CardDemo authorization oracles (COPAUA0C, COPAUS0C, COPAUS1C)."""
from random import Random

A0C_SEED = 29201
GENERATED = 40
S0_SEED = 29202
S0_GENERATED = 30
S1_SEED = 29203
S1_GENERATED = 30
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
    yield job("boundary_one_cent_over_is_cut_to_13_chars", [request(amount="+0000004900.01")])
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
    yield job("account_eleven_digits", [request(1)], accounts=(account(12345678901),), xrefs=[xref(1, account_number=12345678901)],
              customers=[customer(1)])
    yield job("accounts_share_first_six_digits", [request(1), request(2, txn="TX0000000000002")],
              accounts=(account(12345600001), account(12345600002)),
              xrefs=[xref(1, account_number=12345600001), xref(2, account_number=12345600002)], customers=[customer(1), customer(2)])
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
    if program == "COPAUS0C":
        rng = Random(S0_SEED)
        return list(s0_edges()) + [s0_generated(rng, i) for i in range(S0_GENERATED)]
    if program == "COPAUS1C":
        rng = Random(S1_SEED)
        return list(s1_edges()) + [s1_generated(rng, i) for i in range(S1_GENERATED)]
    raise KeyError(program)


# ---------------------------------------------------------------- COPAUS0C / COPAUS1C screens
from auth_maps import typed  # noqa: E402

S0 = "COPAU00"
S1 = "COPAU01"


def screen_case(steps, accounts=(1,), details=(), summaries=None, customers=None, xrefs=None, **inject):
    accts = [a if isinstance(a, dict) else account(a) for a in accounts]
    numbers = [a["acctId"] for a in accts]
    case = {
        "xrefs": xrefs if xrefs is not None else [xref(n) for n in numbers],
        "accounts": accts,
        "customers": customers if customers is not None else [dict(customer(n), custFirstName="Ann", custLastName=f"Lee{n}") for n in numbers],
        "summaries": summaries if summaries is not None else [summary(n, cust=n if n < 10**9 else 1) for n in numbers],
        "details": list(details),
        "steps": steps,
    }
    case.update(inject)
    return case


def s0_enter(acct, sel=None):
    values = {"ACCTID": f"{acct:011d}" if isinstance(acct, int) else str(acct)}
    if sel:
        values[f"SEL000{sel[0]}"] = sel[1]
    return {"aid": "ENTER", "set": typed(S0, **values)}


def base6(n):
    """n written with decimal digits 0-5: every packed key byte then stays a printable character."""
    out = ""
    while True:
        out = str(n % 6) + out
        n //= 6
        if not n:
            return int(out)


def rows(number, count, start=0):
    """count details for one account, ordered by (date9c, time9c) the way the key sorts."""
    # Key digits stay at or below 7, so the packed key bytes stay below 0x80: the converted Java keeps SSA key images in Strings, which cannot hold
    # arbitrary packed/binary bytes (see evidence/auth-oracle.md, defect D11).
    return [detail(number, 73657 - 10 * (i // 3), 777777777 - base6(start + i), paTransactionId=f"TX{number}-{i:03d}",
                   paAuthRespCode="00" if i % 4 else "05", paMatchStatus="P" if i % 3 else "D",
                   paTransactionAmt=f"{10 + i}.50", paAuthOrigDate="061226", paAuthOrigTime=f"{12 + i % 10:02d}3456")
            for i in range(count)]


def s0_edges():
    first = {"aid": "ENTER"}
    yield "s0_initial_entry", screen_case([first])
    yield "s0_account_blank", screen_case([first, s0_enter("")])
    yield "s0_account_not_numeric", screen_case([first, s0_enter("12AB")])
    yield "s0_account_unknown", screen_case([first, s0_enter(99)])
    yield "s0_no_summary_for_account", screen_case([first, s0_enter(1)], summaries=[])
    yield "s0_summary_no_details", screen_case([first, s0_enter(1)])
    for count in (1, 2, 4, 5, 6, 7, 10, 11, 12):
        yield f"s0_list_{count}_details", screen_case([first, s0_enter(1)], details=rows(1, count))
        yield f"s0_page_down_{count}", screen_case([first, s0_enter(1), {"aid": "PF8"}], details=rows(1, count))
        yield f"s0_page_down_up_{count}", screen_case([first, s0_enter(1), {"aid": "PF8"}, {"aid": "PF7"}], details=rows(1, count))
    yield "s0_page_down_down_up_up_12", screen_case(
        [first, s0_enter(1), {"aid": "PF8"}, {"aid": "PF8"}, {"aid": "PF7"}, {"aid": "PF7"}, {"aid": "PF7"}], details=rows(1, 12))
    yield "s0_page_down_to_end_15", screen_case(
        [first, s0_enter(1), {"aid": "PF8"}, {"aid": "PF8"}, {"aid": "PF8"}, {"aid": "PF8"}], details=rows(1, 15))
    yield "s0_pf7_at_top", screen_case([first, s0_enter(1), {"aid": "PF7"}], details=rows(1, 3))
    yield "s0_pf8_without_account", screen_case([first, {"aid": "PF8"}])
    yield "s0_other_account_details_not_listed", screen_case([first, s0_enter(2)], accounts=(1, 2),
                                                             details=rows(1, 3) + rows(2, 2))
    for slot in (1, 2, 3, 4, 5):
        yield f"s0_select_s_row{slot}", screen_case([first, s0_enter(1), s0_enter(1, (slot, "S"))], details=rows(1, 6))
    yield "s0_select_lowercase_s", screen_case([first, s0_enter(1), s0_enter(1, (2, "s"))], details=rows(1, 4))
    yield "s0_select_invalid_flag", screen_case([first, s0_enter(1), s0_enter(1, (1, "X"))], details=rows(1, 4))
    yield "s0_select_empty_row", screen_case([first, s0_enter(1), s0_enter(1, (4, "S"))], details=rows(1, 2))
    yield "s0_select_two_rows_first_wins", screen_case(
        [first, s0_enter(1), {"aid": "ENTER", "set": typed(S0, ACCTID="00000000001", SEL0002="S", SEL0004="S")}],
        details=rows(1, 5))
    yield "s0_select_on_page_two", screen_case(
        [first, s0_enter(1), {"aid": "PF8"}, s0_enter(1, (2, "S"))], details=rows(1, 9))
    for big in (12345678901, 12345600002, 99999999999):
        yield f"s0_long_account_{big}", screen_case(
            [first, s0_enter(big)], accounts=(12345600001, 12345600002, 12345678901, 99999999999),
            xrefs=[xref(1, account_number=n) for n in (12345600001, 12345600002, 12345678901, 99999999999)],
            customers=[customer(1)],
            details=[dict(r, paCardNum=card(1)) for n in (12345600001, 12345600002, 12345678901, 99999999999) for r in rows(n, 2)])
    full = dict(custId=1, custFirstName="Alexandria", custMiddleName="Bee", custLastName="Montgomery-Smithson",
                custAddrLine_1="12 Elm Street", custAddrLine_2="Apt 4", custAddrLine_3="Springfield", custAddrStateCd="IL",
                custAddrZip="627040000", custPhoneNum_1="(217)555-01001")
    yield "s0_customer_full_details", screen_case([first, s0_enter(1)], customers=[full], details=rows(1, 1))
    yield "s0_customer_embedded_spaces", screen_case(
        [first, s0_enter(1)], details=rows(1, 1),
        customers=[dict(full, custFirstName="Mary Ann", custLastName="De La Cruz", custAddrLine_1="12  Elm", custAddrLine_2="")])
    yield "s0_amounts_overflow", screen_case(
        [first, s0_enter(1)], details=[dict(r, paApprovedAmt="123456789.99") for r in rows(1, 2)],
        accounts=[account(1, limit="123456789.12", cash="1234567.89")],
        summaries=[summary(1, limit="9000.00", balance="12345678.90", approved=1234, declined=7,
                           approved_amt="99999.99", declined_amt="123456.78")])
    yield "s0_amounts_negative", screen_case(
        [first, s0_enter(1)], details=[dict(r, paApprovedAmt="-5.25") for r in rows(1, 2)],
        accounts=[account(1, limit="-100.00", cash="-0.50")],
        summaries=[summary(1, balance="-250.00", approved=0, declined=0, approved_amt="-1.00", declined_amt="-22222.22")])
    yield "s0_pf3_leaves", screen_case([first, {"aid": "PF3"}])
    yield "s0_invalid_key_pf5", screen_case([first, {"aid": "PF5"}])
    yield "s0_invalid_key_clear", screen_case([first, {"aid": "CLEAR"}])
    yield "s0_account_short_unpadded", screen_case([first, s0_enter("1")], details=rows(1, 2))
    yield "s0_account_zero_account", screen_case([first, s0_enter(0)], details=rows(1, 2))
    yield "s0_xref_missing", screen_case([first, s0_enter(1)], xrefs=[], details=rows(1, 2))
    yield "s0_account_record_missing", screen_case([first, s0_enter(1)], accounts=(), xrefs=[xref(1)], details=rows(1, 2))
    yield "s0_customer_missing", screen_case([first, s0_enter(1)], customers=[], details=rows(1, 2))
    yield "s0_xref_file_unavailable", screen_case([first, s0_enter(1)], fileFail={"CXACAIX": [12, 80]})
    yield "s0_account_file_unavailable", screen_case([first, s0_enter(1)], fileFail={"ACCTDAT": [12, 80]})
    yield "s0_customer_file_unavailable", screen_case([first, s0_enter(1)], fileFail={"CUSTDAT": [12, 80]})
    yield "s0_schd_fails", screen_case([first, s0_enter(1)], dliFail={"SCHD": "TE"}, details=rows(1, 2))
    yield "s0_gu_summary_fails", screen_case([first, s0_enter(1)], dliFail={"GU": "AB"}, details=rows(1, 2))
    yield "s0_gnp_fails", screen_case([first, s0_enter(1)], dliFail={"GNP": "AB"}, details=rows(1, 3))
    yield "s0_initial_with_commarea_account", screen_case(
        [{"aid": "ENTER"}], details=rows(1, 3),
        commarea={"cdemoPgmContext": 1, "cdemoAcctId": 1, "cdemoToProgram": "COPAUS0C"})
    yield "s0_returning_from_detail", screen_case(
        [{"aid": "ENTER"}], details=rows(1, 3),
        commarea={"cdemoPgmContext": 0, "cdemoAcctId": 1, "cdemoFromProgram": "COPAUS1C", "cdemoToProgram": "COPAUS0C"})
    yield "s0_returning_from_detail_no_account", screen_case(
        [{"aid": "ENTER"}], commarea={"cdemoPgmContext": 0, "cdemoToProgram": "COPAUS0C"})


def s0_generated(rng, index):
    accounts = rng.sample(range(1, 30), rng.randint(1, 3))
    details = []
    for n in accounts:
        details += rows(n, rng.randint(0, 14), start=rng.randint(0, 5))
    target = rng.choice(accounts)
    steps = [{"aid": "ENTER"}, s0_enter(target)]
    for _ in range(rng.randint(0, 6)):
        pick = rng.random()
        if pick < 0.45:
            steps.append({"aid": "PF8"})
        elif pick < 0.8:
            steps.append({"aid": "PF7"})
        elif pick < 0.9:
            steps.append(s0_enter(target))
        else:
            steps.append({"aid": rng.choice(["PF5", "CLEAR"])})
    if rng.random() < 0.3:
        steps.append(s0_enter(target, (rng.randint(1, 5), rng.choice("Sx"))))
    summaries = [summary(n) for n in accounts if rng.random() < 0.9]
    return f"s0_generated_{index:02d}", screen_case(steps, accounts=accounts, details=details, summaries=summaries)


def key_image(date9c, time9c):
    """The 8-character PA-AUTHORIZATION-KEY image: PIC S9(5) COMP-3 then PIC S9(9) COMP-3, one char per byte."""
    packed = f"{date9c:05d}C" + f"{time9c:09d}C"
    raw = bytes(int(packed[i:i + 2], 16) for i in range(0, 16, 2))
    return raw.decode("latin-1")


def view_commarea(acct, row, **extra):
    base = {"cdemoPgmContext": 0, "cdemoAcctId": acct, "cdemoCustId": acct, "cdemoFromProgram": "COPAUS0C",
            "cdemoToProgram": "COPAUS1C", "cdemoCpvdPauSelected": key_image(row["paAuthDate9c"], row["paAuthTime9c"])}
    base.update(extra)
    return base


def view_case(steps, rows_=None, acct=1, which=0, accounts=(1,), fraud=None, **inject):
    rows_ = rows(acct, 3) if rows_ is None else rows_
    ordered = sorted(rows_, key=lambda r: (r["paAuthDate9c"], r["paAuthTime9c"]))
    case = screen_case(steps, accounts=accounts, details=rows_, commarea=view_commarea(acct, ordered[which]),
                       **inject)
    if fraud is not None:
        case["fraud"] = fraud
    return case


def s1_edges():
    enter, pf5, pf8, pf3 = {"aid": "ENTER"}, {"aid": "PF5"}, {"aid": "PF8"}, {"aid": "PF3"}
    yield "s1_view_first", view_case([enter])
    yield "s1_view_second", view_case([enter], which=1)
    yield "s1_view_reenter", view_case([enter, enter])
    for code, reason in [("00", "0000"), ("05", "3100"), ("05", "3200"), ("05", "4100"), ("05", "4200"), ("05", "4300"),
                         ("05", "4400"), ("05", "5100"), ("05", "5200"), ("05", "5300"), ("05", "9000"), ("05", "7777"),
                         ("05", "    "), ("00", "3100")]:
        row = detail(1, 73657, 777777772, paAuthRespCode=code, paAuthRespReason=reason, paTransactionId="TXREASON")
        yield f"s1_reason_{code}_{reason.strip() or 'blank'}", view_case([enter], rows_=[row])
    full = dict(paAuthOrigDate="061226", paAuthOrigTime="093045", paAuthType="PUR ", paCardExpiryDate="1229",
                paMessageSource="POS   ", paProcessingCode=4000, paPosEntryMode=81, paMerchantCatagoryCode="5411",
                paMerchantId="M000000000001", paMerchantName="Corner Shop", paMerchantCity="Springfield",
                paMerchantState="IL", paMerchantZip="627040000", paTransactionId="TX0000000000001",
                paApprovedAmt="1234.56", paTransactionAmt="1234.56")
    yield "s1_all_fields", view_case([enter], rows_=[detail(1, 73657, 777777772, **full)])
    yield "s1_amount_zero", view_case([enter], rows_=[detail(1, 73657, 777777772, **dict(full, paApprovedAmt="0.00"))])
    yield "s1_amount_large", view_case([enter], rows_=[detail(1, 73657, 777777772, **dict(full, paApprovedAmt="99999999.99"))])
    yield "s1_amount_declined_zero_approved", view_case([enter], rows_=[detail(1, 73657, 777777772, **dict(
        full, paAuthRespCode="05", paAuthRespReason="4100", paApprovedAmt="0.00", paTransactionAmt="500.00"))])
    for status in "PDEM":
        yield f"s1_match_{status}", view_case([enter], rows_=[detail(1, 73657, 777777772, **dict(full, paMatchStatus=status))])
    for flag, when in [("F", "061226"), ("R", "061227"), ("", ""), ("X", "060101")]:
        yield f"s1_fraud_flag_{flag or 'none'}{'_' + when if flag == 'X' else ''}", view_case(
            [enter], rows_=[detail(1, 73657, 777777772, **dict(full, paAuthFraud=flag or " ", paFraudRptDate=when))])
    ok = {"wsFrdUpdateStatus": "S", "wsFrdActMsg": ""}
    yield "s1_mark_fraud_ok", view_case([enter, pf5], fraud=ok)
    yield "s1_mark_fraud_then_remove", view_case([enter, pf5, pf5], fraud=ok)
    yield "s1_mark_fraud_three_times", view_case([enter, pf5, pf5, pf5], fraud=ok)
    yield "s1_mark_fraud_refused", view_case([enter, pf5], fraud={"wsFrdUpdateStatus": "F", "wsFrdActMsg": "Fraud service refused it"})
    yield "s1_mark_fraud_no_fraud_service", view_case([enter, pf5])
    yield "s1_mark_fraud_on_flagged_row", view_case(
        [enter, pf5], rows_=[detail(1, 73657, 777777772, **dict(full, paAuthFraud="F", paFraudRptDate="061226"))], fraud=ok)
    yield "s1_mark_fraud_then_next_then_back", view_case([enter, pf5, pf8, enter], rows_=rows(1, 3), fraud=ok)
    yield "s1_mark_fraud_repl_fails", view_case([enter, pf5], fraud=ok, dliFail={"REPL": "BA"})
    yield "s1_next_from_first", view_case([enter, pf8])
    yield "s1_next_twice", view_case([enter, pf8, pf8])
    yield "s1_next_past_last", view_case([enter, pf8, pf8, pf8])
    yield "s1_next_single_row", view_case([enter, pf8], rows_=rows(1, 1))
    yield "s1_next_gnp_fails", view_case([enter, pf8], dliFail={"GNP:PAUTDTL1": "BA"})
    yield "s1_pf3_returns", view_case([enter, pf3])
    yield "s1_pf3_first_step", view_case([pf3])
    yield "s1_pf12_other_key", view_case([enter, {"aid": "PF12"}])
    yield "s1_other_key_first", view_case([{"aid": "OTHER"}])
    yield "s1_clear_key", view_case([enter, {"aid": "CLEAR"}])
    yield "s1_no_commarea_returns_to_list", screen_case([{"aid": "ENTER"}])
    yield "s1_selected_key_blank", screen_case([enter], details=rows(1, 2), commarea={
        "cdemoPgmContext": 0, "cdemoAcctId": 1, "cdemoCustId": 1, "cdemoToProgram": "COPAUS1C"})
    yield "s1_selected_key_not_found", screen_case([enter], details=rows(1, 2), commarea={
        "cdemoPgmContext": 0, "cdemoAcctId": 1, "cdemoCustId": 1, "cdemoToProgram": "COPAUS1C",
        "cdemoCpvdPauSelected": key_image(73657, 777777773)})
    yield "s1_summary_missing", view_case([enter], accounts=(1,), summaries=[])
    yield "s1_other_account_row", view_case([enter], rows_=rows(2, 2), acct=2, accounts=(1, 2))
    yield "s1_schd_fails", view_case([enter], dliFail={"SCHD": "TE"})
    yield "s1_gu_fails", view_case([enter], dliFail={"GU": "AB"})
    yield "s1_gnp_fails", view_case([enter], dliFail={"GNP": "AB"})
    yield "s1_gnp_wrong_parentage", view_case([enter], dliFail={"GNP": "GP"})


def s1_generated(rng, index):
    count = rng.randint(1, 8)
    stuff = rows(1, count)
    for r in stuff:
        r.update(paAuthRespReason=rng.choice(["3100", "3200", "4100", "4200", "4300", "4400", "5100", "5200", "5300", "9000", "7777", "0000"]),
                 paApprovedAmt=rng.choice(["0.00", "12.34", "250.00", "99999.99"]),
                 paAuthFraud=rng.choice([" ", " ", "F", "R"]), paFraudRptDate=rng.choice(["        ", "061226", "061001"]),
                 paMerchantName=rng.choice(["Corner Shop", "Big Mart", "A very long merchant name here"]),
                 paProcessingCode=rng.choice([0, 4000, 9000]), paPosEntryMode=rng.choice([0, 5, 81]))
    steps = [{"aid": "ENTER"}]
    for _ in range(rng.randint(0, 7)):
        steps.append({"aid": rng.choice(["PF5", "PF5", "PF8", "PF8", "ENTER", "PF12"])})
    fraud = rng.choice([None, {"wsFrdUpdateStatus": "S", "wsFrdActMsg": ""},
                        {"wsFrdUpdateStatus": "F", "wsFrdActMsg": "denied"}])
    return f"s1_generated_{index:02d}", view_case(steps, rows_=stuff, which=rng.randrange(count), fraud=fraud)
