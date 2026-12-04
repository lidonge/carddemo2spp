"""Project legacy key positioning, continuation state, and display messages."""
from indexed_listing import templates
from sign_on import USER_SECURITY

REQUEST = "action:1 search:8 selectionCode:1 selectedUser:8 first:8 last:8 page:n8 next:1"
COMMAREA = ("sourceTransaction:4 sourceProgram:8 destinationTransaction:4 destinationProgram:8 "
            "userId:8 userType:1 context:n1 first:8 last:8 page:n8 next:1 selectionCode:1 selectedUser:8")
PUBLIC_ROW = "userId:8 firstName:20 lastName:20 userType:1"
DIRECTIONS = {"S": "Search", "N": "Next", "P": "Previous"}
MAINTENANCE_PROGRAMS = {"UpdateUser": "COUSR02C", "DeleteUser": "COUSR03C"}
OMITTED_KEYS = (" " * 8, "\0" * 8)


def positions(state, users, missing):
    if missing:
        return "Failed", []
    indexed = sorted(users, key=lambda row: row["userId"])
    keys = [row["userId"] for row in indexed]
    action = state["action"]
    if action == "P":
        anchor = state["first"]
        anchor = "\0" * 8 if anchor in OMITTED_KEYS else anchor
        if not keys or anchor > keys[-1]:
            return "Missing", []
        if anchor not in keys:
            return "ReverseKeyMissing", []
        return "Ready", indexed[:keys.index(anchor)][::-1]
    anchor = state["search"] if action == "S" else state["last"]
    anchor = ("\0" if action == "S" else "\x7f") * 8 if anchor in OMITTED_KEYS else anchor
    matched = [row for row in indexed if row["userId"] >= anchor]
    if not matched:
        return "Missing", []
    if action == "N":
        matched = matched[1:]
    return "Ready", matched


def user_browse_job(case, scenarios):
    from oracle import fields, pack

    state = case["request"]
    padded = {key: (state[key].ljust(width) if kind == "x" else state[key])
              for key, kind, width in fields(REQUEST)}
    rows = [] if case["missing_file"] else [
        {key: row.get(key, "").ljust(width) for key, _, width in fields(USER_SECURITY)}
        for row in case["users"]
    ]
    start, matched = positions(padded, rows, case["missing_file"])
    code = padded["selectionCode"]
    selected = state["action"] == "S" and code not in (" ", "\0")
    facts = dict(direction=DIRECTIONS[state["action"]], startResult=start,
                 selectionCode=code, selected=selected and padded["selectedUser"] not in OMITTED_KEYS,
                 priorPage=state["page"], priorHasNext=state["next"] == "Y", availableRows=len(matched))
    answer = scenarios.run("browseSecurityUsers", user_security_fixture=rows,
                           userBrowseFacts=facts, userBrowsePlan={})
    plan = answer["userBrowsePlan"]
    shown = matched[:plan["rowCount"]]
    if state["action"] == "P":
        shown.reverse()
    session = dict(first=shown[0]["userId"] if plan["saveFirst"] else state["first"],
                   last=shown[-1]["userId"] if plan["saveLast"] else state["last"],
                   page=plan["page"], next="Y" if plan["hasNext"] else "N", context=1)
    if selected:
        session.update(selectionCode=code, selectedUser=padded["selectedUser"])
    destination = MAINTENANCE_PROGRAMS.get(plan["outcome"])
    if destination:
        session.update(sourceTransaction="CU00", sourceProgram="COUSR00C",
                       destinationProgram=destination, context=0)
    message = templates()["userBrowseMessages"][plan["outcome"]]
    return dict(exit=0, abend=None, response=message.ljust(80).encode("ascii"),
                commarea=pack(COMMAREA, session), userDirectory=b"".join(pack(PUBLIC_ROW, row) for row in shown),
                users=b"".join(pack(USER_SECURITY, row) for row in answer["userSecurityFixture"]))
