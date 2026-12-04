"""APP templates and fixed-record rendering for the CBTRN03C report."""

from itertools import chain

from indexed_listing import templates
from oracle import REPORT_SIZE

AMOUNT_WIDTH = 15
SEPARATOR = b"-" * REPORT_SIZE


def edited_amount(cents, explicit_sign=False):
    if cents == 0:
        return " " * AMOUNT_WIDTH
    whole, fraction = divmod(abs(cents), 100)
    digits = f"{whole:,}" if whole else ""
    sign = "-" if cents < 0 else "+" if explicit_sign else " "
    return sign + f"{digits}.{fraction:02d}".rjust(AMOUNT_WIDTH - 1)


def report_line(template, **values):
    result = templates()[template].format(**values).encode("ascii")
    if len(result) > REPORT_SIZE:
        raise ValueError(f"{template} overflows {REPORT_SIZE} report bytes")
    return result.ljust(REPORT_SIZE)


def headers(start, end):
    text = templates()
    return [
        report_line("dailyReportTitle", short=text["dailyReportShortName"], title=text["dailyReportLongName"],
                    start=start, end=end),
        b" " * REPORT_SIZE,
        report_line("dailyReportColumns",
                    **{name.lower(): text[f"dailyReportColumn{name}"]
                       for name in ("Transaction", "Account", "Type", "Category", "Source", "Amount")}),
        SEPARATOR,
    ]


def totals(kind, cents):
    return report_line(f"dailyReport{kind}Total", label=templates()[f"dailyReport{kind}Label"],
                       leader="." * 86, amount=edited_amount(cents, explicit_sign=True))


def compare_dates(left, right):
    return (left > right) - (left < right)


def daily_report(case, scenarios):
    dates = case["dates"]
    if dates is None:
        return dict(exit=0, abend=None, report=b"")
    start, end = (dates[label].ljust(10) for label in ("start", "end"))
    xrefs = {row["card"]: row["account"] for row in case["xrefs"]}
    types = {row["type"]: row["description"] for row in case["types"]}
    categories = {(row["type"], f"{row['category']:04d}"): row["description"] for row in case["report_categories"]}
    transactions = case["transactions"]
    last = transactions[-1] if transactions else {}
    report = []
    state = dict(firstRow=True, lines=0, accountTotal=0, pageTotal=0, grandTotal=0)
    current_card = ""
    account = "00000000000"
    abend = None
    for row, at_eof in chain(((txn, False) for txn in transactions), [(last, True)]):
        date = row.get("processed", "")[:10].ljust(10)
        card = row.get("card", "")
        kind, category = row.get("type", ""), row.get("category", "")
        facts = dict(fromStart=compare_dates(date, start), fromEnd=compare_dates(date, end),
                     atEof=at_eof, newCard=card != current_card, cardFound=card in xrefs,
                     typeFound=kind in types, categoryFound=(kind, category) in categories,
                     amount=row.get("amount", 0))
        result = scenarios.run("compileDailyReportRow", dailyReportFacts=facts,
                               dailyReportState=state, dailyReportPlan={})
        state, plan = result["dailyReportState"], result["dailyReportPlan"]
        if plan["accountBreak"]:
            report.extend((totals("Account", plan["closedAccount"]), SEPARATOR))
        outcome = plan["outcome"]
        if outcome == "OutOfRange":
            break
        if outcome == "Done":
            report.extend((totals("Page", plan["closedPage"]), SEPARATOR, totals("Grand", state["grandTotal"])))
            break
        if outcome != "Detail":
            abend = outcome
            break
        if plan["initialHeaders"]:
            report.extend(headers(start, end))
        if plan["pageBreak"]:
            report.extend((totals("Page", plan["closedPage"]), SEPARATOR))
            report.extend(headers(start, end))
        if facts["newCard"]:
            current_card, account = card, xrefs[card]
        report.append(report_line("dailyReportDetail", id=row["id"], account=account, type=kind,
                                  type_desc=types[kind], category=category, category_desc=categories[kind, category],
                                  source=row.get("source", ""), amount=edited_amount(row["amount"])))
    return dict(exit=99 if abend else 0, abend=abend, report=b"".join(report))
