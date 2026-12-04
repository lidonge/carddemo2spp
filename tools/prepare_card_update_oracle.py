"""Expose the pinned COCRDUPC edits and rewrite through plain indexed I/O."""

from pathlib import Path
import re
import sys

from prepare_card_list_oracle import INDEX, between

REQUEST = """           05 FILTER-NAME PIC X(50).
           05 FILTER-STATUS-CODE PIC X.
           05 FILTER-DAY PIC XX.
           05 FILTER-MONTH PIC XX.
           05 FILTER-YEAR PIC X(4).
           05 BEFORE-IMAGE PIC X(89).
"""

ENTRY = """       01 INDEX-STATUS PIC XX.
       01 OPEN-STATUS PIC XX.
       01 FILTER-STATUS PIC XX.
       01 UPDATE-ACTION PIC X.
       01 UPDATE-STATE PIC X.
       01 WRITE-FAILURE PIC X.
       PROCEDURE DIVISION.
           INITIALIZE CC-WORK-AREA WS-MISC-STORAGE CARDDEMO-COMMAREA
                      CARD-RECORD
           SET WS-RETURN-MSG-OFF TO TRUE
           ACCEPT UPDATE-ACTION FROM ARGUMENT-VALUE
           ACCEPT UPDATE-STATE FROM ARGUMENT-VALUE
           ACCEPT WRITE-FAILURE FROM ARGUMENT-VALUE
           ACCEPT CDEMO-USER-ID FROM ARGUMENT-VALUE
           ACCEPT CDEMO-CUST-ID FROM ARGUMENT-VALUE
           OPEN INPUT FILTER-FILE
           READ FILTER-FILE
           IF FILTER-STATUS NOT = '00'
               MOVE 2 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE UPDATE-STATE TO CCUP-CHANGE-ACTION
           IF UPDATE-ACTION = 'C'
               AND CCUP-CHANGES-OK-NOT-CONFIRMED
               SET CCARD-AID-PFK05 TO TRUE
           END-IF
           MOVE BEFORE-IMAGE TO CCUP-OLD-DETAILS
           OPEN I-O CARD-INDEX
           MOVE INDEX-STATUS TO OPEN-STATUS
           EVALUATE UPDATE-ACTION
             WHEN 'S'
             WHEN 'X'
               MOVE FILTER-ACCOUNT TO CC-ACCT-ID CDEMO-ACCT-ID
               MOVE FILTER-CARD TO CC-CARD-NUM CDEMO-CARD-NUM
               PERFORM 9000-READ-DATA THRU 9000-READ-DATA-EXIT
               SET CCUP-SHOW-DETAILS TO TRUE
             WHEN OTHER
               PERFORM 1100-RECEIVE-MAP THRU 1100-RECEIVE-MAP-EXIT
               PERFORM 1200-EDIT-MAP-INPUTS
                   THRU 1200-EDIT-MAP-INPUTS-EXIT
               PERFORM 2000-DECIDE-ACTION THRU 2000-DECIDE-ACTION-EXIT
           END-EVALUATE
           DISPLAY 'RESPONSE=' WS-RETURN-MSG
           DISPLAY 'COMMAREA=' CDEMO-USER-ID CDEMO-CUST-ID
                   CDEMO-ACCT-ID CDEMO-CARD-NUM CCUP-CHANGE-ACTION
           IF NOT CCUP-DETAILS-NOT-FETCHED
               DISPLAY 'BEFORE=' CCUP-OLD-DETAILS
           END-IF
           IF CCUP-CHANGES-MADE
               DISPLAY 'DRAFT=' CCUP-NEW-CARDDATA
           END-IF
           EVALUATE TRUE
               WHEN CCUP-SHOW-DETAILS
                   DISPLAY 'DETAIL=' CCUP-OLD-CRDNAME CCUP-OLD-EXPDAY
                       CCUP-OLD-EXPMON CCUP-OLD-EXPYEAR
                       CCUP-OLD-CRDSTCD
               WHEN CCUP-CHANGES-MADE
                   DISPLAY 'DETAIL=' CCUP-NEW-CRDNAME CCUP-OLD-EXPDAY
                       CCUP-NEW-EXPMON CCUP-NEW-EXPYEAR
                       CCUP-NEW-CRDSTCD
           END-EVALUATE
           IF OPEN-STATUS = '00' CLOSE CARD-INDEX END-IF
           CLOSE FILTER-FILE
           STOP RUN.
       ABEND-ROUTINE.
           MOVE 3 TO RETURN-CODE
           STOP RUN.
       ABEND-ROUTINE-EXIT.
           EXIT.
"""

READ = """           MOVE ZERO TO WS-REAS-CD
           IF OPEN-STATUS = '00'
               MOVE WS-CARD-RID-CARDNUM TO INDEX-CARD
               READ CARD-INDEX KEY INDEX-CARD
               EVALUATE INDEX-STATUS
                   WHEN '00'
                       MOVE ZERO TO WS-RESP-CD
                       MOVE INDEX-ROW TO CARD-RECORD
                   WHEN '23'
                       MOVE 13 TO WS-RESP-CD
                   WHEN OTHER
                       MOVE 12 TO WS-RESP-CD
                       MOVE 80 TO WS-REAS-CD
               END-EVALUATE
           ELSE
               MOVE 12 TO WS-RESP-CD
               MOVE 80 TO WS-REAS-CD
           END-IF"""

REWRITE = """           IF WRITE-FAILURE = 'Y'
               MOVE 12 TO WS-RESP-CD
           ELSE
               MOVE CARD-UPDATE-RECORD TO INDEX-ROW
               REWRITE INDEX-ROW
               IF INDEX-STATUS = '00'
                   MOVE ZERO TO WS-RESP-CD
               ELSE
                   MOVE 12 TO WS-RESP-CD
               END-IF
           END-IF"""


def prepare(source):
    source = "\n".join(line[:72].rstrip() for line in source.splitlines()) + "\n"
    header = source[:source.index("       DATA DIVISION.")]
    storage = between(source, "       WORKING-STORAGE SECTION.", "      *IBM SUPPLIED COPYBOOKS")
    edits = between(source, "       1100-RECEIVE-MAP.", "       3000-SEND-MAP.")
    edits, received = re.subn(r"(?m)^ +EXEC CICS RECEIVE\b[\s\S]*?END-EXEC\n", "", edits)
    for field, replacement in {
        "ACCTSIDI": "FILTER-ACCOUNT", "CARDSIDI": "FILTER-CARD", "CRDNAMEI": "FILTER-NAME",
        "CRDSTCDI": "FILTER-STATUS-CODE", "EXPDAYI": "FILTER-DAY",
        "EXPMONI": "FILTER-MONTH", "EXPYEARI": "FILTER-YEAR",
    }.items():
        edits = re.sub(rf"{field} +OF CCRDUPAI", replacement, edits)
    data = between(source, "       9000-READ-DATA.", "       COPY 'CSSTRPFY'")
    data, reads = re.subn(r"(?m)^ +EXEC CICS READ\b[\s\S]*?END-EXEC", READ, data)
    data, rewrites = re.subn(r"(?m)^ +EXEC CICS\n +REWRITE\b[\s\S]*?END-EXEC", REWRITE, data)
    if (received, reads, rewrites) != (1, 2, 1):
        raise ValueError(f"Unexpected CICS commands: {(received, reads, rewrites)}")
    data = data.replace("DFHRESP(NORMAL)", "0").replace("DFHRESP(NOTFND)", "13")
    return header + INDEX + REQUEST + storage + "       COPY CVACT02Y.\n       COPY CSMSG02Y.\n" + ENTRY + edits + data


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text()))
