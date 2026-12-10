"""IMS boundary of the pending-authorization batch jobs PAUDBUNL, DBUNLDGS, PAUDBLOD and CBPAUP0C.

Migration scaffolding only: segment and unload-file layouts, packed-decimal codecs, the DL/I database image
that the oracle shim (oracle/CBLTDLI.c) loads and writes, the job DISPLAY log, and an in-memory hierarchy
standing in for DBPAUTP0 on the candidate side. The decisions come from the S++ scenarios.
"""
from datetime import date
import json
from pathlib import Path
import subprocess

LOCALE = json.loads((Path(__file__).resolve().parents[1] / "app/locale/en.json").read_text())["pendingAuthorizationBatch"]
IMS_PROGRAMS = ("PAUDBUNL", "DBUNLDGS", "PAUDBLOD", "CBPAUP0C")
ROOT_SIZE, DETAIL_SIZE, ROOT_KEY, DETAIL_KEY = 100, 200, 6, 8
SUMMARY = dict(account=0, customer=0, authStatus="A", accountStatus="", creditLimit=0, cashLimit=0, creditBalance=0,
               cashBalance=0, approvedCount=0, declinedCount=0, approvedAmount=0, declinedAmount=0)
DETAIL = dict(date9c=0, time9c=0, origDate="", origTime="", card="", authType="", expiry="", messageType="",
              source="", authId="", respCode="00", reason="", processing=0, amount=0, approvedAmount=0, mcc="",
              country="", posMode=0, merchantId="", merchantName="", city="", state="", zip="", transactionId="",
              match="P", fraud="", fraudDate="")


def packed(value, digits):
    """Signed COMP-3 with preferred signs C and D; the value is truncated to its digits like a COBOL MOVE."""
    size = digits // 2 + 1
    return bytes.fromhex(f"{abs(value) % 10 ** digits:0{size * 2 - 1}d}" + ("d" if value < 0 else "c"))


def unpacked(raw):
    text = raw.hex()
    return -int(text[:-1]) if text[-1] in "bd" else int(text[:-1])


def packed_numeric(raw):
    """Class test NUMERIC of a signed COMP-3 field: digit nibbles 0-9 and a sign nibble C, D or F."""
    text = raw.hex()
    return text[:-1].isdigit() and text[-1] in "cdf"


def text(value, size):
    return str(value).ljust(size)[:size].encode("latin-1")


def zoned(value, size):
    return f"{value:0{size}d}"[-size:].encode()


def summary_record(fields):
    s = SUMMARY | fields
    key = bytes.fromhex(s["accountRaw"]) if "accountRaw" in s else packed(s["account"], 11)
    return (key + zoned(s["customer"], 9) + text(s["authStatus"], 1) + text(s["accountStatus"], 10)
            + b"".join(packed(s[name], 11) for name in ("creditLimit", "cashLimit", "creditBalance", "cashBalance"))
            + s["approvedCount"].to_bytes(2, "big", signed=True) + s["declinedCount"].to_bytes(2, "big", signed=True)
            + packed(s["approvedAmount"], 11) + packed(s["declinedAmount"], 11) + b" " * 34)


def detail_record(fields):
    d = DETAIL | fields
    return (packed(d["date9c"], 5) + packed(d["time9c"], 9) + text(d["origDate"], 6) + text(d["origTime"], 6)
            + text(d["card"], 16) + text(d["authType"], 4) + text(d["expiry"], 4) + text(d["messageType"], 6)
            + text(d["source"], 6) + text(d["authId"], 6) + text(d["respCode"], 2) + text(d["reason"], 4)
            + zoned(d["processing"], 6) + packed(d["amount"], 12) + packed(d["approvedAmount"], 12)
            + text(d["mcc"], 4) + text(d["country"], 3) + zoned(d["posMode"], 2) + text(d["merchantId"], 15)
            + text(d["merchantName"], 22) + text(d["city"], 13) + text(d["state"], 2) + text(d["zip"], 9)
            + text(d["transactionId"], 15) + text(d["match"], 1) + text(d["fraud"], 1) + text(d["fraudDate"], 8)
            + b" " * 17)


class Database:
    """DBPAUTP0 as the shim holds it: roots and their children ordered by the bytes of the sequence field."""

    def __init__(self, summaries):
        self.roots = {}
        for summary in summaries:
            root = summary_record(summary)
            if root[:ROOT_KEY] not in self.roots:
                self.roots[root[:ROOT_KEY]] = [root, {}]
                for detail in summary.get("details", ()):
                    self.roots[root[:ROOT_KEY]][1].setdefault(detail_record(detail)[:DETAIL_KEY], detail_record(detail))

    def summaries(self):
        return [self.roots[key] for key in sorted(self.roots)]

    def details(self, key):
        children = self.roots[key][1]
        return [children[child] for child in sorted(children)]

    def image(self):
        return b"".join(b"S" + root + b" " * ROOT_SIZE + b"".join(b"D" + children[key] for key in sorted(children))
                        for root, children in self.summaries())


def child_record(child):
    key = bytes.fromhex(child["rootRaw"]) if "rootRaw" in child else packed(child["root"], 11)
    return key + detail_record(child)


def julian(today):
    year, month, day = map(int, today.split("-"))
    return (year % 100) * 1000 + date(year, month, day).timetuple().tm_yday


def header(program, case):
    year, month, day = case["today"].split("-")
    today = f"{julian(case['today']):05d}" if program == "CBPAUP0C" else year[2:] + month + day
    lines = [LOCALE["started"][program], LOCALE["rule"]]
    if program == "CBPAUP0C":
        lines.append(LOCALE["parameters"] + parameter_record(case))
    return lines + [LOCALE["today"] + today, " "]


def parameter_record(case):
    return case["parm"].split("\n", 1)[0][:17].ljust(17)


def ims_oracle(program, case, work, env, bin_dir):
    """Run the original program under the IMSBATCH region stand-in with the CBLTDLI shim."""
    database = Database(case["database"])
    (work / "DBPAUTP0").write_bytes(database.image())
    env = env | {"IMS_PROGRAM": program, "DLI_DATABASE": str(work / "DBPAUTP0"), "DLI_AFTER": str(work / "after"),
                 "COB_CURRENT_DATE": case["today"].replace("-", "/") + " 03:04:05.00"}
    files = dict(PAUDBUNL=("OUTFIL1", "OUTFIL2"), DBUNLDGS=("PASFILOP", "PADFILOP"), PAUDBLOD=(), CBPAUP0C=())[program]
    for dd in files + ("INFILE1", "INFILE2"):
        env[f"DD_{dd}"] = str(work / dd)
    if program == "PAUDBLOD":
        (work / "INFILE1").write_bytes(b"".join(summary_record(root) for root in case["roots"]))
        (work / "INFILE2").write_bytes(b"".join(child_record(child) for child in case["children"]))
    stdin = case.get("parm", "").encode("latin-1")
    job = subprocess.run([bin_dir / "IMSBATCH"], input=stdin, capture_output=True, env=env, cwd=work, timeout=60)
    result = dict(exit=job.returncode, abend=None, response=job.stdout, database=(work / "after").read_bytes())
    if job.stderr:
        result["stderr"] = job.stderr
    for dd in files:
        result[dd] = (work / dd).read_bytes() if (work / dd).exists() else b""
    return result


def log(lines):
    return "".join(line + "\n" for line in lines).encode("latin-1")


def unload_job(program, case, scenarios):
    database, lines, roots, details = Database(case["database"]), header(program, case), b"", b""
    for root, _ in database.summaries():
        selection = scenarios.run("planSummaryUnload", unloadSummary={"accountNumeric": packed_numeric(root[:ROOT_KEY])},
                                  unloadSelection={})["unloadSelection"]
        if selection["exported"]:
            roots += root
            for detail in database.details(root[:ROOT_KEY]):
                # PAUDBUNL prefixes the summary key (MOVE PA-ACCT-ID copies the packed bytes in the oracle runtime);
                # the GSAM detail record of DBUNLDGS carries no summary key.
                details += (root[:ROOT_KEY] if program == "PAUDBUNL" else b"") + detail
            lines.append(LOCALE["endOfDetails"])
    lines.append(LOCALE["closing"])
    names = ("OUTFIL1", "OUTFIL2") if program == "PAUDBUNL" else ("PASFILOP", "PADFILOP")
    return {"exit": 0, "abend": None, "response": log(lines), "database": database.image(),
            names[0]: roots, names[1]: details}


def load_segment(scenarios, numeric, found, present):
    return scenarios.run("loadSegment", segmentLoad={"summaryKeyNumeric": numeric, "summaryFound": found,
                                                     "alreadyPresent": present},
                         segmentLoadResult={})["segmentLoadResult"]["outcome"]


def load_job(case, scenarios):
    database, lines = Database(case["database"]), header("PAUDBLOD", case)
    for summary in case["roots"]:
        root = summary_record(summary)
        outcome = load_segment(scenarios, True, True, root[:ROOT_KEY] in database.roots)
        lines += [LOCALE["rootBanner"]] * 2 + [LOCALE["root"][outcome]]
        if outcome == "Inserted":
            database.roots[root[:ROOT_KEY]] = [root, {}]
    for child in case["children"]:
        record = child_record(child)
        numeric = packed_numeric(record[:ROOT_KEY])
        key = record[:ROOT_KEY] if numeric else None  # MOVE to the SSA key value copies the packed bytes
        found = key in database.roots
        detail = record[ROOT_KEY:]
        outcome = load_segment(scenarios, numeric, found, found and detail[:DETAIL_KEY] in database.roots[key][1])
        if outcome != "Skipped":
            lines += [LOCALE["detailBanner"]] * 2
        if outcome in ("Inserted", "AlreadyPresent"):
            lines += [LOCALE["summaryFound"], LOCALE["detail"][outcome]]
        if outcome == "Inserted":
            database.roots[key][1][detail[:DETAIL_KEY]] = detail
    lines.append(LOCALE["closing"])
    return {"exit": 0, "abend": None, "response": log(lines), "database": database.image()}


def threshold(parameter, strict):
    """The source compares the 8-digit counter with the 5-character parameter as text (space padded).
    Fixed-width digits sort like numbers, so the comparison is one numeric threshold: the first count
    that compares high (strict: '>', else '>=')."""
    padded, low, high = parameter.ljust(8), 0, 10 ** 8
    while low < high:
        middle = (low + high) // 2
        text_value = f"{middle:08d}"
        if (text_value > padded) if strict else (text_value >= padded):
            high = middle
        else:
            low = middle + 1
    return low


def purge_parameters(case):
    record = parameter_record(case)
    frequency, report = record[3:8], record[9:14]
    if frequency in ("     ", "0    ", "\0" * 5):
        frequency = "5    "
    if report in ("     ", "0    ", "\0" * 5):
        report = "10   "
    return {"today": julian(case["today"]), "expiryGiven": record[:2].isdigit(),
            "expiryDays": int(record[:2]) if record[:2].isdigit() else 0,
            "checkpointAfter": threshold(frequency, True) - 1, "reportAt": threshold(report, False)}, record[15] == "Y"


def binary(value):
    return f"{value:+011d}"


def purge_job(case, scenarios):
    database, lines = Database(case["database"]), header("CBPAUP0C", case)
    parameters, debug = purge_parameters(case)
    run = dict(summariesRead=0, detailsRead=0, detailsDeleted=0, sinceCheckpoint=0, checkpoints=0)
    current = 0
    for root, children in database.summaries():
        if debug:
            lines.append(LOCALE["debug"]["summaryRead"] + binary(run["summariesRead"]))
        run = scenarios.run("openPurgeSummary", purgeRun=run)["purgeRun"]
        account = unpacked(root[:ROOT_KEY])
        current = abs(account) % 10 ** 11
        counters = dict(approvedCount=int.from_bytes(root[50:52], "big", signed=True),
                        declinedCount=int.from_bytes(root[52:54], "big", signed=True),
                        approvedAmountCents=unpacked(root[54:60]), declinedAmountCents=unpacked(root[60:66]))
        for key in sorted(children):
            if debug:
                lines.append(LOCALE["debug"]["detailRead"] + binary(run["detailsRead"]))
            detail = children[key]
            response = scenarios.run("purgeAuthorizationDetail", purgeParameters=parameters, purgeDetail={
                "authDateComplement": unpacked(detail[:3]), "approved": detail[62:64] == b"00",
                "approvedCents": unpacked(detail[81:88]), "transactionCents": unpacked(detail[74:81])},
                detailPurge={}, summaryCounters=counters, purgeRun=run)
            counters, run = response["summaryCounters"], response["purgeRun"]
            if response["detailPurge"]["expired"]:
                if debug:
                    lines.append(LOCALE["debug"]["detailDelete"] + f"{account:+012d}")
                del children[key]  # DLET right after the GNP that read it: accepted
        if debug:
            lines.append(LOCALE["debug"]["detailRead"] + binary(run["detailsRead"]))
        response = scenarios.run("closePurgeSummary", purgeParameters=parameters, summaryCounters=counters,
                                 summaryPurge={}, purgeRun=run)
        if response["summaryPurge"]["deleteSummary"]:
            if debug:
                lines.append(LOCALE["debug"]["summaryDelete"] + f"{account:+012d}")
            # The summary DLET follows the GNP that ended the detail loop, not the GN that read the summary,
            # so IMS rejects it (DJ: no hold) and the job ends through its abend paragraph.
            lines += [LOCALE["summaryDeleteFailed"] + "DJ", LOCALE["applicationId"] + f"{account:+012d}", LOCALE["abend"]]
            return {"exit": 16, "abend": None, "response": log(lines), "database": database.image()}
        if response["summaryPurge"]["takeCheckpoint"]:
            # CHKP loses database position; the next GN reads the first summary again and the job never ends.
            raise ValueError("case takes a checkpoint between summaries; the legacy job does not terminate")
    if debug:
        lines.append(LOCALE["debug"]["summaryRead"] + binary(run["summariesRead"]))
    response = scenarios.run("takePurgeCheckpoint", purgeParameters=parameters, purgeRun=run, checkpointResult={})
    run = response["purgeRun"]
    if response["checkpointResult"]["report"]:
        lines.append(LOCALE["checkpoint"].format(count=binary(run["summariesRead"]), account=f"{current:011d}"))
    totals = LOCALE["totals"]
    lines += [" ", LOCALE["rule"], totals["summariesRead"] + binary(run["summariesRead"]),
              # a summary delete never succeeds (DJ ends the job), so this total is zero whenever it is printed
              totals["summariesDeleted"] + binary(0),
              totals["detailsRead"] + binary(run["detailsRead"]), totals["detailsDeleted"] + binary(run["detailsDeleted"]),
              LOCALE["rule"], " "]
    return {"exit": 0, "abend": None, "response": log(lines), "database": database.image()}


def pending_auth_job(program, case, scenarios):
    if program == "PAUDBLOD":
        return load_job(case, scenarios)
    if program == "CBPAUP0C":
        return purge_job(case, scenarios)
    return unload_job(program, case, scenarios)
