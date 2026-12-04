"""Run the pinned COCRDLIC edits, filters and paging against a local card index."""

from pathlib import Path
import re
import sys


INDEX = """       FILE-CONTROL.
           SELECT CARD-INDEX ASSIGN TO CARDFILE
               ORGANIZATION INDEXED ACCESS DYNAMIC
               RECORD KEY INDEX-CARD FILE STATUS INDEX-STATUS.
           SELECT FILTER-FILE ASSIGN TO FILTERFILE
               ORGANIZATION SEQUENTIAL FILE STATUS FILTER-STATUS.
       DATA DIVISION.
       FILE SECTION.
       FD CARD-INDEX.
       01 INDEX-ROW.
           05 INDEX-CARD PIC X(16).
           05 FILLER PIC X(134).
       FD FILTER-FILE.
       01 FILTER-INPUT.
           05 FILTER-ACCOUNT PIC X(11).
           05 FILTER-CARD PIC X(16).
"""

BOUNDARY = """       01 INDEX-STATUS PIC XX.
       01 START-STATUS PIC XX.
       01 OPEN-STATUS PIC XX.
       01 FILTER-STATUS PIC XX.
       01 LIST-ACTION PIC X.
       01 ROW-NUMBER PIC 9.
       PROCEDURE DIVISION.
           INITIALIZE CC-WORK-AREA WS-MISC-STORAGE CARDDEMO-COMMAREA
                      WS-THIS-PROGCOMMAREA CARD-RECORD
           SET WS-ERROR-MSG-OFF TO TRUE
           MOVE LOW-VALUES TO WS-ALL-ROWS
           ACCEPT LIST-ACTION FROM ARGUMENT-VALUE
           OPEN INPUT FILTER-FILE
           READ FILTER-FILE
           IF FILTER-STATUS NOT = '00'
               MOVE 2 TO RETURN-CODE
               STOP RUN
           END-IF
           MOVE FILTER-ACCOUNT TO CC-ACCT-ID
           MOVE FILTER-CARD TO CC-CARD-NUM
           CLOSE FILTER-FILE
           ACCEPT CDEMO-USER-ID FROM ARGUMENT-VALUE
           ACCEPT CDEMO-CUST-ID FROM ARGUMENT-VALUE
           ACCEPT WS-CA-FIRST-CARD-NUM FROM ARGUMENT-VALUE
           ACCEPT WS-CA-FIRST-CARD-ACCT-ID FROM ARGUMENT-VALUE
           ACCEPT WS-CA-LAST-CARD-NUM FROM ARGUMENT-VALUE
           ACCEPT WS-CA-LAST-CARD-ACCT-ID FROM ARGUMENT-VALUE
           ACCEPT WS-CA-SCREEN-NUM FROM ARGUMENT-VALUE
           ACCEPT WS-CA-NEXT-PAGE-IND FROM ARGUMENT-VALUE
           IF NOT CA-NEXT-PAGE-EXISTS
               SET CA-NEXT-PAGE-NOT-EXISTS TO TRUE
           END-IF
           PERFORM 2210-EDIT-ACCOUNT THRU 2210-EDIT-ACCOUNT-EXIT
           PERFORM 2220-EDIT-CARD THRU 2220-EDIT-CARD-EXIT
           IF NOT INPUT-ERROR
               OPEN INPUT CARD-INDEX
               MOVE INDEX-STATUS TO OPEN-STATUS
               EVALUATE TRUE
                   WHEN LIST-ACTION = 'P' AND NOT CA-FIRST-PAGE
                       MOVE WS-CA-FIRST-CARD-NUM TO WS-CARD-RID-CARDNUM
                       SUBTRACT 1 FROM WS-CA-SCREEN-NUM
                       PERFORM 9100-READ-BACKWARDS
                           THRU 9100-READ-BACKWARDS-EXIT
                   WHEN LIST-ACTION = 'N' AND CA-NEXT-PAGE-EXISTS
                       MOVE WS-CA-LAST-CARD-NUM TO WS-CARD-RID-CARDNUM
                       ADD 1 TO WS-CA-SCREEN-NUM
                       PERFORM 9000-READ-FORWARD
                           THRU 9000-READ-FORWARD-EXIT
                   WHEN OTHER
                       MOVE WS-CA-FIRST-CARD-NUM TO WS-CARD-RID-CARDNUM
                       PERFORM 9000-READ-FORWARD
                           THRU 9000-READ-FORWARD-EXIT
                       IF LIST-ACTION = 'P'
                           MOVE 'NO PREVIOUS PAGES TO DISPLAY'
                               TO WS-ERROR-MSG
                       END-IF
               END-EVALUATE
               IF OPEN-STATUS = '00'
                   CLOSE CARD-INDEX
               END-IF
           END-IF
           DISPLAY 'RESPONSE=' WS-ERROR-MSG
           DISPLAY 'COMMAREA=' CDEMO-USER-ID CDEMO-CUST-ID
                   CDEMO-ACCT-ID CDEMO-CARD-NUM
                   WS-CA-FIRST-CARDKEY WS-CA-LAST-CARDKEY
                   WS-CA-SCREEN-NUM WS-CA-NEXT-PAGE-IND
           PERFORM VARYING ROW-NUMBER FROM 1 BY 1 UNTIL ROW-NUMBER > 7
               IF WS-EACH-ROW(ROW-NUMBER) NOT = LOW-VALUES
                   DISPLAY 'ROW=' WS-EACH-CARD(ROW-NUMBER)
               END-IF
           END-PERFORM
           STOP RUN.
"""

START = """           MOVE OPEN-STATUS TO START-STATUS
           IF OPEN-STATUS = '00'
               MOVE WS-CARD-RID-CARDNUM TO INDEX-CARD
               START CARD-INDEX KEY NOT LESS THAN INDEX-CARD
               MOVE INDEX-STATUS TO START-STATUS
           END-IF"""
READ_RESULT = """           MOVE ZERO TO WS-REAS-CD
           EVALUATE INDEX-STATUS
               WHEN '00'
                   MOVE ZERO TO WS-RESP-CD
                   MOVE INDEX-ROW TO CARD-RECORD
               WHEN '10'
                   MOVE 20 TO WS-RESP-CD
               WHEN OTHER
                   MOVE 12 TO WS-RESP-CD
                   MOVE 80 TO WS-REAS-CD
           END-EVALUATE"""


def replace_cics(match):
    command = match[1]
    if command == "STARTBR":
        return START
    if command == "ENDBR":
        return "           CONTINUE"
    direction = {"READNEXT": "NEXT", "READPREV": "PREVIOUS"}[command]
    return f"""           EVALUATE START-STATUS
               WHEN '00'
                   READ CARD-INDEX {direction} RECORD
               WHEN '23'
                   MOVE '10' TO INDEX-STATUS
               WHEN OTHER
                   MOVE START-STATUS TO INDEX-STATUS
           END-EVALUATE
{READ_RESULT}"""


def between(source, start, end):
    return source[source.index(start):source.index(end)]


def prepare(source):
    source = "\n".join(line[:72].rstrip() for line in source.splitlines()) + "\n"
    header = source[:source.index("       DATA DIVISION.")]
    working = between(source, "       WORKING-STORAGE SECTION.", "      *IBM SUPPLIED COPYBOOKS")
    edits = between(source, "       2210-EDIT-ACCOUNT.", "       2250-EDIT-ARRAY.")
    paging = between(source, "       9000-READ-FORWARD.", "      *Common code to store PFKey")
    paging, commands = re.subn(
        r"(?m)^ +EXEC CICS\s+(STARTBR|READNEXT|READPREV|ENDBR)\b[\s\S]*?END-EXEC",
        replace_cics, paging,
    )
    if commands != 8:
        raise ValueError(f"Expected eight CICS browse operations, found {commands}")
    for condition, number in {"NORMAL": 0, "DUPREC": 14, "ENDFILE": 20}.items():
        paging = paging.replace(f"DFHRESP({condition})", str(number))
    return header + INDEX + working + "       COPY CVACT02Y.\n" + BOUNDARY + edits + paging


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text()))
