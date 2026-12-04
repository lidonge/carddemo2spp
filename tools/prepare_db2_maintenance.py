"""Precompile pinned COTRTUPC with an isolated PostgreSQL/CICS boundary."""
from pathlib import Path
import re
import subprocess
import sys

from prepare_db2_browse_probe import TRANSACTION_TYPE_HOST, adapt_type_sql_status, fixed_source


def prepare(extension, boundary):
    source = fixed_source(extension / "cbl/COTRTUPC.cbl")
    source = re.sub(r"EXEC SQL\s+INCLUDE SQLCA\s+END-EXEC\.?",
                    "EXEC SQL INCLUDE SQLCA END-EXEC.", source)
    source = re.sub(r"      +EXEC SQL INCLUDE DCLTRTYP END-EXEC\s*\n",
                    TRANSACTION_TYPE_HOST + "\n", source)
    # DCLTRCAT is unused by COTRTUPC; the referenced category table is enforced by the DDL.
    source = re.sub(r"(?m)^ +EXEC SQL INCLUDE DCLTRCAT END-EXEC\s*\n", "", source)
    source = re.sub(r"(?m)^ +COPY DFH(?:AID|BMSCA)\.\s*\n", "", source)
    storage, procedure = source.split("       PROCEDURE DIVISION.", 1)
    storage = re.sub(r"       LINKAGE SECTION\..*", "", storage, flags=re.S)
    storage = re.sub(r"'[^'\n]*'", lambda literal: literal[0].replace(".", "~"), storage)
    declarations, entry, bridge = boundary.read_text().split("      * ---\n")
    procedure = procedure.replace("DCL-TR-DESCRIPTION-TEXT", "DCL-TR-DESCRIPTION-ARR")
    procedure = re.sub(r"EXEC CICS\s+SYNCPOINT\s+END-EXEC", "EXEC SQL COMMIT END-EXEC", procedure)
    procedure = adapt_type_sql_status(procedure)
    procedure = re.sub(r"EXEC CICS\s+RECEIVE\b.*?END-EXEC", "PERFORM ORACLE-REQUEST", procedure, flags=re.S)
    procedure = re.sub(r"EXEC CICS\s+RETURN\b.*?END-EXEC",
                       "PERFORM ORACLE-RESPONSE\n           GOBACK", procedure, flags=re.S)
    procedure = re.sub(
        r"(3000-SEND-MAP\s*\.).*?(?=       3000-SEND-MAP-EXIT\.)",
        r"\1\n           PERFORM 3200-SETUP-SCREEN-VARS\n"
        r"               THRU 3200-SETUP-SCREEN-VARS-EXIT\n"
        r"           PERFORM 3250-SETUP-INFOMSG\n"
        r"               THRU 3250-SETUP-INFOMSG-EXIT.\n", procedure, flags=re.S
    )
    # Presentation paragraphs are unreachable from the oracle request entry.
    procedure = re.sub(r"(?m)^       3300-SETUP-SCREEN-ATTRS\..*?(?=       9000-READ-TRANTYPE\.)",
                       "", procedure, flags=re.S)
    return storage + declarations + "       PROCEDURE DIVISION.\n" + entry + procedure + "\n" + bridge


def main():
    extension, ocesql, output, boundary = map(Path, sys.argv[1:])
    source = output.with_suffix(".source.cbl")
    generated = output.with_suffix(".esql.cbl")
    source.write_text(prepare(extension, boundary))
    subprocess.run([ocesql, source, generated], check=True)
    cobol = generated.read_text().replace("~", ".")
    cobol = re.sub(r"EXEC CICS\s+XCTL\b.*?END-EXEC", "GOBACK", cobol, flags=re.S)
    cobol = re.sub(r"EXEC CICS\b.*?END-EXEC", "CONTINUE", cobol, flags=re.S)
    cobol = re.sub(r"       COPY 'CSSTRPFY'\s*\.", """       YYYY-STORE-PFKEY.
           PERFORM ORACLE-COMMAND.
       YYYY-STORE-PFKEY-EXIT.
           EXIT.""", cobol)
    output.write_text(cobol)


if __name__ == "__main__":
    main()
