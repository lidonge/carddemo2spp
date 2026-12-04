#!/usr/bin/env python3
"""Prepare a scratch copy of CardDemo online sources for the cb2j oracle.

Three oracle-only preparations, each a cb2j workaround (evidence/cics-oracle.md):
  F1  every plain COPY is expanded in place (cb2j fails on the level-10
      fragment CSUTLDWY, on COCOM01Y group moves and on ABEND-DATA sends);
  F2  the screen SEND MAP is replaced by CONTINUE (no CICS identity for a map
      group that is REDEFINED; screens are out of scope);
  F3  LENGTH(LENGTH OF ABEND-DATA) becomes LENGTH(134) (operand grammar).
DFHAID/DFHBMSCA come from oracle/cics (own minimal stand-ins).
Business statements are never changed.
"""
import pathlib, re, shutil, sys

root = pathlib.Path(sys.argv[1])          # upstream checkout
dest = pathlib.Path(sys.argv[2])          # scratch source tree
programs = sys.argv[3].split(",")
expand = {"COCRDUP": "cpy-bms/COCRDUP.CPY", "COACTUP": "cpy-bms/COACTUP.CPY"}
expand.update({c.stem: f"cpy/{c.name}" for c in (root / "app/cpy").glob("*.cpy")})
here = pathlib.Path(__file__).resolve().parent.parent
(dest / "cbl").mkdir(parents=True, exist_ok=True)
(dest / "cpy").mkdir(parents=True, exist_ok=True)
for cpy in (root / "app/cpy").glob("*.cpy"):
    shutil.copy(cpy, dest / "cpy" / cpy.name)
for cpy in (here / "oracle/cics").glob("*.cpy"):
    shutil.copy(cpy, dest / "cpy" / cpy.name)
copy = re.compile(r"^(.{6}) +COPY +'?([A-Z0-9]+)'? *\.? *$")
for program in programs:
    out = []
    for line in (root / "app/cbl" / f"{program}.cbl").read_text().splitlines():
        m = copy.match(line[:72].rstrip())
        if m and m.group(1)[-1:] != "*" and (m.group(2) in expand or (here / "oracle/cics" / (m.group(2) + ".cpy")).exists()):
            out.append(f"      *    cb2j oracle: COPY {m.group(2)} expanded")
            out += [l.rstrip("\r") for l in (root / "app" / expand[m.group(2)] if m.group(2) in expand else here / "oracle/cics" / (m.group(2) + ".cpy")).read_text().splitlines()]
        else:
            out.append(line)
    # SEND MAP FROM the output map: cb2j has no CICS identity for either map
    # group once one REDEFINES the other (F2). Screens are out of scope,
    # so the screen send is replaced by CONTINUE; the screen is not compared.
    text = "\n".join(out)
    text, n = re.subn(r"EXEC CICS SEND MAP\(CCARD-NEXT-MAP\).*?END-EXEC",
                      "CONTINUE", text, flags=re.S)
    assert n == 1, program
    # SEND FROM(ABEND-DATA) LENGTH(LENGTH OF ABEND-DATA): cb2j's CICS operand
    # grammar rejects LENGTH OF (F3); ABEND-DATA is 4+8+50+72 bytes.
    text, n = re.subn(r"LENGTH\(LENGTH OF ABEND-DATA\)", "LENGTH(134)", text)
    assert n == 1, program
    out = text.split("\n")
    (dest / "cbl" / f"{program}.cbl").write_text("\n".join(out) + "\n")
