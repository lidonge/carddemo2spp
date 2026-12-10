"""Run the generated S++ scenarios and map their results to CardDemo file records."""
import json
import os
from pathlib import Path
import subprocess

from account_extract import extract_accounts
from account_inquiry import account_inquiry_job
from account_update import account_update_job
from account_view import account_view_job
from billing import bill_job
from card_list import card_list_job
from card_update import card_update_job
from card_view import card_view_job
from daily_report import daily_report
from daily_verification import verify_daily
from indexed_listing import LISTINGS, listing_result
from migration_export import export_job
from migration_import import import_job
from oracle import ACCOUNT, CATEGORY, JOB_DATE, REASONS, REJECT, ROOT, SCRATCH, STAMP, TRAN, pack
from report_submission import report_submission_job
from sign_on import sign_on_job
from statement import statement
from statement_file import statement_file_job
from system_date import system_date_job
from csutldtc import date_validation_job
from cobswait import wait_job
from pending_auth_batch import IMS_PROGRAMS, pending_auth_job
from transaction_add import transaction_add_job
from transaction_browse import transaction_browse_job
from transaction_view import transaction_view_job
from user_add import user_add_job
from user_update import user_update_job
from user_delete import user_delete_job
from menu import menu_job
from user_browse import user_browse_job

DEFAULT_GROUP = "DEFAULT"
INTEREST_TYPE = "01"
INTEREST_CATEGORY = "0005"


class Scenarios:
    def __enter__(self):
        java = Path(os.environ.get("JAVA_HOME", str(Path(os.environ.get("SPPJ", Path.home() / "sppj")) / "jdk/current"))) / "bin/java"
        classpath = (SCRATCH / "generated/classpath").read_text().strip()
        self.process = subprocess.Popen(
            [java, "-cp", classpath, "demo.carddemo.ScenarioRunner"], cwd=ROOT,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
        )
        self.ordinal = 0
        return self

    def __exit__(self, exc_type, value, traceback):
        self.process.stdin.close()
        self.process.stdout.close()
        result = self.process.wait(timeout=20)
        if not exc_type and result:
            raise RuntimeError(f"Generated S++ runner exited {result}")

    def run(self, scenario, *, journal_fixture=None, account_update_fixture=None,
            card_master_fixture=None, user_security_fixture=None, transaction_type_fixture=None,
            authorization_fraud_fixture=None, **request):
        envelope = {"scenario": scenario, "request": request}
        if journal_fixture is not None:
            envelope["journalFixture"] = journal_fixture
        if account_update_fixture is not None:
            envelope["accountUpdateFixture"] = account_update_fixture
        if card_master_fixture is not None:
            envelope["cardMasterFixture"] = card_master_fixture
        if user_security_fixture is not None:
            envelope["userSecurityFixture"] = user_security_fixture
        if transaction_type_fixture is not None:
            envelope["transactionTypeFixture"] = transaction_type_fixture
        if authorization_fraud_fixture is not None:
            envelope["authorizationFraudFixture"] = authorization_fraud_fixture
        self.process.stdin.write(json.dumps(envelope) + "\n")
        self.process.stdin.flush()
        for line in self.process.stdout:
            if line.startswith("@RESULT "):
                return json.loads(line[8:])
        raise RuntimeError(f"Generated S++ scenario {scenario} produced no result")

    def post(self, txn, account, xref, prior_category):
        self.ordinal += 1
        position = f"{txn['id']}/{self.ordinal}"
        facts = {
            "positionId": position,
            "cardFound": xref is not None,
            "accountFound": account is not None,
            "amount": txn["amount"],
            "expired": False if account is None else account["expires"] < txn["original"][:10],
            "creditLimit": 0 if account is None else account["limit"],
            **account_position(account),
            "categoryBalance": prior_category,
        }
        legs = dict(positionId=position, clearing=0, creditTracking=0, debitTracking=0, categoryTracking=0)
        result = self.run("postCardTransaction", postingFacts=facts, postingPlan={}, postingLegs=legs)
        decision = result["postingPlan"]["outcome"]
        if decision == "Posted":
            for item, clearing in (("balance", "clearing"), ("cycleCredit", "creditTracking"),
                                   ("cycleDebit", "debitTracking"), ("categoryBalance", "categoryTracking")):
                assert result["postingFacts"][item] + result["postingLegs"][clearing] == facts[item]
        return decision, result["postingFacts"]

    def interest(self, account, xref, specific, default, balance, total):
        facts = dict(accountFound=account is not None, cardFound=xref is not None,
                     specificFound=specific is not None, defaultFound=default is not None,
                     specificRate=0 if specific is None else specific["rate"],
                     defaultRate=0 if default is None else default["rate"],
                     categoryBalance=balance, groupTotal=total)
        return self.run("calculateCategoryInterest", interestFacts=facts, interestPlan={})["interestPlan"]

    def close_group(self, account, total):
        self.ordinal += 1
        key = f"{account['id']}/{self.ordinal}"
        closing = dict(positionId=key, **account_position(account))
        legs = dict(positionId=key, clearing=0, settledCredits=0, settledDebits=0)
        result = self.run("completeInterestGroup", interestClose=closing,
                          interestSettlement={"groupTotal": total}, interestLegs=legs)
        for item, clearing in (("balance", "clearing"), ("cycleCredit", "settledCredits"), ("cycleDebit", "settledDebits")):
            assert result["interestClose"][item] + result["interestLegs"][clearing] == closing[item]
        save_account(account, result["interestClose"])


def account_position(account):
    return dict(balance=0, cycleCredit=0, cycleDebit=0) if account is None else {
        "balance": account["balance"], "cycleCredit": account["credit"], "cycleDebit": account["debit"],
    }


def save_account(account, position):
    account.update(balance=position["balance"], credit=position["cycleCredit"], debit=position["cycleDebit"])


def category_key(row):
    return row["account"], row["type"], row["category"]


def posting(case, scenarios, accounts, categories):
    cards = {row["card"]: row for row in case["xrefs"]}
    posted, rejects = {}, []
    abend = None
    for txn in case["transactions"]:
        xref = cards.get(txn["card"])
        account = accounts.get(xref["account"]) if xref else None
        key = (xref["account"], txn["type"], txn["category"]) if xref else None
        prior = categories[key]["balance"] if key in categories else 0
        decision, position = scenarios.post(txn, account, xref, prior)
        if decision != "Posted":
            code, text = REASONS[decision]
            rejects.append(pack(REJECT, {"original": pack(TRAN, txn).decode(), "reason": code, "description": text}))
            continue
        if key not in categories:
            categories[key] = dict(zip(("account", "type", "category"), key))
        categories[key]["balance"] = position["categoryBalance"]
        save_account(account, position)
        if txn["id"] in posted:
            abend = "Duplicate"
            break
        posted[txn["id"]] = dict(txn, processed=STAMP, filler="")
    return dict(exit_code=99 if abend else (4 if rejects else 0), abend=abend,
                transactions=b"".join(pack(TRAN, posted[key]) for key in sorted(posted)),
                rejects=b"".join(rejects))


def interest(case, scenarios, accounts, categories):
    cards = {row["account"]: row for row in case["xrefs"]}
    rates = {(row["group"], row["type"], row["category"]): row for row in case["rates"]}
    transactions = []
    current, abend, total = None, None, 0
    for account_id, type_code, category in sorted(categories):
        if account_id != current:
            if current is not None:
                scenarios.close_group(accounts[current], total)
            current, total = account_id, 0
        account = accounts.get(account_id)
        specific = rates.get((account["group"], type_code, category)) if account else None
        default = rates.get((DEFAULT_GROUP, type_code, category))
        category_balance = categories[(account_id, type_code, category)]["balance"]
        plan = scenarios.interest(account, cards.get(account_id), specific, default, category_balance, total)
        outcome = plan["outcome"]
        if outcome == "Emit":
            # Legacy output presentation. The native scenario returns the semantic posting and amount.
            ordinal = (len(transactions) + 1) % 1000000
            transactions.append(pack(TRAN, {
                "id": f"{JOB_DATE}{ordinal:06d}", "type": INTEREST_TYPE, "category": INTEREST_CATEGORY,
                "source": "System", "description": f"Int. for a/c {account_id}", "amount": plan["interest"],
                "card": cards[account_id]["card"], "original": STAMP, "processed": STAMP,
            }))
        elif outcome != "Skip":
            abend = outcome
            break
        total = plan["groupTotal"]
    # Legacy EOF closes the output but leaves the final account open.
    return dict(exit_code=99 if abend else 0, abend=abend, transactions=b"".join(transactions))


def candidate(program, case, scenarios):
    if program in ("COMEN01C", "COADM01C"):
        return menu_job(program, case, scenarios)
    if program == "COUSR03C":
        return user_delete_job(case, scenarios)
    if program == "COUSR02C":
        return user_update_job(case, scenarios)
    if program == "COUSR01C":
        return user_add_job(case, scenarios)
    if program == "COUSR00C":
        return user_browse_job(case, scenarios)
    if program == "COSGN00C":
        return sign_on_job(case, scenarios)
    if program == "CODATE01":
        return system_date_job(case, scenarios)
    if program in IMS_PROGRAMS:
        return pending_auth_job(program, case, scenarios)
    if program == "COBSWAIT":
        return wait_job(case, scenarios)
    if program == "CSUTLDTC":
        return date_validation_job(case, scenarios)
    if program == "COACCT01":
        return account_inquiry_job(case, scenarios)
    if program == "CORPT00C":
        return report_submission_job(case, scenarios)
    if program == "CBACT01C":
        return extract_accounts(case, scenarios)
    if program == "CBTRN01C":
        return verify_daily(case, scenarios)
    if program == "CBTRN03C":
        return daily_report(case, scenarios)
    if program == "COACTVWC":
        return account_view_job(case, scenarios)
    if program == "COACTUPC":
        return account_update_job(case, scenarios)
    if program == "COCRDLIC":
        return card_list_job(case, scenarios)
    if program == "COCRDUPC":
        return card_update_job(case, scenarios)
    if program == "COCRDSLC":
        return card_view_job(case, scenarios)

    if program == "COTRN00C":
        return transaction_browse_job(case, scenarios)

    if program == "COTRN01C":
        return transaction_view_job(case, scenarios)

    if program == "COTRN02C":
        return transaction_add_job(case, scenarios)

    if program == "COBIL00C":
        return bill_job(case, scenarios)
    if program == "CBIMPORT":
        return import_job(case, scenarios)
    if program == "CBEXPORT":
        return export_job(case, scenarios)
    if program == "CBSTM03B":
        return statement_file_job(case, scenarios)
    if program == "CBSTM03A":
        return statement(case, scenarios)
    if program in LISTINGS:
        return listing_result(program, case, scenarios)
    accounts = {row["id"]: dict(row) for row in case["accounts"]}
    categories = {category_key(row): dict(row) for row in case["categories"]}
    run = posting if program == "CBTRN02C" else interest
    outcome = run(case, scenarios, accounts, categories)
    outcome["exit"] = outcome.pop("exit_code")
    outcome["accounts"] = b"".join(pack(ACCOUNT, accounts[key]) for key in sorted(accounts))
    outcome["categories"] = b"".join(pack(CATEGORY, categories[key]) for key in sorted(categories))
    return outcome
