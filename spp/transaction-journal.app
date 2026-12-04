domain carddemo;

tables entities {
    table AUTHFRDS(AuthorizationFraudRow) {
        primarykey(AuthorizationFraudRow.cardNumber, AuthorizationFraudRow.authorizationKey);
    }
    table USER_SECURITY(UserSecurityRow) {
        primarykey(UserSecurityRow.userId);
    }
    table CARD_ACCOUNT_MASTER(CardAccountUpdateRow) {
        primarykey(CardAccountUpdateRow.id);
    }
    table CARD_CUSTOMER_MASTER(CardCustomerUpdateRow) {
        primarykey(CardCustomerUpdateRow.customer);
    }
    table CARD_JOURNAL_ROWS(CardJournalRow) {
        primarykey(CardJournalRow.id);
    }
    table CARD_MASTER(CardMasterRow) {
        primarykey(CardMasterRow.card);
    }
}

scope {
    local {
        at resource(carddemoJournalDb) persist(insert, argument(0, CardJournalRow.id)) insertCardJournalRow;
        repository(argument(0, CardJournalRow.id), CardJournalRow[]) using journalRecords findCardJournalRows;
    }
}

map CARD_JOURNAL_ROWS {
    id = String(16) id;
    card = String(16) card;
    type = String(2) type;
    category = String(4) category;
    source = String(10) source;
    description = String(100) description;
    original = String(26) original;
    processed = String(26) processed;
    name = String(50) name;
    city = String(50) city;
    zip = String(10) zip;
}
