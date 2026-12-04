"""Derive paragraph-level CardDemo SPEC → S++ pairs from reviewed mappings."""
import argparse
import csv
import json
from pathlib import Path
import re
import subprocess

from oracle import ROOT

SOURCE_PREFIX = (
    "https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/"
    "59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/"
)
TARGET_COMMIT = "deb99a30496c66127261f34e6755cbd1b05cc6f6"
TEST_COMMIT = "c19461a4ee2afe7277cfc016ee22acbf1eeca123"
DECLARATION = re.compile(
    r"^(?:(?:Role|Entity|Contract|Enum|role|entity|contract|enum) (\w+)[^\n{]*"
    r"\{(?:[^{}\n]*\}|[\s\S]*?^\})|const \w+ (\w+)\s*=\s*[^\n]+;)",
    re.M,
)


def git_show(revision, path, root=ROOT):
    return subprocess.check_output(["git", "-C", str(root), "show", f"{revision}:{path}"], text=True)


def parents_from(directory):
    parents = {}
    for path in sorted(directory.glob("*.jsonl")):
        for line in path.read_text().splitlines():
            parent = json.loads(line)
            prefix, program, _ = parent["id"].split("/", 2)
            if prefix != "carddemo" or program in parents:
                raise ValueError(f"Unexpected or duplicate CardDemo parent in {path.name}")
            parents[program] = parent
    return parents


def read_native_tests():
    tests = {}
    for path in sorted((ROOT / "tests/spptest").glob("*.spptest")):
        program = path.stem.split("-")[0]
        source = path.read_text()
        blocks = list(re.finditer(r'^test ("(?:[^"\\]|\\.)*") scenario (\w+) \{', source, re.M))
        for index, block in enumerate(blocks):
            label = json.loads(block[1])
            end = blocks[index + 1].start() if index + 1 < len(blocks) else len(source)
            scenarios = {block[2]} | set(re.findall(r"^    request (\w+) \{", source[block.end():end], re.M))
            tests[program, label] = (str(path.relative_to(ROOT)), scenarios)
    return tests


def resolve_tests(row, native, tests):
    case_ids = row["cases"].split(",")
    program, scenario = row["program"], row["scenario"]
    difftest_on_disk = json.loads((ROOT / f"evidence/{program}-difftest.json").read_text())
    archive = {result["case"]: result for result in difftest_on_disk}
    result = {}
    for name in case_ids:
        record = archive[name]
        if record.get("differences") or any(step["differences"] for step in record.get("steps", [])):
            raise ValueError(f"{program}/{name}: archived difftest differs")
        matches = []
        for label, status in native[program][name]["tests"].items():
            path, scenarios = tests[program, label]
            if status == "passed" and scenario in scenarios:
                matches.append({"file": path, "name": label, "scenario": scenario})
        if not matches:
            raise ValueError(f"{program}/{name}: no passing {scenario} native projection")
        result[name] = matches
    return result


def select_target(contents, targets):
    selected, locations, headers = [], [], []
    lines = contents.splitlines()
    for target in targets.split(","):
        name, _, span = target.partition("@")
        declaration = re.search(
            rf"(?m)^((?:atomic calculate|quantum update|(?:readonly )?Scenario serial) {name}\([\s\S]*?\) \{{)",
            contents,
        )
        if not declaration:
            raise ValueError(f"Cannot locate S++ declaration {name}")
        closing = re.search(r"(?m)^\}", contents[declaration.end():])
        declaration_start = contents.count("\n", 0, declaration.start()) + 1
        declaration_end = contents.count("\n", 0, declaration.end() + closing.start()) + 1
        last_column = None
        if span:
            start, end, last_column = re.fullmatch(r"(\d+)-(\d+)(?::(\d+))?", span).groups()
            start, end = int(start), int(end)
        else:
            start, end = declaration_start, declaration_end
        if not declaration_start <= start <= end <= declaration_end:
            raise ValueError(f"S++ excerpt {target} is outside its declaration")
        piece = lines[start - 1:end]
        if last_column:
            piece[-1] = piece[-1][:int(last_column)]
        selected.append("\n".join(piece))
        locations.append({"declaration": name, "lines": [start, end]})
        if last_column:
            locations[-1]["last_column"] = int(last_column)
        locals_used = []
        if span:
            for line in lines[declaration_start:start - 1]:
                definition = re.match(r"^\s+(?:long|int|String|boolean) (\w+) = .*;$", line)
                if definition and re.search(rf"\b{definition[1]}\b", selected[-1]):
                    locals_used.append("    " + line.strip())
        headers.append("\n".join([declaration[1], *locals_used,
                                  "    /* Complete the selected business section. */", "}"]))
    return "\n\n".join(selected) + "\n", locations, headers


def make_skeleton(declarations, target, headers):
    references = set(re.findall(r"\b\w+\b", target + "\n".join(headers)))
    seen = set()
    while pending := (references & declarations.keys()) - seen:
        seen.update(pending)
        for name in pending:
            references.update(re.findall(r"\b\w+\b", declarations[name]))
    definitions = [body for name, body in declarations.items() if name in seen]
    return "\n\n".join(["domain carddemo;", *definitions, *headers]) + "\n"


def make_record(row, parent, descriptor, implementations, declarations, native, tests, upstream):
    program = row["program"]
    source_path = parent["source_ref"].split("#")[0].removeprefix(SOURCE_PREFIX)
    if not source_path.startswith("app/") or not source_path.lower().endswith(".cbl"):
        raise ValueError(f"{program}: source must reference the pinned public AWS CardDemo program")
    source_start, source_end = int(row["source_start"]), int(row["source_end"])
    if upstream:
        source_pin = SOURCE_PREFIX.rstrip("/").rsplit("/", 1)[-1]
        source = git_show(source_pin, source_path, upstream)
        if not 1 <= source_start <= source_end <= len(source.splitlines()):
            raise ValueError(f"{program}: source range exceeds public program")
    source_ref = f"{SOURCE_PREFIX}{source_path}#L{source_start}-L{source_end}"
    target_file = descriptor["implementation"]
    target, locations, headers = select_target(implementations[target_file], row["target"])
    tests_that_cover = resolve_tests(row, native, tests)
    section = row["section"]
    slice_id = "paragraphs/" + re.sub(r"[^a-z0-9]+", "-", section.lower()).strip("-")
    if parent["review"]["label"] not in {"lead-corrected", "qwen-accepted"}:
        raise ValueError(f"{program}: unrecognized review label")
    return {
        "id": f"carddemo/{program}/{slice_id}",
        "spec": {
            "version": 1,
            "unit": {"name": f"{program}/{section}", "kind": "paragraph-group",
                     "language": "cobol", "file": Path(source_path).name},
            "purpose": None,
            "inputs": [{"name": "Business facts", "type_or_field": row["input"]}],
            "outputs": [{"name": "Business result", "type_or_field": row["output"]}],
            "rules": [{"when": "The enclosing flow enters this section", "then": row["purpose"]}],
            **dict.fromkeys(("branches", "errors", "quantum", "persistence", "calls", "invariants", "differences"), []),
            "evidence": {"entry": section,
                         "paragraphs": [{"name": section, "at": f"{Path(source_path).name}:{source_start}-{source_end}",
                                         "roles": [], "performs": [], "calls": []}],
                         "errors": [], "callees": [], "segments": []},
        },
        "skeleton": make_skeleton(declarations, target, headers),
        "target_spp": target,
        "source_ref": source_ref,
        "target_ref": f"{TARGET_COMMIT}:{target_file}",
        "slice": slice_id,
        "verified": True,
        "verification": {
            "cases": len(tests_that_cover),
            "differences": 0,
            "oracle": parent["verification"]["oracle"],
            "report": descriptor["difftest"],
            "program_spec": descriptor["spec"],
            "native_results": f"{TEST_COMMIT}:evidence/spptest-results.json",
            "tests_that_cover": tests_that_cover,
            "target_locations": locations,
        },
        "review": parent["review"] | {"label_scope": "inherited from the enclosing reviewed program pair"},
        "license": parent["license"],
        "attribution": parent["attribution"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program_pairs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--upstream", type=Path, help="read-only checkout with the pinned public CardDemo commit")
    args = parser.parse_args()
    parents = parents_from(args.program_pairs)
    descriptors = json.loads((ROOT / "tests/programs.json").read_text())
    native = json.loads((ROOT / "evidence/spptest-results.json").read_text())["cases"]
    tests = read_native_tests()
    implementations = {path: git_show(TARGET_COMMIT, path)
                       for path in sorted({entry["implementation"] for entry in descriptors.values()})}
    declarations = {next(name for name in match.groups() if name): match[0]
                    for source in implementations.values() for match in DECLARATION.finditer(source)}
    with (ROOT / "training/carddemo-paragraphs.tsv").open() as file:
        mappings = list(csv.DictReader(file, delimiter="\t"))
    records = []
    for row in mappings:
        program = row["program"]
        records.append(make_record(row, parents[program], descriptors[program],
                                   implementations, declarations, native, tests, args.upstream))
    if len({record["id"] for record in records}) != len(records):
        raise ValueError("Duplicate paragraph ID")
    programs = {row["program"] for row in mappings}
    if programs != descriptors.keys():
        raise ValueError("Paragraph mappings do not cover the converted programs")
    args.output.mkdir(parents=True, exist_ok=True)
    content = "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)
    (args.output / "pairs.jsonl").write_text(content)
    print(f"{len(records)} pairs across {len(programs)} programs")


if __name__ == "__main__":
    main()
