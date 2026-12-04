# Difftest triage

| Case | Leadkit proposal | Reviewed classification and correction |
| --- | --- | --- |
| CBTRN02C `duplicate_after_writes` | S++ bug fixed | Harness limit. Exit 99, status 22, two account/category changes, and one transaction agreed. The oracle adapter omitted the word `TO` in its diagnostic matcher, yielding a missing semantic cause. Corrected the matcher after checking the actual GnuCOBOL job log. |
| CBACT04C `group_transition_only` | Fixture setup failed before a comparison | Harness limit. The test loader opened an indexed file for sequential WRITE. GnuCOBOL returned status 21 when its input arrived out of key order. The loader now uses dynamic access with explicit READ NEXT for ordered dumps. The production COBOL is unchanged. |
