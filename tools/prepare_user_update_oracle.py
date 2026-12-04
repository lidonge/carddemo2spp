"""Run the pinned user lookup and save paragraphs with an indexed CICS boundary."""
from pathlib import Path
import re
import sys

from prepare_card_list_oracle import between


def prepare(source):
    source = "\n".join(line[:72].rstrip() for line in source.splitlines()) + "\n"
    header = source[:source.index("       DATA DIVISION.")]
    storage = between(source, "       WORKING-STORAGE SECTION.", "       LINKAGE SECTION.")
    storage = re.sub(r"(?m)^ +COPY DFH(?:AID|BMSCA)\.\n", "", storage)
    rules = between(source, "       PROCESS-ENTER-KEY.", "       RETURN-TO-PREV-SCREEN.")
    operations = between(source, "       READ-USER-SEC-FILE.", "       CLEAR-CURRENT-SCREEN.")
    operations = re.sub(r"EXEC CICS READ.*?END-EXEC\.", """MOVE 12 TO WS-RESP-CD
           MOVE 0 TO LOCK-HELD
           IF OPEN-STATUS = '00'
               MOVE SEC-USR-ID TO INDEX-USER
               READ SECURITY-FILE KEY IS INDEX-USER
               EVALUATE INDEX-STATUS
                   WHEN '00'
                       MOVE INDEX-ROW TO SEC-USER-DATA
                       MOVE 0 TO WS-RESP-CD
                       MOVE 1 TO LOCK-HELD
                   WHEN '23' MOVE 13 TO WS-RESP-CD
               END-EVALUATE
           END-IF.""", operations, flags=re.S)
    operations = re.sub(r"EXEC CICS REWRITE.*?END-EXEC\.", """MOVE 16 TO WS-RESP-CD
           IF LOCK-HELD = 1 AND FORCE-FAILURE NOT = 'Y'
               REWRITE INDEX-ROW FROM SEC-USER-DATA
               EVALUATE INDEX-STATUS
                   WHEN '00' MOVE 0 TO WS-RESP-CD
                   WHEN '23' MOVE 13 TO WS-RESP-CD
                   WHEN OTHER MOVE 12 TO WS-RESP-CD
               END-EVALUATE
           END-IF.""", operations, flags=re.S)
    operations = re.sub(r"(?m)^ +MOVE DFH(?:RED|GREEN|NEUTR) .*\n", "", operations)
    rules = re.sub(r"(?m)^ +MOVE DFHRED .*\n", "", rules)
    operations = operations.replace("DFHRESP(NORMAL)", "0").replace("DFHRESP(NOTFND)", "13")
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
          05 save-request pic x.
          05 force-failure pic x.
""" + storage + """       01 open-status pic xx.
       01 index-status pic xx.
       01 lock-held pic 9 value zero.
       procedure division.
           open input request-file
           read request-file
           move input-user to usridini of cousr2ai
           move input-first to fnamei of cousr2ai
           move input-last to lnamei of cousr2ai
           move input-password to passwdi of cousr2ai
           move input-type to usrtypei of cousr2ai
           open i-o security-file
           move index-status to open-status
           if save-request = 'Y'
               perform update-user-info
           else
               perform process-enter-key
           end-if
           if open-status = '00' close security-file end-if
           close request-file
           display '@RESPONSE ' fnamei of cousr2ai lnamei of cousr2ai
                   passwdi of cousr2ai usrtypei of cousr2ai ws-message
           display '@COMMAREA ' cdemo-general-info
                   cdemo-customer-info cdemo-account-info
                   cdemo-card-info
           goback.
       send-usrupd-screen.
           continue.
""" + rules + operations


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text()))
