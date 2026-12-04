"""Extract COTRTLIC SQL for a PostgreSQL and OCESQL integration probe."""
from pathlib import Path
import re
import sys


def statement(source, paragraph):
    pattern = rf"^[ ]*{paragraph}\.[\s\S]*?\b(EXEC SQL\b[\s\S]*?\bEND-EXEC)"
    sql = re.search(pattern, source, re.MULTILINE)
    if not sql:
        raise ValueError(f"Missing SQL statement in {paragraph}")
    return format_sql(sql[1])


def format_sql(sql):
    return "\n".join("           " + line.strip() for line in sql.splitlines()) + "."


def prepare(source):
    source = "\n".join(line[7:72].expandtabs(4) for line in source.splitlines())
    count, update, delete = (statement(source, paragraph) for paragraph in (
        "9100-CHECK-FILTERS", "9200-UPDATE-RECORD", "9300-DELETE-RECORD",
    ))
    cursors = re.findall(r"\bEXEC SQL\s+DECLARE C-TR-TYPE-\w+ CURSOR FOR[\s\S]*?\bEND-EXEC", source)
    if len(cursors) != 2:
        raise ValueError("Expected both COTRTLIC browse cursors")
    # OCESQL interpolates cursor names as unquoted PostgreSQL identifiers.
    declarations = "\n".join(format_sql(re.sub(r"C-TR-TYPE-\w+", lambda name: name[0].replace("-", "_"), sql))
                             for sql in cursors)
    return f"""       IDENTIFICATION DIVISION.
       PROGRAM-ID. DB2-PROBE.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       EXEC SQL BEGIN DECLARE SECTION END-EXEC.
       01 DB-NAME PIC X(32) VALUE 'postgres'.
       01 DB-USER PIC X(32).
       01 DB-PASS PIC X(32) VALUE SPACES.
       01 WS-RECORDS-COUNT PIC 9(9).
       01 WS-EDIT-TYPE-FLAG PIC X(1) VALUE '1'.
       01 WS-TYPE-CD-FILTER PIC X(2) VALUE '91'.
       01 WS-EDIT-DESC-FLAG PIC X(1) VALUE '1'.
       01 WS-TYPE-DESC-FILTER PIC X(50) VALUE '%Demo%'.
       01 WS-START-KEY PIC X(2) VALUE '91'.
       01 DCL-TR-TYPE PIC X(2) VALUE '91'.
       01 DCL-TR-DESCRIPTION PIC X(50) VARYING.
       EXEC SQL END DECLARE SECTION END-EXEC.
       EXEC SQL INCLUDE SQLCA END-EXEC.

       PROCEDURE DIVISION.
           ACCEPT DB-USER FROM ENVIRONMENT 'USER'
           EXEC SQL CONNECT :DB-USER IDENTIFIED BY :DB-PASS
                    USING :DB-NAME END-EXEC
           DISPLAY 'CONNECT ' SQLCODE ' ' SQLSTATE
           IF SQLCODE NOT = ZERO MOVE 1 TO RETURN-CODE GOBACK END-IF
{count}
           DISPLAY 'COUNT ' SQLCODE ' ' SQLSTATE ' ' WS-RECORDS-COUNT
           IF SQLCODE NOT = ZERO OR WS-RECORDS-COUNT NOT = 1
               MOVE 2 TO RETURN-CODE GOBACK
           END-IF
{declarations}
           EXEC SQL OPEN C_TR_TYPE_FORWARD END-EXEC
           DISPLAY 'OPEN FORWARD ' SQLCODE ' ' SQLSTATE
           IF SQLCODE NOT = ZERO MOVE 7 TO RETURN-CODE GOBACK END-IF
           EXEC SQL FETCH C_TR_TYPE_FORWARD
               INTO :DCL-TR-TYPE, :DCL-TR-DESCRIPTION END-EXEC
           DISPLAY 'FORWARD ' SQLCODE ' ' DCL-TR-TYPE
           IF SQLCODE NOT = ZERO OR DCL-TR-TYPE NOT = '91'
               MOVE 5 TO RETURN-CODE GOBACK
           END-IF
           EXEC SQL CLOSE C_TR_TYPE_FORWARD END-EXEC
           MOVE '92' TO WS-START-KEY
           EXEC SQL OPEN C_TR_TYPE_BACKWARD END-EXEC
           EXEC SQL FETCH C_TR_TYPE_BACKWARD
               INTO :DCL-TR-TYPE, :DCL-TR-DESCRIPTION END-EXEC
           DISPLAY 'BACKWARD ' SQLCODE ' ' DCL-TR-TYPE
           IF SQLCODE NOT = ZERO OR DCL-TR-TYPE NOT = '91'
               MOVE 6 TO RETURN-CODE GOBACK
           END-IF
           EXEC SQL CLOSE C_TR_TYPE_BACKWARD END-EXEC
           MOVE 'Updated Probe' TO DCL-TR-DESCRIPTION-ARR
           MOVE 13 TO DCL-TR-DESCRIPTION-LEN
{update}
           DISPLAY 'UPDATE ' SQLCODE ' ' SQLSTATE
           IF SQLCODE NOT = ZERO MOVE 3 TO RETURN-CODE GOBACK END-IF
           EXEC SQL COMMIT END-EXEC
{delete}
           DISPLAY 'DELETE ' SQLCODE ' ' SQLSTATE
           IF SQLSTATE NOT = '23503'
               MOVE 4 TO RETURN-CODE GOBACK
           END-IF
           EXEC SQL ROLLBACK END-EXEC
           EXEC SQL DISCONNECT ALL END-EXEC
           GOBACK.
"""


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.write_text(prepare(source.read_text()))
