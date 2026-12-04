domain carddemo;

scope {
    local {
        repository(argument(0, CardMasterRow.card), CardMasterRow[]) using journalRecords findCardMasterRow;
    }
}

map CARD_MASTER {
    card = String(16) card;
    name = String(50) name;
    expires = String(10) expires;
    active = String(1) active;
}
