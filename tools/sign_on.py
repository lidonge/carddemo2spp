"""Encode the fixed-width sign-on migration boundary and project its result."""
from indexed_listing import templates


USER_SECURITY = "userId:8 firstName:20 lastName:20 password:8 userType:1 filler:23"
REQUEST = "userId:8 password:8"
COMMAREA = ("sourceTransaction:4 sourceProgram:8 destinationTransaction:4 destinationProgram:8 "
            "userId:8 userType:1 context:n1 customer:n9 first:25 middle:25 last:25 "
            "account:n11 accountStatus:1 card:n16")
DESTINATIONS = {"Pending": "", "CardServices": "COMEN01C", "Administration": "COADM01C"}


def sign_on_job(case, scenarios):
    from oracle import fields, pack

    submitted = {key: case["submission"][key].ljust(width)
                 for key, _, width in fields(REQUEST)}
    request = {key: value.upper() for key, value in submitted.items()}
    omitted = (" " * 8, "\0" * 8)
    request.update(userIdMissing=submitted["userId"] in omitted,
                   passwordMissing=submitted["password"] in omitted,
                   securityAvailable=not case["missing_file"])
    rows = [] if case["missing_file"] else [
        {key: row.get(key, "").ljust(width) for key, _, width in fields(USER_SECURITY)}
        for row in case["users"]
    ]
    output = scenarios.run("signOn", user_security_fixture=rows, signOnCredentials=request,
                           userSecurityRow={}, userSecurityRows=[], signOnResult={})
    result = output["signOnResult"]
    message = templates()["signOnMessages"][result["outcome"]]
    destination = DESTINATIONS[result["destination"]]
    return dict(exit=0, abend=None, response=f"{destination:8}{message:80}".encode("ascii"),
                commarea=pack(COMMAREA, {key: value for key, value in result.items()
                                         if value is not None}),
                users=b"".join(pack(USER_SECURITY, row) for row in output["userSecurityFixture"]))
