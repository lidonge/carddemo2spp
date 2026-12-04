# cb2j oracle for CardDemo online · COACTUPC and COCRDUPC

Status: **stopped at step 1**. The cb2j-converted programs cannot be executed against DB tables without a large hand-written stub. Following the trial brief, SPEC cards, S++, difftests and training pairs were not produced.

## Setup

| Item | Value |
| --- | --- |
| Upstream | CardDemo `59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e`, Apache-2.0 |
| Converter | Private clone of `~/sppj/c2jfix/cobol2java-a041-pkg` at `827d71fe1`, the packaged XBOD-regression build. Jar SHA-256 `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`. `/home/lidong/cb2j_cics/cobol2java` was not touched. |
| Cross-check | Same sources through the newer `cobol2java-compile-dev` jar (`ed5f1b190`, 11-30). Results matched: COACTUPC failed and COCRDUPC had the same entry, EIB and repository defects. |
| Driving | `java -jar convertor-1.0-SNAPSHOT.jar -c CONF -r CONVERTER`. Same invocation as `xbod2spp/tools/difftest/run-difftest.sh`. Config uses `cics.vsam.generateArtifacts` (Row/Mapper/Repository) as in the converter's `cics_vsam.conf`. |
| Reproduce | `~/sppj/heavy.sh -- tools/cics-oracle-convert.sh COCRDUPC` (or `COACTUPC`). Sources are prepared by `tools/cics_oracle_prep.py`. |
| CICS copybooks | `DFHAID` / `DFHBMSCA` are IBM-supplied and not in CardDemo. Minimal own stand-ins are in `oracle/cics/`. No XBOD copies were used. |

## Source preparation needed just to get past conversion (oracle copy only)

| # | Symptom in cb2j | Workaround |
| --- | --- | --- |
| F1 | `Unable to independently compile DATA copybook CSUTLDWY.cpy` (a level-10 fragment). `copybook.inline` then fails with `DATA model is not published after writing`. Also `Group byte parameter type differs from DATA root: CARDDEMO-COMMAREA` (`MOVE CARDDEMO-COMMAREA TO WS-COMMAREA`), and `COPY SEND requires published UTF-8 storage: CSMSG02Y.cpy#ABEND-DATA` | Expand every plain COPY in place |
| F2 | `No unique CICS local DATA identity: CCRDUPAO`. Pointing the send at `CCRDUPAI` instead gives the same error. Map groups where one REDEFINES the other have no identity. | Screen `SEND MAP` → `CONTINUE` (screens are out of scope) |
| F3 | `Unsupported CICS operand ... LENGTH OF ABEND-DATA` (operand grammar) | `LENGTH(134)` |

## COACTUPC (4236 lines): no Java produced

Even after F1–F3, conversion aborts with `access_recordDirectMember: Missing DATA source declaration`. The message gives no source line, and no workaround was found. The log also reports:

- `CALL transaction participation unresolved at COACTUPC:8601`. `CSUTLDTC` calls the LE service `CEEDAYS`, which would need its own shim.
- `Program transaction entry cannot be split ... 0000-MAIN` and `... 9600-WRITE-PROCESSING`.

## COCRDUPC (1560 lines): Java produced, but it cannot be run as an oracle

The conversion finished with exit 0 and 28 × `Error Unresolved name eibaid`. The defects in the generated `Cocrdupc.java` are:

| # | Defect | Effect on the business path |
| --- | --- | --- |
| G1 | The service entry `procedure(...)` calls `handler.m_1100ReceiveMap()` instead of `m_0000Main()` | Running the service only copies map fields. No validation, read or update runs. |
| G2 | `cics_eibCalen()` returns `Util.lengthOf(ccrdupai)` (the map), not the COMMAREA length | `IF EIBCALEN = 0` (first entry) is never true |
| G3 | `EIBAID` is rendered as `null` in all 28 AID tests | No PF key is ever recognised. PF5 (confirm save) and PF12 (cancel) are unreachable. |
| G4 | 88-level `VALUE LOW-VALUES` is emitted as Java `LOW-VALUES` (5 enums) | Compile errors |
| G5 | Response class declares `public Integer wsMiscStorage.wsCicsProcessngVars.wsRespCd;` | Parse errors |
| G6 | `Ccrdupai` (the expanded map group) has no class | Compile errors in `procedure` |
| G7 | `FUNCTION UPPER-CASE(group)` is passed a group object (`CcupNewCarddata` / `CcupOldCarddata` to String) | The "no change" check does not compile |
| G8 | `Inspector.converting(String,String,String)` is missing from the runtime jar (4 sites) | The name check and the upper-casing before write and in 9300 change detection do not compile |
| G9 | VSAM artifacts: the table is named `wsLiterals.litCardfilename` (a Java expression, not `CARDDAT`). Columns come from the REWRITE record only. Repository `toRow`/`toRecord` bodies are empty. | READ returns a blank record and REWRITE stores only the key. The converter's own sample `CUSTCRUDP` also gets empty `toRow`/`toRecord`. The field loops in `vsam/repository.mustache` render nothing, even though the Mapper from the same model has all columns. |
| G10 | Repository lookup is `ServiceManager.getBean(repositoryBeanName(<runtime file name>))` against `@Repository("wsLiteralsLitCardfilenameRepository")` | The bean name never matches. Without a Spring context READ takes `VsamRecordOperations.unavailableRead`. |

Totals: `javac` reports 4 parse errors (G5). With those two lines removed, it reports 19 more errors (G4, G6, G7, G8).

## Why stopped

To get a runnable oracle, all of the following would be needed:

- Patch G1–G8 in the generated Java.
- Write the card, account, customer and xref repositories by hand (G9/G10), plus a Spring/MyBatis context and DDL.
- Shim `CEEDAYS`.
- Get COACTUPC through the converter at all.

The DB effects being compared would then come from our repositories, not from cb2j. That is the "large stub" the brief rules out. The workarounds above are recorded so the converter team can reproduce each item with `tools/cics-oracle-convert.sh`.
