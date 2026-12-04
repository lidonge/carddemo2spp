"""Normalize CardDemo's fixed-width option and render the APP diagnostics."""
import re

from indexed_listing import templates

REQUEST = "option:2 userType:1 installed:1"
COMMAREA = "userId:8 userType:1 customer:n9 first:25 middle:25 last:25 account:n11 accountStatus:1 card:n16"


def menu_job(program, case, scenarios):
    from oracle import pack

    option = case["option"].ljust(2).rstrip(" ").rjust(2).replace(" ", "0")
    digits = re.match(r"[-+,\t\v\f\r]?([0-9]+)", option)
    selection = {"option": int(digits[1]) if digits else 0}
    if program == "COADM01C":
        result = scenarios.run("validateAdminMenuOption", adminMenuOption=selection, menuOptionResult={})
    else:
        result = scenarios.run("validateStandardMenuOption", standardMenuOption=selection | {
            "authorizationInstalled": case["installed"],
        }, menuOptionResult={})
    outcome = result["menuOptionResult"]["outcome"]
    return dict(exit=0, abend=None,
                response=f"{templates()['menuOptionMessages'][outcome]:80}".encode("ascii"),
                commarea=pack(COMMAREA, {"userType": case["user_type"]}))
