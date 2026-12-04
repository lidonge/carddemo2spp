"""Plain requests and locale rendering at the COTRTLIC migration boundary."""
import json
import os
from pathlib import Path
import re
import subprocess

LOCALE_ROOT = json.loads((Path(__file__).resolve().parents[1] / "app/locale/en.json").read_text())
LOCALE = LOCALE_ROOT["transactionTypeBrowse"]
EMPTY_STATE = {
    "codeFilter": "", "descriptionFilter": "", "firstCode": "", "continuationCode": "",
    "page": 0, "selected": 0, "hasNext": False, "finalPageShown": False,
    "updateRequested": False, "deleteRequested": False, "rows": [],
}
ACTIONS = {"": "None", "U": "Update", "D": "Delete"}


def raw_rows(data):
    return [{"code": field[:2], "description": field[2:].rstrip()}
            for index in range(0, len(data), 52)
            if (field := data[index:index + 52]).strip(" \x00")]


def project_state(state):
    return {field: value if field != "rows" else [
        {"code": row["code"], "description": row["description"].rstrip()} for row in value
    ] for field, value in state.items() if field in EMPTY_STATE}


def legacy_browse(executable, step, raw_state):
    edits = step.get("edits", {})
    encoded_edits = "".join(f"{action:1}{code:2}{description:50}"
                            for action, code, description in
                            (edits.get(slot, ("", "", "")) for slot in range(1, 8)))
    filters = f"{step.get('code', ''):2}{step.get('description', ''):50}"
    environment = os.environ | {
        "TYPE_COMMAND": step["command"], "TYPE_FILTERS": filters, "TYPE_EDITS": encoded_edits,
        "TYPE_STATE": (raw_state or " " * 426).replace("\x00", "\x01"),
    }
    output = subprocess.check_output([executable], env=environment, text=True)
    lines = output.splitlines()
    assert len(lines) == 2 and lines[0].startswith("@RESPONSE ") and lines[1].startswith("@STATE "), output
    _, response = lines[0].split(" ", 1)
    _, state = lines[1].split(" ", 1)
    assert (len(response), len(state)) == (484, 426), (response, state)
    projection = {
        "codeFilter": state[:2].rstrip(" \x00"), "descriptionFilter": state[2:52].rstrip(" \x00"),
        "continuationCode": state[417:419].rstrip(" \x00"), "firstCode": state[419:421].rstrip(" \x00"),
        "page": int(state[421]), "selected": int(state[416]),
        "finalPageShown": state[422] == "0", "hasNext": state[423] == "Y",
        "deleteRequested": state[424] == "Y", "updateRequested": state[425] == "Y",
        "rows": raw_rows(state[52:416]),
    }
    return {"diagnostic": response[:75].rstrip(), "notice": response[75:120].rstrip(),
            "rows": raw_rows(response[120:]), "state": projection}, state


def like_pattern(value):
    fragments = []
    escaped = False
    for character in value.strip(" "):
        if escaped:
            fragments.append(re.escape(character))
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == "%":
            fragments.append(".*")
        elif character == "_":
            fragments.append(".")
        else:
            fragments.append(re.escape(character))
    if escaped:
        fragments.append("%")
        return re.compile("".join(fragments) + "$", re.DOTALL)
    return re.compile("".join(fragments), re.DOTALL)


def candidate_browse(scenarios, step, state, fixture, seed):
    state = state or EMPTY_STATE
    edits = []
    for slot in range(1, 8):
        raw_action, code, draft = step.get("edits", {}).get(slot, ("", "", ""))
        description = draft.strip(" ")
        original = state["rows"][slot - 1]["description"].strip(" ") if len(state["rows"]) >= slot else ""
        if description.upper() == original.upper():
            validation = "Unchanged"
        elif description in ("", "*"):
            validation = "Missing"
        elif re.fullmatch("[A-Za-z0-9 ]+", description):
            validation = "Valid"
        else:
            validation = "Invalid"
        edits.append({"action": ACTIONS.get(raw_action, "Invalid"), "code": code,
                      "description": description.ljust(50), "validation": validation})
    code_filter = step.get("code", "")
    description_filter = step.get("description", "")
    present = code_filter not in ("", "00", "  ")
    pattern = like_pattern(description_filter)
    response = scenarios.run(
        "browseTransactionTypes", transaction_type_fixture=fixture if seed else None,
        typeBrowseRequest={"command": step["command"], "codeFilter": code_filter.rstrip(" "),
                           "descriptionFilter": description_filter.rstrip(" "),
                           "codeFilterPresent": present, "descriptionFilterPresent": bool(description_filter.strip(" ")),
                           "codeFilterValid": not present or bool(re.fullmatch("[0-9]{2}", code_filter)),
                           "descriptionMatches": [row["code"] for row in fixture["types"]
                                                  if pattern.search(row["description"])],
                           "edits": edits},
        typeBrowseState=state, typeBrowsePlan={}, transactionTypeRow={}, transactionTypeRows=[],
        typeMatchedRows={"rows": []}, transactionTypeCategorys=[], typeBrowseResult={},
    )
    result = response["typeBrowseResult"]
    state = project_state(response["typeBrowseState"])
    return {"diagnostic": LOCALE["diagnostic"][result["diagnostic"]],
            "notice": LOCALE["notice"][result["notice"]],
            "rows": project_state({"rows": result["rows"]})["rows"], "state": state}, state, response["transactionTypeFixture"]
