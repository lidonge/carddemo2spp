#!/usr/bin/env python3
"""Scratch source patches for cb2j gaps found while building the authorization oracles.

Each patch is an exact textual replacement that must match; an unmatched patch aborts the build so a
fixed converter is noticed. The generated tree is a private scratch copy; the converter is untouched.
Defect ids refer to evidence/auth-oracle.md.
"""
import re
import sys
from pathlib import Path

CLOCK = ("(System.currentTimeMillis() / 1000L)", "free.carddemo.oracle.Runtime.seconds()")

# D1b: FUNCTION CURRENT-DATE feeds the screen header; the oracle needs the fixed case clock.
# D8: EXEC CICS XCTL is emitted as a LINK that returns, so the statements after it still run.
XCTL = ("CicsRuntime.link(", "free.carddemo.oracle.Runtime.xctl(")
# D9: the service wrapper copies the received BMS map into working storage with a group copy that
# transfers nothing for a CellValue-backed map, so every field arrives blank.
MAP0 = ("this.copau00.copau0ai.copy(copau0ai);",
        "this.copau00.copau0ai.copau0ai.$cobolBytes(copau0ai.copau0ai.$cobolBytes());")
MAP1 = ("this.copau01.copau1ai.copy(copau1ai);",
        "this.copau01.copau1ai.copau1ai.$cobolBytes(copau1ai.copau1ai.$cobolBytes());")
# D10: DFHCOMMAREA is decoded with a group stringValue image that loses numeric and alias fields;
# the oracle restores the COMMAREA fields the previous RETURN passed instead.
COMM = ("carddemoCommarea.copy(CobolString.value(CobolString.subvalue(CobolGroup.stringValue(dfhcommarea),1,cics_eibCalen())));",
        "free.carddemo.oracle.Runtime.restoreCommarea(carddemoCommarea);")
CURRENT_DATE = ("Function.currentDate()", "free.carddemo.oracle.Runtime.currentDate()")

# D12: MOVE of a PIC S9(11) COMP-3 item to PIC X(6) is emitted as the decimal text cut to 6 characters.
ACCT_SSA = ("CobolString.fixed(CobolString.value(pendingAuthSummary.paAcctId),6)",
            "free.carddemo.oracle.Patch.packedAccount(pendingAuthSummary.paAcctId)")

# D13: MOVE of an unsigned PIC 9(9) DISPLAY item to PIC X(20) is emitted as the integer text without its zeros.
CUST_KEY = ("CobolString.fixed(CobolString.value(CellNumberCodec.readDisplay(wsVariables.wsXrefRid.wsCardRidCustId, 0, 9).intValueExact()), 20)",
            "CobolString.fixed(String.format(java.util.Locale.ROOT, \"%09d\", CellNumberCodec.readDisplay(wsVariables.wsXrefRid.wsCardRidCustId, 0, 9).intValueExact()), 20)")

# D14: UNSTRING INTO an alphanumeric item that has no copybook alias (WS-TRANSACTION-AMT-AN, PIC X(13)) stores the
# delimited text as is, with no truncation or padding to the receiving width.
AMOUNT_TEXT = ("wsVariables.wsTransactionAmtAn=value;", "wsVariables.wsTransactionAmtAn=CobolString.fixed(value, 13);")

# D4 (screens): the same numeric-edited MOVE gap for the screen amounts, PIC -zzzzzzz9.99 and PIC -zzzz9.99.
def edit(target, source, digits, fixed=None):
    old = f"wsVariables.{target}=CobolString.value({source});"
    if fixed:
        old = f"wsVariables.{target}=CobolString.fixed(CobolString.value({source}),{fixed});"
    return (old, f"wsVariables.{target}=free.carddemo.oracle.Patch.editMinusZ({source},{digits},2);")


AUTH_AMT = edit("wsAuthAmt", "pendingAuthDetails.paApprovedAmt", 8)
SCREEN_AMOUNTS = [
    AUTH_AMT,
    edit("wsDisplayAmt12", "cvact01y.accountRecord.acctCreditLimit", 8),
    edit("wsDisplayAmt9", "cvact01y.accountRecord.acctCashCreditLimit", 5, 9),
    edit("wsDisplayAmt12", "pendingAuthSummary.paCreditBalance", 8, 12),
    edit("wsDisplayAmt9", "pendingAuthSummary.paCashBalance", 5, 9),
    edit("wsDisplayAmt9", "pendingAuthSummary.paApprovedAuthAmt", 5, 9),
    edit("wsDisplayAmt9", "pendingAuthSummary.paDeclinedAuthAmt", 5, 9),
]

# D13 (screens): a PIC 9(09) DISPLAY item that is a STRING sending item is emitted as the integer text without zeros.
RESP_DIS = [("StringUtil.substring(wsVariables.%s,Integer.MAX_VALUE)" % name,
             'String.format(java.util.Locale.ROOT, "%%09d", wsVariables.%s)' % name) for name in ("wsRespCdDis", "wsReasCdDis")]

# D13c (screens): MOVE of PIC 9(11) CDEMO-ACCT-ID to PIC X(11) items (WS-ACCT-ID, ACCTIDO) is emitted as the integer text without zeros.
ACCT_ID_MOVE = [
    ("wsVariables.wsAcctId=CobolString.value(carddemoCommarea.cdemoAccountInfo.cdemoAcctId);",
     'wsVariables.wsAcctId=String.format(java.util.Locale.ROOT, "%011d", carddemoCommarea.cdemoAccountInfo.cdemoAcctId);'),
    ("copau00.copau0ai.copau0ai.characters(169, 11, carddemoCommarea.cdemoAccountInfo.cdemoAcctId, true);",
     'copau00.copau0ai.copau0ai.characters(169, 11, String.format(java.util.Locale.ROOT, "%011d", carddemoCommarea.cdemoAccountInfo.cdemoAcctId), true);'),
]

# D16: INITIALIZE of the COMMAREA group is emitted as a new object, which re-applies the VALUE clause of the
# next-page switch ('N'); COBOL INITIALIZE sets every alphanumeric item to spaces and ignores VALUE.
INIT_COMMAREA = ("carddemoCommarea=new CarddemoCommarea_Ext();",
                 'carddemoCommarea=new CarddemoCommarea_Ext(); carddemoCommarea.cdemoCpvsInfo.cdemoCpvsNextPageFlg=" ";')

# D17: MOVE of a PIC S9(4) COMP count to the unsigned PIC 9(03) WS-DISPLAY-COUNT keeps all four digits, so the later
# 3-character store keeps the leftmost digits; COBOL drops the high-order digits and the sign (1234 becomes 234).
DISPLAY_COUNT = [(f"wsVariables.wsDisplayCount=pendingAuthSummary.{name};",
                  f"wsVariables.wsDisplayCount=Math.abs(pendingAuthSummary.{name}) % 1000;")
                 for name in ("paApprovedAuthCnt", "paDeclinedAuthCnt")]

INIT_COMMAREA_1 = ("carddemoCommarea=new CarddemoCommarea_Ext();",
                   'carddemoCommarea=new CarddemoCommarea_Ext(); carddemoCommarea.cdemoCpvdInfo.cdemoCpvdNextPageFlg=" ";')

# D15: STRING INTO a receiver without POINTER stores only the characters it sends; the generated code replaces the whole
# receiver and pads it with spaces. Regular expressions: every such statement in the program must match.
STRING_MESSAGE = (re.compile(r"wsVariables\.wsMessage = CobolString\.fixed\((.*), 80\);"),
                  r"wsVariables.wsMessage = free.carddemo.oracle.Patch.stringInto(wsVariables.wsMessage, \1, 80);")
STRING_MAP = (re.compile(r"(copau00\.copau0ai\.copau0ai)\.characters\((\d+), (\d+), (StringUtil\.substring\(.*), false\);"),
              r"free.carddemo.oracle.Patch.stringIntoCells(\1, \2, \3, \4);")

COMMON = [
    # D1: ASKTIME reads the wall clock; the oracle needs the fixed case clock.
    CLOCK,
]

PATCHES = {
    "COPAUA0C": COMMON + [
        # D2: UNSTRING INTO a numeric receiver emits a getter call as the assignment target.
        ("pendingAuthRequest.getPaRqProcessingCode()=value;",
         "pendingAuthRequest.setPaRqProcessingCode(CobolNumeric.toInteger(value));"),
        ("pendingAuthRequest.getPaRqPosEntryMode()=value;",
         "pendingAuthRequest.setPaRqPosEntryMode(CobolNumeric.toInteger(value));"),
        # D3: COMPUTE into a numeric-edited item (PIC +9(10).99) assigns a BigDecimal to a String field.
        ("pendingAuthRequest.paRqTransactionAmt=Function.numval(wsVariables.wsTransactionAmtAn);",
         "pendingAuthRequest.paRqTransactionAmt=free.carddemo.oracle.Patch.editSigned("
         "Function.numval(wsVariables.wsTransactionAmtAn),10,2);"),
        # D4: MOVE to a numeric-edited item (PIC -zzzzzzzzz9.99) ignores the edit picture.
        ("wsVariables.wsApprovedAmtDis=CobolString.fixed(CobolString.value(wsVariables.wsApprovedAmt),14);",
         "wsVariables.wsApprovedAmtDis=free.carddemo.oracle.Patch.editMinusZ(wsVariables.wsApprovedAmt,10,2);"),
        # D5: the READ key reads the stale alias copy of the COPY item instead of the live record field.
        ("readRecord(wsVariables.wsCcxrefFile, cvact03y.xrefCardNum,",
         "readRecord(wsVariables.wsCcxrefFile, cvact03y.cardXrefRecord.xrefCardNum,"),
        (*ACCT_SSA, 2),
        (*CUST_KEY, 2),
        AMOUNT_TEXT,
    ],
    "COPAUS0C": [CURRENT_DATE, XCTL, MAP0, COMM, (*ACCT_SSA, 1), *SCREEN_AMOUNTS, *RESP_DIS, *ACCT_ID_MOVE, INIT_COMMAREA, *DISPLAY_COUNT, STRING_MESSAGE, STRING_MAP],
    "COPAUS1C": [
        CURRENT_DATE, XCTL, MAP1, COMM, (*ACCT_SSA, 1), AUTH_AMT, INIT_COMMAREA_1, STRING_MESSAGE,
        # D6: the SEARCH index of WS-DECLINE-REASON-TAB is declared twice in the same class.
        ("        public int wsDeclRsnIdx = 1;\n", "", 1),
        # D7: an open-ended reference modification FIELD(n:) is emitted with a null length argument.
        ("copau1ai.slice(234, 20, 6, null,", "copau1ai.slice(234, 20, 6, 15,"),
        ("copau1ai.slice(395, 10, 3, null,", "copau1ai.slice(395, 10, 3, 8,"),
    ],
}


def main():
    program, root = sys.argv[1], Path(sys.argv[2])
    target = next(root.rglob(f"{program.capitalize()}.java"))
    text = target.read_text()
    for old, new, *count in PATCHES[program]:
        if hasattr(old, "subn"):
            text, found = old.subn(new, text)
            if not found:
                raise SystemExit(f"patch did not match in {target.name}: {old.pattern[:70]}")
            continue
        if old not in text:
            raise SystemExit(f"patch did not match in {target.name}: {old[:70]}")
        text = text.replace(old, new, *count)
    target.write_text(text)
    print(f"patched {target.name}: {len(PATCHES[program])} replacements")


if __name__ == "__main__":
    main()
