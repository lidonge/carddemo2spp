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

## What the pilot measured

| Batch job | COBOL source | S++ source | Differential tests |
| --- | ---: | ---: | ---: |
| CBTRN02C · Post transactions | 731 lines | 102 lines | 76 matched |
| CBACT04C · Calculate interest | 652 lines | 103 lines | 76 matched |

The counts use physical lines in each program's source file. Shared APP/PHY and the file adapters are counted separately. The differential check compared account and category changes, posted and rejected records where applicable, and job exit results.

The interest test also exercises a discovered end-of-file behavior. The original job emits interest transactions for the final account group and leaves that group's account balance and cycle counters unchanged. The migration preserves that result.

Source adapted from AWS CardDemo under Apache-2.0. Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved. The source and notices are identified in the pilot repository.
