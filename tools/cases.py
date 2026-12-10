"""Deterministic synthetic CardDemo job inputs."""
from datetime import date, timedelta
from random import Random

SEEDS = {"CBTRN02C": 29102, "CBACT04C": 29104, "CBACT01C": 29101,
         "CBACT02C": 29112, "CBACT03C": 29113, "CBCUS01C": 29121, "CBTRN01C": 29131, "CBTRN03C": 29133,
         "CBSTM03A": 29141, "CBSTM03B": 29142, "CSUTLDTC": 29190, "COBSWAIT": 29191, "PAUDBUNL": 29193, "DBUNLDGS": 29194, "PAUDBLOD": 29195, "CBPAUP0C": 29196, "CBEXPORT": 29143, "CBIMPORT": 29144, "COBIL00C": 29145, "COTRN02C": 29146, "COTRN00C": 29147, "COTRN01C": 29148, "COACTVWC": 29149, "COACTUPC": 29150, "COCRDLIC": 29151, "COCRDSLC": 29152, "COCRDUPC": 29153, "CORPT00C": 29154, "COACCT01": 29155, "CODATE01": 29156, "COSGN00C": 29157, "COUSR00C": 29158, "COUSR01C": 29159, "COUSR02C": 29160, "COUSR03C": 29161, "COMEN01C": 29162, "COADM01C": 29163}
GENERATED = 64


def account_id(number):
    return f"{number:011d}"


def card(number):
    return f"{number:016d}"


def account(number=1, **values):
    return dict({"id": account_id(number), "balance": 10_000, "limit": 40_000,
                 "credit": 500, "debit": -200, "expires": "2030-01-01", "group": "GOLD",
                 "active": "Y", "filler": "fixture"}, **values)


def xref(number=1, account_number=None):
    return {"card": card(number), "account": account_id(number if account_number is None else account_number),
            "customer": number}


def category(number=1, amount=12_345, kind="01", code="0005"):
    return {"account": account_id(number), "type": kind, "category": code, "balance": amount}


def rate(amount, group="GOLD", kind="01", code="0005"):
    return {"group": group, "type": kind, "category": code, "rate": amount}


def txn(number=1, amount=1_000, owner=1, date="2026-01-01", kind="01", code="0005"):
    return {"id": f"txn{number:013d}", "type": kind, "category": code, "card": card(owner),
            "amount": amount, "original": f"{date}-10.12.59.000000", "processed": "original fixture",
            "source": "Synthetic", "description": "Public demo fixture", "merchant": 17,
            "name": "Sample store", "city": "Sample city", "zip": "00000", "filler": "input filler"}


def job(name, accounts=(), xrefs=(), categories=(), transactions=(), rates=()):
    return name, dict(accounts=list(accounts), xrefs=list(xrefs), categories=list(categories),
                      transactions=list(transactions), rates=list(rates))


def posting_edges():
    yield job("empty")
    yield job("create_category", [account()], [xref()], transactions=[txn()])
    yield job("update_category_and_signed_debit", [account()], [xref()], [category()],
              [txn(amount=-1_537), txn(2, amount=2_200), txn(3, amount=0)])
    yield job("lookup_rejections", [account()], [xref(2, 100)], transactions=[txn(), txn(2, owner=2)])
    yield job("limit_and_expiry_equality", [account(limit=1700)], [xref()],
              transactions=[txn(date="2030-01-01"), txn(2, amount=1)])
    yield job("expiry_overrides_limit", [account(limit=1)], [xref()],
              transactions=[txn(date="2030-01-02"), txn(2), txn(3, amount=-1_000, date="2030-01-02")])
    yield job("previous_commit_changes_admission", [account(limit=1700)], [xref()],
              transactions=[txn(), txn(2, amount=1), txn(3, amount=-350), txn(4, amount=1)])
    yield job("duplicate_after_writes", [account()], [xref()], transactions=[txn(), txn(amount=300), txn(2)])
    yield job("positive_display_overflow", [account(balance=999_999_999_980, credit=999_999_999_990, limit=999_999_999_999)],
              [xref()], [category(amount=99_999_999_990)], [txn(amount=75)])
    yield job("negative_display_overflow", [account(balance=-999_999_999_980, debit=-999_999_999_990, limit=999_999_999_999)],
              [xref()], [category(amount=-99_999_999_990)], [txn(amount=-75)])
    yield job("temporary_balance_width", [account(credit=100_000_000_001, debit=0, limit=4)], [xref()],
              transactions=[txn(amount=3), txn(2, amount=1)])
    yield job("two_cards_one_account", [account()], [xref(), xref(2, 1)], transactions=[txn(), txn(2, owner=2)])


def interest_edges():
    yield job("empty")
    yield job("last_group_eof", [account()], [xref()], [category()], rates=[rate(1200)])
    yield job("group_transition_only", [account(), account(2)], [xref(), xref(2)],
              [category(2, 22_345), category(1, 12_345)], rates=[rate(1200)])
    yield job("default_rate_same_key", [account(group="SILVER")], [xref()], [category()],
              rates=[rate(1200, "DEFAULT"), rate(4200, "DEFAULT", code="0006")])
    yield job("specific_zero_suppresses_default", [account(), account(2)], [xref(), xref(2)],
              [category(), category(2, 22_345)], rates=[rate(0), rate(1200, "DEFAULT")])
    yield job("nonzero_rate_zero_interest", [account()], [xref()], [category(amount=1)],
              rates=[rate(1)])
    yield job("negative_and_per_row_truncation", [account(), account(2)], [xref(), xref(2)],
              [category(amount=199), category(amount=199, code="0006"), category(2, 250)],
              rates=[rate(-1200), rate(-1200, code="0006")])
    yield job("missing_account", [], [xref()], [category()], rates=[rate(1200)])
    yield job("missing_xref_after_group_close", [account(), account(2)], [xref()],
              [category(), category(2)], rates=[rate(1200)])
    yield job("missing_default_after_earlier_write", [account()], [xref()],
              [category(), category(code="0006")], rates=[rate(1200)])
    yield job("monthly_and_total_display_overflow", [account(balance=999_999_999_995), account(2)],
              [xref(), xref(2)], [category(amount=99_999_999_999), category(amount=99_999_999_999, code="0006"), category(2)],
              rates=[rate(999_999), rate(999_999, code="0006")])
    yield job("zero_cycles_with_negative_credit", [account(credit=-500, debit=200), account(2)], [xref(), xref(2)],
              [category(), category(2)], rates=[rate(0)])


def generated_posting(rng, idx):
    accounts = [account(number, balance=rng.randrange(-200_000, 200_000), limit=rng.randrange(500, 60_000),
                        credit=rng.randrange(0, 60_000), debit=-rng.randrange(0, 10_000),
                        expires=rng.choice(["2026-01-01", "2030-01-01"])) for number in range(1, 4)]
    xrefs = [xref(1), xref(2), xref(3), xref(4, 9)]
    categories = [category(number, rng.randrange(-30_000, 70_000)) for number in range(1, 4) if rng.choice([True, False])]
    transactions = [txn(idx * 100 + i, rng.randrange(-40_000, 40_000), rng.randrange(1, 6),
                        rng.choice(["2025-12-31", "2026-01-01", "2026-01-02"]),
                        code=rng.choice(["0005", "0006"])) for i in range(rng.randrange(4, 13))]
    return job(f"generated_{idx:03d}", accounts, xrefs, categories, transactions)


def generated_interest(rng, idx):
    accounts = [account(number, balance=rng.randrange(-200_000, 200_000),
                        credit=rng.randrange(0, 60_000), debit=-rng.randrange(0, 10_000),
                        group=rng.choice(["GOLD", "SILVER"])) for number in range(1, 5)]
    xrefs = [xref(n) for n in range(1, 5) if idx % 9 or n != 3]
    rates = [rate(rng.choice([-1500, 0, 1525, 3200]), "DEFAULT", code=code) for code in ("0005", "0006")]
    if idx % 7 == 0:
        rates.pop()
    rates.append(rate(rng.choice([-43, 0, 1999]), code="0005"))
    categories = [category(number, rng.randrange(-4_000_000, 9_000_000), code=code)
                  for number in range(1, 5) for code in ("0005", "0006") if rng.randrange(4)]
    rng.shuffle(categories)
    return job(f"generated_{idx:03d}", accounts, xrefs, categories, rates=rates)


def account_extract_edges():
    yield job("empty")
    yield "missing_account_file", dict(accounts=[], missing_account_file=True)
    yield job("retained_buffer_in_key_order", [
        account(3, debit=7), account(1, debit=-1), account(2, debit=0), account(4, debit=-1),
    ])
    yield job("arbitrary_date_separators", [account(reissued="2031x09!27", active="N")])
    yield job("signed_field_boundaries", [
        account(1, balance=-999_999_999_999, credit=999_999_999_999),
        account(2, balance=999_999_999_999, credit=-999_999_999_999, limit=-999_999_999_999),
    ])


def generated_account_extract(rng, idx):
    accounts = [
        account(number, debit=rng.choice([0, 0, -200, 200]),
                balance=rng.randrange(-10**12 + 1, 10**12), limit=rng.randrange(-500, 50_000),
                cashLimit=rng.randrange(-100_000, 100_000), credit=rng.randrange(-10**12 + 1, 10**12),
                active=rng.choice(["Y", "N", " "]), reissued=f"2026/{number:02d}/23")
        for number in range(1, rng.randrange(2, 9))
    ]
    rng.shuffle(accounts)
    return job(f"generated_{idx:03d}", accounts)


def card_row(number, **fields):
    return dict({"card": card(number), "account": number, "name": "DEMO CARDHOLDER",
                 "expires": "2030-01-01", "active": "Y"}, **fields)


def card_listing_edges():
    yield "empty", dict(rows=[])
    yield "missing_input", dict(rows=[], missing_input=True)
    yield "record_bytes_and_order", dict(rows=[
        card_row(42, name="A  Z", filler="KEEP TRAILING  "), card_row(2, active="N", cvv=7),
        card_row(1, name=""),
    ])


def generated_card_listing(rng, idx):
    numbers = rng.sample(range(1, 50), rng.randrange(1, 9))
    return f"generated_{idx:03d}", dict(rows=[
        card_row(number, cvv=rng.randrange(1000), active=rng.choice(["Y", "N", " "]),
                 name=rng.choice(["KIM  J", "", "DOE/L"]), filler=rng.choice(["", "CARD  PADDING"]))
        for number in numbers
    ])


def cross_reference_listing_edges():
    yield "empty", dict(rows=[])
    yield "missing_input", dict(rows=[], missing_input=True)
    yield "duplicate_lines_and_shared_account", dict(rows=[
        dict(xref(19, 6), filler="KEEP"), xref(2, 6), xref(1, 8),
    ])


def generated_cross_reference_listing(rng, idx):
    numbers = rng.sample(range(1, 50), rng.randrange(1, 9))
    return f"generated_{idx:03d}", dict(rows=[
        dict(xref(number, rng.randrange(1, 5)), filler=rng.choice(["", "XREF  PADDING"])) for number in numbers
    ])


def customer_listing_edges():
    yield "empty", dict(rows=[])
    yield "missing_input", dict(rows=[], missing_input=True)
    yield "duplicate_lines_and_fixed_filler", dict(rows=[
        dict(customer=24, first="DEMO", last="CARDHOLDER", filler=" " * 167 + "Z"),
        dict(customer=1, middle="A  B", state="AZ", country="USA", fico=775),
    ])


def generated_customer_listing(rng, idx):
    numbers = rng.sample(range(1, 50), rng.randrange(1, 9))
    return f"generated_{idx:03d}", dict(rows=[
        dict(customer=number, first="DEMO", last=rng.choice(["KIM  J", "", "DOE/L"]),
             fico=rng.randrange(300, 851), filler=rng.choice(["", "CUSTOMER  PADDING"]))
        for number in numbers
    ])


def daily_verification_edges():
    yield job("empty_still_looks_up_blank")
    yield job("verified_record_rechecked_at_eof", [account()], [xref()], transactions=[txn()])
    yield job("last_xref_missing", [account()], [xref()], transactions=[txn(), txn(2, owner=2)])
    yield job("last_account_missing", [account()], [xref(1, 2)], transactions=[txn(amount=-52)])
    for dd in ("DALYTRAN", "CUSTFILE", "XREFFILE", "CARDFILE", "ACCTFILE", "TRANFILE"):
        yield f"missing_{dd.lower()}", dict(accounts=[], xrefs=[], transactions=[], missing_dd=dd)


def generated_daily_verification(rng, idx):
    accounts = [account(3), account(1)]
    xrefs = [xref(1, 3), xref(2, 4), xref(3, 1)]
    transactions = [txn(number, rng.randrange(-40_000, 40_000), rng.randrange(1, 5))
                    for number in rng.sample(range(1, 20), rng.randrange(1, 9))]
    return job(f"generated_{idx:03d}", accounts, xrefs, transactions=transactions)


def report_txn(number, amount=100, owner=1, processed="2026-01-15", kind="01", code="0005"):
    return dict(txn(number, amount, owner, kind=kind, code=code), processed=processed + "-03.04.05.000000")


def report_case(name, rows=(), **overrides):
    return name, dict({
        "transactions": list(rows),
        "dates": dict(start="2026-01-01", end="2026-01-31"),
        "xrefs": [xref(1), xref(2, 1), xref(3)],
        "types": [dict(type="01", description="RETAIL CARD TRANSACTION"), dict(type="02", description="CREDIT")],
        "report_categories": [dict(type="01", category=5, description="OFFICE AND STATIONERY SUPPLIES"),
                              dict(type="01", category=6, description="SERVICES"),
                              dict(type="02", category=5, description="CARD REFUND")],
    }, **overrides)


def daily_report_edges():
    yield report_case("missing_date_parameter_record", [report_txn(1)], dates=None)
    yield report_case("empty_input_out_of_range")
    yield report_case("empty_input_blank_date_range", dates=dict(start="", end=""))
    yield report_case("date_boundary_and_last_amount_counted_twice", [
        report_txn(1, 125, processed="2026-01-01"), report_txn(2, -50, processed="2026-01-31"),
    ])
    yield report_case("out_of_range_stops_scan", [
        report_txn(1), report_txn(2, processed="2026-02-01"), report_txn(3),
    ])
    yield report_case("amount_editing_and_zero_total", [
        report_txn(1, 1), report_txn(2, -1), report_txn(3, 902_311), report_txn(4, -902_311), report_txn(5, 0),
    ])
    yield report_case("page_boundary", [report_txn(n, n * 100) for n in range(1, 34)])
    yield report_case("card_change_uses_account_subtotal_even_for_same_account", [
        report_txn(1, 500), report_txn(2, 333, owner=2), report_txn(3, 100),
    ])
    yield report_case("missing_xref_after_written_account_subtotal", [report_txn(1), report_txn(2, owner=7)])
    yield report_case("missing_type_before_headers", [report_txn(1, kind="03")])
    yield report_case("missing_category_after_detail", [report_txn(1), report_txn(2, code="0010")])
    yield report_case("totals_overflow", [report_txn(n, 99_999_999_999) for n in range(1, 20)])
    yield report_case("negative_totals_overflow", [report_txn(n, -99_999_999_999) for n in range(1, 20)])


def generated_daily_report(rng, idx):
    return report_case(f"generated_{idx:03d}", [
        report_txn(number, rng.randrange(-20_000, 50_000), rng.randrange(1, 4),
                   processed=f"2026-01-{rng.randrange(1, 32):02d}", code=rng.choice(["0005", "0006"]))
        for number in range(1, rng.randrange(2, 30))
    ])


def statement_customer(number=1, **values):
    return dict({"customer": number, "first": "Ada", "middle": "M", "last": "Arden",
                 "address1": "Synthetic Road", "address2": "Unit 2", "address3": "Metro",
                 "state": "WA", "country": "USA", "zip": "00123", "fico": 735}, **values)


def statement_job(name, transactions=None, accounts=None, xrefs=None, customers=None, **options):
    return name, dict(transactions=[txn()] if transactions is None else transactions,
                      accounts=[account()] if accounts is None else accounts,
                      xrefs=[xref()] if xrefs is None else xrefs,
                      customers=[statement_customer()] if customers is None else customers, **options)


def statement_edges():
    yield statement_job("empty_transactions", transactions=[])
    yield statement_job("empty_cross_reference", xrefs=[])
    yield statement_job("no_transactions_for_card", transactions=[txn(owner=2)])
    yield statement_job("two_cards_one_account", xrefs=[xref(2, 1), xref()],
                        customers=[statement_customer(), statement_customer(2)],
                        transactions=[txn(3, 700, owner=2), txn(2, -550), txn(1, 50)])
    for missing in ("TRNXFILE", "XREFFILE", "CUSTFILE", "ACCTFILE"):
        yield statement_job(f"missing_{missing.lower()}", missing_dd=missing)
    yield statement_job("missing_customer_and_account", customers=[], accounts=[])
    yield statement_job("missing_account", accounts=[])
    yield statement_job("emit_before_missing_link", xrefs=[xref(2), xref()])
    yield statement_job("cobol_text_delimiters", customers=[statement_customer(first="Ada Rose", middle="",
                        address1="Road  A", address2="", address3="Metro City")],
                        transactions=[dict(txn(amount=5), description="Debit * details")])
    yield statement_job("long_name", customers=[statement_customer(first="A" * 25, middle="M" * 25, last="Z" * 25)])
    yield statement_job("positive_total_wrap", transactions=[txn(1, 99_999_999_999), txn(2, 50)],
                        accounts=[account(balance=123_456_789_012)])
    yield statement_job("negative_total_wrap", transactions=[txn(1, -99_999_999_999), txn(2, -50)],
                        accounts=[account(balance=-123_456_789_012)])
    yield statement_job("table_capacity", transactions=[txn(i, i, owner=owner)
                        for owner in range(1, 52) for i in range(1, 11)], xrefs=[xref(51, 1)],
                        customers=[statement_customer(51)])


def generated_statement(rng, index):
    owners = range(1, rng.randint(2, 5))
    transactions = [txn(i, rng.randint(-20_000, 20_000), owner=owner)
                    for owner in owners for i in range(rng.randint(1, 8))]
    rng.shuffle(transactions)
    return statement_job(f"generated_{index:02d}", transactions=transactions,
                         accounts=[account(owner, balance=rng.randint(-10_000, 10_000)) for owner in owners],
                         customers=[statement_customer(owner, fico=rng.randint(300, 850)) for owner in owners],
                         xrefs=[xref(owner) for owner in owners if rng.random() < 0.8])


def statement_request(dd, operation, key="", key_length=None):
    return dict(dd=dd, operation=operation, key=key, key_length=len(key) if key_length is None else key_length,
                status="?!", record="prior record")


def statement_file_edges():
    def call(dd, operations):
        return [statement_request(dd, op) for op in operations]

    for dd in ("TRNXFILE", "XREFFILE"):
        yield statement_job(f"{dd.lower()}_cursor", requests=call(dd, "WRORKRRCRCOCRC"), transactions=[txn()])
    for dd, key in (("CUSTFILE", "000000001"), ("ACCTFILE", account_id(1))):
        yield statement_job(f"{dd.lower()}_lookup", requests=[
            *call(dd, "WOK"), statement_request(dd, "K", key),
            statement_request(dd, "K", key + "suffix", len(key)),
            statement_request(dd, "K", key[:-1] + "9"),
            statement_request(dd, "K", key[:-1]), *call(dd, "WRZCC"),
        ])
    for dd in ("TRNXFILE", "XREFFILE", "CUSTFILE", "ACCTFILE"):
        yield statement_job(f"missing_{dd.lower()}", missing_dd=dd, requests=call(dd, "OWRKC"))
    yield statement_job("unknown_dd_preserves_reply", requests=call("UNKNOWN", "ORKCWZ?"))
    yield statement_job("interleaved_cursors", requests=[
        *call("TRNXFILE", "OR"), *call("XREFFILE", "OR"), *call("TRNXFILE", "R"),
        *call("XREFFILE", "R"), *call("TRNXFILE", "RC"), *call("XREFFILE", "RC"),
    ])


def generated_statement_file(rng, index):
    name, job = generated_statement(rng, index)
    requests = []
    for dd in ("TRNXFILE", "XREFFILE", "CUSTFILE", "ACCTFILE"):
        requests.append(statement_request(dd, "O"))
        for _ in range(rng.randrange(2, 18)):
            operation = rng.choice("RRKKOWZ?C")
            key = f"{rng.randrange(1, 8):0{9 if dd == 'CUSTFILE' else 11}d}" if operation == "K" else ""
            requests.append(statement_request(dd, operation, key))
        requests.append(statement_request(dd, "C"))
    return name, dict(job, requests=requests)


def migration_job(name, customers=(), accounts=(), xrefs=(), transactions=(), cards=(), **options):
    return name, dict(customers=list(customers), accounts=list(accounts), xrefs=list(xrefs),
                      transactions=list(transactions), cards=list(cards), **options)


def export_edges():
    yield migration_job("empty")
    yield migration_job("all_types", [statement_customer()], [account()], [xref()], [txn()], [card_row(1)])
    yield migration_job("orphan_records", [statement_customer(9)], [account(3)], [xref(8, 100)],
                        [txn(3, owner=51)], [card_row(5, account=77)])
    yield migration_job("numeric_limits",
                        [statement_customer(999_999_999, fico=999, ssn=999_999_999)],
                        [account(99_999_999_999, balance=-999_999_999_999, cashLimit=999_999_999_999,
                                 debit=-999_999_999_999, credit=999_999_999_999)], [xref(1, 99_999_999_999)],
                        [dict(txn(amount=-99_999_999_999), merchant=999_999_999)],
                        [card_row(1, account=99_999_999_999, cvv=999)])
    yield migration_job("sequence_crosses_byte", transactions=[txn(i) for i in range(257, 0, -1)])
    for missing in ("CUSTFILE", "ACCTFILE", "XREFFILE", "TRANSACT", "CARDFILE"):
        yield migration_job(f"missing_{missing.lower()}", missing_dd=missing)


def generated_export(rng, index):
    ids = list(range(1, rng.randrange(2, 9)))
    rng.shuffle(ids)
    return migration_job(
        f"generated_{index:02d}",
        (statement_customer(i, ssn=rng.randrange(10**9), fico=rng.randrange(1000)) for i in ids if rng.random() < 0.8),
        (account(i, balance=rng.randrange(-10**12 + 1, 10**12), cashLimit=rng.randrange(10**12),
                 debit=rng.randrange(-10**12 + 1, 10**12)) for i in ids if rng.random() < 0.8),
        (xref(i, rng.choice(ids)) for i in ids if rng.random() < 0.8),
        (txn(i, rng.randrange(-10**11 + 1, 10**11), rng.choice(ids)) for i in ids if rng.random() < 0.8),
        (card_row(i, account=rng.choice(ids), cvv=rng.randrange(1000)) for i in ids if rng.random() < 0.8),
    )


def export_fixture_rows(job):
    groups = dict(Customer="customers", Account="accounts", CrossReference="xrefs",
                  Transaction="transactions", Card="cards")
    rows = ((kind, row) for kind, name in groups.items() for row in job[name])
    return [dict(dataset=dataset, values=row, sequence=index)
            for index, (dataset, row) in enumerate(rows, 1)]


def import_edges():
    yield "empty", dict(migration_rows=[])
    yield "missing_export_file", dict(migration_rows=[], missing_input=True)
    fixtures = dict(export_edges())
    for name in ("all_types", "numeric_limits", "orphan_records"):
        yield name, dict(migration_rows=export_fixture_rows(fixtures[name]))
    yield "unknown_types", dict(migration_rows=[
        dict(wire="!", sequence=87_654_321), dict(wire="?", sequence=255),
        dict(wire=" ", sequence=256), dict(wire="c", sequence=0),
        *export_fixture_rows(fixtures["all_types"]),
    ])
    yield "repeat_business_keys_in_index_order", dict(migration_rows=[
        dict(dataset="Customer", values=statement_customer(1, first="Second"), sequence=256),
        dict(dataset="Customer", values=statement_customer(1, first="First"), sequence=255),
        dict(dataset="Customer", values=statement_customer(1, first="Third"), sequence=257),
    ])


def generated_import(rng, index):
    name, fixture = generated_export(rng, index)
    rows = export_fixture_rows(fixture)
    for n in range(rng.randrange(4)):
        rows.append(dict(wire=rng.choice("Q9 ?d"), sequence=10_000_000 + index * 10 + n))
    rng.shuffle(rows)
    return name, dict(migration_rows=rows)


def bill_fixture(name, confirmation="Y", request=1, balance=12345, accounts=None, xrefs=None, transactions=()):
    account_key = account_id(request) if isinstance(request, int) else request
    return name, dict(
        request=dict(account=account_key, confirm=confirmation),
        session=["DEMOUSER", "000000002", account_id(2), card(2)],
        accounts=[account(balance=balance), account(2, balance=56789)] if accounts is None else accounts,
        xrefs=[xref(), xref(2)] if xrefs is None else xrefs,
        transactions=list(transactions),
    )


def payment_transaction(sequence, **values):
    return dict(dict(txn(), id=f"{sequence:016d}"), **values)


def payment_edges():
    yield bill_fixture("confirmed_empty_browse")
    yield bill_fixture("preview", confirmation=" ")
    yield bill_fixture("cancel", confirmation="n")
    yield bill_fixture("invalid_confirmation", confirmation="X")
    yield bill_fixture("account_absent", request="")
    yield bill_fixture("short_account_id", request="1")
    yield bill_fixture("edited_account_id", request="1,2", accounts=[account(12)], xrefs=[xref(12)])
    yield bill_fixture("unknown_account", request=8)
    yield bill_fixture("zero_due", balance=0)
    yield bill_fixture("negative_due", balance=-500)
    yield bill_fixture("missing_xref_still_posts", xrefs=[xref(2)])
    yield bill_fixture("narrowed_amount", balance=123_456_789_012, transactions=[payment_transaction(4)])
    yield bill_fixture("narrowed_amount_is_zero", balance=100_000_000_000)
    yield bill_fixture("global_highest_id", transactions=[payment_transaction(19, card=card(2)),
                                                        payment_transaction(2)])
    yield bill_fixture("nonnumeric_highest_id", transactions=[payment_transaction(1, id="XYZ"),
                                                            payment_transaction(1)])
    yield bill_fixture("duplicate_still_rewrites", transactions=[payment_transaction(0),
                                                                payment_transaction(9_999_999_999_999_999)])


def generated_payment(rng, index):
    count = rng.randrange(5)
    balance = rng.choice([0, rng.randrange(-10**8, 10**8), rng.randrange(10**12)])
    accounts = [account(1, balance=balance), account(2, balance=rng.randrange(1, 10**7))]
    prior = [payment_transaction(n, card=card(rng.randrange(1, 3))) for n in rng.sample(range(1, 150), count)]
    return bill_fixture(f"generated_{index:02d}", confirmation=rng.choice((" ", "Y", "y", "n", "?")),
                        request=rng.choice((1, 1, 2, 3)), accounts=accounts, transactions=prior)


def transaction_add_fixture(name, *, request=None, transactions=(), action="SUBMIT"):
    draft = dict(account=account_id(1), card="", type="01", category="0005", source="PUBLIC",
                 description="Manual adjustment", amount="+00000123.45", original="2024-02-29",
                 processed="2026-01-20", merchant="000000017", name="Sample store", city="Sample city",
                 zip="12345", confirm="Y")
    draft.update(request or {})
    return name, dict(request=draft, action=action, transactions=list(transactions), xrefs=[xref(), xref(2)],
                      session=["DEMOUSER", "000000002", account_id(2), card(2), card(3)])


def add_previous(sequence, **fields):
    return payment_transaction(sequence, **(dict(original="2024-02-29 14:32:00.000000",
                                                 processed="2026-01-20 03:04:05.000000") | fields))


def transaction_add_edges():
    yield transaction_add_fixture("confirmed_empty_browse")
    yield transaction_add_fixture("card_route", request=dict(account="", card=card(2), confirm="y"))
    yield transaction_add_fixture("account_priority", request=dict(card=card(2)))
    yield transaction_add_fixture("invalid_account_masks_card", request=dict(account="A", card=card(2)))
    yield transaction_add_fixture("short_card", request=dict(account="", card="2"))
    yield transaction_add_fixture("missing_account_lookup", request=dict(account=account_id(8)))
    yield transaction_add_fixture("missing_card_lookup", request=dict(account="", card=card(8)))
    yield transaction_add_fixture("missing_both_keys", request=dict(account="", card=""))
    yield transaction_add_fixture("blank_confirmation", request=dict(confirm=""))
    yield transaction_add_fixture("negative_confirmation", request=dict(confirm="n"))
    yield transaction_add_fixture("invalid_confirmation", request=dict(confirm="?"))
    for field in ("type", "category", "source", "description", "amount", "original", "processed",
                  "merchant", "name", "city", "zip"):
        yield transaction_add_fixture(f"missing_{field}", request={field: ""})
    for field, broken in dict(type="0X", category="123 ", amount=" 00000123.45",
                              original="2024/02/29", processed="2026-1-020", merchant="01X").items():
        yield transaction_add_fixture(f"invalid_{field}", request={field: broken})
    yield transaction_add_fixture("signed_zero_normalizes", request=dict(amount="-00000000.00", confirm=""))
    yield transaction_add_fixture("negative_max", request=dict(amount="-99999999.99", merchant="999999999"))
    yield transaction_add_fixture("positive_max", request=dict(amount="+99999999.99"))
    yield transaction_add_fixture("missing_before_numeric", request=dict(type="XX", zip=""))
    yield transaction_add_fixture("invalid_processed_shape_masks_invalid_original",
                                  request=dict(original="2026-02-29", processed="2026/01/20"))
    yield transaction_add_fixture("invalid_original_calendar", request=dict(original="1900-02-29"))
    yield transaction_add_fixture("invalid_processed_calendar", request=dict(processed="2026-04-31"))
    yield transaction_add_fixture("year_zero", request=dict(original="0000-01-01"))
    yield transaction_add_fixture("invalid_month", request=dict(original="2024-13-01"))
    yield transaction_add_fixture("accepted_pre_lilian", request=dict(original="1582-10-14"))
    yield transaction_add_fixture("first_lilian", request=dict(original="1582-10-15"))
    yield transaction_add_fixture("last_lilian", request=dict(processed="9999-12-31"))
    yield transaction_add_fixture("wrap_new_id", transactions=[add_previous(9_999_999_999_999_999)])
    yield transaction_add_fixture("duplicate_wrap", transactions=[add_previous(0), add_previous(9_999_999_999_999_999)])
    yield transaction_add_fixture("nonnumeric_highest_id", transactions=[add_previous(2, id="XYZ")])
    yield transaction_add_fixture("copy_empty", action="COPY")
    yield transaction_add_fixture("copy_global_latest_without_writing", action="COPY", request=dict(confirm=""),
                                  transactions=[add_previous(2), add_previous(9, card=card(2), amount=-542)])
    yield transaction_add_fixture("copy_updates_requested_card_only", action="COPY",
                                  transactions=[add_previous(9, card=card(2), amount=-542)])
    yield transaction_add_fixture("copy_narrows_amount", action="COPY", transactions=[add_previous(9, amount=97_654_321_098)])
    yield transaction_add_fixture("copy_narrows_text", action="COPY", request=dict(confirm="N"),
                                  transactions=[add_previous(9, description="d" * 100, city="c" * 50, name="n" * 50)])


def generated_transaction_add(rng, index):
    request = dict(confirm=rng.choice(("Y", "Y", "y", "n", " ", "?")),
                   amount=f"{rng.choice(('+', '-'))}{rng.randrange(10**8):08d}.{rng.randrange(100):02d}",
                   original=rng.choice(("2024-02-29", "2025-02-28", "1582-10-14", "2025-02-29")),
                   account=rng.choice((account_id(1), account_id(2), "", account_id(8))),
                   card=rng.choice((card(1), card(2), "")))
    previous = [add_previous(n, card=card(rng.randrange(1, 3))) for n in rng.sample(range(1, 60), rng.randrange(5))]
    return transaction_add_fixture(f"generated_{index:02d}", request=request, transactions=previous,
                                   action=rng.choice(("SUBMIT", "SUBMIT", "SUBMIT", "COPY")))


def transaction_browse_fixture(name, *, action="SEARCH", reference="", first="", last="", page=0,
                               has_next=False, transactions=(), missing_file=False):
    return name, dict(action=action, reference=reference, transactions=list(transactions),
                      state=dict(first=first, last=last, page=page, has_next=has_next, selected=card(29)),
                      session=["DEMOUSER", "000000002", account_id(2), card(2)], missing_file=missing_file)


def transaction_browse_edges():
    transactions = [add_previous(i, amount=i * -151, description="A public fixture entry with extra detail")
                    for i in range(1, 26)]
    yield transaction_browse_fixture("empty_index")
    yield transaction_browse_fixture("missing_file", missing_file=True)
    yield transaction_browse_fixture("invalid_reference_empty_index", reference="bad", has_next=True, page=4)
    yield transaction_browse_fixture("invalid_reference_missing_file", reference="bad", missing_file=True,
                                     has_next=True, page=4)
    yield transaction_browse_fixture("search_first_page", transactions=transactions)
    yield transaction_browse_fixture("search_exact", reference=card(10), transactions=transactions)
    yield transaction_browse_fixture("search_beyond_last", reference=card(26), transactions=transactions, page=7)
    yield transaction_browse_fixture("search_nonnumeric", reference="AB-01", transactions=transactions, page=6)
    yield transaction_browse_fixture("search_short_numeric", reference="1", transactions=transactions, page=6)
    yield transaction_browse_fixture("search_between_keys", reference=card(1), transactions=transactions[1:])
    for length in (1, 9, 10, 11):
        yield transaction_browse_fixture(f"forward_boundary_{length}", transactions=transactions[:length])
    yield transaction_browse_fixture("advance", action="NEXT", page=1, last=card(10), has_next=True,
                                     transactions=transactions)
    yield transaction_browse_fixture("advance_short_retains_last", action="NEXT", page=2, first=card(11),
                                     last=card(20), has_next=True, transactions=transactions)
    yield transaction_browse_fixture("advance_empty", action="NEXT", page=3, last=card(25), has_next=True,
                                     transactions=transactions)
    yield transaction_browse_fixture("advance_empty_cursor", action="NEXT", page=3, has_next=True,
                                     transactions=transactions)
    yield transaction_browse_fixture("advance_missing_anchor_skips_successor", action="NEXT", page=1,
                                     last=card(10), has_next=True, transactions=transactions[:9]+transactions[10:])
    yield transaction_browse_fixture("advance_limit", action="NEXT", page=3, last=card(25),
                                     transactions=transactions)
    yield transaction_browse_fixture("page_number_wrap", action="NEXT", page=99_999_999, last=card(10),
                                     has_next=True, transactions=transactions)
    yield transaction_browse_fixture("previous_limit", action="PREVIOUS", page=1, first=card(1),
                                     transactions=transactions)
    yield transaction_browse_fixture("previous_lookahead", action="PREVIOUS", page=3, first=card(21),
                                     last=card(25), transactions=transactions)
    yield transaction_browse_fixture("previous_exact_ten", action="PREVIOUS", page=8, first=card(11),
                                     last=card(25), transactions=transactions)
    yield transaction_browse_fixture("previous_short_retains_page_and_first", action="PREVIOUS", page=3,
                                     first=card(5), last=card(14), transactions=transactions)
    yield transaction_browse_fixture("previous_empty", action="PREVIOUS", page=2, first=card(1),
                                     transactions=transactions)
    yield transaction_browse_fixture("alphanumeric_index_rows_and_wide_amount", transactions=[
        add_previous(1, id="TXN0000000000001", amount=-97_654_321_098),
        add_previous(4, id="TXN0000000000004", amount=97_654_321_098),
    ])


def generated_transaction_browse(rng, index):
    rows = [add_previous(i, amount=rng.randint(-10**10, 10**10)) for i in range(1, rng.randint(2, 39))]
    action = rng.choice(("SEARCH", "NEXT", "PREVIOUS"))
    return transaction_browse_fixture(f"generated_{index:02d}", action=action,
                                     reference=rng.choice(("", card(rng.randint(1, 45)), "non-numeric")),
                                     first=rng.choice(rows)["id"], last=rng.choice(rows)["id"],
                                     page=rng.randint(0, 5), has_next=rng.choice((False, True)), transactions=rows)


def transaction_view_fixture(name, *, reference="", selected=card(2), action="LOOKUP",
                             transactions=(), missing_file=False):
    return name, dict(action=action, reference=reference, transactions=list(transactions),
                      session=["DEMOUSER", "000000002", account_id(2), card(2), selected],
                      missing_file=missing_file)


def transaction_view_edges():
    rows = [add_previous(1), add_previous(2, card=card(2), amount=-542),
            add_previous(3, id="TXN-X", description="d"*100, city="c"*50, name="n"*50),
            add_previous(4, amount=97_654_321_098),
            add_previous(5, amount=-10_000_000_000)]
    yield transaction_view_fixture("blank_reference", transactions=rows)
    yield transaction_view_fixture("missing_file_blank_reference", missing_file=True)
    yield transaction_view_fixture("missing_file_request", reference=card(1), missing_file=True)
    yield transaction_view_fixture("empty_journal", reference=card(1))
    yield transaction_view_fixture("unknown_reference", reference=card(6), transactions=rows)
    yield transaction_view_fixture("exact_key", reference=card(1), transactions=rows)
    yield transaction_view_fixture("explicit_reference_wins", reference=card(5), transactions=rows)
    yield transaction_view_fixture("selected_reference", action="SELECT", reference=card(1), transactions=rows)
    yield transaction_view_fixture("selected_reference_missing", action="SELECT", selected=card(7), transactions=rows)
    yield transaction_view_fixture("alphanumeric_and_narrow_text", reference="TXN-X", transactions=rows)
    yield transaction_view_fixture("case_sensitive_reference", reference="txn-x", transactions=rows)
    yield transaction_view_fixture("wide_amount_narrow_response", reference=card(4), transactions=rows)


def generated_transaction_view(rng, index):
    rows = [add_previous(i, amount=rng.randint(-10**11+1, 10**11-1), merchant=rng.randrange(10**9))
            for i in range(1, rng.randint(1, 8))]
    return transaction_view_fixture(f"generated_{index:02d}", action=rng.choice(("LOOKUP", "SELECT")),
                                    reference=rng.choice(("", card(rng.randint(1, 8)), "abc123")),
                                    selected=card(rng.randint(1, 8)), transactions=rows)


def account_view_fixture(name, *, reference=1, accounts=None, xrefs=None, customers=None, missing_files=()):
    return name, dict(account=account_id(reference) if isinstance(reference, int) else reference,
                      accounts=[account()] if accounts is None else accounts,
                      xrefs=[xref()] if xrefs is None else xrefs,
                      customers=[statement_customer()] if customers is None else customers,
                      missing_files=list(missing_files),
                      session=["DEMOUSER", "000000008", account_id(8), card(8)])


def account_view_edges():
    yield account_view_fixture("blank", reference="")
    yield account_view_fixture("wildcard", reference="*")
    yield account_view_fixture("nonnumeric", reference="ABCDEFGHIJK")
    yield account_view_fixture("short_numeric", reference="1")
    yield account_view_fixture("zero", reference=0)
    yield account_view_fixture("found")
    yield account_view_fixture("no_cross_reference", reference=2)
    yield account_view_fixture("missing_cross_reference_file", missing_files=["XREFFILE"])
    yield account_view_fixture("missing_master_defaults_account", accounts=[])
    yield account_view_fixture("missing_customer_keeps_account", customers=[])
    yield account_view_fixture("missing_both_masters", accounts=[], customers=[])
    yield account_view_fixture("account_file_unavailable", missing_files=["ACCTFILE"])
    yield account_view_fixture("customer_file_unavailable", missing_files=["CUSTFILE"])
    yield account_view_fixture("customer_io_error_overrides_missing_account", accounts=[], missing_files=["CUSTFILE"])
    yield account_view_fixture("customer_miss_retains_account_io_error", customers=[], missing_files=["ACCTFILE"])
    yield account_view_fixture("later_customer_io_error_overrides_account_io_error", missing_files=["ACCTFILE","CUSTFILE"])
    yield account_view_fixture("cross_reference_has_distinct_card_number", xrefs=[xref(9, 1)],
                               customers=[statement_customer(9)])
    yield account_view_fixture("complete_response_widths",
                               accounts=[account(balance=-123456789012, limit=234567890123, cashLimit=99999999999,
                                                 credit=100000000000, debit=-100000000000, opened="2001-01-03",
                                                 reissued="2024-05-06", active="N")],
                               customers=[statement_customer(ssn=123456789, fico=911, birthDate="1980-01-01",
                                                             phone1="123456789012345", phone2="987654321098765",
                                                             zip="1234567890", eftAccount="0000000001", primary="Y",
                                                             governmentId="PUBLIC-FIXTURE")])


def generated_account_view(rng, index):
    accounts = [account(i, balance=rng.randint(-10**12+1,10**12-1), cashLimit=rng.randrange(10**12),
                        credit=rng.randrange(10**12), debit=-rng.randrange(10**12))
                for i in range(1, 5) if rng.choice((False, True, True))]
    customers = [statement_customer(i*2, ssn=rng.randrange(10**9), fico=rng.randrange(10**3))
                 for i in range(1, 5) if rng.choice((False, True, True))]
    xrefs = [xref(i*2, i) for i in range(1, 5) if rng.choice((False, True, True))]
    return account_view_fixture(f"generated_{index:02d}", reference=rng.choice((0,1,2,2,3,4,5,"?","")),
                                accounts=accounts, customers=customers, xrefs=xrefs)


def account_update_fixture(name, *, action="Review", request=None, account_change=None,
                           customer_change=None, missing_rows=(), missing_files=(), fail_write=" "):
    acct = account(1, balance=1200, limit=100000, cashLimit=20000, opened="2020-02-29",
                   expires="2028-02-29", reissued="2022-01-20", credit=300, debit=200,
                   zip="10001", group="STANDARD")
    cust = dict(customer=7, first="Jane", middle="Alice", last="Demo", address1="25 Main St",
                address2="Unit 2", address3="New York", state="NY", country="USA", zip="10001",
                phone1="(212)555-0100", phone2="(212)555-0101", ssn=123456789, governmentId="DEMO",
                birthDate="1980-03-03", eftAccount="0000000001", primary="Y", fico=650, filler="fixture")
    proposal = dict(id=acct["id"], active="Y", limit="1000.00", cashLimit="200.00", balance="12.00",
                    credit="3.00", debit="2.00", openedYear="2020", openedMonth="02", openedDay="29",
                    expiresYear="2028", expiresMonth="02", expiresDay="29", reissuedYear="2022",
                    reissuedMonth="01", reissuedDay="20", group="STANDARD", customer="000000007",
                    ssnArea="123", ssnGroup="45", ssnSerial="6789", birthDateYear="1980",
                    birthDateMonth="03", birthDateDay="03", fico="650", first="Jane", middle="Alice",
                    last="Demo", address1="25 Main St", address2="Unit 2", address3="New York", state="NY",
                    country="USA", zip="10001", phone1Area="212", phone1Prefix="555", phone1Line="0100",
                    phone2Area="212", phone2Prefix="555", phone2Line="0101", governmentId="DEMO",
                    eftAccount="0000000001", primary="Y")
    proposal.update(request or {})
    rows = dict(accounts=[acct | (account_change or {}), account(2)],
                customers=[cust | (customer_change or {}), dict(cust, customer=8)],
                xrefs=[dict(xref(9, 1), customer=7), dict(xref(8, 2), customer=8)])
    for name_ in missing_rows:
        rows[name_] = []
    return name, dict(action=action, request=proposal, before=[acct, cust], **rows,
                      session=("DEMOUSER", "000000077", "00000000033", "0000000000000088"),
                      missing_files=list(missing_files), fail_write=fail_write, work_date=20260120)


def account_update_edges():
    for name, reference in (("load", account_id(1)), ("blank", ""), ("wildcard", "*"),
                            ("zero", account_id(0)), ("nondigits", "not numeric"),
                            ("short_id", "1"), ("xref_missing", account_id(9))):
        yield account_update_fixture(name, action="Load", request=dict(id=reference))
    for name in ("accounts", "customers", "xrefs"):
        yield account_update_fixture(name + "_missing", action="Load", missing_rows=(name,))
    for dd in ("ACCTFILE", "CUSTFILE", "XREFFILE"):
        yield account_update_fixture(dd + "_failed", action="Load", missing_files=(dd,))
    yield account_update_fixture("account_miss_and_customer_io_error", action="Load",
                                 missing_rows=("accounts",), missing_files=("CUSTFILE",))
    yield account_update_fixture("unchanged")
    yield account_update_fixture("trim_case_fold", request=dict(first=" jAnE ", group=" standard "))
    yield account_update_fixture("valid_review", request=dict(credit="4.00"))
    yield account_update_fixture("saves_both_rows", action="Confirm",
                                 request=dict(credit="4.00", first="Alison", address2="Suite 15"))
    yield account_update_fixture("optional_fields", action="Confirm",
                                 request=dict(middle="", phone2Area="", phone2Prefix="", phone2Line=""))
    yield account_update_fixture("negative_amount", action="Confirm", request=dict(debit="-27.98"))
    yield account_update_fixture("money_with_grouping", action="Confirm", request=dict(credit="$1,243.28"))
    yield account_update_fixture("money_truncates_extra_fraction", action="Confirm", request=dict(credit="0.019"))
    for name, settings in (
        ("account_lock", dict(missing_rows=("accounts",))),
        ("customer_lock", dict(missing_rows=("customers",))),
        ("account_write_failure", dict(fail_write="A")),
        ("customer_write_rolls_back", dict(fail_write="C")),
        ("account_stale", dict(account_change=dict(balance=4200))),
        ("customer_stale", dict(customer_change=dict(last="Different"))),
        ("case_only_customer_reread", dict(customer_change=dict(first="JANE"))),
        ("different_phone_spacing", dict(customer_change=dict(phone1="(212)555 0100"))),
        ("account_address_is_not_compared", dict(account_change=dict(zip="89411"))),
    ):
        yield account_update_fixture(name, action="Confirm", request=dict(balance="17.50"), **settings)
    for name, changes in (
        ("status_required", dict(active="")), ("status_invalid", dict(active="Q", openedYear="")),
        ("status_zero", dict(active="0")), ("first_error_wins", dict(active="Q", fico="100", first="2")),
        ("year_required", dict(openedYear="")), ("year_letters", dict(openedYear="20AA")),
        ("year_century", dict(openedYear="1899")), ("month_required", dict(openedMonth="")),
        ("month_range", dict(openedMonth="13")), ("day_required", dict(openedDay="")),
        ("day_range", dict(openedDay="00")), ("month_length", dict(openedMonth="04", openedDay="31")),
        ("february_length", dict(openedDay="30")), ("leap_valid", dict(openedYear="2000")),
        ("leap_invalid", dict(openedYear="1900")), ("future_birth", dict(birthDateYear="2099")),
        ("today_birth", dict(birthDateYear="2026", birthDateMonth="01", birthDateDay="20")),
        ("money_required", dict(limit="")), ("money_invalid", dict(limit="no")),
        ("ssn_area_zero", dict(ssnArea="000")), ("ssn_area_reserved", dict(ssnArea="666")),
        ("ssn_group_nonnumeric", dict(ssnGroup="AA")), ("ssn_serial_zero", dict(ssnSerial="0000")),
        ("fico_low", dict(fico="299")), ("fico_min", dict(fico="300")),
        ("fico_max", dict(fico="850")), ("fico_high", dict(fico="851")),
        ("first_required", dict(first="")), ("middle_optional_blank", dict(middle="")),
        ("last_nonalpha", dict(last="D3mo")), ("address_required", dict(address1="")),
        ("state_unknown", dict(state="ZZ")), ("state_lowercase", dict(state="ny", credit="4.00")),
        ("zip_zero", dict(zip="00000")), ("zip_mismatch", dict(zip="90210")),
        ("city_nonalpha", dict(address3="NY2")), ("country_required", dict(country="")),
        ("phone_area_required", dict(phone1Area="")), ("phone_area_unlisted", dict(phone1Area="000")),
        ("phone_prefix_nonnumeric", dict(phone2Prefix="abc")), ("phone_line_zero", dict(phone2Line="0000")),
        ("phone_unlisted_area", dict(phone1Area="999")), ("phone_prefix_required", dict(phone1Prefix="")),
        ("phone_line_required", dict(phone2Line="")), ("eft_zero", dict(eftAccount="0000000000")),
        ("eft_nonnumeric", dict(eftAccount="000000000A")), ("primary_bad", dict(primary="0")),
    ):
        yield account_update_fixture(name, request=changes)


def generated_account_update(rng, index):
    changes = rng.choice((
        dict(credit=f"{rng.randint(-10000, 10000)}.25"),
        dict(openedDay=rng.choice(("01", "29", "30", "31"))),
        dict(fico=str(rng.randint(290, 860))),
        dict(state="CA", zip=str(rng.randrange(90000, 97000))),
        dict(active=rng.choice(("Y", "N", "X"))),
        dict(phone2Prefix=str(rng.randint(0, 999)).zfill(3)),
    ))
    action = rng.choice(("Confirm", "Review"))
    fail_write = rng.choice((" ", " ", "A", "C")) if action == "Confirm" else " "
    return account_update_fixture(f"generated_{index:02d}", action=action, request=changes, fail_write=fail_write)


def online_card_list_fixture(name, cards=(), *, action="Refresh", account="", card_filter="",
                             first="", last="", first_account=0, last_account=0, page=1,
                             has_next=False, missing_file=False):
    cursor = dict(firstCard=first, firstAccount=account_id(first_account),
                  lastCard=last, lastAccount=account_id(last_account), page=page, hasNext=has_next)
    return name, dict(cards=list(cards), action=action, account=account, card=card_filter,
                      cursor=cursor, session=("DEMOUSR1", "000000023"), missing_file=missing_file)


def online_card_list_edges():
    rows = [card_row(number, account=(number % 2) + 1, active="N" if number % 3 else "Y")
            for number in range(1, 17)]
    yield online_card_list_fixture("empty")
    yield online_card_list_fixture("empty_page_zero", page=0)
    yield online_card_list_fixture("one_card", rows[:1], page=0)
    yield online_card_list_fixture("exact_page", rows[:7])
    yield online_card_list_fixture("full_page_unfiltered_lookahead", rows[:8])
    yield online_card_list_fixture("unsorted_cards", rows[::-1])
    yield online_card_list_fixture("account_filter_lookahead_does_not_match", rows[:15], account=account_id(1))
    yield online_card_list_fixture("last_physical_card_does_not_match", rows[:6], account=account_id(2))
    yield online_card_list_fixture("exact_card", rows, card_filter=card(13))
    yield online_card_list_fixture("combined_filters", rows, card_filter=card(14), account=account_id(1))
    yield online_card_list_fixture("incompatible_filters", rows, card_filter=card(14), account=account_id(2))
    yield online_card_list_fixture("low_value_filters_are_absent", rows, account="\0" * 11, card_filter="\0" * 16)
    yield online_card_list_fixture("zero_filters_are_absent", rows, account="0" * 11, card_filter="0" * 16)
    yield online_card_list_fixture("invalid_account_valid_card", rows, account="0000000000X",
                                   card_filter=card(13))
    yield online_card_list_fixture("invalid_card_valid_account", rows, account=account_id(2), card_filter="1")
    yield online_card_list_fixture("account_error_wins", rows, account="A", card_filter="B", first=card(8),
                                   last=card(15), page=2, has_next=True)
    yield online_card_list_fixture("next_includes_saved_key", rows, action="Next", last=card(8),
                                   first=card(1), has_next=True)
    yield online_card_list_fixture("next_without_continuation", rows, action="Next", first=card(13),
                                   last=card(16), page=3)
    yield online_card_list_fixture("previous_full", rows, action="Previous", first=card(8), page=2, first_account=1)
    yield online_card_list_fixture("previous_short", rows, action="Previous", first=card(4), page=2, first_account=1)
    yield online_card_list_fixture("previous_with_filter", rows, action="Previous", first=card(16), page=2,
                                   first_account=1, account=account_id(2))
    yield online_card_list_fixture("previous_at_start", rows, action="Previous", first=card(1))
    yield online_card_list_fixture("previous_zero_becomes_one", rows, action="Previous", first=card(16), page=0)
    yield online_card_list_fixture("next_page_wraps_then_reads", rows, action="Next", last=card(8),
                                   page=9, has_next=True)
    yield online_card_list_fixture("next_page_wraps_empty", rows, action="Next", last=card(18),
                                   page=9, has_next=True)
    yield online_card_list_fixture("previous_empty", action="Previous", first=card(1), page=2)
    yield online_card_list_fixture("missing_card_file", missing_file=True)
    yield online_card_list_fixture("missing_card_file_during_previous", action="Previous", page=2,
                                   first=card(8), first_account=1, missing_file=True)
    yield online_card_list_fixture("non_numeric_stored_card", [card_row(1, card="X123".ljust(16))])


def generated_online_card_list(rng, index):
    keys = rng.sample(range(1, 38), rng.randrange(1, 34))
    rows = [card_row(key, account=rng.randrange(1, 4), active=rng.choice("YN ")) for key in keys]
    first, last = rng.choices(rows, k=2)
    return online_card_list_fixture(f"generated_{index:03d}", rows,
                                    action=rng.choice(("Refresh", "Next", "Previous")),
                                    account=rng.choice(("", "", account_id(1), account_id(2), "Z")),
                                    card_filter=rng.choice(("", "", "", rng.choice(rows)["card"], "0" * 16)),
                                    first=first["card"], last=last["card"],
                                    first_account=first["account"], last_account=last["account"],
                                    page=rng.randrange(10), has_next=rng.choice((False, True)))


def card_view_fixture(name, cards=(), *, account="", card_filter="", selected=False,
                      selected_account=1, selected_card=1, missing_file=False):
    return name, dict(cards=list(cards), account=account, card=card_filter, selected=selected,
                      selected_keys=[account_id(selected_account), card(selected_card)],
                      session=("DEMOUSR1", "000000024"), missing_file=missing_file)


def card_view_edges():
    rows = [card_row(1, account=1, name="Fifty characters " + "x" * 33, cvv=932, filler="legacy filler"),
            card_row(2, account=1, active="N", expires="2057X02!18"),
            card_row(3, account=3, active=" ", expires=" " * 10),
            card_row(4, card="0000000000000000")]
    yield card_view_fixture("no_input", rows)
    yield card_view_fixture("both_zero", rows, account="0" * 11, card_filter="0" * 16)
    yield card_view_fixture("raw_low_values", rows, account="\0" * 11, card_filter="\0" * 16)
    yield card_view_fixture("asterisk_placeholders", rows, account="*", card_filter="*")
    yield card_view_fixture("empty_account", rows, card_filter=card(1))
    yield card_view_fixture("empty_card", rows, account=account_id(1))
    yield card_view_fixture("both_invalid_account_error_wins", rows, account="1", card_filter="x" * 16)
    yield card_view_fixture("invalid_account_with_valid_card", rows, account="a" * 11, card_filter=card(1))
    yield card_view_fixture("invalid_card_with_valid_account", rows, account=account_id(1), card_filter="9")
    yield card_view_fixture("invalid_account_over_missing_card", rows, account="ABC", card_filter="*")
    yield card_view_fixture("missing_account_over_invalid_card", rows, account="*", card_filter="bad")
    yield card_view_fixture("exact_key_full_width", rows, account=account_id(1), card_filter=card(1))
    yield card_view_fixture("account_mismatch_still_finds_card", rows, account=account_id(999), card_filter=card(1))
    yield card_view_fixture("date_separators_are_not_parsed", rows, account=account_id(1), card_filter=card(2))
    yield card_view_fixture("blank_expiry_and_status", rows, account=account_id(3), card_filter=card(3))
    yield card_view_fixture("exact_key_not_found", rows, account=account_id(1), card_filter=card(5))
    yield card_view_fixture("valid_direct_input_empty_master", account=account_id(1), card_filter=card(1))
    yield card_view_fixture("selected_input_overrides_direct_fields", rows, account="x", card_filter="x",
                            selected=True, selected_account=4, selected_card=2)
    yield card_view_fixture("selected_zero_bypasses_direct_input_guard", rows, selected=True,
                            selected_account=0, selected_card=0)
    yield card_view_fixture("selected_card_not_found", rows, selected=True, selected_card=6)
    yield card_view_fixture("missing_master_ignored_for_invalid_input", missing_file=True)
    yield card_view_fixture("missing_master_valid_input", account=account_id(1), card_filter=card(1),
                            missing_file=True)
    yield card_view_fixture("selected_missing_master", selected=True, missing_file=True)


def generated_card_view(rng, index):
    rows = [card_row(key, account=rng.randrange(1, 10), active=rng.choice("YN "),
                     expires=f"{rng.randrange(2026, 2060)}-{rng.randrange(1, 13):02d}-02",
                     cvv=rng.randrange(1000), filler=f"synthetic {key}")
            for key in rng.sample(range(1, 12), rng.randrange(0, 11))]
    return card_view_fixture(f"generated_{index:03d}", rows,
                             account=rng.choice(("", account_id(rng.randrange(1, 10)), "*", "X")),
                             card_filter=rng.choice(("", card(rng.randrange(1, 12)), card(rng.randrange(1, 12)), "X")),
                             selected=rng.choice((False, True)), selected_account=rng.randrange(1, 10),
                             selected_card=rng.randrange(1, 13), missing_file=index % 19 == 0)


def card_update_fixture(label, *, action="Search", state=None, account=None, card_filter=None,
                        before=None, rows=None, edit=None, missing_file=False, fail_write=False):
    if before is None:
        before = card_row(1, cvv=123, name="Demo Cardholder", filler="synthetic before image")
    if rows is None:
        rows = [before, card_row(99, cvv=456, filler="other synthetic card")]
    proposal = dict(name="Updated Holder", active="N", day="01", month="02", year="2031")
    proposal.update(edit or {})
    if state is None:
        state = {"Review": "Details", "Confirm": "AwaitingConfirmation", "Cancel": "Invalid"}.get(action, "Unloaded")
    return label, dict(action=action, state=state, account=account_id(1) if account is None else account,
                       card=card(1) if card_filter is None else card_filter, before=before, cards=rows,
                       proposal=proposal, missing_file=missing_file, fail_write=fail_write,
                       session=["CARDUSR", "000000007"])


def card_update_edges():
    fixture = card_update_fixture
    yield fixture("direct_load")
    yield fixture("both_keys_missing", account="", card_filter="")
    yield fixture("masked_keys", account="*", card_filter="*")
    yield fixture("low_value_keys", account="\0" * 11, card_filter="\0" * 16)
    yield fixture("zero_keys", account="0" * 11, card_filter="0" * 16)
    yield fixture("invalid_account_precedes_card", account="bad", card_filter="bad")
    yield fixture("invalid_card", card_filter="bad")
    yield fixture("missing_account", account="")
    yield fixture("missing_card", card_filter="")
    yield fixture("card_lookup_ignores_account", account=account_id(2))
    yield fixture("missing_card_row", card_filter=card(2))
    yield fixture("unavailable_index", missing_file=True)
    yield fixture("trusted_selection", action="Select", account=account_id(2))
    yield fixture("trusted_selection_missing", action="Select", card_filter=card(2))
    yield fixture("cancel_discards_proposal", action="Cancel", edit={"name": "Rejected*"})
    yield fixture("review_valid", action="Review")
    yield fixture("review_same_insensitive", action="Review", edit={
        "name": "demo cardholder", "active": "y", "day": "01", "month": "01", "year": "2030"})
    yield fixture("review_required_name_first", action="Review", edit={"name": "*", "active": "X", "month": "99"})
    yield fixture("review_name_alpha", action="Review", edit={"name": "O'NEIL"})
    yield fixture("review_bad_status", action="Review", edit={"active": "n"})
    yield fixture("review_bad_month", action="Review", edit={"month": "13", "year": "0000"})
    yield fixture("review_nonnumeric_month", action="Review", edit={"month": "AA"})
    yield fixture("review_month_numeric_redefines", action="Review", edit={"month": "0A"})
    yield fixture("review_bad_year", action="Review", edit={"year": "2100"})
    yield fixture("review_year_range_lower", action="Review", edit={"year": "1950", "month": "01"})
    yield fixture("review_year_range_upper", action="Review", edit={"year": "2099", "month": "12"})
    yield fixture("review_day_unchecked", action="Review", edit={"day": "99"})
    yield fixture("review_pending", action="Review", state="AwaitingConfirmation")
    yield fixture("confirm_save", action="Confirm")
    yield fixture("confirm_after_review_only", action="Confirm", state="Details")
    yield fixture("confirm_again_after_blank_verification", action="Confirm",
                  before=card_row(1, cvv="   ", name="Updated Holder", expires="2031-02-01", active="N"),
                  edit={"name": "Another Holder"})
    yield fixture("confirm_remaps_account", action="Confirm", account=account_id(22))
    yield fixture("confirm_keeps_case_and_day", action="Confirm", edit={"name": "Mixed Case", "day": "99"})
    yield fixture("confirm_missing_lock_row", action="Confirm", rows=[card_row(99)])
    yield fixture("confirm_unavailable_lock", action="Confirm", missing_file=True)
    yield fixture("confirm_rewrite_rejected", action="Confirm", fail_write=True)
    for field, value in (("cvv", 471), ("name", "Different Holder"), ("expires", "2030-01-05"), ("active", "N"),
                         ("account", 23), ("expires", "2030/01/01"), ("name", "dEMO cARDHOLDER"),
                         ("filler", "unrelated filler")):
        row = card_row(1, **(dict(name="Demo Cardholder", cvv=123) | {field: value}))
        label = {"2030/01/01": "separators", "dEMO cARDHOLDER": "holder_case"}.get(value, field)
        yield fixture(f"confirm_changed_{label}", action="Confirm", rows=[row])


def generated_card_update(rng, index):
    phase = rng.choice(("Search", "Select", "Review", "Cancel", "Confirm"))
    before = card_row(1, cvv=rng.randrange(1, 1000), filler=f"fixture {index}")
    current = before.copy()
    if rng.randrange(6) == 0:
        current["active"] = "N"
    rows = [current, card_row(2, cvv=rng.randrange(1000))]
    account = rng.choice((account_id(1), account_id(2), "", "*", "invalid")) if phase == "Search" else account_id(1)
    card_filter = rng.choice((card(1), card(2), card(3), "", "missing")) if phase == "Search" else card(1)
    month = rng.choice(("01", "12", "13", "", "00"))
    year = rng.choice(("1949", "1950", "2099", "2100", "0000"))
    edit = dict(name=rng.choice(("Synthetic Holder", "Another Name", "Bad Name4")),
                active=rng.choice("YNn"), month=month, year=year) if phase == "Review" else None
    return card_update_fixture(f"generated_{index:03d}", action=phase, before=before, rows=rows,
                               account=account, card_filter=card_filter, edit=edit,
                               missing_file=index % 19 == 0, fail_write=index % 17 == 0)


def report_submission_fixture(name, **changes):
    fixture = dict(today="2024-02-20", custom="X", confirm="Y",
                   startMonth="02", startDay="01", startYear="2024",
                   endMonth="02", endDay="29", endYear="2024",
                   session=["REPORT01", "U", "000000010", "00000000011", "4000000000000012"])
    return name, fixture | changes


def report_submission_edges():
    edge = report_submission_fixture
    yield edge("no_selection", custom=" ")
    yield edge("low_selection", monthly="\0", yearly="\0", custom="\0")
    yield edge("monthly_beats_yearly_and_custom", monthly="?", yearly="1", startYear="")
    yield edge("yearly_beats_custom", yearly="N", startYear="")
    yield edge("monthly_non_leap_century", monthly="X", today="2100-02-14")
    yield edge("monthly_leap_century", monthly="X", today="2000-02-14")
    yield edge("monthly_december_rollover", monthly="X", today="2026-12-19")
    yield edge("monthly_thirty_days", monthly="X", today="2026-04-19")
    yield edge("confirm_monthly", monthly="X", confirm="")
    yield edge("confirm_yearly", yearly="X", confirm="\0")
    yield edge("confirm_custom", confirm="")
    yield edge("cancel_monthly", monthly="X", confirm="n")
    yield edge("cancel_custom", confirm="N")
    yield edge("confirm_lowercase", confirm="y")
    yield edge("confirm_bad", confirm="X")
    yield edge("confirm_controls", confirm="?")
    for field in ("startMonth", "startDay", "startYear", "endMonth", "endDay", "endYear"):
        yield edge(f"missing_{field}", **{field: ""})
    yield edge("missing_low_year", endYear="\0" * 4)
    yield edge("missing_precedes_bad_component", startMonth="99", endYear="")
    yield edge("start_month_bounds", startMonth="13")
    yield edge("start_day_bounds", startDay="32")
    yield edge("end_month_bounds", endMonth="13")
    yield edge("end_day_bounds", endDay="32")
    yield edge("component_bounds_precede_calendar", startYear="0000", endDay="32")
    yield edge("bad_start_beats_bad_end", startDay="00", endMonth="00")
    yield edge("start_non_leap", startDay="29", startYear="2100")
    yield edge("end_non_leap", endYear="2100")
    yield edge("day_thirty_one_in_april", endMonth="04", endDay="31")
    yield edge("custom_year_zero", startYear="0000")
    yield edge("historical_warn_allowed", startYear="1500", endYear="1500", endDay="28")
    yield edge("custom_reverse_range_allowed", startMonth="12", endDay="01")
    yield edge("legacy_single_digits", startMonth="2", startDay="1")
    yield edge("legacy_sign_and_currency", startMonth="$2", startDay="-1", startYear="2,24")
    yield edge("legacy_bad_number_to_zero", startYear="2#4")
    yield edge("legacy_decimal", startYear="24.9")
    yield edge("legacy_credit_suffix_ends_number", startYear="2CR4")
    yield edge("queue_reject_first_line", fail_at=1)
    yield edge("queue_reject_midstream", fail_at=10)
    yield edge("queue_reject_terminator", fail_at=17)
    yield edge("queue_accept_full_deck", fail_at=18)


def generated_report_submission(rng, index):
    year = rng.choice((1582, 1899, 1900, 1999, 2000, 2024, 2099, 2100, 2400))
    today = f"{max(year, 1601):04}-{rng.randint(1, 12):02}-15"
    start_month, end_month = (rng.randint(1, 12) for _ in range(2))
    start_day, end_day = (rng.randint(1, 31) for _ in range(2))
    return report_submission_fixture(
        f"generated_{index:03d}", today=today,
        monthly="X" if index % 9 == 0 else " ", yearly="x" if index % 7 == 0 else " ",
        startMonth=f"{start_month:02}", endMonth=f"{end_month:02}",
        startDay=f"{start_day:02}", endDay=f"{end_day:02}",
        startYear=f"{year:04}", endYear=f"{year:04}",
        confirm=rng.choice(("Y", "Y", "Y", "N", "?", " ")),
        fail_at=rng.randint(0, 18) if index % 4 == 0 else 0,
    )


def account_inquiry_fixture(name, *, rows=None, **changes):
    fixture = dict(function="INQA", account=account_id(1), queue="ACCOUNT.INPUT",
                   missing_file=False, accounts=[account()] if rows is None else rows)
    return name, fixture | changes


def account_inquiry_edges():
    edge = account_inquiry_fixture
    yield edge("found")
    yield edge("no_record", account=account_id(9))
    yield edge("file_empty", rows=[])
    yield edge("file_missing", missing_file=True)
    yield edge("invalid_request_overrides_missing_file", function="INQX", missing_file=True)
    yield edge("function_exact_case", function="inqa")
    yield edge("function_blank", function="")
    yield edge("zero_key", account=account_id(0))
    yield edge("blank_key", account="")
    yield edge("low_key", account="\0" * 11)
    yield edge("high_nonnumeric_key_reaches_lookup", account="0000000000X")
    yield edge("low_nonnumeric_key_rejected", account="000000000/9")
    yield edge("largest_key", account="99999999999", rows=[account(99_999_999_999, active="N")])
    yield edge("signed_display_limits", rows=[account(balance=-999_999_999_999, limit=-808,
                                                     cashLimit=990, credit=-1, debit=999_999_999_999)])
    yield edge("empty_dates_and_group", rows=[account(active="", opened="", expires="", reissued="", group="")])


def generated_account_inquiry(rng, index):
    rows = [account(n, balance=rng.randint(-999_999_999_999, 999_999_999_999),
                    credit=rng.randint(-99_999, 99_999), debit=rng.randint(-99_999, 99_999),
                    group=f"G{n}", filler=f"fixture{index}") for n in (1, 3, 4)]
    return account_inquiry_fixture(f"generated_{index:03d}", rows=rows,
                                   account=account_id(rng.randint(0, 5)),
                                   function="INQA" if index % 7 else "ERR!",
                                   missing_file=index % 13 == 0)


def system_date_edges():
    for name, timestamp in (
        ("midnight", "2027-01-01 00:00:00"),
        ("last_second_of_year", "2026-12-31 23:59:59"),
        ("leap_day", "2024-02-29 08:07:06"),
        ("single_digits", "2026-01-02 03:04:05"),
        ("last_second_of_leap_day", "2024-02-29 23:59:59"),
    ):
        yield name, dict(timestamp=timestamp, message="")
    yield "arbitrary_request", dict(timestamp="2026-01-02 03:04:05", message="NOT-A-COMMAND 99999999999")


def generated_system_date(rng, index):
    day = f"{rng.randint(1970, 2099):04}-{rng.randint(1, 12):02}-{rng.randint(1, 28):02}"
    time = f"{rng.randint(0, 23):02}:{rng.randint(0, 59):02}:{rng.randint(0, 59):02}"
    return f"generated_{index:03d}", dict(timestamp=f"{day} {time}", message=f"fixture {index}")



def date_validation_edges():
    dashed, compact = "YYYY-MM-DD", "YYYYMMDD"
    for name, date, mask in (
        ("valid_dashed", "2026-01-20", dashed), ("valid_compact", "20260120", compact),
        ("leap_day", "2024-02-29", dashed), ("century_not_leap", "1900-02-29", dashed),
        ("fourth_century_leap", "2000-02-29", dashed), ("year_2100_not_leap", "21000229", compact),
        ("april_31", "2026-04-31", dashed), ("day_zero", "2026-05-00", dashed), ("day_32", "2026-01-32", dashed),
        ("month_zero", "2026-00-10", dashed), ("month_13", "20261310", compact),
        ("year_zero", "0000-06-15", dashed), ("year_zero_bad_month", "00001315", compact),
        ("before_gregorian", "1582-10-14", dashed), ("gregorian_start", "1582-10-15", dashed),
        ("year_1", "0001-01-01", dashed), ("year_1600_leap", "16000229", compact), ("year_1500_pre_range", "1500-03-01", dashed),
        ("nonnumeric_year", "20X6-01-20", dashed), ("wrong_separator", "2026/01/20", dashed),
        ("blank_date", "", dashed), ("compact_letters", "2026O120", compact),
        ("bad_mask", "01/20/2026", "MM/DD/YYYY"), ("blank_mask", "2026-01-20", ""),
        ("compact_with_tail", "20260120", "YYYYMMDDxx"), ("dashed_text_compact_mask", "2026-01-2", compact),
        ("lowercase_mask", "2026-01-20", "yyyy-mm-dd"), ("day_30_february", "20260230", compact),
        ("december_31", "2026-12-31", dashed), ("invalid_day_before_range", "1500-02-30", dashed),
    ):
        yield name, dict(date=date, mask=mask)


def wait_edges():
    for name, parm in (
        ("right_justified", "00000100\n"), ("left_justified", "100\n"), ("empty_line", "\n"), ("no_input", ""),
        ("one", "00000001\n"), ("maximum", "99999999\n"), ("leading_spaces", "     100\n"),
        ("embedded_space", "0000 100\n"), ("nine_digits", "123456789\n"), ("second_line_ignored", "00000050\n00000099\n"),
        ("letter", "0000010A\n"), ("word", "WAIT\n"), ("minus", "-100\n"), ("plus", "+5\n"), ("decimal", "1.5\n"),
        ("zero", "00000000\n"), ("no_newline", "00000250"), ("tab", "\t0000100\n"),
        ("waitstep_jcl", "00003600      VALUE IN CENTISECONDS\n"), ("comma", "1,234\n"), ("two_points", "1.2.3\n"),
        ("trailing_sign", "5-\n"), ("sign_only", "+\n"),
    ):
        yield name, dict(parm=parm)


def generated_wait(rng, index):
    width = rng.randint(0, 10)
    alphabet = "0123456789" if index % 3 else "0123456789 ABCabc+-."
    text = "".join(rng.choice(alphabet) for _ in range(width))
    if index % 4 == 0:
        text = text.rjust(8, "0")[:8]
    return f"generated_{index:03d}", dict(parm=text + ("\n" if index % 5 else ""))


def generated_date_validation(rng, index):
    year, month, day = rng.choice((0, 1, 1500, 1582, 1600, 1900, 2000, 2024, 2026, 2100, 9999)), rng.randint(0, 13), rng.randint(0, 32)
    mask = rng.choice(("YYYY-MM-DD", "YYYYMMDD", "YYYYMMDD", "YYYY-MM-DD", "DD/MM/YYYY"))
    date = f"{year:04d}-{month:02d}-{day:02d}" if mask == "YYYY-MM-DD" else f"{year:04d}{month:02d}{day:02d}"
    if index % 11 == 0:
        date = date[:3] + rng.choice("Ab -/") + date[4:]
    return f"generated_{index:03d}", dict(date=date, mask=mask)


def sign_on_fixture(name, user="demo", password="phrase", *, rows=None, missing_file=False):
    if rows is None:
        rows = [dict(userId="DEMO", password="PHRASE", userType="U", firstName="Demo",
                     lastName="Fixture", filler="retained")]
    return name, dict(submission=dict(userId=user, password=password), users=rows,
                      missing_file=missing_file)


def sign_on_edges():
    yield sign_on_fixture("regular_casefold")
    yield sign_on_fixture("admin_casefold", rows=[dict(userId="DEMO", password="PHRASE", userType="A")])
    yield sign_on_fixture("unknown_type_routes_to_regular", rows=[
        dict(userId="DEMO", password="PHRASE", userType="?")])
    yield sign_on_fixture("both_blank", "", "")
    yield sign_on_fixture("low_user", "\0" * 8)
    yield sign_on_fixture("blank_password", password="")
    yield sign_on_fixture("low_password", password="\0" * 8)
    yield sign_on_fixture("mixed_low_password", password="\0A")
    yield sign_on_fixture("exact_leading_space", " demo")
    yield sign_on_fixture("wrong_password", password="phrase!")
    yield sign_on_fixture("stored_lowercase_is_exact", rows=[dict(userId="DEMO", password="phrase")])
    yield sign_on_fixture("missing_user", "other")
    yield sign_on_fixture("empty_index", rows=[])
    yield sign_on_fixture("missing_index", missing_file=True)
    yield sign_on_fixture("missing_password_precedes_missing_index", password="", missing_file=True)


def generated_sign_on(rng, index):
    suffix = rng.randrange(1000)
    user = f"u{suffix:03}"
    password = f"Pa{rng.randrange(10000):04}"
    rows = [dict(userId=user.upper(), password=password.upper(), userType=rng.choice(("A", "U", "?")),
                 filler=f"fixture {index}"),
            dict(userId="OTHER", password="UNUSED", userType="A", lastName="Other")]
    return sign_on_fixture(f"generated_{index:03d}", user if index % 7 else "absent",
                           password if index % 3 else "other", rows=rows,
                           missing_file=index % 19 == 0)


def user_browse_fixture(name, count=24, **changes):
    rows = [dict(userId=f"USR{n:05}", firstName=f"First {n}", lastName=f"Last {n}",
                 password="FIXTURE", userType="A" if n % 4 == 0 else "U")
            for n in range(1, count + 1)]
    request = dict(action="S", search="", selectionCode="", selectedUser="",
                   first="", last="", next="N", page=0)
    missing = changes.pop("missing_file", False)
    return name, dict(request=request | changes, missing_file=missing, users=rows)


def user_browse_edges():
    fixture = user_browse_fixture
    yield fixture("first_of_three_pages")
    yield fixture("exactly_ten", 10)
    yield fixture("short_first_page", 6)
    yield fixture("empty", 0)
    yield fixture("missing", missing_file=True)
    yield fixture("case_sensitive_search", search="usr00001")
    yield fixture("seek_exact", search="USR00010")
    yield fixture("seek_gap", search="USR0000A")
    yield fixture("next_full", action="N", last="USR00010", page=1, next="Y")
    yield fixture("next_partial", action="N", last="USR00020", page=2, next="Y")
    yield fixture("next_anchor_after_file", action="N", last="USR00025", page=3, next="Y")
    yield fixture("next_prior_boundary", action="N", last="USR00024", page=3)
    yield fixture("next_anchor_missing", action="N", last="USR0000A", page=1, next="Y")
    yield fixture("next_wrap", action="N", last="USR00010", page=99999999, next="Y")
    yield fixture("reverse_full_with_more", action="P", first="USR00021", page=3)
    yield fixture("reverse_full_reaches_top", action="P", first="USR00011", page=2)
    yield fixture("reverse_partial", action="P", first="USR00004", page=2)
    yield fixture("reverse_first_page", action="P", page=1)
    yield fixture("reverse_stale_anchor", action="P", first="USR0000A", page=2)
    yield fixture("update_selection", selectionCode="u", selectedUser="USR00011", page=2)
    yield fixture("delete_selection", selectionCode="d", selectedUser="USR00011", page=2)
    yield fixture("invalid_selection_full", selectionCode="?", selectedUser="USR00011")
    yield fixture("invalid_selection_short", 4, selectionCode="?", selectedUser="USR00001")
    yield fixture("selection_without_id", selectionCode="U")


def generated_user_browse(rng, index):
    count = rng.randrange(1, 28)
    anchor = f"USR{rng.randrange(1, count + 2):05}"
    return user_browse_fixture(f"generated_{index:03d}", count,
                               action=rng.choice(("S", "N", "P")),
                               search=anchor, first=anchor, last=anchor,
                               page=rng.randrange(0, 5), next=rng.choice(("N", "Y")))


def user_add_fixture(name, *, users=None, fail_write=False, missing_file=False, **changes):
    user = dict(userId="NewUser", firstName="Case Sensitive", lastName="Sample",
                password="MixPass", userType="U")
    return name, dict(submission=user | changes, users=[] if users is None else users,
                      fail_write=fail_write, missing_file=missing_file)


def user_add_edges():
    case = user_add_fixture
    yield case("insert_empty_index")
    yield case("duplicate_exact_key", users=[dict(userId="NewUser", password="ORIGINAL", filler="preserved")])
    yield case("existing_key_differs_by_case", users=[dict(userId="NEWUSER", password="ORIGINAL")])
    yield case("retain_user_type", userType="?")
    yield case("embedded_space_in_message", userId="NEW USER")
    yield case("leading_space_in_message", userId=" NEW")
    yield case("blank_first_name_precedes_other_fields", firstName="", lastName="", userId="")
    yield case("blank_last_name", lastName="")
    yield case("blank_user_id", userId="")
    yield case("blank_password", password="")
    yield case("blank_user_type", userType="")
    yield case("low_value_first_name", firstName="\0" * 20)
    yield case("low_value_user_id", userId="\0" * 8)
    yield case("low_value_password", password="\0" * 8)
    yield case("low_value_user_type", userType="\0")
    yield case("missing_index", missing_file=True)
    yield case("validation_precedes_missing_index", firstName="", missing_file=True)
    yield case("write_failure", fail_write=True, userId="REJECT",
               users=[dict(userId="OTHER", password="ORIGINAL", filler="preserved")])


def generated_user_add(rng, index):
    key = f"u{rng.randrange(1000000):06}"
    rows = [dict(userId="EXISTING", password="UNCHANGD", userType="A", filler=f"fixture {index}")]
    if index % 3 == 0:
        rows.append(dict(userId=key, lastName="Second", password="STARTING"))
    return user_add_fixture(f"generated_{index:03d}", userId=key, users=rows,
                            userType=rng.choice(("A", "U", "X")),
                            lastName="" if index % 11 == 0 else f"Personal {index}")

def user_update_fixture(name, *, save=True, users=None, **options):
    if users is None:
        users = [dict(userId="NewUser", firstName="Case Sensitive", lastName="Sample",
                      password="MixPass", userType="U", filler="retain this filler")]
    label, payload = user_add_fixture(name, users=users, **options)
    return label, payload | {"save": save}


def user_update_edges():
    case = user_update_fixture
    yield case("lookup_existing", save=False, firstName="Request only")
    yield case("lookup_missing", save=False, users=[])
    yield case("lookup_unavailable", save=False, missing_file=True)
    yield case("lookup_missing_input_preserves_profile", save=False, userId="")
    yield case("lookup_low_key", save=False, userId="\0" * 8)
    yield case("lookup_case_sensitive", save=False, userId="NEWUSER")
    yield case("save_unchanged")
    yield case("save_first_name", firstName="Changed")
    yield case("save_last_name", lastName="Changed")
    yield case("save_password", password="CHANGED")
    yield case("save_other_user_type", userType="?")
    yield case("save_missing_user", userId="MISSING")
    yield case("save_unavailable", missing_file=True)
    yield case("save_id_validation_priority", userId="", firstName="", missing_file=True)
    yield case("save_blank_first", firstName="", lastName="")
    yield case("save_blank_last", lastName="")
    yield case("save_low_password", password="\0" * 8)
    yield case("save_blank_type", userType="")
    yield case("save_failed", firstName="Disallowed fixture", fail_write=True)
    yield case("save_embedded_key_space", userId="A USER", users=[dict(userId="A USER")])
    yield case("save_leading_key_space", userId=" USER", users=[dict(userId=" USER")])


def generated_user_update(rng, index):
    key = f"u{rng.randrange(1000000):06}"
    rows = [dict(userId="OTHER", filler="independent row")]
    if index % 3:
        rows.append(dict(userId=key, firstName="Old", lastName="Old name", password="OLDPASS",
                         userType="A", filler=f"fixture {index}"))
    return user_update_fixture(f"generated_{index:03d}", save=index % 4 != 0,
                               users=rows, userId=key, firstName=f"Profile {index}",
                               userType=rng.choice(("A", "U", "x")))


def user_delete_fixture(name, *, delete=True, **options):
    label, payload = user_update_fixture(name, **options)
    del payload["save"]
    return label, payload | {"delete": delete}


def user_delete_edges():
    case = user_delete_fixture
    yield case("lookup_existing", delete=False)
    yield case("lookup_missing", delete=False, users=[])
    yield case("lookup_unavailable", delete=False, missing_file=True)
    yield case("lookup_blank_key", delete=False, userId="")
    yield case("lookup_low_key", delete=False, userId="\0" * 8)
    yield case("delete_existing")
    yield case("delete_exact_case", userId="NEWUSER")
    yield case("delete_missing", users=[])
    yield case("delete_unavailable", missing_file=True)
    yield case("delete_blank_key", userId="")
    yield case("delete_low_key", userId="\0" * 8)
    yield case("delete_embedded_key_space", userId="A USER", users=[dict(userId="A USER")])
    yield case("delete_leading_key_space", userId=" USER", users=[dict(userId=" USER")])
    yield case("delete_failed", userId="BlockMe", users=[dict(userId="BlockMe")], fail_write=True)


def generated_user_delete(rng, index):
    key = f"u{rng.randrange(1000000):06}"
    rows = [dict(userId="OTHER", filler="independent row")]
    if index % 3:
        rows.append(dict(userId=key, firstName="Old", lastName=f"Profile {index}",
                         userType=rng.choice(("A", "U", "x")), filler=f"fixture {index}"))
    return user_delete_fixture(f"generated_{index:03d}", delete=index % 4 != 0, users=rows, userId=key)


def menu_fixture(name, option, *, installed=True, user_type="U"):
    return name, dict(option=option, installed=installed, user_type=user_type)


def standard_menu_edges():
    for option in range(1, 12):
        yield menu_fixture(f"option_{option:02d}", f"{option:02d}")
    yield menu_fixture("missing_authorization_program", "11", installed=False)
    yield menu_fixture("other_program_ignores_authorization", "10", installed=False)
    yield menu_fixture("right_justify_single_digit", "4 ")
    yield menu_fixture("leading_space", " 4")
    yield menu_fixture("zero", "00")
    yield menu_fixture("blank", "")
    yield menu_fixture("above_range", "12")
    yield menu_fixture("far_above_range", "99")
    yield menu_fixture("non_numeric", "A2")
    yield menu_fixture("non_numeric_suffix", "2A")
    yield menu_fixture("signed_option", "-1")
    yield menu_fixture("comma_prefix", ",1")
    yield menu_fixture("tab_prefix", "\t1")
    yield menu_fixture("decimal_prefix", ".1")
    yield menu_fixture("low_value", "\0\0")
    yield menu_fixture("admin_uses_standard_menu", "11", user_type="A")
    yield menu_fixture("unknown_role", "06", user_type="?")


def generated_standard_menu(rng, index):
    option = rng.choice((" 1", "1 ", "01", "04", "  ", "A3", "11", "12", "20"))
    return menu_fixture(f"generated_{index:03d}", option, installed=bool(index % 2),
                        user_type=rng.choice(("U", "A", "?", "u")))


def admin_menu_edges():
    for option in range(1, 7):
        yield menu_fixture(f"option_{option:02d}", f"{option:02d}", user_type="A")
    yield menu_fixture("lower_bound", "00", user_type="A")
    yield menu_fixture("upper_bound", "07", user_type="A")
    yield menu_fixture("blank", "", user_type="A")
    yield menu_fixture("nonnumeric_prefix", "A2", user_type="A")
    yield menu_fixture("nonnumeric_suffix", "2A", user_type="A")
    yield menu_fixture("right_justify_single_digit", "4 ", user_type="A")
    yield menu_fixture("low_values", "\0\0", user_type="A")
    yield menu_fixture("regular_user_reaching_admin_menu", "04")
    yield menu_fixture("unknown_role", "05", user_type="?")
    yield menu_fixture("installation_flag_ignored", "06", installed=False, user_type="A")


def generated_admin_menu(rng, index):
    return menu_fixture(f"generated_{index:03d}", rng.choice(("00", " 1", "1 ", "06", "07", "22", "3X")),
                        user_type=rng.choice(("A", "U", "?", "a")))


def yyddd(today, days_back):
    day = date.fromisoformat(today) - timedelta(days=days_back)
    return (day.year % 100) * 1000 + day.timetuple().tm_yday


def pending_detail(today, days_back, second, approved=True, cents=1000, **fields):
    return dict(date9c=99999 - yyddd(today, days_back), time9c=999999999 - second, respCode="00" if approved else "05",
                amount=cents, approvedAmount=cents if approved else 0, card="4111111111111111", authType="SALE",
                messageType="0100", source="POS", authId=f"{second % 1000000:06d}", reason="0000" if approved else "4100",
                merchantName="CORNER STORE", city="SPRINGFIELD", state="IL", zip="62701") | fields


def pending_summary(account, details=(), approved=None, declined=None, **fields):
    approved_details = [d for d in details if d["respCode"] == "00"]
    return dict(account=account, customer=account % 1000000000, accountStatus="A0",
                creditLimit=500000, cashLimit=100000, creditBalance=sum(d["approvedAmount"] for d in details),
                approvedCount=len(approved_details) if approved is None else approved,
                declinedCount=len(details) - len(approved_details) if declined is None else declined,
                approvedAmount=sum(d["approvedAmount"] for d in approved_details),
                declinedAmount=sum(d["amount"] for d in details if d["respCode"] != "00"),
                details=list(details)) | fields


UNLOAD_TODAY = "2026-03-14"


def unload_edges():
    t, d, s = UNLOAD_TODAY, pending_detail, pending_summary
    yield "empty_database", dict(today=t, database=[])
    yield "summary_without_details", dict(today=t, database=[s(10000000001)])
    yield "summary_with_details", dict(today=t, database=[s(10000000001, [d(t, 1, 5), d(t, 0, 9, False), d(t, 3, 1)])])
    yield "summaries_out_of_order", dict(today=t, database=[s(30), s(10, [d(t, 2, 2)]), s(20, [d(t, 1, 1)])])
    yield "details_same_day", dict(today=t, database=[s(7, [d(t, 0, 50), d(t, 0, 10), d(t, 0, 30)])])
    yield "non_numeric_account", dict(today=t, database=[s(1, [d(t, 1, 1)]), s(0, [d(t, 2, 2)], accountRaw="0000000002ac"),
                                                       s(3, [d(t, 3, 3)])])
    yield "unsigned_sign_account", dict(today=t, database=[s(0, [d(t, 1, 1)], accountRaw="00000000500f")])
    yield "invalid_sign_account", dict(today=t, database=[s(0, [d(t, 1, 1)], accountRaw="00000000600a"), s(5)])
    yield "negative_account", dict(today=t, database=[s(-42, [d(t, 1, 1)]), s(42, [d(t, 2, 2)])])
    yield "zero_and_maximum_accounts", dict(today=t, database=[s(99999999999, [d(t, 1, 1)]), s(0, [d(t, 2, 2)])])
    yield "garbage_text_fields", dict(today=t, database=[s(8, [d(t, 1, 1, merchantName="\x00\xff NAME", city="\t")],
                                                         authStatus="\x01", accountStatus="ZZ\x00")])
    yield "all_summaries_skipped", dict(today=t, database=[s(0, [d(t, 1, 1)], accountRaw="ffffffffffff"),
                                                         s(0, [], accountRaw="404040404040")])
    yield "many_summaries", dict(today=t, database=[s(n * 1111, [d(t, k, n * 10 + k) for k in range(n % 4)]) for n in range(1, 13)])


def generated_unload(rng, index):
    today = rng.choice(("2026-01-02", "2026-03-14", "2026-12-31"))
    database = []
    for _ in range(rng.randint(0, 7)):
        details = [pending_detail(today, rng.randint(0, 40), rng.randint(0, 86399), rng.random() < 0.7, rng.randint(1, 900000))
                   for _ in range(rng.randint(0, 5))]
        summary = pending_summary(rng.randint(1, 10 ** 11 - 1), details)
        if rng.random() < 0.12:
            summary["accountRaw"] = rng.choice(("0000000001ac", "00000000020f", "a00000000001", "00000000003b", "000000000000"))
        database.append(summary)
    return f"generated_{index:03d}", dict(today=today, database=database)


LOAD_TODAY = "2026-02-27"


def load_edges():
    t, d, s = LOAD_TODAY, pending_detail, pending_summary

    def child(root, days_back, second, **fields):
        return dict(d(t, days_back, second), **({"rootRaw": root} if isinstance(root, str) else {"root": root}), **fields)

    yield "empty_files", dict(today=t, database=[], roots=[], children=[])
    yield "summaries_only", dict(today=t, database=[], roots=[s(20), s(10)], children=[])
    yield "summary_and_details", dict(today=t, database=[], roots=[s(10)], children=[child(10, 1, 1), child(10, 2, 2)])
    yield "summary_already_in_database", dict(today=t, database=[s(10, [d(t, 5, 5)])], roots=[s(10, creditLimit=1)],
                                              children=[child(10, 1, 1)])
    yield "duplicate_summary_in_file", dict(today=t, database=[], roots=[s(10), s(10, customer=7)], children=[])
    yield "detail_already_in_database", dict(today=t, database=[s(10, [d(t, 1, 1)])], roots=[],
                                             children=[child(10, 1, 1, merchantName="CHANGED")])
    yield "duplicate_detail_in_file", dict(today=t, database=[], roots=[s(10)], children=[child(10, 1, 1), child(10, 1, 1, amount=5)])
    yield "detail_without_summary", dict(today=t, database=[s(10)], roots=[], children=[child(99, 1, 1), child(10, 2, 2)])
    yield "detail_key_not_numeric", dict(today=t, database=[s(10)], roots=[], children=[child("0000000010ac", 1, 1), child(10, 2, 2)])
    yield "detail_unsigned_key", dict(today=t, database=[s(10)], roots=[s(0, accountRaw="00000000500f")],
                                      children=[child("00000000010f", 1, 1), child("00000000500f", 2, 2)])
    yield "summary_key_not_numeric", dict(today=t, database=[], roots=[s(0, accountRaw="0000000077ac")],
                                          children=[child("0000000077ac", 1, 1)])
    yield "details_reverse_order", dict(today=t, database=[], roots=[s(10)], children=[child(10, k, 100 - k) for k in range(5)])
    yield "details_for_several_summaries", dict(today=t, database=[s(30)], roots=[s(10), s(20)],
                                                children=[child(20, 1, 1), child(30, 1, 1), child(10, 1, 1), child(40, 1, 1)])
    yield "unloaded_layout_round_trip", dict(today=t, database=[], roots=[s(99999999999), s(1)],
                                             children=[child(1, 0, 0), child(99999999999, 9, 86399)])


def generated_load(rng, index):
    today, accounts = LOAD_TODAY, [rng.randint(1, 10 ** 11 - 1) for _ in range(5)]

    def detail():
        return pending_detail(today, rng.randint(0, 9), rng.randint(0, 20), rng.random() < 0.7, rng.randint(1, 50000))

    database = [pending_summary(a, [detail() for _ in range(rng.randint(0, 2))]) for a in accounts if rng.random() < 0.3]
    roots = [pending_summary(rng.choice(accounts)) for _ in range(rng.randint(0, 5))]
    children = []
    for _ in range(rng.randint(0, 8)):
        item = dict(detail(), root=rng.choice(accounts))
        if rng.random() < 0.1:
            del item["root"]
            item["rootRaw"] = rng.choice(("0000000001ac", "ffffffffffff"))
        children.append(item)
    return f"generated_{index:03d}", dict(today=today, database=database, roots=roots, children=children)


PURGE_TODAY = "2026-06-15"


def purge_edges():
    t, d, s = PURGE_TODAY, pending_detail, pending_summary
    kept = s(10, [d(t, 1, 1), d(t, 2, 2, False)], approved=3)
    yield "nothing_expired", dict(today=t, parm="05,00010,00010,N\n", database=[kept, s(20, [d(t, 0, 3)], approved=2)])
    yield "empty_database", dict(today=t, parm="05,00010,00010,N\n", database=[])
    yield "jcl_parameters_purge_everything", dict(today=t, parm="00,00001,00001,Y\n",
                                                  database=[s(10, [d(t, 0, 1), d(t, 3, 2, False)]), s(20, [d(t, 9, 3)])])
    yield "expired_declined_only", dict(today=t, parm="05,00010,00010,N\n",
                                        database=[s(10, [d(t, 9, 1, False), d(t, 1, 2)], approved=1)])
    yield "expired_approved_summary_kept", dict(today=t, parm="05,00010,00010,Y\n",
                                                database=[s(10, [d(t, 6, 1), d(t, 1, 2)], approved=2)])
    yield "approved_count_reaches_zero", dict(today=t, parm="05,00010,00010,Y\n",
                                              database=[kept, s(20, [d(t, 6, 1), d(t, 7, 2, False), d(t, 1, 3)], approved=1),
                                                        s(30, [d(t, 9, 4)])])
    yield "declined_count_not_checked", dict(today=t, parm="05,00010,00010,N\n", database=[s(10, [d(t, 1, 1, False)], approved=0)])
    yield "summary_without_details_zero", dict(today=t, parm="05,00010,00010,N\n", database=[kept, s(20, approved=0)])
    yield "age_equals_expiry", dict(today=t, parm="03,00010,00010,N\n", database=[s(10, [d(t, 3, 1), d(t, 2, 2)], approved=5)])
    yield "expiry_not_numeric", dict(today=t, parm="AB,00010,00010,N\n", database=[s(10, [d(t, 5, 1), d(t, 4, 2)], approved=5)])
    yield "expiry_blank", dict(today=t, parm="  ,     ,     , \n", database=[s(10, [d(t, 6, 1), d(t, 4, 2)], approved=5)])
    yield "short_parameter_line", dict(today=t, parm="7\n", database=[s(10, [d(t, 8, 1), d(t, 69, 2)], approved=5)])
    yield "parameter_without_newline", dict(today=t, parm="02,00010,00010,Y", database=[s(10, [d(t, 2, 1)], approved=5)])
    yield "future_dated_detail", dict(today=t, parm="00,00010,00010,N\n", database=[s(10, [d(t, -3, 1), d(t, 0, 2)], approved=5)])
    yield "year_boundary_counts_yyddd", dict(today="2027-01-02", parm="05,00010,00010,N\n",
                                             database=[s(10, [d("2027-01-02", 2, 1), d("2027-01-02", 1, 2)], approved=5)])
    yield "ten_thousand_day_wrap", dict(today="2026-01-20", parm="05,00010,00010,N\n",
                                        database=[s(10, [dict(d("2026-01-20", 0, 1), date9c=99999 - 16018)], approved=5)])
    yield "report_every_checkpoint", dict(today=t, parm="05,00010,    1,N\n", database=[kept])
    yield "report_zero_text", dict(today=t, parm="05,00010,00000,N\n", database=[kept])
    yield "report_one_text", dict(today=t, parm="05,00010,00001,N\n", database=[kept])
    yield "report_default_low_values", dict(today=t, parm="05,00010,\0\0\0\0\0,N\n", database=[kept])
    yield "frequency_spaces_first_summary_deleted", dict(today=t, parm="05,    1,    1,Y\n", database=[s(10, approved=0), kept])
    yield "debug_lowercase", dict(today=t, parm="05,00010,00010,y\n", database=[kept])
    yield "negative_account_delete", dict(today=t, parm="05,00010,00010,Y\n", database=[s(-77, [d(t, 8, 1)], approved=1)])


def generated_purge(rng, index):
    today = rng.choice(("2026-06-15", "2026-01-03", "2026-12-30"))
    database = []
    for _ in range(rng.randint(0, 6)):
        details = [pending_detail(today, rng.randint(-2, 12), rng.randint(0, 86399), rng.random() < 0.75, rng.randint(1, 200000))
                   for _ in range(rng.randint(0, 5))]
        approved = sum(item["respCode"] == "00" for item in details) + rng.choice((0, 0, 1, 2, 3))
        database.append(pending_summary(rng.randint(1, 10 ** 11 - 1), details, approved=approved))
    expiry = rng.choice(("05", "03", "07", "10", "00", "  ", "XX", "01"))
    frequency = rng.choice(("00010", "00001", "     ", "5    ", "00100"))
    report = rng.choice(("00010", "    1", "00000", "00001", "     ", " 1   "))
    parm = f"{expiry},{frequency},{report},{rng.choice('YN')}" + ("\n" if index % 7 else "")
    return f"generated_{index:03d}", dict(today=today, parm=parm, database=database)


def cases(program):
    edges, generate = {
        "CBTRN02C": (posting_edges, generated_posting),
        "CBACT04C": (interest_edges, generated_interest),
        "CBACT01C": (account_extract_edges, generated_account_extract),
        "CBACT02C": (card_listing_edges, generated_card_listing),
        "CBACT03C": (cross_reference_listing_edges, generated_cross_reference_listing),
        "CBCUS01C": (customer_listing_edges, generated_customer_listing),
        "CBTRN01C": (daily_verification_edges, generated_daily_verification),
        "CBTRN03C": (daily_report_edges, generated_daily_report),
        "CBSTM03A": (statement_edges, generated_statement),
        "CBSTM03B": (statement_file_edges, generated_statement_file),
        "CBEXPORT": (export_edges, generated_export),
        "CBIMPORT": (import_edges, generated_import),
        "COBIL00C": (payment_edges, generated_payment),
        "COTRN02C": (transaction_add_edges, generated_transaction_add),
        "COTRN00C": (transaction_browse_edges, generated_transaction_browse),
        "COTRN01C": (transaction_view_edges, generated_transaction_view),
        "COACTVWC": (account_view_edges, generated_account_view),
        "COACTUPC": (account_update_edges, generated_account_update),
        "COCRDLIC": (online_card_list_edges, generated_online_card_list),
        "COCRDSLC": (card_view_edges, generated_card_view),
        "COCRDUPC": (card_update_edges, generated_card_update),
        "CORPT00C": (report_submission_edges, generated_report_submission),
        "COACCT01": (account_inquiry_edges, generated_account_inquiry),
        "CODATE01": (system_date_edges, generated_system_date),
        "CSUTLDTC": (date_validation_edges, generated_date_validation),
        "COBSWAIT": (wait_edges, generated_wait),
        "PAUDBUNL": (unload_edges, generated_unload),
        "DBUNLDGS": (unload_edges, generated_unload),
        "PAUDBLOD": (load_edges, generated_load),
        "CBPAUP0C": (purge_edges, generated_purge),
        "COSGN00C": (sign_on_edges, generated_sign_on),
        "COUSR00C": (user_browse_edges, generated_user_browse),
        "COUSR01C": (user_add_edges, generated_user_add),
        "COUSR02C": (user_update_edges, generated_user_update),
        "COUSR03C": (user_delete_edges, generated_user_delete),
        "COMEN01C": (standard_menu_edges, generated_standard_menu),
        "COADM01C": (admin_menu_edges, generated_admin_menu),
    }[program]
    yield from edges()
    rng = Random(SEEDS[program])
    for index in range(GENERATED):
        yield generate(rng, index)
