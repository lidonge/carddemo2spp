from mkcard import card, write
import os
os.makedirs("cards", exist_ok=True)

write("cards/decideAuthorization.json", card(
    "decideAuthorization",
    "Decide whether a pending card authorization request is approved or declined, with the response code, the decline reason and the approved amount.",
    "atomic calculate decideAuthorization(AuthorizationFacts, AuthorizationDecision)",
    [("Lookup results", "AuthorizationFacts.cardKnown, accountKnown, customerKnown, summaryKnown: whether the card cross reference, the account, the customer and the pending-authorization summary were found"),
     ("Amounts", "AuthorizationFacts.amountCents, summaryLimitCents, summaryBalanceCents, accountLimitCents, accountBalanceCents: long amounts in cents")],
    [("Decision", "AuthorizationDecision.approved (boolean), responseCode (String, '00' approved or '05' declined), reason (String, 4 characters), approvedCents (long)")],
    [("The summary is known",
      "Available credit is the summary credit limit minus the summary credit balance. If the requested amount is greater than the available credit the request is declined for insufficient funds."),
     ("The summary is not known and the account is known",
      "Available credit is the account credit limit minus the account current balance. If the requested amount is greater than the available credit the request is declined for insufficient funds."),
     ("The summary is not known and the account is not known", "The request is declined."),
     ("Approved", "Response code is 00, the approved amount is the requested amount and the reason is 0000."),
     ("Declined", "Response code is 05 and the approved amount is zero. The reason is 3100 when the card, the account or the customer is not known, otherwise 4100 for insufficient funds."),
     ("The customer is not known but the request is not declined", "The request stays approved with reason 0000.")],
    invariants=["A declined request always has approved amount zero.", "A request exactly equal to the available credit is approved."]))

write("cards/updateAuthorizationSummary.json", card(
    "updateAuthorizationSummary",
    "Post one decided authorization into the account's pending-authorization summary counters and amounts.",
    "atomic calculate updateAuthorizationSummary(AuthorizationDecision, SummaryPosting, SummaryTotals)",
    [("Decision", "AuthorizationDecision.approved (boolean), approvedCents (long)"),
     ("Request and prior totals", "SummaryPosting.amountCents (the requested amount), approvedCount, declinedCount, approvedAmountCents, declinedAmountCents, creditBalanceCents (the summary as read, all zero for a new summary)")],
    [("New totals", "SummaryTotals.approvedCount, declinedCount, approvedAmountCents, declinedAmountCents, creditBalanceCents, cashBalanceCents")],
    [("Always", "Every new total starts as the prior total."),
     ("Approved", "Approved count rises by one. Approved amount and credit balance rise by the approved amount. The cash balance becomes zero."),
     ("Declined", "Declined count rises by one. Declined amount rises by the requested amount. The credit balance and cash balance are unchanged."),
     ("Size limit", "The approved amount, the declined amount and the credit balance hold at most 9 integer digits plus cents, so 99999999999 cents is the largest value. An addition that would exceed it leaves that amount as it was.")],
    invariants=["A declined request never changes the credit balance."]))

write("cards/deriveAuthorizationKey.json", card(
    "deriveAuthorizationKey",
    "Derive the descending sort key of a stored authorization from the clock reading, so that the newest authorization is read first.",
    "atomic calculate deriveAuthorizationKey(AuthorizationClock, AuthorizationKey)",
    [("Clock", "AuthorizationClock.julianDay (int, year and day of year as YYDDD, for example 26340), timeOfDay (int, HHMMSS, for example 123456), milliseconds (int)")],
    [("Key", "AuthorizationKey.dateComplement (int), timeComplement (long)")],
    [("Date", "The date complement is 99999 minus the julian day."),
     ("Time", "The time of day in milliseconds is the HHMMSS value times 1000 plus the milliseconds. The time complement is 999999999 minus that value.")],
    invariants=["Later clock readings give smaller keys."]))
