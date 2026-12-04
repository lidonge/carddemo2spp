"""Physical CVEXPORT layout shared by the two branch migration jobs."""

from oracle import MIGRATION_INPUTS, MIGRATION_RECORD_SIZE, fields, pack

WIRE_TYPES = dict(Customer="C", Account="A", CrossReference="X", Transaction="T", Card="D")
BRANCH = b"0001"
REGION = b"NORTH"
EXPORT_NUMERICS = {
    "Customer": {"customer": ("binary", 4), "fico": ("packed", 2)},
    "Account": {"balance": ("packed", 7), "cashLimit": ("packed", 7), "debit": ("binary", 8)},
    "CrossReference": {"account": ("binary", 8)},
    "Transaction": {"amount": ("packed", 6), "merchant": ("binary", 4)},
    "Card": {"account": ("binary", 8), "cvv": ("binary", 2)},
}


def export_fields(dataset):
    layout = MIGRATION_INPUTS[dataset][2]
    numerics = EXPORT_NUMERICS[dataset]
    for field, kind, width in fields(layout):
        if field != "filler":
            encoding, size = numerics.get(field, ("display", width))
            yield field, kind, width, encoding, size


def export_record(dataset, row, sequence, timestamp):
    data = []
    for field, kind, width, encoding, size in export_fields(dataset):
        if encoding == "display":
            shape = str(width) if kind == "x" else f"{kind}{width}"
            data.append(pack(f"{field}:{shape}", row))
        else:
            value = int(row.get(field, 0))
            if encoding == "binary":
                data.append(value.to_bytes(size, "big", signed=kind == "s"))
            else:
                sign = "d" if value < 0 else "c" if kind == "s" else "f"
                data.append(bytes.fromhex(f"{abs(value):0{size * 2 - 1}d}{sign}"))
    header = WIRE_TYPES[dataset].encode("ascii") + timestamp.ljust(26)
    header += sequence.to_bytes(4, "big") + BRANCH + REGION
    return (header + b"".join(data)).ljust(MIGRATION_RECORD_SIZE)
