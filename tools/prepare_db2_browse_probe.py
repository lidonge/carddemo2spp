"""Build a forward-browse probe from the original COTRTLIC paragraphs."""
from pathlib import Path
import re
import subprocess
import sys


def fixed_source(path):
    return "\n".join(" " * 6 + line[6:72].replace("\t", " ") for line in path.read_text().splitlines())


def for_precompiler(extension):
    source = fixed_source(extension / "cbl/COTRTLIC.cbl")
    includes = {
        "CSDB2RWY": fixed_source(extension / "cpy/CSDB2RWY.cpy"),
        "CSDB2RPY": fixed_source(extension / "cpy/CSDB2RPY.cpy"),
        "DCLTRTYP": """       01 DCLTRANSACTION-TYPE.
          10 DCL-TR-TYPE PIC X(2).
          10 DCL-TR-DESCRIPTION PIC X(50) VARYING.""",
    }
    for name, text in includes.items():
        source = re.sub(rf"(?m)^ +EXEC SQL +INCLUDE +{name} +END-EXEC\.?$", lambda _: text, source)
    source = re.sub(r"(?m)^ +EXEC SQL +INCLUDE +SQLCA +END-EXEC\.?$",
                    "       EXEC SQL INCLUDE SQLCA END-EXEC.\n", source)
    storage, procedures = source.split("       PROCEDURE DIVISION.", 1)
    storage = re.sub(r"(?m)^ +COPY DFH(?:AID|BMSCA)\.\n", "", storage)
    attributes = ("DFHBLUE", "DFHBMASF", "DFHBMDAR", "DFHBMFSE", "DFHBMPRF", "DFHBMPRO", "DFHNEUTR", "DFHRED")
    constants = "".join(f'       78 {name} VALUE X"00".\n' for name in attributes)
    storage = storage.replace("       WORKING-STORAGE SECTION.", """       WORKING-STORAGE SECTION.
       01 EIBCALEN PIC S9(4) COMP VALUE 0.
       01 DFHEIBLK PIC X(128).
       01 DB-NAME PIC X(32) VALUE 'postgres'.
       01 DB-USER PIC X(32).
       01 DB-PASS PIC X(32) VALUE SPACES.
""" + constants)
    cursor_pattern = r"(?m)^ +EXEC SQL\s+DECLARE (C-TR-TYPE-[A-Z]+) CURSOR FOR[\s\S]*?END-EXEC"
    for cursor in re.finditer(cursor_pattern, storage):
        # OCESQL requires these statements in PROCEDURE DIVISION.
        name = cursor[1]
        procedures = re.sub(rf"(?m)^ +EXEC SQL\s+OPEN {name}\s+END-EXEC",
                            lambda match: cursor[0] + ".\n" + match[0], procedures)
    storage = re.sub(cursor_pattern, "", storage)
    # Protect periods in level-88 literals from the OCESQL working-storage lexer.
    if "~" in source:
        raise ValueError("The source contains the temporary literal escape")
    storage = re.sub(r"'[^'\n]*'", lambda literal: literal[0].replace(".", "~"), storage)
    procedures = procedures.replace("DCL-TR-DESCRIPTION-TEXT", "DCL-TR-DESCRIPTION-ARR")
    procedures = re.sub(r"C-TR-TYPE-(FORWARD|BACKWARD)", r"C_TR_TYPE_\1", procedures)
    procedures = re.sub(r"(?m)^ +FROM SYSIBM\.SYSDUMMY1\s+FETCH FIRST 1 ROW ONLY", "", procedures)
    return storage + """       PROCEDURE DIVISION.
       ORACLE-ENTRY.
           ACCEPT DB-USER FROM ENVIRONMENT 'USER'
           EXEC SQL CONNECT :DB-USER IDENTIFIED BY :DB-PASS
                    USING :DB-NAME END-EXEC
           IF SQLCODE NOT = ZERO
               DISPLAY 'CONNECT FAILED ' SQLCODE ' ' SQLSTATE
               MOVE 1 TO RETURN-CODE GOBACK
           END-IF
           ACCEPT WS-START-KEY FROM ENVIRONMENT 'CTLI_START_KEY'
           MOVE '0' TO WS-EDIT-TYPE-FLAG WS-EDIT-DESC-FLAG
           INITIALIZE WS-SCREEN-DATA-IN
           MOVE ZERO TO WS-CA-SCREEN-NUM
           PERFORM 8000-READ-FORWARD THROUGH 8000-READ-FORWARD-EXIT
           DISPLAY '@PAGE ' WS-ROW-NUMBER ' '
                   WS-CA-FIRST-TR-CODE ' ' WS-CA-LAST-TR-CODE ' '
                   WS-CA-NEXT-PAGE-IND
           PERFORM VARYING I FROM 1 BY 1 UNTIL I > WS-ROW-NUMBER
               DISPLAY '@ROW ' WS-CA-ROW-TR-CODE-OUT(I) ' '
                       WS-CA-ROW-TR-DESC-OUT(I)
           END-PERFORM
           EXEC SQL DISCONNECT ALL END-EXEC
           GOBACK.
""" + procedures + "\n"


def compile_input(extension, ocesql, work):
    source = work / "ctli.cbl"
    generated = work / "CTLI.cob"
    source.write_text(for_precompiler(extension))
    subprocess.run([ocesql, source, generated], check=True)
    cobol = generated.read_text().replace("~", ".")
    # The probe enters only the forward-browse paragraph. Terminal commands are inert.
    cobol = re.sub(r"EXEC CICS\s+(RETURN|XCTL)\b.*?END-EXEC", "GOBACK", cobol, flags=re.S)
    cobol = re.sub(r"EXEC CICS\b.*?END-EXEC", "CONTINUE", cobol, flags=re.S)
    return re.sub(r"       COPY 'CSSTRPFY'\s*\.", """       YYYY-STORE-PFKEY.
           CONTINUE.
       YYYY-STORE-PFKEY-EXIT.
           EXIT.""", cobol)


if __name__ == "__main__":
    extension, ocesql, output = map(Path, sys.argv[1:])
    output.write_text(compile_input(extension, ocesql, output.parent))
