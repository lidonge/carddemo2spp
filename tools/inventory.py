"""Inventory tracked CardDemo source at the pinned revision."""
from collections import Counter, defaultdict
from pathlib import Path
import re
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
tracked = subprocess.check_output(["git", "-C", root, "ls-files", "-z"]).decode().split("\0")
extensions = {".cbl": "COBOL", ".cpy": "Copybook", ".jcl": "JCL", ".bms": "BMS"}
totals = defaultdict(Counter)
programs = defaultdict(list)
vsam = defaultdict(set)
compiled = re.compile(rb"\bEXEC\s+CICS\b", re.I)
for name in filter(None, tracked):
    path = root / name
    kind = extensions.get(path.suffix.lower())
    if not kind:
        continue
    raw = path.read_bytes()
    totals[kind].update(files=1, lines=len(raw.splitlines()))
    if kind == "COBOL":
        # Fixed-format source, with comment and page-eject indicators in column 7.
        code = b"\n".join(line[7:72] for line in raw.splitlines() if line[6:7] not in (b"*", b"/"))
        if compiled.search(code):
            category = "CICS"
        elif name.startswith("app/cbl/") and path.stem.startswith("CB"):
            category = "Core batch"
        else:
            category = "Other non-CICS"
        programs[category].append(name)
    if kind == "JCL":
        for action, dataset in re.findall(rb"^\s*DEFINE\s+(CLUSTER|ALTERNATEINDEX)\s*\(\s*NAME\s*\(\s*([\w.$-]+)", raw, re.M | re.I):
            vsam[action.decode()].add(dataset.decode())

print("| Asset | Files | Physical lines |\n| --- | ---: | ---: |")
for kind, counts in totals.items():
    print(f"| {kind} | {counts['files']} | {counts['lines']} |")
for category, names in programs.items():
    print(f"\n### {category} ({len(names)} source files)\n")
    print(", ".join(f"`{name}`" for name in sorted(names)))
for action, names in vsam.items():
    print(f"\n### IDCAMS {action} ({len(names)} distinct literal names)\n")
    print(", ".join(f"`{name}`" for name in sorted(names)))
