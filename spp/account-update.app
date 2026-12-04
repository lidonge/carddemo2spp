domain carddemo;

scope {
    local {
        repository(argument(0, CardAccountUpdateRow.id), CardAccountUpdateRow) using journalRecords for update lockCardAccountUpdateRow;
        repository(argument(0, CardCustomerUpdateRow.customer), CardCustomerUpdateRow) using journalRecords for update lockCardCustomerUpdateRow;
        at resource(carddemoDb) persist(upsert, argument(0, CardAccountUpdateRow.id)) writeUpdatedCardAccount;
        at resource(carddemoDb) persist(upsert, argument(0, CardCustomerUpdateRow.customer)) writeUpdatedCardCustomer;
    }
}

map CARD_ACCOUNT_MASTER {
    id = String(11) id;
    active = String(1) active;
    opened = String(10) opened;
    expires = String(10) expires;
    reissued = String(10) reissued;
    zip = String(10) zip;
    accountGroup = String(10) accountGroup;
}

map CARD_CUSTOMER_MASTER {
    first = String(25) first;
    middle = String(25) middle;
    last = String(25) last;
    address1 = String(50) address1;
    address2 = String(50) address2;
    address3 = String(50) address3;
    state = String(2) state;
    country = String(3) country;
    zip = String(10) zip;
    phone1 = String(15) phone1;
    phone2 = String(15) phone2;
    governmentId = String(20) governmentId;
    birthDate = String(10) birthDate;
    eftAccount = String(10) eftAccount;
    primaryHolder = String(1) primaryHolder;
}
