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
