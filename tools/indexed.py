"""Build fixed-record loaders and dumpers using GnuCOBOL's own INDEXED runtime."""
from pathlib import Path
import sys

# Keep the file schema specific to each program's SELECT (the XREF AIX is used only by INTCALC).
SCHEMAS = {
    "account": (300, 11, None),
    "category": (50, 17, None),
    "group": (50, 16, None),
    "xref-post": (50, 16, None),
    "xref-interest": (50, 16, (25, 11)),
    "posted": (350, 16, None),
    "statement-transaction": (350, 32, None),
    "card": (150, 16, None),
    "security": (80, 8, None),
    "customer": (500, 9, None),
    "transaction-type": (60, 2, None),
    "transaction-category": (60, 6, None),
    "migration-export": (500, 4, None, 27),
}


def program(name, length, key, alternate, key_offset=0):
    prefix = f"    05 record-prefix pic x({key_offset})." if key_offset else ""
    alternate_key = "alternate record key is secondary-key" if alternate else ""
    if alternate:
        start, size = alternate
        rest = f"""    05 between-keys pic x({start - key}).
    05 secondary-key pic x({size}).
    05 record-tail pic x({length - start - size})."""
    else:
        rest = f"    05 record-tail pic x({length - key_offset - key})."
    return f"""identification division.
program-id. io-{name}.
environment division.
input-output section.
file-control.
    select raw-file assign to dynamic raw-path
        organization sequential file status raw-status.
    select keyed-file assign to dynamic keyed-path
        organization indexed access dynamic record key primary-key
        {alternate_key}
        file status keyed-status.
data division.
file section.
fd raw-file.
01 raw-record pic x({length}).
fd keyed-file.
01 keyed-record.
{prefix}
    05 primary-key pic x({key}).
{rest}
working-storage section.
01 raw-path pic x(4096).
01 keyed-path pic x(4096).
01 direction pic x(4).
01 raw-status pic xx.
01 keyed-status pic xx.
procedure division.
    accept direction from argument-value
    accept raw-path from argument-value
    accept keyed-path from argument-value
    evaluate direction
      when 'load'
        open input raw-file
        open output keyed-file
        perform check-status
        perform until raw-status = '10'
            read raw-file
            perform check-status
            if raw-status = '00'
                write keyed-record from raw-record
                perform check-status
            end-if
        end-perform
      when 'dump'
        open input keyed-file
        open output raw-file
        perform check-status
        perform until keyed-status = '10'
            read keyed-file next record
            perform check-status
            if keyed-status = '00'
                write raw-record from keyed-record
                perform check-status
            end-if
        end-perform
      when other
        move 2 to return-code
        stop run
    end-evaluate
    close raw-file keyed-file
    perform check-status
    goback.
check-status.
    if (raw-status not = '00' and raw-status not = '10')
       or (keyed-status not = '00' and keyed-status not = '10')
        display "{name} raw=" raw-status " indexed=" keyed-status upon syserr
        move 2 to return-code
        stop run
    end-if.
"""


if __name__ == "__main__":
    for name, schema in SCHEMAS.items():
        (Path(sys.argv[1]) / f"indexed-{name}.cob").write_text(program(name, *schema))
