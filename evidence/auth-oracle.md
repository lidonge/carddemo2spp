# Authorization programs: Java oracle (COPAUA0C, COPAUS0C, COPAUS1C)

The oracle is the cb2j-converted Java of the original COBOL (pinned upstream 59cc6c2f, `EXEC DLI` rewritten to
`CALL 'CBLTDLI'` by `tools/dli_precompile.py`), run against an in-repo runtime in `oracle/java`:

- `Dli`: Cbltdli over PAUTSUM0 / PAUTDTL1 (SCHD, TERM, GU, GN, GNP, ISRT, REPL, DLET) backed by H2 in memory.
  PSB released at SYNCPOINT, SCHD while scheduled gives `TC`, children ordered by (date9c, time9c), status
  failures injectable per call (`FUNC` or `FUNC:SEGMENT`).
- `Mq`: MQOPEN/MQGET/MQPUT1/MQCLOSE over an in-memory queue fed from the case, with failure injection.
- `Runtime`: CICS boundary (files, TD queue, SYNCPOINT, RETURN/XCTL ending the task, ASKTIME clock, LINK to the
  fraud service stub that returns the case's canned response).
- Drivers: `AuthRequestOracle` (COPAUA0C), `ScreenOracle` (COPAUS0C, COPAUS1C; multi-step pseudo-conversation,
  COMMAREA carried between steps like EXEC CICS RETURN COMMAREA).

Build: `tools/build-auth-oracle.sh PROGRAM`; cases: `tools/auth_cases.py`; run: `tools/auth_oracle.py PROGRAM OUT.json`
(outputs are 1-3 MB each and regenerated on demand, not committed).

Grid (seeded, deterministic): COPAUA0C 91 cases, COPAUS0C 95, COPAUS1C 86 (272 total), 0 Java exceptions.

## cb2j defects found (patched only in the scratch copy by `tools/patch_auth_oracle.py`; converter untouched)

Each patch must match or the build aborts, so a fixed converter is noticed.

| Id | Defect | Scratch patch |
|----|--------|---------------|
| D1 | ASKTIME / FUNCTION CURRENT-DATE read the wall clock | fixed case clock |
| D2 | UNSTRING INTO a numeric receiver emits `getX()=value` (does not compile) | setter + toInteger |
| D3 | COMPUTE into numeric-edited `PIC +9(10).99` assigns BigDecimal to String | edit helper |
| D4 | MOVE to numeric-edited `-zzzzzzzzz9.99` ignores the picture | edit helper |
| D5 | xref READ key uses stale alias field `cvact03y.xrefCardNum` (empty) | live record field |
| D6 | COPAUS1C: SEARCH index `wsDeclRsnIdx` declared twice (does not compile) | drop duplicate |
| D7 | COPAUS1C: open-ended reference modification `X(n:)` emitted with a null length | explicit length |
| D8 | EXEC CICS XCTL emitted as a LINK that returns, so following statements run | task-ending xctl |
| D9 | service wrapper copies the BMS map into working storage with a copy that transfers nothing | byte copy |
| D10 | DFHCOMMAREA decoded through a lossy group string image | restore from previous RETURN fields |
| D11 | SSA key images (packed date + packed time, 8 bytes) are held in Strings; bytes at or above 0x80, control bytes (e.g. sign nibble giving 0x0C/0x1C) do not round-trip, so GNP repositioning (PF7/PF8, PF8 detail) silently fails | grid fixtures keep key bytes printable ASCII (digits at pair starts at most 7, last digit at least 2); real data with other keys is NOT covered |
| D12 | packed-to-X MOVE of the account id into the 6-character account SSA value keeps the left digits | grid uses account ids of at most 6 digits |

Observed but not patched (excluded from the grid, to be ruled on by the lead):

- `FUNCTION NUMVAL` is strict in cb2j (blank, empty or short argument throws "Invalid NUMVAL argument"; IBM returns 0).
  Three COPAUA0C cases (amount blank, message missing amount onward, empty message data) are therefore not in the grid.
- Screen header CURDATE/CURTIME render as zeros in the Java; they are non-business fields and are masked in comparisons.
- DFHAID stand-in: `VALUE ''''` is read as an empty literal, so the stand-in uses `'^'` for DFHENTER.
- No cobol2java runtime fix has been made (no c2jfix change).

## Original-program quirks the oracle reproduces (S++ must follow, they are the legacy behaviour)

- COPAUA0C: WS-RESP-LENGTH is never reset, so reply buffers accumulate across messages and are cut at 200 characters;
  the second message of the same account hits a duplicate detail key (fixed clock) and ends as critical error I004.
- COPAUS0C: PF7 can never go below page 2 (the decrement is undone by the page-forward increment); a selection typed
  in the same ENTER that first loads the list is ignored (the key table is still empty).
- COPAUS1C: a failed summary GU reports the summary error and then also a details error (GP), because the flow continues.
