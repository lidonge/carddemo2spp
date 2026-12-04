"""Fixed-width business boundary for transaction type maintenance."""
import re
import subprocess
import os

from transaction_type_browse import LOCALE_ROOT

LOCALE = LOCALE_ROOT["transactionTypeMaintenance"]
PHASES = dict(zip("\x00XSR ENCB9867F".replace(" ", ""),
                  ("Search", "Missing", "Details", "Creating", "InvalidChanges", "Reviewing",
                   "Saved", "Canceled", "ConfirmDelete", "Deleting", "DeleteFailed", "Deleted", "SaveFailed"),
                  strict=True))
EMPTY = {"phase": "Search", "originalCode": "", "originalDescription": "",
         "draftCode": "", "draftDescription": ""}


def clean(field):
    return field.rstrip(" \x00")


def legacy_maintenance(executable, step, raw_state):
    fields = f"{step.get('code', ''):2}{step.get('description', ''):50}"
    environment = os.environ | {
        "TYPE_COMMAND": step["command"], "TYPE_FIELDS": fields,
        "TYPE_STATE": (raw_state or " " * 105).replace("\x00", "\x01"),
    }
    output = subprocess.check_output([executable], env=environment).decode("latin1")
    response, state = output.rstrip("\n").split("\n@STATE ")
    assert response.startswith("@RESPONSE ") and len(state) == 105, output
    response = response[10:]
    assert len(response) == 167, response
    diagnostic = clean(response[:75])
    if diagnostic.startswith("Please delete associated child records first:"):
        diagnostic = diagnostic.split(":", 3)[0]
    elif diagnostic.startswith("Delete failed with message:"):
        diagnostic = diagnostic.split(":", 3)[0]
    projection = {
        "phase": PHASES[state[0] if state[0] != " " else "\x00"],
        "originalCode": clean(state[1:3]), "originalDescription": clean(state[3:53]),
        "draftCode": clean(state[53:55]), "draftDescription": clean(state[55:105]),
    }
    return {"diagnostic": diagnostic, "notice": clean(response[75:115]),
            "code": clean(response[115:117]), "description": clean(response[117:]),
            "state": projection}, state


def type_key(code):
    if code in ("", "*"):
        return "Missing", ""
    # This matches the two-character COBOL host edit with NUMVAL.
    if not re.fullmatch(r"(?:[+-]?[0-9]{1,2}|[0-9][+-]|[.][0-9]|[0-9][.])", code):
        return "Invalid", code
    number = abs(float(code[-1] + code[0]) if code[-1] in "+-" else float(code))
    return ("Zero", code) if number == 0 else ("Valid", f"{int(number):02}")


def candidate_maintenance(scenarios, step, state, fixture, seed):
    state = state or EMPTY
    code = step.get("code", "").strip(" ")
    draft = step.get("description", "").strip(" ")
    if code == "*":
        code = ""
    if draft == "*":
        draft = ""
    key_status, normalized = type_key(code)
    edit = "Missing" if not draft else ("Valid" if re.fullmatch("[A-Za-z0-9 ]+", draft) else "Invalid")
    response = scenarios.run(
        "maintainTransactionType", transaction_type_fixture=fixture if seed else None,
        typeMaintenanceRequest={"action": step["command"], "keyEdit": key_status, "descriptionEdit": edit,
                                "sameAsOriginal": draft.upper() == state["originalDescription"].strip(" ").upper(),
                                "sameAsDraftKey": code == state["draftCode"],
                                "submittedCode": code, "normalizedCode": normalized,
                                "description": draft.ljust(50) if draft else ""},
        typeMaintenanceState=state, transactionTypeRow={}, transactionTypeCategorys=[], typeMaintenanceResult={},
    )
    raw_state = {field: response["typeMaintenanceState"][field] for field in EMPTY}
    state = {field: clean(value) for field, value in raw_state.items()}
    phase = state["phase"]
    original_visible = {"Details", "ConfirmDelete", "Deleted", "Canceled", "DeleteFailed", "Deleting"}
    prefix = "original" if phase in original_visible else "draft"
    code = state[prefix + "Code"] if phase != "Search" else ""
    description = state[prefix + "Description"] if phase != "Search" else ""
    notice = "Search" if phase == "Canceled" and not state["originalCode"] else phase
    return {
        "diagnostic": LOCALE["diagnostic"][response["typeMaintenanceResult"]["diagnostic"]],
        "notice": LOCALE["notice"][notice], "code": code, "description": description, "state": state,
    }, raw_state, response["transactionTypeFixture"]
