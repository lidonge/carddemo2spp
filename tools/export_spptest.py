"""Export the native scenario portion of fingerprint-checked CardDemo cases."""
import argparse
from base64 import urlsafe_b64encode
from itertools import islice
import json
from pathlib import Path
import re

from oracle import ROOT

TABLES = {
    "PostingFacts": ("positionId",),
    "PostingLegs": ("positionId",),
    "InterestClose": ("positionId",),
    "InterestLegs": ("positionId",),
    "BillPaymentAccount": ("positionId",),
    "BillPaymentLeg": ("positionId",),
    "CardMasterRow": ("card",),
    "CardAccountUpdateRow": ("id",),
    "CardCustomerUpdateRow": ("customer",),
    "CardJournalRow": ("id",),
    "UserSecurityRow": ("userId",),
    "TransactionTypeRow": ("code",),
    "TransactionTypeCategory": ("typeCode", "categoryCode"),
    "AuthorizationFraudRow": ("cardNumber", "authorizationKey"),
}
FIXTURES = {
    "card_master_fixture": (("CardMasterRow", "rows"),),
    "account_update_fixture": (("CardAccountUpdateRow", "accounts"), ("CardCustomerUpdateRow", "customers")),
    "journal_fixture": (("CardJournalRow", "rows"),),
    "user_security_fixture": (("UserSecurityRow", "rows"),),
    "transaction_type_fixture": (("TransactionTypeRow", "types"), ("TransactionTypeCategory", "categories")),
    "authorization_fraud_fixture": (("AuthorizationFraudRow", "rows"),),
}
RESULT_FIXTURES = {key: re.sub(r"_([a-z])", lambda m: m[1].upper(), key) for key in FIXTURES}
FAULTS = ("failWrite", "failUpdate", "failDelete", "rejectType", "rejectUpdate")
HEADER = 'domain carddemo;\napplication cardDemo;\ndatasource "carddemo.spptest.url";\n\n'
MAX_CALLS = 12


def scalar(value):
    return json.dumps(value, ensure_ascii=False)


def literal(value, depth):
    if isinstance(value, dict) and value:
        indent = "    " * (depth + 1)
        fields = [f"{key} = {literal(item, depth + 1)};" for key, item in value.items()]
        return "{\n" + indent + ("\n" + indent).join(fields) + "\n" + "    " * depth + "}"
    if isinstance(value, list):
        return "[" + ", ".join(literal(item, depth) for item in value) + "]"
    return scalar(value)


def fixture_rows(kind, fixture, *, seed=False):
    for entity, name in FIXTURES[kind]:
        rows = fixture if isinstance(fixture, list) else fixture[name]
        for row in rows:
            if entity == "TransactionTypeCategory":
                row = {"typeCode": row["code"], "categoryCode": row["category"], "description": row["description"]}
            if seed and entity == "CardMasterRow":
                row = {"cvv": "000", "foldedName": "", "expiryKey": ""} | row
            yield entity, row


def row_key(entity, row):
    parts = [str(row[field]) for field in TABLES[entity]]
    if len(parts) == 1:
        return parts[0]
    return "spp-composite:" + ".".join(urlsafe_b64encode(part.encode()).decode().rstrip("=") for part in parts)


def setup_fixture(kind, fixture):
    for entity, row in fixture_rows(kind, fixture, seed=True):
        yield f"    given {entity} {scalar(row_key(entity, row))} {literal(row, 1)};"


def assertions(path, result, original):
    if isinstance(result, dict):
        old = original if isinstance(original, dict) else {}
        for field, value in result.items():
            if field != "resultInfo":
                yield from assertions(f"{path}.{field}", value, old.get(field))
    elif isinstance(result, list):
        if result == original:
            return
        yield f"    expect {path}.size == {len(result)};"
        for index, value in enumerate(result):
            yield from assertions(f"{path}[{index}]", value, None)
    elif result != original:
        yield f"    expect {path} == {scalar(result)};"


def test_block(name, calls):
    lines = [f'test {scalar(name)} scenario {calls[0]["scenario"]} {{']
    given_positions = set()
    for call in calls:
        for participant, row in call["inputs"].items():
            if not isinstance(row, dict) or "positionId" not in row:
                continue
            entity = participant[0].upper() + participant[1:]
            if entity not in TABLES:
                continue
            key = row_key(entity, row)
            if (entity, key) not in given_positions:
                lines.append(f"    given {entity} {scalar(key)} {literal(row, 1)};")
                given_positions.add((entity, key))
    for index, call in enumerate(calls):
        scenario, inputs, result = call["scenario"], call["inputs"], call["result"]
        request = {key: value for key, value in inputs.items() if key not in FIXTURES}
        for kind in sorted(key for key in FIXTURES if inputs.get(key) is not None):
            lines.extend(setup_fixture(kind, inputs[kind]))
        request_head = "request" if scenario == calls[0]["scenario"] else f"request {scenario}"
        lines.extend((f"    {request_head} {literal(request, 1)};", "    expect accepted;"))
        for field, value in result.items():
            if field not in RESULT_FIXTURES.values():
                original = request.get(field)
                # A save step may deliberately preserve the plan from validation.
                if scenario == "saveCardAccountUpdate" and field == "accountUpdatePlan":
                    original = {key: item for key, item in (original or {}).items() if key != "outcome"}
                lines.extend(assertions(f"reply.{field}", value, original))
        for kind, field in RESULT_FIXTURES.items():
            if field not in result:
                continue
            prior = inputs.get(kind)
            seeded = prior is not None
            if prior is None and index:
                prior = calls[index - 1]["result"].get(field)
            before = {(entity, row_key(entity, row)): row for entity, row in fixture_rows(kind, prior or [], seed=seeded)}
            for entity, row in fixture_rows(kind, result[field]):
                key = row_key(entity, row)
                prior_row = before.get((entity, key), {})
                lines.extend(assertions(f"{entity} {scalar(key)}", row, prior_row))
    return "\n".join((*lines, "}", ""))


def fault(call):
    for kind in sorted(FIXTURES.keys() & call["inputs"].keys()):
        value = call["inputs"][kind]
        if isinstance(value, dict):
            for name in FAULTS:
                setting = value.get(name)
                if setting is True or (isinstance(setting, str) and setting.strip()):
                    return f"fixture injects database fault {name}={setting}"
    return None


def groups(calls):
    """Keep Db2 sequences intact and bound the size of generated batch methods."""
    if any(key in calls[0]["inputs"] for key in ("transaction_type_fixture", "authorization_fraud_fixture")):
        yield calls
        return
    current = []
    for call in calls:
        has_fixture = bool(FIXTURES.keys() & call["inputs"].keys())
        if current and (has_fixture or len(current) == MAX_CALLS):
            yield current
            current = []
        current.append(call)
    if current:
        yield current


def export_program(program, rows, output):
    inventory = {}
    blocks = []
    for row in rows:
        name, calls = row["case"], row["calls"]
        entry = {"tests": [], "omitted": []}
        inventory[name] = entry
        if not calls:
            entry["omitted"].append("adapter completes without invoking an S++ scenario")
            continue
        for index, group in enumerate(groups(calls), start=1):
            if reason := next((reason for call in group if (reason := fault(call))), None):
                entry["omitted"].append(reason)
                continue
            label = name if index == 1 else f"{name}/part-{index}"
            block = test_block(label, group)
            if "    expect reply." not in block and not re.search(r"(?m)^    expect [A-Z]", block):
                entry["omitted"].append("no observed scenario reply or stored field for this call group")
                continue
            entry["tests"].append(label)
            blocks.append((label, block))
    iterator = iter(blocks)
    for chunk in range(1, len(blocks) + 1):
        batch = list(islice(iterator, 35))
        if not batch:
            break
        file = f"{program}-{chunk:02}.spptest"
        (output / file).write_text(HEADER + "\n".join(block for _, block in batch))
    return inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--program", action="append", help="export only these programs (default: all)")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    programs = json.loads((ROOT / "tests/programs.json").read_text())
    inventory = {}
    for program, descriptor in programs.items():
        if args.program and program not in args.program:
            continue
        rows = json.loads((args.captures / f"{program}.json").read_text())
        if len(rows) != descriptor["cases"]:
            raise ValueError(f"{program}: fixture case count differs from descriptor")
        scenarios = {call["scenario"] for row in rows for call in row["calls"]}
        if scenarios != set(descriptor["scenarios"]):
            raise ValueError(f"{program}: scenario inventory differs from descriptor")
        inventory[program] = export_program(program, rows, args.output)
    args.inventory.write_text(json.dumps(inventory, indent=2) + "\n")


if __name__ == "__main__":
    main()
