"""Adapt the pinned COPAUS2C runtime boundary to OCESQL and PostgreSQL."""
from pathlib import Path
import re
import subprocess
import sys

from prepare_db2_browse_probe import fixed_source


def prepare(extension, boundary):
    source = fixed_source(extension / "cbl/COPAUS2C.cbl")
    source = re.sub(r"EXEC SQL\s+INCLUDE SQLCA\s+END-EXEC\.", "EXEC SQL INCLUDE SQLCA END-EXEC.", source)
    host = fixed_source(extension / "dcl/AUTHFRDS.dcl")
    host = host[host.index("       01  DCLAUTHFRDS."):]
    host = re.sub(r"           10 MERCHANT-NAME\..*?(?=           10 MERCHANT-CITY)",
                  "           10 MERCHANT-NAME PIC X(22) VARYING.\n", host, flags=re.S)
    host = re.sub(r"(POS-ENTRY-MODE\s+PIC S9\(4\) USAGE) COMP\.", r"\1 COMP-3.", host)
    source = re.sub(r"(?m)^ +EXEC SQL\s+INCLUDE AUTHFRDS\s+END-EXEC\.",
                    lambda _: host, source)
    storage, procedure = source.split("       PROCEDURE DIVISION.", 1)
    storage = storage.replace("       LINKAGE SECTION.", "")
    declarations, entry, results = boundary.read_text().split("      * ---\n")
    procedure = procedure.replace("MERCHANT-NAME-TEXT", "MERCHANT-NAME-ARR")
    procedure = re.sub(r"EXEC CICS ASKTIME\b.*?END-EXEC", "CONTINUE", procedure, flags=re.S)
    procedure = re.sub(r"EXEC CICS FORMATTIME\b.*?END-EXEC",
                       "ACCEPT WS-CUR-DATE FROM ENVIRONMENT 'FRAUD_CLOCK'", procedure, flags=re.S)
    procedure = re.sub(r"TIMESTAMP_FORMAT\s*\(:AUTH-TS,\s*'YY-MM-DD HH24\.MI\.SSNNNNNN'\)",
                       "TO_TIMESTAMP('20' || :AUTH-TS,\n"
                       "                            'YYYY-MM-DD HH24.MI.SSUS')", procedure)
    procedure = re.sub(r"\bCURRENT DATE\b", "CURRENT_DATE", procedure)
    # A PostgreSQL unique failure aborts the transaction; the CICS caller's
    # fresh unit of work can proceed through the pinned duplicate handler.
    procedure = procedure.replace("           IF SQLCODE = ZERO", """           IF SQLSTATE = '23505'
               EXEC SQL ROLLBACK END-EXEC
               MOVE -803 TO SQLCODE
           END-IF
           IF SQLCODE = ZERO""", 1)
    procedure = re.sub(r"EXEC CICS RETURN\s+END-EXEC", "PERFORM ORACLE-FINISH\n           GOBACK", procedure)
    return storage + declarations + "       PROCEDURE DIVISION.\n" + entry + procedure + "\n" + results


def main():
    extension, ocesql, output, boundary = map(Path, sys.argv[1:])
    source = output.with_suffix(".source.cbl")
    source.write_text(prepare(extension, boundary))
    subprocess.run([ocesql, source, output], check=True)


if __name__ == "__main__":
    main()
