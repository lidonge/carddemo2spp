# CardDemo Round K paragraph pairs

The local Qwen Round K dataset contains **43 pairs across all 34 converted
programs** at `~/sppj/lora-data/carddemo-pairs/paragraphs/pairs.jsonl`.
The dataset SHA-256 is
`e4bafc06dcf7466e920a91b2af1eba2db8332f92433122b3263eb9025e821aa8`.

Each [reviewed mapping](../training/carddemo-paragraphs.tsv) identifies a
public source paragraph or business section and its corresponding S++
declaration or fragment. Shared business sections can span adjacent
paragraphs. A named case covers the relevant business path in the
archived difftest and has a passing native scenario projection. The 150
pair-to-case references describe scenario coverage selected by review.
The reports record no independent atomic-unit coverage measurement.

Each record contains the structured SPEC, S++ skeleton and exact target
excerpts from `deb99a3`. COBOL provenance consists of the public source
reference and line numbers. The records carry the named difftest and
`.spptest` evidence, license, attribution and inherited draft review
metadata. All 43 carry the `lead-corrected` program-level label. All
43 SPEC cards rendered with the installed Leadkit.

To repeat the export with the local program pairs as metadata input, use
a fresh output directory. Supply the optional public checkout to verify
the pinned source references.

```sh
python3 tools/export_paragraph_pairs.py \
  "$HOME/sppj/lora-data/carddemo-pairs" .pilot-scratch/paragraph-export \
  --upstream /path/to/public-carddemo
```
