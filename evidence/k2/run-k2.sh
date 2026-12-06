set -u
cd ~/sppj/leadkit-k2/xbod2spp/tools/leadkit
for pair in validateAccountEntry:s0c resolveSelection:s0c planPageMove:s0c decideFraudAction:s1c resolveFraudOutcome:s1c lookupDeclineReason:s1c; do
  c=${pair%%:*}; k=${pair##*:}
  ./leadkit draft --from-spec /home/lidong/sppj/qwen-dev/authonline/cards/$c.json --skeleton /home/lidong/sppj/qwen-dev/authonline/$k-skeleton.spp --model qwen3-coder-spp-k2:latest --out /home/lidong/sppj/qwen-dev/authonline/$c.draft.spp --report /home/lidong/sppj/qwen-dev/authonline/$c.report.json 2>&1 | tail -1
done
