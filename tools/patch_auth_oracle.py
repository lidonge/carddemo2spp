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
    ],
    "COPAUS0C": COMMON,
    "COPAUS1C": COMMON,
}


def main():
    program, root = sys.argv[1], Path(sys.argv[2])
    target = next(root.rglob(f"{program.capitalize()}.java"))
    text = target.read_text()
    for old, new in PATCHES[program]:
        if old not in text:
            raise SystemExit(f"patch did not match in {target.name}: {old[:70]}")
        text = text.replace(old, new)
    target.write_text(text)
    print(f"patched {target.name}: {len(PATCHES[program])} replacements")


if __name__ == "__main__":
    main()
