"""Compile the pinned user add decision with an indexed WRITE boundary."""
from pathlib import Path
import re
import sys

from prepare_card_list_oracle import between


def prepare(source):
    source = "\n".join(line[:72].rstrip() for line in source.splitlines()) + "\n"
    header = source[:source.index("       DATA DIVISION.")]
    storage = between(source, "       WORKING-STORAGE SECTION.", "       LINKAGE SECTION.")
    storage = re.sub(r"(?m)^ +COPY DFH(?:AID|BMSCA)\.\n", "", storage)
    edit = between(source, "       PROCESS-ENTER-KEY.", "       RETURN-TO-PREV-SCREEN.")
    write = between(source, "       WRITE-USER-SEC-FILE.", "       CLEAR-CURRENT-SCREEN.")
    clear = source[source.index("       INITIALIZE-ALL-FIELDS."):]
    write = re.sub(r"EXEC CICS WRITE.*?END-EXEC\.", """MOVE 12 TO WS-RESP-CD
           IF OPEN-STATUS = '00' AND FORCE-FAILURE NOT = 'Y'
               WRITE INDEX-ROW FROM SEC-USER-DATA
               EVALUATE INDEX-STATUS
                   WHEN '00' MOVE ZERO TO WS-RESP-CD
                   WHEN '22' MOVE 15 TO WS-RESP-CD
               END-EVALUATE
           END-IF.""", write, flags=re.S)
    write = re.sub(r"(?m)^ +MOVE DFHGREEN .*\n", "", write)
    for name, value in {"NORMAL": 0, "DUPKEY": 14, "DUPREC": 15}.items():
        write = write.replace(f"DFHRESP({name})", str(value))
    return header + """       input-output section.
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
          05 input-user pic x(8).
          05 input-first pic x(20).
          05 input-last pic x(20).
          05 input-password pic x(8).
          05 input-type pic x.
          05 force-failure pic x.
""" + storage + """       01 open-status pic xx.
       01 index-status pic xx.
       01 field-cleared pic 9 value zero.
       procedure division.
           open input request-file
           read request-file
           move input-user to useridi of cousr1ai
           move input-first to fnamei of cousr1ai
           move input-last to lnamei of cousr1ai
           move input-password to passwdi of cousr1ai
           move input-type to usrtypei of cousr1ai
           open i-o security-file
           move index-status to open-status
           perform process-enter-key
           if open-status = '00' close security-file end-if
           close request-file
           display '@RESPONSE ' field-cleared ws-message
           display '@COMMAREA ' cdemo-general-info
                   cdemo-customer-info cdemo-account-info
                   cdemo-card-info
           goback.
       send-usradd-screen.
           continue.
""" + edit + write + clear.replace(
        "       INITIALIZE-ALL-FIELDS.\n", "       INITIALIZE-ALL-FIELDS.\n           MOVE 1 TO FIELD-CLEARED\n"
    )


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text()))
