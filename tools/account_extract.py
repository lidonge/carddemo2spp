"""APP file adapter for the three CBACT01C record layouts."""

from oracle import pack

FIXED_HEAD = "id:11 active:1 balance:s12 limit:s12 cashLimit:s12 opened:10 expires:10 reissued:10 credit:s12"
ARRAY_BALANCE = "balance:s12"
VARIABLE_SHORT = "id:11 active:1"
VARIABLE_LONG = "id:11 balance:s12 limit:s12 year:4"
FIXED_LENGTHS = {"OUTFILE": 107, "ARRYFILE": 110}


def packed_amount(cents):
    sign = "d" if cents < 0 else "c"
    return bytes.fromhex(f"{abs(cents):013d}{sign}")


def variable_record(payload):
    return len(payload).to_bytes(2, "big") + bytes(2) + payload


def count_variable_records(content):
    count, offset = 0, 0
    while offset < len(content):
        size = int.from_bytes(content[offset:offset + 2], "big")
        if size not in (12, 39) or offset + 4 + size > len(content):
            raise ValueError(f"Invalid CBACT01C record at byte {offset}")
        offset += 4 + size
        count += 1
    return count


def extract_accounts(case, scenarios):
    if case.get("missing_account_file"):
        return dict(exit=99, abend="AccountOpen")

    fixed, arrays, variable = bytearray(), bytearray(), bytearray()
    retained_debit = 0
    for account in sorted(case["accounts"], key=lambda row: row["id"]):
        plan = scenarios.run("extractAccount",
                             accountExtractFacts=dict(balance=account["balance"], cycleDebit=account["debit"]),
                             accountExtractPlan=dict(retainedDebit=retained_debit))["accountExtractPlan"]
        retained_debit = plan["retainedDebit"]
        date = account.get("reissued", "").ljust(10)
        fixed.extend(pack(FIXED_HEAD, dict(account, reissued=date[:4] + date[5:7] + date[8:10])))
        # Unassigned FD bytes initially contain all zero bits, including the sign nibble.
        fixed.extend(packed_amount(retained_debit) if retained_debit else bytes(7))
        fixed.extend(pack("group:10", account))

        arrays.extend(pack("id:11", account))
        occurrences = [(plan[f"{slot}Balance"], plan[f"{slot}Debit"]) for slot in ("first", "second", "third")]
        occurrences.extend([(plan["emptyAmount"], plan["emptyAmount"])] * 2)
        for balance, debit in occurrences:
            arrays.extend(pack(ARRAY_BALANCE, dict(balance=balance)))
            arrays.extend(packed_amount(debit))
        arrays.extend(b" " * 4)

        variable.extend(variable_record(pack(VARIABLE_SHORT, account)))
        variable.extend(variable_record(pack(VARIABLE_LONG, dict(account, year=date[:4]))))
    return dict(exit=0, abend=None, OUTFILE=bytes(fixed), ARRYFILE=bytes(arrays), VBRCFILE=bytes(variable))
