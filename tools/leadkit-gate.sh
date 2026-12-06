#!/usr/bin/env bash
# `leadkit draft --difftest` gate for the authorization programs: put one candidate calculate into a private copy of the
# project, build the S++ and run the full difftest grid. Exit 0 only when there is no difference on any case.
# Usage: tools/leadkit-gate.sh PROGRAM UNIT CANDIDATE.spp   (needs JAVA_HOME, BASIC_CLI_JAR, CARDEMO_SDK_M2)
set -euo pipefail
program="${1:?PROGRAM}" unit="${2:?UNIT}" candidate="$(realpath "${3:?CANDIDATE}")"
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$repo/.pilot-scratch"
work="$(mktemp -d "$repo/.pilot-scratch/gate.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT
cp -r "$repo/spp" "$repo/tools" "$repo/runner" "$work/"
mkdir -p "$work/.pilot-scratch"
ln -s "$repo/.pilot-scratch/auth" "$work/.pilot-scratch/auth"
[[ -e "$repo/.pilot-scratch/upstream" ]] && ln -s "$repo/.pilot-scratch/upstream" "$work/.pilot-scratch/upstream"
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
cd "$work/tools"
python3 auth_difftest.py "$program" "$work/difftest.json"
