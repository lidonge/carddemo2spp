domain carddemo;

scope {
    local {
        repository cardMasterRowArray where (card == cardMasterRow.card) using journalRecords findCardMasterRow;
        repository cardMasterRow where (card == cardMasterRow.card) using journalRecords for update optional lockCardMasterRow;
        at resource(carddemoDb) persist cardMasterRow upsert keys (card) writeUpdatedCard;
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
