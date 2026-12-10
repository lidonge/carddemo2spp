"""CardDemo pilot boundary: fixed DISPLAY records, job DDs, and JCL PARM."""
import os
from pathlib import Path
import subprocess

from indexed_listing import CUSTOMER, LISTINGS
from pending_auth_batch import IMS_PROGRAMS, ims_oracle

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / ".pilot-scratch"
BIN = SCRATCH / "oracle"
CLOCK = "2026/01/20 03:04:05.00"
STAMP = "2026-01-20-03.04.05.000000"
JOB_DATE = "2022071800"

# The AWS copybooks are authoritative for field order and record width.
ACCOUNT = "id:11 active:1 balance:s12 limit:s12 cashLimit:s12 opened:10 expires:10 reissued:10 credit:s12 debit:s12 zip:10 group:10 filler:178"
XREF = "card:16 customer:n9 account:11 filler:14"
CATEGORY = "account:11 type:2 category:4 balance:s11 filler:22"
RATE = "group:10 type:2 category:4 rate:s6 filler:28"
TRAN = "id:16 type:2 category:4 source:10 description:100 amount:s11 merchant:n9 name:50 city:50 zip:10 card:16 original:26 processed:26 filler:20"
REJECT = "original:350 reason:n4 description:76"
TRAN_TYPE = "type:2 description:50 filler:8"
TRAN_CATEGORY = "type:2 category:n4 description:50 filler:4"
STATEMENT_TRANSACTION = "card:16 " + " ".join(field for field in TRAN.split() if field != "card:16")
MIGRATION_INPUTS = {
    "Customer": ("CUSTFILE", "customer", CUSTOMER, "customers", "customer"),
    "Account": ("ACCTFILE", "account", ACCOUNT, "accounts", "id"),
    "CrossReference": ("XREFFILE", "xref-post", XREF, "xrefs", "card"),
    "Transaction": ("TRANSACT", "posted", TRAN, "transactions", "id"),
    "Card": ("CARDFILE", "card", LISTINGS["CBACT02C"].layout, "cards", "card"),
}
MIGRATION_RECORD_SIZE = 500
IMPORT_OUTPUTS = {"CUSTOUT": 500, "ACCTOUT": 300, "XREFOUT": 50, "TRNXOUT": 350, "CARDOUT": 150, "ERROUT": 132}
STATEMENT_INPUTS = {
    "TRNXFILE": ("statement-transaction", STATEMENT_TRANSACTION, "transactions"),
    "XREFFILE": ("xref-post", XREF, "xrefs"),
    "CUSTFILE": ("customer", CUSTOMER, "customers"),
    "ACCTFILE": ("account", ACCOUNT, "accounts"),
}
STATEMENT_REPLY_SIZE = 1002
STATEMENT_OUTPUTS = {"STMTFILE": 80, "HTMLFILE": 100}
REPORT_SIZE = 133
QUEUE_RECORD_SIZE = 1000
REASONS = {
    "InvalidCard": (100, "INVALID CARD NUMBER FOUND"),
    "MissingAccount": (101, "ACCOUNT RECORD NOT FOUND"),
    "OverLimit": (102, "OVERLIMIT TRANSACTION"),
    "Expired": (103, "TRANSACTION RECEIVED AFTER ACCT EXPIRATION"),
}
ABENDS = {
    "MissingAccount": "ERROR READING ACCOUNT FILE",
    "MissingCard": "ERROR READING XREF FILE",
    "MissingRate": "ERROR READING DEFAULT DISCLOSURE GROUP",
    "Duplicate": "ERROR WRITING TO TRANSACTION FILE",
}
VERIFY_INPUT_NAMES = {
    "DALYTRAN": "DAILY TRANSACTION FILE",
    "CUSTFILE": "CUSTOMER FILE",
    "XREFFILE": "CROSS REF FILE",
    "CARDFILE": "CARD FILE",
    "ACCTFILE": "ACCOUNT FILE",
    "TRANFILE": "TRANSACTION FILE",
}


def fields(layout):
    for field in layout.split():
        name, shape = field.split(":")
        kind = shape[0] if shape[0] in "ns" else "x"
        yield name, kind, int(shape if kind == "x" else shape[1:])


def pack(layout, record):
    result = []
    for name, kind, width in fields(layout):
        value = record.get(name, "" if kind == "x" else 0)
        if kind == "x":
            field = str(value).ljust(width)
        else:
            field = f"{abs(value):0{width}d}"
            if kind == "s" and value < 0:
                # Native ASCII DISPLAY sign (GnuCOBOL -fsign=ASCII).
                field = field[:-1] + chr(ord("p") + int(field[-1]))
        if len(field) != width:
            raise ValueError(f"{name} overflows width {width}: {value!r}")
        result.append(field)
    return "".join(result).encode("ascii")


def unpack(layout, records):
    length = sum(width for _, _, width in fields(layout))
    if len(records) % length:
        raise ValueError(f"partial {length}-byte record ({len(records)} bytes)")
    result = []
    for start in range(0, len(records), length):
        offset = start
        item = {}
        for name, kind, width in fields(layout):
            value = records[offset:offset + width].decode("ascii")
            offset += width
            if kind == "s" and value[-1] in "pqrstuvwxy":
                item[name] = -int(value[:-1] + str(ord(value[-1]) - ord("p")))
            elif kind != "x":
                item[name] = int(value)
            else:
                item[name] = value.rstrip()
        result.append(item)
    return result


def environment():
    env = dict(os.environ, COB_LIBRARY_PATH=str(BIN), COB_CURRENT_DATE=CLOCK,
               CARDEMO_JOB_DATE=JOB_DATE, TZ="UTC")
    lib = SCRATCH / "cobol/usr/lib/x86_64-linux-gnu"
    if lib.is_dir():
        env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, (str(lib), env.get("LD_LIBRARY_PATH"))))
        env["COB_CONFIG_DIR"] = str(SCRATCH / "cobol/etc/gnucobol")
    return env


def oracle(program, case, work):
    work.mkdir()
    env = environment()

    if program == "CORPT00C":
        from report_submission import report_fixture_bytes

        request, jobs = work / "REQUEST", work / "JOBS"
        request.write_bytes(report_fixture_bytes(case))
        env.update(DD_REQUEST=str(request), DD_JOBS=str(jobs),
                   COB_CURRENT_DATE=case["today"].replace("-", "/") + " 03:04:05.00")
        run = subprocess.run([BIN / "CORPT00C-fallback"], capture_output=True, env=env, cwd=work)
        (work / "job.log").write_bytes(run.stdout + run.stderr)
        result = {}
        for line in run.stdout.split(b"\n"):
            if line.startswith(b"@RESPONSE "):
                result["response"] = line[len(b"@RESPONSE "):]
            if line.startswith(b"@COMMAREA "):
                result["commarea"] = line[len(b"@COMMAREA "):]
        if len(result) != 2:
            raise RuntimeError(f"Missing CORPT00C result: {run.stdout!r} {run.stderr!r}")
        return dict(exit=run.returncode, abend=None, JOBS=jobs.read_bytes(), **result)

    def index(mode, schema, dd, raw):
        keyed = work / dd
        env[f"DD_{dd}"] = str(keyed)
        run = subprocess.run([BIN / f"indexed-{schema}", mode, raw, keyed],
                             capture_output=True, env=env, cwd=work)
        if run.returncode:
            raise RuntimeError(run.stdout.decode() + run.stderr.decode())

    def load(schema, dd, layout, rows):
        raw = work / f"{dd}.input"
        raw.write_bytes(b"".join(pack(layout, row) for row in rows))
        index("load", schema, dd, raw)

    def dump(schema, dd):
        raw = work / f"{dd}.output"
        index("dump", schema, dd, raw)
        return raw.read_bytes()

    def sequential(dd):
        path = work / dd
        env[f"DD_{dd}"] = str(path)
        return path

    def run_listing():
        job = subprocess.run([BIN / program], capture_output=True, env=env, cwd=work)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        listing = job.stdout + b"".join(line for line in job.stderr.splitlines(keepends=True)
                                        if not line.startswith(b"libcob: warning: implicit CLOSE of "))
        if job.returncode == 99 and b"ERROR OPENING" in job.stdout and b"CEE3ABD=" in job.stderr:
            return dict(exit=99, abend="InputOpen", listing=listing)
        if job.returncode:
            raise RuntimeError(f"{program}: unexpected exit {job.returncode}\n{job.stdout + job.stderr!r}")
        return dict(exit=0, abend=None, listing=listing)

    if program in LISTINGS:
        listing = LISTINGS[program]
        if case.get("missing_input"):
            sequential(listing.dd)
        else:
            load(listing.index, listing.dd, listing.layout, case["rows"])
        return run_listing()

    if program == "CBTRN01C":
        daily = sequential("DALYTRAN")
        missing = case.get("missing_dd")
        if missing != "DALYTRAN":
            daily.write_bytes(b"".join(pack(TRAN, row) for row in case["transactions"]))
        masters = (
            ("customer", "CUSTFILE", "", []),
            ("xref-post", "XREFFILE", XREF, case["xrefs"]),
            ("card", "CARDFILE", "", []),
            ("account", "ACCTFILE", ACCOUNT, case["accounts"]),
            ("posted", "TRANFILE", "", []),
        )
        for schema, dd, layout, records in masters:
            if missing == dd:
                sequential(dd)
            else:
                load(schema, dd, layout, records)
        return run_listing()

    if program == "CBTRN03C":
        sequential("TRANFILE").write_bytes(b"".join(pack(TRAN, row) for row in case["transactions"]))
        params = case["dates"]
        sequential("DATEPARM").write_bytes(pack("start:10 separator:1 end:10 filler:59", params)
                                           if params is not None else b"")
        load("xref-post", "CARDXREF", XREF, case["xrefs"])
        load("transaction-type", "TRANTYPE", TRAN_TYPE, case["types"])
        load("transaction-category", "TRANCATG", TRAN_CATEGORY, case["report_categories"])
        report = sequential("TRANREPT")
        job = subprocess.run([BIN / program], capture_output=True, env=env, cwd=work)
        log = job.stdout + job.stderr
        (work / "job.log").write_bytes(log)
        abend = next((reason for prefix, reason in (
            (b"INVALID CARD NUMBER :", "MissingCard"),
            (b"INVALID TRANSACTION TYPE :", "MissingType"),
            (b"INVALID TRAN CATG KEY :", "MissingCategory"),
        ) if any(line.startswith(prefix) for line in job.stdout.splitlines())), None)
        if job.returncode != (99 if abend else 0) or (abend and b"CEE3ABD=" not in job.stderr):
            raise RuntimeError(f"{program}: unexpected exit {job.returncode}\n{log!r}")
        return dict(exit=job.returncode, abend=abend, report=report.read_bytes())

    if program == "COBIL00C":
        load("account", "ACCTFILE", ACCOUNT, case["accounts"])
        load("xref-interest", "XREFFILE", XREF, case["xrefs"])
        load("posted", "TRANFILE", TRAN, case["transactions"])
        request = case["request"]
        job = subprocess.run([BIN / "COBIL00C-fallback", request["account"], request["confirm"], *case["session"]],
                             capture_output=True, env=env, cwd=work, check=True)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        response, commarea = job.stdout.splitlines()
        return dict(exit=job.returncode, abend=None, response=response, commarea=commarea,
                    accounts=dump("account", "ACCTFILE"), transactions=dump("posted", "TRANFILE"))

    if program in IMS_PROGRAMS:
        return ims_oracle(program, case, work, env, BIN)

    if program == "COBSWAIT":
        job = subprocess.run([BIN / "COBSWAIT"], input=case["parm"].encode("latin-1"), capture_output=True, env=env, cwd=work)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        calls = [line[8:] for line in job.stdout.split(b"\n") if line.startswith(b"MVSWAIT ")]
        assert len(calls) == 1, job.stdout  # one timer request per step
        return dict(exit=job.returncode, abend=None, response=calls[0])

    if program == "CSUTLDTC":
        request = (case["date"].ljust(10)[:10] + case["mask"].ljust(10)[:10] + "\n").encode("latin-1")
        job = subprocess.run([BIN / "CSUTLDTC-driver"], input=request, capture_output=True, env=env, cwd=work)  # RETURN-CODE carries the severity
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        return dict(exit=job.returncode, abend=None, response=job.stdout.removesuffix(b"\n"))

    if program == "CODATE01":
        date, time = case["timestamp"].split()
        env["COB_CURRENT_DATE"] = date.replace("-", "/") + " " + time + ".00"
        message = case["message"].encode("ascii").ljust(QUEUE_RECORD_SIZE) + b"\n"
        job = subprocess.run([BIN / "CODATE01-fallback"], input=message, capture_output=True,
                             env=env, cwd=work, check=True)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        return dict(exit=job.returncode, abend=None, systemDateReply=job.stdout.removesuffix(b"\n"))

    if program in ("COMEN01C", "COADM01C"):
        from menu import REQUEST as MENU_REQUEST

        sequential("REQUEST").write_bytes(pack(MENU_REQUEST, {
            "option": case["option"], "userType": case["user_type"],
            "installed": "Y" if case["installed"] else "N",
        }))
        run = subprocess.run([BIN / f"{program}-fallback"], capture_output=True, env=env, cwd=work, check=True)
        records = run.stdout.split(b"\n")
        response, = [line[10:] for line in records if line.startswith(b"@RESPONSE ")]
        commarea, = [line[10:] for line in records if line.startswith(b"@COMMAREA ")]
        return dict(exit=0, abend=None, response=response, commarea=commarea)

    if program in ("COSGN00C", "COUSR00C", "COUSR01C", "COUSR02C", "COUSR03C"):
        from sign_on import REQUEST as SIGN_ON_REQUEST, USER_SECURITY
        from user_add import REQUEST as USER_ADD_REQUEST
        from user_browse import REQUEST as USER_BROWSE_REQUEST
        from user_update import REQUEST as USER_UPDATE_REQUEST
        from user_delete import REQUEST as USER_DELETE_REQUEST

        if program == "COSGN00C":
            request = pack(SIGN_ON_REQUEST, case["submission"])
        elif program == "COUSR00C":
            request = pack(USER_BROWSE_REQUEST, case["request"])
        elif program == "COUSR03C":
            request = pack(USER_DELETE_REQUEST, case["submission"] | {
                "delete": "Y" if case["delete"] else "N", "fail": "Y" if case["fail_write"] else "N",
            })
        elif program == "COUSR02C":
            request = pack(USER_UPDATE_REQUEST, case["submission"] | {
                "save": "Y" if case["save"] else "N", "fail": "Y" if case["fail_write"] else "N",
            })
        else:
            request = pack(USER_ADD_REQUEST, case["submission"] | {"fail": "Y" if case["fail_write"] else "N"})
        sequential("REQUEST").write_bytes(request)
        if not case["missing_file"]:
            load("security", "USRSEC", USER_SECURITY, case["users"])
        run = subprocess.run([BIN / f"{program}-fallback"], capture_output=True, env=env, cwd=work, check=True)
        records = run.stdout.split(b"\n")
        response, = [line[10:] for line in records if line.startswith(b"@RESPONSE ")]
        commarea, = [line[10:] for line in records if line.startswith(b"@COMMAREA ")]
        observation = dict(exit=0, abend=None, response=response, commarea=commarea,
                           users=b"" if case["missing_file"] else dump("security", "USRSEC"))
        if program == "COUSR00C":
            rows = sorted(line[5:] for line in records if line.startswith(b"@ROW "))
            observation["userDirectory"] = b"".join(row[2:] for row in rows)
        return observation

    if program == "COACCT01":
        from account_inquiry import account_inquiry_request

        request, reply, error = (sequential(dd) for dd in ("REQUEST", "REPLY", "ERROR"))
        request.write_bytes(account_inquiry_request(case))
        if case["missing_file"]:
            sequential("ACCTDAT")
        else:
            load("account", "ACCTDAT", ACCOUNT, case["accounts"])
        job = subprocess.run([BIN / "COACCT01-fallback"], capture_output=True, env=env, cwd=work, check=True)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        accounts = b"" if case["missing_file"] else dump("account", "ACCTDAT")
        return dict(exit=job.returncode, abend=None, inquiryReply=reply.read_bytes(),
                    inquiryError=error.read_bytes(), accounts=accounts)

    if program == "COACTVWC":
        from account_view import FILES

        missing_files = case.get("missing_files", ())
        for dd, schema, layout, name, _ in FILES:
            if dd in missing_files:
                sequential(dd)
            else:
                load(schema, dd, layout, case[name])
        job = subprocess.run([BIN / "COACTVWC-fallback", case["account"], *case["session"]],
                             capture_output=True, env=env, cwd=work, check=True)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        lines = job.stdout.split(b"\n")
        response = b"".join(line.split(b"=", 1)[1] for line in lines
                            if line.startswith((b"RESPONSE=", b"ACCOUNT=", b"CUSTOMER=")))
        commarea, = [line.removeprefix(b"COMMAREA=") for line in lines if line.startswith(b"COMMAREA=")]
        after = {name: b"" if dd in missing_files else dump(schema, dd) for dd, schema, _, name, _ in FILES}
        return dict(exit=job.returncode, abend=None, response=response, commarea=commarea, **after)

    if program == "COACTUPC":
        from account_update import FILES, oracle_arguments
        from indexed_listing import CUSTOMER

        missing_files = case["missing_files"]
        for dd, schema, layout, name, _ in FILES:
            if dd in missing_files:
                sequential(dd)
            else:
                load(schema, dd, layout, case[name])
        before_account, before_customer = case["before"]
        sequential("IMAGEFILE").write_bytes(pack(ACCOUNT, before_account) + pack(CUSTOMER, before_customer))
        job = subprocess.run([BIN / "COACTUPC-fallback", *oracle_arguments(case)],
                             capture_output=True, env=env, cwd=work, check=True)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        response, commarea, *details = job.stdout.split(b"\n")
        response += b"".join(details)
        after = {name: b"" if dd in missing_files else dump(schema, dd) for dd, schema, _, name, _ in FILES}
        return dict(exit=job.returncode, abend=None, response=response, commarea=commarea, **after)

    if program in ("COCRDLIC", "COCRDSLC", "COCRDUPC"):
        from card_list import CARD_LAYOUT, arguments as card_list_arguments, filters
        from card_update import UPDATE_CARD_LAYOUT, arguments as card_update_arguments, oracle_request, verification_bytes
        from card_view import arguments as card_view_arguments

        if case["missing_file"]:
            sequential("CARDFILE")
        elif program == "COCRDUPC":
            load("card", "CARDFILE", UPDATE_CARD_LAYOUT,
                 [dict(row, cvv=verification_bytes(row.get("cvv", 0))) for row in case["cards"]])
        else:
            load("card", "CARDFILE", CARD_LAYOUT, case["cards"])
        if program == "COCRDUPC":
            arguments = card_update_arguments(case)
            request = oracle_request(case)
        else:
            arguments = card_list_arguments(case) if program == "COCRDLIC" else card_view_arguments(case)
            request = "".join(filters(case)).encode("ascii")
        sequential("FILTERFILE").write_bytes(request)
        job = subprocess.run([BIN / f"{program}-fallback", *arguments], capture_output=True,
                             env=env, cwd=work, check=True)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        lines = job.stdout.split(b"\n")
        response, = [line.removeprefix(b"RESPONSE=") for line in lines if line.startswith(b"RESPONSE=")]
        commarea, = [line.removeprefix(b"COMMAREA=") for line in lines if line.startswith(b"COMMAREA=")]
        if program == "COCRDUPC":
            commarea += b"".join(line.split(b"=", 1)[1] for line in lines
                                 if line.startswith((b"BEFORE=", b"DRAFT=")))
        row_prefix = b"ROW=" if program == "COCRDLIC" else b"DETAIL="
        response += b"".join(line.removeprefix(row_prefix) for line in lines if line.startswith(row_prefix))
        return dict(exit=0, abend=None, response=response, commarea=commarea,
                    cards=b"" if case["missing_file"] else dump("card", "CARDFILE"))

    if program in ("COTRN00C", "COTRN01C"):
        from transaction_browse import browse_arguments
        from transaction_view import view_arguments

        if case.get("missing_file"):
            sequential("TRANFILE")
        else:
            load("posted", "TRANFILE", TRAN, case["transactions"])
        arguments = browse_arguments(case) if program == "COTRN00C" else view_arguments(case)
        job = subprocess.run([BIN / f"{program}-fallback", *arguments], capture_output=True,
                             env=env, cwd=work, check=True)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        lines = job.stdout.split(b"\n")
        response, = [line.removeprefix(b"RESPONSE=") for line in lines if line.startswith(b"RESPONSE=")]
        commarea, = [line.removeprefix(b"COMMAREA=") for line in lines if line.startswith(b"COMMAREA=")]
        response += b"".join(line.removeprefix(b"ROW=") for line in lines if line.startswith(b"ROW="))
        return dict(exit=job.returncode, abend=None, response=response, commarea=commarea,
                    transactions=b"" if case.get("missing_file") else dump("posted", "TRANFILE"))

    if program == "COTRN02C":
        from transaction_add import REQUEST

        load("xref-interest", "XREFFILE", XREF, case["xrefs"])
        load("posted", "TRANFILE", TRAN, case["transactions"])
        arguments = [case["request"].get(field, "") for field, _ in REQUEST]
        job = subprocess.run([BIN / "COTRN02C-fallback", case.get("action", "SUBMIT"),
                              *arguments, *case["session"]], capture_output=True, env=env,
                             cwd=work, check=True)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        lines = job.stdout.split(b"\n")
        response, = [line.removeprefix(b"RESPONSE=") for line in lines if line.startswith(b"RESPONSE=")]
        commarea, = [line.removeprefix(b"COMMAREA=") for line in lines if line.startswith(b"COMMAREA=")]
        return dict(exit=job.returncode, abend=None, response=response, commarea=commarea,
                    transactions=dump("posted", "TRANFILE"))

    if program == "CBEXPORT":
        for dd, schema, layout, name, _ in MIGRATION_INPUTS.values():
            if case.get("missing_dd") == dd:
                sequential(dd)
            else:
                load(schema, dd, layout, case[name])
        path = sequential("EXPFILE")
        job = subprocess.run([BIN / program], capture_output=True, env=env, cwd=work)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        abend = next((line.decode("ascii") for line in job.stdout.splitlines() if line.startswith(b"ERROR: ")), None)
        if job.returncode != (99 if abend else 0) or (abend and b"CEE3ABD=" not in job.stderr):
            raise RuntimeError(f"{program}: unexpected exit {job.returncode}\n{job.stdout + job.stderr!r}")
        output = dump("migration-export", "EXPFILE") if path.exists() else b""
        return dict(exit=job.returncode, abend=abend, EXPFILE=output, transcript=job.stdout)

    if program == "CBIMPORT":
        from migration_layout import import_input

        sequential("EXPFILE")
        if not case.get("missing_input"):
            raw = work / "EXPFILE.input"
            raw.write_bytes(b"".join(import_input(case)))
            index("load", "migration-export", "EXPFILE", raw)
        paths = {dd: sequential(dd) for dd in IMPORT_OUTPUTS}
        job = subprocess.run([BIN / program], capture_output=True, env=env, cwd=work)
        (work / "job.log").write_bytes(job.stdout + job.stderr)
        abend = next((line.decode("ascii") for line in job.stdout.splitlines() if line.startswith(b"ERROR: ") and
                      job.returncode), None)
        if job.returncode != (99 if abend else 0) or (abend and b"CEE3ABD=" not in job.stderr):
            raise RuntimeError(f"{program}: unexpected exit {job.returncode}\n{job.stdout + job.stderr!r}")
        output = {dd: path.read_bytes() if path.exists() else b"" for dd, path in paths.items()}
        return dict(exit=job.returncode, abend=abend, transcript=job.stdout, **output)

    if program in ("CBSTM03A", "CBSTM03B"):
        for dd, (schema, layout, name) in STATEMENT_INPUTS.items():
            if case.get("missing_dd") == dd:
                sequential(dd)
            else:
                load(schema, dd, layout, case[name])

    if program == "CBSTM03B":
        requests = sequential("REQUESTS")
        requests.write_bytes(b"".join(
            "{dd:8}{operation}{status:2}{key:25}{key_length:04d}{record:1000}".format(**row).encode("ascii")
            for row in case["requests"]
        ))
        replies = sequential("REPLIES")
        run = subprocess.run([BIN / "statement-file-job"], capture_output=True, env=env, cwd=work, check=True)
        (work / "job.log").write_bytes(run.stdout + run.stderr)
        return dict(exit=run.returncode, abend=None, REPLIES=replies.read_bytes())

    if program == "CBSTM03A":
        paths = {dd: sequential(dd) for dd in STATEMENT_OUTPUTS}
        job = subprocess.run([BIN / program], capture_output=True, env=env, cwd=work)
        log = job.stdout + job.stderr
        (work / "job.log").write_bytes(log)
        abend = next((line.removeprefix(b"ERROR ").decode("ascii") for line in job.stdout.splitlines()
                      if line.startswith((b"ERROR OPENING ", b"ERROR READING ", b"ERROR CLOSING "))), None)
        if job.returncode != (99 if abend else 0) or (abend and b"CEE3ABD=" not in job.stderr):
            raise RuntimeError(f"{program}: unexpected exit {job.returncode}\n{log!r}")
        return dict(exit=job.returncode, abend=abend, **{dd: path.read_bytes() for dd, path in paths.items()})

    if not case.get("missing_account_file"):
        load("account", "ACCTFILE", ACCOUNT, case["accounts"])
    else:
        env["DD_ACCTFILE"] = str(work / "ACCTFILE")
    if program == "CBACT01C":
        paths = {name: sequential(name) for name in ("OUTFILE", "ARRYFILE", "VBRCFILE")}
        job = subprocess.run([BIN / program], capture_output=True, env=env, cwd=work)
        log = job.stdout + job.stderr
        (work / "job.log").write_bytes(log)
        if job.returncode == 99 and b"ERROR OPENING ACCTFILE" in log and b"CEE3ABD=" in log:
            return dict(exit=99, abend="AccountOpen")
        if job.returncode:
            raise RuntimeError(f"{program}: unexpected exit {job.returncode}\n{log!r}")
        return dict(exit=0, abend=None, **{name: path.read_bytes() for name, path in paths.items()})

    load("category", "TCATBALF", CATEGORY, case["categories"])
    if program == "CBTRN02C":
        load("xref-post", "XREFFILE", XREF, case["xrefs"])
        sequential("DALYTRAN").write_bytes(b"".join(pack(TRAN, row) for row in case["transactions"]))
        rejects = sequential("DALYREJS")
        sequential("TRANFILE")
        executable = "post"
    else:
        load("xref-interest", "XREFFILE", XREF, case["xrefs"])
        load("group", "DISCGRP", RATE, case["rates"])
        emitted = sequential("TRANSACT")
        executable = "interest"

    job = subprocess.run([BIN / executable], capture_output=True, env=env, cwd=work)
    log = (job.stdout + job.stderr).decode("ascii", errors="replace")
    (work / "job.log").write_text(log)
    status = job.returncode
    if status not in (0, 4, 99) or (status == 99 and "CEE3ABD=" not in log):
        raise RuntimeError(f"{program}: unexpected oracle exit {status}\n{log}")
    outcome = {
        "exit": status,
        "abend": next((key for key, message in ABENDS.items() if message in log), None),
        "accounts": dump("account", "ACCTFILE"),
        "categories": dump("category", "TCATBALF"),
    }
    if program == "CBTRN02C":
        outcome["transactions"] = dump("posted", "TRANFILE")
        outcome["rejects"] = rejects.read_bytes()
    else:
        outcome["transactions"] = emitted.read_bytes()
    return outcome
