"""Map the legacy fixed-width user-add request and result."""
from indexed_listing import templates
from sign_on import COMMAREA, USER_SECURITY

REQUEST = "userId:8 firstName:20 lastName:20 password:8 userType:1 fail:1"


def user_add_job(case, scenarios):
    from oracle import fields, pack

    row = {key: case["submission"].get(key, "").ljust(width)
           for key, _, width in fields(USER_SECURITY)}
    facts = {key + "Missing": value in (" " * len(value), "\0" * len(value))
             for key, value in row.items() if key != "filler"}
    facts["securityAvailable"] = not case["missing_file"]
    rows = [] if case["missing_file"] else [
        {key: fixture.get(key, "").ljust(width) for key, _, width in fields(USER_SECURITY)}
        for fixture in case["users"]
    ]
    output = scenarios.run("addSecurityUser",
                           user_security_fixture={"rows": rows, "failWrite": case["fail_write"]},
                           userAddFacts=facts, userSecurityRow=row, userSecurityRows=[],
                           userAddResult={})
    result = output["userAddResult"]
    message = templates()["userAddMessages"][result["outcome"]].format(
        user=row["userId"].partition(" ")[0]
    )
    return dict(exit=0, abend=None, response=f"{int(result['cleared'])}{message:80}".encode("ascii"),
                commarea=pack(COMMAREA, {}),
                users=b"".join(pack(USER_SECURITY, user) for user in output["userSecurityFixture"]))
