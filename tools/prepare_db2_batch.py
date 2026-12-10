"""Precompile pinned COBTUPDT (Db2 batch) for an isolated PostgreSQL schema.

DSN RUN gives the batch step one unit of work that Db2 commits at normal end; a failed statement
is rolled back on its own and the step continues. PostgreSQL aborts the whole transaction after a
failed statement, so the scratch copy commits after every successful statement and rolls back only
the failed one. The end state equals Db2's because COBTUPDT never abends or rolls back.
"""
from pathlib import Path
import re
import subprocess
import sys

from prepare_db2_browse_probe import fixed_source

DB2_STATUS = """
           MOVE SQLCODE TO ORACLE-SQLCODE
           MOVE SQLSTATE TO ORACLE-SQLSTATE
           IF ORACLE-SQLCODE < ZERO
               EXEC SQL ROLLBACK END-EXEC
           ELSE
               EXEC SQL COMMIT END-EXEC
           END-IF
           MOVE ORACLE-SQLCODE TO SQLCODE
           MOVE ORACLE-SQLSTATE TO SQLSTATE
           EVALUATE SQLSTATE
               WHEN '23503' MOVE -532 TO SQLCODE
               WHEN '23505' MOVE -803 TO SQLCODE
           END-EVALUATE"""
# OCESQL reports SQLCODE 0 for an UPDATE or DELETE that touches no row; Db2 reports +100.
ZERO_ROWS = """
           IF SQLCODE = ZERO AND SQLERRD(3) = ZERO
               MOVE 100 TO SQLCODE
           END-IF"""


def prepare(extension, boundary):
    source = fixed_source(extension / "cbl/COBTUPDT.cbl")
    source = re.sub(r"EXEC SQL\s+INCLUDE SQLCA\s+END-EXEC\.?", "EXEC SQL INCLUDE SQLCA END-EXEC.", source)
    # DCLTRTYP is unused: the statements bind the input record fields.
    source = re.sub(r"(?m)^ +EXEC SQL INCLUDE DCLTRTYP END-EXEC\s*\n", "", source)
    storage, procedure = source.split("       PROCEDURE DIVISION.", 1)
    storage = re.sub(r"'[^'\n]*'", lambda literal: literal[0].replace(".", "~"), storage)
    declarations, entry = boundary.read_text().split("      * ---\n")

    def status(match):
        return match[0] + (ZERO_ROWS if match[1] != "INSERT" else "") + DB2_STATUS

    procedure = re.sub(r"EXEC SQL\s+(INSERT|UPDATE|DELETE)\b.*?END-EXEC", status, procedure, flags=re.S)
    return storage + declarations + "       PROCEDURE DIVISION.\n" + entry + procedure + "\n"


def main():
    extension, ocesql, output, boundary = map(Path, sys.argv[1:])
    source = output.with_suffix(".source.cbl")
    generated = output.with_suffix(".esql.cbl")
    source.write_text(prepare(extension, boundary))
    subprocess.run([ocesql, source, generated], check=True)
    output.write_text(generated.read_text().replace("~", "."))


if __name__ == "__main__":
    main()
