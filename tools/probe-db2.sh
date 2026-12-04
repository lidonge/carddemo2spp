#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
prefix="${OCESQL_PREFIX:?Set OCESQL_PREFIX to a built Open COBOL ESQL 1.4.0 install}"
scratch="$PWD/.pilot-scratch"
upstream="$scratch/upstream"
version=59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e
[[ $(git -C "$upstream" rev-parse HEAD) == "$version" ]]
extension="$upstream/app/app-transaction-type-db2"
probe=$(mktemp -d "$scratch/db2-probe.XXXXXX")
trap 'rm -rf -- "$probe"' EXIT
export TMPDIR="$probe"

cobc=(cobc)
if ! command -v cobc >/dev/null; then
    compiler="$scratch/cobol"
    lib="$compiler/usr/lib/x86_64-linux-gnu"
    export LD_LIBRARY_PATH="$lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export COB_CONFIG_DIR="$compiler/etc/gnucobol"
    cobc=("$compiler/usr/bin/cobc" -A "-I$compiler/usr/include -I$compiler/usr/include/x86_64-linux-gnu" -L "$lib")
fi

copy="$prefix/share/open-cobol-esql/copy"
export LD_LIBRARY_PATH="$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export COB_PRE_LOAD="$prefix/lib/libocesql.so"
python3 tools/prepare_db2_probe.py "$extension/cbl/COTRTLIC.cbl" "$probe/probe.cbl"
"$prefix/bin/ocesql" --inc="$copy" "$probe/probe.cbl" "$probe/precompiled.cbl"
"${cobc[@]}" -I "$copy" -x -o "$probe/probe" "$probe/precompiled.cbl"
python3 tools/prepare_db2_browse_probe.py "$extension" "$prefix/bin/ocesql" "$probe/browse.cbl"
"${cobc[@]}" -std=ibm -I "$copy" -I "$upstream/app/cpy" -I "$extension/cpy-bms" \
    -x -o "$probe/browse" "$probe/browse.cbl"

initdb -D "$probe/pgdata" --no-locale --auth=trust > "$probe/initdb.log"
unset PGHOSTADDR PGSERVICE
export PGHOST="$probe" PGPORT=55443 PGUSER
PGUSER=$(id -un)
export USER="$PGUSER"
pg_ctl -D "$probe/pgdata" -l "$probe/postgres.log" -o "-k '$probe' -c listen_addresses='' -p $PGPORT" -w start
trap 'pg_ctl -D "$probe/pgdata" -m fast -w stop && rm -rf -- "$probe"' EXIT

psql=(psql -X -d postgres -v ON_ERROR_STOP=1)
"${psql[@]}" -c 'CREATE SCHEMA carddemo;'
"${psql[@]}" -f "$extension/ddl/TRNTYPE.ddl"
sed 's/FOREIGN KEY TRC_TYPE_CODE (/CONSTRAINT TRC_TYPE_CODE FOREIGN KEY (/' \
    "$extension/ddl/TRNTYCAT.ddl" > "$probe/TRNTYCAT.pg.sql"
"${psql[@]}" -f "$probe/TRNTYCAT.pg.sql"
"${psql[@]}" -f "$upstream/app/app-authorization-ims-db2-mq/ddl/AUTHFRDS.ddl"
"${psql[@]}" -c "INSERT INTO carddemo.transaction_type VALUES ('91','Demo Probe');
    INSERT INTO carddemo.transaction_type_category VALUES ('91','0001','Demo child');"
"$probe/probe"
rows=$("${psql[@]}" -At -c 'SELECT tr_type,tr_description FROM carddemo.transaction_type;')
printf 'Rows after probe: %s\n' "$rows"
[[ "$rows" == '91|Updated Probe' ]]

"${psql[@]}" -c "INSERT INTO carddemo.transaction_type
    SELECT lpad(i::text, 2, '0'), 'Synthetic ' || i FROM generate_series(11,22) i;"
python3 - "$probe/browse" <<'PYTHON'
import os
import subprocess
import sys

for start, expected_page, expected_keys in [
    ("11", b"@PAGE +00007 11 18 Y", [11, 12, 13, 14, 15, 16, 17]),
    ("19", b"@PAGE +00005 19    \0", [19, 20, 21, 22, 91]),
]:
    output = subprocess.check_output([sys.argv[1]], env=os.environ | {"CTLI_START_KEY": start})
    page, *rows = output.splitlines()
    expected_rows = [f"@ROW {key:02} {('Updated Probe' if key == 91 else f'Synthetic {key}'):50}".encode()
                     for key in expected_keys]
    assert (page, rows) == (expected_page, expected_rows), output
    print(f"COTRTLIC forward start {start}: {len(rows)} rows, keys {expected_keys}, page {page[6:]!r}")
PYTHON
