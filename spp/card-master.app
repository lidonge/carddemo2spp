domain carddemo;

scope {
    local {
        repository(argument(0, CardMasterRow.card), CardMasterRow[]) using journalRecords findCardMasterRow;
        repository(argument(0, CardMasterRow.card), CardMasterRow) using journalRecords for update optional lockCardMasterRow;
        at resource(carddemoDb) persist(upsert, argument(0, CardMasterRow.card)) writeUpdatedCard;
    }
}

map CARD_MASTER {
    card = String(16) card;
    name = String(50) name;
    expires = String(10) expires;
    active = String(1) active;
    cvv = String(3) cvv;
    foldedName = String(50) foldedName;
    expiryKey = String(8) expiryKey;
}
