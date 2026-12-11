domain carddemo;

scope {
    local {
        repository cardAccountUpdateRowArray where (id == cardAccountUpdateRow.id) using journalRecords findInquiryAccount;
    }
}
