"""Encode the fixed-width user-delete request and observe the generated service."""
from indexed_listing import templates
from sign_on import COMMAREA, USER_SECURITY

PROFILE = "userId:8 firstName:20 lastName:20 userType:1"
REQUEST = f"{PROFILE} delete:1 fail:1"


def user_delete_job(case, scenarios):
    from oracle import fields, pack

    request = {key: case["submission"].get(key, "").ljust(width)
               for key, _, width in fields(PROFILE)}
    user_id = request["userId"]
    rows = [] if case["missing_file"] else [
        {key: fixture.get(key, "").ljust(width) for key, _, width in fields(USER_SECURITY)}
        for fixture in case["users"]
    ]
    output = scenarios.run(
        "deleteSecurityUser",
        user_security_fixture={"rows": rows, "failDelete": case["fail_write"]},
        userDeleteRequest={"userId": user_id, "userIdMissing": user_id in (" " * 8, "\0" * 8),
                           "deleteRequested": case["delete"], "securityAvailable": not case["missing_file"]},
        userSecurityRow={}, userSecurityRows=[], userDeleteResult={},
    )
    result = output["userDeleteResult"]
    outcome = result["outcome"]
    if outcome == "Deleted":
        profile = {}
    elif case["delete"] or outcome == "MissingUserId":
        profile = request
    else:
        profile = {"userId": user_id} | (result if outcome == "Found" else {})
    message = templates()["userDeleteMessages"][outcome].format(user=user_id.partition(" ")[0])
    return dict(exit=0, abend=None, response=pack(PROFILE, profile) + f"{message:80}".encode("ascii"),
                commarea=pack(COMMAREA, {}),
                users=b"".join(pack(USER_SECURITY, user) for user in output["userSecurityFixture"]))
