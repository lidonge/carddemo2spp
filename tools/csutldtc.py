"""Fixed-width date-validation boundary: the 80-character status line of CSUTLDTC."""
from indexed_listing import templates


def parse_date(text, mask):
    """The facts the date service reads from the ten-character date and mask; the calendar rules stay in S++."""
    compact = mask[:8] == "YYYYMMDD"
    supported = compact or mask == "YYYY-MM-DD"
    if compact:
        digits = text[:8]
        numeric = digits.isdigit() and digits.isascii()
        parts = (digits[:4], digits[4:6], digits[6:8])
    else:
        numeric = (text[4:5] == "-" and text[7:8] == "-" and
                   all(part.isdigit() and part.isascii() for part in (text[:4], text[5:7], text[8:10])))
        parts = (text[:4], text[5:7], text[8:10])
    year, month, day = (int(part) if numeric and supported else 0 for part in parts)
    return dict(maskSupported=supported, textNumeric=numeric, year=year, month=month, day=day)


def date_validation_job(case, scenarios):
    text, mask = case["date"].ljust(10), case["mask"].ljust(10)
    verdict = scenarios.run("validateDate", dateFacts=parse_date(text, mask), dateVerdict={})["dateVerdict"]
    result = templates()["dateValidation"]["results"][verdict["outcome"]]
    # The original moves the whole variable-length group, so the date field starts with the binary length 10.
    shown = ("\0\n" + text[:8]).encode("latin-1")
    line = templates()["dateValidation"]["line"].format(
        severity=f"{verdict['severity']:04d}", code=f"{verdict['messageCode']:04d}", result=result.ljust(15),
        date="{date}", mask=mask).encode("latin-1").replace(b"{date}", shown)
    return dict(exit=verdict["severity"], abend=None, response=line)
