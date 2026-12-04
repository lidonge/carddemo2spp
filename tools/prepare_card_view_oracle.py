"""Run the pinned COCRDSLC validation and primary-key read against a card index."""

from pathlib import Path
import re
import sys

from prepare_card_list_oracle import INDEX, between

BOUNDARY = """       01 INDEX-STATUS PIC XX.
       01 FILTER-STATUS PIC XX.
       01 VIEW-ACTION PIC X.
       PROCEDURE DIVISION.
           INITIALIZE CC-WORK-AREA WS-MISC-STORAGE CARDDEMO-COMMAREA
                      CARD-RECORD
           SET WS-RETURN-MSG-OFF TO TRUE
           ACCEPT VIEW-ACTION FROM ARGUMENT-VALUE
           ACCEPT CDEMO-USER-ID FROM ARGUMENT-VALUE
           ACCEPT CDEMO-CUST-ID FROM ARGUMENT-VALUE
           IF VIEW-ACTION = 'S'
               ACCEPT CDEMO-ACCT-ID FROM ARGUMENT-VALUE
               ACCEPT CDEMO-CARD-NUM FROM ARGUMENT-VALUE
               MOVE CDEMO-ACCT-ID TO CC-ACCT-ID-N
               MOVE CDEMO-CARD-NUM TO CC-CARD-NUM-N
               SET INPUT-OK TO TRUE
           ELSE
               OPEN INPUT FILTER-FILE
               READ FILTER-FILE
               IF FILTER-STATUS NOT = '00'
                   MOVE 2 TO RETURN-CODE
                   STOP RUN
               END-IF
               PERFORM 2200-EDIT-MAP-INPUTS
                   THRU 2200-EDIT-MAP-INPUTS-EXIT
               CLOSE FILTER-FILE
           END-IF
           IF NOT INPUT-ERROR
               PERFORM 9000-READ-DATA THRU 9000-READ-DATA-EXIT
           END-IF
           DISPLAY 'RESPONSE=' WS-RETURN-MSG
           DISPLAY 'COMMAREA=' CDEMO-USER-ID CDEMO-CUST-ID
                   CDEMO-ACCT-ID CDEMO-CARD-NUM
           IF FOUND-CARDS-FOR-ACCOUNT
               MOVE CARD-EXPIRAION-DATE TO CARD-EXPIRAION-DATE-X
               DISPLAY 'DETAIL=' CARD-EMBOSSED-NAME CARD-EXPIRY-MONTH
                       CARD-EXPIRY-YEAR CARD-ACTIVE-STATUS
           END-IF
           STOP RUN.
"""

LOOKUP = """           MOVE ZERO TO WS-REAS-CD
           OPEN INPUT CARD-INDEX
           IF INDEX-STATUS = '00'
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
               CLOSE CARD-INDEX
           ELSE
               MOVE 12 TO WS-RESP-CD
               MOVE 80 TO WS-REAS-CD
           END-IF"""


def prepare(source):
    source = "\n".join(line[:72].rstrip() for line in source.splitlines()) + "\n"
    header = source[:source.index("       DATA DIVISION.")]
    working = between(source, "       WORKING-STORAGE SECTION.", "      *IBM SUPPLIED COPYBOOKS")
    edits = between(source, "       2200-EDIT-MAP-INPUTS.", "       9150-GETCARD-BYACCT.")
    edits = edits.replace("ACCTSIDI OF CCRDSLAI", "FILTER-ACCOUNT").replace("CARDSIDI OF CCRDSLAI", "FILTER-CARD")
    edits, commands = re.subn(r"(?m)^ +EXEC CICS READ\b[\s\S]*?END-EXEC", LOOKUP, edits)
    if commands != 1:
        raise ValueError(f"Expected one CICS READ, found {commands}")
    edits = edits.replace("DFHRESP(NORMAL)", "0").replace("DFHRESP(NOTFND)", "13")
    return header + INDEX + working + "       COPY CVACT02Y.\n" + BOUNDARY + edits


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text()))
