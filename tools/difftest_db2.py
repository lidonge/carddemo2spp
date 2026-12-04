"""Compare the public Db2 programs' business responses and persisted after-images."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess

from candidate import Scenarios
from transaction_type_browse import candidate_browse, legacy_browse
from transaction_type_maintenance import candidate_maintenance, legacy_maintenance


def pg(sql):
    return subprocess.check_output(
        ["psql", "-X", "-qAt", "-d", "postgres", "-v", "ON_ERROR_STOP=1"],
        input=sql, text=True,
    ).strip()


def sql_literal(value):
    return "'" + value.replace("'", "''") + "'"


def seed_types(fixture):
    pg("TRUNCATE carddemo.transaction_type_category, carddemo.transaction_type;")
    for table, fields in (("transaction_type", ("code", "description")),
                          ("transaction_type_category", ("code", "category", "description"))):
        rows = fixture["categories" if len(fields) == 3 else "types"]
        if rows:
            values = [f"({','.join(sql_literal(row[field]) for field in fields)})" for row in rows]
            pg(f"INSERT INTO carddemo.{table} VALUES {','.join(values)};")


def read_types():
    return {
        "types": json.loads(pg("""
            SELECT coalesce(json_agg(json_build_object('code', tr_type, 'description', tr_description)
                                     ORDER BY tr_type), '[]')
                FROM carddemo.transaction_type;""")),
        "categories": json.loads(pg("""
            SELECT coalesce(json_agg(json_build_object('code', trc_type_code,
                                                       'category', trc_type_category,
                                                       'description', trc_cat_data)
                                     ORDER BY trc_type_code, trc_type_category), '[]')
                FROM carddemo.transaction_type_category;""")),
    }


def types_fixture(count):
    return {"types": [{"code": f"{i:02}", "description": f"Synthetic {i}"} for i in range(11, 11 + count)],
            "categories": []}


def edit(slot, action, code, description=""):
    return {"edits": {slot: (action, code, description)}}


def request(command, **fields):
    return {"command": command, **fields}


def browse_cases():
    for count in (0, 1, 6, 7, 8, 14, 15, 30):
        yield f"browse-{count:02}-rows", types_fixture(count), [
            request(command) for command in ("Open", "Next", "Next", "Next", "Previous", "Previous", "Previous")
        ]
    for name, filters in {
        "type-hit": {"code": "12"},
        "type-miss": {"code": "02"},
        "zero-type": {"code": "00"},
        "invalid-type": {"code": "x1"},
        "description-prefix": {"description": "Synthetic 1"},
        "case-sensitive": {"description": "synthetic"},
        "wildcard": {"description": "Syn%_ 1_"},
        "literal-regex": {"description": "(Synthetic)"},
        "type-desc-hit": {"code": "12", "description": "12"},
        "type-desc-miss": {"code": "12", "description": "11"},
    }.items():
        yield name, types_fixture(24), [request("Open"), request("Review", **filters),
                                        request("Next", **filters), request("Review")]
    for name, row_edits in {
        "update": {1: ("U", "11", "Changed contents")},
        "case-only": {1: ("U", "11", "synthetic 11")},
        "delete": {2: ("D", "12", "")},
        "delete-dependent": {2: ("D", "12", "")},
        "empty-update": {1: ("U", "11", "")},
        "invalid-description": {1: ("U", "11", "Not valid!") },
        "unknown-action": {1: ("X", "11", "")},
        "two-actions": {1: ("U", "11", "Changed"), 2: ("D", "12", "")},
        "delete-missing": {2: ("D", "99", "")},
        "update-missing": {2: ("U", "99", "Missing row")},
    }.items():
        fixture = types_fixture(16)
        if name == "delete-dependent":
            fixture["categories"] = [{"code": "12", "category": "0001", "description": "Synthetic reference"}]
        yield name, fixture, [request("Open"), request("Review", edits=row_edits),
                              request("Confirm", edits=row_edits)]
    yield "changed-confirmation", types_fixture(20), [
        request("Open"), request("Review", **edit(1, "U", "11", "First draft")),
        request("Confirm", **edit(2, "U", "12", "Different slot")),
        request("Confirm", code="12", **edit(2, "U", "12", "Different filter")),
    ]
    rng = random.Random(10)
    for index in range(16):
        count = rng.randint(1, 35)
        selected = rng.randint(1, min(count, 7))
        fields = edit(selected, rng.choice(("D", "U")), f"{10+selected:02}", f"New description {index}")
        yield f"generated-{index:02}", types_fixture(count), [
            request("Open"), request("Review", **fields), request("Confirm", **fields)
        ]


def maintenance_cases():
    for key in ("", "00", "A1", "*", " 3", "-1", "11", "22", "99"):
        yield f"lookup-{key.strip() or 'empty'}", types_fixture(16), [
            request("Open"), request("Submit", code=key)]
    for name, draft in (("update", "Changed name"), ("same-value", "synthetic 11"),
                        ("missing-description", ""), ("invalid-description", "Bad value!")):
        yield name, types_fixture(10), [
            request("Open"), request("Submit", code="11"), request("Submit", code="11", description=draft),
            request("ConfirmSave")]
    for name, category in (("delete", []), ("blocked-delete", [{"code": "11", "category": "0010",
                                                                "description": "Dependent fixture"}])):
        fixture = types_fixture(10)
        fixture["categories"] = category
        yield name, fixture, [request("Open"), request("Submit", code="11"), request("Delete"),
                              request("ConfirmDelete")]
    yield "create", types_fixture(10), [
        request("Open"), request("Submit", code="05"), request("Create"),
        request("Submit", code="05", description="Created type"), request("ConfirmSave")]
    yield "retry-missing", types_fixture(10), [
        request("Open"), request("Submit", code="05"), request("Submit", code="05"), request("Cancel")]
    yield "cancel-update", types_fixture(10), [
        request("Open"), request("Submit", code="11"), request("Submit", code="11", description="Changed"),
        request("Cancel")]
    yield "cancel-delete", types_fixture(10), [
        request("Open"), request("Submit", code="11"), request("Delete"), request("Cancel")]
    yield "cancel-create", types_fixture(10), [
        request("Open"), request("Submit", code="05"), request("Create"), request("Cancel")]
    yield "new-target-key", types_fixture(10), [
        request("Open"), request("Submit", code="11"), request("Submit", code="12", description="Changed"),
        request("ConfirmSave")]
    for i in range(12):
        code = f"{11 + i:02}"
        yield f"update-{code}", types_fixture(24), [
            request("Open"), request("Submit", code=code),
            request("Submit", code=code, description=f"Generated {i:02}"), request("ConfirmSave")]


def compare_types(executable, name, fixture, steps, scenarios, oracle, migrated):
    seed_types(fixture)
    oracle_state = None
    candidate_state = None
    candidate_rows = fixture
    results = []
    for index, step in enumerate(steps):
        legacy, oracle_state = oracle(executable, step, oracle_state)
        candidate, candidate_state, candidate_rows = migrated(
            scenarios, step, candidate_state, candidate_rows, seed=index == 0)
        legacy["database"] = read_types()
        candidate["database"] = candidate_rows
        differences = {field: {"oracle": value, "spp": candidate[field]}
                       for field, value in legacy.items() if value != candidate[field]}
        results.append({
            "step": step["command"],
            "sha256": hashlib.sha256(json.dumps(legacy, sort_keys=True).encode()).hexdigest(),
            "differences": differences,
        })
    return {"case": name, "steps": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=("COTRTLIC", "COTRTUPC"))
    parser.add_argument("oracle", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--case", action="append")
    args = parser.parse_args()
    if not os.environ.get("PGHOST", "").startswith("/"):
        parser.error("the oracle must use the isolated PostgreSQL Unix socket")
    cases, oracle, migrated = ((browse_cases, legacy_browse, candidate_browse) if args.program == "COTRTLIC"
                               else (maintenance_cases, legacy_maintenance, candidate_maintenance))
    with Scenarios() as scenarios:
        results = [compare_types(args.oracle, name, fixture, steps, scenarios, oracle, migrated)
                   for name, fixture, steps in cases()
                   if not args.case or name in args.case]
    if not results or (args.case and set(args.case) != {row["case"] for row in results}):
        parser.error("at least one named case was not found")
    args.report.write_text(json.dumps(results, indent=2) + "\n")
    diffs = [row["case"] for row in results if any(step["differences"] for step in row["steps"])]
    print(f"{args.program}: {len(results)} cases, {sum(len(row['steps']) for row in results)} calls, {len(diffs)} diffs")
    for name in diffs:
        print(f"  {name}")
    return bool(diffs)


if __name__ == "__main__":
    raise SystemExit(main())
