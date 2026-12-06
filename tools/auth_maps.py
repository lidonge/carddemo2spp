"""BMS symbolic-map geometry for the authorization screens, parsed from the AWS copybooks."""
import re
from pathlib import Path

UPSTREAM = Path(__file__).resolve().parent.parent / ".pilot-scratch" / "upstream"
CPY = "app/app-authorization-ims-db2-mq/cpy-bms"


def _upstream():
    if UPSTREAM.exists():
        return UPSTREAM
    return Path.home() / "sppj/carddemo2spp/.pilot-scratch/upstream"


def layout(member):
    """Return {field name without the I suffix: (data offset, length)}; offsets are 0-based in the map."""
    fields, offset, pending = {}, 0, None
    for line in (_upstream() / CPY / f"{member}.cpy").read_text().splitlines():
        if line[6:7] == "*":
            continue
        text = line[6:72].strip()
        m = re.match(r"02\s+FILLER PIC X\((\d+)\)\.", text)
        if m and offset == 0:
            offset = int(m.group(1))
            continue
        m = re.match(r"02\s+(\w+)L\s+COMP\s+PIC\s+S9\(4\)\.", text)
        if m:
            pending = m.group(1)
            offset += 2 + 1 + 4  # length, flag/attribute and four extended-attribute bytes
            continue
        m = re.match(r"02\s+(\w+)I\s+PIC\s+X\((\d+)\)\.", text)
        if m and pending == m.group(1):
            fields[pending] = (offset, int(m.group(2)))
            offset += int(m.group(2))
            pending = None
    return fields


def typed(member, **values):
    """Translate {FIELD: text} into the offset:length keys the Java screen oracle accepts."""
    table = layout(member)
    return {f"{table[name][0]}:{table[name][1]}": text for name, text in values.items()}


def cursor_text(map_text, member, name):
    offset, length = layout(member)[name]
    return map_text[offset:offset + length]


if __name__ == "__main__":
    for member in ("COPAU00", "COPAU01"):
        table = layout(member)
        print(member, len(table), table.get("ACCTID"), table.get("SEL0001"), table.get("ERRMSG"))
