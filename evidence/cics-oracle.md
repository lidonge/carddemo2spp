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

## COTRN00C transaction list

The cb2j attempt used NVMe copies of the public source and converter revision `827d71fe125e9b1a389ea355d52dda46f54cb5cc` (packaged jar SHA-256 `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`). Plain COPY handling failed with `Missing or conflicting ordinary COPY initializer` for `WS-CURDATE-DD` under `WS-CURDATE-MM-DD-YY` in `WS-DATE-TIME`. Expanding local copybooks and replacing terminal commands with CONTINUE got to CICS parsing. The converter leaked the commented-out GTEQ line into STARTBR's operands. Removing that comment emitted Java with three unresolved EIBAID diagnostics and two javac errors. `Cotrn00c.java:904` joins a boolean with `dfhaid.dfhpf7`/ `dfhaid.dfhpf3` Strings, and line 973 does the same with `dfhaid.dfhpf8`. No DB execution was possible.

The [GnuCOBOL patch](../oracle/patches/COTRN00C-query-entry.patch) substitutes native INDEXED access and enters the original request and paging paragraphs. It checks 91 cases using the byte projections of each returned ID, business date, description and amount, the message, cursor keys, page number, continuation flag, selected reference, session identity and the full unchanged transaction index. It covers forward and backward paging through the 10-row limit, inclusive search, empty and inaccessible datasets, and short pages. The direct browse omits terminal selection slots and PF transport. The backward indexed substitute starts at or below the anchor and tests existing anchor keys. Missing backward keys, z/OS browse modes, and non-ASCII collation remain unverified. [Transaction-list difftest](COTRN00C-difftest.json) · [IBM CICS browse semantics](https://www.ibm.com/docs/en/cics-ts/6.x?topic=records-sequential-reading-browsing)

## COTRN01C transaction view

The same cb2j revision failed raw COPY resolution with the `WS-CURDATE-DD` initializer error. Expanding the copybooks and bypassing terminal I/O produced Java and passed javac, but `Cotrn01c.java:579` hardcodes `cics_eibCalen()` to 0 and the EIBAID comparison uses null. At line 845 the repository lookup uses the runtime file name `TRANSACT`. The generated bean is named `wsVariablesWsTransactFileRepository`, and its mapper targets `wsVariables.wsTransactFile`. `toRecord` (repository lines 117–120) returns an empty record and the reverse field conversion has no field mappings. These are executable-oracle failures even with successful javac.

The [fallback patch](../oracle/patches/COTRN01C-query-entry.patch) invokes the original exact-key entry against an indexed file. It projects transaction details, return message and COMMAREA identity and selected reference. The S++ side uses the generated [APP repository](../spp/transaction-journal.app) and compares the H2 rows after the query, reconstructing the legacy filler in the migration codec. The 76 cases cover missing inputs and data, nonnumeric keys, amount and text width, and a preselected COMMAREA transaction. Read-only equivalence excludes CICS RLS lock timing. [Transaction-view evidence](COTRN01C-difftest.json)

## COACTVWC account view

Using the same private converter snapshot as COTRN00C, cb2j failed with `access_recordConditionDeclaration: Conflicting DATA 88 declaration: wsMiscStorage.inputPending`. The pinned program defines `INPUT-PENDING` under `WS-INPUT-FLAG` and `WS-PFK-FLAG` at lines 53 and 57. The error occurred with raw COPY and with expanded COPY plus terminal substitutions. Only partial copybook Java was emitted in the raw run, and the driver never reached DB access. Local trace generation used two scratch-only syntax normalizations. It unquoted the procedural COPY operand and renamed the second unused `0000-MAIN-EXIT` label to retain the original line numbering.

The [oracle patch](../oracle/patches/COACTVWC-account-query.patch) applies to a scratch copy with trailing whitespace removed. It passes the request into the original numeric field as raw bytes so a blank or asterisk still reaches the original presence check. It retains the original account edit, three lookups and response projection. The 82 cases compare business response fields, account/customer/card COMMAREA identity and complete account, cross-reference and customer index rows. The substitute uses a unique alternate account index. Fixtures use a missing DD to exercise the file-error response. Native z/OS multi-match alternate keys and physical I/O error details remain unverified.

After a successful cross-reference, an account miss can still yield customer details and an initialized account projection. A customer I/O error can replace an earlier account error. The APP preserves the legacy rendering of edited money, synthetic customer identifiers and the 75-character diagnostic truncation. [Account-view evidence](COACTVWC-difftest.json)

## COACTUPC account update

The packaged converter at `827d71fe125e9b1a389ea355d52dda46f54cb5cc` exited 1 on a private NVMe clone. Its jar SHA-256 was `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`. The reproduction used the local `carddemo-online-api` trial scripts at `0b962762c9` with the F1–F3 preparations (expanded COPY, bypassed terminal SEND and constant abend length) and the public pinned source. `access_recordDirectMember` raised `IllegalArgumentException: Missing DATA source declaration` without a source coordinate. The converter also reported unresolved CALL participation at expanded line 8601 and failure to split transaction entries at `0000-MAIN` (expanded line 3297) and `9600-WRITE-PROCESSING` (expanded line 7879). It emitted no executable main Java and reached no DB access. [Pinned COACTUPC source](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/COACTUPC.cbl)

The [indexed boundary](../tools/prepare_account_update_oracle.py) assembles a scratch-only GnuCOBOL program. It injects direct load, review and confirm requests, accepts original before-image records and replaces five CICS READs, two REWRITEs and SYNCPOINT ROLLBACK. Validation, comparison, dispatch, replacement-record construction and return messages execute in the original COBOL paragraphs. `CSUTLDTC` runs with the [CEEDAYS compatibility module](../oracle/CEEDAYS.cob), extended to accept the compact `YYYYMMDD` mask. The original public source is pinned.

Native VSAM RLS timing, nonunique XREF alternate keys and physical z/OS failure reporting are outside the matrix. The indexed boundary injects a deterministic failure before a selected rewrite and uses the original account record buffer to reverse the first rewrite when the second fails. A customer-lock failure sets the original completed phase code and emits the customer-lock diagnostic. The successful account replacement omits the ZIP slot and places the proposal's group in the old ZIP position.

The S++ side locks current H2 rows in the generated APP transaction and compares the locked images before writing. It uses guarded generated upserts on the two fixture master tables, which have no referencing foreign keys. The fixture rejects a selected row through a database check constraint. The 142 cases compare all three datasets, the load detail projection, the action phase, the business message and the user, customer, account, card, status and names in COMMAREA. [Account-update difftest](COACTUPC-difftest.json)

The first APP review rejected both generated write-key holes because the skeleton exposed no editable binding. With the hand-authored APP supplied as context, the review found zero holes and Basic CLI rejected the fallback repository syntax in the scaffold. The checked-in key bindings, `for update` repository reads and transactional writes passed Basic generation, javac and the H2 difftest. The COTRN02C, COTRN01C and COACTVWC regression reports reproduced their recorded bytes across 270 cases.

## COCRDLIC card list

The copied cb2j revision `827d71fe125e9b1a389ea355d52dda46f54cb5cc` used jar SHA-256 `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`. The pinned source and its symbolic copybooks failed with `No unique CICS local DATA identity` for `CCRDLIAO` at the SEND MAP site (line 939). In a scratch variant, all COPY declarations were expanded and four CICS SEND/RECEIVE blocks were replaced with CONTINUE. Conversion then failed in `access_writeIndexedMoveModel` with inconsistent receiving type evidence for `CCRDLIAI.FILLER@68.CRDSEL2A` (symbolic copybook field). Neither run emitted executable main Java or reached database access.

The [indexed fallback](../tools/prepare_card_list_oracle.py) runs the original account/card validation and forward/reverse browse paragraphs. It substitutes a GnuCOBOL 3.1.2 primary index for CARDDAT and calls the paragraphs via plain refresh, next and previous actions. It compares all 150 bytes of each card row after the read, card/account/status response rows and diagnostics, and the business identity, filters and cursor in COMMAREA. The fixture maps an unsuccessful GTEQ position to ENDFILE and a failed open to RESP 12 / RESP2 80. Native z/OS cases such as a stale anchor in an active browse, RLS behavior and physical errors mid-page remain unverified. The projection leaves out display slots and the last-page-shown presentation flag.

The first forward match can change page zero to one. The seventh match triggers an unfiltered lookahead and saves that physical record as the next request's inclusive anchor. When a short forward page runs out of rows, the last recorded key is the final physical record even if it failed the filter. A short reverse page retains its first key and returns the original EOF diagnostic. All 93 cases matched. [Card-list difftest](COCRDLIC-difftest.json)

## COCRDSLC card detail

The same copied cb2j snapshot and jar failed on the pinned source with `No unique CICS local DATA identity` for `CCRDSLAO` at the SEND MAP site (line 569). Expanding COPY and substituting CONTINUE for CICS SEND/RECEIVE progressed to `access_writeIndexedMoveModel`, which raised `Receiving type evidence differs for COCRDSLC.cbl#CCRDSLAO.INFOMSGC`. The receiver was `Cocrdslc.this.ccrdslai`. No executable main Java or database access resulted.

The [fallback](../tools/prepare_card_view_oracle.py) enters the original direct-input edit and primary card read paragraphs. It preserves the independent account and card edits, the preselected-input path and the original diagnostic messages. The alternate account-index paragraph is unreachable from the lookup entry and the driver uses a single primary index. The fallback maps an unavailable file to RESP 12 / RESP2 80. The generated H2 flow compares a controlled file-unavailable response rather than injecting a physical DB failure.

The 87 cases compare cardholder, legacy month/year slices and status, the business diagnostic, user/customer/account/card in COMMAREA, and the after-read master rows. The migration codec restores CVV and filler from each original record because the generated card detail table stores the fields used in this flow. Requests supplying an account different from the card's stored account still receive details for the exact card key, and the supplied account stays in COMMAREA. [Card-detail difftest](COCRDSLC-difftest.json)

APP review rejected two proposals that supplied no change to the primary key and query. The fallback repository syntax was rejected by Basic CLI. The final APP uses a parameter binding for the requested card and the shared entities table block. Generation, javac and H2 execution passed.

## COCRDUPC card update

The private NVMe converter clone at `827d71fe125e9b1a389ea355d52dda46f54cb5cc` used jar SHA-256 `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`. The rerun used the CardDemo trial preparation in `carddemo-online-api@0b96276`, with expanded public COPY statements, terminal SEND substitutions, and an explicit 134-byte abend operand. Converter exit was 0 and the log contained 28 unresolved `eibaid` diagnostics. Generated `Cocrdupc.java:3172` and `:3173` declare dotted fields for RESP and RESP2. javac reported four parse errors at those two lines. The service calls `m_1100ReceiveMap` at line 3162, and `cics_eibCalen` at lines 1486–1487 measures the map object. The generated VSAM repository has empty field mappings in `toRow` and `toRecord`, and its annotated bean name uses the resolved Java field path. The existing [G1–G10 trial](../../carddemo-online-api/evidence/cics-oracle.md) records the earlier raw-source, javac and repository diagnostics. The rerun did not reach database execution.

The [GnuCOBOL boundary](../tools/prepare_card_update_oracle.py) runs the pinned key edits, change validation, action decision, primary-key lookup, locked-image comparison and replacement construction. It supplies a plain request, the session phase and the before-image, and substitutes a primary indexed file plus controlled read and rewrite failures. The compiler uses the IBM dialect. The fallback tests cancel through the trusted list-selection reload path and maps a failed file open to RESP 12 / RESP2 80. Native VSAM RLS locking, physical lock timeouts and CICS terminal routing remain outside this comparison. The trace parser used a scratch-only unquoted procedural COPY operand.

The comparison uses the full 150-byte after-image of every card row, the response detail and diagnostic, and COMMAREA identity, keys, phase, before-image and draft fields. The stored account is outside the primary card lookup and stale comparison. At confirmation, the original rewrite takes the submitted account and retains the submitted holder case. Its blank verification MOVE produces three ASCII spaces in GnuCOBOL, and its replacement filler is space-filled. A second update can use the already blank verification bytes as its before-image. The proposed expiry day goes into the persisted row, while the response retains the old day.

The APP draft produced two query holes with the initial collection lock binding and one query hole after changing the lock to an optional scalar. Qwen proposed no changes. Basic CLI rejected the generated default query syntax. The checked-in APP binds exact-key reads, a scalar optional `for update` lock and a guarded write. A separate proposed row used with `persist(update)` triggered `PERSISTENCE_READ_REVISION_REQUIRED`. Applying the patch to the locked participant supplied the revision, and the pinned SDK then raised `PERSISTENCE_QUERY_IDENTITY_CHANGED` when its first-write snapshot presented a null prior card key. The checked-in `persist(upsert)` writes the exact locked key inside the same transaction after the before-image check. The difftest fixture clears snapshot metadata when replacing its independent datasets. The fixture table has no referencing foreign keys. A check constraint enforces the rewrite-failure case in H2. [APP binding](../spp/card-master.app) · [COCRDUPC difftest](COCRDUPC-difftest.json)

## CORPT00C report submission

The private NVMe cb2j copy at `827d71fe125e9b1a389ea355d52dda46f54cb5cc` used converter jar SHA-256 `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`. The raw-source trial exited 1 with `No unique CICS local DATA identity: SourceDataReference[name=CORPT0AO, owners=[], fileOwner=null]` for the SEND MAP. The scratch rerun expanded COPY, replaced terminal SEND/RECEIVE with CONTINUE, and supplied the 80-byte constant for WRITEQ LENGTH. It exited 1 in `access_writeIndexedMoveModel` with `Receiving type evidence differs for CORPT00C.cbl#CORPT0AO.ERRMSGC`, receiver `Corpt00c.this.corpt0ai`. Neither run emitted executable main Java. [Pinned CORPT00C source](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/CORPT00C.cbl)

This program's external effect is a sequential WRITEQ TD to JOBS. The [GnuCOBOL 3.1.2 fallback](../tools/prepare_report_submission_oracle.py) enters the original report decision paragraph and writes accepted records to a fixed 80-byte sequential file. It preserves the immediate return at each diagnostic. The oracle uses the public CSUTLDTC and the existing CEEDAYS compatibility module. The comparison includes the response's 80-character business message and whether the original initialization paragraph ran, five COMMAREA identity fields, and every accepted queue byte in order. Queue failures are injected at selected write positions. JES execution, physical queue recovery, and native Language Environment feedback beyond the CEEDAYS compatibility model are outside the comparison.

A successful report writes 17 records including `/*EOF`; a failure retains the accepted prefix. The APP locale resource supplies the two symbolic dates, the date parameter line, and the diagnostic wording. Status selection and submission planning run in generated S++ services. The APP review found zero holes. The assembled shared APP generated with Basic CLI SHA-256 `9ff092ae8562352ce541ddd098f1803cefab78f15d9ce5fc6c82274790d6350d`, compiled with JDK 25, and executed against the GnuCOBOL matrix. [CORPT00C difftest](CORPT00C-difftest.json)

## COTRTLIC transaction-type maintenance trial

The private converter at `827d71fe125e9b1a389ea355d52dda46f54cb5cc` failed in `ProgramTechnicalMembers.analyze` with `Private member requirements need complete source SQL operands`. Its parsed Db2 priming block in the public `CSDB2RPY` copybook rejected `FETCH FIRST 1 ROW ONLY` after `FROM SYSIBM.SYSDUMMY1`. A scratch-only trial omitted the redundant limit on this single-row system table. Conversion then failed in `access_publishFillerRedefProjection` with `Named REDEFINES child escapes backing storage: COTRTLIC.cbl#WS-MISC-STORAGE.FILLER@20.WS-EDIT-SELECT-ERRORS`. No executable main Java or DB result was produced. This optional program's SQL cursor, update and delete operations also need a relational boundary in the GnuCOBOL fallback. [Pinned COTRTLIC source](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/app-transaction-type-db2/cbl/COTRTLIC.cbl)

## COACCT01 account inquiry

The raw trial used the private converter at `827d71fe125e9b1a389ea355d52dda46f54cb5cc`, with jar SHA-256 `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`. Preprocessing reported six missing MQ copybooks, `CMQGMOV`, `CMQPMOV`, `CMQMDV`, `CMQODV`, `CMQV` and `CMQTML`. Source composition failed with `Unresolved COPY invocation: CMQGMOV`. The public pinned source does not carry these vendor copybooks. cb2j emitted no executable main Java and reached no DB access. [Pinned COACCT01 source](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/app-vsam-mq/cbl/COACCT01.cbl)

The [GnuCOBOL indexed boundary](../tools/prepare_account_inquiry_oracle.py) retains `4000-PROCESS-REQUEST-REPLY` and its original field layout and formatting. It enters after MQ receive, replaces CICS READ with an exact-key Berkeley DB read, and captures each original reply or error body as a fixed 1000-byte record. The matrix covers function matching, zero and malformed keys, signed amounts, the maximum account key and an unavailable DD. File unavailability maps to RESP 12 / RESP2 80. MQ transport IDs, delivery, CCSID negotiation and syncpoint behavior stay outside this comparison. GnuCOBOL's malformed numeric DISPLAY comparison uses the observed fixed-width ASCII ordering.

The APP review proposed no change to the query hole. The scaffold's repository grammar failed the Basic check. The checked-in exact-key binding uses the existing account master table and passed Basic generation, javac and H2. The output comparison reconstructs the legacy filler from the fixture and compares all 300 bytes per account row. [COACCT01 difftest](COACCT01-difftest.json)

## CODATE01 system clock inquiry

The public source hit the same six missing MQ copybooks as COACCT01. The cb2j run at `827d71fe125e9b1a389ea355d52dda46f54cb5cc` terminated in source COPY composition on `CMQGMOV` and emitted no executable main Java.

This program has no keyed file effect. The [GnuCOBOL fallback](../tools/prepare_system_date_oracle.py) runs the original response STRING and substitutes one frozen `FUNCTION CURRENT-DATE` reading for CICS ASKTIME and FORMATTIME. The suite compares the full 1000-byte reply with the generated S++ clock projection and APP renderer. It covers midnight, year boundaries, leap day, and the two-digit time fields. CICS time configuration, MQ CCSID negotiation and syncpoint semantics are outside the comparison. [Pinned CODATE01 source](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/app-vsam-mq/cbl/CODATE01.cbl) · [CODATE01 difftest](CODATE01-difftest.json)

## Remaining Db2 and IMS extensions

The trials below used the private converter at `827d71fe125e9b1a389ea355d52dda46f54cb5cc` with jar SHA-256 `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`. They preserve the public pinned sources. Native Db2, IMS and cross-resource effects have yet to be compared.

| Program | Converter result |
| --- | --- |
| COTRTUPC | Raw COPY failed independently compiling the level-10 `CSUTLDWY.cpy`, through `access_recordDirectMember` with `Missing DATA source declaration`. Inlining that fragment and removing the single-row priming query limit in scratch still failed in `access_recordDirectMember` with the same message. |
| COPAUA0C | ProLeap rejected `EXEC DLI` at line 293, column 16. |
| COPAUS0C | ProLeap rejected `EXEC DLI` at line 461, column 16. |
| COPAUS1C | ProLeap rejected `EXEC DLI` at line 439, column 16. |
| COPAUS2C | `ProgramTechnicalMembers.analyze` failed with incomplete source SQL operands. The SQL parser rejected `CURRENT DATE` in the INSERT and UPDATE, expecting TIMESTAMP after CURRENT. |

The three DL/I trials returned process exit 0 but each main output was a 260-byte Java placeholder and had no business entry. The COTRTUPC and COPAUS2C trials emitted no runnable main Java. File-based oracle variants already used in this repository cover VSAM primary/alternate keys, whereas these extension programs require Db2 cursor and constraint behavior or IMS parent/child positioning, updates and transaction behavior. The COTRTLIC rule card records the business scope for that boundary. [COTRTLIC SPEC](../specs/COTRTLIC.json) · [Pinned Db2 extension](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/tree/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/app-transaction-type-db2) · [Pinned IMS/Db2 extension](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/tree/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/app-authorization-ims-db2-mq)

## COSGN00C sign-on

The copied `fix/cics-vsam` build was based on HEAD `f23d8cb4676f6fc1d8f539a894f35a6a57916406`. The producer working tree had ongoing edits, so the exact jar is identified by SHA-256 `f45d8c6fab79389800eb31b627d82b33292be5ca3157218b8d9a3b2d50bd3e3b`. The conversion of the pinned program with the public copybooks and the existing DFHAID/DFHBMSCA stand-ins failed at SEND MAP with `No unique CICS local DATA identity: SourceDataReference[name=COSGN0AO, owners=[], fileOwner=null]` (source lines 151–157). Substituting CONTINUE for five SEND, RECEIVE and ASSIGN commands in a private source copy reached `Unable to resolve OF child in owner copybook context: fieldA=useridl, fieldB=cosgn00, ownerQlfName=cosgn00, ownerCopybookName=Cosgn00, copyBook=null`. Neither run reached database access. The converter checkout was read-only for this trial.

The GnuCOBOL 3.1.2 boundary runs the original input edit, normalization, credential comparison and user-type decision. It substitutes an exact primary-key read in an 80-byte Berkeley DB index and captures the two authenticated destinations. An absent DD tests the original read-error response. The S++ side issues a generated H2 primary-key read from the normalized request and compares the stored credential exactly.

All 79 cases compare the 88-byte business response, the 146-byte business COMMAREA projection, and every byte of every after-read security row. The matrix covers blank and low-value inputs, field priority, case normalization, exact stored case, role routing for an unrecognized type and an unavailable index. The boundary uses a fresh COMMAREA and ASCII GnuCOBOL runtime. Native CICS session reuse, z/OS collation and physical storage failure modes are outside the matrix. The S++ compatibility flow uses the public demo's legacy credential representation with synthetic fixtures. [Oracle boundary](../tools/prepare_sign_on_oracle.py) · [APP binding](../spp/user-security.app) · [Difftest](COSGN00C-difftest.json)

## COUSR00C user directory

The same copied `fix/cics-vsam` jar used for COSGN00C failed against the pinned source in the SEND MAP call at lines 529–535 with `No unique CICS local DATA identity: SourceDataReference[name=COUSR0AO, owners=[], fileOwner=null]`. Bypassing terminal SEND, RECEIVE and ASSIGN commands in a private copy reached `Missing COPY 88 owner identity: carddemoCommarea.cdemoCu00Info.nextPageNo`. Both trials exited during conversion, before database access.

The GnuCOBOL 3.1.2 boundary enters the pinned browse and selection paragraphs with a plain request. STARTBR uses INDEXED key positioning and default greater-or-equal semantics. The first reverse read requires an existing anchor. For a next-page request that starts beyond the final key, the retained COBOL code still issues the anchor-skipping read. The local file has no active cursor, so the read error replaces the start diagnostic. The oracle compares response diagnostics, the user directory projection, COMMAREA cursor and selection fields, and unchanged 80-byte security records. [IBM STARTBR semantics](https://www.ibm.com/docs/en/cics-ts/6.x?topic=summary-startbr) · [IBM READPREV semantics](https://www.ibm.com/docs/en/cics-ts/6.x?topic=summary-readprev) · [Oracle boundary](../tools/prepare_user_browse_oracle.py)

The migration codec supplies the positioned fixture slice and verifies the H2 after-images through the shared security fixture. The generated S++ scenario selects the maintenance operation, determines the page and key updates, and chooses the response outcome. The fixture preserves the original fixed-width ASCII ordering. A native range-query APP binding, CICS locking and EBCDIC collation are outside this matrix. [SPEC](../specs/COUSR00C.json) · [Difftest](COUSR00C-difftest.json)

## COUSR01C create user

The copied `fix/cics-vsam` build documented under COSGN00C failed on the original SEND MAP because `SourceDataReference[name=COUSR1AO, owners=[], fileOwner=null]` had no unique local data identity. Substituting CONTINUE for the terminal SEND and RECEIVE statements in the scratch copy failed with `Unable to resolve OF child in owner copybook context: fieldA=fnamel, fieldB=cousr01, ownerQlfName=cousr01, ownerCopybookName=Cousr01, copyBook=null`. Neither run reached a database write.

The GnuCOBOL 3.1.2 fallback invokes the pinned validation and WRITE result paragraphs. It uses a Berkeley DB primary key and captures the original clear-fields marker, diagnostic and business COMMAREA. An unavailable DD and a deterministic WRITE failure exercise the general error branch. S++ validation retains the legacy required-field order and exact byte case. APP generates an H2 INSERT in a transaction. A failure queries the exact key to distinguish an existing row from general write failure. The test fixture injects an H2 CHECK violation and checks all stored bytes after the rejected insert. Failure classification under concurrent deletion of that key has no oracle coverage.

All 82 cases match the 81-byte response, 146-byte business COMMAREA and every 80-byte user record after the operation. Embedded and leading spaces in the legacy success message are rendered by the APP locale layer. APP review rejected one no-change lookup proposal. The checked-in insert and lookup bindings compile and execute against H2. [SPEC](../specs/COUSR01C.json) · [APP](../spp/user-security.app) · [Difftest](COUSR01C-difftest.json)

## COUSR02C user profile lookup and update

The copied `fix/cics-vsam` jar was taken from the producer checkout at HEAD `763d88bf9d980e25748cbc602938dd486fc21eb3`, SHA-256 `09cf8c9eab64999e9f224e5fbdd258f83a56d47ffcd8b494fcc863b9fe89f7de`. The pinned program failed on SEND MAP with `No unique CICS local DATA identity: SourceDataReference[name=COUSR2AO, owners=[], fileOwner=null]`. A scratch-only substitution of CONTINUE for SEND and RECEIVE reached `Unable to resolve OF child in owner copybook context: fieldA=usridinl, fieldB=cousr02, ownerQlfName=cousr02, ownerCopybookName=Cousr02, copyBook=null`. Both attempts stopped during conversion.

The GnuCOBOL 3.1.2 fallback enters the original lookup and save paragraphs directly and retains their field edits and diagnostics. The boundary runs indexed READ and REWRITE. It requires a successful READ UPDATE for REWRITE, so the final general write error replaces the initial NOTFND when a save starts with a missing key. The failure injection exercises the general write branch on an existing row. [IBM CICS REWRITE](https://www.ibm.com/docs/en/cics-ts/5.6.0?topic=summary-rewrite) · [GnuCOBOL boundary](../tools/prepare_user_maintenance_oracle.py)

All 85 cases compare 129 response bytes, 146 business COMMAREA bytes and every byte of every 80-byte after-image. The H2 scenario locks the exact row before comparing or patching it. The APP uses the same locked upsert binding pattern as card update, after a verified existing-row guard. The Basic UPDATE binding failed on the raw seeded H2 rows and produced 38 differences. The verified binding exercises rollback with an H2 constraint. The APP tool rejected one unchanged query proposal and its default scaffold failed Basic parsing. The checked-in bindings passed Basic, javac and the matrix. Native CICS concurrency and an external delete between READ UPDATE and REWRITE have no coverage. [SPEC](../specs/COUSR02C.json) · [Difftest](COUSR02C-difftest.json)

## COUSR03C user profile lookup and deletion

The same copied `fix/cics-vsam` jar failed on the pinned SEND MAP with `No unique CICS local DATA identity: SourceDataReference[name=COUSR3AO, owners=[], fileOwner=null]`. Replacing terminal SEND and RECEIVE with CONTINUE in scratch reached `Unable to resolve OF child in owner copybook context: fieldA=usridinl, fieldB=cousr03, ownerQlfName=cousr03, ownerCopybookName=Cousr03, copyBook=null`. Neither attempt reached the database.

The GnuCOBOL 3.1.2 shared maintenance boundary runs the original lookup and delete paragraphs. CICS DELETE without RIDFLD requires a preceding READ UPDATE to identify the record. After a failed read, the final generic deletion error overrides the lookup diagnostic. After successful deletion the legacy response clears the profile and key. A synthetic H2 foreign-key guard and the matching indexed boundary fault exercise failed deletion after a successful read. [IBM CICS DELETE](https://www.ibm.com/docs/en/cics-tx/10.1.0?topic=reference-delete) · [GnuCOBOL boundary](../tools/prepare_user_maintenance_oracle.py)

All 78 cases compare the 129-byte business response, the 146-byte business COMMAREA and complete 80-byte security after-images. The checked-in APP locks the exact row and generates the H2 delete within the same transaction. The APP tool rejected one unchanged query proposal and its generated persistence grammar failed Basic parsing. The final binding passed Basic, javac and H2. Concurrent CICS file effects and physical I/O failures remain outside the case matrix. [SPEC](../specs/COUSR03C.json) · [Difftest](COUSR03C-difftest.json)

## COMEN01C standard menu business rules

The copied `fix/cics-vsam` jar documented under COUSR02C failed on the pinned CICS SEND MAP with `No unique CICS local DATA identity: SourceDataReference[name=COMEN1AO, owners=[], fileOwner=null]`. The program has no database writes. The GnuCOBOL 3.1.2 boundary replaces INQUIRE with a supplied installation status, captures the validation response and ends the call when XCTL would transfer control. It compares the 80-byte response and 121 business COMMAREA bytes across 92 cases.

The pinned COMEN02Y catalog contains eleven options. All are marked `U`, so its administrator-only rejection is unreachable for a valid option. It contains no placeholder rows. Option 11 checks installation of the pending authorization service. With a type `U` caller and option `99`, the unmodified GnuCOBOL business paragraph raises SIGSEGV after preparing the invalid-option response. Its subsequent role check indexes the catalog outside its range. The fallback then guards this lookup after a failed option edit. The 92 zero-difference cases use that guarded boundary. The S++ implementation returns the invalid-option outcome for this input. Numeric normalization is migration-specific. For example, the GnuCOBOL unsigned DISPLAY move accepts `2A` as 02 and `-1` as 01. Native z/OS behavior for malformed numeric text was not measured. [Pinned catalog](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cpy/COMEN02Y.cpy) · [SPEC](../specs/COMEN01C.json) · [Difftest](COMEN01C-difftest.json)

## COADM01C administration menu business rules

The copied `fix/cics-vsam` jar failed on the pinned SEND MAP with `No unique CICS local DATA identity: SourceDataReference[name=COADM1AO, owners=[], fileOwner=null]`. The pinned COADM02Y catalog has six defined entries and no placeholders. The original validator accepts numbered options 1 through 6. It receives the caller type in the COMMAREA but relies on sign-on routing for access to the administration menu. This conversion preserves option validation and leaves navigation outside the service.

The shared GnuCOBOL boundary compares the 80-byte diagnostic and 121-byte business COMMAREA. It substitutes termination of the program for successful XCTL and uses the original field edit. All 80 cases match, including a regular caller reaching the admin menu, invalid and blank selections, and both range limits. The COMEN01C 92-case regression reproduced the checked-in evidence byte for byte. [Pinned catalog](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cpy/COADM02Y.cpy) · [SPEC](../specs/COADM01C.json) · [Difftest](COADM01C-difftest.json)

## Round 9 Db2 oracle probe

The copied `fix/cics-vsam` build documented under COUSR02C was first tried on the pinned Db2 sources. It stopped before database execution in each program.

| Program | Current cb2j result |
| --- | --- |
| COTRTLIC | `ProgramTechnicalMembers.analyze` reported incomplete source SQL operands. The parser rejected `FETCH` in `FETCH FIRST 1 ROW ONLY` in the Db2 priming query. |
| COTRTUPC | The compiler attempted to compile the level-10 CSUTLDWY copybook independently. `access_recordDirectMember` failed with `Missing DATA source declaration`. |
| COPAUS2C | `ProgramTechnicalMembers.analyze` reported incomplete source SQL operands. The INSERT and UPDATE parser rejected `CURRENT DATE`, expecting TIMESTAMP after CURRENT. |

GnuCOBOL 3.1.2, [Open COBOL ESQL 1.4.0](https://github.com/opensourcecobol/Open-COBOL-ESQL/releases/tag/v1.4), and PostgreSQL 14.24 (Ubuntu 14.24-0ubuntu0.22.04.1) ran together in a user-owned NVMe scratch directory. The probe loads the pinned TRNTYPE, TRNTYCAT and AUTHFRDS DDL. It changes only the spelling of the TRNTYCAT named foreign key to PostgreSQL constraint syntax. It extracts both COTRTLIC cursor queries plus its COUNT, UPDATE and DELETE statements from the pinned file. OCESQL's cursor identifiers use underscores because it sends them unquoted to PostgreSQL. The COBOL host adapter uses OCESQL VARYING rather than the Db2 DCLGEN group for the description.

The verified results were CONNECT and COUNT at SQLCODE 0, one matching row, key 91 from each cursor, a committed UPDATE, and the DELETE rejected with SQLSTATE 23503 and OCESQL SQLCODE -400. The original COTRTLIC branch expects Db2 SQLCODE -532 for the same constraint. The final row was `91|Updated Probe`. The second probe compiles the original COTRTLIC body with OCESQL and runs its original forward browse paragraph. On a seven-row result, keys 11 through 17 are returned with 18 as the inclusive continuation key. On a short page starting at 19 it returns five rows, a blank last key and the low-value continuation flag. The boundary supplies an input key and zeroed filter flags. It moves the existing cursor declarations to their OPEN paragraphs, adapts SQL host values, and replaces CICS operations outside the exercised business paragraph. Validation, backward paging, confirmation and write outcomes still need full-program fixtures and S++ comparisons. Direct precompilation rejected each program with syntax errors. Scratch lexical normalization advanced COTRTLIC to its working-storage DECLARE, COTRTUPC to the SQLCA INCLUDE block, and COPAUS2C to the AUTHFRDS INCLUDE block. [Probe](../tools/probe-db2.sh) · [COTRTLIC SPEC](../specs/COTRTLIC.json)

## Round 9 IMS scope

The same current jar rejected `EXEC DLI` at pinned source line 293:16 in COPAUA0C, 461:16 in COPAUS0C, and 439:16 in COPAUS1C. The converter reported skipping syntax-invalid output. Rule cards were validated with `leadkit spec --render`. Their structural AST pass used scratch copies that replaced DL/I commands with CONTINUE while preserving source positions. COPAUA0C also omitted vendor MQ COPY statements from that pass. The rules for DL/I and MQ were reviewed in the pinned sources. [COPAUA0C SPEC](../specs/COPAUA0C.json) · [COPAUS0C SPEC](../specs/COPAUS0C.json) · [COPAUS1C SPEC](../specs/COPAUS1C.json)

## Round 10 Db2 converter attempts

The `fix/cics-vsam` producer checkout was read-only. A separate NVMe copy of commit `710e839050ab9c5ea2a78c509e7a3e988eb7b879` produced converter jar SHA-256 `d492f402010814353312fab93605337f866745550a5744d1ade6c59b33b63984`. The production package used `-Dmaven.test.skip=true` after unrelated converter test compilation failed on missing `free.cobol2java.java.CicsEib` symbols. Each conversion used the pinned public program and its copybooks.

| Program | Converter result |
| --- | --- |
| COTRTLIC | `ProgramTechnicalMembers.analyze` rejected the priming query's `FETCH FIRST 1 ROW ONLY` at SQL position 1:63. No runnable main Java. |
| COTRTUPC | Generation reached CICS processing and reported `Group byte parameter type differs from DATA root` for `CARDDEMO-COMMAREA`. No runnable main Java. |
| COPAUS2C | The new parser accepted `CURRENT DATE`. Generation stopped at `SQLCODE display picture is not implemented: +9(06)`. No runnable main Java. |

## COTRTLIC transaction type browse and selected-row maintenance

GnuCOBOL 3.1.2 and OCESQL 1.4.0 run the pinned business entry against PostgreSQL 14.24 with the extension DDL. The boundary supplies plain actions and fields, replays the business COMMAREA, and captures response messages and business rows. The CICS syncpoint maps to COMMIT. OCESQL returns SQLCODE 0 for a zero-row UPDATE or DELETE, so the boundary uses SQLERRD(3) to restore Db2 +100. It maps PostgreSQL foreign-key and serialization/deadlock SQLSTATEs to Db2 -532 and -911. DSNTIAC vendor text is outside the comparison. The available compiler supports APP range repositories but has no LIKE predicate or description text-edit primitives. The migration adapter provides the description-filter match keys and fixed-width lexical facts. APP generates reads, locks and writes on the candidate side.

The matrix checks logical rows of both tables after each request, business COMMAREA state, returned rows, and diagnostic/notice text. It covers 45 cases and 178 calls with zero differences. A page returning to number one on Previous still reports the first-page diagnostic. The eighth row becomes the next inclusive anchor. A short final page clears that anchor. A changed selection or filter makes confirmation a fresh review. The generated APP verifies child references before deletion. Native Db2 SQLCA formatting and live concurrent lock conflicts were outside the fixtures. [Boundary](../oracle/COTRTLIC-boundary.cob) · [APP repository](../spp/transaction-types.app) · [Difftest](COTRTLIC-difftest.json)

## COTRTUPC transaction type maintenance

The GnuCOBOL 3.1.2 boundary replays the pinned entry with an isolated PostgreSQL 14.24 schema and OCESQL 1.4.0. It uses the same Db2 zero-row and constraint status translations as COTRTLIC. The original numeric edit accepts signed or one-digit input under GnuCOBOL, normalizes its two-character key, and rejects zero. Review compares case-folded, trimmed fields. Confirmed saves use the full 50-byte VARCHAR host length, so updates and inserts retain trailing spaces. The original can save to a different submitted key while retaining the prior lookup row in the business COMMAREA.

The matrix compares diagnostic and notice, the displayed business type/description, old and new COMMAREA values and phase, and after-images of both Db2 extension tables. The dependent-row case checks the Db2 error classification and in-progress deletion state. Vendor SQLERRM content following that classification is omitted. Native concurrent deadlocks were outside the matrix. The 33 cases and 115 calls have zero differences. The COTRTLIC regression reproduced all 45 cases and 178 calls byte for byte. [COBOL boundary](../oracle/COTRTUPC-boundary.cob) · [APP repository](../spp/transaction-type-maintenance.app) · [Difftest](COTRTUPC-difftest.json)

## COPAUS2C authorization fraud persistence

The GnuCOBOL 3.1.2 boundary runs the pinned CICS LINK business body with OCESQL 1.4.0 and the pinned AUTHFRDS DDL on PostgreSQL 14.24. It substitutes an input CICS date and gives the scratch caller responsibility for COMMIT or ROLLBACK. The oracle keeps the original nine-digit time complement, fixed-width merchant host length, INSERT, and duplicate-path UPDATE. It adapts `TIMESTAMP_FORMAT` to PostgreSQL for the 20xx fixture range, maps `CURRENT DATE` to `CURRENT_DATE`, and translates SQLSTATE 23505 to Db2 -803 after clearing the failed PostgreSQL unit of work. The OCESQL host for POS entry mode uses packed decimal. PostgreSQL receives the same integer column value.

The generated APP uses the card and original timestamp as a composite key. S++ validates the timestamp, attempts insert, and on write failure performs an exact locked lookup. For an existing row it patches only the fraud action and database report date. The Db2 runtime carries a typed duplicate SQLCODE. The Basic APP binding classifies the failure using the lookup, so unrelated insert failures with a concurrently appearing key remain outside the verified cases. Standalone calls are tested as separate transactions. Coordinated IMS/CICS transaction ownership and live lock conflicts remain deferred with COPAUS1C.

All 30 cases and 61 calls compare the 272-byte LINK business area, the status and diagnostic, and all 26 database column values. The checks include same-card different-millisecond authorizations, signed amount bounds, insert and update SQL errors, a duplicate with changed non-key facts, and the removal flag. The comparison checks the actual database date before normalizing it in the report fingerprint. PostgreSQL-specific errors appear in the oracle evidence as the OCESQL status and SQLSTATE. [Boundary](../oracle/COPAUS2C-boundary.cob) · [APP](../spp/authorization-fraud.app) · [Difftest](COPAUS2C-difftest.json)

## cb2j Round 3 card and account read probes

The converter team's Round 3 handoff records successful conversion and Java compilation of COCRDUPC and COACTUPC with `fix/cics-vsam@710e8390` and runtime `fix/cics-runtime@595f8e70`. Both H2 COMMAREA read probes returned `RESP=0` and `RESP2=0`. COCRDUPC read CARD HOLDER from CARDDAT via the generated MyBatis repository. COACTUPC followed CXACAIX → ACCTDAT → CUSTDAT and read ALICE and GROUP00001.

The handoff's acceptance evidence covers those reads. Business updates and returned COMMAREA bytes remain open in that cb2j run. The 108 and 142 checked-in difftest cases retain their GnuCOBOL indexed oracle.

---

# cb2j oracle for CardDemo online · COACTUPC and COCRDUPC

Status: **stopped at step 1**. The cb2j-converted programs cannot be executed against DB tables without a large hand-written stub. Following the trial brief, SPEC cards, S++, difftests and training pairs were not produced.

## Setup

| Item | Value |
| --- | --- |
| Upstream | CardDemo `59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e`, Apache-2.0 |
| Converter | Private clone of the cobol2java converter at `827d71fe1` (packaged regression build). Jar SHA-256 `71a6214d24f558d3ddab0443ae0cde84c32ba9c5ffbcefcddae170734236429f`. |
| Cross-check | Same sources through the newer `cobol2java-compile-dev` jar (`ed5f1b190`, 11-30). Results matched: COACTUPC failed and COCRDUPC had the same entry, EIB and repository defects. |
| Driving | `java -jar convertor-1.0-SNAPSHOT.jar -c CONF -r CONVERTER`. Same invocation as the converter regression harness. Config uses `cics.vsam.generateArtifacts` (Row/Mapper/Repository) as in the converter's `cics_vsam.conf`. |
| Reproduce | `~/sppj/heavy.sh -- tools/cics-oracle-convert.sh COCRDUPC` (or `COACTUPC`). Sources are prepared by `tools/cics_oracle_prep.py`. |
| CICS copybooks | `DFHAID` / `DFHBMSCA` are IBM-supplied and not in CardDemo. Minimal own stand-ins are in `oracle/cics/`. |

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

## Round 12 IMS batch DL/I shim

Decision A-163 applies to PAUDBUNL, DBUNLDGS, PAUDBLOD and CBPAUP0C: IMS semantics defined by documented-subset shim, not a real IMS.

cb2j attempt (time-boxed): cobol2java master `4c1c32fbf5c636bf7c7d8d95318f8dd2ec9e247e`, convertor jar SHA-256 `339e5fb9b12b236708b6c987a446cf873f12ad9c0ed23ccaaf9167821d661043`, run on scratch copies of the pinned sources.

| Program | Result |
| --- | --- |
| PAUDBUNL | Converted (CALL 'CBLTDLI'); generated Java compiles with 0 javac errors. Not run: needs a DL/I runtime. |
| DBUNLDGS | Converted; compiles with 0 errors. Not run: needs a DL/I runtime with GSAM. |
| PAUDBLOD | Converted; compiles with 0 errors. Not run: needs a DL/I runtime. |
| CBPAUP0C | ProLeap rejected `EXEC DLI` at line 223:17 (C14); with `dli_precompile.py` the CHKP command has no conversion form. |

Running the three converted programs would need `Dli.java` to grow GSAM inserts, CHKP, the hold rule and repositioning after DLET (its GN after a deleted root returns GB). GnuCOBOL runs the original source unchanged, so the oracle is GnuCOBOL 3.1.2 (`-std=ibm`) plus:

- `oracle/CBLTDLI.c`: C shim loaded by name from `COB_LIBRARY_PATH`. It is a second implementation of the subset in `oracle/java/free/carddemo/oracle/Dli.java`: unique sequence fields compared as bytes (valid positive packed keys come back in numeric order, as in Dli.java), GN/GNP parentage, II on a duplicate key. It adds what the batch programs need: GSAM ISRT by DBD name (PASFLDBD 100 bytes, PADFLDBD 200 bytes), CHKP, DLET of a segment and its dependents with position after it, REPL, and the hold rule: only a successful get holds a segment and any other call on the PCB releases it (IBM EXEC DLI DLET: no command on the same PCB between the retrieval and the DLET), so DLET or REPL without hold returns DJ. CHKP loses database position (IBM CHKP command), so the next GN starts at the first root.
- `oracle/IMSBATCH.cob`: stand-in for DFSRRC00. It loads the database image named by `DLI_DATABASE`, calls the program's main entry with the PSB PCB list (PAUTBUNL: DB; DLIGSAMP: DB, GSAM, GSAM; PSBPAUTB: I/O, DB), and writes the after-image to `DLI_AFTER` after the program returns. The image is 201-byte records: `S` + root + 100 spaces, then `D` + child for each child.
- `tools/prepare_ims_purge.py`: CBPAUP0C only. Converts EXEC DLI CHKP into the CALL form, runs `dli_precompile.py`, moves the generated declarations from LINKAGE to WORKING-STORAGE and bases the PAUTBPCB mask on PGM-PCB-MASK (PCB(2)).

Consequences recorded by the difftests:

- CBPAUP0C: the summary DLET follows the GNP that ended the detail loop, so it has no hold and returns DJ; the job ends through 9999-ABEND with return code 16 (36 of 87 cases).
- CBPAUP0C: a checkpoint between summaries loses position and the job re-reads the first summary forever. Probe with two summaries and checkpoint frequency `    1`: `CHKP SUCCESS: AUTH COUNT - +0000000001, APP ID - 00000000010`, then `+0000000002`, `+0000000003`, ... with the same APP ID. The case grid keeps the checkpoint frequency above the number of summaries.
- PAUDBLOD: through `ENTRY 'DLITCBL' USING PAUTBPCB` a BMP with PSBPAUTB (CMPAT=YES) would pass the I/O PCB as the database mask; the oracle uses the main entry (I/O PCB, DB PCB).

GnuCOBOL 3.1.2 against z/OS, as met by these programs:

- DISPLAY of `S9(8) COMP` prints a leading sign and the storage width (`+0000000003`); of `S9(11) COMP-3` `+00000000100`. Enterprise COBOL prints the digits with a trailing overpunch sign.
- `COMPUTE WS-DAY-DIFF` (`S9(4) COMP`) keeps 10002; TRUNC(STD) keeps 0002, so on z/OS an authorization 10000 YYDDD units old would not expire.
- MOVE of an F-signed packed key to another `S9(11) COMP-3` copies the bytes; Enterprise COBOL may normalize the sign to C depending on NUMPROC.
- NUMERIC on `S9(11) COMP-3` accepts signs C, D and F; NUMPROC(PFD) accepts only C and D.
- Comparing the `9(8)` counters with the `X(5)` frequencies is an alphanumeric comparison (space-padded) on both.
