set -u
cd $LEADKIT_DIR
for pair in validateAccountEntry:s0c resolveSelection:s0c planPageMove:s0c decideFraudAction:s1c resolveFraudOutcome:s1c lookupDeclineReason:s1c; do
  c=${pair%%:*}; k=${pair##*:}
  ./leadkit draft --from-spec $K2_WORK/cards/$c.json --skeleton $K2_WORK/$k-skeleton.spp --model qwen3-coder-spp-k2:latest --out $K2_WORK/$c.draft.spp --report $K2_WORK/$c.report.json 2>&1 | tail -1
done
