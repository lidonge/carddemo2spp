# Toolchain and review record

| Step | Evidence |
| --- | --- |
| Upstream | aws-samples/aws-mainframe-modernization-carddemo at `59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e` |
| Oracle | Ubuntu 22.04 `gnucobol3=3.1.2-5`, compiler `3.1.2.0`, IBM dialect, Berkeley DB indexed handler, native ASCII DISPLAY sign |
| Structure | `cobol-ast` with ProLeap 4.0.0 and six public copybooks; `leadkit trace-skeleton` and `leadkit spec` at `c23dd1210d3ae225d9749b8aaaee8a6fc7b4e36d` |
| Drafts | `leadkit draft --from-spec` used the system GPU Ollama `qwen3-coder-spp-c:latest` with model ID `27680c3ecdd9`, temperature 0, one response per card. Draft prompts contained neutral rule cards and S++ skeletons. |
| S++ SDK | Basic CLI `1.0-SNAPSHOT`; jar SHA-256 `e1179cdca5393057b1b69bab205268fb281e738a3cc3c51e3a6e675cbb0a3cdc`; JDK at `/home/lidong/sppj/jdk/current`; H2 2.2.224 |
| APP | Ran `leadkit app carddemo/posting` and `leadkit app carddemo/interest`. Each draft produced zero Qwen review holes for these file-adapter flows. Both deployment drafts needed an explicit local transaction resource. Added it to the shared CardDemo APP and verified with Basic CLI generation and JVM execution. |
| Native suite | `leadkit tests CBTRN02C` requires an oracle fact/observation projection. `leadkit tests CBACT04C` also needs a choice between the calculate and close scenarios. The tool reported no native binding for either and generated no `.spptest`. The job-level harness supplies reproducible hand-authored and generated fixtures. |
| Difftest | `leadkit dt` uses a local driver hook into `tools/difftest.py`. The hook replaces the converter fixture runner with compiled GnuCOBOL and returns the same Leadkit case-report shape. |
| Harvest | The pilot is on local `feat/pilot`. Master-landed APP/FAKE harvesting is outside this branch. |

## Qwen review

| Program | Accepted from draft | Lead corrections |
| --- | --- | --- |
| CBTRN02C | Card lookup before account lookup, expiration before final limit decision, signed debit routing | Valid participant names, reset rejected deltas, temporary exposure receiving width, exact destination overflow for all four amounts, explicit quantum transfers and job wiring |
| CBACT04C | Account/xref guard order, specific-before-default lookup | Preserve prior group total when skipped or missing data, choose Emit by resolved nonzero rate, calculate truncated monthly interest and add it to the prior total, account closure quantum transfers and EOF compatibility |

Lead accepted neither complete Qwen draft verbatim. Both final implementations were reviewed as corrected translations.

Round 5 card-list and card-detail verification used the installed Basic CLI `1.0-SNAPSHOT` with jar SHA-256 `55e35ea4555bca6778ee60085c19d73f6150982b0d686b63b83e00b6be3d508d`, JDK 25 and H2 2.2.224. The drafts used production tag `qwen3-coder-spp-c:latest`, model ID `27680c3ecdd9`. [Oracle and APP review details](cics-oracle.md)

Round 10 Db2 verification used the APP range-query-capable Basic CLI `1.0-SNAPSHOT`
with SHA-256 `e9437bc48cf3a0db34b63949cc79fd990bfd8dec99011159c9e1b8e2726833af`,
JDK 25 and H2 2.2.224. The independent original programs ran on GnuCOBOL 3.1.2,
OCESQL 1.4.0 and PostgreSQL 14.24. The three production Qwen drafts were
`lead-corrected`. [Program-level oracle details](cics-oracle.md#round-10-db2-converter-attempts)
