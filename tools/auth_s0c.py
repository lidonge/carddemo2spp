"""COPAUS0C scaffolding: the CICS pseudo-conversational boundary, the file reads, IMS positioning and the screen image.

The decisions of the program come from the generated S++ scenarios: validateSummaryAccount (is the typed account
missing, not numeric or accepted), selectSummaryRow (which listed row the operator marked and what the mark means) and
moveSummaryPage (PF7 and PF8 paging). This module reproduces the legacy boundary around them: the BMS map image, the
COMMAREA that travels between interactions, the keyed file reads with their error texts, and DL/I positioning
(GU on the summary, GNP on the details, the qualified GNP used to reposition a page).
"""
import copy

from auth_a0c import DETAIL_DEFAULT, MONEY, SUMMARY_DEFAULT, cents, money
from auth_cases import key_image
from auth_maps import layout

MAP = "COPAU00"
WIDTH = 1064
TITLE1 = "      AWS Mainframe Modernization       "
TITLE2 = "              CardDemo                  "
UNPROTECTED, PROTECTED = " ", "-"
COMMAREA = {
    "cdemoCpvsPauSelFlg": " ", "cdemoCpvsPauSelected": " " * 8, "cdemoCpvsPaukeyPrevPg": [" " * 8] * 20,
    "cdemoCpvsPaukeyLast": " " * 8, "cdemoCpvsPageNum": 0, "cdemoCpvsNextPageFlg": "N", "cdemoCpvsAuthKeys": [" " * 8] * 5,
    "cdemoFromTranid": " " * 4, "cdemoFromProgram": " " * 8, "cdemoToTranid": " " * 4, "cdemoToProgram": " " * 8,
    "cdemoUserId": " " * 8, "cdemoUserType": " ", "cdemoPgmContext": 0, "cdemoCustId": 0, "cdemoCustFname": " " * 25,
    "cdemoCustMname": " " * 25, "cdemoCustLname": " " * 25, "cdemoAcctId": 0, "cdemoAcctStatus": " ", "cdemoCardNum": 0,
    "cdemoLastMap": " " * 7, "cdemoLastMapset": " " * 7,
}
LOW = "\x00"
AIDS = {"ENTER": "ENTER", "PF3": "PF3", "PF7": "PF7", "PF8": "PF8"}
MASKED = {"CURDATE", "CURTIME"}  # the header clock: cb2j renders FUNCTION CURRENT-DATE parts as zeros, see N2
CUSTOMER = {"custId": 0, "custFirstName": "", "custMiddleName": "", "custLastName": "", "custAddrLine_1": "",
            "custAddrLine_2": "", "custAddrLine_3": "", "custAddrStateCd": "  ", "custAddrZip": "     ",
            "custPhoneNum_1": ""}
PAGE = 5


def fixed(text, width):
    text = str(text)
    return text[:width] if len(text) >= width else text + " " * (width - len(text))


def blank(text):
    """NOT = SPACES AND LOW-VALUES is false: every character is a space, or every character is a low-value."""
    return text.strip(" ") == "" or text.strip(LOW) == ""


def edited(cents_value, digits):
    """PIC -zzz...9.99 with `digits` integer positions: fixed sign position, zero suppression, high digits dropped."""
    whole = str(abs(cents_value) // 100)[-digits:]
    return ("-" if cents_value < 0 else " ") + whole.rjust(digits) + f".{abs(cents_value) % 100:02d}"


def map_fields(text, member=MAP):
    """Comparable image of a sent map: data, attribute and colour byte of every field (the cursor length fields are not)."""
    table, out = layout(member), {}
    for name, (offset, length) in table.items():
        if name not in MASKED:
            out[name] = text[offset:offset + length]
        out[name + "@"] = text[offset - 5]
        out[name + "#"] = text[offset - 4]
    return out


def project_screen(oracle, member):
    """Reduce the Java screen oracle outcome to the business-visible parts: screen, COMMAREA, XCTL, resp."""
    steps = []
    for step in oracle["steps"]:
        row = {"map": map_fields(step["map"], member) if step.get("map") else None, "resp": step.get("resp"),
               "xctl": step.get("xctl"), "returned": step.get("returned")}
        if step.get("returned"):
            row["transid"] = step.get("transid")
            row["commarea"] = step.get("commarea")
        if step.get("error"):
            row["error"] = step["error"]
        steps.append(row)
    return dict(error=oracle.get("error"), steps=steps, database=oracle["database"], fraudCalls=oracle["fraudCalls"])


def project_oracle(oracle):
    return project_screen(oracle, MAP)


class Xctl(Exception):
    """EXEC CICS XCTL: control never returns to the program."""


class Case:
    """State that outlives one interaction: the IMS database, files and the PSB schedule."""

    def __init__(self, case, scenarios):
        self.case, self.scenarios = case, scenarios
        self.summaries = {int(s["paAcctId"]): self._summary(s) for s in case.get("summaries", [])}
        self.details = [self._detail(d) for d in case.get("details", [])]
        self.xrefs = {f"{int(x['xrefAcctId']):011d}": x for x in case.get("xrefs", [])}
        self.accounts = {f"{int(a['acctId']):011d}": a for a in case.get("accounts", [])}
        self.customers = {f"{int(c['custId']):09d}": c for c in case.get("customers", [])}
        self.dli_fail = case.get("dliFail") or {}
        self.file_fail = case.get("fileFail") or {}
        self.scheduled = False
        self.root = None   # account number of the current summary position
        self.child = None  # (date9c, time9c) of the current detail position
        self.hold = None   # segment the last successful get returned, the target of a replace
        self.fraud_calls = []

    @staticmethod
    def _summary(seed):
        row = dict(SUMMARY_DEFAULT)
        row.update(seed)
        for name in MONEY & set(row):
            row[name] = money(cents(row[name]))
        return row

    @staticmethod
    def _detail(seed):
        row = dict(DETAIL_DEFAULT)
        row.update({k: (money(cents(v)) if k in MONEY else v) for k, v in seed.items()})
        for name, default in DETAIL_DEFAULT.items():
            if isinstance(default, str) and name not in MONEY:
                row[name] = fixed(row[name], len(default))  # a seeded alphanumeric item is stored at its PIC width
        row["_acct"] = int(seed["_acct"])
        return row

    # --- DL/I ---------------------------------------------------------------------------------------------
    def children(self):
        return sorted((d for d in self.details if d["_acct"] == self.root), key=lambda d: (d["paAuthDate9c"], d["paAuthTime9c"]))

    def syncpoint(self):
        self.scheduled = False
        self.root = self.child = self.hold = None

    def schd(self):
        forced = self.dli_fail.get("SCHD")
        if forced is not None:
            return forced
        if self.scheduled:
            return "TC"
        self.scheduled = True
        return "  "

    def term(self):
        if self.dli_fail.get("TERM") is None:
            self.syncpoint()
        return self.dli_fail.get("TERM") or "  "

    def gu_summary(self, account):
        forced = self.dli_fail.get("GU", self.dli_fail.get("GU:PAUTSUM0"))
        if forced is not None:
            return forced, None
        row = self.summaries.get(account)
        if row is None:
            return "GE", None
        self.root, self.child, self.hold = account, None, ("sum", account)
        return "  ", row

    def gnp(self, key=None):
        forced = self.dli_fail.get("GNP", self.dli_fail.get("GNP:PAUTDTL1"))
        if forced is not None:
            return forced, None
        if self.root is None:
            return "GP", None
        for row in self.children():
            position = (row["paAuthDate9c"], row["paAuthTime9c"])
            if self.child is not None and position <= self.child:
                continue
            if key is not None and key_image(*position) != key:
                continue
            self.child = position
            self.hold = ("det", position)
            return "  ", row
        return "GE", None

    def repl(self, buffer):
        forced = self.dli_fail.get("REPL")
        if forced is not None:
            return forced
        if self.hold is None:
            return "DJ"
        if self.hold[0] != "det":
            raise NotImplementedError("REPL on a summary hold is outside the grid")
        for row in self.details:
            if row["_acct"] == self.root and (row["paAuthDate9c"], row["paAuthTime9c"]) == self.hold[1]:
                row.update({k: v for k, v in buffer.items() if k != "_acct"})
        return "  "

    def observation(self, steps):
        database = [dict(segment="PAUTSUM0", account=str(n), fields=self.summaries[n]) for n in sorted(self.summaries)]
        for row in sorted(self.details, key=lambda d: (d["_acct"], d["paAuthDate9c"], d["paAuthTime9c"])):
            database.append(dict(segment="PAUTDTL1", account=str(row["_acct"]),
                                 fields={k: v for k, v in row.items() if k != "_acct"}))
        return dict(error=None, steps=steps, database=database, fraudCalls=self.fraud_calls)


class Interaction:
    """One task: working storage starts fresh, the COMMAREA arrives from the previous RETURN."""

    def __init__(self, world, commarea, aid, typed):
        self.w = world
        self.aid = aid
        self.comm = copy.deepcopy(commarea) if commarea is not None else None
        self.screen = [LOW] * WIDTH
        self.table = layout(MAP)
        for key, text in (typed or {}).items():
            offset, length = (int(n) for n in key.split(":"))
            self.screen[offset:offset + length] = fixed(text, length)
        self.sent = None
        self.message = " " * 80
        self.error = False
        self.auths_eof = False
        self.psb_scheduled = False
        self.resp = self.reas = 0
        self.acct_id = " " * 11
        self.key_save = " " * 8
        self.index = 0
        self.xref = {"xrefCardNum": " " * 16, "xrefCustId": 0, "xrefAcctId": 0}
        self.account = {"acctCreditLimit": "0.00", "acctCashCreditLimit": "0.00"}
        self.customer = dict(CUSTOMER)
        self.summary = dict(SUMMARY_DEFAULT)
        self.found_summary = None
        self.detail = dict(DETAIL_DEFAULT)
        self.xctl = []

    # --- map image ------------------------------------------------------------------------------------------
    def put(self, name, text):
        offset, length = self.table[name]
        self.screen[offset:offset + length] = fixed(text, length)

    def put_string(self, name, text):
        """STRING ... INTO a map field: only the characters sent are stored, the tail keeps its content (D15)."""
        offset, length = self.table[name]
        text = text[:length]
        self.screen[offset:offset + len(text)] = text

    def attr(self, name, value):
        self.screen[self.table[name][0] - 5] = value

    def get(self, name):
        offset, length = self.table[name]
        return "".join(self.screen[offset:offset + length])

    def say(self, text):
        """MOVE of a literal or a field to WS-MESSAGE: padded with spaces."""
        self.message = fixed(text, 80)

    def string_into(self, text):
        """STRING ... INTO WS-MESSAGE without POINTER: only the characters sent are stored (D15)."""
        self.message = text[:80] + self.message[len(text):]

    # --- main --------------------------------------------------------------------------------------------------
    def run(self):
        try:
            self.main()
        except Xctl:
            return dict(map=None, resp=None, xctl=self.xctl, returned=False)
        return dict(map=map_fields("".join(self.sent)), resp=self.resp, xctl=None, returned=True, transid="CPVS",
                    commarea=copy.deepcopy(self.comm))

    def main(self):
        self.put("ERRMSG", " " * 78)
        if self.comm is None:
            self.comm = copy.deepcopy(COMMAREA)
            self.comm["cdemoCpvsNextPageFlg"] = " "  # INITIALIZE sets every alphanumeric item to spaces, D16
            self.comm["cdemoToProgram"] = "COPAUS0C"
            self.comm["cdemoPgmContext"] = 1
            self.screen = [LOW] * WIDTH
            self.send()
        elif self.comm["cdemoPgmContext"] != 1:
            self.comm["cdemoPgmContext"] = 1
            self.screen = [LOW] * WIDTH
            self.acct_id = f"{self.comm['cdemoAcctId']:011d}"
            self.put("ACCTID", self.acct_id)
            self.gather_details()
            self.send()
        else:
            if self.aid == "ENTER":
                self.process_enter()
                self.put("ACCTID", " " * 11 if self.acct_id == LOW * 11 else self.acct_id)
                self.send()
            elif self.aid == "PF3":
                self.comm["cdemoToProgram"] = "COMEN01C"
                self.return_to_previous()
            elif self.aid == "PF7":
                self.process_pf7()
                self.send()
            elif self.aid == "PF8":
                self.process_pf8()
                self.send()
            else:
                self.error = True
                self.message = fixed("Invalid key pressed. Please see below...         ", 80)
                self.send()

    # --- paragraphs --------------------------------------------------------------------------------------------
    def process_enter(self):
        typed = self.get("ACCTID")
        outcome = self.w.scenarios.run("validateSummaryAccount", accountEntry=dict(blank=blank(typed), numeric=all(ch in "0123456789" for ch in typed)),
                                       accountEntryResult={})["accountEntryResult"]["outcome"]
        if outcome == "Missing":
            self.acct_id = LOW * 11
            self.error = True
            self.say("Please enter Acct Id...")
        elif outcome == "NotNumeric":
            self.acct_id = LOW * 11
            self.error = True
            self.say("Acct Id must be Numeric ...")
        else:
            self.acct_id = typed
            self.comm["cdemoAcctId"] = int(typed)
            self.select_row()
        self.gather_details()

    def select_row(self):
        marks = [self.get(f"SEL000{n}") for n in range(1, PAGE + 1)]
        keys = self.comm["cdemoCpvsAuthKeys"]
        picked = self.w.scenarios.run(
            "selectSummaryRow", selectionFacts={**{f"selector{n}": ("" if blank(marks[n - 1]) else marks[n - 1]) for n in range(1, 6)},
                                               **{f"rowPresent{n}": not blank(keys[n - 1]) for n in range(1, 6)}},
            selectionResult={})["selectionResult"]
        row = picked["row"]
        if row:
            self.comm["cdemoCpvsPauSelFlg"] = marks[row - 1]
            self.comm["cdemoCpvsPauSelected"] = keys[row - 1]
        else:
            self.comm["cdemoCpvsPauSelFlg"] = " "
            self.comm["cdemoCpvsPauSelected"] = " " * 8
        if picked["action"] == "OpenDetail":
            self.comm.update(cdemoToProgram="COPAUS1C", cdemoFromTranid="CPVS", cdemoFromProgram="COPAUS0C", cdemoPgmContext=0)
            self.xctl.append(dict(program="COPAUS1C", commarea=copy.deepcopy(self.comm)))
            raise Xctl
        if picked["action"] == "InvalidSelection":
            self.say("Invalid selection. Valid value is S")

    def return_to_previous(self):
        if blank(self.comm["cdemoToProgram"]):
            self.comm["cdemoToProgram"] = "COSGN00C"
        self.comm.update(cdemoFromTranid="CPVS", cdemoFromProgram="COPAUS0C", cdemoPgmContext=0)
        self.xctl.append(dict(program=self.comm["cdemoToProgram"].strip(), commarea=copy.deepcopy(self.comm)))
        raise Xctl

    def gather_details(self):
        self.comm["cdemoCpvsPageNum"] = 0
        if self.acct_id != LOW * 11:
            self.gather_account()
            self.initialize_rows()
            if self.found_summary:
                self.page_forward()

    def process_pf7(self):
        plan = self.plan("Backward", False)
        if plan["action"] == "ShowPrevious":
            self.comm["cdemoCpvsPageNum"] = plan["pageNumber"]
            self.key_save = self.comm["cdemoCpvsPaukeyPrevPg"][plan["pageNumber"] - 1]
            self.get_summary()
            self.comm["cdemoCpvsNextPageFlg"] = "Y"
            self.initialize_rows()
            self.page_forward()
        else:
            self.say("You are already at the top of the page...")

    def process_pf8(self):
        last = self.comm["cdemoCpvsPaukeyLast"]
        known = not blank(last)
        plan = self.plan("Forward", known)
        if known:
            self.key_save = last
            self.get_summary()
            self.reposition()
        else:
            self.key_save = LOW * 8
        if plan["action"] == "ShowNext":
            self.initialize_rows()
            self.page_forward()
        else:
            self.say("You are already at the bottom of the page...")

    def plan(self, direction, known):
        return self.w.scenarios.run(
            "moveSummaryPage", pageMoveFacts=dict(direction=direction, pageNumber=self.comm["cdemoCpvsPageNum"],
                                                  nextPageAvailable=self.comm["cdemoCpvsNextPageFlg"] == "Y", lastKeyKnown=known),
            pageMoveResult={})["pageMoveResult"]

    def page_forward(self):
        if self.error:
            return
        self.index = 1
        self.comm["cdemoCpvsPaukeyLast"] = LOW * 8
        while not (self.index > PAGE or self.auths_eof or self.error):
            if self.aid == "PF7" and self.index == 1:
                self.reposition()
            else:
                self.get_authorizations()
            if not self.auths_eof and not self.error:
                self.populate_row()
                self.index += 1
                key = key_image(self.detail["paAuthDate9c"], self.detail["paAuthTime9c"])
                self.comm["cdemoCpvsPaukeyLast"] = key
                if self.index == 2:
                    self.comm["cdemoCpvsPageNum"] += 1
                    self.comm["cdemoCpvsPaukeyPrevPg"][self.comm["cdemoCpvsPageNum"] - 1] = key
        if not self.auths_eof and not self.error:
            self.get_authorizations()
            self.comm["cdemoCpvsNextPageFlg"] = "N" if self.auths_eof or self.error else "Y"

    def read_detail(self, status, row, label):
        if status in ("  ", "FW"):
            self.auths_eof = False
            self.detail = dict(row)
        elif status in ("GE", "GB"):
            self.auths_eof = True
        else:
            self.error = True
            self.string_into(f" System error while {label} AUTH Details: Code:{status}")
            self.send()

    def get_authorizations(self):
        self.read_detail(*self.w.gnp(), "reading")

    def reposition(self):
        self.read_detail(*self.w.gnp(self.key_save), "repos.")

    def populate_row(self):
        d = self.detail
        n = self.index
        time = d["paAuthOrigTime"]
        text_time = f"{time[0:2]}:{time[2:4]}:{time[4:6]}"
        date = d["paAuthOrigDate"]
        text_date = f"{date[2:4]}/{date[4:6]}/{date[0:2]}"
        self.comm["cdemoCpvsAuthKeys"][n - 1] = key_image(d["paAuthDate9c"], d["paAuthTime9c"])
        self.put(f"TRNID0{n}", d["paTransactionId"])
        self.put(f"PDATE0{n}", text_date)
        self.put(f"PTIME0{n}", text_time)
        self.put(f"PTYPE0{n}", d["paAuthType"])
        self.put(f"PAPRV0{n}", "A" if d["paAuthRespCode"] == "00" else "D")
        self.put(f"PSTAT0{n}", d["paMatchStatus"])
        self.put(f"PAMT00{n}", edited(cents(d["paApprovedAmt"]), 8))
        self.attr(f"SEL000{n}", UNPROTECTED)

    def initialize_rows(self):
        for n in range(1, PAGE + 1):
            self.attr(f"SEL000{n}", PROTECTED)
            for name in ("TRNID0", "PDATE0", "PTIME0", "PTYPE0", "PAPRV0", "PSTAT0"):
                self.put(f"{name}{n}", "")
            self.put(f"PAMT00{n}", "")

    # --- CICS files ----------------------------------------------------------------------------------------
    def read(self, file, rows, key):
        forced = self.w.file_fail.get(file)
        if forced is not None:
            self.resp, self.reas = int(forced[0]), int(forced[1])
            return None
        row = rows.get(key)
        self.resp, self.reas = (0, 0) if row is not None else (13, 80)
        return row

    def gather_account(self):
        self.get_xref()
        self.get_account()
        self.get_customer()
        c, a = self.customer, self.account
        self.put("CUSTID", f"{int(c['custId']):09d}")
        first = c["custFirstName"].split(" ")[0] if c["custFirstName"] else ""
        last = c["custLastName"].split(" ")[0] if c["custLastName"] else ""
        self.put_string("CNAME", f"{first} {(c['custMiddleName'] + ' ')[:1]} {last}")
        self.put_string("ADDR001", f"{until_two_spaces(c['custAddrLine_1'])},{until_two_spaces(c['custAddrLine_2'])}")
        self.put_string("ADDR002", f"{until_two_spaces(c['custAddrLine_3'])},{fixed(c['custAddrStateCd'], 2)},{fixed(c['custAddrZip'], 5)[:5]}")
        self.put("PHONE1", c["custPhoneNum_1"])
        self.put("CREDLIM", edited(cents(a["acctCreditLimit"]), 8))
        self.put("CASHLIM", edited(cents(a["acctCashCreditLimit"]), 5))
        self.get_summary()
        if self.found_summary:
            s = self.summary
            self.put("APPRCNT", f"{abs(int(s['paApprovedAuthCnt'])) % 1000:03d}")
            self.put("DECLCNT", f"{abs(int(s['paDeclinedAuthCnt'])) % 1000:03d}")
            self.put("CREDBAL", edited(cents(s["paCreditBalance"]), 8))
            self.put("CASHBAL", edited(cents(s["paCashBalance"]), 5))
            self.put("APPRAMT", edited(cents(s["paApprovedAuthAmt"]), 5))
            self.put("DECLAMT", edited(cents(s["paDeclinedAuthAmt"]), 5))
        else:
            for name in ("APPRCNT", "DECLCNT", "CREDBAL", "CASHBAL", "APPRAMT", "DECLAMT"):
                self.put(name, "0" * self.table[name][1])

    def get_xref(self):
        key = self.acct_id
        row = self.read("CXACAIX", self.w.xrefs, key)
        if row is not None:
            self.xref = {**self.xref, **row}
            self.comm["cdemoCustId"] = int(self.xref["xrefCustId"])
            self.comm["cdemoCardNum"] = int(str(self.xref["xrefCardNum"]).strip() or 0)
        elif self.resp == 13:
            self.string_into(f"Account:{key} not found in XREF file. Resp:{self.resp:09d} Reas:{self.reas:09d}")
            self.send()
        else:
            self.error = True
            self.string_into(f"Account:{key} System error while reading XREF file. Resp:{self.resp:09d} Reas:{self.reas:09d}")
            self.send()

    def get_account(self):
        key = f"{int(self.xref['xrefAcctId']):011d}"
        row = self.read("ACCTDAT", self.w.accounts, key)
        if row is not None:
            self.account = {**self.account, **row}
        elif self.resp == 13:
            self.string_into(f"Account:{key} not found in ACCT file. Resp:{self.resp:09d} Reas:{self.reas:09d}")
            self.send()
        else:
            self.error = True
            self.string_into(f"Account:{key} System error while reading ACCT file. Resp:{self.resp:09d} Reas:{self.reas:09d}")
            self.send()

    def get_customer(self):
        key = f"{int(self.xref['xrefCustId']):09d}"
        row = self.read("CUSTDAT", self.w.customers, key)
        if row is not None:
            self.customer = {**self.customer, **row}
        elif self.resp == 13:
            self.string_into(f"Customer:{key} not found in CUST file. Resp:{self.resp:09d} Reas:{self.reas:09d}")
            self.send()
        else:
            self.error = True
            self.string_into(f"Customer:{key} System error while reading CUST file. Resp:{self.resp:09d} Reas:{self.reas:09d}")
            self.send()

    # --- IMS ---------------------------------------------------------------------------------------------------
    def schedule_psb(self):
        status = self.w.schd()
        if status == "TC":
            self.w.term()
            status = self.w.schd()
        if status in ("  ", "FW"):
            self.psb_scheduled = True
        else:
            self.error = True
            self.string_into(f" System error while scheduling PSB: Code:{status}")
            self.send()

    def get_summary(self):
        self.schedule_psb()
        status, row = self.w.gu_summary(self.comm["cdemoAcctId"])
        if status in ("  ", "FW"):
            self.found_summary = True
            self.summary = dict(row)
        elif status == "GE":
            self.found_summary = False
        else:
            self.error = True
            self.string_into(f" System error while reading AUTH Summary: Code:{status}")
            self.send()

    # --- screen --------------------------------------------------------------------------------------------------
    def send(self):
        if self.psb_scheduled:
            self.psb_scheduled = False
            self.w.syncpoint()
        self.put("TITLE01", TITLE1)
        self.put("TITLE02", TITLE2)
        self.put("TRNNAME", "CPVS")
        self.put("PGMNAME", "COPAUS0C")
        self.put("ERRMSG", self.message)
        self.sent = list(self.screen)


def until_two_spaces(text):
    """STRING ... DELIMITED BY '  ': everything before the first pair of spaces (the whole field when there is none)."""
    text = fixed(text, 50)
    cut = text.find("  ")
    return text if cut < 0 else text[:cut]


def s0c_job(case, scenarios):
    world = Case(case, scenarios)
    commarea = None if case.get("commarea") is None else copy.deepcopy({**COMMAREA, **case["commarea"]})
    steps = []
    for step in case.get("steps", []):
        aid = step.get("aid", "ENTER")
        result = Interaction(world, commarea, AIDS.get(aid, "OTHER"), step.get("set")).run()
        steps.append(result)
        if not result["returned"]:
            break
        commarea = result["commarea"]
    return world.observation(steps)
