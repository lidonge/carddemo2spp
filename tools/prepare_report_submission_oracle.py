#!/usr/bin/env python3
"""Run CORPT00C's existing submit paragraphs with a fixed-record JOBS sink."""
from pathlib import Path
import re
import sys


def replace_once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(f"Expected exactly one CORPT00C anchor: {anchor}")
    return text.replace(anchor, replacement, 1)


def prepare(source):
    text = "\n".join(line[:72].rstrip() for line in source.splitlines()) + "\n"
    text = replace_once(text, "       DATA DIVISION.", """       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT REQUEST-FILE ASSIGN TO DD-REQUEST
               ORGANIZATION IS SEQUENTIAL.
           SELECT JOBS-FILE ASSIGN TO DD-JOBS
               ORGANIZATION IS SEQUENTIAL.

       DATA DIVISION.
       FILE SECTION.
       FD  REQUEST-FILE.
       01  FIXTURE-REQUEST.
           05 FIX-MONTHLY PIC X.
           05 FIX-YEARLY PIC X.
           05 FIX-CUSTOM PIC X.
           05 FIX-START-MM PIC XX.
           05 FIX-START-DD PIC XX.
           05 FIX-START-YYYY PIC X(4).
           05 FIX-END-MM PIC XX.
           05 FIX-END-DD PIC XX.
           05 FIX-END-YYYY PIC X(4).
           05 FIX-CONFIRM PIC X.
           05 FIX-FAIL-AT PIC 99.
           05 FIX-USER PIC X(8).
           05 FIX-USER-TYPE PIC X.
           05 FIX-CUSTOMER PIC X(9).
           05 FIX-ACCOUNT PIC X(11).
           05 FIX-CARD PIC X(16).
       FD  JOBS-FILE.
       01  ACCEPTED-RECORD PIC X(80).""")
    text = replace_once(text, "       WORKING-STORAGE SECTION.", """       WORKING-STORAGE SECTION.
       01  RESPONSE-RESET PIC 9 VALUE 0.""")
    start = text.index("       COPY DFHAID.")
    end = text.index("       PROCESS-ENTER-KEY.")
    text = text[:start] + """       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT REQUEST-FILE
           READ REQUEST-FILE
           CLOSE REQUEST-FILE
           OPEN OUTPUT JOBS-FILE
           MOVE FIX-MONTHLY TO MONTHLYI OF CORPT0AI
           MOVE FIX-YEARLY TO YEARLYI OF CORPT0AI
           MOVE FIX-CUSTOM TO CUSTOMI OF CORPT0AI
           MOVE FIX-START-MM TO SDTMMI OF CORPT0AI
           MOVE FIX-START-DD TO SDTDDI OF CORPT0AI
           MOVE FIX-START-YYYY TO SDTYYYYI OF CORPT0AI
           MOVE FIX-END-MM TO EDTMMI OF CORPT0AI
           MOVE FIX-END-DD TO EDTDDI OF CORPT0AI
           MOVE FIX-END-YYYY TO EDTYYYYI OF CORPT0AI
           MOVE FIX-CONFIRM TO CONFIRMI OF CORPT0AI
           MOVE FIX-USER TO CDEMO-USER-ID
           MOVE FIX-USER-TYPE TO CDEMO-USER-TYPE
           MOVE FIX-CUSTOMER TO CDEMO-CUST-ID
           MOVE FIX-ACCOUNT TO CDEMO-ACCT-ID
           MOVE FIX-CARD TO CDEMO-CARD-NUM
           PERFORM PROCESS-ENTER-KEY
           GO TO SEND-TRNRPT-SCREEN.

""" + text[end:]
    text = replace_once(text, "               MOVE DFHGREEN           TO ERRMSGC  OF CORPT0AO\n", "")
    text, count = re.subn(r"           EXEC CICS WRITEQ TD\b.*?END-EXEC\.",
                          """           IF WS-IDX = FIX-FAIL-AT
               MOVE 1 TO WS-RESP-CD
           ELSE
               WRITE ACCEPTED-RECORD FROM JCL-RECORD
               MOVE 0 TO WS-RESP-CD
           END-IF.""", text, flags=re.S)
    if count != 1:
        raise ValueError("Expected one CORPT00C WRITEQ")
    text = replace_once(text, "WHEN DFHRESP(NORMAL)", "WHEN 0")
    start = text.index("       RETURN-TO-PREV-SCREEN.")
    end = text.index("       INITIALIZE-ALL-FIELDS.")
    text = text[:start] + """       SEND-TRNRPT-SCREEN.
           CLOSE JOBS-FILE
           DISPLAY '@RESPONSE ' RESPONSE-RESET WS-MESSAGE
           DISPLAY '@COMMAREA ' CDEMO-USER-ID CDEMO-USER-TYPE
               CDEMO-CUST-ID CDEMO-ACCT-ID CDEMO-CARD-NUM
           MOVE 0 TO RETURN-CODE
           GOBACK.

""" + text[end:]
    return replace_once(text, "       INITIALIZE-ALL-FIELDS.",
                         "       INITIALIZE-ALL-FIELDS.\n           MOVE 1 TO RESPONSE-RESET")


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(prepare(Path(sys.argv[1]).read_text()))
