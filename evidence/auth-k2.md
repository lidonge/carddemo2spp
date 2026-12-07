# Authorization programs: K2 drafting record

K2 (`qwen3-coder-spp-k2:latest`) drafted each S++ calculate through `leadkit draft --from-spec` (spplang master leadkit, symbol
and Basic compile gates, `--report`); the lead then fixed what the gates could not see. The rule cards are in
`specs/cards/`, the skeletons, the accepted or rejected drafts and the per-sample reports in `evidence/k2/`. Every outcome is also
logged with `leadkit outcome` (usage log `~/sppj/harness/qwen-usage.jsonl`).

| Program | Calculate | Outcome | Lead correction |
| --- | --- | --- | --- |
| COPAUA0C | decideAuthorization | replaced | the draft never declined on the account basis (credit limit, balance) |
| COPAUA0C | updateAuthorizationSummary | escalated | 4 samples rejected by the symbol gate; written by the lead |
| COPAUA0C | deriveAuthorizationKey | edited, 4 lines | named constants instead of literals |
| COPAUS0C | validateAccountEntry | as-is | none |
| COPAUS0C | resolveSelection | replaced | the draft only looked at row 1; the card was then amended so that `row` is the picked row even when its key is empty |
| COPAUS0C | planPageMove | edited, 8 lines | page number left unassigned on two branches |
| COPAUS1C | decideFraudAction | as-is | none |
| COPAUS1C | resolveFraudOutcome | as-is | none |
| COPAUS1C | lookupDeclineReason | edited, 6 lines | two descriptions did not match the original table |

Totals: 9 calculates, 3 as-is, 3 edited (18 lines), 2 replaced, 1 escalated. 6 of 9 passed the symbol and compile gates at the first
sample, 2 (decideAuthorization, resolveSelection) after one repair round, 1 (updateAuthorizationSummary) never. The scenarios (`authorizeCard`, `validateSummaryAccount`, `selectSummaryRow`, `moveSummaryPage`,
`chooseFraudAction`, `settleFraudAction`, `explainDeclineReason`) are one-line call lists and were written by the lead.
The drafts above were gated by symbol and compile only; the difftest gate (`--difftest`) is described in the section below.

## Difftest-gated re-run (`leadkit draft --difftest`)

After the lead asked for the difftest gate, all nine calculates were drafted again (`n=3`, `cap=3`, same K2 model) with
`--difftest "heavy.sh -- tools/leadkit-gate.sh PROGRAM UNIT {candidate}"`. The gate puts the candidate into a private copy of the
project, rebuilds the S++ and runs the full grid of the program (93, 102 or 86 cases, about 30 seconds); a candidate is accepted
only with 0 differences. The negative control (the original decideAuthorization draft) is rejected with differences on the whole grid.
Scripts and outputs: `tools/leadkit-gate.sh`, `evidence/k2/gate/` (run script, per-unit reports, candidates, `results.txt`).

| Calculate | Samples accepted by the difftest gate | Repair rounds |
| --- | --- | --- |
| decideAuthorization | 1 of 3 (2 rejected by difftest) | 6 |
| updateAuthorizationSummary | none | none accepted (compile and symbol gates) |
| deriveAuthorizationKey | 3 of 3 | 0 |
| validateAccountEntry | 3 of 3 | 0 |
| resolveSelection | 2 of 3 (1 rejected by difftest) | 2 |
| planPageMove | none (difftest rejected every compile-clean candidate) | - |
| decideFraudAction | 3 of 3 | 0 |
| resolveFraudOutcome | 3 of 3 | 1 |
| lookupDeclineReason | 1 of 3 (1 difftest, 1 symbol rejection) | 3 |

7 of 9 calculates obtained at least one candidate with 0 differences on the full grid (three of them, validateAccountEntry,
deriveAuthorizationKey and decideFraudAction, with all samples), two obtained none.

### Final per-unit outcome (lead decision 12-06)

Rule: adopt a 0-difference candidate only if it is no longer and no less readable than the lead version; otherwise keep the lead
version. Result: no candidate is adopted into `spp/`, the committed S++ is the lead version in every case. `leadkit outcome` rows
for the gated re-run are recorded (note "difftest-gated rerun 12-06 (n=3, full grid)").

| Calculate | Gated candidate | Decision | Recorded outcome |
| --- | --- | --- | --- |
| validateAccountEntry | identical to the repo version | nothing to adopt | as-is |
| decideFraudAction | identical to the repo version | nothing to adopt | as-is |
| resolveFraudOutcome | identical to the repo version | nothing to adopt | as-is |
| deriveAuthorizationKey | passes, but uses literals where the repo version names them | keep lead, 3 lines edited | edited |
| decideAuthorization | passes, 23 lines with literal reason codes; the repo version keeps named constants | keep lead | replaced |
| resolveSelection | passes, carries unused constants and a long OR chain | keep lead | replaced |
| lookupDeclineReason | passes, 35 lines against 27 | keep lead | replaced |
| planPageMove | none passed the difftest gate | lead version | escalated |
| updateAuthorizationSummary | none passed the compile and symbol gates | lead version | escalated |

Takeover statistics: 3 as-is, 1 edited, 3 replaced, 2 escalated of 9 (the gate recovered candidates for 7 units, none of which
beats the lead version on readability or length; the gate removes the correctness doubt, not the style gap).

Open items kept (see also the end of `auth-oracle.md`): D11 (key bytes >= 0x80 or control bytes), LINK failure path, REPL on a
summary hold, NUMVAL strictness, CURDATE masking.
