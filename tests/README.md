# CardDemo native functional suites

[programs.json](programs.json) maps each converted program to its SPEC,
implementation, typed scenarios and archived difftest. [spptest](spptest/)
contains the native scenario projection of that matrix. The
[verification report](../evidence/spptest.md) records the per-program
result and links to the case-by-case omissions.

To repeat the run, use JDK 25, a Basic CLI with `spp test` support, an
installed Basic Maven dependency cache, and Maven on PATH. Set
`BASIC_CLI_JAR` to an absolute path. If using an offline Maven cache,
set `MAVEN_OPTS` to its path via `-Dmaven.repo.local` and
`MAVEN_ARGS=-o`.

```sh
CARDEMO_SPPT_RESULTS="$PWD/.pilot-scratch/native-results" \
  "$HOME/sppj/heavy.sh" -- tools/run-spptest.sh tests/spptest
```

The script stages a temporary test APP and Maven project, runs Basic, and
removes the generated project. It copies Surefire XML to
`CARDEMO_SPPT_RESULTS` when specified. Use a fresh results directory for a
full run. Basic filters such as `--file COCRDSLC-01.spptest` apply to the
staged project.

To regenerate the suite files, provide the same Basic CLI for the normal
candidate build and point `CARDEMO_SDK_M2` at the SDK dependencies. The
captures and suite files can be rebuilt with the checked-in synthetic cases
and archived oracle fingerprints.

```sh
"$HOME/sppj/heavy.sh" -- tools/build-spp.sh
"$HOME/sppj/heavy.sh" -- python3 tools/capture_spptest.py .pilot-scratch/captures
python3 tools/export_spptest.py .pilot-scratch/captures \
  .pilot-scratch/exported-suites .pilot-scratch/spptest-inventory.json
CARDEMO_SPPT_RESULTS="$PWD/.pilot-scratch/exported-results" \
  "$HOME/sppj/heavy.sh" -- tools/run-spptest.sh .pilot-scratch/exported-suites
python3 tools/report_spptest.py .pilot-scratch/spptest-inventory.json \
  .pilot-scratch/exported-suites .pilot-scratch/spptest-results.json \
  .pilot-scratch/exported-results
```
