domain carddemo;

scope {
    local {
        at resource(carddemoDb) persist row insert keys (cardNumber, authorizationKey) insertFraudReport;
        repository row where (cardNumber == row.cardNumber and authorizationKey == row.authorizationKey)
            using journalRecords for update optional lockFraudReport;
        at resource(carddemoDb) persist row upsert keys (cardNumber, authorizationKey) updateFraudReport;
    }
}

map AUTHFRDS {
    cardNumber = String(16) cardNumber;
    authorizationType = String(4) authorizationType;
    expiry = String(4) expiry;
    messageType = String(6) messageType;
    messageSource = String(6) messageSource;
    authorizationId = String(6) authorizationId;
    responseCode = String(2) responseCode;
    responseReason = String(4) responseReason;
    processingCode = String(6) processingCode;
    categoryCode = String(4) categoryCode;
    countryCode = String(3) countryCode;
    merchantId = String(15) merchantId;
    merchantName = String(22) merchantName;
    merchantCity = String(13) merchantCity;
    merchantState = String(2) merchantState;
    merchantZip = String(9) merchantZip;
    transactionId = String(15) transactionId;
    matchStatus = String(1) matchStatus;
    fraudAction = String(1) fraudAction;
}
