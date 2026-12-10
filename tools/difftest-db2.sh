#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
prefix="${OCESQL_PREFIX:?Set OCESQL_PREFIX to a built Open COBOL ESQL 1.4.0 install}"
scratch="$PWD/.pilot-scratch"
upstream="$scratch/upstream"
[[ $(git -C "$upstream" rev-parse HEAD) == 59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e ]]
program="${1:?usage: difftest-db2.sh PROGRAM REPORT}"
report="${2:?usage: difftest-db2.sh PROGRAM REPORT}"
shift 2
case "$program" in
    COTRTLIC|COTRTUPC|COPAUS2C|COBTUPDT) ;;
    *) printf 'Unsupported Db2 program %s\n' "$program" >&2; exit 2 ;;
esac

work=$(mktemp -d "$scratch/db2-dt.XXXXXX")
cleanup() {
    if [[ -f "$work/pgdata/postmaster.pid" ]]; then
        pg_ctl -D "$work/pgdata" -m fast -w stop
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT
export TMPDIR="$work"
export LD_LIBRARY_PATH="$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export COB_PRE_LOAD="$prefix/lib/libocesql.so"
cobc=(cobc)
if ! command -v cobc >/dev/null; then
    compiler="$scratch/cobol"
    lib="$compiler/usr/lib/x86_64-linux-gnu"
    export LD_LIBRARY_PATH="$lib:$LD_LIBRARY_PATH"
    export COB_CONFIG_DIR="$compiler/etc/gnucobol"
    cobc=("$compiler/usr/bin/cobc" -A "-I$compiler/usr/include -I$compiler/usr/include/x86_64-linux-gnu" -L "$lib")
fi
extension="$upstream/app/app-transaction-type-db2"
copy="$prefix/share/open-cobol-esql/copy"
prepare=prepare_db2_browse_probe
case "$program" in
    COTRTUPC) prepare=prepare_db2_maintenance ;;
    COBTUPDT) prepare=prepare_db2_batch ;;
    COPAUS2C)
        prepare=prepare_db2_fraud
        extension="$upstream/app/app-authorization-ims-db2-mq"
        ;;
esac
python3 "tools/$prepare.py" "$extension" "$prefix/bin/ocesql" "$work/pinned.cbl" "oracle/$program-boundary.cob"
"${cobc[@]}" -std=ibm -I "$copy" -I "$upstream/app/cpy" -I "$extension/cpy" -I "$extension/cpy-bms" -x -o "$work/$program" "$work/pinned.cbl"

initdb -D "$work/pgdata" --no-locale --auth=trust > "$work/initdb.log"
unset PGHOSTADDR PGSERVICE
export PGHOST="$work" PGPORT=55443 PGUSER
PGUSER=$(id -un)
export USER="$PGUSER"
pg_ctl -D "$work/pgdata" -l "$work/postgres.log" -o "-k '$work' -c listen_addresses='' -p $PGPORT" -w start
psql=(psql -X -d postgres -v ON_ERROR_STOP=1)
"${psql[@]}" -c 'CREATE SCHEMA carddemo;'
if [[ $program == COPAUS2C ]]; then
    "${psql[@]}" -f "$extension/ddl/AUTHFRDS.ddl"
else
    "${psql[@]}" -f "$extension/ddl/TRNTYPE.ddl"
    sed 's/FOREIGN KEY TRC_TYPE_CODE (/CONSTRAINT TRC_TYPE_CODE FOREIGN KEY (/' \
        "$extension/ddl/TRNTYCAT.ddl" | "${psql[@]}"
fi
python3 tools/difftest_db2.py "$program" "$work/$program" "$report" "$@"
