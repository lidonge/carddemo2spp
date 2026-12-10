"""SYSIN boundary of the COBSWAIT wait utility: the legacy PARM text becomes the interval fact."""


def decode_parm(text):
    """ACCEPT keeps the first 8 characters of the SYSIN line, padded with spaces. The oracle runtime
    (GnuCOBOL 3.1.2) de-edits the alphanumeric MOVE to PIC 9(8) COMP: leading white space and one sign
    are skipped, spaces and commas between digits are ignored, the fraction after one decimal point is
    dropped, and any other character (or a second point) makes the value zero."""
    field = text.split("\n", 1)[0][:8].ljust(8).lstrip(" \t\v\f\r")
    if field[:1] in ("+", "-"):
        field = field[1:]
    whole, points = "", 0
    for char in field:
        if "0" <= char <= "9":
            whole += char if not points else ""
        elif char == ".":
            points += 1
            if points > 1:
                return 0
        elif char not in " ,\t\v\f\r":
            return 0
    return int(whole or "0")


def wait_job(case, scenarios):
    step = scenarios.run("scheduleWait", waitParameter={"centiseconds": decode_parm(case["parm"])},
                         waitStep={})["waitStep"]
    return dict(exit=0, abend=None, response=f"{step['centiseconds']:010d}".encode())
