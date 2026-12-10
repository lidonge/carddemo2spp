#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
scratch="$PWD/.pilot-scratch"
upstream="$scratch/upstream"
version=59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e
mkdir -p "$scratch/oracle"
if [[ ! -e "$upstream" ]]; then
    git clone https://github.com/aws-samples/aws-mainframe-modernization-carddemo "$upstream"
    git -C "$upstream" config user.name Claude
    git -C "$upstream" config user.email noreply@anthropic.com
    git -C "$upstream" checkout --detach "$version"
fi
[[ $(git -C "$upstream" rev-parse HEAD) == "$version" ]]
cmp LICENSE "$upstream/LICENSE"

if ! command -v cobc >/dev/null; then
    base="$scratch/cobol"
    mkdir -p "$base"
    if [[ ! -f "$base/usr/include/x86_64-linux-gnu/gmp.h" ]]; then
        (
            cd -- "$base"
            apt-get download gnucobol3=3.1.2-5 libcob4=3.1.2-5 libcob4-dev=3.1.2-5 libgmp-dev
            for package in gnucobol3_*.deb libcob4_*.deb libcob4-dev_*.deb libgmp-dev_*.deb; do
                dpkg-deb -x "$package" .
            done
        )
    fi
    lib="$base/usr/lib/x86_64-linux-gnu"
    export LD_LIBRARY_PATH="$lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export COB_CONFIG_DIR="$base/etc/gnucobol"
    cobc=("$base/usr/bin/cobc" -A "-I$base/usr/include -I$base/usr/include/x86_64-linux-gnu" -L "$lib")
else
    cobc=(cobc)
fi
export TMPDIR="$scratch"
dest="$scratch/oracle"
"${cobc[@]}" -info > "$dest/compiler.txt"
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -x -o "$dest/post" "$upstream/app/cbl/CBTRN02C.cbl"
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -m -o "$dest/CBACT04C.so" "$upstream/app/cbl/CBACT04C.cbl"
"${cobc[@]}" -std=ibm -free -x -o "$dest/interest" oracle/interest-job.cob
"${cobc[@]}" -std=ibm -free -m -o "$dest/CEE3ABD.so" oracle/CEE3ABD.cob
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -x -o "$dest/CBACT01C" "$upstream/app/cbl/CBACT01C.cbl"
"${cobc[@]}" -std=ibm -free -m -o "$dest/COBDATFT.so" oracle/COBDATFT.cob
for program in CBACT02C CBACT03C CBCUS01C CBTRN01C CBTRN03C; do
    "${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -x -o "$dest/$program" "$upstream/app/cbl/$program.cbl"
done
mkdir -p "$dest/patched"
for program in CBEXPORT CBIMPORT; do
    source="$dest/patched/$program.cbl"
    patch --batch --forward --silent --output "$source" "$upstream/app/cbl/$program.cbl" "oracle/patches/$program.patch"
    "${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -x -o "$dest/$program" "$source"
done
source="$dest/patched/CBSTM03A.CBL"
patch --batch --forward --silent --output "$source" "$upstream/app/cbl/CBSTM03A.CBL" oracle/patches/CBSTM03A.patch
"${cobc[@]}" -std=ibm -ftab-width=4 -I "$upstream/app/cpy" -x -o "$dest/CBSTM03A" "$source"
"${cobc[@]}" -std=ibm -m -o "$dest/CBSTM03B.so" "$upstream/app/cbl/CBSTM03B.CBL"
"${cobc[@]}" -std=ibm -free -x -o "$dest/statement-file-job" oracle/statement-file-job.cob
source="$dest/patched/COBIL00C.cbl"
patch --batch --forward --silent --output "$source" "$upstream/app/cbl/COBIL00C.cbl" oracle/patches/COBIL00C-billing-entry.patch
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/COBIL00C-fallback" "$source"
source="$dest/patched/COTRN02C.cbl"
patch --batch --forward --silent --output "$source" "$upstream/app/cbl/COTRN02C.cbl" oracle/patches/COTRN02C-transaction-entry.patch
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/COTRN02C-fallback" "$source"
"${cobc[@]}" -std=ibm -m -o "$dest/CSUTLDTC.so" "$upstream/app/cbl/CSUTLDTC.cbl"
"${cobc[@]}" -std=ibm -free -m -o "$dest/CEEDAYS.so" oracle/CEEDAYS.cob
for program in COTRN00C COTRN01C; do
    source="$dest/patched/$program.cbl"
    patch --batch --forward --silent --output "$source" "$upstream/app/cbl/$program.cbl" "oracle/patches/$program-query-entry.patch"
    "${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/$program-fallback" "$source"
done
normalized="$dest/patched/COACTVWC-normalized.cbl"
source="$dest/patched/COACTVWC.cbl"
sed 's/[[:space:]]\+$//' "$upstream/app/cbl/COACTVWC.cbl" > "$normalized"
patch --batch --forward --silent --output "$source" "$normalized" oracle/patches/COACTVWC-account-query.patch
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/COACTVWC-fallback" "$source"
source="$dest/patched/COACTUPC.cbl"
python3 tools/prepare_account_update_oracle.py "$upstream/app/cbl/COACTUPC.cbl" "$source"
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/COACTUPC-fallback" "$source"
for program in COCRDLIC COCRDSLC COCRDUPC; do
    source="$dest/patched/$program.cbl"
    case "$program" in
        COCRDLIC) boundary=prepare_card_list_oracle.py ;;
        COCRDSLC) boundary=prepare_card_view_oracle.py ;;
        COCRDUPC) boundary=prepare_card_update_oracle.py ;;
    esac
    python3 "tools/$boundary" "$upstream/app/cbl/$program.cbl" "$source"
    "${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -x -o "$dest/$program-fallback" "$source"
done
source="$dest/patched/CORPT00C.cbl"
python3 tools/prepare_report_submission_oracle.py "$upstream/app/cbl/CORPT00C.cbl" "$source"
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/CORPT00C-fallback" "$source"
source="$dest/patched/COACCT01.cbl"
python3 tools/prepare_account_inquiry_oracle.py "$upstream/app/app-vsam-mq/cbl/COACCT01.cbl" "$source"
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -x -o "$dest/COACCT01-fallback" "$source"
source="$dest/patched/CODATE01.cbl"
python3 tools/prepare_system_date_oracle.py "$upstream/app/app-vsam-mq/cbl/CODATE01.cbl" "$source"
"${cobc[@]}" -std=ibm -x -o "$dest/CODATE01-fallback" "$source"
"${cobc[@]}" -std=ibm -free -x -o "$dest/CSUTLDTC-driver" oracle/CSUTLDTC-driver.cob
"${cobc[@]}" -std=ibm -free -m -o "$dest/MVSWAIT.so" oracle/MVSWAIT.cob
"${cobc[@]}" -std=ibm -x -o "$dest/COBSWAIT" "$upstream/app/cbl/COBSWAIT.cbl"
source="$dest/patched/COSGN00C.cbl"
python3 tools/prepare_sign_on_oracle.py "$upstream/app/cbl/COSGN00C.cbl" "$source"
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -x -o "$dest/COSGN00C-fallback" "$source"
source="$dest/patched/COUSR00C.cbl"
python3 tools/prepare_user_browse_oracle.py "$upstream/app/cbl/COUSR00C.cbl" "$source"
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/COUSR00C-fallback" "$source"
source="$dest/patched/COUSR01C.cbl"
python3 tools/prepare_user_add_oracle.py "$upstream/app/cbl/COUSR01C.cbl" "$source"
"${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/COUSR01C-fallback" "$source"
python3 tools/indexed.py "$dest"
for source in "$dest"/indexed-*.cob; do
    "${cobc[@]}" -std=ibm -free -x -o "${source%.cob}" "$source"
done
for program in COUSR02C COUSR03C; do
    source="$dest/patched/$program.cbl"
    python3 tools/prepare_user_maintenance_oracle.py "$upstream/app/cbl/$program.cbl" "$source"
    "${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/$program-fallback" "$source"
done
for program in COMEN01C COADM01C; do
    source="$dest/patched/$program.cbl"
    python3 tools/prepare_menu_oracle.py "$upstream/app/cbl/$program.cbl" "$source"
    "${cobc[@]}" -std=ibm -I "$upstream/app/cpy" -I "$upstream/app/cpy-bms" -x -o "$dest/$program-fallback" "$source"
done
ims="$upstream/app/app-authorization-ims-db2-mq"
"${cobc[@]}" -std=ibm -m -o "$dest/CBLTDLI.so" oracle/CBLTDLI.c
"${cobc[@]}" -std=ibm -free -x -o "$dest/IMSBATCH" oracle/IMSBATCH.cob
for program in PAUDBUNL DBUNLDGS PAUDBLOD; do
    "${cobc[@]}" -std=ibm -I "$ims/cpy" -m -o "$dest/$program.so" "$ims/cbl/$program.CBL"
done
python3 tools/prepare_ims_purge.py "$ims/cbl/CBPAUP0C.cbl" "$dest/patched/CBPAUP0C.cbl"
"${cobc[@]}" -std=ibm -I "$ims/cpy" -m -o "$dest/CBPAUP0C.so" "$dest/patched/CBPAUP0C.cbl"
