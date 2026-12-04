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
    scenario: str


LISTINGS = {
    "CBACT02C": Listing("CARDFILE", "card", "card:16 account:n11 cvv:n3 name:50 expires:10 active:1 filler:59",
                       150, "card", "listCardRecord"),
    "CBACT03C": Listing("XREFFILE", "xref-post", "card:16 customer:n9 account:11 filler:14",
                       50, "card", "listCrossReferenceRecord"),
}


@lru_cache
def templates():
    path = Path(__file__).resolve().parents[1] / "app/locale/en.json"
    return json.loads(path.read_text())


def render(key, **values):
    return templates()[key].format(**values).encode("ascii") + b"\n"


def listing_result(program, case, scenarios):
    from oracle import pack

    listing = LISTINGS[program]

    def plan(status):
        return scenarios.run(listing.scenario, listingRead=dict(status=status), listingPlan={})["listingPlan"]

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
        output += render("indexedOpenFailed", dd=listing.dd)
        output += render("fileStatus", status=35) + render("jobAbending") + render("oracleAbend", code=999)
        return dict(exit=99, abend="InputOpen", listing=output)
    output += b"".join(planned_rows())
    decision = plan("EndOfFile")
    if not decision["finished"] or decision["copies"]:
        raise RuntimeError(f"{program} did not terminate at EOF")
    return dict(exit=0, abend=None, listing=output + render("jobEnded", program=program))
