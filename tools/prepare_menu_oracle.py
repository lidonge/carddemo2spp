"""Keep the pinned menu validation with stubbed program availability and transfer."""
from pathlib import Path
import re
import sys

from prepare_card_list_oracle import between


def prepare(source, program):
    source = "\n".join(line[:72].rstrip() for line in source.splitlines()) + "\n"
    header = source[:source.index("       DATA DIVISION.")]
    storage = between(source, "       WORKING-STORAGE SECTION.", "       LINKAGE SECTION.")
    storage = re.sub(r"(?m)^ +COPY DFH(?:AID|BMSCA)\.\n", "", storage)
    rules = between(source, "       PROCESS-ENTER-KEY.", "       RETURN-TO-SIGNON-SCREEN.")
    rules = re.sub(r"EXEC CICS\s+INQUIRE\b.*?END-EXEC", "CONTINUE", rules, flags=re.S)
    if program == "COMEN01C":
        # An invalid numeric subscript can access unallocated storage before the error guard.
        start = rules.index("           IF CDEMO-USRTYP-USER AND")
        end = rules.index("           IF NOT ERR-FLG-ON", start)
        rules = (rules[:start] + "           IF NOT ERR-FLG-ON\n" +
                 rules[start:end] + "           END-IF\n\n" + rules[end:])
    rules = rules.replace("EIBRESP = DFHRESP(NORMAL)", "AUTHORIZATION-INSTALLED = 'Y'")
    rules = re.sub(r"EXEC CICS\s+XCTL\b.*?END-EXEC", "PERFORM EMIT-RESULT\n                     GOBACK", rules, flags=re.S)
    rules = re.sub(r"(?m)^ +MOVE DFH(?:RED|GREEN) .*\n", "", rules)
    map_input = "COMEN1AI" if program == "COMEN01C" else "COADM1AI"
    return header + f"""       input-output section.
       file-control.
           select request-file assign to REQUEST
               organization sequential.
       data division.
       file section.
       fd request-file.
       01 fixture-request.
          05 raw-option pic xx.
          05 user-type pic x.
          05 authorization-installed pic x.
""" + storage + f"""       procedure division.
           open input request-file
           read request-file
           move raw-option to optioni of {map_input}
           move user-type to cdemo-user-type
           move spaces to ws-message
           set err-flg-off to true
           perform process-enter-key
           perform emit-result
           goback.
       send-menu-screen.
           continue.
       emit-result.
           close request-file
           display '@RESPONSE ' ws-message
           display '@COMMAREA ' cdemo-user-id cdemo-user-type
                   cdemo-customer-info cdemo-account-info
                   cdemo-card-info.
""" + rules


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text(), source.stem))
