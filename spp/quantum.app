domain carddemo;

quantumStore jobMovements {
    attribute PostingFacts.balance;
    attribute PostingFacts.cycleCredit;
    attribute PostingFacts.cycleDebit;
    attribute PostingFacts.categoryBalance;
    attribute PostingLegs.clearing;
    attribute PostingLegs.creditTracking;
    attribute PostingLegs.debitTracking;
    attribute PostingLegs.categoryTracking;
    attribute InterestClose.balance;
    attribute InterestClose.cycleCredit;
    attribute InterestClose.cycleDebit;
    attribute InterestLegs.clearing;
    attribute InterestLegs.settledCredits;
    attribute InterestLegs.settledDebits;
    attribute BillPaymentAccount.balance;
    attribute BillPaymentLeg.clearing;
}

transactions { default at resource carddemoDb; }

tables roles {
    table POSTING_FACTS(PostingFacts) { primarykey(PostingFacts.positionId); }
    table POSTING_LEGS(PostingLegs) { primarykey(PostingLegs.positionId); }
    table INTEREST_CLOSE(InterestClose) { primarykey(InterestClose.positionId); }
    table INTEREST_LEGS(InterestLegs) { primarykey(InterestLegs.positionId); }
    table BILL_PAYMENT_ACCOUNT(BillPaymentAccount) { primarykey(BillPaymentAccount.positionId); }
    table BILL_PAYMENT_LEG(BillPaymentLeg) { primarykey(BillPaymentLeg.positionId); }
}
