"""COPAUS1C scaffolding: the CICS boundary of the authorization detail screen, IMS reads and the fraud link.

The decisions come from the generated S++ scenarios: chooseFraudAction (report or remove, from the flag on the row),
settleFraudAction (what the link and the replace add up to) and explainDeclineReason (the decline reason table).
This module reproduces the legacy boundary: the BMS map image, the COMMAREA, GU and GNP on the segments, the
LINK area with the 200-byte detail image, REPL, SYNCPOINT and ROLLBACK.
"""
import copy

from auth_a0c import DETAIL_DEFAULT, cents
from auth_cases import key_image
from auth_maps import layout
from auth_s0c import (COMMAREA as COMMAREA_0, LOW, MASKED, TITLE1, TITLE2, Case, Xctl, blank, edited, fixed, map_fields,
                      project_screen)

MAP = "COPAU01"
WIDTH = 602
GREEN, RED = "4", "2"
COMMAREA = {k: v for k, v in COMMAREA_0.items() if not k.startswith("cdemoCpvs")}
COMMAREA.update({
    "cdemoCpvdPauSelFlg": " ", "cdemoCpvdPauSelected": " " * 8, "cdemoCpvdPaukeyPrevPg": [" " * 8] * 20,
    "cdemoCpvdPaukeyLast": " " * 8, "cdemoCpvdPageNum": 0, "cdemoCpvdNextPageFlg": "N", "cdemoCpvdAuthKeys": [" " * 8] * 5,
    "cdemoCpvdFraudData": " " * 100,
})
AIDS = {"ENTER": "ENTER", "PF3": "PF3", "PF5": "PF5", "PF8": "PF8"}
REASONS_MISSING = "9999-ERROR"


def digits(text):
    """MOVE of alphanumeric text to an unsigned numeric receiver: the converted code reads a blank as zero (invalid data)."""
    return "".join(ch if ch in "0123456789" else "0" for ch in text)


def project_oracle(oracle):
    return project_screen(oracle, MAP)


def packed(value, digits):
    """COMP-3 image, one character per byte: the digits then a C (positive) or D (negative) sign nibble."""
    return bytes.fromhex(f"{abs(int(value)):0{digits}d}{'D' if int(value) < 0 else 'C'}").decode("latin-1")


def detail_image(d, key):
    """The 200-character image of PENDING-AUTH-DETAILS the converted program passes in the LINK area."""
    text = (key + fixed(d["paAuthOrigDate"], 6) + fixed(d["paAuthOrigTime"], 6) + fixed(d["paCardNum"], 16)
            + fixed(d["paAuthType"], 4) + fixed(d["paCardExpiryDate"], 4) + fixed(d["paMessageType"], 6)
            + fixed(d["paMessageSource"], 6) + fixed(d["paAuthIdCode"], 6) + fixed(d["paAuthRespCode"], 2)
            + fixed(d["paAuthRespReason"], 4) + f"{int(d['paProcessingCode']):06d}" + packed(cents(d["paTransactionAmt"]), 13)
            + packed(cents(d["paApprovedAmt"]), 13) + fixed(d["paMerchantCatagoryCode"], 4) + fixed(d["paAcqrCountryCode"], 3)
            + f"{int(d['paPosEntryMode']):02d}" + fixed(d["paMerchantId"], 15) + fixed(d["paMerchantName"], 22)
            + fixed(d["paMerchantCity"], 13) + fixed(d["paMerchantState"], 2) + fixed(d["paMerchantZip"], 9)
            + fixed(d["paTransactionId"], 15) + fixed(d["paMatchStatus"], 1) + fixed(d["paAuthFraud"], 1)
            + fixed(d["paFraudRptDate"], 8) + " " * 17)
    assert len(text) == 200, len(text)
    return text


class Interaction:
    def __init__(self, world, commarea, aid):
        self.w, self.aid = world, aid
        self.comm = copy.deepcopy(commarea) if commarea is not None else None
        self.table = layout(MAP)
        self.screen = [LOW] * WIDTH
        self.sent = None
        self.message = " " * 80
        self.error = False
        self.auths_eof = False
        self.psb_scheduled = False
        self.detail = dict(DETAIL_DEFAULT)
        self.buf_key = " " * 8  # PA-AUTHORIZATION-KEY, the first eight bytes of the details buffer
        self.acct = 0
        self.key = " " * 8
        self.xctl = []

    # --- map image ------------------------------------------------------------------------------------------
    def put(self, name, text):
        offset, length = self.table[name]
        self.screen[offset:offset + length] = fixed(text, length)

    def say(self, text):
        """MOVE of a literal or a field to WS-MESSAGE: padded with spaces."""
        self.message = fixed(text, 80)

    def string_into(self, text):
        """STRING ... INTO WS-MESSAGE without POINTER: only the characters sent are stored (D15)."""
        self.message = text[:80] + self.message[len(text):]

    def send(self):
        self.put("TITLE01", TITLE1)
        self.put("TITLE02", TITLE2)
        self.put("TRNNAME", "CPVD")
        self.put("PGMNAME", "COPAUS1C")
        self.put("ERRMSG", self.message)
        self.sent = list(self.screen)

    # --- main ----------------------------------------------------------------------------------------------
    def run(self):
        try:
            self.main()
        except Xctl:
            return dict(map=None, resp=None, xctl=self.xctl, returned=False)
        return dict(map=map_fields("".join(self.sent), MAP), resp=None, xctl=None, returned=True, transid="CPVD",
                    commarea=copy.deepcopy(self.comm))

    def main(self):
        if self.comm is None:
            self.comm = copy.deepcopy(COMMAREA)
            self.comm["cdemoCpvdNextPageFlg"] = " "  # INITIALIZE sets every alphanumeric item to spaces, D16
            self.comm["cdemoToProgram"] = "COPAUS0C"
            self.return_to_previous()
        self.comm["cdemoCpvdFraudData"] = " " * 100
        if self.comm["cdemoPgmContext"] != 1:
            self.comm["cdemoPgmContext"] = 1
            self.process_enter()
            self.send()
        elif self.aid == "ENTER":
            self.process_enter()
            self.send()
        elif self.aid == "PF3":
            self.comm["cdemoToProgram"] = "COPAUS0C"
            self.return_to_previous()
        elif self.aid == "PF5":
            self.mark_fraud()
            self.send()
        elif self.aid == "PF8":
            self.process_pf8()
            self.send()
        else:
            self.process_enter()
            self.message = fixed("Invalid key pressed. Please see below...         ", 80)
            self.send()

    def return_to_previous(self):
        self.comm.update(cdemoFromTranid="CPVD", cdemoFromProgram="COPAUS1C", cdemoPgmContext=0)
        self.xctl.append(dict(program=self.comm["cdemoToProgram"].strip(), commarea=copy.deepcopy(self.comm)))
        raise Xctl

    # --- paragraphs ----------------------------------------------------------------------------------------------
    def process_enter(self):
        self.screen = [LOW] * WIDTH
        if not blank(self.comm["cdemoCpvdPauSelected"]):
            self.acct, self.key = self.comm["cdemoAcctId"], self.comm["cdemoCpvdPauSelected"]
            self.read_auth_record()
            if self.psb_scheduled:
                self.psb_scheduled = False
                self.w.syncpoint()
        else:
            self.error = True
        self.populate()

    def mark_fraud(self):
        self.acct, self.key = self.comm["cdemoAcctId"], self.comm["cdemoCpvdPauSelected"]
        self.read_auth_record()
        action = self.w.scenarios.run("chooseFraudAction", fraudState=dict(fraudFlag=self.detail["paAuthFraud"]),
                                      fraudRequest={})["fraudRequest"]["action"]
        remove = action == "RemoveFraud"
        self.detail["paAuthFraud"] = "R" if remove else "F"
        area = dict(wsFrdAction="R" if remove else "F", wsFrdUpdateStatus=" ", wsFrdActMsg=" " * 50,
                    wsFrdAcctId=self.comm["cdemoAcctId"], wsFrdCustId=self.comm["cdemoCustId"],
                    wsFraudAuthRecord=detail_image(self.detail, self.buf_key))
        self.w.fraud_calls.append(dict(area))
        area.update(self.w.case.get("fraud") or {})
        service_ok = area["wsFrdUpdateStatus"] == "S"
        replaced, code = False, "  "
        if service_ok:
            code = self.w.repl(self.detail)
            replaced = code in ("  ", "FW")
        outcome = self.w.scenarios.run(
            "settleFraudAction", fraudResultFacts=dict(action=action, linkSucceeded=True, serviceSucceeded=service_ok,
                                                       replaceSucceeded=replaced), fraudResult={})["fraudResult"]["outcome"]
        if outcome in ("Reported", "Removed"):
            self.w.syncpoint()
            self.say("AUTH FRAUD REMOVED..." if outcome == "Removed" else "AUTH MARKED FRAUD...")
        elif outcome == "Refused":
            self.say(area["wsFrdActMsg"])
        elif outcome == "ReplaceFailed":
            self.error = True
            self.string_into(f" System error while FRAUD Tagging, ROLLBACK||{code}")
            self.send()
        self.comm["cdemoCpvdPauSelected"] = self.buf_key
        self.populate()

    def process_pf8(self):
        self.acct, self.key = self.comm["cdemoAcctId"], self.comm["cdemoCpvdPauSelected"]
        self.read_auth_record()
        self.read_next()
        if self.psb_scheduled:
            self.psb_scheduled = False
            self.w.syncpoint()
        if self.auths_eof:
            self.say("Already at the last Authorization...")
        else:
            self.comm["cdemoCpvdPauSelected"] = self.buf_key
            self.populate()

    def populate(self):
        if self.error:
            return
        d = self.detail
        date, time = d["paAuthOrigDate"], d["paAuthOrigTime"]
        self.put("CARDNUM", d["paCardNum"])
        self.put("AUTHDT", f"{digits(date[2:4])}/{digits(date[4:6])}/{digits(date[0:2])}")
        self.put("AUTHTM", f"{time[0:2]}:{time[2:4]}:{time[4:6]}")
        self.put("AUTHAMT", edited(cents(d["paApprovedAmt"]), 8))
        approved = d["paAuthRespCode"] == "00"
        self.put("AUTHRSP", "A" if approved else "D")
        self.screen[self.table["AUTHRSP"][0] - 4] = GREEN if approved else RED
        found = self.w.scenarios.run("explainDeclineReason", declineReasonQuery=dict(code=d["paAuthRespReason"]),
                                     declineReasonResult={})["declineReasonResult"]
        if found["found"]:
            self.put("AUTHRSN", fixed(d["paAuthRespReason"], 4) + "-" + fixed(found["description"], 15))
        else:
            self.put("AUTHRSN", REASONS_MISSING)
        self.put("AUTHCD", f"{int(d['paProcessingCode']):06d}")
        self.put("POSEMD", f"{int(d['paPosEntryMode']):02d}")
        self.put("AUTHSRC", d["paMessageSource"])
        self.put("MCCCD", d["paMerchantCatagoryCode"])
        self.put("CRDEXP", d["paCardExpiryDate"][0:2] + "/" + d["paCardExpiryDate"][2:4])
        self.put("AUTHTYP", d["paAuthType"])
        self.put("TRNID", d["paTransactionId"])
        self.put("AUTHMTC", d["paMatchStatus"])
        if d["paAuthFraud"] in ("F", "R"):
            self.put("AUTHFRD", d["paAuthFraud"] + "-" + d["paFraudRptDate"])
        else:
            self.put("AUTHFRD", "-")
        self.put("MERNAME", d["paMerchantName"])
        self.put("MERID", d["paMerchantId"])
        self.put("MERCITY", d["paMerchantCity"])
        self.put("MERST", d["paMerchantState"])
        self.put("MERZIP", d["paMerchantZip"])

    # --- IMS --------------------------------------------------------------------------------------------------------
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

    def loaded(self, row):
        self.detail = dict(row)
        self.buf_key = key_image(row["paAuthDate9c"], row["paAuthTime9c"])

    def read_auth_record(self):
        self.schedule_psb()
        self.buf_key = self.key
        status, _ = self.w.gu_summary(self.acct)
        if status in ("  ", "FW"):
            self.auths_eof = False
        elif status in ("GE", "GB"):
            self.auths_eof = True
        else:
            self.error = True
            self.string_into(f" System error while reading Auth Summary: Code:{status}")
            self.send()
        if not self.auths_eof:
            status, row = self.w.gnp(self.key)
            if status in ("  ", "FW"):
                self.auths_eof = False
                self.loaded(row)
            elif status in ("GE", "GB"):
                self.auths_eof = True
            else:
                self.error = True
                self.string_into(f" System error while reading Auth Details: Code:{status}")
                self.send()

    def read_next(self):
        status, row = self.w.gnp()
        if status in ("  ", "FW"):
            self.auths_eof = False
            self.loaded(row)
        elif status in ("GE", "GB"):
            self.auths_eof = True
        else:
            self.error = True
            self.string_into(f" System error while reading next Auth: Code:{status}")
            self.send()


def s1c_job(case, scenarios):
    world = Case(case, scenarios)
    commarea = None if case.get("commarea") is None else copy.deepcopy({**COMMAREA, **case["commarea"]})
    steps = []
    for step in case.get("steps", []):
        result = Interaction(world, commarea, AIDS.get(step.get("aid", "ENTER"), "OTHER")).run()
        steps.append(result)
        if not result["returned"]:
            break
        commarea = result["commarea"]
    return world.observation(steps)
