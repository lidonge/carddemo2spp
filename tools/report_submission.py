"""Translate plain report requests and render the legacy JOBS payload."""
import re

from indexed_listing import templates
from transaction_add import fixed

RECORD_SIZE = 80
SELECTIONS = ("monthly", "yearly", "custom")
DATE_PARTS = {
    "startMonth": 2, "startDay": 2, "startYear": 4,
    "endMonth": 2, "endDay": 2, "endYear": 4,
}
SESSION_WIDTHS = (8, 1, 9, 11, 16)
CONFIRMATIONS = {" ": "Absent", "\0": "Absent", "Y": "Accept", "N": "Cancel"}
# NUMVAL-C accepts currency before digits and CR/DB after them in fixed-width inputs.
LEGACY_NUMBER = re.compile(
    r" *[$ ]*[+-]?[$ ]*"
    r"(?P<whole>[0-9][0-9,+-]*)?(?:\.[0-9+-]*)?"
    r" *(?:(?:CR|DB)[0-9,.]?|[+-])? *"
)


def report_request(case):
    selection = {name: fixed(case.get(name, ""), 1) for name in SELECTIONS}
    dates = {name: fixed(case.get(name, ""), width) for name, width in DATE_PARTS.items()}
    confirmation = fixed(case.get("confirm", ""), 1)
    session = "".join(fixed(value, width) for value, width in zip(case["session"], SESSION_WIDTHS, strict=True))
    return selection, dates, confirmation, session


def report_fixture_bytes(case):
    selection, dates, confirmation, session = report_request(case)
    return ("".join(selection.values()) + "".join(dates.values()) + confirmation
            + f"{case.get('fail_at', 0):02}" + session).encode("ascii")


def date_component(raw):
    if raw == " " * len(raw) or raw == "\0" * len(raw):
        return -1
    match = LEGACY_NUMBER.fullmatch(raw)
    sign_count = sum(raw.count(sign) for sign in ("+", "-", "CR", "DB"))
    if not match or sign_count > 1:
        return 0
    whole = match["whole"] or ""
    return int("".join(ch for ch in whole if ch.isdigit()) or "0")


def formatted_date(value):
    digits = f"{value:08}"
    return f"{digits[:4]}-{digits[4:6]}-{digits[6:]}"


def report_submission_job(case, scenarios):
    selection, dates, confirmation, session = report_request(case)
    facts = {name: flag not in (" ", "\0") for name, flag in selection.items()}
    year, month, _ = map(int, case["today"].split("-"))
    facts.update(currentYear=year, currentMonth=month,
                 confirmation=CONFIRMATIONS.get(confirmation.upper(), "Invalid"))
    facts.update({name: date_component(raw) for name, raw in dates.items()})
    plan = scenarios.run("planReportSubmission", reportSubmissionFacts=facts,
                         reportSubmissionPlan={})["reportSubmissionPlan"]
    locale = templates()["reportSubmission"]
    jobs = bytearray()
    if plan["outcome"] == "Ready":
        start, end = formatted_date(plan["startDate"]), formatted_date(plan["endDate"])
        accepted = True
        for index, line in enumerate(locale["job"], start=1):
            if index == case.get("fail_at"):
                accepted = False
                break
            jobs.extend(line.format(start=start, end=end).ljust(RECORD_SIZE).encode("ascii"))
        delivery = scenarios.run("completeReportSubmission", reportDeliveryFacts={"accepted": accepted},
                                 reportDeliveryResult={})["reportDeliveryResult"]
        plan.update(delivery)
    message = locale["response"][plan["outcome"]].format(period=plan["period"], confirmation=confirmation)
    response = f"{int(plan['reset'])}{message.ljust(RECORD_SIZE)}".encode("ascii")
    return dict(exit=0, abend=None, response=response, commarea=session.encode("ascii"), JOBS=bytes(jobs))
