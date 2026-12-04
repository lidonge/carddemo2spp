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


def compare_browse(executable, name, fixture, steps, scenarios):
    seed_types(fixture)
    oracle_state = None
    candidate_state = None
    candidate_rows = fixture
    results = []
    for index, step in enumerate(steps):
        legacy, oracle_state = legacy_browse(executable, step, oracle_state)
        candidate, candidate_state, candidate_rows = candidate_browse(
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
    parser.add_argument("program", choices=("COTRTLIC",))
    parser.add_argument("oracle", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--case", action="append")
    args = parser.parse_args()
    if not os.environ.get("PGHOST", "").startswith("/"):
        parser.error("the oracle must use the isolated PostgreSQL Unix socket")
    with Scenarios() as scenarios:
        results = [compare_browse(args.oracle, name, fixture, steps, scenarios)
                   for name, fixture, steps in browse_cases()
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
