"""Enter the pinned user browse code with a plain request and native index."""
from pathlib import Path
import re
import sys

from prepare_card_list_oracle import between


FILES = """       input-output section.
       file-control.
           select security-file assign to USRSEC
               organization indexed access dynamic
               record key index-user file status index-status.
           select request-file assign to REQUEST
               organization sequential.
       data division.
       file section.
       fd security-file.
       01 index-row.
          05 index-user pic x(8).
          05 filler pic x(72).
       fd request-file.
       01 fixture-request.
          05 fixture-action pic x.
          05 fixture-search pic x(8).
          05 fixture-select pic x.
          05 fixture-selected pic x(8).
          05 fixture-first pic x(8).
          05 fixture-last pic x(8).
          05 fixture-page pic 9(8).
          05 fixture-next pic x.
"""

DRIVER = """       78 dfhenter value 'S'.
       78 dfhpf3 value 'R'.
       78 dfhpf7 value 'P'.
       78 dfhpf8 value 'N'.
       01 eibaid pic x.
       01 index-status pic xx.
       01 open-status pic xx.
       01 reverse-anchor pic x(8).
       01 first-reverse pic 9.
       01 row-slot pic 99.
       procedure division.
           open input request-file
           read request-file
           move fixture-first to cdemo-cu00-usrid-first
           move fixture-last to cdemo-cu00-usrid-last
           move fixture-page to cdemo-cu00-page-num
           move fixture-next to cdemo-cu00-next-page-flg
           move 1 to cdemo-pgm-context
           open input security-file
           move index-status to open-status
           evaluate fixture-action
               when 'S'
                   move dfhenter to eibaid
                   move fixture-search to usridini of cousr0ai
                   move fixture-select to sel0001i of cousr0ai
                   move fixture-selected to usrid01i of cousr0ai
                   perform process-enter-key
               when 'N'
                   move dfhpf8 to eibaid
                   perform process-pf8-key
               when 'P'
                   move dfhpf7 to eibaid
                   perform process-pf7-key
           end-evaluate
           perform finish-fixture
           goback.
       finish-fixture.
           if open-status = '00' close security-file end-if
           close request-file
           display '@RESPONSE ' ws-message
           display '@COMMAREA ' cdemo-general-info cdemo-cu00-info.
       send-usrlst-screen.
           continue.
"""

START = """           MOVE 12 TO WS-RESP-CD
           IF OPEN-STATUS = '00'
               MOVE 1 TO FIRST-REVERSE
               MOVE SEC-USR-ID TO INDEX-USER REVERSE-ANCHOR
               START SECURITY-FILE KEY NOT LESS THAN INDEX-USER
               EVALUATE INDEX-STATUS
                   WHEN '00' MOVE ZERO TO WS-RESP-CD
                   WHEN '23' MOVE 13 TO WS-RESP-CD
               END-EVALUATE
           END-IF"""

READ_RESULT = """           EVALUATE INDEX-STATUS
               WHEN '00'
                   MOVE ZERO TO WS-RESP-CD
                   MOVE INDEX-ROW TO SEC-USER-DATA
               WHEN '10' MOVE 20 TO WS-RESP-CD
               WHEN OTHER MOVE 12 TO WS-RESP-CD
           END-EVALUATE"""


def replace_cics(match):
    command = match[1]
    if command == "STARTBR":
        return START
    if command == "ENDBR":
        return "           CONTINUE"
    if command == "READNEXT":
        return "           READ SECURITY-FILE NEXT RECORD\n" + READ_RESULT
    return """           IF FIRST-REVERSE = 1
               MOVE ZERO TO FIRST-REVERSE
               MOVE REVERSE-ANCHOR TO INDEX-USER
               START SECURITY-FILE KEY EQUAL TO INDEX-USER
           END-IF
           IF INDEX-STATUS = '00'
               READ SECURITY-FILE PREVIOUS RECORD
           END-IF
""" + READ_RESULT


def prepare(source):
    source = "\n".join(line[:72].rstrip() for line in source.splitlines()) + "\n"
    header = source[:source.index("       DATA DIVISION.")]
    storage = between(source, "       WORKING-STORAGE SECTION.", "       LINKAGE SECTION.")
    storage = re.sub(r"(?m)^ +COPY DFH(?:AID|BMSCA)\.\n", "", storage)
    business = between(source, "       PROCESS-ENTER-KEY.", "       RETURN-TO-PREV-SCREEN.")
    transfer = "             PERFORM FINISH-FIXTURE\n             STOP RUN"
    business = re.sub(r"EXEC CICS\s+XCTL.*?END-EXEC", transfer.strip(), business, flags=re.S)
    business = business.replace("       POPULATE-USER-DATA.\n", """       POPULATE-USER-DATA.
           MOVE WS-IDX TO ROW-SLOT
           DISPLAY '@ROW ' ROW-SLOT SEC-USR-ID SEC-USR-FNAME
                   SEC-USR-LNAME SEC-USR-TYPE
""")
    index = re.sub(r"(?m)^ +EXEC CICS (STARTBR|READNEXT|READPREV|ENDBR)\b.*?END-EXEC",
                   replace_cics, source[source.index("       STARTBR-USER-SEC-FILE."):], flags=re.S)
    for name, value in {"NORMAL": 0, "NOTFND": 13, "ENDFILE": 20}.items():
        index = index.replace(f"DFHRESP({name})", str(value))
    return header + FILES + storage + DRIVER + business + index


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text()))
