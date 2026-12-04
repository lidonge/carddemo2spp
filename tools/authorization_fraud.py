"""COPAUS2C LINK codec and projections for the synthetic migration fixtures."""
from datetime import datetime
from decimal import Decimal
import os
import subprocess

from transaction_type_browse import LOCALE_ROOT

LOCALE = LOCALE_ROOT["authorizationFraud"]
FIELDS = (
    ("cardNumber", "CARD", 16, "card_num"),
    ("authorizationType", "AUTH_TYPE", 4, "auth_type"),
    ("expiry", "EXPIRY", 4, "card_expiry_date"),
    ("messageType", "MSG_TYPE", 6, "message_type"),
    ("messageSource", "MSG_SOURCE", 6, "message_source"),
    ("authorizationId", "AUTH_ID", 6, "auth_id_code"),
    ("responseCode", "RESP_CODE", 2, "auth_resp_code"),
    ("responseReason", "RESP_REASON", 4, "auth_resp_reason"),
    ("processingCode", "PROCESS", 6, "processing_code"),
    ("amountCents", "AMOUNT", None, "transaction_amt"),
    ("approvedCents", "APPROVED", None, "approved_amt"),
    ("categoryCode", "CATEGORY", 4, "merchant_catagory_code"),
    ("countryCode", "COUNTRY", 3, "acqr_country_code"),
    ("posMode", "POS", None, "pos_entry_mode"),
    ("merchantId", "MERCHANT_ID", 15, "merchant_id"),
    ("merchantName", "MERCHANT_NAME", 22, "merchant_name"),
    ("merchantCity", "MERCHANT_CITY", 13, "merchant_city"),
    ("merchantState", "MERCHANT_STATE", 2, "merchant_state"),
    ("merchantZip", "MERCHANT_ZIP", 9, "merchant_zip"),
    ("transactionId", "TRAN_ID", 15, "transaction_id"),
    ("matchStatus", "MATCH", 1, "match_status"),
    ("fraudAction", "ACTION", 1, "auth_fraud"),
    ("accountId", "ACCT", None, "acct_id"),
    ("customerId", "CUST", None, "cust_id"),
)
CENT_FIELDS = {"amountCents", "approvedCents"}


def cents_text(amount):
    return str(Decimal(amount).scaleb(-2))


def fields_for_database(step):
    return {field: step[field].ljust(width) if width else step[field]
            for field, _, width, _ in FIELDS}


def read_row(record):
    result = {field: (int(Decimal(record[column]) * 100) if field in CENT_FIELDS else record[column])
              for field, _, _, column in FIELDS}
    result["authorizationKey"] = int(record["auth_ts"])
    result["reportDate"] = int(record["fraud_rpt_date"])
    return result


def packed(value, size):
    sign = "d" if value < 0 else "c"
    return bytes.fromhex(f"{abs(value):0{size * 2 - 1}d}{sign}")


def encode_link(step, report_date, status, message):
    row = fields_for_database(step)
    group = bytearray(f"{row['accountId']:011}{row['customerId']:09}".encode("ascii"))
    group.extend(packed(0, 3))
    group.extend(packed(step["complementedTime"], 5))
    group.extend(f"{step['originalDate'] % 1000000:06}      ".encode("ascii"))
    for field, _, width, _ in FIELDS[:-3]:
        if field in CENT_FIELDS:
            group.extend(packed(row[field], 7))
        elif field == "posMode":
            group.extend(f"{row[field]:02}".encode("ascii"))
        elif width:
            group.extend(row[field].encode("ascii"))
    group.extend(f" {report_date}{' ' * 17}{row['fraudAction']}{status}{message:50}".encode("ascii"))
    return group.hex()


def legacy_fraud(executable, step):
    environment = {f"FRAUD_{env}": cents_text(step[field]) if field in CENT_FIELDS else str(step[field])
                   for field, env, _, _ in FIELDS}
    environment |= {
        "FRAUD_DATE": f"{step['originalDate'] % 1000000:06}",
        "FRAUD_TIME": str(step["complementedTime"]),
        "FRAUD_CLOCK": datetime.strptime(str(step["cicsDate"]), "%Y%m%d").strftime("%m/%d/%y"),
    }
    result = subprocess.check_output([executable], env=os.environ | environment)
    head, link = result.split(b"\n@LINK ", 1)
    assert head.startswith(b"@FRAUD ") and len(head) == 66 and len(link) == 273, result
    report_date, status, message = head[7:15], head[15:16], head[16:]
    return {"date": report_date.decode(), "status": status.decode(),
            "diagnostic": message.decode().rstrip(), "commarea": link[:-1].hex()}


def candidate_fraud(scenarios, step, fixture, seed, database_date):
    response = scenarios.run(
        "reportAuthorizationFraud", authorization_fraud_fixture=fixture if seed else None,
        fraudAuthorizationTime={"originalDate": step["originalDate"], "complementedTime": step["complementedTime"]},
        fraudReportClock={"cicsDate": step["cicsDate"], "databaseDate": database_date},
        authorizationFraudRow=fields_for_database(step), fraudReportIntent={}, fraudReportResult={},
    )
    result = response["fraudReportResult"]
    status = "S" if result["outcome"] in ("Added", "Updated") else "F"
    message = LOCALE[result["outcome"]]
    report_date = datetime.strptime(str(result["reportDate"]), "%Y%m%d").strftime("%m/%d/%y")
    return {"date": report_date, "status": status, "diagnostic": message,
            "commarea": encode_link(step, report_date, status, message)}, response["authorizationFraudFixture"]
