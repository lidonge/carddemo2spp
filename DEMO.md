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

## Round 2 · account extract compatibility

The account extract writes a 107-byte fixed record, a 110-byte array record, and two variable records per account. The fixed-record debit begins with seven zero bytes. Once a source account has a zero cycle debit, the job writes 2525.00 and retains that value for subsequent accounts with nonzero debits.

```spp
if (AccountExtractFacts.cycleDebit == 0) {
    AccountExtractPlan.retainedDebit = DefaultExtractDebit;
}
```

A differential fixture supplies accounts out of order and crosses both states in one job. The scenario runs in indexed key order and all three output streams match the GnuCOBOL bytes in 69 cases. [CBACT01C evidence](evidence/CBACT01C-difftest.json)

## What the pilot measured

| Batch job | COBOL source | S++ source | Differential tests |
| --- | ---: | ---: | ---: |
| CBTRN02C · Post transactions | 731 lines | 102 lines | 76 matched |
| CBACT04C · Calculate interest | 652 lines | 103 lines | 76 matched |

The counts use physical lines in each program's source file. Shared APP/PHY and the file adapters are counted separately. The differential check compared account and category changes, posted and rejected records where applicable, and job exit results.

The interest test also exercises a discovered end-of-file behavior. The original job emits interest transactions for the final account group and leaves that group's account balance and cycle counters unchanged. The migration preserves that result.

Source adapted from AWS CardDemo under Apache-2.0. Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved. The source and notices are identified in the pilot repository.
