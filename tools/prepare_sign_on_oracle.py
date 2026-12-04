"""Enter the pinned sign-on paragraphs with fixed records and a native index."""
from pathlib import Path
import re
import sys


def prepare(source):
    edit = source[source.index("       PROCESS-ENTER-KEY."):source.index("       SEND-SIGNON-SCREEN.")]
    read = source[source.index("       READ-USER-SEC-FILE."):]
    edit = re.sub(r"           EXEC CICS RECEIVE.*?END-EXEC\.", "", edit, flags=re.S)
    edit = re.sub(r" OF COSGN0AI|^.*MOVE -1.*\n", "", edit, flags=re.M)
    read = re.sub(r"           EXEC CICS READ.*?END-EXEC\.", """
           MOVE 12 TO WS-RESP-CD
           IF SEC-STATUS = '00'
               MOVE WS-USER-ID TO FIXTURE-USER-ID
               READ SECURITY-FILE
               EVALUATE SEC-STATUS
                   WHEN '00'
                       MOVE SECURITY-RECORD TO SEC-USER-DATA
                       MOVE ZERO TO WS-RESP-CD
                   WHEN '23' MOVE 13 TO WS-RESP-CD
               END-EVALUATE
           END-IF.
""", read, flags=re.S)
    read = re.sub(
        r"EXEC CICS XCTL\s+PROGRAM \('([^']+)'\).*?END-EXEC",
        r"MOVE '\1' TO FIXTURE-DESTINATION", read, flags=re.S,
    )
    read = re.sub(r"^.*MOVE -1.*\n", "", read, flags=re.M)
    return """       identification division.
       program-id. sign-on-fixture.
       environment division.
       input-output section.
       file-control.
           select request-file assign to REQUEST
               organization sequential.
           select security-file assign to USRSEC
               organization indexed access dynamic
               record key fixture-user-id file status sec-status.
       data division.
       file section.
       fd request-file.
       01 request-record.
          05 useridi pic x(8).
          05 passwdi pic x(8).
       fd security-file.
       01 security-record.
          05 fixture-user-id pic x(8).
          05 filler pic x(72).
       working-storage section.
       01 sec-status pic xx.
       01 fixture-destination pic x(8) value spaces.
""" + source[source.index("       01 WS-VARIABLES."):source.index("       COPY COCOM01Y.")] + """
       copy COCOM01Y.
       copy CSUSR01Y.
       procedure division.
           open input request-file
           read request-file
           open input security-file
           perform process-enter-key
           if sec-status = '00' or '23' close security-file end-if
           close request-file
           display '@RESPONSE ' fixture-destination ws-message
           display '@COMMAREA ' cdemo-general-info
                    cdemo-customer-info cdemo-account-info
                    cdemo-card-info
           goback.
       send-signon-screen.
           continue.
""" + edit + read


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(prepare(Path(sys.argv[1]).read_text()))
