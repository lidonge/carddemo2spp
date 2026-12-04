"""Bind the pinned COACTUPC business paragraphs to the local indexed oracle."""

import re
import sys
from pathlib import Path


FILE_CONTROL = """       FILE-CONTROL.
           SELECT XREF-INDEX ASSIGN TO XREFFILE
               ORGANIZATION INDEXED ACCESS DYNAMIC
               RECORD KEY INDEX-CARD
               ALTERNATE RECORD KEY INDEX-XREF-ACCOUNT
               FILE STATUS XREF-STATUS.
           SELECT ACCOUNT-INDEX ASSIGN TO ACCTFILE
               ORGANIZATION INDEXED ACCESS DYNAMIC
               RECORD KEY INDEX-ACCOUNT FILE STATUS ACCOUNT-STATUS.
           SELECT CUSTOMER-INDEX ASSIGN TO CUSTFILE
               ORGANIZATION INDEXED ACCESS DYNAMIC
               RECORD KEY INDEX-CUSTOMER FILE STATUS CUSTOMER-STATUS.
           SELECT BEFORE-IMAGE ASSIGN TO IMAGEFILE
               ORGANIZATION SEQUENTIAL FILE STATUS IMAGE-STATUS.
"""

FILE_SECTION = """       FILE SECTION.
       FD XREF-INDEX.
       01 INDEX-XREF.
           05 INDEX-CARD PIC X(16).
           05 FILLER PIC X(9).
           05 INDEX-XREF-ACCOUNT PIC 9(11).
           05 FILLER PIC X(14).
       FD ACCOUNT-INDEX.
       01 INDEX-ACCOUNT-RECORD.
           05 INDEX-ACCOUNT PIC 9(11).
           05 FILLER PIC X(289).
       FD CUSTOMER-INDEX.
       01 INDEX-CUSTOMER-RECORD.
           05 INDEX-CUSTOMER PIC 9(9).
           05 FILLER PIC X(491).
       FD BEFORE-IMAGE.
       01 IMAGE-RECORD.
           05 IMAGE-ACCOUNT PIC X(300).
           05 IMAGE-CUSTOMER PIC X(500).
"""

STORAGE = """       01 XREF-STATUS PIC XX.
       01 ACCOUNT-STATUS PIC XX.
       01 CUSTOMER-STATUS PIC XX.
       01 INDEX-STATUS PIC XX.
       01 IMAGE-STATUS PIC XX.
       01 ORACLE-ACTION PIC X.
       01 ORACLE-FAIL-WRITE PIC X.
"""

ENTRY = """       ORACLE-ENTRY.
           INITIALIZE CC-WORK-AREA WS-MISC-STORAGE
                      CARDDEMO-COMMAREA WS-THIS-PROGCOMMAREA
           SET WS-RETURN-MSG-OFF CCARD-AID-ENTER TO TRUE
           ACCEPT ORACLE-ACTION FROM ARGUMENT-VALUE
           ACCEPT ORACLE-FAIL-WRITE FROM ARGUMENT-VALUE
           ACCEPT CDEMO-USER-ID FROM ARGUMENT-VALUE
           ACCEPT CDEMO-CUST-ID FROM ARGUMENT-VALUE
           ACCEPT CDEMO-ACCT-ID FROM ARGUMENT-VALUE
           ACCEPT CDEMO-CARD-NUM FROM ARGUMENT-VALUE
           IF ORACLE-ACTION NOT = 'L'
               OPEN INPUT BEFORE-IMAGE
               READ BEFORE-IMAGE
               IF IMAGE-STATUS NOT = '00'
                   MOVE 2 TO RETURN-CODE
                   STOP RUN
               END-IF
               MOVE IMAGE-ACCOUNT TO ACCOUNT-RECORD
               MOVE IMAGE-CUSTOMER TO CUSTOMER-RECORD
               MOVE CDEMO-CARD-NUM TO XREF-CARD-NUM
               PERFORM 9500-STORE-FETCHED-DATA
                    THRU 9500-STORE-FETCHED-DATA-EXIT
               CLOSE BEFORE-IMAGE
               SET ACUP-SHOW-DETAILS TO TRUE
           END-IF
           OPEN INPUT XREF-INDEX
           IF ORACLE-ACTION = 'C'
               OPEN I-O ACCOUNT-INDEX CUSTOMER-INDEX
           ELSE
               OPEN INPUT ACCOUNT-INDEX CUSTOMER-INDEX
           END-IF
           PERFORM 1100-RECEIVE-MAP THRU 1100-RECEIVE-MAP-EXIT
           PERFORM 1200-EDIT-MAP-INPUTS THRU 1200-EDIT-MAP-INPUTS-EXIT
           IF ORACLE-ACTION = 'C' AND ACUP-CHANGES-OK-NOT-CONFIRMED
               SET CCARD-AID-PFK05 TO TRUE
           END-IF
           PERFORM 2000-DECIDE-ACTION THRU 2000-DECIDE-ACTION-EXIT
           DISPLAY ACUP-CHANGE-ACTION WS-RETURN-MSG
           DISPLAY CDEMO-USER-ID CDEMO-CUST-ID CDEMO-ACCT-ID
                   CDEMO-CARD-NUM CDEMO-ACCT-STATUS
                   CDEMO-CUST-FNAME CDEMO-CUST-MNAME CDEMO-CUST-LNAME
           IF ORACLE-ACTION = 'L' AND ACUP-SHOW-DETAILS
               DISPLAY ACCOUNT-RECORD(1:102) ACCOUNT-RECORD(113:10)
                       CUSTOMER-RECORD(1:332)
           END-IF
           CLOSE XREF-INDEX ACCOUNT-INDEX CUSTOMER-INDEX
           MOVE ZERO TO RETURN-CODE
           STOP RUN.
"""

READ_STATUS = """       ORACLE-READ-STATUS.
           MOVE ZERO TO WS-REAS-CD
           EVALUATE INDEX-STATUS
               WHEN '00' MOVE 0 TO WS-RESP-CD
               WHEN '23' MOVE 13 TO WS-RESP-CD
               WHEN OTHER MOVE 12 TO WS-RESP-CD
           END-EVALUATE.

       ABEND-ROUTINE.
           DISPLAY ABEND-CODE ABEND-MSG
           MOVE 2 TO RETURN-CODE
           STOP RUN.
       ABEND-ROUTINE-EXIT.
           EXIT.
"""


def indexed_read(record, file, field):
    return f"""\
           MOVE {field} TO INDEX-{file}
           READ {file}-INDEX INTO {record}-RECORD KEY INDEX-{file}
           MOVE {file}-STATUS TO INDEX-STATUS
           PERFORM ORACLE-READ-STATUS"""


def indexed_rewrite(file, update_record):
    return f"""\
           IF ORACLE-FAIL-WRITE = '{file[0]}'
               MOVE '30' TO {file}-STATUS
           ELSE
               REWRITE INDEX-{file}-RECORD FROM {update_record}
           END-IF
           MOVE {file}-STATUS TO INDEX-STATUS
           PERFORM ORACLE-READ-STATUS"""


def prepare(source):
    prefix = source.split("       LINKAGE SECTION.", 1)[0]
    prefix = prefix.replace("       DATA DIVISION.", FILE_CONTROL + "\n       DATA DIVISION.\n\n" + FILE_SECTION)
    prefix = prefix.replace("       COPY DFHBMSCA.\n       COPY DFHAID.", STORAGE)
    receive = source.split("       1100-RECEIVE-MAP.", 1)[1].split("       1200-EDIT-MAP-INPUTS.", 1)[0]
    fields = dict.fromkeys(re.findall(r"\b([A-Z0-9]+I) OF CACTUPAI", receive))
    accepts = "".join(f"           ACCEPT {field} OF CACTUPAI FROM ARGUMENT-VALUE\n" for field in fields)
    receive, replaced = re.subn(r"\s+EXEC CICS RECEIVE.*?END-EXEC", "\n" + accepts, receive, count=1, flags=re.S)
    if replaced != 1:
        raise ValueError("Unexpected receive boundary")
    edits = source[source.index("       1200-EDIT-MAP-INPUTS."):source.index("       3000-SEND-MAP.")]
    business = source[source.index("       9000-READ-ACCT."):source.index("       COPY 'CSSTRPFY'")]
    business = business[:business.index("       9700-CHECK-CHANGE-IN-REC-EXIT.") + len("       9700-CHECK-CHANGE-IN-REC-EXIT.")] + "\n           EXIT.\n"
    replacements = iter((
        indexed_read("CARD-XREF", "XREF", "WS-CARD-RID-ACCT-ID").replace(
            "INDEX-XREF", "INDEX-XREF-ACCOUNT"),
        indexed_read("ACCOUNT", "ACCOUNT", "WS-CARD-RID-ACCT-ID"),
        indexed_read("CUSTOMER", "CUSTOMER", "WS-CARD-RID-CUST-ID"),
        indexed_read("ACCOUNT", "ACCOUNT", "WS-CARD-RID-ACCT-ID"),
        indexed_read("CUSTOMER", "CUSTOMER", "WS-CARD-RID-CUST-ID"),
        indexed_rewrite("ACCOUNT", "ACCT-UPDATE-RECORD"),
        indexed_rewrite("CUSTOMER", "CUST-UPDATE-RECORD"),
        """             REWRITE INDEX-ACCOUNT-RECORD FROM ACCOUNT-RECORD
             IF ACCOUNT-STATUS NOT = '00'
                 MOVE 2 TO RETURN-CODE
                 STOP RUN
             END-IF""",
    ))
    business, count = re.subn(r"^ +EXEC CICS\b.*?END-EXEC", lambda _: next(replacements), business, flags=re.S | re.M)
    if count != 8:
        raise ValueError("Unexpected CICS operation count")
    business = business.replace("DFHRESP(NORMAL)", "0").replace("DFHRESP(NOTFND)", "13")
    return (prefix + "\n       PROCEDURE DIVISION.\n" + ENTRY
            + "\n       1100-RECEIVE-MAP." + receive + edits + business
            + READ_STATUS + "\n       COPY CSUTLDPY.\n")


if __name__ == "__main__":
    original, output = map(Path, sys.argv[1:])
    output.write_text(prepare(original.read_text()), encoding="utf-8")
