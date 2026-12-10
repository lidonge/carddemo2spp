"""Batch boundary of COBTUPDT: 53-byte input records, the job log and the step return code."""
from transaction_type_browse import LOCALE_ROOT

LOCALE = LOCALE_ROOT["transactionTypeBatch"]
RECORD_SIZE = 53
ACTIONS = {"A": "Add", "U": "Update", "D": "Delete", "*": "Comment"}
MESSAGE_SIZE = 80


def candidate_batch(scenarios, fixture, records):
    lines, message, return_code, rows = [LOCALE["opened"]], " " * MESSAGE_SIZE, 0, fixture
    for index, record in enumerate(records):
        lines.append(LOCALE["processing"] + record)
        action = ACTIONS.get(record[0], "Unknown")
        if action != "Unknown":
            lines.append(LOCALE["action"][action])
        response = scenarios.run(
            "applyTypeChange", transaction_type_fixture=fixture if index == 0 else None,
            typeChangeRequest={"action": action, "code": record[1:3], "description": record[3:RECORD_SIZE]},
            transactionTypeRow={}, transactionTypeCategorys=[], typeChangeResult={},
            typeChangeJob={"returnCode": return_code})
        result = response["typeChangeResult"]
        if result["outcome"] in LOCALE["success"]:
            lines.append(LOCALE["success"][result["outcome"]])
        elif result["outcome"] in LOCALE["failure"]:
            # STRING ... INTO WS-RETURN-MSG never clears the 80-byte message, so a shorter
            # message keeps the tail of the previous one.
            text = LOCALE["failure"][result["outcome"]]
            message = text + message[len(text):]
            lines.append(message)
        return_code = response["typeChangeJob"]["returnCode"]
        rows = response["transactionTypeFixture"]
    return {"exit": return_code, "display": "\n".join(lines) + "\n", "database": rows}
