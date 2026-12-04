# CardDemo CICS oracle bring-up

cb2j revision `fa554aa977bd1ce9d2ca8d915639d6c64118790f`. An NVMe snapshot was made from the production Java, grammar and resource trees plus their Maven POMs. The converter tree was read via `git archive`. CardDemo inputs were the two pinned AWS sources and their public copybooks, with fixture definitions for the missing AID and color constants. The offline Maven reactor compiled through `convertor` with `-Dmaven.test.skip=true -pl convertor -am compile`. The batch entry was `free.cobol2java.BatchConvertor`, using the reactor classpath, fixed format, ASCII, one program per output directory, and `application.cics.vsam.generateArtifacts=true`.

| Program | cb2j result | Oracle used in the migration |
| --- | --- | --- |
| COBIL00C | Native DATA resolution failed for output area `COBIL0AO`. A scratch variant expanded the identical symbolic COPY and bypassed SEND/RECEIVE MAP. With those adjustments, conversion reached CICS parsing and rejected `DATESEP` in `EXEC CICS FORMATTIME`. | GnuCOBOL 3.1.2 with an indexed-file adapter for this program. |
| COTRN02C | Native DATA resolution failed for `COTRN2AO`. Expanding the symbolic COPY, bypassing two terminal commands, and omitting the commented-out LENGTH clause let cb2j emit Java. The emitted main failed `javac` with four missing numeric intrinsic calls and two invalid `Cvact03y.copy(Object)` calls. Recursive conversion also reported `Missing DATA source declaration` for CSUTLDTC. | GnuCOBOL 3.1.2 with the transaction-index fallback and a CEEDAYS boundary. |

The COTRN02C Java errors were `Function.numval(String)` at lines 767 and 798, `Function.numvalC(String)` at lines 1129 and 1247, and `Cvact03y.copy(Object)` at lines 1569 and 1633. The emitted external stub for `CSUTLDTC` is unfinished as an oracle date-validation dependency. None of these attempts exercised DB read/write outcomes.

## COBIL00C fallback

`tools/setup-oracle.sh` applies [the fallback patch](../oracle/patches/COBIL00C-billing-entry.patch) to a scratch copy of the AWS source. The driver enters the original business paragraph and uses indexed reads for the account and XREF account alternate key, reverse transaction browsing, transaction writes and account rewrites. It uses the same frozen clock as the batch oracle. The tests compare complete account and transaction rows, the message and balance response fields, and the user/customer/account/card COMMAREA projection.

The fallback models a unique XREF account alternate key and a single action per invocation. It covers an empty transaction index, successful writes, duplicate IDs, missing lookup rows, shortened and nonnumeric IDs, and whole-record effects. z/OS browse status for an empty index, nonunique alternate keys, physical I/O failures, and terminal navigation are outside the tested scope.

The legacy branch rewrites the account even after a duplicate write. A missing XREF still allows the write with a blank card number. The amount is truncated to the transaction field's 11 cents digits before the account deduction. The S++ scenario models the deduction as a quantum transfer and the APP adapter preserves the order of row effects. [Bill-payment cases](COBIL00C-difftest.json)

## COTRN02C fallback

The [oracle patch](../oracle/patches/COTRN02C-transaction-entry.patch) enters the public `PROCESS-ENTER-KEY` and `COPY-LAST-TRAN-DATA` paragraphs. It replaces CICS return with an immediate business response projection and VSAM access with GnuCOBOL indexed reads, reverse browse and writes. The original validations, numeric moves, response messages and COMMAREA fields execute in COBOL. The patch is applied to a scratch copy.

The original `CSUTLDTC` subprogram calls the local [CEEDAYS compatibility module](../oracle/CEEDAYS.cob). It supplies the observed feedback contract for the fixed `YYYY-MM-DD` mask, including the accepted 2513 out-of-range status for otherwise valid pre-Lilian dates. Error precedence for dates combining invalid components and an out-of-range year follows the shim's calendar-first choice. This combination and IBM LE's full mask and feedback behavior remain unverified. Empty reverse browse is modeled as ENDFILE. The XREF alternate key is unique in these fixtures. Native z/OS I/O and duplicate alternate-key selection remain outside the matrix. [IBM CEEDAYS reference](https://www.ibm.com/docs/en/zos/2.5.0?topic=services-ceedaysconvert-date-lilian-format)

The [112 cases](COTRN02C-difftest.json) compare every byte of the sorted 350-byte transaction rows, thirteen draft fields plus confirmation, response message and assigned ID, and user/customer/account/card/selected-transaction COMMAREA fields. The journal is the only writable dataset. The original uses the global highest transaction ID for copy and sequencing, lets the sixteen-digit ID wrap through zero, retains a duplicate write's draft, and carries the previous record's filler into a new row.
