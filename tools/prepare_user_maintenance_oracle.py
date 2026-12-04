"""Run the pinned user maintenance paragraphs with an indexed CICS boundary."""
from pathlib import Path
import re
import sys

from prepare_card_list_oracle import between


def prepare(source, program):
    deleting = program == "COUSR03C"
    map_input = "cousr3ai" if deleting else "cousr2ai"
    submit = "delete-user-info" if deleting else "update-user-info"
    send = "send-usrdel-screen" if deleting else "send-usrupd-screen"
    password_input = "" if deleting else "           move input-password to passwdi of cousr2ai\n"
    password_output = "" if deleting else "passwdi of cousr2ai "
    password_request = "" if deleting else "          05 input-password pic x(8).\n"
    id_output = "usridini of cousr3ai " if deleting else ""
    mutation = "DELETE" if deleting else "REWRITE"
    indexed_write = "DELETE SECURITY-FILE RECORD" if deleting else "REWRITE INDEX-ROW FROM SEC-USER-DATA"
    # DELETE without RIDFLD has the same preceding READ UPDATE requirement as REWRITE.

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
    operations = re.sub(rf"EXEC CICS {mutation}.*?END-EXEC\.", f"""MOVE 16 TO WS-RESP-CD
           IF LOCK-HELD = 1 AND FORCE-FAILURE NOT = 'Y'
               {indexed_write}
               EVALUATE INDEX-STATUS
                   WHEN '00' MOVE 0 TO WS-RESP-CD
                   WHEN '23' MOVE 13 TO WS-RESP-CD
                   WHEN OTHER MOVE 12 TO WS-RESP-CD
               END-EVALUATE
           END-IF.""", operations, flags=re.S)
    operations = re.sub(r"(?m)^ +MOVE DFH(?:RED|GREEN|NEUTR) .*\n", "", operations)
    rules = re.sub(r"(?m)^ +MOVE DFHRED .*\n", "", rules)
    operations = operations.replace("DFHRESP(NORMAL)", "0").replace("DFHRESP(NOTFND)", "13")
    if deleting:
        operations += source[source.index("       INITIALIZE-ALL-FIELDS."):]
    return header + f"""       input-output section.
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
{password_request}          05 input-type pic x.
          05 save-request pic x.
          05 force-failure pic x.
""" + storage + f"""       01 open-status pic xx.
       01 index-status pic xx.
       01 lock-held pic 9 value zero.
       procedure division.
           open input request-file
           read request-file
           move input-user to usridini of {map_input}
           move input-first to fnamei of {map_input}
           move input-last to lnamei of {map_input}
{password_input}           move input-type to usrtypei of {map_input}
           open i-o security-file
           move index-status to open-status
           if save-request = 'Y'
               perform {submit}
           else
               perform process-enter-key
           end-if
           if open-status = '00' close security-file end-if
           close request-file
           display '@RESPONSE ' {id_output}fnamei of {map_input}
                   lnamei of {map_input} {password_output}
                   usrtypei of {map_input} ws-message
           display '@COMMAREA ' cdemo-general-info
                   cdemo-customer-info cdemo-account-info
                   cdemo-card-info
           goback.
       {send}.
           continue.
""" + rules + operations


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text(), source.stem))
