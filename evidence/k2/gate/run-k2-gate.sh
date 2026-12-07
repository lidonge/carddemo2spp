#!/usr/bin/env bash
# Re-draft the nine authorization calculates with K2 and gate every candidate on the full difftest grid (leadkit --difftest).
set -u
export JAVA_HOME=/home/lidong/sppj/jdk/current
export BASIC_CLI_JAR=/home/lidong/sppj/basic-main-genapp-spptest/sdk-tools/basic-cli/target/spp-basic-cli-1.0-SNAPSHOT.jar
export CARDEMO_SDK_M2=/home/lidong/sppj/m2/leadkit
repo=/home/lidong/sppj/carddemo2spp-authonline
out=/home/lidong/sppj/qwen-dev/authonline/gate
mkdir -p "$out"
cd /home/lidong/sppj/leadkit-k2/xbod2spp/tools/leadkit
for entry in decideAuthorization:COPAUA0C:a0c updateAuthorizationSummary:COPAUA0C:a0c deriveAuthorizationKey:COPAUA0C:a0c \
             validateAccountEntry:COPAUS0C:s0c resolveSelection:COPAUS0C:s0c planPageMove:COPAUS0C:s0c \
             decideFraudAction:COPAUS1C:s1c resolveFraudOutcome:COPAUS1C:s1c lookupDeclineReason:COPAUS1C:s1c; do
  IFS=: read -r unit program skel <<<"$entry"
  ./leadkit draft --from-spec "$repo/specs/cards/$unit.json" --skeleton "/home/lidong/sppj/qwen-dev/authonline/$skel-skeleton.spp" \
      --model qwen3-coder-spp-k2:latest -n 3 --cap 3 \
      --difftest "/home/lidong/sppj/heavy.sh -- $repo/tools/leadkit-gate.sh $program $unit {candidate}" \
      --out "$out/$unit.draft.spp" --report "$out/$unit.report.json" > "$out/$unit.log" 2>&1
  echo "$unit exit=$?" >> "$out/summary.txt"
done
echo done >> "$out/summary.txt"
