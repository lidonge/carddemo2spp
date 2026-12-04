# Migrating AWS CardDemo batch rules to S++

AWS CardDemo is a public COBOL sample for credit-card processing. This pilot runs the original transaction posting and interest jobs under GnuCOBOL against indexed files, then runs the migrated S++ rules on the same synthetic inputs.

## Before and after · credit-limit validation

The COBOL posting job derives the limit basis from the current-cycle fields. The debit field is signed. The computed result is stored in an 11-digit destination before it is compared with the credit limit. [CBTRN02C, AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/CBTRN02C.cbl#L403-L418)

```cobol
COMPUTE WS-TEMP-BAL = ACCT-CURR-CYC-CREDIT
                    - ACCT-CURR-CYC-DEBIT
                    + DALYTRAN-AMT
```

The S++ version makes the receiving width explicit in integer cents. It gives expiration priority when both checks fail.

```spp
long exposure = (PostingFacts.cycleCredit - PostingFacts.cycleDebit + PostingFacts.amount) % categoryModulus;
if (PostingFacts.expired) {
    PostingPlan.outcome = PostingOutcome.Expired;
} else if (exposure > PostingFacts.creditLimit) {
    PostingPlan.outcome = PostingOutcome.OverLimit;
}
```

## Before and after · the final page of the daily transaction report

When the retained transaction date is in range, the original report adds the last amount again on the EOF iteration. It then writes the final page total and grand total. The S++ scenario makes the EOF branch explicit. [CBTRN03C, AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/CBTRN03C.cbl#L196-L204)

```cobol
ADD TRAN-AMT TO WS-PAGE-TOTAL
                WS-ACCOUNT-TOTAL
PERFORM 1110-WRITE-PAGE-TOTALS
PERFORM 1110-WRITE-GRAND-TOTALS
```

```spp
DailyReportPlan.outcome = DailyReportOutcome.Done;
DailyReportPlan.closedPage = (DailyReportState.pageTotal + DailyReportFacts.amount) % amountModulus;
DailyReportState.grandTotal = (DailyReportState.grandTotal + DailyReportPlan.closedPage) % amountModulus;
```

In one synthetic fixture, a $1.25 transaction followed by a −$0.50 transaction yields a $0.25 page and grand total at EOF. The APP renders the report as fixed 133-byte records. All 77 cases match GnuCOBOL, including pagination, lookup failures, and a date window that ends the scan at the first out-of-range row. [CBTRN03C evidence](evidence/CBTRN03C-difftest.json)

The round 2 account extract also matches all three output files in 69 cases. Before its first zero-debit account, the packed output field contains seven zero bytes. After that account, the fixed record carries $2,525.00 to subsequent accounts with nonzero debits. [CBACT01C evidence](evidence/CBACT01C-difftest.json)

## Before and after · an unknown migration record

The import job writes an error record for an unknown type, then reads the next export row. The seven-digit error field retains the low seven decimal digits of the original sequence. [CBIMPORT, AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/CBIMPORT.cbl#L423-L434)

```cobol
MOVE EXPORT-SEQUENCE-NUM TO ERR-SEQUENCE
MOVE 'Unknown record type encountered' TO ERR-MESSAGE
PERFORM 2750-WRITE-ERROR
```

```spp
ImportPlan.destination = ImportFacts.kind;
if (ImportFacts.kind == ImportDestination.Error) {
    ImportState.unknownCount = (ImportState.unknownCount + 1) % DisplayBase;
    ImportPlan.errorSequence = ImportFacts.sequence % ImportErrorSequenceModulus;
}
```

Sequence 87,654,321 is written as `7654321` in the 132-byte error record. The APP supplies the timestamp, text and fixed-record layout. All 71 import cases and 74 export cases match GnuCOBOL. [Import evidence](evidence/CBIMPORT-difftest.json) · [Export evidence](evidence/CBEXPORT-difftest.json)

## Before and after · bill payment and a duplicate transaction

The COBOL program writes the payment transaction before rewriting the account. If the transaction ID wraps to a key already in the index, the original response reports a duplicate and the account still loses the payment amount. [COBIL00C, AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/COBIL00C.cbl#L218-L238)

```cobol
PERFORM WRITE-TRANSACT-FILE
COMPUTE ACCT-CURR-BAL = ACCT-CURR-BAL - TRAN-AMT
PERFORM UPDATE-ACCTDAT-FILE
```

```spp
quantum update applyBillPayment(BillPaymentAccount, BillPaymentLeg, BillPaymentPlan) {
    BillPaymentAccount.balance -> BillPaymentLeg.clearing : BillPaymentPlan.amount;
}
```

In the synthetic duplicate case, a $123.45 balance drops to zero, the two existing transaction rows remain byte-for-byte identical, and the response reports the duplicate. The GnuCOBOL fallback matched all 80 cases for account rows, transaction rows, business responses, and COMMAREA identity fields. [Bill-payment evidence](evidence/COBIL00C-difftest.json) · [Oracle boundary](evidence/cics-oracle.md)

## What the batch conversion measured

| Batch job | COBOL source | S++ source | Differential tests |
| --- | ---: | ---: | ---: |
| CBTRN02C · Post transactions | 731 lines | 102 lines | 76 matched |
| CBACT04C · Calculate interest | 652 lines | 103 lines | 76 matched |
| Remaining 10 core batch programs | Per program | Per program | 720 matched |

The 12 core batch programs matched in 872 cases. [Per-program results](REPORT.md)

The counts use physical lines in each program's source file. Shared APP/PHY and the file adapters are counted separately. The differential check compared account and category changes, posted and rejected records where applicable, and job exit results.

The interest test also exercises a discovered end-of-file behavior. The original job emits interest transactions for the final account group and leaves that group's account balance and cycle counters unchanged. The migration preserves that result.

Source adapted from AWS CardDemo under Apache-2.0. Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved. The source and notices are identified in the pilot repository.

## Before and after · adding a transaction at the ID limit

The add-transaction program reads the largest transaction ID across all cards, moves it to a sixteen-digit numeric field, and increments it. [COTRN02C, AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/COTRN02C.cbl#L477-L489)

```cobol
MOVE TRAN-ID TO WS-TRAN-ID-N
ADD 1 TO WS-TRAN-ID-N
INITIALIZE TRAN-RECORD
MOVE WS-TRAN-ID-N TO TRAN-ID
```

```spp
long modulus = DisplayBase * TransactionAddIdWidthFactor;
TransactionAddPlan.transactionId = (TransactionAddFacts.previousId + 1) % modulus;
```

After `9999999999999999`, the new ID is `0000000000000000`. If zero already exists, the original leaves every transaction row intact and returns the draft with a duplicate response. All 112 cases matched the indexed oracle, including this wrap, calendar checks, and copying the last transaction's details to a different card. [Transaction-add evidence](evidence/COTRN02C-difftest.json)

## Before and after · account changes and rollback

COACTUPC rereads the account and the customer at confirmation, compares their business fields with the retained values, and rewrites the account first. If the customer rewrite fails, CICS rolls back the account write. [COACTUPC, AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/COACTUPC.cbl#L3888-L4105)

```cobol
EXEC CICS REWRITE FILE(LIT-CUSTFILENAME)
          FROM(CUST-UPDATE-RECORD)
          RESP(WS-RESP-CD)
END-EXEC
IF WS-RESP-CD NOT EQUAL DFHRESP(NORMAL)
   EXEC CICS SYNCPOINT ROLLBACK END-EXEC
END-IF
```

```spp
transaction {
    lockCardAccountUpdateRow;
    lockCardCustomerUpdateRow;
    checkLockedAccountUpdate;
    if (AccountUpdatePlan.persist) {
        writeUpdatedCardAccount(CardAccountUpdateImages.proposedAccount);
        writeUpdatedCardCustomer(CardAccountUpdateImages.proposedCustomer);
        reportAccountUpdateSaved;
    }
} fail(AccountUpdatePlan) {
    reportAccountUpdateWriteFailure;
}
```

One case raises cycle credit from $3.00 to $4.00 and changes the customer's first name to Alison. Another rejects the customer write at the database and verifies that both rows retain their original bytes. All 142 cases matched the indexed GnuCOBOL oracle, including the response and COMMAREA business fields. [Account-update evidence](evidence/COACTUPC-difftest.json)

## Card-list continuation with an account filter

A list request returns up to seven matching cards. The COBOL browse then reads one more physical record, outside the filter, and stores that card as the inclusive start key of the next request. The S++ calculation keeps the same boundary by checking the page count before applying either filter to the next row. The fixture `account_filter_lookahead_does_not_match` compares the seven returned cards, the key of the excluded card, the next-page flag, and every byte of the unchanged card index. [Card-list evidence](evidence/COCRDLIC-difftest.json)

## Card update when a saved record changes during review

COCRDUPC compares the held values again after acquiring the card row for update. The original COBOL does the comparison field by field after uppercasing the current holder name.

```cobol
IF  CARD-CVV-CD              EQUAL  TO CCUP-OLD-CVV-CD
AND CARD-EMBOSSED-NAME       EQUAL  TO CCUP-OLD-CRDNAME
AND CARD-EXPIRAION-DATE(1:4) EQUAL  TO CCUP-OLD-EXPYEAR
```

The S++ scenario keeps the lock, before-image check and patch in one transaction. APP binds the card lookup and the rewrite to the card-master table.

```spp
transaction {
    lockCardMasterRow;
    checkLockedCardUpdate;
    if (CardUpdateResult.persist) {
        applyApprovedCardUpdate(CardMasterRow, CardUpdateImages);
        writeUpdatedCard;
        reportCardUpdateSaved;
    }
} fail(CardUpdateResult) {
    reportCardUpdateWriteFailure;
}
```

The `confirm_changed_name` fixture returns the refreshed holder for review and preserves every card-record byte. The `confirm_save` fixture commits the change and checks the after-image, response fields and COMMAREA business fields. [Card-update evidence](evidence/COCRDUPC-difftest.json)

## Signing on with a legacy user record

The COBOL sign-on uppercases both submitted fields before an exact keyed read and compares the normalized password with the stored bytes. It selects administration only for the exact administrator user type. [COSGN00C source](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/COSGN00C.cbl#L117-L139)

```spp
readonly Scenario serial signOn(SignOnCredentials, UserSecurityRow, UserSecurityRow[], SignOnResult) {
    assessSignOnCredentials;
    if (SignOnResult.outcome == SignOnOutcome.Lookup) {
        findSignOnUser;
        verifySignOnPassword;
    }
}
```

The `admin_casefold` fixture reaches the administrator destination. The `stored_lowercase_is_exact` fixture rejects a stored lowercase password. All 79 cases match the business response, session fields and security rows. [Sign-on evidence](evidence/COSGN00C-difftest.json)

## Before and after · saving a user profile

The COBOL update path reads the user for update, compares four editable values individually, and rewrites only when a value differs. A failed read can still reach the rewrite and replace the lookup diagnostic. [COUSR02C source](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/COUSR02C.cbl#L215-L243)

```spp
transaction {
    lockUserSecurityRow;
    compareUserUpdate;
    if (UserUpdateResult.outcome == UserUpdateOutcome.Save) {
        applyUserSecurityPatch(UserSecurityRow, UserUpdateRequest);
        writeUserSecurityRow;
        reportUserUpdated;
    }
} fail(UserUpdateResult) {
    reportUserUpdateFailure;
}
```

The `save_unchanged` fixture skips the write. The `save_first_name` fixture changes one field and preserves the rest of the 80-byte record. The `save_failed` fixture exercises rollback. All 85 cases compare the full after-images, business response and COMMAREA. [User profile update evidence](evidence/COUSR02C-difftest.json)

## Before and after · a transaction-type page resumes at the eighth row

The Db2 list fetches eight matching rows. It exposes seven, and the eighth row's
code becomes the inclusive start key for the next page. A type or description
filter change during confirmation sends the request back for review. [COTRTLIC, AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/app-transaction-type-db2/cbl/COTRTLIC.cbl#L1656-L1674)

```cobol
WHEN SQLCODE = ZERO
     SET CA-NEXT-PAGE-EXISTS TO TRUE
     MOVE DCL-TR-TYPE TO WS-CA-LAST-TR-CODE
```

```spp
TypeBrowseState.continuationCode = row.code;
if (count > TypeBrowsePageSize) {
    TypeBrowseState.hasNext = true;
    break;
}
```

The PostgreSQL oracle and generated S++ service agreed on business responses,
COMMAREA fields and table rows for 178 calls across 45 cases, including a
confirmed delete blocked by a dependent category. [COTRTLIC evidence](evidence/COTRTLIC-difftest.json)
