"""Compare the public Db2 programs' business responses and persisted after-images."""
import argparse
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess

from candidate import Scenarios
from authorization_fraud import (
    CENT_FIELDS, FIELDS as FRAUD_FIELDS, candidate_fraud, cents_text,
    fields_for_database, legacy_fraud, read_row as read_fraud_row,
)
from transaction_type_browse import candidate_browse, legacy_browse
from transaction_type_maintenance import candidate_maintenance, legacy_maintenance
from transaction_type_batch import RECORD_SIZE, candidate_batch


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


def fraud_input(**changes):
    step = {
        "originalDate": 20261205, "complementedTime": 999999999 - 43554123, "cicsDate": 20261204,
        "cardNumber": "1234567890123456", "authorizationType": "BANK", "expiry": "2706",
        "messageType": "000100", "messageSource": "CORE", "authorizationId": "123456",
        "responseCode": "00", "responseReason": "0000", "processingCode": "006600",
        "amountCents": -1356, "approvedCents": 123, "categoryCode": "0001", "countryCode": "USA",
        "posMode": 1, "merchantId": "M01", "merchantName": "Demo Merchant", "merchantCity": "Demo City",
        "merchantState": "ZZ", "merchantZip": "01234", "transactionId": "DEMO", "matchStatus": "P",
        "fraudAction": "F", "accountId": 12345678901, "customerId": 123456789,
    }
    return step | changes


def fraud_cases():
    no_rows = {"rows": []}
    yield "insert-then-update", no_rows, [
        fraud_input(), fraud_input(fraudAction="R", merchantName="Must remain original", amountCents=99),
    ]
    yield "remove-missing", no_rows, [fraud_input(fraudAction="R")]
    yield "unrecognized-action", no_rows, [fraud_input(fraudAction="Q")]
    yield "blank-action", no_rows, [fraud_input(fraudAction=" ")]
    yield "separate-identities", no_rows, [
        fraud_input(), fraud_input(complementedTime=956445875),
        fraud_input(cardNumber="1234567890123457"), fraud_input(originalDate=20261206),
    ]
    yield "timestamp-bounds", no_rows, [
        fraud_input(originalDate=20000229, complementedTime=999999999),
        fraud_input(originalDate=20991231, complementedTime=999999999 - 235959999),
        fraud_input(originalDate=20260230), fraud_input(complementedTime=999999999 - 250000000),
        fraud_input(complementedTime=999999999 - 5960000),
    ]
    yield "full-width-values", no_rows, [
        fraud_input(amountCents=999999999999, approvedCents=-999999999999, accountId=99999999999,
                    customerId=999999999, posMode=99, merchantName="O'Brien's Sample Store"),
    ]
    yield "insert-failure", {"rows": [], "rejectType": True}, [
        fraud_input(authorizationType="FAIL"),
        fraud_input(fraudAction="R"),
    ]
    yield "update-failure", {"rows": [], "rejectUpdate": True}, [
        fraud_input(), fraud_input(fraudAction="X"),
        fraud_input(fraudAction="R"),
    ]
    stale = fields_for_database(fraud_input()) | {"authorizationKey": 20261205043554123, "reportDate": 20250102}
    yield "old-report-date", {"rows": [stale]}, [
        fraud_input(fraudAction="R", merchantName="Replacement"),
    ]
    rng = random.Random(29)
    for i in range(20):
        time = rng.randrange(24) * 10_000_000 + rng.randrange(60) * 100_000 + rng.randrange(60) * 1000 + rng.randrange(1000)
        inserted = fraud_input(complementedTime=999999999 - time, transactionId=f"TX{i:04}",
                               amountCents=rng.randrange(-10000000, 10000000), approvedCents=rng.randrange(10000000))
        yield f"generated-{i:02}", no_rows, [inserted, inserted | {"fraudAction": "R", "matchStatus": "M"}]


def seed_fraud(fixture):
    pg("""
        TRUNCATE carddemo.authfrds;
        ALTER TABLE carddemo.authfrds DROP CONSTRAINT IF EXISTS fixture_fraud_type;
        DROP TRIGGER IF EXISTS fixture_fraud_reject ON carddemo.authfrds;
    """)
    for row in fixture["rows"]:
        cols = [column for _, _, _, column in FRAUD_FIELDS] + ["auth_ts", "fraud_rpt_date"]
        values = [sql_literal(cents_text(row[field]) if field in CENT_FIELDS else str(row[field]))
                  for field, _, _, _ in FRAUD_FIELDS]
        values.extend([f"to_timestamp('{row['authorizationKey']}', 'YYYYMMDDHH24MISSMS')",
                       f"to_date('{row['reportDate']}', 'YYYYMMDD')"])
        pg(f"INSERT INTO carddemo.authfrds ({','.join(cols)}) VALUES ({','.join(values)});")
    if fixture.get("rejectType"):
        pg("ALTER TABLE carddemo.authfrds ADD CONSTRAINT fixture_fraud_type CHECK (auth_type <> 'FAIL');")
    if fixture.get("rejectUpdate"):
        pg("""
            CREATE OR REPLACE FUNCTION carddemo.fixture_fraud_reject() RETURNS trigger AS $$
            BEGIN
                IF NEW.auth_fraud = 'X' THEN
                    RAISE EXCEPTION 'synthetic update rejected' USING ERRCODE = '23514';
                END IF;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            CREATE TRIGGER fixture_fraud_reject BEFORE UPDATE ON carddemo.authfrds
                FOR EACH ROW EXECUTE PROCEDURE carddemo.fixture_fraud_reject();
        """)


def read_fraud():
    fields = ", ".join(column for _, _, _, column in FRAUD_FIELDS)
    values = pg(f"""
        SELECT coalesce(json_agg(data ORDER BY card_num, auth_ts), '[]')
        FROM (SELECT {fields}, to_char(auth_ts, 'YYYYMMDDHH24MISSMS') AS auth_ts,
                     to_char(fraud_rpt_date, 'YYYYMMDD') AS fraud_rpt_date
              FROM carddemo.authfrds) data;
    """)
    return [read_fraud_row(record) for record in json.loads(values, parse_float=Decimal)]


def compare_fraud(executable, name, fixture, steps, scenarios):
    seed_fraud(fixture)
    database_date = int(pg("SELECT to_char(CURRENT_DATE, 'YYYYMMDD');"))
    results = []
    for index, step in enumerate(steps):
        legacy = legacy_fraud(executable, step)
        candidate, candidate_rows = candidate_fraud(scenarios, step, fixture, index == 0, database_date)
        legacy["database"] = read_fraud()
        candidate["database"] = candidate_rows
        # The oracle and candidate share the synthetic date input for the DB clock.
        # Remove today's date only from the deterministic report's fingerprint.
        fingerprint = legacy | {"database": [
            row | {"reportDate": "database-current-date" if row["reportDate"] == database_date else row["reportDate"]}
            for row in legacy["database"]
        ]}
        results.append({
            "step": f"Report {index + 1}",
            "sha256": hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest(),
            "differences": {field: {"oracle": value, "spp": candidate[field]}
                            for field, value in legacy.items() if value != candidate[field]},
        })
    return {"case": name, "steps": results}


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


def batch_record(action, code, description=""):
    return f"{action:1}{code:2}{description:50}"[:RECORD_SIZE]


def batch_fixture(codes, categories=()):
    return {"types": [{"code": code, "description": f"Seed type {code}"} for code in codes],
            "categories": [{"code": code, "category": f"{n:04}", "description": f"Seed category {code}/{n}"}
                           for code, n in categories]}


def batch_cases():
    seeded = batch_fixture(("01", "02", "03", "04"), (("02", 1), ("02", 2), ("04", 1)))
    r = batch_record
    yield "empty_file", seeded, []
    yield "add_new", seeded, [r("A", "10", "Purchase return")]
    yield "add_duplicate", seeded, [r("A", "01", "Duplicate of a seeded type")]
    yield "update_existing", seeded, [r("U", "03", "Renamed type")]
    yield "update_same_text", seeded, [r("U", "01", "Seed type 01")]
    yield "update_missing", seeded, [r("U", "77", "Nobody home")]
    yield "update_with_categories", seeded, [r("U", "02", "Parent keeps its categories")]
    yield "delete_existing", seeded, [r("D", "03")]
    yield "delete_missing", seeded, [r("D", "88")]
    yield "delete_with_categories", seeded, [r("D", "02")]
    yield "comment_line", seeded, [r("*", "01", "D 01 would delete")]
    yield "lowercase_action", seeded, [r("a", "11", "Lowercase add")]
    yield "blank_action", seeded, [r(" ", "11", "Blank action")]
    yield "digit_action", seeded, [r("1", "11", "Digit action")]
    yield "invalid_then_not_found", seeded, [r("X", "11"), r("D", "99")]
    yield "sqlcode_then_invalid", seeded, [r("A", "01", "dup"), r("?", "01")]
    yield "sqlcode_then_not_found", seeded, [r("D", "04"), r("U", "98", "x")]
    yield "not_found_then_sqlcode", seeded, [r("U", "98", "x"), r("A", "02", "dup")]
    yield "add_update_delete", seeded, [r("A", "20", "Fresh"), r("U", "20", "Fresher"), r("D", "20")]
    yield "delete_then_add", seeded, [r("D", "01"), r("A", "01", "Reborn")]
    yield "add_twice", seeded, [r("A", "21", "First"), r("A", "21", "Second")]
    yield "success_after_failure", seeded, [r("Z", "00"), r("A", "22", "Still processed")]
    yield "empty_table", batch_fixture(()), [r("U", "01", "x"), r("D", "01"), r("A", "01", "First type")]
    yield "full_width_description", seeded, [r("A", "23", "D" * 50), r("U", "01", "0123456789" * 5)]
    yield "blank_description", seeded, [r("A", "24", ""), r("U", "03", "")]
    yield "punctuation_description", seeded, [r("A", "25", "Fee - late/overlimit (50%)")]
    yield "comment_only_file", seeded, [r("*", "", "header comment"), r("*", "  ", "")]
    yield "spaces_in_code", seeded, [r("A", " 7", "Leading space code"), r("D", " 7")]
    rng = random.Random(29192)
    for index in range(56):
        codes = sorted(rng.sample([f"{n:02}" for n in range(1, 13)], rng.randint(0, 6)))
        categories = [(code, n) for code in codes if rng.random() < 0.4 for n in range(1, rng.randint(2, 3))]
        records = []
        for _ in range(rng.randint(1, 12)):
            action = rng.choice("AAAUUUDDD*xA ")
            text = "".join(rng.choice("ABCDEFGHIJ abcdefghij0123456789-") for _ in range(rng.randint(0, 50)))
            records.append(r(action, f"{rng.randint(1, 14):02}", text))
        yield f"generated_{index:03d}", batch_fixture(codes, categories), records


def legacy_batch(executable, records):
    work = Path(os.environ["TMPDIR"]) / "batch"
    work.mkdir(exist_ok=True)
    (work / "INPFILE").write_bytes("".join(records).encode("latin-1"))
    job = subprocess.run([executable], cwd=work, env=os.environ | {"DD_INPFILE": str(work / "INPFILE")},
                         capture_output=True, timeout=60)
    assert not job.stderr, job.stderr
    return {"exit": job.returncode, "display": job.stdout.decode("latin-1")}


def compare_batch(executable, name, fixture, records, scenarios):
    seed_types(fixture)
    legacy = legacy_batch(executable, records)
    legacy["database"] = read_types()
    candidate = candidate_batch(scenarios, fixture, records)
    if not records:  # nothing reached the candidate service; the seeded table is unchanged
        candidate["database"] = fixture
    return {"case": name, "steps": [{
        "step": f"{len(records)} records",
        "sha256": hashlib.sha256(json.dumps(legacy, sort_keys=True).encode()).hexdigest(),
        "differences": {field: {"oracle": value, "spp": candidate[field]}
                        for field, value in legacy.items() if value != candidate[field]},
    }]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=("COTRTLIC", "COTRTUPC", "COPAUS2C", "COBTUPDT"))
    parser.add_argument("oracle", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--case", action="append")
    args = parser.parse_args()
    if not os.environ.get("PGHOST", "").startswith("/"):
        parser.error("the oracle must use the isolated PostgreSQL Unix socket")
    with Scenarios() as scenarios:
        if args.program == "COBTUPDT":
            results = [compare_batch(args.oracle, name, fixture, records, scenarios)
                       for name, fixture, records in batch_cases() if not args.case or name in args.case]
        elif args.program == "COPAUS2C":
            results = [compare_fraud(args.oracle, name, fixture, steps, scenarios)
                       for name, fixture, steps in fraud_cases() if not args.case or name in args.case]
        else:
            cases, oracle, migrated = ((browse_cases, legacy_browse, candidate_browse) if args.program == "COTRTLIC"
                                       else (maintenance_cases, legacy_maintenance, candidate_maintenance))
            results = [compare_types(args.oracle, name, fixture, steps, scenarios, oracle, migrated)
                       for name, fixture, steps in cases() if not args.case or name in args.case]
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
