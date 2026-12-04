"""APP adapter for the indexed files shared by both statement programs."""
from oracle import STATEMENT_INPUTS, pack

FILES = dict(TRNXFILE="Transaction", XREFFILE="CrossReference", CUSTFILE="Customer", ACCTFILE="Account")
OPERATIONS = dict(O="Open", C="Close", R="ReadNext", K="ReadKey", W="Write", Z="Rewrite")
KEYS = dict(TRNXFILE=("card", "id"), XREFFILE=("card",), CUSTFILE=("customer",), ACCTFILE=("id",))


class StatementFiles:
    def __init__(self, fixture, scenarios):
        self.scenarios = scenarios
        self.missing = fixture.get("missing_dd")
        self.statuses = {dd: "  " for dd in FILES}
        self.positions = {}
        self.rows = {}
        for dd, (_, _, source) in STATEMENT_INPUTS.items():
            keys = KEYS[dd]
            self.rows[dd] = sorted(fixture[source], key=lambda row: tuple(row[key] for key in keys))
        self.keyed = {
            "CUSTFILE": {f"{row['customer']:09d}": row for row in self.rows["CUSTFILE"]},
            "ACCTFILE": {row["id"]: row for row in self.rows["ACCTFILE"]},
        }

    def call(self, dd, operation, key="", key_length=0, initial_status="  "):
        request = dict(file=FILES.get(dd, "Unknown"), operation=OPERATIONS.get(operation, "Unknown"))
        result = self.scenarios.run("dispatchStatementFile", statementFileRequest=request, statementFilePlan={})
        action = result["statementFilePlan"]["action"]
        if action == "PreserveReply":
            return initial_status, None
        status, row = self.statuses[dd], None
        if action == "OpenInput":
            if dd in self.positions:
                status = "41"
            elif dd == self.missing:
                status = "35"
            else:
                status = "00"
                self.positions[dd] = 0
        elif action == "CloseInput":
            status = "00" if dd in self.positions else "42"
            self.positions.pop(dd, None)
        elif action in ("ReadKey", "ReadNext"):
            if dd not in self.positions:
                status = "47"
            elif action == "ReadKey":
                width = 9 if dd == "CUSTFILE" else 11
                row = self.keyed[dd].get(key.ljust(25)[:key_length][:width].ljust(width))
                status = "00" if row is not None else "23"
            else:
                position = self.positions[dd]
                if position < len(self.rows[dd]):
                    row = self.rows[dd][position]
                    self.positions[dd] += 1
                    status = "00"
                else:
                    status = "10" if position == len(self.rows[dd]) else "46"
                    self.positions[dd] += 1
        self.statuses[dd] = status
        return status, row


def statement_file_job(case, scenarios):
    files = StatementFiles(case, scenarios)
    replies = bytearray()
    for request in case["requests"]:
        dd = request["dd"]
        status, row = files.call(dd, request["operation"], request["key"], request["key_length"], request["status"])
        data = request["record"].encode("ascii") if row is None else pack(STATEMENT_INPUTS[dd][1], row)
        replies.extend(status.encode("ascii") + data.ljust(1000))
    return dict(exit=0, abend=None, REPLIES=bytes(replies))
