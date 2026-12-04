#!/usr/bin/env python3
"""Keep COACCT01's inquiry paragraph and substitute the CICS and MQ calls."""
from pathlib import Path
import re
import sys


def keep(text, first, next_section):
    start = text.index(first)
    return text[start:text.index(next_section, start)]


def prepare(source):
    text = "\n".join("      " + line[6:72].rstrip() for line in source.splitlines()) + "\n"
    inquiry = keep(text, "       4000-PROCESS-REQUEST-REPLY.", "       4100-PUT-REPLY.")
    read = """           IF ACCOUNT-STATUS = '35'
               MOVE 12 TO WS-RESP-CD
               MOVE 80 TO WS-REAS-CD
           ELSE
               MOVE WS-CARD-RID-ACCT-ID TO ACCT-ID
               READ ACCOUNT-FILE KEY ACCT-ID
               EVALUATE ACCOUNT-STATUS
                   WHEN '00' MOVE 0 TO WS-RESP-CD
                   WHEN '23' MOVE 13 TO WS-RESP-CD
                   WHEN OTHER MOVE 12 TO WS-RESP-CD
               END-EVALUATE
           END-IF"""
    inquiry, count = re.subn(r"           EXEC CICS READ\b.*?END-EXEC", read, inquiry, flags=re.S)
    if count != 1:
        raise ValueError("Expected exactly one COACCT01 CICS READ")
    inquiry = inquiry.replace("DFHRESP(NORMAL)", "0").replace("DFHRESP(NOTFND)", "13")
    return """       IDENTIFICATION DIVISION.
       PROGRAM-ID. COACCT01.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCOUNT-FILE ASSIGN TO DD-ACCTDAT
               ORGANIZATION IS INDEXED
               ACCESS IS RANDOM
               RECORD KEY IS ACCT-ID
               FILE STATUS IS ACCOUNT-STATUS.
           SELECT REQUEST-FILE ASSIGN TO DD-REQUEST
               ORGANIZATION IS SEQUENTIAL.
           SELECT REPLY-FILE ASSIGN TO DD-REPLY
               ORGANIZATION IS SEQUENTIAL.
           SELECT ERROR-FILE ASSIGN TO DD-ERROR
               ORGANIZATION IS SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  ACCOUNT-FILE.
       COPY CVACT01Y.
       FD  REQUEST-FILE.
       01  REQUEST-ROW.
           05 REQUEST-BODY PIC X(1000).
           05 FIXTURE-QUEUE PIC X(48).
       FD  REPLY-FILE.
       01  REPLY-ROW PIC X(1000).
       FD  ERROR-FILE.
       01  ERROR-ROW PIC X(1000).
       WORKING-STORAGE SECTION.
       01 ACCOUNT-STATUS PIC XX.
""" + keep(text, "       01 WS-DATE-TIME.", "       01 MQ-QUEUE ") + keep(
        text, "       01 MQ-ERR-DISPLAY.", "       01 MQ-GET-MESSAGE-OPTIONS.") + keep(
        text, "       01  QUEUE-INFO.", "       01 INPUT-QUEUE-HANDLE") + keep(
        text, "       01 REPLY-MESSAGE", "       COPY CVACT01Y.") + """
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT REQUEST-FILE ACCOUNT-FILE
           OPEN OUTPUT REPLY-FILE ERROR-FILE
           READ REQUEST-FILE
           MOVE REQUEST-BODY TO REQUEST-MSG-COPY
           MOVE FIXTURE-QUEUE TO INPUT-QUEUE-NAME
           PERFORM 4000-PROCESS-REQUEST-REPLY
           PERFORM 8000-TERMINATION.
""" + inquiry + """       4100-PUT-REPLY.
           WRITE REPLY-ROW FROM REPLY-MESSAGE.

       9000-ERROR.
           WRITE ERROR-ROW FROM MQ-ERR-DISPLAY.

       8000-TERMINATION.
           IF ACCOUNT-STATUS NOT = '35'
               CLOSE ACCOUNT-FILE
           END-IF
           CLOSE REQUEST-FILE REPLY-FILE ERROR-FILE
           GOBACK.
"""


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(prepare(Path(sys.argv[1]).read_text()))
