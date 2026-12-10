#!/usr/bin/env bash
# `leadkit draft --difftest` gate: put one candidate calculate into a private copy of the project, build the
# S++ and run the full difftest grid of the program. Exit 0 only when there is no difference on any case.
# Usage: tools/leadkit-gate.sh PROGRAM UNIT CANDIDATE.spp   (needs JAVA_HOME, BASIC_CLI_JAR, CARDEMO_SDK_M2;
# the Db2 programs also need OCESQL_PREFIX and PostgreSQL on PATH)
set -euo pipefail
program="${1:?PROGRAM}" unit="${2:?UNIT}" candidate="$(realpath "${3:?CANDIDATE}")"
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$repo/.pilot-scratch"
work="$(mktemp -d "$repo/.pilot-scratch/gate.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT
cp -r "$repo/spp" "$repo/tools" "$repo/runner" "$repo/app" "$repo/oracle" "$work/"
mkdir -p "$work/.pilot-scratch"
for shared in auth upstream cobol oracle; do
    [[ -e "$repo/.pilot-scratch/$shared" ]] && ln -s "$(realpath "$repo/.pilot-scratch/$shared")" "$work/.pilot-scratch/$shared"
done
python3 - "$work/spp/$program.spp" "$unit" "$candidate" <<'PY'
import re
import sys

path, unit, candidate = sys.argv[1:]
text = open(path).read()
match = re.search(r"(?m)^atomic calculate %s\(" % re.escape(unit), text)
if not match:
    raise SystemExit(f"{unit} not found in {path}")
depth, end = 0, match.end()
for index in range(text.index("{", match.end()), len(text)):
    depth += (text[index] == "{") - (text[index] == "}")
    if depth == 0:
        end = index + 1
        break
open(path, "w").write(text[:match.start()] + open(candidate).read().strip() + text[end:])
PY
(cd "$work" && tools/build-spp.sh >"$work/build.log" 2>&1) || { tail -5 "$work/build.log" >&2; exit 2; }
case "$program" in
    COPAUA0C|COPAUS0C|COPAUS1C) cd "$work/tools" && python3 auth_difftest.py "$program" "$work/difftest.json" ;;
    COTRTLIC|COTRTUPC|COPAUS2C|COBTUPDT) cd "$work" && tools/difftest-db2.sh "$program" "$work/difftest.json" >"$work/difftest.log" 2>&1 \
        || { grep -A3 "^$program:" "$work/difftest.log" >&2; exit 1; } ;;
    *) cd "$work" && python3 tools/difftest.py "$program" "$work/difftest.json" ;;
esac
