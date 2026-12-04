"""Physical file descriptions and APP rendering for CardDemo's indexed listings."""
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path


@dataclass(frozen=True)
class Listing:
    dd: str
    index: str
    layout: str
    width: int
    key: str
    copies: int


CUSTOMER = ("customer:n9 first:25 middle:25 last:25 address1:50 address2:50 address3:50 "
            "state:2 country:3 zip:10 phone1:15 phone2:15 ssn:n9 governmentId:20 "
            "birthDate:10 eftAccount:10 primary:1 fico:n3 filler:168")


LISTINGS = {
    "CBACT02C": Listing("CARDFILE", "card", "card:16 account:n11 cvv:n3 name:50 expires:10 active:1 filler:59",
                       150, "card", 1),
    "CBACT03C": Listing("XREFFILE", "xref-post", "card:16 customer:n9 account:11 filler:14",
                       50, "card", 2),
    "CBCUS01C": Listing("CUSTFILE", "customer", CUSTOMER, 500, "customer", 2),
}


@lru_cache
def templates():
    path = Path(__file__).resolve().parents[1] / "app/locale/en.json"
    return json.loads(path.read_text())


def render(key, **values):
    return templates()[key].format(**values).encode("ascii") + b"\n"


def render_open_error(dd):
    return (render("indexedOpenFailed", dd=dd) + render("fileStatus", status=35) +
            render("jobAbending") + render("oracleAbend", code=999))


def listing_result(program, case, scenarios):
    from oracle import pack

    listing = LISTINGS[program]

    def plan(status):
        facts = dict(status=status, copiesPerRecord=listing.copies)
        return scenarios.run("listIndexedRecord", listingRead=facts, listingPlan={})["listingPlan"]

    def planned_rows():
        for row in sorted(case["rows"], key=lambda row: row[listing.key]):
            decision = plan("Record")
            if decision["finished"]:
                raise RuntimeError(f"{program} terminated on a readable record")
            yield (pack(listing.layout, row) + b"\n") * decision["copies"]

    output = render("jobStarted", program=program)
    if case.get("missing_input"):
        decision = plan("IoError")
        if not decision["finished"] or decision["copies"]:
            raise RuntimeError(f"{program} did not terminate on I/O error")
        return dict(exit=99, abend="InputOpen", listing=output + render_open_error(listing.dd))
    output += b"".join(planned_rows())
    decision = plan("EndOfFile")
    if not decision["finished"] or decision["copies"]:
        raise RuntimeError(f"{program} did not terminate at EOF")
    return dict(exit=0, abend=None, listing=output + render("jobEnded", program=program))
