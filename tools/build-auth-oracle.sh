#!/usr/bin/env bash
# Build the Java oracle for a CardDemo authorization program: DL/I precompile, cb2j conversion,
# scratch source patches for known cb2j gaps, then javac with the in-repo DL/I, MQ and CICS runtime.
# Usage: tools/build-auth-oracle.sh COPAUA0C|COPAUS0C|COPAUS1C
# Environment: CB2J_JAR (default .pilot-scratch/cb2j.jar), UPSTREAM (pinned AWS CardDemo checkout),
#              H2_JAR, JAVA_HOME. Output: .pilot-scratch/auth/PROGRAM/{classes,classpath}
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
program=${1:?usage: build-auth-oracle.sh PROGRAM}
export JAVA_HOME="${JAVA_HOME:-${SPPJ:-$HOME/sppj}/jdk/current}"
scratch="$PWD/.pilot-scratch"
upstream="${UPSTREAM:-$scratch/upstream}"
[[ -d "$upstream" ]] || upstream="$HOME/sppj/carddemo2spp/.pilot-scratch/upstream"
[[ $(git -C "$upstream" rev-parse HEAD) == 59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e ]]
jar="${CB2J_JAR:-$scratch/cb2j.jar}"
h2="${H2_JAR:-$HOME/sppj/m2/leadkit/com/h2database/h2/2.2.224/h2-2.2.224.jar}"
auth="$upstream/app/app-authorization-ims-db2-mq"
work="$scratch/auth/$program"
rm -rf -- "$work"
mkdir -p "$work/src" "$work/classes"
for d in "$upstream/app/cpy" "$auth/cpy" "$auth/cpy-bms" oracle/mq oracle/cics; do
    cp "$d"/* "$work/src/"
done
python3 tools/dli_precompile.py "$auth/cbl/$program.cbl" "$work/src/$program.cbl"
cat > "$work/cb2j.conf" <<EOF
application {
    name = "cobol2java"
    version = "1.0"
    dirs { sourcePath = "$work/src"
        targetPath = "$work/gen"
        copyDir ="*" }
    outputProcessDocs=false
    copySourceFilesToTarget=false
    rootPackageName = "free.carddemo"
    format = "FIXED"
    encoding = "UTF-8"
    copybookManage=true
    suffixes = ".cbl;.CBL"
    compileFiles = "$program.cbl"
    cics.vsam { generateArtifacts = true
        packageName = "com.servpp.cbodjava" }
    typeReplacements {}
    formatter { googleJavaFormat = false }
}
EOF
"$JAVA_HOME/bin/java" -Xmx6g -jar "$jar" -c "$work/cb2j.conf" -r "$work" > "$work/convert.log" 2>&1 || { tail -20 "$work/convert.log"; exit 1; }
# the generated external stubs are replaced by the in-repo runtime (same package and class names)
rm -f "$work"/gen/free/carddemo/external/*.java
cp -r "$work/gen" "$work/gen.orig"
python3 tools/patch_auth_oracle.py "$program" "$work/gen"
mkdir -p evidence/auth-oracle-patches
(cd "$work" && diff -ru gen.orig gen) > "evidence/auth-oracle-patches/$program.diff" || true
main=AuthRequestOracle
[[ $program == COPAUS0C ]] && main=ScreenOracle
[[ $program == COPAUS1C ]] && main=ScreenOracle
# each program compiles only its own oracle driver; the runtime classes are shared
find "$work/gen" oracle/java -name '*.java' | grep -v -E "/Auth(Request|Screen)Oracle.java" > "$work/files"
[[ ! -f oracle/java/free/carddemo/oracle/$main.java ]] || echo "oracle/java/free/carddemo/oracle/$main.java" >> "$work/files"
"$JAVA_HOME/bin/javac" -nowarn -cp "$jar:$h2" -d "$work/classes" @"$work/files"
printf '%s\n' "$work/classes:$jar:$h2" > "$work/classpath"
echo "built $program oracle: $work/classes"
