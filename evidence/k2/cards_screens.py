from mkcard import card, write

write("cards/validateAccountEntry.json", card(
    "validateAccountEntry",
    "Validate the account identifier typed on the authorization summary screen.",
    "atomic calculate validateAccountEntry(AccountEntry, AccountEntryResult)",
    [("Entry", "AccountEntry.blank (the field is empty), AccountEntry.numeric (every character is a digit)")],
    [("Outcome", "AccountEntryResult.outcome: Accepted, Missing or NotNumeric")],
    [("The entry is blank", "The outcome is Missing."),
     ("The entry is not blank and not numeric", "The outcome is NotNumeric."),
     ("Otherwise", "The outcome is Accepted.")]))

write("cards/resolveSelection.json", card(
    "resolveSelection",
    "Decide which listed authorization the user picked on the summary screen and whether the pick is valid.",
    "atomic calculate resolveSelection(SelectionFacts, SelectionResult)",
    [("Selectors", "SelectionFacts.selector1 to selector5: the one-character selection typed beside each of the five rows, an empty String when nothing was typed"),
     ("Rows", "SelectionFacts.rowPresent1 to rowPresent5: whether the row on the screen holds an authorization")],
    [("Result", "SelectionResult.action (NoSelection, OpenDetail or InvalidSelection) and SelectionResult.row (1 to 5, 0 when there is no selection)")],
    [("Pick", "The first row, from row 1 to row 5, whose selector is not empty is the picked row."),
     ("Nothing typed or empty row", "When no selector is typed, or the picked row holds no authorization, the action is NoSelection and the row is 0."),
     ("Valid", "When the picked row holds an authorization and its selector is S or lower case s, the action is OpenDetail and the row is the picked row."),
     ("Invalid", "When the picked row holds an authorization and its selector is any other character, the action is InvalidSelection and the row is the picked row.")]))

write("cards/planPageMove.json", card(
    "planPageMove",
    "Decide what the page-up and page-down keys do on the authorization summary list.",
    "atomic calculate planPageMove(PageMoveFacts, PageMoveResult)",
    [("State", "PageMoveFacts.direction (Backward for page up, Forward for page down), pageNumber (the current page, 1 for the first), nextPageAvailable (the previous screen found more rows after the page), lastKeyKnown (the page showed at least one row)")],
    [("Result", "PageMoveResult.action (AlreadyAtTop, ShowPrevious, AlreadyAtBottom, ShowNext), pageNumber, repositionFromLastKey")],
    [("Backward on the first page", "The action is AlreadyAtTop and the page number is unchanged."),
     ("Backward after the first page", "The action is ShowPrevious and the page number goes down by one."),
     ("Forward with no further page", "The action is AlreadyAtBottom and the page number is unchanged."),
     ("Forward with a further page", "The action is ShowNext and the page number is unchanged. The list is repositioned after the last row of the page only when the page showed at least one row."),
     ("Always", "Reposition from the last key is false unless the action is ShowNext with a known last key.")]))

write("cards/decideFraudAction.json", card(
    "decideFraudAction",
    "Choose whether the fraud key on the authorization detail screen reports or removes fraud.",
    "atomic calculate decideFraudAction(FraudState, FraudRequest)",
    [("State", "FraudState.fraudFlag: the fraud marker stored on the authorization, F when fraud is confirmed, R when removed, blank when never flagged")],
    [("Request", "FraudRequest.action: ReportFraud or RemoveFraud")],
    [("Fraud already confirmed", "The action is RemoveFraud."),
     ("Otherwise", "The action is ReportFraud, including when the marker is R or blank.")]))

write("cards/resolveFraudOutcome.json", card(
    "resolveFraudOutcome",
    "Decide the result of a fraud report or removal after the fraud service and the authorization update ran.",
    "atomic calculate resolveFraudOutcome(FraudResultFacts, FraudResult)",
    [("Facts", "FraudResultFacts.action (ReportFraud or RemoveFraud), linkSucceeded (the fraud service call completed), serviceSucceeded (the service reported success), replaceSucceeded (the authorization update succeeded)")],
    [("Result", "FraudResult.outcome: Reported, Removed, Refused, LinkFailed or ReplaceFailed")],
    [("The service call did not complete", "The outcome is LinkFailed."),
     ("The service completed but did not report success", "The outcome is Refused."),
     ("The service succeeded but the authorization update failed", "The outcome is ReplaceFailed."),
     ("Everything succeeded", "The outcome is Reported for ReportFraud and Removed for RemoveFraud.")]))

write("cards/lookupDeclineReason.json", card(
    "lookupDeclineReason",
    "Translate a four-character authorization decline reason code to its description for the detail screen.",
    "atomic calculate lookupDeclineReason(DeclineReasonQuery, DeclineReasonResult)",
    [("Code", "DeclineReasonQuery.code: the four-character reason code stored on the authorization")],
    [("Result", "DeclineReasonResult.found (boolean) and description (String, at most 16 characters)")],
    [("Known codes", "0000 APPROVED, 3100 INVALID CARD, 4100 INSUFFICNT FUND, 4200 CARD NOT ACTIVE, 4300 ACCOUNT CLOSED, 4400 EXCED DAILY LMT, 5100 CARD FRAUD, 5200 MERCHANT FRAUD, 5300 LOST CARD, 9000 UNKNOWN. A known code is found with its description."),
     ("Unknown code", "The code is not found and the description is empty.")]))
