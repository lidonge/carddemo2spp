"""COPAUA0C scaffolding: MQ request loop, CICS file reads, IMS segments and the error log around the S++ decisions.

The decisions (approve or decline, response code and reason, summary totals, the descending detail key) come from the
generated S++ scenario authorizeCard. This module only reproduces the legacy boundary: message parsing, working-storage
carry-over between messages, the 200-byte reply buffer, IMS statuses and the CSSL error log record.
"""
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal

FIELDS = [("auth_date", 6), ("auth_time", 6), ("card", 16), ("auth_type", 4), ("expiry", 4), ("msg_type", 6),
          ("msg_source", 6), ("proc", 6), ("amt_an", 13), ("mcc", 4), ("country", 3), ("pos", 2),
          ("merchant_id", 15), ("merchant_name", 22), ("city", 13), ("state", 2), ("zip", 9), ("txn_id", 15)]
NUMERIC = {"proc", "pos"}
DETAIL_DEFAULT = {
    "paAuthDate9c": 0, "paAuthTime9c": 0, "paAuthOrigDate": " " * 6, "paAuthOrigTime": " " * 6, "paCardNum": " " * 16,
    "paAuthType": " " * 4, "paCardExpiryDate": " " * 4, "paMessageType": " " * 6, "paMessageSource": " " * 6,
    "paAuthIdCode": " " * 6, "paAuthRespCode": "  ", "paAuthRespReason": " " * 4, "paProcessingCode": 0,
    "paTransactionAmt": "0.00", "paApprovedAmt": "0.00", "paMerchantCatagoryCode": " " * 4,
    "paAcqrCountryCode": " " * 3, "paPosEntryMode": 0, "paMerchantId": " " * 15, "paMerchantName": " " * 22,
    "paMerchantCity": " " * 13, "paMerchantState": "  ", "paMerchantZip": " " * 9, "paTransactionId": " " * 15,
    "paMatchStatus": " ", "paAuthFraud": " ", "paFraudRptDate": " " * 8,
}
REPLY_BUFFER = 200
REQUEST_BUFFER = 500
PROCESS_LIMIT = 500
SUMMARY_DEFAULT = {"paAcctId": 0, "paCustId": 0, "paAuthStatus": " ", "paAccountStatus": ["  "] * 5,
                   "paCreditLimit": "0.00", "paCashLimit": "0.00", "paCreditBalance": "0.00", "paCashBalance": "0.00",
                   "paApprovedAuthCnt": 0, "paDeclinedAuthCnt": 0, "paApprovedAuthAmt": "0.00",
                   "paDeclinedAuthAmt": "0.00"}
MONEY = {"paCreditLimit", "paCashLimit", "paCreditBalance", "paCashBalance", "paApprovedAuthAmt", "paDeclinedAuthAmt",
         "paTransactionAmt", "paApprovedAmt"}


def cents(text):
    return int((Decimal(str(text)) * 100).to_integral_value(rounding=ROUND_DOWN))


def money(value):
    sign = "-" if value < 0 else ""
    return f"{sign}{abs(value) // 100}.{abs(value) % 100:02d}"


def fixed(text, width, pad=" "):
    text = str(text)
    return text[:width] if len(text) >= width else text + pad * (width - len(text))


def numval(text):
    """FUNCTION NUMVAL on the 13-character amount text: optional sign, digits, optional decimals."""
    text = text.strip()
    if not text:
        raise ValueError("Invalid NUMVAL argument")
    return Decimal(text)


def edited_amount(cents_value):
    """PIC -zzzzzzzzz9.99: fixed sign position, zero-suppressed integer digits."""
    body = f"{abs(cents_value) // 100}.{abs(cents_value) % 100:02d}"
    return ("-" if cents_value < 0 else " ") + body.rjust(13)


class Stop(Exception):
    """EXEC CICS RETURN after a critical error: the task ends."""


class Run:
    def __init__(self, case, scenarios):
        self.case, self.scenarios = case, scenarios
        self.clock = datetime.fromtimestamp(int(case.get("clock", 1796515200)), timezone.utc)
        self.request = {name: " " * width for name, width in FIELDS}
        for name in NUMERIC:
            self.request[name] = 0
        self.amount_cents = 0
        self.card_detail = " " * 16  # PA-CARD-NUM of the details buffer, set when a detail is built
        self.account = {"acctCurrBal": 0, "acctCreditLimit": 0, "acctCashCreditLimit": 0}
        self.xref = {"xrefCustId": 0, "xrefAcctId": 0}
        self.summary = dict(SUMMARY_DEFAULT)
        self.flags = {"summary": False, "card": False, "account": False, "customer": False}
        self.log_record = dict(errCode_1=" " * 9, errCode_2=" " * 9, errEventKey=" " * 20, errLocation="    ",
                               errLevel=" ", errSubsystem=" ", errMessage=" " * 50)
        self.errors, self.replies = [], []
        self.reply_buffer, self.reply_pointer = list(" " * REPLY_BUFFER), 1
        self.summaries = {int(s["paAcctId"]): self._summary_row(s) for s in case.get("summaries", [])}
        self.details = [dict(DETAIL_DEFAULT, **{k: (money(cents(v)) if k in MONEY else v) for k, v in d.items() if k != "_acct"},
                             _acct=int(d["_acct"])) for d in case.get("details", [])]
        self.detail_amount_cents = 0  # PA-TRANSACTION-AMT of the details buffer, built only when a detail is inserted
        self.xrefs = {str(x["xrefCardNum"]).strip(): x for x in case.get("xrefs", [])}
        self.accounts = {int(a["acctId"]): a for a in case.get("accounts", [])}
        self.customers = {int(c["custId"]): c for c in case.get("customers", [])}
        self.queue = list(case.get("messages", []))
        self.mq = case.get("mq") or {}
        self.dli_fail = case.get("dliFail") or {}
        self.file_fail = case.get("fileFail") or {}
        self.get_calls = 0
        self.opened = self.closed = False
        self.scheduled = False

    @staticmethod
    def _summary_row(seed):
        row = dict(SUMMARY_DEFAULT)
        row.update(seed)
        for name in MONEY & set(row):
            row[name] = money(cents(row[name]))
        return row

    # --- boundary pieces -------------------------------------------------------------------------------------
    def log(self, location, level, subsystem, message, code1=None, code2=None, key=None):
        record = self.log_record
        record.update(errLocation=location, errLevel=level, errSubsystem=subsystem, errMessage=fixed(message, 50))
        if code1 is not None:
            record["errCode_1"] = fixed(code1, 9)
        if code2 is not None:
            record["errCode_2"] = fixed(code2, 9)
        if key is not None:
            record["errEventKey"] = fixed(key, 20)
        stamp = self.clock
        self.errors.append(dict(queue="CSSL", errDate=stamp.strftime("%y%m%d"), errTime=stamp.strftime("%H%M%S"),
                                errApplication="CP00    ", errProgram="COPAUA0C", **record))
        if level == "C":
            self.terminate()
            raise Stop

    def terminate(self):
        if self.opened and not self.closed:
            fail = self.mq.get("close")
            if fail:
                self.log("M005", "W", "M", "FAILED TO CLOSE REQUEST MQ", f"{fail[0]:09d}", f"{fail[1]:09d}")
            else:
                self.closed = True

    def critical_mq(self, location, message, pair, key=None, subsystem="M"):
        self.log(location, "C", subsystem, message, f"{pair[0]:09d}", f"{pair[1]:09d}", key)

    # --- main flow ---------------------------------------------------------------------------------------------
    def go(self):
        try:
            self.initialize()
            self.process_all()
            self.terminate()
        except Stop:
            pass

    def initialize(self):
        if self.mq.get("open"):
            self.critical_mq("M001", "REQ MQ OPEN ERROR", self.mq["open"])
        self.opened = True
        self.read_request()

    def read_request(self):
        self.get_calls += 1
        injected = (self.mq.get("get") or {}).get(str(self.get_calls))
        if injected:
            self.message = None
            self.critical_mq("M003", "FAILED TO READ REQUEST MQ", injected, self.card_detail, "C")
        if not self.queue:
            self.more = False
            return
        message = self.queue[0]
        if len(message["data"]) > REQUEST_BUFFER:
            self.critical_mq("M003", "FAILED TO READ REQUEST MQ", [2, 2080], self.card_detail, "C")
        self.queue.pop(0)
        self.message, self.more = message, True

    def process_all(self):
        self.more = getattr(self, "more", False)
        processed = 0
        while self.more:
            self.extract()
            self.authorize()
            processed += 1
            self.scheduled = False
            if processed > PROCESS_LIMIT:
                break
            self.read_request()

    def extract(self):
        parts = self.message["data"].split(",")
        for (name, width), text in zip(FIELDS, parts):
            if name in NUMERIC:
                self.request[name] = int(text) if text.strip().isdigit() else 0
            else:
                self.request[name] = fixed(text, width)
        edited = numval(self.request["amt_an"]).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        self.amount_cents = int(edited * 100)

    def schedule(self):
        status = self.dli_fail.get("SCHD")
        if status:
            self.log("I001", "C", "I", "IMS SCHD FAILED", status)
        self.scheduled = True

    def authorize(self):
        self.schedule()
        card = self.request["card"]
        self.flags["card"] = self.flags["account"] = True
        pair = self.file_fail.get("CCXREF")
        if pair:
            self.log("C001", "C", "C", "FAILED TO READ XREF FILE", f"{pair[0]:09d}", f"{pair[1]:09d}", card)
        xref = self.xrefs.get(card.strip())
        if xref is None:
            self.flags["card"] = self.flags["account"] = False
            self.log("A001", "W", "A", "CARD NOT FOUND IN XREF", key=card)
        else:
            self.xref = xref
            acct_key = f"{int(xref['xrefAcctId']):011d}"
            self.read_account(acct_key, int(xref["xrefAcctId"]))
            self.read_customer(int(xref["xrefCustId"]))
            self.read_summary(int(xref["xrefAcctId"]))
        facts = self.facts()
        request = self.scenarios.run(
            "authorizeCard", authorizationFacts=facts, authorizationDecision={},
            summaryPosting=self.posting(), summaryTotals={},
            authorizationClock=dict(julianDay=int(self.clock.strftime("%y%j")),
                                    timeOfDay=int(self.clock.strftime("%H%M%S")), milliseconds=0),
            authorizationKey={})
        decision = request["authorizationDecision"]
        self.send_reply(decision)
        if self.flags["card"]:
            self.write_database(decision, request["summaryTotals"], request["authorizationKey"])

    def read_account(self, key, number):
        pair = self.file_fail.get("ACCTDAT")
        if pair:
            self.log("C002", "C", "C", "FAILED TO READ ACCT FILE", f"{pair[0]:09d}", f"{pair[1]:09d}", key)
        record = self.accounts.get(number)
        if record is None:
            self.flags["account"] = False
            self.log("A002", "W", "A", "ACCT NOT FOUND IN XREF", key=key)
        else:
            self.flags["account"] = True
            self.account = dict(acctCurrBal=cents(record.get("acctCurrBal", 0)),
                                acctCreditLimit=cents(record.get("acctCreditLimit", 0)),
                                acctCashCreditLimit=cents(record.get("acctCashCreditLimit", 0)))

    def read_customer(self, number):
        key = f"{number:09d}"
        pair = self.file_fail.get("CUSTDAT")
        if pair:
            self.log("C003", "C", "C", "FAILED TO READ CUST FILE", f"{pair[0]:09d}", f"{pair[1]:09d}", key)
        if number not in self.customers:
            self.flags["customer"] = False
            self.log("A003", "W", "A", "CUST NOT FOUND IN XREF", key=key)
        else:
            self.flags["customer"] = True

    def read_summary(self, number):
        status = self.dli_fail.get("GU")
        if status is None:
            status = "  " if number in self.summaries else "GE"
        if status == "  ":
            self.summary = dict(self.summaries[number], paAccountStatus=list(self.summaries[number]["paAccountStatus"]))
        self.flags["summary"] = status == "  "
        if status not in ("  ", "GE"):
            self.log("I002", "C", "I", "IMS GET SUMMARY FAILED", status, key=self.card_detail)

    def facts(self):
        s = self.summary
        return dict(cardKnown=self.flags["card"], accountKnown=self.flags["account"],
                    customerKnown=self.flags["customer"], summaryKnown=self.flags["summary"],
                    amountCents=self.amount_cents, summaryLimitCents=cents(s["paCreditLimit"]),
                    summaryBalanceCents=cents(s["paCreditBalance"]), accountLimitCents=self.account["acctCreditLimit"],
                    accountBalanceCents=self.account["acctCurrBal"])

    def posting(self):
        s = self.summary
        fresh = not self.flags["summary"]
        zero = lambda name: 0 if fresh else cents(s[name])
        return dict(amountCents=self.detail_amount_cents, approvedCount=0 if fresh else s["paApprovedAuthCnt"],
                    declinedCount=0 if fresh else s["paDeclinedAuthCnt"], approvedAmountCents=zero("paApprovedAuthAmt"),
                    declinedAmountCents=zero("paDeclinedAuthAmt"), creditBalanceCents=zero("paCreditBalance"),
                    cashBalanceCents=zero("paCashBalance"))

    def send_reply(self, decision):
        items = [self.request["card"], ",", self.request["txn_id"], ",", self.request["auth_time"], ",",
                 decision["responseCode"], ",", decision["reason"], ",", edited_amount(decision["approvedCents"]), ","]
        position = self.reply_pointer
        for item in items:  # STRING ... WITH POINTER: stops at the first item that does not fit, no ON OVERFLOW
            if position > REPLY_BUFFER:
                break
            taken = item[:REPLY_BUFFER - position + 1]
            self.reply_buffer[position - 1:position - 1 + len(taken)] = taken
            position += len(taken)
            if len(taken) < len(item):
                break
        self.reply_pointer = position
        pair = self.mq.get("put")
        if pair:
            self.critical_mq("M004", "FAILED TO PUT ON REPLY MQ", pair, self.card_detail)
        self.replies.append(dict(queue=self.message["replyq"].rstrip()[:48],
                                 correlid=fixed(self.message["correlid"], 24, "\0"),
                                 data="".join(self.reply_buffer)[:position]))

    def write_database(self, decision, totals, key):
        number = int(self.xref["xrefAcctId"])
        found = self.flags["summary"]
        if not found:
            self.summary = dict(self.summary, paAcctId=number, paCustId=int(self.xref["xrefCustId"]),
                                paCreditLimit="0.00", paCashLimit="0.00", paCreditBalance="0.00",
                                paCashBalance="0.00", paApprovedAuthCnt=0, paDeclinedAuthCnt=0,
                                paApprovedAuthAmt="0.00", paDeclinedAuthAmt="0.00")
        s = self.summary
        s["paCreditLimit"] = money(self.account["acctCreditLimit"])
        s["paCashLimit"] = money(self.account["acctCashCreditLimit"])
        s["paApprovedAuthCnt"], s["paDeclinedAuthCnt"] = totals["approvedCount"], totals["declinedCount"]
        s["paApprovedAuthAmt"] = money(totals["approvedAmountCents"])
        s["paDeclinedAuthAmt"] = money(totals["declinedAmountCents"])
        s["paCreditBalance"] = money(totals["creditBalanceCents"])
        s["paCashBalance"] = money(totals["cashBalanceCents"])
        status = self.dli_fail.get("REPL") if found else self.dli_fail.get("ISRT:PAUTSUM0", self.dli_fail.get("ISRT"))
        if not status:
            if found:
                self.summaries[number] = dict(s, paAccountStatus=list(s["paAccountStatus"]))
            elif number in self.summaries:
                status = "II"
            else:
                self.summaries[number] = dict(s, paAccountStatus=list(s["paAccountStatus"]))
        if status:
            self.log("I003", "C", "I", "IMS UPDATE SUMRY FAILED", status, key=self.card_detail)
        self.insert_detail(decision, key, number)

    def insert_detail(self, decision, key, number):
        r = self.request
        self.card_detail = r["card"]
        self.detail_amount_cents = self.amount_cents
        detail = {
            "paAuthDate9c": key["dateComplement"], "paAuthTime9c": key["timeComplement"],
            "paAuthOrigDate": r["auth_date"], "paAuthOrigTime": r["auth_time"], "paCardNum": r["card"],
            "paAuthType": r["auth_type"], "paCardExpiryDate": r["expiry"], "paMessageType": r["msg_type"],
            "paMessageSource": r["msg_source"], "paAuthIdCode": r["auth_time"],
            "paAuthRespCode": decision["responseCode"], "paAuthRespReason": decision["reason"],
            "paProcessingCode": r["proc"], "paTransactionAmt": money(self.amount_cents),
            "paApprovedAmt": money(decision["approvedCents"]), "paMerchantCatagoryCode": r["mcc"],
            "paAcqrCountryCode": r["country"], "paPosEntryMode": r["pos"], "paMerchantId": r["merchant_id"],
            "paMerchantName": r["merchant_name"], "paMerchantCity": r["city"], "paMerchantState": r["state"],
            "paMerchantZip": r["zip"], "paTransactionId": r["txn_id"],
            "paMatchStatus": "P" if decision["approved"] else "D", "paAuthFraud": " ", "paFraudRptDate": " " * 8,
        }
        status = self.dli_fail.get("ISRT:PAUTDTL1", self.dli_fail.get("ISRT"))
        if status is None and any(d["_acct"] == number and d["paAuthDate9c"] == detail["paAuthDate9c"]
                                  and d["paAuthTime9c"] == detail["paAuthTime9c"] for d in self.details):
            status = "II"
        if status is None:
            self.details.append(dict(detail, _acct=number))
        else:
            self.log("I004", "C", "I", "IMS INSERT DETL FAILED", status, key=self.card_detail)

    # --- observation ---------------------------------------------------------------------------------------------
    def observation(self):
        database = []
        for number in sorted(self.summaries):
            database.append(dict(segment="PAUTSUM0", account=str(number), fields=self.summaries[number]))
        for row in sorted(self.details, key=lambda d: (d["_acct"], d["paAuthDate9c"], d["paAuthTime9c"])):
            database.append(dict(segment="PAUTDTL1", account=str(row["_acct"]),
                                 fields={k: v for k, v in row.items() if k != "_acct"}))
        return dict(error=None, replies=self.replies, database=database, errorLog=self.errors,
                    mqOpened=self.opened, mqClosed=self.closed)


def a0c_job(case, scenarios):
    run = Run(case, scenarios)
    run.go()
    return run.observation()
