"""Encode the legacy user-update boundary for migration difftest."""
from indexed_listing import templates
from sign_on import COMMAREA, USER_SECURITY

PROFILE = "firstName:20 lastName:20 password:8 userType:1"
REQUEST = f"userId:8 {PROFILE} save:1 fail:1"


def user_update_job(case, scenarios):
    from oracle import fields, pack

    request = {key: case["submission"].get(key, "").ljust(width)
               for key, _, width in fields(f"userId:8 {PROFILE}")}
    facts = {key + "Missing": value in (" " * len(value), "\0" * len(value))
             for key, value in request.items()}
    rows = [] if case["missing_file"] else [
        {key: fixture.get(key, "").ljust(width) for key, _, width in fields(USER_SECURITY)}
        for fixture in case["users"]
    ]
    output = scenarios.run(
        "updateSecurityUser",
        user_security_fixture={"rows": rows, "failUpdate": case["fail_write"]},
        userUpdateRequest=request | facts | {"save": case["save"], "securityAvailable": not case["missing_file"]},
        userSecurityRow={}, userSecurityRows=[], userUpdateResult={},
    )
    result = output["userUpdateResult"]
    outcome = result["outcome"]
    profile = request if case["save"] or outcome == "MissingUserId" else result if outcome == "Found" else {}
    message = templates()["userUpdateMessages"][outcome].format(user=request["userId"].partition(" ")[0])
    return dict(exit=0, abend=None, response=pack(PROFILE, profile) + f"{message:80}".encode("ascii"),
                commarea=pack(COMMAREA, {}),
                users=b"".join(pack(USER_SECURITY, user) for user in output["userSecurityFixture"]))
