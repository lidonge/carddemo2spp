# Difftest triage

| Case | Leadkit proposal | Reviewed classification and correction |
| --- | --- | --- |
| CBTRN02C `duplicate_after_writes` | S++ bug fixed | Harness limit. Exit 99, status 22, two account/category changes, and one transaction agreed. The oracle adapter omitted the word `TO` in its diagnostic matcher, yielding a missing semantic cause. Corrected the matcher after checking the actual GnuCOBOL job log. |
| CBACT04C `group_transition_only` | Fixture setup failed before a comparison | Harness limit. The test loader opened an indexed file for sequential WRITE. GnuCOBOL returned status 21 when its input arrived out of key order. The loader now uses dynamic access with explicit READ NEXT for ordered dumps. The production COBOL is unchanged. |

## CBACT02C

`leadkit triage CBACT02C` classified `missing_input` as a harness limit and proposed a host binding fix. Lead kept the classification and corrected the cause from the byte diff. GnuCOBOL's CEE3ABD binary DISPLAY emits ten digits after the sign. The APP template omitted one leading zero. After correcting its width, all 67 cases match.

## CBTRN01C

Leadkit marked the five later DD open failures as harness limits. The byte evidence identifies a common cause for all five cases. GnuCOBOL emits implicit CLOSE warnings for previously opened DDs after the CEE3ABD shim runs. The raw oracle log records those warnings and the application transcript comparison filters that diagnostic prefix. The application error text, status, and abend code agree in all six DD open cases.

## CBSTM03A

With a local descriptor, Leadkit classified `long_name` as a harness limit and proposed rollback emulation. The record diff shows a two-byte truncation difference in one text line, so the reviewed classification is an APP rendering defect. The legacy text name is limited to 75 bytes and the HTML name to 50. The APP now applies each field width and preserves the HTML two-space delimiter. The earlier empty-file oracle crash came from the CEE3ABD shim reading an absent argument. After fixing both, all 80 cases match.

## COTRN00C

The first run matched the returned rows and messages, with 12 COMMAREA differences. `leadkit triage COTRN00C` required a missing program descriptor and made no proposals. Review classified all 12 as **S++ bug fixed**. The COBOL response send does not return from the business paragraph. A nonnumeric search consequently resets the page counter and still attempts STARTBR. When STARTBR returns NOTFND during a forward browse with no prior input error, the program clears its next-page flag. The final matrix included invalid IDs with missing and empty indexes and matched in all 91 cases.

## COCRDLIC

The 92-case first run had 11 differing cases. `leadkit triage COCRDLIC` reported a missing descriptor and produced no proposals. Review classified nine response differences as **APP rendering defects fixed**. The original moves each numeric CICS result to an alphanumeric field with nine digits and a trailing space. Three cases had **S++ cursor defects fixed**, including one case that also had the response difference. Subtracting one from zero into the unsigned COBOL field leaves one. The corrected run also adds a raw low-values filter case and matches all 93 cases.

## COCRDUPC card update

`leadkit triage COCRDUPC --report …` reported that the COCRDUPC program descriptor was missing. All 18 initial differences were candidate-side write failures on otherwise successful confirms. The generated service returned `PERSISTENCE_READ_REVISION_REQUIRED` for the freshly constructed replacement passed to `persist(update)`. A guarded upsert then uncovered stale snapshot metadata across fixture resets (`PERSISTENCE_VERSION_CONFLICT`), and a later `persist(update)` attempt on the locked participant raised `PERSISTENCE_QUERY_IDENTITY_CHANGED` with a null prior key in the first-write snapshot. The fixture now resets snapshot metadata along with its rows. The checked-in APP uses a guarded upsert with the same key as the locked row, after applying the validated proposal through a patch Role inside the transaction. The intentional H2 constraint failure remains a separate test.

## COUSR00C

The first complete run had one response difference. `leadkit triage COUSR00C` reported a missing native descriptor. Direct review traced the difference to the next-page branch, which attempts the skip-anchor read after STARTBR reports NOTFND. In the fallback, reading without an active browse produces the lookup-failure diagnostic and takes precedence over the earlier response. The S++ decision now matches that precedence. The named case `next_anchor_after_file` covers the same branch. [Oracle boundary](../tools/prepare_user_browse_oracle.py)

## Round 10 Db2 program-level difftest

`leadkit triage` returned an empty case list for the multi-call report envelope. The individual call differences were reviewed against the pinned paragraphs and stored values.

| Program | Initial mismatches | Verified resolution |
| --- | --- | --- |
| COTRTLIC | Page-one and final-page notices, changed-filter confirmation, zero-row writes | Preserve the COBOL message branch order. Map OCESQL SQLCODE 0 and zero affected rows to Db2 +100. |
| COTRTUPC | Trailing blanks lost in the candidate's pending draft, unchanged edits kept the draft | Preserve the fixed-width draft across calls. Clear the draft when an unchanged edit returns the original details. |
| COPAUS2C | 0 first-run diffs | Compare all LINK bytes, row values, duplicate patch and failure responses. |
