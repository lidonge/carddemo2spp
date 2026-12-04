#!/usr/bin/env bash
# Reproduce the cb2j (cobol2java) oracle attempt for the CardDemo online trial.
# Uses a private COPY of the converter (never /home/lidong/cb2j_cics/cobol2java).
# Usage: tools/cics-oracle-convert.sh PROGRAM   (COCRDUPC or COACTUPC)
# Run through ~/sppj/heavy.sh. Output: .pilot-scratch/cics/{out,PROGRAM.convert.log,PROGRAM.javac.log}
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
program=${1:?usage: cics-oracle-convert.sh PROGRAM}
scratch="$PWD/.pilot-scratch"
conv="$scratch/cb2j"
commit=827d71fe1
jar_src=$HOME/sppj/c2jfix/cobol2java-a041-pkg/convertor/target/convertor-1.0-SNAPSHOT.jar
export JAVA_HOME=$HOME/sppj/jdk/current PATH=$HOME/sppj/jdk/current/bin:$PATH
[[ -d "$scratch/upstream" ]] || bash tools/setup-oracle.sh
if [[ ! -d "$conv" ]]; then
    git clone -q ~/sppj/c2jfix/cobol2java-a041-pkg "$conv"
    git -C "$conv" checkout -q "$commit"
    mkdir -p "$conv/convertor/target"
    cp "$jar_src" "$conv/convertor/target/"
fi
work="$scratch/cics"
rm -rf "$work/src" "$work/out" "$work/classes"
mkdir -p "$work"
python3 tools/cics_oracle_prep.py "$scratch/upstream" "$work/src" "$program"
cat >"$work/$program.conf" <<EOF
application {
    name = "cobol2java"
    version = "1.0"
    dirs { sourcePath = "$work/src", targetPath = "$work/out/src/main/java", copyDir = "cpy" }
    outputProcessDocs = true
    copySourceFilesToTarget = true
    rootPackageName = "carddemo"
    format = "FIXED"
    encoding = "UTF-8"
    copybookManage = true
    copybook { inline = [], staticClass = [] }
    suffixes = ".cbl;.cpy"
    compileFiles = "cbl/$program.cbl"
    compileSubCbl = false
    parallel { cbl = false, copybook = true, subCbl = false }
    cics.vsam { generateArtifacts = true, packageName = "carddemo.vsam" }
    sql.mybatis { process = true, generateArtifacts = true, packageName = "carddemo.vsam" }
    formatter { googleJavaFormat = false }
    typeReplacements {}
}
EOF
status=0
java -Xmx8g -jar "$conv/convertor/target/convertor-1.0-SNAPSHOT.jar" -c "$work/$program.conf" -r "$conv" \
    >"$work/$program.convert.log" 2>&1 || status=$?
echo "convert exit $status"
grep -v '^\s*at ' "$work/$program.convert.log" | grep -i 'exception\|error' | sort | uniq -c | head -8 || true
if [[ $status == 0 ]]; then
    mkdir -p "$work/classes"
    find "$work/out/src/main/java" -name '*.java' >"$work/sources"
    javac --release 25 -encoding UTF-8 -nowarn -Xmaxerrs 500 -cp "$conv/convertor/target/convertor-1.0-SNAPSHOT.jar" \
        -d "$work/classes" @"$work/sources" >"$work/$program.javac.log" 2>&1 || true
    echo "javac errors: $(grep -c 'error:' "$work/$program.javac.log" || true)"
fi
