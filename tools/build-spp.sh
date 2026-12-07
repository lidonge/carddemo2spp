#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
base="$PWD/.pilot-scratch"
mkdir -p "$base"
export JAVA_HOME="${JAVA_HOME:-${SPPJ:-$HOME/sppj}/jdk/current}"
cli="${BASIC_CLI_JAR:?Set BASIC_CLI_JAR to a built Basic CLI jar}"
dependencies="${CARDEMO_SDK_M2:?Set CARDEMO_SDK_M2 to the SDK dependency cache}"
jars=(
    com/h2database/h2/2.2.224/h2-2.2.224.jar
    jakarta/annotation/jakarta.annotation-api/2.1.1/jakarta.annotation-api-2.1.1.jar
    jakarta/validation/jakarta.validation-api/3.0.2/jakarta.validation-api-3.0.2.jar
    io/swagger/core/v3/swagger-annotations/2.2.17/swagger-annotations-2.2.17.jar
    org/openapitools/jackson-databind-nullable/0.2.6/jackson-databind-nullable-0.2.6.jar
    org/mybatis/mybatis/3.5.15/mybatis-3.5.15.jar
)
classpath="$cli"
for jar in "${jars[@]}"; do
    [[ -r "$dependencies/$jar" ]] || { echo "Missing dependency $jar" >&2; exit 2; }
    classpath="$classpath:$dependencies/$jar"
done
rm -rf -- "$base/generated"
"$JAVA_HOME/bin/java" -Djava.io.tmpdir="$base" -jar "$cli" generate --source spp \
    --output "$base/generated" --package demo.carddemo --environment testing
gen="$base/generated"
mkdir -p "$gen/classes"
find "$gen/src/main/java/demo/carddemo" -type f -name '*.java' ! -name ApiUtil.java ! -name CarddemoApi.java ! -name CarddemoApiController.java | sort > "$gen/sources"
printf '%s\n' "$PWD/runner/ScenarioRunner.java" "$PWD/runner/TransactionViewFixture.java" \
    "$PWD/runner/AccountUpdateFixture.java" "$PWD/runner/CardMasterFixture.java" "$PWD/runner/UserSecurityFixture.java" \
    "$PWD/runner/TransactionTypeFixture.java" \
    "$PWD/runner/AuthorizationFraudFixture.java" >> "$gen/sources"
"$JAVA_HOME/bin/javac" -cp "$classpath" -d "$gen/classes" @"$gen/sources"
printf '%s\n' "$gen/classes:$gen/src/main/resources:$classpath" > "$gen/classpath"
