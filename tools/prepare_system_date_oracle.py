#!/usr/bin/env python3
"""Retain CODATE01's response construction with a frozen CICS clock substitute."""
from pathlib import Path
import re
import sys

from prepare_account_inquiry_oracle import keep


def prepare(source):
    text = "\n".join("      " + line[6:72].rstrip() for line in source.splitlines()) + "\n"
    inquiry = keep(text, "       4000-PROCESS-REQUEST-REPLY.", "       4100-PUT-REPLY.")
    clock = """           MOVE FUNCTION CURRENT-DATE TO CLOCK-READING
           MOVE CLOCK-READING(5:2) TO WS-MMDDYYYY(1:2)
           MOVE CLOCK-READING(7:2) TO WS-MMDDYYYY(4:2)
           MOVE CLOCK-READING(1:4) TO WS-MMDDYYYY(7:4)
           MOVE '-' TO WS-MMDDYYYY(3:1) WS-MMDDYYYY(6:1)
           MOVE CLOCK-READING(9:2) TO WS-TIME(1:2)
           MOVE CLOCK-READING(11:2) TO WS-TIME(4:2)
           MOVE CLOCK-READING(13:2) TO WS-TIME(7:2)
           MOVE ':' TO WS-TIME(3:1) WS-TIME(6:1)"""
    inquiry, count = re.subn(r"           EXEC CICS ASKTIME\b.*?END-EXEC\s*"
                            r"EXEC CICS FORMATTIME\b.*?END-EXEC", clock, inquiry, flags=re.S)
    if count != 1:
        raise ValueError("Expected exactly one CODATE01 CICS clock request")
    return """       IDENTIFICATION DIVISION.
       PROGRAM-ID. CODATE01.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 CLOCK-READING PIC X(21).
""" + keep(text, "       01 WS-DATE-TIME.", "       01 MQ-QUEUE ") + keep(
        text, "       01 REPLY-MESSAGE", "       LINKAGE SECTION.") + """
       PROCEDURE DIVISION.
       MAIN-PARA.
           ACCEPT REQUEST-MSG-COPY
           PERFORM 4000-PROCESS-REQUEST-REPLY
           GOBACK.
""" + inquiry + """       4100-PUT-REPLY.
           DISPLAY REPLY-MESSAGE.
"""


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(prepare(Path(sys.argv[1]).read_text()))
