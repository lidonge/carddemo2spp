# CardDemo Basic functional test results

All 2,693 archived difftest cases were replayed through the S++ candidate.
The replay matched the archived exit status, abend and available per-output
SHA-256 hashes for batch and CICS, and all 354 archived step fingerprints for
the three Db2 programs. The capture did not invoke a COBOL oracle or PostgreSQL.

The native export executes the typed requests through the stock Basic
`spp test --functional` command. It uses the typed semantic outcomes, changed
values, returned rows and observed stored-field changes from the
fingerprint-checked replay as regression expectations. The archived oracle
hash verifies the enclosing business output. Some intermediate typed data has
only the S++ snapshot as its source. The test-only APP supplies the technical
request header, missing fixture insert services, and an isolated H2 datasource.
The runtime and functional runner are unmodified.

**3,481 native tests passed**, with zero failures and zero skips across 115
files. The table combines the original matrix run with the final reruns of the
affected COACTUPC, COCRDSLC and COCRDUPC suites. Each native test can carry
multiple calls. The exporter groups larger batch cases into named parts and
preserves Db2 request sequences with their seeded rows and writes in the same
test. Across the 2,693 original case IDs, 2,652 have a complete native scenario
projection, 13 have a partial projection and 28 have no native projection.

The pinned tools were JDK Temurin 25.0.5.1 and Basic CLI 1.0-SNAPSHOT with
SHA-256 `777963e8e9baa43ad9d615c0be33c60e5b8ed39e9cbaa0b93f2c092e532f7cad`.

| Program | Difftest cases | Native pass | Native fail | Native skip | Partial cases | Unexpressed cases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CBACT01C | 69 | 67 | 0 | 0 | 0 | 2 |
| CBACT02C | 67 | 67 | 0 | 0 | 0 | 0 |
| CBACT03C | 67 | 67 | 0 | 0 | 0 | 0 |
| CBACT04C | 76 | 75 | 0 | 0 | 0 | 1 |
| CBCUS01C | 67 | 67 | 0 | 0 | 0 | 0 |
| CBEXPORT | 74 | 173 | 0 | 0 | 0 | 5 |
| CBIMPORT | 71 | 127 | 0 | 0 | 0 | 2 |
| CBSTM03A | 80 | 332 | 0 | 0 | 0 | 0 |
| CBSTM03B | 74 | 276 | 0 | 0 | 0 | 0 |
| CBTRN01C | 74 | 68 | 0 | 0 | 0 | 6 |
| CBTRN02C | 76 | 75 | 0 | 0 | 0 | 1 |
| CBTRN03C | 77 | 147 | 0 | 0 | 0 | 1 |
| COACCT01 | 79 | 79 | 0 | 0 | 0 | 0 |
| COACTUPC | 142 | 271 | 0 | 0 | 13 | 0 |
| COACTVWC | 82 | 82 | 0 | 0 | 0 | 0 |
| COADM01C | 80 | 80 | 0 | 0 | 0 | 0 |
| COBIL00C | 80 | 80 | 0 | 0 | 0 | 0 |
| COCRDLIC | 93 | 93 | 0 | 0 | 0 | 0 |
| COCRDSLC | 87 | 87 | 0 | 0 | 0 | 0 |
| COCRDUPC | 108 | 103 | 0 | 0 | 0 | 5 |
| CODATE01 | 70 | 70 | 0 | 0 | 0 | 0 |
| COMEN01C | 92 | 92 | 0 | 0 | 0 | 0 |
| COPAUS2C | 30 | 28 | 0 | 0 | 0 | 2 |
| CORPT00C | 109 | 109 | 0 | 0 | 0 | 0 |
| COSGN00C | 79 | 79 | 0 | 0 | 0 | 0 |
| COTRN00C | 91 | 91 | 0 | 0 | 0 | 0 |
| COTRN01C | 76 | 76 | 0 | 0 | 0 | 0 |
| COTRN02C | 112 | 112 | 0 | 0 | 0 | 0 |
| COTRTLIC | 45 | 45 | 0 | 0 | 0 | 0 |
| COTRTUPC | 33 | 33 | 0 | 0 | 0 | 0 |
| COUSR00C | 88 | 88 | 0 | 0 | 0 | 0 |
| COUSR01C | 82 | 81 | 0 | 0 | 0 | 1 |
| COUSR02C | 85 | 84 | 0 | 0 | 0 | 1 |
| COUSR03C | 78 | 77 | 0 | 0 | 0 | 1 |

## Later additions (round 12)

Seven programs converted after the matrix run were exported the same way
(replay with archived fingerprint verification, then the native exporter) and
run on Basic main 5e34bb2 with JDK 25: **581 native tests passed**, zero failed
or skipped. The combined suite, including the three IMS online suites,
now runs 4,404 native tests, all passing. No business .spp was changed.

| Program | Difftest cases | Native pass | Native fail | Native skip | Partial cases | Unexpressed cases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CSUTLDTC | 94 | 94 | 0 | 0 | 0 | 0 |
| COBSWAIT | 87 | 87 | 0 | 0 | 0 | 0 |
| COBTUPDT | 84 | 83 | 0 | 0 | 0 | 1 |
| PAUDBUNL | 77 | 68 | 0 | 0 | 0 | 9 |
| DBUNLDGS | 77 | 63 | 0 | 0 | 0 | 14 |
| PAUDBLOD | 78 | 76 | 0 | 0 | 0 | 2 |
| CBPAUP0C | 87 | 110 | 0 | 0 | 0 | 0 |

## Case-level gaps

[spptest-results.json](spptest-results.json) lists each original case,
its native test parts and their results, and the precise reason for each
omitted projection. The 18 cases with no S++ call complete in the Python job
boundary, for example on a missing DD or empty batch. The other 10 cases with
no native projection depend on fixture-only SQL check or foreign-key faults.
The 13 partial COACTUPC cases still exercise validation and planning. Their
save steps need the injected account or customer write failure.

The original difftest remains the evidence for job and protocol boundaries,
including fixed-width file and queue bytes, renderer diagnostics, raw
COMMAREA encoding, process exit status, and DB row absence. Native assertions
use supported reply values and present rows. They omit vendor SQL diagnostic
text and physical failure injection. The three IMS programs have SPEC cards
and no candidate flow or difftest to export.
